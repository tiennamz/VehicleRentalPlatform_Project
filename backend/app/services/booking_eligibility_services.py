from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import math
from typing import Optional, List, Sequence, Dict, Any
from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.drivers_license import DriverLicense
from app.models.vehicle import Vehicle
from app.models.price_table import PriceTable
from app.models.order import Order
from app.models.transaction import Transaction
from app.models.system_config import SystemConfig
from app.schemas.booking_eligibility_schemas import (
    calculate_age,
    UserProfileUpdateSchema,
    DriverLicenseSubmitSchema,
    OrderCalculateRequestSchema,
    OrderCreateSchema,
)
from app.schemas.vehicle_search_schemas import VehicleSearchItem
from app.services.delivery_services import calculate_and_validate_delivery_fee
from app.services.vehicle_search_services import search_and_sort_vehicles

DEPOSIT_RATE_DEFAULT = Decimal("40")
DEPOSIT_MIN_VND = Decimal("200000.00")
DEPOSIT_MAX_VND = Decimal("1000000.00")
INACTIVE_ORDER_STATUSES = {
    "Đã hủy",
    "Hoàn thành",
    "Cửa hàng từ chối",
    "Từ chối",
    "Cancelled",
    "Completed",
    "Rejected",
}
AVAILABLE_VEHICLE_STATUSES = {"Sẵn sàng", "Available"}


MOTORBIKE_TYPES = {"Xe tay ga", "Xe số", "Xe máy", "Xe điện"}
CAR_TYPES = {"Ô tô 4 chỗ", "Ô tô 7 chỗ", "Ô tô 16 chỗ", "Ô tô", "Xe ô tô"}

MOTORBIKE_LICENSES = {"A1", "A"}
CAR_LICENSES = {"B", "B1", "B2", "C", "D", "E"}


def get_utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def validate_user_age_18_plus(dob: Optional[date]) -> int:
    """
    Kiểm tra người dùng có ngày sinh hợp lệ và từ đủ 18 tuổi trở lên hay không.
    """
    if dob is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản chưa cập nhật ngày sinh. Vui lòng cập nhật hồ sơ cá nhân (yêu cầu từ đủ 18 tuổi).",
        )
    today = date.today()
    if dob > today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ngày sinh không hợp lệ (lớn hơn ngày hiện tại).",
        )
    age = calculate_age(dob, today=today)
    if age < 18:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Người dùng chưa đủ 18 tuổi (hiện tại {age} tuổi), không đủ điều kiện thuê xe.",
        )
    return age


def _is_car_vehicle_type(vehicle_type: Optional[str]) -> bool:
    if not vehicle_type:
        return False
    lowered = vehicle_type.strip().lower()
    return vehicle_type in CAR_TYPES or "ô tô" in lowered or "o to" in lowered


def _is_motorbike_vehicle_type(vehicle_type: Optional[str]) -> bool:
    if not vehicle_type:
        return False
    lowered = vehicle_type.strip().lower()
    return (
        vehicle_type in MOTORBIKE_TYPES
        or "xe máy" in lowered
        or "tay ga" in lowered
        or "xe số" in lowered
        or "xe điện" in lowered
    )


def check_license_compatibility(vehicle_type: Optional[str], license_class: Optional[str]) -> bool:
    """
    Kiểm tra hạng giấy phép lái xe có phù hợp với loại phương tiện hay không.
    - Xe máy (Xe tay ga, Xe số, Xe điện): cần bằng A1 hoặc A.
    - Ô tô (4 chỗ, 7 chỗ, 16 chỗ): cần bằng B trở lên (B, B1, B2, C, D, E).
    """
    if not vehicle_type or not license_class:
        return False
    normalized_class = license_class.strip().upper()
    if _is_motorbike_vehicle_type(vehicle_type):
        return normalized_class in MOTORBIKE_LICENSES
    if _is_car_vehicle_type(vehicle_type):
        return normalized_class in CAR_LICENSES
    return True


