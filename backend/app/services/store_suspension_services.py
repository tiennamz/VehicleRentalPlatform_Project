"""Nghiệp vụ BR-08: Tạm khóa gian hàng khi tỷ lệ hủy đơn do cửa hàng vượt 20% trong 30 ngày."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Set

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.database.database import engine
from app.models.order import Order
from app.models.store import Store
from app.models.store_suspension import StoreSuspension
from app.models.user import User
from app.models.vehicle import Vehicle
from app.utils.store_suspension_utils import (
    BR08_MAX_CANCEL_RATE_PERCENT,
    BR08_WINDOW_DAYS,
    STORE_CANCEL_MARKER,
    compute_store_cancellation_metrics,
)
from dependencies.middleware import RoleID

_STORE_ACTION_ROLES = {RoleID.ADMIN, RoleID.STAFF, RoleID.STORE_OWNER}
_PENDING_CONFIRMATION_STATUSES = {
    "Chờ thanh toán",
    "Chờ cửa hàng xác nhận",
    "Chờ xác nhận",
    "Đã đặt cọc",
    "Chờ vận hành viên xử lý",
}
_NON_STORE_CANCELLABLE_STATUSES = {
    "Hoàn tất",
    "Hoàn thành",
    "Completed",
    "Đã hủy",
    "Cancelled",
    "Cửa hàng từ chối",
    "Từ chối",
    "Đã từ chối",
    "Rejected",
    "Hết hạn",
}


def _now_utc_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def ensure_store_suspension_table() -> None:
    """Tạo bảng store_suspensions nếu DB chưa chạy migration."""
    try:
        StoreSuspension.__table__.create(bind=engine, checkfirst=True)
    except Exception as exc:
        print(f"[BR-08] Warning: Could not ensure store_suspensions table: {exc}")


def get_store_or_404(db: Session, store_id: int) -> Store:
    store = db.query(Store).filter(Store.store_id == store_id).first()
    if not store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy cửa hàng với ID {store_id}.",
        )
    return store


def _serialize_suspension(item: Optional[StoreSuspension]) -> Optional[Dict[str, Any]]:
    if not item:
        return None
    return {
        "suspension_id": item.suspension_id,
        "store_id": item.store_id,
        "is_locked": bool(item.is_locked),
        "reason": item.reason,
        "cancel_rate_percent": float(item.cancel_rate_percent),
        "cancelled_orders_count": item.cancelled_orders_count,
        "total_orders_count": item.total_orders_count,
        "window_days": item.window_days,
        "threshold_percent": float(item.threshold_percent),
        "locked_at": item.locked_at.isoformat() if item.locked_at else None,
        "unlocked_at": item.unlocked_at.isoformat() if item.unlocked_at else None,
        "unlocked_by": item.unlocked_by,
        "unlock_reason": item.unlock_reason,
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
    }


def is_store_temporarily_locked(db: Session, store_id: int) -> bool:
    """Kiểm tra nhanh gian hàng có đang bị tạm khóa theo BR-08 hay không."""
    active = (
        db.query(StoreSuspension)
        .filter(StoreSuspension.store_id == store_id, StoreSuspension.is_locked.is_(True))
        .first()
    )
    return active is not None


def ensure_store_not_locked(db: Session, store_id: int) -> None:
    """Chặn thao tác nếu gian hàng đang bị tạm khóa theo BR-08."""
    active = (
        db.query(StoreSuspension)
        .filter(StoreSuspension.store_id == store_id, StoreSuspension.is_locked.is_(True))
        .order_by(StoreSuspension.suspension_id.desc())
        .first()
    )
    if active:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"Gian hàng đang bị tạm khóa: {active.reason}",
        )


def evaluate_store_cancellation_br08(
    db: Session,
    store_id: int,
    window_days: int = BR08_WINDOW_DAYS,
    threshold_percent: Decimal = BR08_MAX_CANCEL_RATE_PERCENT,
    auto_lock: bool = True,
    force: bool = False,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Đánh giá tỷ lệ hủy đơn do cửa hàng trong 30 ngày và tự động tạm khóa nếu vượt 20%."""
    store = get_store_or_404(db, store_id)
    now = (now_utc or _now_utc_naive()).replace(tzinfo=None)
    threshold = Decimal(str(threshold_percent)).quantize(Decimal("0.01"))

    orders = (
        db.query(Order)
        .join(Vehicle, Order.vehicle_id == Vehicle.vehicle_id)
        .filter(Vehicle.store_id == store.store_id)
        .all()
    )
    metrics = compute_store_cancellation_metrics(
        orders=orders,
        window_days=window_days,
        threshold_percent=threshold,
        now=now,
    )

    active = (
        db.query(StoreSuspension)
        .filter(StoreSuspension.store_id == store.store_id, StoreSuspension.is_locked.is_(True))
        .order_by(StoreSuspension.suspension_id.desc())
        .first()
    )
    last_unlocked = (
        db.query(StoreSuspension)
        .filter(StoreSuspension.store_id == store.store_id, StoreSuspension.is_locked.is_(False))
        .order_by(StoreSuspension.suspension_id.desc())
        .first()
    )

    latest_cancel_at: Optional[datetime] = metrics.pop("latest_store_cancel_at", None)
    newly_locked = False

    if auto_lock and metrics["exceeds_threshold"]:
        reason_text = (
            f"Tỷ lệ hủy đơn do cửa hàng đạt {metrics['cancel_rate_percent']:.2f}% "
            f"({metrics['store_cancelled_orders']}/{metrics['total_orders']} đơn), "
            f"vượt ngưỡng {float(threshold):.0f}% trong {metrics['window_days']} ngày gần nhất (BR-08)."
        )
        if active:
            active.reason = reason_text
            active.cancel_rate_percent = Decimal(str(metrics["cancel_rate_percent"])).quantize(Decimal("0.01"))
            active.cancelled_orders_count = metrics["store_cancelled_orders"]
            active.total_orders_count = metrics["total_orders"]
            active.window_days = metrics["window_days"]
            active.threshold_percent = threshold
            active.updated_at = now
            db.commit()
            db.refresh(active)
        else:
            # Nếu đã được Admin mở khóa trước đó, chỉ tự động khóa lại khi có đơn hủy mới sau thời điểm mở khóa (hoặc force=True).
            has_new_cancel_after_unlock = (
                last_unlocked is None
                or last_unlocked.unlocked_at is None
                or (latest_cancel_at is not None and latest_cancel_at > last_unlocked.unlocked_at)
            )
            if force or has_new_cancel_after_unlock:
                active = StoreSuspension(
                    store_id=store.store_id,
                    is_locked=True,
                    reason=reason_text,
                    cancel_rate_percent=Decimal(str(metrics["cancel_rate_percent"])).quantize(Decimal("0.01")),
                    cancelled_orders_count=metrics["store_cancelled_orders"],
                    total_orders_count=metrics["total_orders"],
                    window_days=metrics["window_days"],
                    threshold_percent=threshold,
                    locked_at=now,
                    updated_at=now,
                )
                db.add(active)
                db.commit()
                db.refresh(active)
                newly_locked = True

    is_locked = active is not None
    return {
        "store_id": store.store_id,
        "store_name": store.store_name,
        "store_status": store.status,
        "is_temporarily_locked": is_locked,
        "newly_locked": newly_locked,
        "lock_status": "Tạm khóa" if is_locked else store.status,
        "metrics": metrics,
        "suspension": _serialize_suspension(active),
    }


