from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from types import SimpleNamespace

from fastapi import HTTPException
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.database import Base
from app.main import app
from app.models.city import City
from app.models.handover_record import HandoverRecord
from app.models.handover_report import HandoverReport
from app.models.image import Image
from app.models.order import Order
from app.models.price_table import PriceTable
from app.models.role import Role
from app.models.store import Store
from app.models.user import User
from app.models.user_role import UserRole
from app.models.vehicle import Vehicle
from app.routers.return_report_routers import (
    create_return_report_endpoint,
    get_handover_comparison_endpoint,
    get_return_report_endpoint,
)
from app.services.handover_report_services import create_handover_report
from app.services.return_report_services import (
    authorize_viewer,
    confirm_return_comparison,
    create_return_report,
    get_handover_return_comparison,
    get_return_report,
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
    other_renter = User(user_id=21, fullname="Khách Khác", email="khach2@vrp.vn", phone_number="0909000021")
    db.add_all([owner1, owner2, staff, renter, other_renter])
    db.flush()

    db.add_all([
        UserRole(user_id=10, role_id=RoleID.STORE_OWNER),
        UserRole(user_id=11, role_id=RoleID.STORE_OWNER),
        UserRole(user_id=12, role_id=RoleID.STAFF),
        UserRole(user_id=20, role_id=RoleID.CUSTOMER),
        UserRole(user_id=21, role_id=RoleID.CUSTOMER),
    ])

    store1 = Store(store_id=100, owner_id=10, city_id=1, store_name="VRP Đà Nẵng", status="Đã duyệt")
    store2 = Store(store_id=101, owner_id=11, city_id=1, store_name="VRP Hội An", status="Đã duyệt")
    vehicle1 = Vehicle(
        vehicle_id=200,
        store_id=100,
        brand="Honda",
        model="Air Blade 160",
        license_plate="43A1-22222",
        type="Xe tay ga",
        status="Đang thuê",
    )
    price1 = PriceTable(price_id=300, vehicle_id=200, amount=Decimal("180000.00"))
    db.add_all([store1, store2, vehicle1, price1])
    db.commit()

    return db, {
        "owner1": owner1,
        "owner2": owner2,
        "staff": staff,
        "renter": renter,
        "other_renter": other_renter,
    }


def _seed_order(db, order_status: str = "Đang thuê") -> Order:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    order = Order(
        renter_id=20,
        vehicle_id=200,
        price_id=300,
        start_time=now - timedelta(days=2),
        end_time=now,
        delivery_method="Nhận tại cửa hàng",
        rental_amount=Decimal("360000.00"),
        delivery_fee=Decimal("0.00"),
        deposit_amount=Decimal("200000.00"),
        remaining_amount=Decimal("160000.00"),
        total_amount=Decimal("360000.00"),
        order_status=order_status,
        created_at=now - timedelta(days=3),
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _six_angle_images(prefix: str):
    return [
        {"url": f"https://cdn.vrp.vn/{prefix}/front.jpg", "angle": "trước"},
        {"url": f"https://cdn.vrp.vn/{prefix}/rear.jpg", "angle": "sau"},
        {"url": f"https://cdn.vrp.vn/{prefix}/left.jpg", "angle": "trái"},
        {"url": f"https://cdn.vrp.vn/{prefix}/right.jpg", "angle": "phải"},
        {"url": f"https://cdn.vrp.vn/{prefix}/interior.jpg", "angle": "nội thất"},
        {"url": f"https://cdn.vrp.vn/{prefix}/dashboard.jpg", "angle": "đồng hồ"},
    ]


class _FakeRequest:
    def __init__(self, body_dict=None, path="/orders/1/return-report"):
        self._body = body_dict or {}
        self.headers = {"content-type": "application/json"}
        self.url = SimpleNamespace(path=path)

    async def json(self):
        return self._body


def test_fr28_return_report_same_process_and_side_by_side_comparison():
    db, users = _setup_db()
    order = _seed_order(db, order_status="Đang thuê")

    # 1. FR-26: Lập biên bản giao xe (OUT)
    create_handover_report(
        db=db,
        order=order,
        staff=users["staff"],
        role_ids={RoleID.STAFF},
        raw_payload={
            "images": _six_angle_images("out"),
            "mileage_km": 12500,
            "fuel_level": "100%",
            "note": "Giao xe đầy xăng, không trầy",
        },
    )

    # 2. FR-28: Lập biên bản nhận lại xe (IN) theo cùng quy trình
    return_res = create_return_report(
        db=db,
        order=order,
        staff=users["staff"],
        role_ids={RoleID.STAFF},
        raw_payload={
            "return_images": _six_angle_images("in"),
            "mileage_km": 12680,
            "fuel_level": "3/4",
            "note": "Trả xe đúng giờ, trầy nhẹ bên phải",
        },
    )

    assert return_res["direction"] == "IN"
    assert return_res["handover_in_out"] == "IN"
    assert return_res["image_count"] == 6
    assert return_res["mileage_km"] == 12680.0
    assert return_res["fuel_percent"] == 75.0
    assert return_res["is_valid"] is True

    # Kiểm tra DB lưu đủ HandoverReport(IN), HandoverRecord(IN) và 6 ảnh IN
    in_report = db.query(HandoverReport).filter(
        HandoverReport.order_id == order.order_id,
        HandoverReport.direction == "IN",
    ).first()
    in_record = db.query(HandoverRecord).filter(
        HandoverRecord.order_id == order.order_id,
        HandoverRecord.handover_in_out == "IN",
    ).first()
    assert in_report is not None
    assert in_record is not None
    in_images = db.query(Image).filter(Image.handover_id == in_record.handover_id).all()
    assert len(in_images) == 6

    # 3. Cả hai bên (nhân viên và khách thuê) xem đối chiếu song song
    authorize_viewer(db, order, users["renter"], {RoleID.CUSTOMER})
    authorize_viewer(db, order, users["owner1"], {RoleID.STORE_OWNER})

    comparison = get_handover_return_comparison(db, order)
    assert comparison["has_handover_report"] is True
    assert comparison["has_return_report"] is True
    assert comparison["ready_for_comparison"] is True
    assert len(comparison["comparison_pairs"]) == 6

    pair_map = {p["angle"]: p for p in comparison["comparison_pairs"]}
    assert pair_map["front"]["handover_url"] == "https://cdn.vrp.vn/out/front.jpg"
    assert pair_map["front"]["return_url"] == "https://cdn.vrp.vn/in/front.jpg"
    assert pair_map["front"]["has_both"] is True
    assert pair_map["right"]["angle_label"] == "Bên phải"

    metrics = comparison["metrics_comparison"]
    assert metrics["handover_mileage_km"] == 12500.0
    assert metrics["return_mileage_km"] == 12680.0
    assert metrics["mileage_diff_km"] == 180.0
    assert metrics["handover_fuel_percent"] == 100.0
    assert metrics["return_fuel_percent"] == 75.0
    assert metrics["fuel_diff_percent"] == -25.0

    # 4. Hai bên xác nhận sau khi đối chiếu
    c1 = confirm_return_comparison(db, order, users["renter"], {RoleID.CUSTOMER}, "customer", "Đã đối chiếu đồng ý")
    assert c1["return_confirmation"]["both_confirmed"] is True
    assert c1["return_confirmation"]["customer_confirmed"] is True
    assert c1["return_confirmation"]["staff_confirmed"] is True

    # Xem lại return report cũng kèm dữ liệu đối chiếu
    read_back = get_return_report(db, order)
    assert read_back["comparison"]["ready_for_comparison"] is True
    db.close()


def test_fr28_validation_rbac_and_status_guards():
    db, users = _setup_db()
    order = _seed_order(db, order_status="Đang thuê")
    cancelled_order = _seed_order(db, order_status="Đã hủy")

    # Thiếu ảnh (< 6 ảnh) -> 400
    with pytest.raises(HTTPException) as exc_img:
        create_return_report(
            db=db,
            order=order,
            staff=users["staff"],
            role_ids={RoleID.STAFF},
            raw_payload={
                "images": _six_angle_images("in")[:4],
                "mileage_km": 12600,
                "fuel_level": "80%",
            },
        )
    assert exc_img.value.status_code == 400

    # Trùng góc chụp -> 400
    dup_images = [{"url": f"https://cdn.vrp.vn/in/{i}.jpg", "angle": "front"} for i in range(6)]
    with pytest.raises(HTTPException) as exc_dup:
        create_return_report(
            db=db,
            order=order,
            staff=users["staff"],
            role_ids={RoleID.STAFF},
            raw_payload={"images": dup_images, "mileage_km": 12600, "fuel_level": "80%"},
        )
    assert exc_dup.value.status_code == 400

    # Khách hàng không được lập biên bản nhận lại -> 403
    with pytest.raises(HTTPException) as exc_cust:
        create_return_report(
            db=db,
            order=order,
            staff=users["renter"],
            role_ids={RoleID.CUSTOMER},
            raw_payload={"images": _six_angle_images("in"), "mileage_km": 12600, "fuel_level": "80%"},
        )
    assert exc_cust.value.status_code == 403

    # Chủ cửa hàng khác không được lập biên bản -> 403
    with pytest.raises(HTTPException) as exc_other_owner:
        create_return_report(
            db=db,
            order=order,
            staff=users["owner2"],
            role_ids={RoleID.STORE_OWNER},
            raw_payload={"images": _six_angle_images("in"), "mileage_km": 12600, "fuel_level": "80%"},
        )
    assert exc_other_owner.value.status_code == 403

    # Khách khác không được xem đối chiếu của đơn này -> 403
    with pytest.raises(HTTPException) as exc_other_viewer:
        authorize_viewer(db, order, users["other_renter"], {RoleID.CUSTOMER})
    assert exc_other_viewer.value.status_code == 403

    # Đơn đã hủy không được lập biên bản nhận lại -> 409
    with pytest.raises(HTTPException) as exc_status:
        create_return_report(
            db=db,
            order=cancelled_order,
            staff=users["staff"],
            role_ids={RoleID.STAFF},
            raw_payload={"images": _six_angle_images("in"), "mileage_km": 12600, "fuel_level": "80%"},
        )
    assert exc_status.value.status_code == 409
    db.close()


def test_fr28_router_endpoints_registered_and_callable():
    route_paths = set(app.openapi()["paths"].keys())
    assert "/orders/{order_id}/return-report" in route_paths
    assert "/api/orders/{order_id}/return-report" in route_paths
    assert "/orders/{order_id}/handover-comparison" in route_paths
    assert "/api/orders/{order_id}/handover-comparison" in route_paths
    assert "/orders/{order_id}/return-report/staff-confirm" in route_paths
    assert "/orders/{order_id}/return-report/customer-confirm" in route_paths

    db, users = _setup_db()
    order = _seed_order(db, order_status="Đang thuê")
    req = _FakeRequest({
        "images": _six_angle_images("in"),
        "mileage_km": 13000,
        "fuel_level": "50%",
        "note": "Trả xe ổn",
    })
    coro = create_return_report_endpoint(
        request=req,
        order_id=order.order_id,
        db=db,
        actor=(users["staff"], {RoleID.STAFF}),
    )
    # Chạy coroutine trực tiếp không dùng event loop socket để tương thích sandbox.
    try:
        coro.send(None)
    except StopIteration as stop:
        resp = stop.value
    assert resp.statusCode == 200
    assert resp.data["mileage_km"] == 13000.0

    read_resp = get_return_report_endpoint(
        request=_FakeRequest(path=f"/orders/{order.order_id}/return-report"),
        order_id=order.order_id,
        db=db,
        actor=(users["renter"], {RoleID.CUSTOMER}),
    )
    assert read_resp.statusCode == 200
    assert read_resp.data["order_id"] == order.order_id

    cmp_resp = get_handover_comparison_endpoint(
        request=_FakeRequest(path=f"/orders/{order.order_id}/handover-comparison"),
        order_id=order.order_id,
        db=db,
        actor=(users["renter"], {RoleID.CUSTOMER}),
    )
    assert cmp_resp.statusCode == 200
    assert cmp_resp.data["has_return_report"] is True
    db.close()