def update_user_profile(
    db: Session,
    user_id: int,
    profile_data: UserProfileUpdateSchema,
) -> User:
    """
    Cập nhật thông tin hồ sơ cá nhân (Họ tên, ngày sinh >= 18 tuổi, địa chỉ, SĐT).
    """
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy người dùng với ID {user_id}",
        )

    validate_user_age_18_plus(profile_data.date_of_birth)

    user.fullname = profile_data.fullname
    user.date_of_birth = profile_data.date_of_birth
    user.address = profile_data.address
    if profile_data.phone_number is not None:
        cleaned_phone = profile_data.phone_number.strip()
        user.phone_number = cleaned_phone if cleaned_phone else None

    try:
        db.commit()
        db.refresh(user)
        return user
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể cập nhật hồ sơ cá nhân: {str(e)}",
        )


def submit_driver_license(
    db: Session,
    user_id: int,
    license_data: DriverLicenseSubmitSchema,
) -> DriverLicense:
    """
    Người dùng nộp hoặc cập nhật hồ sơ Giấy phép lái xe (chuyển sang trạng thái 'Đang chờ').
    Yêu cầu người dùng phải từ đủ 18 tuổi trở lên.
    """
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy người dùng với ID {user_id}",
        )

    validate_user_age_18_plus(user.date_of_birth)

    license_record = db.query(DriverLicense).filter(DriverLicense.user_id == user_id).first()
    if license_record:
        license_record.license_number = license_data.license_number
        license_record.license_class = license_data.license_class
        license_record.issue_date = license_data.issue_date.replace(tzinfo=None)
        license_record.expiry_date = license_data.expiry_date.replace(tzinfo=None)
        license_record.verification_status = "Đang chờ"
        license_record.rejected_reason = None
        license_record.verified_at = None
        license_record.verified_by = None
    else:
        license_record = DriverLicense(
            user_id=user_id,
            license_number=license_data.license_number,
            license_class=license_data.license_class,
            issue_date=license_data.issue_date.replace(tzinfo=None),
            expiry_date=license_data.expiry_date.replace(tzinfo=None),
            verification_status="Đang chờ",
        )
        db.add(license_record)

    try:
        db.commit()
        db.refresh(license_record)
        return license_record
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể lưu thông tin giấy phép lái xe: {str(e)}",
        )