def evaluate_all_stores_br08(
    db: Session,
    window_days: int = BR08_WINDOW_DAYS,
    threshold_percent: Decimal = BR08_MAX_CANCEL_RATE_PERCENT,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Rà soát toàn bộ cửa hàng và tạm khóa các gian hàng vi phạm ngưỡng hủy đơn BR-08."""
    stores = db.query(Store).order_by(Store.store_id.asc()).all()
    results = [
        evaluate_store_cancellation_br08(
            db=db,
            store_id=s.store_id,
            window_days=window_days,
            threshold_percent=threshold_percent,
            auto_lock=True,
            now_utc=now_utc,
        )
        for s in stores
    ]
    locked_stores = [r for r in results if r["is_temporarily_locked"]]
    return {
        "total_stores_checked": len(results),
        "locked_stores_count": len(locked_stores),
        "threshold_percent": float(Decimal(str(threshold_percent)).quantize(Decimal("0.01"))),
        "window_days": window_days,
        "stores": results,
    }


def store_cancel_order_with_br08(
    db: Session,
    order_id: int,
    actor_user: User,
    role_ids: Set[int],
    reason: str,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Cửa hàng hủy/từ chối đơn thuê và tự động đánh giá khóa gian hàng theo BR-08."""
    cleaned_reason = (reason or "").strip()
    if len(cleaned_reason) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lý do hủy/từ chối đơn của cửa hàng phải có ít nhất 3 ký tự.",
        )

    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy đơn thuê với ID {order_id}.",
        )

    vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == order.vehicle_id).first()
    store = db.query(Store).filter(Store.store_id == vehicle.store_id).first() if vehicle else None
    if not store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy cửa hàng của đơn thuê.",
        )

    if not role_ids.intersection(_STORE_ACTION_ROLES):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ chủ cửa hàng, nhân viên hoặc quản trị viên mới có quyền thực hiện thao tác này.",
        )
    if RoleID.ADMIN not in role_ids and RoleID.STAFF not in role_ids:
        if store.owner_id != actor_user.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bạn không có quyền hủy đơn của cửa hàng khác.",
            )

    current_status = str(order.order_status or "")
    if current_status in _NON_STORE_CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Không thể hủy đơn thuê ở trạng thái '{order.order_status}'.",
        )

    now = (now_utc or _now_utc_naive()).replace(tzinfo=None)
    order.store_responded_at = now
    order.rejection_reason = cleaned_reason
    if current_status in _PENDING_CONFIRMATION_STATUSES:
        order.order_status = "Cửa hàng từ chối"
    else:
        order.order_status = "Đã hủy"
        order.cancelled_at = now
        order.cancel_reason = f"{STORE_CANCEL_MARKER} {cleaned_reason}"
        if vehicle and vehicle.status == "Đang thuê":
            vehicle.status = "Sẵn sàng"

    db.commit()
    db.refresh(order)

    evaluation = evaluate_store_cancellation_br08(
        db=db,
        store_id=store.store_id,
        auto_lock=True,
        force=True,
        now_utc=now,
    )
    return {
        "order_id": order.order_id,
        "order_status": order.order_status,
        "rejection_reason": order.rejection_reason,
        "cancel_reason": order.cancel_reason,
        "br08_evaluation": evaluation,
    }


