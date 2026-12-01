"""Nghiệp vụ ghi nhận phí phát sinh (hư hỏng / trả trễ) và tất toán đơn thuê (FR-29)."""

from decimal import Decimal
import json
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database.database import engine
from app.models.handover_record import HandoverRecord
from app.models.handover_report import HandoverReport
from app.models.image import Image
from app.models.order import Order
from app.models.order_surcharge import OrderSurcharge
from app.models.transaction import Transaction
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.order_surcharge_schemas import OrderSettleSchema, OrderSurchargeCreateSchema
from app.services.handover_report_services import (
    authorize_staff,
    authorize_viewer,
    get_order_or_404,
)
from app.utils.return_report_utils import RETURN_REPORT_DIRECTION_IN
from app.utils.surcharge_utils import (
    CHARGE_TYPE_LABELS,
    SURCHARGE_STATUS_PENDING,
    SURCHARGE_STATUS_SETTLED,
    calculate_settlement_breakdown,
    iso,
    normalize_and_validate_evidence_images,
    normalize_charge_type,
    normalize_payment_method,
    parse_positive_amount,
    utc_now_naive,
)

ORDER_STATUS_COMPLETED = "Hoàn tất"
_SETTLED_ORDER_STATUSES = {"Hoàn tất", "Hoàn thành", "Completed"}
_NON_SETTLEABLE_ORDER_STATUSES = {
    "Chờ thanh toán",
    "Chờ cửa hàng xác nhận",
    "Chờ xác nhận",
    "Chờ vận hành viên xử lý",
    "Đã hủy",
    "Cancelled",
    "Đã từ chối",
    "Cửa hàng từ chối",
    "Từ chối",
    "Rejected",
    "Hết hạn",
}
_ALLOWED_POST_RETURN_VEHICLE_STATUSES = {"Sẵn sàng", "Bảo trì"}


def ensure_order_surcharge_table() -> None:
    """Tự tạo bảng order_surcharges nếu DB chưa chạy migration."""
    try:
        OrderSurcharge.__table__.create(bind=engine, checkfirst=True)
    except Exception as exc:
        print(f"[FR-29] Warning: Could not ensure order_surcharges table: {exc}")


def _ensure_order_open_for_surcharge(order: Order, action_label: str) -> None:
    current_status = str(order.order_status or "")
    if current_status in _SETTLED_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Đơn thuê đã tất toán, không thể {action_label}.",
        )
    if current_status in _NON_SETTLEABLE_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Không thể {action_label} cho đơn ở trạng thái '{order.order_status}'.",
        )


def _build_surcharge_schema(raw_payload: Dict[str, Any]) -> OrderSurchargeCreateSchema:
    data = dict(raw_payload or {})
    embedded = data.get("data") or data.get("payload")
    if isinstance(embedded, str):
        try:
            parsed = json.loads(embedded)
            if isinstance(parsed, dict):
                for key, value in parsed.items():
                    data.setdefault(key, value)
        except (ValueError, TypeError):
            pass
    try:
        return OrderSurchargeCreateSchema.model_validate(data)
    except ValidationError as exc:
        message = (
            exc.errors()[0].get("msg", "Dữ liệu phí phát sinh không hợp lệ.")
            if exc.errors()
            else "Dữ liệu phí phát sinh không hợp lệ."
        )
        if message.startswith("Value error, "):
            message = message[len("Value error, "):]
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


def _resolve_handover_id(db: Session, order: Order, explicit_handover_id: Optional[int]) -> Optional[int]:
    if explicit_handover_id is not None:
        record = (
            db.query(HandoverRecord)
            .filter(
                HandoverRecord.handover_id == explicit_handover_id,
                HandoverRecord.order_id == order.order_id,
            )
            .first()
        )
        if not record:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="handover_id không thuộc đơn thuê này.",
            )
        return record.handover_id

    in_record = (
        db.query(HandoverRecord)
        .filter(
            HandoverRecord.order_id == order.order_id,
            HandoverRecord.handover_in_out == RETURN_REPORT_DIRECTION_IN,
        )
        .order_by(HandoverRecord.handover_id.desc())
        .first()
    )
    return in_record.handover_id if in_record else None