def search_vehicles(
    db: Session,
    vehicle_type: Optional[Sequence[str] | str] = None,
    brand: Optional[Sequence[str] | str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    delivery_method: Optional[Sequence[str] | str] = None,
    min_rating: Optional[float] = None,
    city: Optional[str] = None,
    city_id: Optional[int] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    user_lat: Optional[float] = None,
    user_lng: Optional[float] = None,
    max_distance_km: Optional[float] = None,
    sort_by: Optional[str] = "default",
    sort_order: Optional[str] = None,
    status_filter: Optional[str] = None,
    user_id: Optional[int] = None,
) -> List[VehicleSearchItem]:
    """
    Tìm kiếm danh sách phương tiện.
    Theo đặc tả TF13D97 (TC33): Tài khoản chưa nộp hoặc chưa duyệt GPLX
    vẫn được phép tìm kiếm và xem danh sách xe bình thường.
    """
    return search_and_sort_vehicles(
        db=db,
        vehicle_type=vehicle_type,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        delivery_method=delivery_method,
        min_rating=min_rating,
        city=city,
        city_id=city_id,
        start_time=start_time,
        end_time=end_time,
        user_lat=user_lat,
        user_lng=user_lng,
        max_distance_km=max_distance_km,
        sort_by=sort_by,
        sort_order=sort_order,
        status_filter=status_filter,
        user_id=user_id,
    )


def _get_deposit_rate(db: Session) -> Decimal:
    row = db.query(SystemConfig).filter(SystemConfig.config_key == "deposit_rate").first()
    if row and row.config_value:
        try:
            rate = Decimal(str(row.config_value).strip())
            if Decimal("0") < rate <= Decimal("100"):
                return rate
        except Exception:
            pass
    return DEPOSIT_RATE_DEFAULT


def calculate_deposit_br03(db: Session, total_amount: Decimal) -> Dict[str, Any]:
    """
    Tính tiền cọc đơn thuê:
    - Mặc định 40% tổng tiền đơn thuê (hoặc theo cấu hình deposit_rate).
    """
    total = Decimal(str(total_amount)).quantize(Decimal("0.01"))
    if total <= Decimal("0.00"):
        return {
            "deposit_rate": _get_deposit_rate(db),
            "deposit_min": DEPOSIT_MIN_VND,
            "deposit_max": DEPOSIT_MAX_VND,
            "deposit_amount": Decimal("0.00"),
            "remaining_amount": Decimal("0.00"),
            "deposit_rule_note": "Không phát sinh tiền cọc",
        }

    rate = _get_deposit_rate(db)
    deposit = (total * rate / Decimal("100")).quantize(Decimal("0.01"))
    rule_note = f"{rate}% tổng tiền đơn thuê"

    remaining = (total - deposit).quantize(Decimal("0.01"))
    return {
        "deposit_rate": rate,
        "deposit_min": DEPOSIT_MIN_VND,
        "deposit_max": DEPOSIT_MAX_VND,
        "deposit_amount": deposit,
        "remaining_amount": remaining,
        "deposit_rule_note": rule_note,
    }


def calculate_order_pricing(
    db: Session,
    calc_req: OrderCalculateRequestSchema,
) -> Dict[str, Any]:
    """
    Tính trước đầy đủ chi phí đơn thuê: tiền thuê, phí giao nhận, tổng tiền,
    tiền cọc theo BR-03 và số tiền trả khi nhận xe.
    """
    vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == calc_req.vehicle_id).first()
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy phương tiện với ID {calc_req.vehicle_id}",
        )

    delivery_info = calculate_and_validate_delivery_fee(
        db=db,
        delivery_method=calc_req.delivery_method,
        delivery_distance_km=calc_req.delivery_distance_km,
        delivery_address=calc_req.delivery_address,
    )

    price_record = None
    if calc_req.price_id:
        price_record = db.query(PriceTable).filter(PriceTable.price_id == calc_req.price_id).first()
    if not price_record:
        price_record = (
            db.query(PriceTable)
            .filter(PriceTable.vehicle_id == vehicle.vehicle_id)
            .order_by(PriceTable.price_id.desc())
            .first()
        )

    start_naive = calc_req.start_time.astimezone().replace(tzinfo=None) if calc_req.start_time.tzinfo else calc_req.start_time
    end_naive = calc_req.end_time.astimezone().replace(tzinfo=None) if calc_req.end_time.tzinfo else calc_req.end_time
    if start_naive <= datetime.now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thời gian nhận xe không được nằm trong quá khứ. Vui lòng chọn giờ từ hiện tại trở đi.",
        )
    if end_naive <= start_naive:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thời gian trả xe phải lớn hơn thời gian nhận xe.",
        )
    elapsed_seconds = round((end_naive - start_naive).total_seconds())
    duration_hours = max(1, math.ceil(elapsed_seconds / 3600))
    duration_days = max(1, math.ceil(elapsed_seconds / 86400))

    unit_amount = Decimal(str(price_record.amount)) if (price_record and price_record.amount) else Decimal("0.00")
    rental_amount = (unit_amount * Decimal(duration_hours)).quantize(Decimal("0.01"))
    delivery_fee = delivery_info["delivery_fee"]
    total_amount = (rental_amount + delivery_fee).quantize(Decimal("0.01"))
    br03 = calculate_deposit_br03(db, total_amount)

    return {
        "vehicle_id": vehicle.vehicle_id,
        "price_id": price_record.price_id if price_record else calc_req.price_id,
        "duration_hours": duration_hours,
        "duration_days": duration_days,
        "unit_price": unit_amount.quantize(Decimal("0.01")),
        "rental_amount": rental_amount,
        "delivery_method": delivery_info["delivery_method"],
        "delivery_address": delivery_info["delivery_address"],
        "delivery_distance_km": delivery_info["delivery_distance_km"],
        "delivery_fee": delivery_fee,
        "total_amount": total_amount,
        "deposit_rate": br03["deposit_rate"],
        "deposit_amount": br03["deposit_amount"],
        "remaining_amount": br03["remaining_amount"],
        "deposit_rule_note": br03["deposit_rule_note"],
    }


def get_order_by_id(db: Session, order_id: int) -> Order:
    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy đơn thuê với ID {order_id}",
        )
    return order


