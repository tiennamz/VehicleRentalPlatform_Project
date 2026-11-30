"""Nghiệp vụ lập/xem biên bản giao xe (FR-26).

Nhân viên cửa hàng lập biên bản gồm tối thiểu 6 ảnh theo góc quy định,
số ki-lô-mét và mức xăng hiện tại. Dữ liệu được lưu ở bảng handover_reports
và đồng bộ sang handover_records/images để dùng chung với luồng bàn giao 2 chiều.
"""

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
from app.models.store import Store
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.handover_report_schemas import HandoverReportCreateSchema
from app.utils.handover_report_utils import (
    HANDOVER_REPORT_DIRECTION_OUT,
    HANDOVER_REPORT_MIN_IMAGES,
    extract_fuel,
    first_image_value,
    iso,
    merge_report_note,
    normalize_images,
    parse_number,
    utc_now_naive,
    validate_images,
)
from dependencies.middleware import RoleID, get_user_role_ids

_REPORTABLE_ROLES = {RoleID.ADMIN, RoleID.STAFF, RoleID.STORE_OWNER}
_BLOCKED_ORDER_STATUSES = {"Đã hủy", "Đã từ chối", "Hết hạn"}


def ensure_handover_report_table() -> None:
    """Tự tạo bảng biên bản giao xe nếu DB chưa chạy migration."""
    try:
        HandoverReport.__table__.create(bind=engine, checkfirst=True)
    except Exception as exc:
        print(f"[FR-26] Warning: Could not ensure handover_reports table: {exc}")


def get_order_or_404(db: Session, order_id: int) -> Order:
    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy đơn thuê với ID {order_id}.",
        )
    return order


def _get_store_owner_id(db: Session, order: Order) -> Optional[int]:
    vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == order.vehicle_id).first()
    if not vehicle:
        return None
    store = db.query(Store).filter(Store.store_id == vehicle.store_id).first()
    return store.owner_id if store else None


def authorize_staff(db: Session, order: Order, user: User, role_ids: Set[int]) -> User:
    """Chỉ nhân viên/chủ cửa hàng/admin của đơn này được lập biên bản."""
    if not role_ids.intersection(_REPORTABLE_ROLES):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ nhân viên cửa hàng, chủ cửa hàng hoặc quản trị viên được lập biên bản giao xe.",
        )

    if RoleID.ADMIN in role_ids:
        return user

    owner_id = _get_store_owner_id(db, order)
    if owner_id is not None and owner_id != user.user_id and RoleID.STAFF not in role_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền lập biên bản cho đơn thuê của cửa hàng khác.",
        )
    return user


def authorize_viewer(db: Session, order: Order, user: User, role_ids: Set[int]) -> User:
    """Nhân viên/cửa hàng/admin hoặc chính khách thuê được xem biên bản."""
    try:
        return authorize_staff(db, order, user, role_ids)
    except HTTPException as exc:
        if exc.status_code != status.HTTP_403_FORBIDDEN:
            raise
        if user.user_id == order.renter_id:
            return user
        raise


def _build_schema(raw_payload: Dict[str, Any]) -> HandoverReportCreateSchema:
    """Ép payload thô qua schema, đổi lỗi Pydantic thành lỗi 400 của API."""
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
        return HandoverReportCreateSchema.model_validate(data)
    except ValidationError as exc:
        message = exc.errors()[0].get("msg", "Dữ liệu biên bản giao xe không hợp lệ.") if exc.errors() \
            else "Dữ liệu biên bản giao xe không hợp lệ."
        if message.startswith("Value error, "):
            message = message[len("Value error, "):]
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


def _get_or_create_out_handover(db: Session, order: Order, staff_id: int, now: Any) -> HandoverRecord:
    record = (
        db.query(HandoverRecord)
        .filter(
            HandoverRecord.order_id == order.order_id,
            HandoverRecord.handover_in_out == HANDOVER_REPORT_DIRECTION_OUT,
        )
        .first()
    )
    if not record:
        record = HandoverRecord(
            order_id=order.order_id,
            staff_id=staff_id,
            handover_type="Bàn giao nhận xe",
            handover_in_out=HANDOVER_REPORT_DIRECTION_OUT,
            staff_confirmed=False,
            customer_confirmed=False,
            handover_at=now,
        )
        db.add(record)
        db.flush()
    else:
        record.staff_id = staff_id
        record.handover_at = record.handover_at or now
    return record


def _persist_report(
    db: Session,
    order: Order,
    staff: User,
    images: List[Dict[str, Any]],
    mileage_km: Optional[float],
    fuel_percent: Optional[float],
    fuel_label: Any,
    note: Any,
) -> HandoverReport:
    now = utc_now_naive()
    record = _get_or_create_out_handover(db, order, staff.user_id, now)
    record.condition_note = merge_report_note(
        record.condition_note,
        mileage_km,
        fuel_label if fuel_label is not None else fuel_percent,
        note,
    )

    report = (
        db.query(HandoverReport)
        .filter(
            HandoverReport.order_id == order.order_id,
            HandoverReport.direction == HANDOVER_REPORT_DIRECTION_OUT,
        )
        .order_by(HandoverReport.report_id.desc())
        .first()
    )
    if not report:
        report = HandoverReport(
            order_id=order.order_id,
            direction=HANDOVER_REPORT_DIRECTION_OUT,
            created_at=now,
        )
        db.add(report)

    report.handover_id = record.handover_id
    report.staff_id = staff.user_id
    report.mileage_km = mileage_km
    report.fuel_percent = fuel_percent
    report.fuel_label = str(fuel_label).strip() if fuel_label is not None else None
    report.image_urls_json = json.dumps(images, ensure_ascii=False)
    report.note = str(note).strip()[:1000] if note not in (None, "") else None
    db.flush()

    # Đồng bộ ảnh vào bảng images dùng chung để luồng tra soát/xác nhận xem được.
    db.query(Image).filter(Image.handover_id == record.handover_id).delete(synchronize_session=False)
    for image in images:
        db.add(Image(
            handover_id=record.handover_id,
            vehicle_id=order.vehicle_id,
            img_url=image["url"],
            img_type=image.get("angle") or "handover",
            upload_at=now,
        ))
    db.commit()
    db.refresh(report)
    return report


