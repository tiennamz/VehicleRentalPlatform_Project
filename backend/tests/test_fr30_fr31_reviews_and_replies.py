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
from app.models.image import Image
from app.models.order import Order
from app.models.price_table import PriceTable
from app.models.review import Review
from app.models.review_detail import ReviewDetail
from app.models.review_reply import ReviewReply
from app.models.role import Role
from app.models.store import Store
from app.models.user import User
from app.models.user_role import UserRole
from app.models.vehicle import Vehicle
from app.routers.review_feedback_routers import (
    create_order_review_endpoint,
    list_store_reviews_endpoint,
    list_vehicle_reviews_endpoint,
    reply_to_review_endpoint,
)
from app.services.review_feedback_services import (
    create_order_review,
    get_order_review,
    list_store_reviews,
    list_vehicle_reviews,
    reply_to_review,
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
    staff = User(user_id=12, fullname="Nhân Viên A", email="staff_a@vrp.vn", phone_number="0901000012")
    renter = User(user_id=20, fullname="Khách Thuê A", email="khach@vrp.vn", phone_number="0909000020")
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
        model="SH Mode",
        license_plate="43A1-44444",
        type="Xe tay ga",
        status="Sẵn sàng",
    )
    price1 = PriceTable(price_id=300, vehicle_id=200, amount=Decimal("200000.00"))
    db.add_all([store1, store2, vehicle1, price1])
    db.commit()

    return db, {
        "owner1": owner1,
        "owner2": owner2,
        "staff": staff,
        "renter": renter,
        "other_renter": other_renter,
    }