def create_rental_order(
    db: Session,
    order_data: OrderCreateSchema,
) -> Order:
    """
    Tạo đơn đặt xe (TF13D97 + Cấu hình giao nhận & tính phí giao xe + BR-03):
    1. Kiểm tra khách hàng tồn tại và đủ 18 tuổi trở lên.
    2. Kiểm tra khách hàng đã có GPLX và GPLX phải ở trạng thái 'Đã xác thực'.
    3. Kiểm tra GPLX còn thời hạn sử dụng & hạng GPLX phù hợp với loại xe.
    4. Kiểm tra trùng lịch đặt xe.
    5. Kiểm tra phương thức giao nhận, tính tiền thuê, phí giao, tiền cọc BR-03 và số tiền trả khi nhận xe.
    """
    renter = db.query(User).filter(User.user_id == order_data.renter_id).first()
    if not renter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy khách hàng với ID {order_data.renter_id}",
        )

    # 1. Kiểm tra từ đủ 18 tuổi
    validate_user_age_18_plus(renter.date_of_birth)

    # 2. Kiểm tra trạng thái duyệt Giấy phép lái xe
    license_record = db.query(DriverLicense).filter(DriverLicense.user_id == order_data.renter_id).first()
    if not license_record:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản chưa cập nhật giấy phép lái xe, không được phép tạo đơn thuê.",
        )

    if license_record.verification_status != "Đã xác thực":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Giấy phép lái xe chưa được duyệt (trạng thái hiện tại: {license_record.verification_status}), không được phép tạo đơn thuê.",
        )

    now_utc = get_utc_now()
    if license_record.expiry_date and license_record.expiry_date.replace(tzinfo=None) < now_utc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Giấy phép lái xe đã hết hạn, không được phép tạo đơn thuê.",
        )

    # 3. Kiểm tra xe và tính tương thích hạng bằng lái
    vehicle = (db.query(Vehicle).filter(Vehicle.vehicle_id == order_data.vehicle_id).with_for_update().first())
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy phương tiện với ID {order_data.vehicle_id}",
        )

    if not check_license_compatibility(vehicle.type, license_record.license_class):
        if _is_car_vehicle_type(vehicle.type):
            req_msg = "Thuê ô tô yêu cầu bằng lái hạng B trở lên (B1, B2, C...)."
        else:
            req_msg = "Thuê xe máy yêu cầu bằng lái hạng A1 hoặc A."
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Hạng giấy phép lái xe ({license_record.license_class}) không phù hợp để thuê '{vehicle.type}'. {req_msg}",
        )

    # 3b. Kiểm tra trạng thái vật lý của xe (chặn nếu xe đang thuê, đang bảo trì hoặc đã xóa)
    if vehicle.status is not None and vehicle.status not in AVAILABLE_VEHICLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Phương tiện hiện ở trạng thái '{vehicle.status}', không thể tạo đơn thuê.",
        )

    # 4. Kiểm tra thời gian hợp lệ & trùng lịch đặt xe
    start_naive = order_data.start_time.astimezone().replace(tzinfo=None) if order_data.start_time.tzinfo else order_data.start_time
    end_naive = order_data.end_time.astimezone().replace(tzinfo=None) if order_data.end_time.tzinfo else order_data.end_time
    if start_naive <= datetime.now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thời gian nhận xe không được nằm trong quá khứ. Vui lòng chọn giờ từ hiện tại trở đi.",
        )
    if end_naive <= start_naive:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thời gian trả xe phải lớn hơn thời gian nhận xe.",
        )
    conflict_order = (
        db.query(Order)
        .filter(
            Order.vehicle_id == vehicle.vehicle_id,
            or_(
                Order.order_status.is_(None),
                ~Order.order_status.in_(INACTIVE_ORDER_STATUSES),
            ),
            Order.start_time < end_naive,
            Order.end_time > start_naive,
        )
        .with_for_update()
        .first()
    )
    if conflict_order:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Xe đã có đơn đặt trong khoảng thời gian bạn chọn. Vui lòng chọn lịch khác.",
        )

    # 5. Tính tiền thuê, phí giao nhận, tiền cọc BR-03 & số tiền trả khi nhận xe
    pricing = calculate_order_pricing(
        db=db,
        calc_req=OrderCalculateRequestSchema(
            vehicle_id=order_data.vehicle_id,
            price_id=order_data.price_id,
            start_time=start_naive,
            end_time=end_naive,
            delivery_method=order_data.delivery_method,
            delivery_address=order_data.delivery_address,
            delivery_distance_km=order_data.delivery_distance_km,
        ),
    )

    from app.services.system_config_services import get_hold_time_minutes

    hold_minutes = get_hold_time_minutes(db)
    new_order = Order(
        renter_id=order_data.renter_id,
        vehicle_id=order_data.vehicle_id,
        price_id=pricing["price_id"],
        start_time=start_naive,
        end_time=end_naive,
        delivery_method=pricing["delivery_method"],
        delivery_address=pricing["delivery_address"],
        delivery_distance_km=pricing["delivery_distance_km"],
        delivery_fee=pricing["delivery_fee"],
        rental_amount=pricing["rental_amount"],
        deposit_amount=pricing["deposit_amount"],
        remaining_amount=pricing["remaining_amount"],
        total_amount=pricing["total_amount"],
        note=order_data.note,
        order_status="Chờ thanh toán",
        created_at=now_utc,
        confirmation_deadline=now_utc + timedelta(minutes=hold_minutes),
    )

    try:
        db.add(new_order)
        db.commit()
        db.refresh(new_order)
        return new_order
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể tạo đơn đặt xe: {str(e)}",
        )


