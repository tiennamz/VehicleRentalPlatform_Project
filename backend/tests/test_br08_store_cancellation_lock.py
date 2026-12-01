from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

from fastapi import HTTPException
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.database import Base
from app.main import app
from app.models.city import City
from app.models.order import Order
from app.models.price_table import PriceTable
from app.models.role import Role
from app.models.store import Store
from app.models.store_suspension import StoreSuspension
from app.models.user import User
from app.models.user_role import UserRole
from app.models.vehicle import Vehicle
from app.routers.store_suspension_routers import (
    evaluate_all_stores_endpoint,
    get_store_cancellation_status_endpoint,
    store_cancel_order_endpoint,
    unlock_store_endpoint,
)
from app.schemas.store_suspension_schemas import StoreCancelOrderSchema, StoreUnlockSchema
from app.services.store_suspension_services import (
    ensure_store_not_locked,
    evaluate_all_stores_br08,
    evaluate_store_cancellation_br08,
    is_store_temporarily_locked,
    list_suspended_stores,
    store_cancel_order_with_br08,
    unlock_store_suspension,
)
from dependencies.middleware import RoleID


def _setup_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    db.add_all([
        Role(role_id=1, role_name="Admin", description="Admin"),
        Role(role_id=2, role_name="Khách hàng", description="Customer"),
        Role(role_id=3, role_name="Nhân viên", description="Staff"),
        Role(role_id=4, role_name="Chủ cửa hàng", description="Store Owner"),
    ])
    db.add(City(city_id=1, city_name="Đà Nẵng"))

    admin = User(user_id=1, fullname="Admin", email="admin@vrp.vn", phone_number="0900000001")
    owner1 = User(user_id=10, fullname="Chủ Cửa Hàng A", email="owner_a@vrp.vn", phone_number="0901000010")
    owner2 = User(user_id=11, fullname="Chủ Cửa Hàng B", email="owner_b@vrp.vn", phone_number="0901000011")
    renter = User(user_id=20, fullname="Khách Thuê", email="khach@vrp.vn", phone_number="0909000020")
    db.add_all([admin, owner1, owner2, renter])
    db.flush()

    db.add_all([
        UserRole(user_id=1, role_id=RoleID.ADMIN),
        UserRole(user_id=10, role_id=RoleID.STORE_OWNER),
        UserRole(user_id=11, role_id=RoleID.STORE_OWNER),
        UserRole(user_id=20, role_id=RoleID.CUSTOMER),
    ])

    store1 = Store(store_id=100, owner_id=10, city_id=1, store_name="VRP Đà Nẵng", status="Đã duyệt")
    store2 = Store(store_id=101, owner_id=11, city_id=1, store_name="VRP Hội An", status="Đã duyệt")
    vehicle1 = Vehicle(
        vehicle_id=200,
        store_id=100,
        brand="Honda",
        model="Vision",
        license_plate="43A1-55555",
        type="Xe tay ga",
        status="Sẵn sàng",
    )
    vehicle2 = Vehicle(
        vehicle_id=201,
        store_id=101,
        brand="Yamaha",
        model="Janus",
        license_plate="43A1-66666",
        type="Xe tay ga",
        status="Sẵn sàng",
    )
    price1 = PriceTable(price_id=300, vehicle_id=200, amount=Decimal("150000.00"))
    price2 = PriceTable(price_id=301, vehicle_id=201, amount=Decimal("140000.00"))
    db.add_all([store1, store2, vehicle1, vehicle2, price1, price2])
    db.commit()

    return db, {"admin": admin, "owner1": owner1, "owner2": owner2, "renter": renter}