def unlock_store_suspension(
    db: Session,
    store_id: int,
    admin_user: User,
    unlock_reason: Optional[str] = None,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Quản trị viên / vận hành viên mở khóa gian hàng đang bị tạm khóa BR-08."""
    store = get_store_or_404(db, store_id)
    active = (
        db.query(StoreSuspension)
        .filter(StoreSuspension.store_id == store.store_id, StoreSuspension.is_locked.is_(True))
        .order_by(StoreSuspension.suspension_id.desc())
        .first()
    )
    if not active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cửa hàng hiện không ở trạng thái tạm khóa.",
        )

    now = (now_utc or _now_utc_naive()).replace(tzinfo=None)
    active.is_locked = False
    active.unlocked_at = now
    active.unlocked_by = admin_user.user_id
    active.unlock_reason = (unlock_reason or "Quản trị viên mở khóa gian hàng.").strip()[:500]
    active.updated_at = now
    db.commit()
    db.refresh(active)

    return {
        "store_id": store.store_id,
        "store_name": store.store_name,
        "store_status": store.status,
        "is_temporarily_locked": False,
        "lock_status": store.status,
        "suspension": _serialize_suspension(active),
    }


def list_suspended_stores(db: Session) -> List[Dict[str, Any]]:
    """Liệt kê tất cả gian hàng hiện đang bị tạm khóa theo BR-08."""
    rows = (
        db.query(StoreSuspension, Store)
        .join(Store, StoreSuspension.store_id == Store.store_id)
        .filter(StoreSuspension.is_locked.is_(True))
        .order_by(StoreSuspension.locked_at.desc(), StoreSuspension.suspension_id.desc())
        .all()
    )
    return [
        {
            "store_id": store.store_id,
            "store_name": store.store_name,
            "owner_id": store.owner_id,
            "store_status": store.status,
            "lock_status": "Tạm khóa",
            "suspension": _serialize_suspension(susp),
        }
        for susp, store in rows
    ]


__all__ = [
    "ensure_store_not_locked",
    "ensure_store_suspension_table",
    "evaluate_all_stores_br08",
    "evaluate_store_cancellation_br08",
    "get_store_or_404",
    "is_store_temporarily_locked",
    "list_suspended_stores",
    "store_cancel_order_with_br08",
    "unlock_store_suspension",
]
