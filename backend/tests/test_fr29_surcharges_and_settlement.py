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
from app.models.order_surcharge import OrderSurcharge
from app.models.price_table import PriceTable
from app.models.role import Role
from app.models.store import Store
from app.models.transaction import Transaction
from app.models.user import User
from app.models.user_role import UserRole
from app.models.vehicle import Vehicle
from app.routers.order_surcharge_routers import (
    create_order_surcharge_endpoint,
    list_order_surcharges_endpoint,
    settle_order_endpoint,
)
from app.services.order_surcharge_services import (
    create_order_surcharge,
    delete_pending_surcharge,
    list_order_surcharges,
    settle_order_with_surcharges,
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

    owner1 = User(user_id=10, fullname="Chủ Cửa Hàng A", email="owner_a@vrp.vn", phone_number="0901000010")
    owner2 = User(user_id=11, fullname="Chủ Cửa Hàng B", email="owner_b@vrp.vn", phone_number="0901000011")
    staff = User(user_id=12, fullname="Nhân Viên Cửa Hàng A", email="staff_a@vrp.vn", phone_number="0901000012")
    renter = User(user_id=20, fullname="Khách Thuê", email="khach@vrp.vn", phone_number="0909000020")
    db.add_all([owner1, owner2, staff, renter])
    db.flush()

    db.add_all([
        UserRole(user_id=10, role_id=RoleID.STORE_OWNER),
        UserRole(user_id=11, role_id=RoleID.STORE_OWNER),
        UserRole(user_id=12, role_id=RoleID.STAFF),
        UserRole(user_id=20, role_id=RoleID.CUSTOMER),
    ])

    store1 = Store(store_id=100, owner_id=10, city_id=1, store_name="VRP Đà Nẵng", status="Đã duyệt")
    store2 = Store(store_id=101, owner_id=11, city_id=1, store_name="VRP Hội An", status="Đã duyệt")
    vehicle1 = Vehicle(
        vehicle_id=200,
        store_id=100,
        brand="Honda",
        model="Vision 2024",
        license_plate="43A1-33333",
        type="Xe tay ga",
        status="Đang thuê",
    )
    price1 = PriceTable(price_id=300, vehicle_id=200, amount=Decimal("150000.00"))
    db.add_all([store1, store2, vehicle1, price1])
    db.commit()

    return db, {
        "owner1": owner1,
        "owner2": owner2,
        "staff": staff,
        "renter": renter,
    }


def _seed_order(db, order_status: str = "Đang thuê") -> Order:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    order = Order(
        renter_id=20,
        vehicle_id=200,
        price_id=300,
        start_time=now - timedelta(days=2),
        end_time=now - timedelta(hours=2),
        delivery_method="Nhận tại cửa hàng",
        rental_amount=Decimal("300000.00"),
        delivery_fee=Decimal("0.00"),
        deposit_amount=Decimal("200000.00"),
        remaining_amount=Decimal("100000.00"),
        total_amount=Decimal("300000.00"),
        order_status=order_status,
        created_at=now - timedelta(days=3),
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


class _FakeRequest:
    def __init__(self, body_dict=None, path="/orders/1/surcharges"):
        self._body = body_dict or {}
        self.headers = {"content-type": "application/json"}
        self.url = SimpleNamespace(path=path)

    async def json(self):
        return self._body


def test_fr29_record_damage_and_late_surcharges_and_settle_order():
    db, users = _setup_db()
    order = _seed_order(db, order_status="Đang thuê")

    # 1. Ghi nhận phí hư hỏng kèm mô tả và ảnh minh chứng
    dmg = create_order_surcharge(
        db=db,
        order=order,
        staff=users["staff"],
        role_ids={RoleID.STAFF},
        raw_payload={
            "charge_type": "hư hỏng",
            "amount": 150000,
            "description": "Trầy xước ốp hông phải dài 15cm",
            "evidence_images": ["https://cdn.vrp.vn/evidence/scratch-1.jpg"],
        },
    )
    assert dmg["charge_type"] == "damage"
    assert dmg["charge_type_label"] == "Hư hỏng"
    assert dmg["amount"] == 150000.0
    assert dmg["image_count"] == 1
    assert dmg["status"] == "Chờ tất toán"

    # 2. Ghi nhận thêm phí trả trễ kèm mô tả và ảnh minh chứng
    late = create_order_surcharge(
        db=db,
        order=order,
        staff=users["staff"],
        role_ids={RoleID.STAFF},
        raw_payload={
            "charge_type": "trả trễ",
            "amount": "80.000đ",
            "description": "Khách trả xe trễ 2 giờ so với hợp đồng",
            "evidence_images": [
                {"url": "https://cdn.vrp.vn/evidence/clock-return.jpg", "angle": "dashboard"},
            ],
        },
    )
    assert late["charge_type"] == "late_return"
    assert late["amount"] == 80000.0

    summary = list_order_surcharges(db, order)
    assert summary["surcharge_count"] == 2
    assert summary["pending_count"] == 2
    assert summary["total_surcharge_amount"] == 230000.0
    assert summary["final_total_amount"] == 530000.0
    assert summary["deposit_deducted_amount"] == 200000.0
    assert summary["deposit_refund_amount"] == 0.0
    assert summary["extra_payable_beyond_deposit"] == 30000.0
    assert summary["net_settlement_amount"] == 330000.0

    # 3. Tất toán đơn thuê -> chốt phí phát sinh, cập nhật đơn & xe & transaction
    settled = settle_order_with_surcharges(
        db=db,
        order=order,
        staff=users["staff"],
        role_ids={RoleID.STAFF},
        raw_payload={"payment_method": "Chuyển khoản ngân hàng", "settlement_note": "Đã thu đủ phụ phí"},
    )
    assert settled["order_status"] == "Hoàn tất"
    assert settled["vehicle_status"] == "Sẵn sàng"
    assert settled["settled_count"] == 2
    assert settled["pending_count"] == 0
    assert settled["total_surcharge_amount"] == 230000.0
    assert settled["final_total_amount"] == 530000.0
    assert settled["transaction_id"] is not None

    db.refresh(order)
    assert order.order_status == "Hoàn tất"
    assert float(order.total_amount) == 530000.0
    tx = db.query(Transaction).filter(Transaction.order_id == order.order_id).first()
    assert tx is not None
    assert tx.transaction_type == "Tất toán đơn thuê"
    assert float(tx.amount) == 330000.0

    # 4. Sau khi đã tất toán, không được ghi nhận thêm phí phát sinh hay tất toán lại -> 409
    with pytest.raises(HTTPException) as exc_after_settle:
        create_order_surcharge(
            db=db,
            order=order,
            staff=users["staff"],
            role_ids={RoleID.STAFF},
            raw_payload={
                "charge_type": "damage",
                "amount": 50000,
                "description": "Phát sinh muộn",
                "evidence_images": ["https://cdn.vrp.vn/evidence/late.jpg"],
            },
        )
    assert exc_after_settle.value.status_code == 409

    with pytest.raises(HTTPException) as exc_resettling:
        settle_order_with_surcharges(db=db, order=order, staff=users["staff"], role_ids={RoleID.STAFF})
    assert exc_resettling.value.status_code == 409
    db.close()


def test_fr29_validation_delete_and_rbac_guards():
    db, users = _setup_db()
    order = _seed_order(db, order_status="Đang thuê")

    # Thiếu ảnh minh chứng -> 400
    with pytest.raises(HTTPException) as exc_no_img:
        create_order_surcharge(
            db=db,
            order=order,
            staff=users["staff"],
            role_ids={RoleID.STAFF},
            raw_payload={
                "charge_type": "damage",
                "amount": 100000,
                "description": "Móp chắn bùn trước",
                "evidence_images": [],
            },
        )
    assert exc_no_img.value.status_code == 400

    # Thiếu mô tả -> 400
    with pytest.raises(HTTPException) as exc_no_desc:
        create_order_surcharge(
            db=db,
            order=order,
            staff=users["staff"],
            role_ids={RoleID.STAFF},
            raw_payload={
                "charge_type": "damage",
                "amount": 100000,
                "description": "   ",
                "evidence_images": ["https://cdn.vrp.vn/evidence/1.jpg"],
            },
        )
    assert exc_no_desc.value.status_code == 400

    # Số tiền <= 0 -> 400
    with pytest.raises(HTTPException) as exc_bad_amount:
        create_order_surcharge(
            db=db,
            order=order,
            staff=users["staff"],
            role_ids={RoleID.STAFF},
            raw_payload={
                "charge_type": "late_return",
                "amount": 0,
                "description": "Trả trễ",
                "evidence_images": ["https://cdn.vrp.vn/evidence/1.jpg"],
            },
        )
    assert exc_bad_amount.value.status_code == 400

    # Khách hàng hoặc chủ cửa hàng khác không được ghi nhận phí -> 403
    with pytest.raises(HTTPException) as exc_cust:
        create_order_surcharge(
            db=db,
            order=order,
            staff=users["renter"],
            role_ids={RoleID.CUSTOMER},
            raw_payload={
                "charge_type": "damage",
                "amount": 50000,
                "description": "Test",
                "evidence_images": ["https://cdn.vrp.vn/evidence/1.jpg"],
            },
        )
    assert exc_cust.value.status_code == 403

    with pytest.raises(HTTPException) as exc_other_owner:
        create_order_surcharge(
            db=db,
            order=order,
            staff=users["owner2"],
            role_ids={RoleID.STORE_OWNER},
            raw_payload={
                "charge_type": "damage",
                "amount": 50000,
                "description": "Test",
                "evidence_images": ["https://cdn.vrp.vn/evidence/1.jpg"],
            },
        )
    assert exc_other_owner.value.status_code == 403

    # Tạo rồi xóa khoản phí trước khi tất toán
    created = create_order_surcharge(
        db=db,
        order=order,
        staff=users["owner1"],
        role_ids={RoleID.STORE_OWNER},
        raw_payload={
            "charge_type": "damage",
            "amount": 100000,
            "description": "Ghi nhầm",
            "evidence_images": ["https://cdn.vrp.vn/evidence/wrong.jpg"],
        },
    )
    after_del = delete_pending_surcharge(
        db=db,
        order=order,
        surcharge_id=created["surcharge_id"],
        staff=users["owner1"],
        role_ids={RoleID.STORE_OWNER},
    )
    assert after_del["surcharge_count"] == 0
    db.close()


def test_fr29_router_endpoints_registered_and_callable():
    route_paths = set(app.openapi()["paths"].keys())
    assert "/orders/{order_id}/surcharges" in route_paths
    assert "/api/orders/{order_id}/surcharges" in route_paths
    assert "/orders/{order_id}/settle" in route_paths
    assert "/api/orders/{order_id}/settle" in route_paths
    assert "/orders/{order_id}/surcharges/{surcharge_id}" in route_paths

    db, users = _setup_db()
    order = _seed_order(db, order_status="Đang thuê")

    # Gọi trực tiếp endpoint tạo phí phát sinh
    create_coro = create_order_surcharge_endpoint(
        request=_FakeRequest({
            "charge_type": "damage",
            "amount": 120000,
            "description": "Vỡ kính chiếu hậu trái",
            "evidence_images": ["https://cdn.vrp.vn/evidence/mirror.jpg"],
        }),
        order_id=order.order_id,
        db=db,
        actor=(users["staff"], {RoleID.STAFF}),
    )
    try:
        create_coro.send(None)
    except StopIteration as stop:
        create_resp = stop.value
    assert create_resp.statusCode == 200
    assert create_resp.data["amount"] == 120000.0

    # Khách hàng xem danh sách phí phát sinh
    list_resp = list_order_surcharges_endpoint(
        request=_FakeRequest(path=f"/orders/{order.order_id}/surcharges"),
        order_id=order.order_id,
        db=db,
        actor=(users["renter"], {RoleID.CUSTOMER}),
    )
    assert list_resp.statusCode == 200
    assert list_resp.data["total_surcharge_amount"] == 120000.0

    # Nhân viên tất toán đơn và chuyển xe sang Bảo trì
    settle_coro = settle_order_endpoint(
        request=_FakeRequest({"payment_method": "Tiền mặt", "vehicle_status": "Bảo trì"}),
        order_id=order.order_id,
        db=db,
        actor=(users["staff"], {RoleID.STAFF}),
    )
    try:
        settle_coro.send(None)
    except StopIteration as stop:
        settle_resp = stop.value
    assert settle_resp.statusCode == 200
    assert settle_resp.data["order_status"] == "Hoàn tất"
    assert settle_resp.data["vehicle_status"] == "Bảo trì"
    db.close()