ALLOWED_PAYMENT_METHODS = {"Tiền mặt", "Thẻ tín dụng", "Chuyển khoản ngân hàng"}


def _normalize_payment_method(raw_method: Optional[str]) -> str:
    if not raw_method:
        return "Chuyển khoản ngân hàng"
    cleaned = raw_method.strip()
    if cleaned in ALLOWED_PAYMENT_METHODS:
        return cleaned
    lower = cleaned.lower()
    if "thẻ" in lower or "card" in lower or "tín dụng" in lower:
        return "Thẻ tín dụng"
    if "tiền mặt" in lower or "cash" in lower:
        return "Tiền mặt"
    return "Chuyển khoản ngân hàng"


def pay_order_deposit(
    db: Session,
    order_id: int,
    user_id: int,
    payment_method: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Ghi nhận thanh toán tiền cọc vào DB (bảng transactions) và chuyển trạng thái đơn
    từ 'Chờ thanh toán' -> 'Chờ cửa hàng xác nhận' để hiển thị ở cả khách và cửa hàng.
    """
    from app.services.system_config_services import get_hold_time_minutes

    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy đơn thuê #{order_id}",
        )
    if order.renter_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền thanh toán cọc cho đơn thuê này.",
        )
    if order.order_status in INACTIVE_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Đơn thuê đang ở trạng thái '{order.order_status}', không thể thanh toán cọc.",
        )

    existing_txn = (
        db.query(Transaction)
        .filter(
            Transaction.order_id == order.order_id,
            Transaction.transaction_type == "Đặt cọc",
            Transaction.status == "Thành công",
        )
        .order_by(Transaction.transaction_id.desc())
        .first()
    )
    if existing_txn and order.order_status != "Chờ thanh toán":
        return {"order": order, "transaction": existing_txn}

    now_utc = get_utc_now()
    hold_minutes = get_hold_time_minutes(db)
    normalized_method = _normalize_payment_method(payment_method)
    txn_code = f"TXN-{order.order_id}-{int(now_utc.timestamp())}"

    txn = Transaction(
        order_id=order.order_id,
        transaction_code=txn_code,
        payment_method=normalized_method,
        amount=order.deposit_amount or Decimal("0.00"),
        transaction_type="Đặt cọc",
        status="Thành công",
        paid_at=now_utc,
    )
    order.order_status = "Đang thuê"
    order.confirmation_deadline = None

    try:
        db.add(txn)
        db.commit()
        db.refresh(order)
        db.refresh(txn)
        return {"order": order, "transaction": txn}
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể ghi nhận thanh toán cọc: {str(e)}",
        )


def get_vehicle_booked_slots(db: Session, vehicle_id: int) -> list[Dict[str, Any]]:
    """Trả về danh sách các khung giờ xe đã được đặt/đang thuê để khách tránh đặt trùng."""
    now_cutoff = get_utc_now() - timedelta(days=1)
    orders = (
        db.query(Order)
        .filter(
            Order.vehicle_id == vehicle_id,
            ~Order.order_status.in_(INACTIVE_ORDER_STATUSES),
            Order.end_time >= now_cutoff,
        )
        .order_by(Order.start_time.asc())
        .all()
    )
    return [
        {
            "order_id": o.order_id,
            "start_time": o.start_time.isoformat() if o.start_time else None,
            "end_time": o.end_time.isoformat() if o.end_time else None,
            "order_status": o.order_status,
        }
        for o in orders
    ]
