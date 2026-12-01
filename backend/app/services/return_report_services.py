"""Nghiệp vụ lập/xem biên bản nhận lại xe và đối chiếu ảnh giao - nhận song song (FR-28)."""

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
from app.models.user import User
from app.schemas.return_report_schemas import ReturnReportCreateSchema
from app.services.handover_report_services import (
    authorize_staff,
    authorize_viewer,
    get_order_or_404,
    serialize_report,
)
from app.utils.handover_report_utils import HANDOVER_REPORT_DIRECTION_OUT
from app.utils.return_report_utils import (
    RETURN_REPORT_DIRECTION_IN,
    RETURN_REPORT_MIN_IMAGES,
    build_side_by_side_comparison,
    extract_fuel,
    extract_return_image_value,
    iso,
    merge_return_note,
    normalize_images,
    parse_number,
    utc_now_naive,
    validate_return_images,
)

_DISALLOWED_RETURN_STATUSES = {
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
    "Hoàn tất",
    "Hoàn thành",
    "Completed",
}


def ensure_return_report_tables() -> None:
    """Đảm bảo bảng biên bản giao/nhận đã tồn tại khi khởi động ứng dụng."""
    try:
        HandoverRecord.__table__.create(bind=engine, checkfirst=True)
        HandoverReport.__table__.create(bind=engine, checkfirst=True)
    except Exception as exc:
        print(f"[FR-28] Warning: Could not ensure return report tables: {exc}")


def _build_return_schema(raw_payload: Dict[str, Any]) -> ReturnReportCreateSchema:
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
        return ReturnReportCreateSchema.model_validate(data)
    except ValidationError as exc:
        message = (
            exc.errors()[0].get("msg", "Dữ liệu biên bản nhận lại xe không hợp lệ.")
            if exc.errors()
            else "Dữ liệu biên bản nhận lại xe không hợp lệ."
        )
        if message.startswith("Value error, "):
            message = message[len("Value error, "):]
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


def _get_or_create_in_handover(db: Session, order: Order, staff_id: int, now: Any) -> HandoverRecord:
    record = (
        db.query(HandoverRecord)
        .filter(
            HandoverRecord.order_id == order.order_id,
            HandoverRecord.handover_in_out == RETURN_REPORT_DIRECTION_IN,
        )
        .first()
    )
    if not record:
        record = HandoverRecord(
            order_id=order.order_id,
            staff_id=staff_id,
            handover_type="Biên bản nhận lại xe",
            handover_in_out=RETURN_REPORT_DIRECTION_IN,
            staff_confirmed=True,
            staff_confirmed_at=now,
            customer_confirmed=False,
            handover_at=now,
        )
        db.add(record)
        db.flush()
    else:
        record.staff_id = staff_id
        record.handover_type = record.handover_type or "Biên bản nhận lại xe"
        record.handover_at = record.handover_at or now
        record.staff_confirmed = True
        record.staff_confirmed_at = record.staff_confirmed_at or now
    return record


def _persist_return_report(
    db: Session,
    order: Order,
    staff: User,
    images: List[Dict[str, Any]],
    mileage_km: float,
    fuel_percent: Optional[float],
    fuel_label: Any,
    note: Any,
) -> HandoverReport:
    now = utc_now_naive()
    record = _get_or_create_in_handover(db, order, staff.user_id, now)
    record.condition_note = merge_return_note(
        record.condition_note,
        mileage_km,
        fuel_label if fuel_label is not None else fuel_percent,
        note,
    )

    report = (
        db.query(HandoverReport)
        .filter(
            HandoverReport.order_id == order.order_id,
            HandoverReport.direction == RETURN_REPORT_DIRECTION_IN,
        )
        .order_by(HandoverReport.report_id.desc())
        .first()
    )
    if not report:
        report = HandoverReport(
            order_id=order.order_id,
            direction=RETURN_REPORT_DIRECTION_IN,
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

    # Chỉ thay thế ảnh biên bản nhận lại, giữ nguyên ảnh minh chứng phí phát sinh (nếu có).
    (
        db.query(Image)
        .filter(
            Image.handover_id == record.handover_id,
            Image.img_type != "surcharge_evidence",
        )
        .delete(synchronize_session=False)
    )
    for image in images:
        db.add(
            Image(
                handover_id=record.handover_id,
                vehicle_id=order.vehicle_id,
                img_url=image["url"],
                img_type=image.get("angle") or "return",
                upload_at=now,
            )
        )
    db.commit()
    db.refresh(report)
    return report


def serialize_return_report(report: HandoverReport, record: Optional[HandoverRecord] = None) -> Dict[str, Any]:
    """Chuẩn hoá biên bản nhận lại xe theo cùng cấu trúc với biên bản giao xe."""
    data = serialize_report(report, record)
    data["handover_type"] = "Biên bản nhận lại xe"
    data["handover_in_out"] = RETURN_REPORT_DIRECTION_IN
    data["direction"] = RETURN_REPORT_DIRECTION_IN
    data["return_at"] = data.get("handover_at")
    data["is_valid"] = bool(
        data.get("mileage_km") is not None
        and data.get("fuel_percent") is not None
        and len(data.get("images") or []) >= RETURN_REPORT_MIN_IMAGES
    )
    return data


def _load_latest_report_and_images(
    db: Session,
    order_id: int,
    direction: str,
) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], Optional[HandoverRecord]]:
    report = (
        db.query(HandoverReport)
        .filter(
            HandoverReport.order_id == order_id,
            HandoverReport.direction == direction,
        )
        .order_by(HandoverReport.report_id.desc())
        .first()
    )
    record = (
        db.query(HandoverRecord)
        .filter(
            HandoverRecord.order_id == order_id,
            HandoverRecord.handover_in_out == direction,
        )
        .order_by(HandoverRecord.handover_id.desc())
        .first()
    )
    if report:
        serialized = (
            serialize_return_report(report, record)
            if direction == RETURN_REPORT_DIRECTION_IN
            else serialize_report(report, record)
        )
        return serialized, list(serialized.get("images") or []), record

    # Fallback cho đơn cũ chỉ có ảnh trong bảng images gắn với handover_records.
    if record:
        db_images = (
            db.query(Image)
            .filter(
                Image.handover_id == record.handover_id,
                Image.img_type != "surcharge_evidence",
            )
            .order_by(Image.image_id.asc())
            .all()
        )
        fallback_images = [
            {"url": img.img_url, "angle": img.img_type}
            for img in db_images
            if img.img_url
        ]
        return None, fallback_images, record

    return None, [], None