def serialize_report(report: HandoverReport, record: Optional[HandoverRecord] = None) -> Dict[str, Any]:
    try:
        images = json.loads(report.image_urls_json or "[]")
    except (ValueError, TypeError):
        images = []
    if not isinstance(images, list):
        images = []
    image_urls = [image.get("url") for image in images if isinstance(image, dict) and image.get("url")]

    mileage = float(report.mileage_km) if report.mileage_km is not None else None
    fuel_percent = float(report.fuel_percent) if report.fuel_percent is not None else None
    fuel_level = report.fuel_label if report.fuel_label is not None else fuel_percent
    handover_at = record.handover_at if record is not None and record.handover_at else report.created_at

    return {
        "report_id": report.report_id,
        "handover_id": report.handover_id,
        "handover_record_id": report.handover_id,
        "order_id": report.order_id,
        "staff_id": report.staff_id,
        "handover_type": "Bàn giao nhận xe",
        "handover_in_out": HANDOVER_REPORT_DIRECTION_OUT,
        "direction": HANDOVER_REPORT_DIRECTION_OUT,
        "mileage_km": mileage,
        "odometer_km": mileage,
        "current_km": mileage,
        "current_mileage": mileage,
        "km": mileage,
        "so_km": mileage,
        "fuel_level": fuel_level,
        "fuel": fuel_level,
        "fuel_percent": fuel_percent,
        "fuel_level_percent": fuel_percent,
        "fuel_percentage": fuel_percent,
        "images": images,
        "image_urls": image_urls,
        "photos": image_urls,
        "photo_urls": image_urls,
        "image_count": len(images),
        "photo_count": len(images),
        "condition_note": report.note,
        "note": report.note,
        "created_at": iso(report.created_at),
        "handover_at": iso(handover_at),
        "is_valid": bool(
            mileage is not None and fuel_percent is not None and len(images) >= HANDOVER_REPORT_MIN_IMAGES
        ),
    }


def create_handover_report(
    db: Session,
    order: Order,
    staff: User,
    role_ids: Set[int],
    raw_payload: Dict[str, Any],
    file_items: Optional[List[Tuple[str, Any]]] = None,
    form_values: Optional[List[Tuple[str, Any]]] = None,
) -> Dict[str, Any]:
    """Lập biên bản giao xe; trả về dữ liệu biên bản đã chuẩn hoá."""
    authorize_staff(db, order, staff, role_ids)
    if str(order.order_status or "") in _BLOCKED_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Không thể lập biên bản giao xe cho đơn ở trạng thái '{order.order_status}'.",
        )

    schema = _build_schema(raw_payload)
    images = normalize_images(first_image_value(raw_payload), file_items, form_values)
    validate_images(images)

    mileage_km = parse_number(schema.mileage_km)
    if mileage_km is None or mileage_km < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Số ki-lô-mét hiện tại là bắt buộc và phải là số không âm.",
        )

    fuel_percent, fuel_label = extract_fuel(schema.fuel_level)
    if fuel_label is None and fuel_percent is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mức xăng hiện tại là bắt buộc.",
        )

    report = _persist_report(
        db=db,
        order=order,
        staff=staff,
        images=images,
        mileage_km=mileage_km,
        fuel_percent=fuel_percent,
        fuel_label=fuel_label,
        note=schema.note,
    )
    return serialize_report(report)


def get_handover_report(db: Session, order: Order) -> Dict[str, Any]:
    """Xem lại biên bản giao xe của một đơn thuê."""
    reports = (
        db.query(HandoverReport)
        .filter(
            HandoverReport.order_id == order.order_id,
            HandoverReport.direction == HANDOVER_REPORT_DIRECTION_OUT,
        )
        .order_by(HandoverReport.report_id.desc())
        .all()
    )
    serialized: List[Dict[str, Any]] = []
    for report in reports:
        record = db.query(HandoverRecord).filter(HandoverRecord.handover_id == report.handover_id).first()
        serialized.append(serialize_report(report, record))

    # Sao chép để tránh tham chiếu vòng lặp khi gắn danh sách vào item đầu tiên.
    data = dict(serialized[0]) if serialized else {
        "report_id": None,
        "handover_id": None,
        "order_id": order.order_id,
        "image_count": 0,
        "photo_count": 0,
        "images": [],
        "image_urls": [],
        "photo_urls": [],
        "mileage_km": None,
        "fuel_level": None,
        "fuel_percent": None,
        "condition_note": None,
        "note": None,
        "is_valid": False,
    }
    data["reports"] = serialized
    data["order_id"] = order.order_id
    return data


def role_ids_of(user: User, token: Optional[str] = None) -> Set[int]:
    """Lấy role của người dùng (DB trước, fallback sang JWT payload)."""
    return get_user_role_ids(user, token=token)
