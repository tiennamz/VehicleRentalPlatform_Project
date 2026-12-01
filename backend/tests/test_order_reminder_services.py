from datetime import datetime, timedelta

from app.models.user import User
from app.models.order import Order
from app.models.notification import Notification
from app.services.order_reminder_services import send_order_reminders


def create_user(db, suffix="1"):
    user = User(
        fullname="Test Customer",
        email=f"reminder{suffix}@example.com",
        phone_number=f"09000000{suffix.zfill(3)}",
    )
    db.add(user)
    db.flush()
    return user


def create_order(db, user, status, start_time, end_time):
    order = Order(
        renter_id=user.user_id,
        order_status=status,
        start_time=start_time,
        end_time=end_time,
    )
    db.add(order)
    db.flush()
    return order


def test_create_pickup_reminder(db_session):
    now = datetime(2026, 11, 30, 12, 0, 0)
    user = create_user(db_session)

    order = create_order(
        db_session,
        user,
        "Đã xác nhận",
        now + timedelta(hours=1, minutes=59),
        now + timedelta(days=1),
    )

    result = send_order_reminders(db_session, now)

    notification = db_session.query(Notification).filter(
        Notification.notification_type
        == f"ORDER_PICKUP_REMINDER_{order.order_id}"
    ).first()

    assert result["pickup"] == 1
    assert result["return"] == 0
    assert result["total"] == 1
    assert notification is not None
    assert notification.user_id == user.user_id
    assert notification.title == "Nhắc nhở nhận xe"


def test_create_return_reminder(db_session):
    now = datetime(2026, 11, 30, 12, 0, 0)
    user = create_user(db_session)

    order = create_order(
        db_session,
        user,
        "Đang thuê",
        now - timedelta(days=1),
        now + timedelta(hours=1, minutes=59),
    )

    result = send_order_reminders(db_session, now)

    notification = db_session.query(Notification).filter(
        Notification.notification_type
        == f"ORDER_RETURN_REMINDER_{order.order_id}"
    ).first()

    assert result["pickup"] == 0
    assert result["return"] == 1
    assert result["total"] == 1
    assert notification is not None
    assert notification.user_id == user.user_id
    assert notification.title == "Nhắc nhở trả xe"


def test_reminders_are_not_duplicated(db_session):
    now = datetime(2026, 11, 30, 12, 0, 0)
    user = create_user(db_session)

    order = create_order(
        db_session,
        user,
        "Đã xác nhận",
        now + timedelta(hours=1, minutes=59),
        now + timedelta(days=1),
    )

    first_result = send_order_reminders(db_session, now)
    second_result = send_order_reminders(db_session, now)

    notifications = db_session.query(Notification).filter(
        Notification.notification_type
        == f"ORDER_PICKUP_REMINDER_{order.order_id}"
    ).all()

    assert first_result["total"] == 1
    assert second_result["total"] == 0
    assert len(notifications) == 1


def test_ignore_orders_outside_reminder_conditions(db_session):
    now = datetime(2026, 11, 30, 12, 0, 0)
    user = create_user(db_session)

    create_order(
        db_session,
        user,
        "Đã hủy",
        now + timedelta(hours=1, minutes=59),
        now + timedelta(days=1),
    )

    create_order(
        db_session,
        user,
        "Đã xác nhận",
        now + timedelta(hours=2, minutes=5),
        now + timedelta(days=1),
    )

    create_order(
        db_session,
        user,
        "Đang thuê",
        now - timedelta(days=1),
        now + timedelta(hours=2, minutes=5),
    )

    result = send_order_reminders(db_session, now)

    assert result["pickup"] == 0
    assert result["return"] == 0
    assert result["total"] == 0

    assert db_session.query(Notification).count() == 0