def _serialize_return_confirmation(record: Optional[HandoverRecord]) -> Dict[str, Any]:
    staff_ok = bool(record.staff_confirmed) if record else False
    customer_ok = bool(record.customer_confirmed) if record else False
    both_ok = staff_ok and customer_ok
    if both_ok:
        waiting_for = None
    elif staff_ok and not customer_ok:
        waiting_for = "customer"
    elif customer_ok and not staff_ok:
        waiting_for = "staff"
    else:
        waiting_for = "both"
    return {
        "handover_id": record.handover_id if record else None,
        "staff_confirmed": staff_ok,
        "staff_confirmed_at": iso(record.staff_confirmed_at) if record else None,
        "customer_confirmed": customer_ok,
        "customer_confirmed_at": iso(record.customer_confirmed_at) if record else None,
        "both_confirmed": both_ok,
        "waiting_for": waiting_for,
    }


def get_handover_return_comparison(db: Session, order: Order) -> Dict[str, Any]:
    """Hiển thị song song ảnh lúc giao và lúc nhận lại (kèm chênh lệch km/xăng) để hai bên đối chiếu."""
    handover_data, handover_images, _ = _load_latest_report_and_images(
        db, order.order_id, HANDOVER_REPORT_DIRECTION_OUT
    )
    return_data, return_images, in_record = _load_latest_report_and_images(
        db, order.order_id, RETURN_REPORT_DIRECTION_IN
    )

    pairs = build_side_by_side_comparison(handover_images, return_images)

    out_km = handover_data.get("mileage_km") if handover_data else None
    in_km = return_data.get("mileage_km") if return_data else None
    out_fuel = handover_data.get("fuel_percent") if handover_data else None
    in_fuel = return_data.get("fuel_percent") if return_data else None

    mileage_diff = round(in_km - out_km, 2) if out_km is not None and in_km is not None else None
    fuel_diff = round(in_fuel - out_fuel, 2) if out_fuel is not None and in_fuel is not None else None

    return {
        "order_id": order.order_id,
        "order_status": order.order_status,
        "has_handover_report": bool(handover_data or handover_images),
        "has_return_report": bool(return_data or return_images),
        "ready_for_comparison": bool((handover_data or handover_images) and (return_data or return_images)),
        "handover_report": handover_data,
        "return_report": return_data,
        "handover_images": handover_images,
        "return_images": return_images,
        "comparison_pairs": pairs,
        "side_by_side": pairs,
        "metrics_comparison": {
            "handover_mileage_km": out_km,
            "return_mileage_km": in_km,
            "mileage_diff_km": mileage_diff,
            "handover_fuel_percent": out_fuel,
            "return_fuel_percent": in_fuel,
            "fuel_diff_percent": fuel_diff,
            "handover_fuel_level": handover_data.get("fuel_level") if handover_data else None,
            "return_fuel_level": return_data.get("fuel_level") if return_data else None,
            "handover_at": handover_data.get("handover_at") if handover_data else None,
            "return_at": return_data.get("return_at") if return_data else None,
        },
        "return_confirmation": _serialize_return_confirmation(in_record),
    }