def _seed_order(db, order_status: str = "Hoàn tất", renter_id: int = 20) -> Order:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    order = Order(
        renter_id=renter_id,
        vehicle_id=200,
        price_id=300,
        start_time=now - timedelta(days=3),
        end_time=now - timedelta(days=1),
        delivery_method="Nhận tại cửa hàng",
        rental_amount=Decimal("400000.00"),
        delivery_fee=Decimal("0.00"),
        deposit_amount=Decimal("200000.00"),
        remaining_amount=Decimal("200000.00"),
        total_amount=Decimal("400000.00"),
        order_status=order_status,
        created_at=now - timedelta(days=4),
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


class _FakeRequest:
    def __init__(self, body_dict=None, path="/orders/1/reviews"):
        self._body = body_dict or {}
        self.headers = {"content-type": "application/json"}
        self.url = SimpleNamespace(path=path)

    async def json(self):
        return self._body


def test_fr30_customer_rates_1_to_5_stars_and_fr31_store_replies_once():
    db, users = _setup_db()
    completed_order = _seed_order(db, order_status="Hoàn tất")

    # FR-30: Khách đã hoàn tất đơn chấm điểm 1-5 sao & nhận xét xe + cửa hàng
    created = create_order_review(
        db=db,
        order=completed_order,
        reviewer=users["renter"],
        raw_payload={
            "vehicle_rating": 5,
            "store_rating": 4,
            "vehicle_comment": "Xe chạy êm, phanh tốt và rất sạch sẽ.",
            "store_comment": "Nhân viên giao nhận nhiệt tình, thủ tục nhanh.",
            "tags": ["Xe sạch sẽ", "Thủ tục nhanh"],
            "images": ["https://cdn.vrp.vn/reviews/rv1.jpg"],
        },
    )

    assert created["order_id"] == completed_order.order_id
    assert created["vehicle_rating"] == 5
    assert created["store_rating"] == 4
    assert created["rating"] == 4  # round(4.5) -> 4
    assert created["vehicle_comment"] == "Xe chạy êm, phanh tốt và rất sạch sẽ."
    assert created["store_comment"] == "Nhân viên giao nhận nhiệt tình, thủ tục nhanh."
    assert created["tags"] == ["Xe sạch sẽ", "Thủ tục nhanh"]
    assert created["images"] == ["https://cdn.vrp.vn/reviews/rv1.jpg"]
    assert created["has_reply"] is False
    assert created["can_reply"] is True

    # Không cho phép đánh giá lặp lại cùng một đơn -> 409
    with pytest.raises(HTTPException) as exc_dup:
        create_order_review(
            db=db,
            order=completed_order,
            reviewer=users["renter"],
            raw_payload={"rating": 5, "comment": "Đánh giá lần 2"},
        )
    assert exc_dup.value.status_code == 409

    # FR-31: Cửa hàng phản hồi công khai một lần cho đánh giá này
    replied = reply_to_review(
        db=db,
        review_id=created["review_id"],
        actor_user=users["owner1"],
        role_ids={RoleID.STORE_OWNER},
        raw_payload={"reply_content": "Cảm ơn bạn đã tin tưởng thuê xe tại VRP Đà Nẵng!"},
    )
    assert replied["has_reply"] is True
    assert replied["can_reply"] is False
    assert replied["reply"]["is_public"] is True
    assert replied["reply"]["reply_content"] == "Cảm ơn bạn đã tin tưởng thuê xe tại VRP Đà Nẵng!"

    # Không cho phép cửa hàng phản hồi lần thứ 2 -> 409
    with pytest.raises(HTTPException) as exc_second_reply:
        reply_to_review(
            db=db,
            review_id=created["review_id"],
            actor_user=users["owner1"],
            role_ids={RoleID.STORE_OWNER},
            raw_payload={"reply_content": "Phản hồi bổ sung lần 2"},
        )
    assert exc_second_reply.value.status_code == 409

    # Kiểm tra danh sách đánh giá xe & cửa hàng trả về đầy đủ điểm trung bình và phản hồi
    veh_reviews = list_vehicle_reviews(db, 200)
    assert veh_reviews["total_reviews"] == 1
    assert veh_reviews["average_vehicle_rating"] == 5.0
    assert veh_reviews["reviews"][0]["reply"]["reply_content"] == "Cảm ơn bạn đã tin tưởng thuê xe tại VRP Đà Nẵng!"

    store_reviews = list_store_reviews(db, 100)
    assert store_reviews["total_reviews"] == 1
    assert store_reviews["average_store_rating"] == 4.0
    assert get_order_review(db, completed_order)["review_id"] == created["review_id"]
    db.close()


def test_fr30_and_fr31_guards_incomplete_orders_stars_and_rbac():
    db, users = _setup_db()
    active_order = _seed_order(db, order_status="Đang thuê")
    cancelled_order = _seed_order(db, order_status="Đã hủy")
    completed_order = _seed_order(db, order_status="Hoàn tất")

    # Chỉ khách đã hoàn tất đơn mới được đánh giá -> đơn Đang thuê / Đã hủy bị 409
    for blocked in (active_order, cancelled_order):
        with pytest.raises(HTTPException) as exc_status:
            create_order_review(
                db=db,
                order=blocked,
                reviewer=users["renter"],
                raw_payload={"rating": 5, "comment": "Muốn đánh giá sớm"},
            )
        assert exc_status.value.status_code == 409

    # Khách khác không phải người thuê đơn này -> 403
    with pytest.raises(HTTPException) as exc_other:
        create_order_review(
            db=db,
            order=completed_order,
            reviewer=users["other_renter"],
            raw_payload={"rating": 5, "comment": "Đánh giá hộ"},
        )
    assert exc_other.value.status_code == 403

    # Số sao ngoài 1..5 -> 400
    for bad_star in (0, 6, 3.5, "abc"):
        with pytest.raises(HTTPException) as exc_star:
            create_order_review(
                db=db,
                order=completed_order,
                reviewer=users["renter"],
                raw_payload={"rating": bad_star, "comment": "Sao không hợp lệ"},
            )
        assert exc_star.value.status_code == 400

    # Thiếu nhận xét -> 400
    with pytest.raises(HTTPException) as exc_empty_comment:
        create_order_review(
            db=db,
            order=completed_order,
            reviewer=users["renter"],
            raw_payload={"rating": 4, "comment": "   "},
        )
    assert exc_empty_comment.value.status_code == 400

    created = create_order_review(
        db=db,
        order=completed_order,
        reviewer=users["renter"],
        raw_payload={"rating": 4, "comment": "Trải nghiệm ổn"},
    )

    # Khách hàng hoặc chủ cửa hàng khác không được phản hồi -> 403
    with pytest.raises(HTTPException) as exc_cust_reply:
        reply_to_review(
            db=db,
            review_id=created["review_id"],
            actor_user=users["renter"],
            role_ids={RoleID.CUSTOMER},
            raw_payload={"reply_content": "Tự trả lời"},
        )
    assert exc_cust_reply.value.status_code == 403

    with pytest.raises(HTTPException) as exc_other_store:
        reply_to_review(
            db=db,
            review_id=created["review_id"],
            actor_user=users["owner2"],
            role_ids={RoleID.STORE_OWNER},
            raw_payload={"reply_content": "Cửa hàng khác trả lời"},
        )
    assert exc_other_store.value.status_code == 403

    # Phản hồi rỗng -> 400
    with pytest.raises(HTTPException) as exc_blank_reply:
        reply_to_review(
            db=db,
            review_id=created["review_id"],
            actor_user=users["owner1"],
            role_ids={RoleID.STORE_OWNER},
            raw_payload={"reply_content": "   "},
        )
    assert exc_blank_reply.value.status_code == 400
    db.close()


def test_fr30_fr31_router_endpoints_registered_and_callable():
    route_paths = set(app.openapi()["paths"].keys())
    assert "/orders/{order_id}/reviews" in route_paths
    assert "/api/orders/{order_id}/reviews" in route_paths
    assert "/reviews/{review_id}/reply" in route_paths
    assert "/api/reviews/{review_id}/reply" in route_paths
    assert "/vehicles/{vehicle_id}/reviews" in route_paths
    assert "/stores/{store_id}/reviews" in route_paths

    db, users = _setup_db()
    order = _seed_order(db, order_status="Hoàn tất")

    create_coro = create_order_review_endpoint(
        request=_FakeRequest({"vehicle_rating": 5, "store_rating": 5, "comment": "Rất hài lòng!"}),
        order_id=order.order_id,
        db=db,
        current_user=users["renter"],
    )
    try:
        create_coro.send(None)
    except StopIteration as stop:
        create_resp = stop.value
    assert create_resp.statusCode == 201
    review_id = create_resp.data["review_id"]

    reply_coro = reply_to_review_endpoint(
        request=_FakeRequest({"reply": "Cảm ơn quý khách!"}, path=f"/reviews/{review_id}/reply"),
        review_id=review_id,
        db=db,
        actor=(users["owner1"], {RoleID.STORE_OWNER}),
    )
    try:
        reply_coro.send(None)
    except StopIteration as stop:
        reply_resp = stop.value
    assert reply_resp.statusCode == 200
    assert reply_resp.data["has_reply"] is True

    v_resp = list_vehicle_reviews_endpoint(_FakeRequest(path="/vehicles/200/reviews"), 200, db)
    s_resp = list_store_reviews_endpoint(_FakeRequest(path="/stores/100/reviews"), 100, db)
    assert v_resp.data["total_reviews"] == 1
    assert s_resp.data["total_reviews"] == 1
    db.close()