def serialize_surcharge(item: OrderSurcharge) -> Dict[str, Any]:
    try:
        images = json.loads(item.image_urls_json or "[]")
    except (ValueError, TypeError):
        images = []
    if not isinstance(images, list):
        images = []
    image_urls = [img.get("url") for img in images if isinstance(img, dict) and img.get("url")]

    return {
        "surcharge_id": item.surcharge_id,
        "order_id": item.order_id,
        "handover_id": item.handover_id,
        "staff_id": item.staff_id,
        "charge_type": item.charge_type,
        "charge_type_label": CHARGE_TYPE_LABELS.get(item.charge_type, item.charge_type),
        "amount": float(item.amount) if item.amount is not None else 0.0,
        "description": item.description,
        "images": images,
        "evidence_images": images,
        "image_urls": image_urls,
        "image_count": len(images),
        "status": item.status,
        "created_at": iso(item.created_at),
        "settled_at": iso(item.settled_at),
    }


def list_order_surcharges(db: Session, order: Order) -> Dict[str, Any]:
    """Lấy danh sách phí phát sinh và bảng tạm tính tất toán của một đơn thuê."""
    items = (
        db.query(OrderSurcharge)
        .filter(OrderSurcharge.order_id == order.order_id)
        .order_by(OrderSurcharge.surcharge_id.asc())
        .all()
    )
    breakdown = calculate_settlement_breakdown(order, items)
    return {
        "order_id": order.order_id,
        "order_status": order.order_status,
        "surcharges": [serialize_surcharge(item) for item in items],
        **breakdown,
    }


def create_order_surcharge(
    db: Session,
    order: Order,
    staff: User,
    role_ids: Set[int],
    raw_payload: Dict[str, Any],
    file_items: Optional[List[Tuple[str, Any]]] = None,
    form_values: Optional[List[Tuple[str, Any]]] = None,
) -> Dict[str, Any]:
    """FR-29: Nhân viên ghi nhận khoản phí hư hỏng / trả trễ kèm mô tả và ảnh minh chứng trước khi tất toán."""
    authorize_staff(db, order, staff, role_ids)
    _ensure_order_open_for_surcharge(order, "ghi nhận phí phát sinh")

    schema = _build_surcharge_schema(raw_payload)
    charge_type = normalize_charge_type(schema.charge_type)
    amount = parse_positive_amount(schema.amount)

    description = str(schema.description or "").strip()
    if not description:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mô tả khoản phí phát sinh là bắt buộc.",
        )

    evidence_images = normalize_and_validate_evidence_images(raw_payload, file_items, form_values)
    handover_id = _resolve_handover_id(db, order, schema.handover_id)
    now = utc_now_naive()

    surcharge = OrderSurcharge(
        order_id=order.order_id,
        handover_id=handover_id,
        staff_id=staff.user_id,
        charge_type=charge_type,
        amount=amount,
        description=description[:2000],
        image_urls_json=json.dumps(evidence_images, ensure_ascii=False),
        status=SURCHARGE_STATUS_PENDING,
        created_at=now,
        settled_at=None,
    )
    db.add(surcharge)
    db.flush()

    if handover_id is not None:
        for img in evidence_images:
            db.add(
                Image(
                    handover_id=handover_id,
                    vehicle_id=order.vehicle_id,
                    img_url=img["url"],
                    img_type="surcharge_evidence",
                    upload_at=now,
                )
            )

    db.commit()
    db.refresh(surcharge)

    summary = list_order_surcharges(db, order)
    result = serialize_surcharge(surcharge)
    result["order_surcharges_summary"] = summary
    return result


def delete_pending_surcharge(
    db: Session,
    order: Order,
    surcharge_id: int,
    staff: User,
    role_ids: Set[int],
) -> Dict[str, Any]:
    """Xóa khoản phí phát sinh ở trạng thái chờ tất toán trước khi chốt đơn."""
    authorize_staff(db, order, staff, role_ids)
    _ensure_order_open_for_surcharge(order, "xóa phí phát sinh")

    surcharge = (
        db.query(OrderSurcharge)
        .filter(
            OrderSurcharge.surcharge_id == surcharge_id,
            OrderSurcharge.order_id == order.order_id,
        )
        .first()
    )
    if not surcharge:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy khoản phí phát sinh #{surcharge_id} của đơn #{order.order_id}.",
        )
    if surcharge.status != SURCHARGE_STATUS_PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Không thể xóa khoản phí phát sinh đã tất toán.",
        )

    db.delete(surcharge)
    db.commit()
    return list_order_surcharges(db, order)


