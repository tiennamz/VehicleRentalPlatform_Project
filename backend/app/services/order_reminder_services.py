from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.models.order import Order
from app.models.notification import Notification


STATUS_CONFIRMED = "Đã xác nhận"
STATUS_ACTIVE_RENTAL = "Đang thuê"
REMINDER_WINDOW = timedelta(minutes=2)

def _now_utc_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _create_reminder(
    db: Session,
    order: Order,
    reminder_kind: str,
    event_time: datetime,
    now: datetime,
) -> bool:
    if order.renter_id is None:
        return False

    notification_type = (
        f"ORDER_{reminder_kind}_REMINDER_{order.order_id}"
    )

    existing = db.query(Notification).filter(
        Notification.user_id == order.renter_id,
        Notification.notification_type == notification_type,
    ).first()
    if existing:
        return False
    if reminder_kind == "PICKUP":
        title = "Nhắc nhở nhận xe"
        content = (
            f"Đơn thuê #{order.order_id} sắp đến giờ nhận xe. "
            f"Thời gian nhận xe: {event_time.strftime('%H:%M %d/%m/%Y')}."
        )
    else:
        title = "Nhắc nhở trả xe"
        content = (
            f"Đơn thuê #{order.order_id} sắp đến giờ trả xe. "
            f"Thời gian trả xe: {event_time.strftime('%H:%M %d/%m/%Y')}."
        )
    notification = Notification(
        user_id=order.renter_id,
        title=title,
        content=content,
        notification_type=notification_type,
        send_at=now,
    )
    db.add(notification)
    return True


def send_order_reminders(
    db: Session,
    now: datetime | None = None,
) -> dict:
    now = now or _now_utc_naive()
    window_end = now + timedelta(hours=2)
    window_start = window_end - REMINDER_WINDOW

    pickup_orders = db.query(Order).filter(
        Order.order_status == STATUS_CONFIRMED,
        Order.start_time > window_start,
        Order.start_time <= window_end,
        Order.renter_id.isnot(None),
    ).all()

    return_orders = db.query(Order).filter(
        Order.order_status == STATUS_ACTIVE_RENTAL,
        Order.end_time > window_start,
        Order.end_time <= window_end,
        Order.renter_id.isnot(None),
    ).all()

    pickup_count = 0
    return_count = 0

    for order in pickup_orders:
        if _create_reminder(
            db,
            order,
            "PICKUP",
            order.start_time,
            now,
        ):
            pickup_count += 1

    for order in return_orders:
        if _create_reminder(
            db,
            order,
            "RETURN",
            order.end_time,
            now,
        ):
            return_count += 1

    total = pickup_count + return_count

    if total:
        db.commit()

    return {
        "pickup": pickup_count,
        "return": return_count,
        "total": total,
    }