def create_return_report(
    db: Session,
    order: Order,
    staff: User,
    role_ids: Set[int],
    raw_payload: Dict[str, Any],
    file_items: Optional[List[Tuple[str, Any]]] = None,
    form_values: Optional[List[Tuple[str, Any]]] = None,
) -> Dict[str, Any]:
    """Nhân viên lập biên bản nhận lại xe theo cùng quy trình với biên bản giao xe."""
    authorize_staff(db, order, staff, role_ids)
    if str(order.order_status or "") in _DISALLOWED_RETURN_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Không thể lập biên bản nhận lại xe cho đơn ở trạng thái '{order.order_status}'.",
        )

    schema = _build_return_schema(raw_payload)
    images = normalize_images(extract_return_image_value(raw_payload), file_items, form_values)
    validate_return_images(images)

    mileage_km = parse_number(schema.mileage_km)
    if mileage_km is None or mileage_km < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Số ki-lô-mét lúc nhận lại là bắt buộc và phải là số không âm.",
        )

    fuel_percent, fuel_label = extract_fuel(schema.fuel_level)
    if fuel_label is None and fuel_percent is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mức xăng lúc nhận lại là bắt buộc.",
        )

    report = _persist_return_report(
        db=db,
        order=order,
        staff=staff,
        images=images,
        mileage_km=mileage_km,
        fuel_percent=fuel_percent,
        fuel_label=fuel_label,
        note=schema.note,
    )
    record = db.query(HandoverRecord).filter(HandoverRecord.handover_id == report.handover_id).first()
    data = serialize_return_report(report, record)
    data["comparison"] = get_handover_return_comparison(db, order)
    return data


def get_return_report(db: Session, order: Order) -> Dict[str, Any]:
    """Xem lại biên bản nhận lại xe kèm dữ liệu đối chiếu song song giao - nhận."""
    reports = (
        db.query(HandoverReport)
        .filter(
            HandoverReport.order_id == order.order_id,
            HandoverReport.direction == RETURN_REPORT_DIRECTION_IN,
        )
        .order_by(HandoverReport.report_id.desc())
        .all()
    )
    serialized: List[Dict[str, Any]] = []
    for report in reports:
        record = db.query(HandoverRecord).filter(HandoverRecord.handover_id == report.handover_id).first()
        serialized.append(serialize_return_report(report, record))

    data = dict(serialized[0]) if serialized else {
        "report_id": None,
        "handover_id": None,
        "order_id": order.order_id,
        "direction": RETURN_REPORT_DIRECTION_IN,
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
    data["comparison"] = get_handover_return_comparison(db, order)
    return data


def confirm_return_comparison(
    db: Session,
    order: Order,
    actor_user: User,
    role_ids: Set[int],
    actor_side: str,
    condition_note: Optional[str] = None,
) -> Dict[str, Any]:
    """Cho phép hai bên (nhân viên và khách thuê) xác nhận sau khi đối chiếu ảnh giao - nhận."""
    if actor_side == "staff":
        authorize_staff(db, order, actor_user, role_ids)
    elif actor_side == "customer":
        if order.renter_id != actor_user.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Chỉ chính chủ đơn thuê mới có quyền xác nhận đối chiếu trả xe.",
            )
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Loại xác nhận không hợp lệ.")

    record = (
        db.query(HandoverRecord)
        .filter(
            HandoverRecord.order_id == order.order_id,
            HandoverRecord.handover_in_out == RETURN_REPORT_DIRECTION_IN,
        )
        .order_by(HandoverRecord.handover_id.desc())
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Chưa có biên bản nhận lại xe để đối chiếu xác nhận.",
        )

    now = utc_now_naive()
    if actor_side == "staff":
        record.staff_id = actor_user.user_id
        record.staff_confirmed = True
        record.staff_confirmed_at = record.staff_confirmed_at or now
        if condition_note and condition_note.strip():
            prefix = f"NV: {condition_note.strip()}"
            record.condition_note = f"{record.condition_note} | {prefix}"[:255] if record.condition_note else prefix[:255]
    else:
        record.customer_confirmed = True
        record.customer_confirmed_at = record.customer_confirmed_at or now
        if condition_note and condition_note.strip():
            prefix = f"Khách: {condition_note.strip()}"
            record.condition_note = f"{record.condition_note} | {prefix}"[:255] if record.condition_note else prefix[:255]

    db.commit()
    db.refresh(record)
    return get_handover_return_comparison(db, order)


__all__ = [
    "authorize_staff",
    "authorize_viewer",
    "confirm_return_comparison",
    "create_return_report",
    "ensure_return_report_tables",
    "get_handover_return_comparison",
    "get_order_or_404",
    "get_return_report",
    "serialize_return_report",
]