def _seed_order(
    db,
    *,
    vehicle_id: int = 200,
    price_id: int = 300,
    order_status: str = "Hoàn tất",
    days_ago: int = 5,
    rejection_reason: str = None,
    cancel_reason: str = None,
    now: datetime = None,
) -> Order:
    ref = (now or datetime.now(timezone.utc)).replace(tzinfo=None)
    event_time = ref - timedelta(days=days_ago)
    order = Order(
        renter_id=20,
        vehicle_id=vehicle_id,
        price_id=price_id,
        start_time=event_time + timedelta(days=1),
        end_time=event_time + timedelta(days=2),
        delivery_method="Nhận tại cửa hàng",
        rental_amount=Decimal("150000.00"),
        delivery_fee=Decimal("0.00"),
        deposit_amount=Decimal("150000.00"),
        remaining_amount=Decimal("0.00"),
        total_amount=Decimal("150000.00"),
        order_status=order_status,
        created_at=event_time,
        store_responded_at=event_time if order_status == "Cửa hàng từ chối" else None,
        cancelled_at=event_time if order_status == "Đã hủy" else None,
        rejection_reason=rejection_reason,
        cancel_reason=cancel_reason,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def test_br08_exact_20_percent_not_locked_but_over_20_percent_locks_store():
    db, users = _setup_db()
    now = datetime(2026, 12, 1, 10, 0, 0)

    # 4 đơn hoàn tất + 1 đơn cửa hàng từ chối trong 30 ngày => 1/5 = 20.00% (chưa vượt 20%)
    for d in (2, 4, 6, 8):
        _seed_order(db, order_status="Hoàn tất", days_ago=d, now=now)
    _seed_order(db, order_status="Cửa hàng từ chối", days_ago=3, rejection_reason="Xe bảo trì", now=now)

    # Đơn khách tự hủy KHÔNG tính vào tỷ lệ hủy do cửa hàng (tổng đơn vẫn tăng: 1/6 = 16.67%)
    _seed_order(db, order_status="Đã hủy", days_ago=5, cancel_reason="Khách đổi lịch", now=now)

    # Đơn cửa hàng từ chối từ 45 ngày trước nằm ngoài cửa sổ 30 ngày gần nhất -> không tính
    _seed_order(db, order_status="Cửa hàng từ chối", days_ago=45, rejection_reason="Quá hạn 30d", now=now)

    res_ok = evaluate_store_cancellation_br08(db, store_id=100, now_utc=now)
    assert res_ok["is_temporarily_locked"] is False
    assert res_ok["metrics"]["total_orders"] == 6
    assert res_ok["metrics"]["store_cancelled_orders"] == 1
    assert res_ok["metrics"]["customer_cancelled_orders"] == 1
    assert res_ok["metrics"]["cancel_rate_percent"] == 16.67

    # Thêm 1 đơn cửa hàng hủy nữa qua store_cancel_order_with_br08 => 2/7 = 28.57% (> 20%) -> TẠM KHÓA!
    pending_order = _seed_order(db, order_status="Chờ cửa hàng xác nhận", days_ago=1, now=now)
    cancel_res = store_cancel_order_with_br08(
        db=db,
        order_id=pending_order.order_id,
        actor_user=users["owner1"],
        role_ids={RoleID.STORE_OWNER},
        reason="Không đủ xe giao cho khách",
        now_utc=now,
    )
    assert cancel_res["order_status"] == "Cửa hàng từ chối"
    eval_locked = cancel_res["br08_evaluation"]
    assert eval_locked["is_temporarily_locked"] is True
    assert eval_locked["lock_status"] == "Tạm khóa"
    assert eval_locked["metrics"]["store_cancelled_orders"] == 2
    assert eval_locked["metrics"]["total_orders"] == 7
    assert eval_locked["metrics"]["cancel_rate_percent"] == 28.57
    assert is_store_temporarily_locked(db, 100) is True

    with pytest.raises(HTTPException) as exc_locked:
        ensure_store_not_locked(db, 100)
    assert exc_locked.value.status_code == 423

    # Admin mở khóa -> gian hàng không còn bị khóa khi không có đơn hủy mới
    unlocked = unlock_store_suspension(db, store_id=100, admin_user=users["admin"], unlock_reason="Đã nhắc nhở cửa hàng", now_utc=now + timedelta(minutes=5))
    assert unlocked["is_temporarily_locked"] is False
    assert unlocked["lock_status"] == "Đã duyệt"

    # Kiểm tra đánh giá tự động ngay sau mở khóa không khóa lại ngay cho các đơn cũ
    recheck = evaluate_store_cancellation_br08(db, store_id=100, auto_lock=True, now_utc=now + timedelta(minutes=10))
    assert recheck["is_temporarily_locked"] is False

    # Nếu cửa hàng tiếp tục hủy thêm đơn mới sau khi đã mở khóa -> khóa lại!
    another_order = _seed_order(db, order_status="Đã xác nhận", days_ago=0, now=now + timedelta(minutes=15))
    re_lock_res = store_cancel_order_with_br08(
        db=db,
        order_id=another_order.order_id,
        actor_user=users["owner1"],
        role_ids={RoleID.STORE_OWNER},
        reason="Hủy đơn sau khi đã xác nhận",
        now_utc=now + timedelta(minutes=20),
    )
    assert re_lock_res["br08_evaluation"]["is_temporarily_locked"] is True
    assert len(list_suspended_stores(db)) == 1
    db.close()


def test_br08_batch_scan_and_rbac_guards():
    db, users = _setup_db()
    now = datetime(2026, 12, 1, 10, 0, 0)

    # Store 100: 2/5 = 40% (>20%) -> bị khóa; Store 101: 1/5 = 20% (==20%) -> không bị khóa
    for _ in range(3):
        _seed_order(db, vehicle_id=200, price_id=300, order_status="Hoàn tất", days_ago=3, now=now)
    for _ in range(2):
        _seed_order(db, vehicle_id=200, price_id=300, order_status="Cửa hàng từ chối", days_ago=2, rejection_reason="Hết xe", now=now)

    for _ in range(4):
        _seed_order(db, vehicle_id=201, price_id=301, order_status="Hoàn tất", days_ago=3, now=now)
    _seed_order(db, vehicle_id=201, price_id=301, order_status="Cửa hàng từ chối", days_ago=2, rejection_reason="Hết xe", now=now)

    batch = evaluate_all_stores_br08(db, now_utc=now)
    assert batch["total_stores_checked"] == 2
    assert batch["locked_stores_count"] == 1
    by_id = {s["store_id"]: s for s in batch["stores"]}
    assert by_id[100]["is_temporarily_locked"] is True
    assert by_id[101]["is_temporarily_locked"] is False
    assert by_id[101]["metrics"]["cancel_rate_percent"] == 20.0

    # Chủ cửa hàng khác hoặc khách hàng không được hủy đơn của store 100 -> 403
    order_s1 = _seed_order(db, vehicle_id=200, price_id=300, order_status="Chờ cửa hàng xác nhận", days_ago=1, now=now)
    with pytest.raises(HTTPException) as exc_other_owner:
        store_cancel_order_with_br08(db, order_s1.order_id, users["owner2"], {RoleID.STORE_OWNER}, "Thử hủy hộ")
    assert exc_other_owner.value.status_code == 403

    with pytest.raises(HTTPException) as exc_cust:
        store_cancel_order_with_br08(db, order_s1.order_id, users["renter"], {RoleID.CUSTOMER}, "Khách thử hủy")
    assert exc_cust.value.status_code == 403
    db.close()


def test_br08_router_endpoints_registered_and_callable():
    route_paths = set(app.openapi()["paths"].keys())
    assert "/stores/{store_id}/cancellation-status" in route_paths
    assert "/api/stores/{store_id}/cancellation-status" in route_paths
    assert "/stores/orders/{order_id}/store-cancel" in route_paths
    assert "/stores/{store_id}/unlock" in route_paths
    assert "/stores/br08/evaluate-all" in route_paths
    assert "/stores/br08/suspended" in route_paths

    db, users = _setup_db()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    o1 = _seed_order(db, order_status="Chờ cửa hàng xác nhận", days_ago=1, now=now)
    o2 = _seed_order(db, order_status="Hoàn tất", days_ago=2, now=now)
    assert o2.order_id is not None

    req = SimpleNamespace(url=SimpleNamespace(path=f"/stores/orders/{o1.order_id}/store-cancel"))
    resp_cancel = store_cancel_order_endpoint(
        request=req,
        order_id=o1.order_id,
        payload=StoreCancelOrderSchema(reason="Xe gặp sự cố đột xuất"),
        db=db,
        actor=(users["owner1"], {RoleID.STORE_OWNER}),
    )
    assert resp_cancel.statusCode == 200
    assert resp_cancel.data["br08_evaluation"]["is_temporarily_locked"] is True

    resp_status = get_store_cancellation_status_endpoint(
        request=SimpleNamespace(url=SimpleNamespace(path="/stores/100/cancellation-status")),
        store_id=100,
        window_days=30,
        db=db,
        actor=(users["owner1"], {RoleID.STORE_OWNER}),
    )
    assert resp_status.data["is_temporarily_locked"] is True

    resp_unlock = unlock_store_endpoint(
        request=SimpleNamespace(url=SimpleNamespace(path="/stores/100/unlock")),
        store_id=100,
        payload=StoreUnlockSchema(unlock_reason="Đã xử lý"),
        current_user=users["admin"],
        db=db,
    )
    assert resp_unlock.data["is_temporarily_locked"] is False

    resp_batch = evaluate_all_stores_endpoint(
        request=SimpleNamespace(url=SimpleNamespace(path="/stores/br08/evaluate-all")),
        payload=None,
        current_user=users["admin"],
        db=db,
    )
    assert resp_batch.statusCode == 200
    db.close()