def settle_order_with_surcharges(
    db: Session,
    order: Order,
    staff: User,
    role_ids: Set[int],
    raw_payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Tất toán đơn thuê: chốt toàn bộ phí phát sinh chờ tất toán, cập nhật đơn và xe."""
    authorize_staff(db, order, staff, role_ids)
    current_status = str(order.order_status or "")
    if current_status in _SETTLED_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Đơn thuê đã được tất toán trước đó.",
        )
    if current_status in _NON_SETTLEABLE_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Không thể tất toán đơn thuê ở trạng thái '{order.order_status}'.",
        )

    try:
        settle_schema = OrderSettleSchema.model_validate(raw_payload or {})
    except ValidationError as exc:
        message = (
            exc.errors()[0].get("msg", "Dữ liệu tất toán đơn không hợp lệ.")
            if exc.errors()
            else "Dữ liệu tất toán đơn không hợp lệ."
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)

    payment_method = normalize_payment_method(settle_schema.payment_method)
    target_vehicle_status = str(settle_schema.vehicle_status or "Sẵn sàng").strip()
    if target_vehicle_status not in _ALLOWED_POST_RETURN_VEHICLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Trạng thái xe sau trả chỉ chấp nhận 'Sẵn sàng' hoặc 'Bảo trì'.",
        )

    now = utc_now_naive()
    surcharges = (
        db.query(OrderSurcharge)
        .filter(OrderSurcharge.order_id == order.order_id)
        .order_by(OrderSurcharge.surcharge_id.asc())
        .all()
    )
    for item in surcharges:
        if item.status == SURCHARGE_STATUS_PENDING:
            item.status = SURCHARGE_STATUS_SETTLED
            item.settled_at = now

    breakdown = calculate_settlement_breakdown(order, surcharges)
    order.order_status = ORDER_STATUS_COMPLETED
    order.total_amount = Decimal(str(breakdown["final_total_amount"])).quantize(Decimal("0.01"))
    if settle_schema.settlement_note and settle_schema.settlement_note.strip():
        note_entry = f"Tất toán: {settle_schema.settlement_note.strip()}"
        order.note = f"{order.note}\n{note_entry}".strip() if order.note else note_entry

    vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == order.vehicle_id).first()
    if vehicle:
        vehicle.status = target_vehicle_status

    tx_record: Optional[Transaction] = None
    net_amount = Decimal(str(breakdown["net_settlement_amount"])).quantize(Decimal("0.01"))
    if net_amount > Decimal("0.00"):
        tx_record = Transaction(
            order_id=order.order_id,
            transaction_code=f"STL-{order.order_id}-{int(now.timestamp())}",
            payment_method=payment_method,
            amount=net_amount,
            transaction_type="Tất toán đơn thuê",
            status="SUCCESS",
            paid_at=now,
        )
        db.add(tx_record)

    return_report_exists = (
        db.query(HandoverReport)
        .filter(
            HandoverReport.order_id == order.order_id,
            HandoverReport.direction == RETURN_REPORT_DIRECTION_IN,
        )
        .first()
        is not None
    )

    db.commit()
    db.refresh(order)
    if vehicle:
        db.refresh(vehicle)
    if tx_record:
        db.refresh(tx_record)

    return {
        "order_id": order.order_id,
        "order_status": order.order_status,
        "vehicle_id": order.vehicle_id,
        "vehicle_status": vehicle.status if vehicle else None,
        "has_return_report": return_report_exists,
        "payment_method": payment_method,
        "transaction_id": tx_record.transaction_id if tx_record else None,
        "transaction_code": tx_record.transaction_code if tx_record else None,
        "settled_at": iso(now),
        "surcharges": [serialize_surcharge(item) for item in surcharges],
        **breakdown,
    }


__all__ = [
    "ORDER_STATUS_COMPLETED",
    "authorize_staff",
    "authorize_viewer",
    "create_order_surcharge",
    "delete_pending_surcharge",
    "ensure_order_surcharge_table",
    "get_order_or_404",
    "list_order_surcharges",
    "serialize_surcharge",
    "settle_order_with_surcharges",
]
