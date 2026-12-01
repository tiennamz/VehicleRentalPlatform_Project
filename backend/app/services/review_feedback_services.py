"""Nghiệp vụ đánh giá sau tất toán (FR-30) và phản hồi công khai một lần của cửa hàng (FR-31)."""

import json
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database.database import engine
from app.models.image import Image
from app.models.order import Order
from app.models.review import Review
from app.models.review_detail import ReviewDetail
from app.models.review_reply import ReviewReply
from app.models.store import Store
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.review_feedback_schemas import OrderReviewCreateSchema, ReviewReplyCreateSchema
from app.services.handover_report_services import get_order_or_404
from app.utils.review_utils import (
    COMPLETED_REVIEWABLE_STATUSES,
    build_combined_comment,
    iso,
    normalize_review_images,
    normalize_review_tags,
    utc_now_naive,
    validate_star_rating,
)
from dependencies.middleware import RoleID

_REPLY_ALLOWED_ROLES = {RoleID.ADMIN, RoleID.STAFF, RoleID.STORE_OWNER}


def ensure_review_feedback_tables() -> None:
    """Tạo bảng review_details và review_replies nếu DB chưa chạy migration."""
    try:
        Review.__table__.create(bind=engine, checkfirst=True)
        ReviewDetail.__table__.create(bind=engine, checkfirst=True)
        ReviewReply.__table__.create(bind=engine, checkfirst=True)
    except Exception as exc:
        print(f"[FR-30/FR-31] Warning: Could not ensure review tables: {exc}")


def _build_review_schema(raw_payload: Dict[str, Any]) -> OrderReviewCreateSchema:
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
        return OrderReviewCreateSchema.model_validate(data)
    except ValidationError as exc:
        message = (
            exc.errors()[0].get("msg", "Dữ liệu đánh giá không hợp lệ.")
            if exc.errors()
            else "Dữ liệu đánh giá không hợp lệ."
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


def _build_reply_schema(raw_payload: Dict[str, Any]) -> ReviewReplyCreateSchema:
    try:
        return ReviewReplyCreateSchema.model_validate(raw_payload or {})
    except ValidationError as exc:
        message = (
            exc.errors()[0].get("msg", "Dữ liệu phản hồi không hợp lệ.")
            if exc.errors()
            else "Dữ liệu phản hồi không hợp lệ."
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


def _get_order_vehicle_and_store(db: Session, order: Order) -> Tuple[Optional[Vehicle], Optional[Store]]:
    vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == order.vehicle_id).first()
    store = db.query(Store).filter(Store.store_id == vehicle.store_id).first() if vehicle else None
    return vehicle, store


def serialize_review(db: Session, review: Review) -> Dict[str, Any]:
    """Chuyển bản ghi đánh giá + chi tiết xe/cửa hàng + phản hồi công khai thành dict trả API."""
    detail = db.query(ReviewDetail).filter(ReviewDetail.review_id == review.review_id).first()
    reply = db.query(ReviewReply).filter(ReviewReply.review_id == review.review_id).first()
    reviewer = db.query(User).filter(User.user_id == review.reviewer_id).first()
    order = db.query(Order).filter(Order.order_id == review.order_id).first()
    vehicle, store = _get_order_vehicle_and_store(db, order) if order else (None, None)

    images = (
        db.query(Image)
        .filter(Image.review_id == review.review_id)
        .order_by(Image.image_id.asc())
        .all()
    )
    image_urls = [img.img_url for img in images if img.img_url]

    try:
        tags = json.loads(detail.tags_json or "[]") if detail else []
    except (ValueError, TypeError):
        tags = []
    if not isinstance(tags, list):
        tags = []

    reply_payload: Optional[Dict[str, Any]] = None
    if reply:
        reply_store = db.query(Store).filter(Store.store_id == reply.store_id).first()
        reply_payload = {
            "reply_id": reply.reply_id,
            "review_id": reply.review_id,
            "store_id": reply.store_id,
            "store_name": reply_store.store_name if reply_store else None,
            "replied_by": reply.replied_by,
            "reply_content": reply.reply_content,
            "is_public": bool(reply.is_public),
            "created_at": iso(reply.created_at),
        }

    vehicle_rating = detail.vehicle_rating if detail else review.rating
    store_rating = detail.store_rating if detail else review.rating
    vehicle_comment = detail.vehicle_comment if detail else review.comment
    store_comment = detail.store_comment if detail else review.comment

    return {
        "review_id": review.review_id,
        "order_id": review.order_id,
        "reviewer_id": review.reviewer_id,
        "reviewer_name": reviewer.fullname if reviewer else None,
        "vehicle_id": detail.vehicle_id if detail else (vehicle.vehicle_id if vehicle else None),
        "store_id": detail.store_id if detail else (store.store_id if store else None),
        "store_name": store.store_name if store else None,
        "rating": review.rating,
        "vehicle_rating": vehicle_rating,
        "store_rating": store_rating,
        "comment": review.comment,
        "vehicle_comment": vehicle_comment,
        "store_comment": store_comment,
        "tags": tags,
        "images": image_urls,
        "created_at": iso(review.created_at),
        "reply": reply_payload,
        "has_reply": reply_payload is not None,
        "can_reply": reply_payload is None,
    }


def create_order_review(
    db: Session,
    order: Order,
    reviewer: User,
    raw_payload: Dict[str, Any],
    file_items: Optional[List[Tuple[str, Any]]] = None,
    form_values: Optional[List[Tuple[str, Any]]] = None,
) -> Dict[str, Any]:
    """FR-30: Khách đã hoàn tất đơn chấm 1-5 sao và nhận xét về xe & cửa hàng."""
    if order.renter_id != reviewer.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ khách thuê của đơn này mới có quyền đánh giá.",
        )

    if str(order.order_status or "") not in COMPLETED_REVIEWABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Chỉ khách đã hoàn tất (tất toán) đơn thuê mới được đánh giá.",
        )

    existing = db.query(Review).filter(Review.order_id == order.order_id).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Đơn thuê này đã được đánh giá trước đó.",
        )

    schema = _build_review_schema(raw_payload)
    vehicle_rating_raw = schema.vehicle_rating if schema.vehicle_rating is not None else schema.rating
    store_rating_raw = schema.store_rating if schema.store_rating is not None else schema.rating

    vehicle_rating = validate_star_rating(vehicle_rating_raw, "Điểm đánh giá xe")
    store_rating = validate_star_rating(store_rating_raw, "Điểm đánh giá cửa hàng")
    if schema.rating is not None:
        overall_rating = validate_star_rating(schema.rating, "Số sao đánh giá")
    else:
        overall_rating = round((vehicle_rating + store_rating) / 2)

    general_comment = (schema.comment or "").strip()
    vehicle_comment = (schema.vehicle_comment or "").strip() or general_comment
    store_comment = (schema.store_comment or "").strip() or general_comment
    if not (general_comment or vehicle_comment or store_comment):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vui lòng viết nhận xét về xe và cửa hàng.",
        )

    vehicle, store = _get_order_vehicle_and_store(db, order)
    if not vehicle or not store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy thông tin xe hoặc cửa hàng của đơn thuê.",
        )

    tags = normalize_review_tags(schema.tags)
    images = normalize_review_images(raw_payload, file_items, form_values)
    now = utc_now_naive()

    review = Review(
        order_id=order.order_id,
        reviewer_id=reviewer.user_id,
        rating=overall_rating,
        comment=build_combined_comment(schema.vehicle_comment, schema.store_comment, schema.comment),
        created_at=now,
    )
    db.add(review)
    db.flush()

    detail = ReviewDetail(
        review_id=review.review_id,
        order_id=order.order_id,
        store_id=store.store_id,
        vehicle_id=vehicle.vehicle_id,
        vehicle_rating=vehicle_rating,
        store_rating=store_rating,
        vehicle_comment=vehicle_comment[:2000] if vehicle_comment else None,
        store_comment=store_comment[:2000] if store_comment else None,
        tags_json=json.dumps(tags, ensure_ascii=False),
        created_at=now,
    )
    db.add(detail)

    for img in images:
        db.add(
            Image(
                review_id=review.review_id,
                vehicle_id=vehicle.vehicle_id,
                img_url=img["url"],
                img_type="review",
                upload_at=now,
            )
        )

    db.commit()
    db.refresh(review)
    return serialize_review(db, review)


def _authorize_store_reply(db: Session, review: Review, actor_user: User, role_ids: Set[int]) -> Store:
    if not role_ids.intersection(_REPLY_ALLOWED_ROLES):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ cửa hàng sở hữu xe, nhân viên hoặc quản trị viên được phản hồi đánh giá.",
        )

    order = db.query(Order).filter(Order.order_id == review.order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đơn thuê của đánh giá này.")

    _, store = _get_order_vehicle_and_store(db, order)
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy cửa hàng của đơn thuê.")

    if actor_user.user_id == review.reviewer_id and RoleID.ADMIN not in role_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Khách thuê không thể tự phản hồi thay cửa hàng.",
        )

    if RoleID.ADMIN not in role_ids and RoleID.STAFF not in role_ids:
        if store.owner_id != actor_user.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bạn không có quyền phản hồi đánh giá của cửa hàng khác.",
            )

    return store


def reply_to_review(
    db: Session,
    review_id: int,
    actor_user: User,
    role_ids: Set[int],
    raw_payload: Dict[str, Any],
) -> Dict[str, Any]:
    """FR-31: Cửa hàng phản hồi công khai đúng một lần cho mỗi đánh giá của khách."""
    review = db.query(Review).filter(Review.review_id == review_id).first()
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy đánh giá với ID {review_id}.",
        )

    store = _authorize_store_reply(db, review, actor_user, role_ids)

    existing_reply = db.query(ReviewReply).filter(ReviewReply.review_id == review.review_id).first()
    if existing_reply:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cửa hàng chỉ được phản hồi công khai một lần cho mỗi đánh giá.",
        )

    schema = _build_reply_schema(raw_payload)
    content = str(schema.reply_content or "").strip()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nội dung phản hồi công khai không được để trống.",
        )

    now = utc_now_naive()
    reply = ReviewReply(
        review_id=review.review_id,
        store_id=store.store_id,
        replied_by=actor_user.user_id,
        reply_content=content[:1000],
        is_public=True,
        created_at=now,
    )
    db.add(reply)
    db.commit()
    return serialize_review(db, review)


def get_review_by_id(db: Session, review_id: int) -> Dict[str, Any]:
    review = db.query(Review).filter(Review.review_id == review_id).first()
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy đánh giá với ID {review_id}.",
        )
    return serialize_review(db, review)


def get_order_review(db: Session, order: Order) -> Optional[Dict[str, Any]]:
    review = db.query(Review).filter(Review.order_id == order.order_id).first()
    if not review:
        return None
    return serialize_review(db, review)


def _summarize_reviews(db: Session, reviews: List[Review]) -> Dict[str, Any]:
    serialized = [serialize_review(db, r) for r in reviews]
    total = len(serialized)
    avg_overall = round(sum(r["rating"] for r in serialized if r["rating"] is not None) / total, 2) if total else 0.0
    avg_vehicle = round(sum(r["vehicle_rating"] for r in serialized if r["vehicle_rating"] is not None) / total, 2) if total else 0.0
    avg_store = round(sum(r["store_rating"] for r in serialized if r["store_rating"] is not None) / total, 2) if total else 0.0
    return {
        "total_reviews": total,
        "average_rating": avg_overall,
        "average_vehicle_rating": avg_vehicle,
        "average_store_rating": avg_store,
        "reviews": serialized,
    }


def list_vehicle_reviews(db: Session, vehicle_id: int) -> Dict[str, Any]:
    vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).first()
    if not vehicle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy xe với ID {vehicle_id}.")

    reviews = (
        db.query(Review)
        .join(Order, Review.order_id == Order.order_id)
        .filter(Order.vehicle_id == vehicle_id)
        .order_by(Review.created_at.desc(), Review.review_id.desc())
        .all()
    )
    summary = _summarize_reviews(db, reviews)
    summary["vehicle_id"] = vehicle_id
    return summary


def list_store_reviews(db: Session, store_id: int) -> Dict[str, Any]:
    store = db.query(Store).filter(Store.store_id == store_id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy cửa hàng với ID {store_id}.")

    reviews = (
        db.query(Review)
        .join(Order, Review.order_id == Order.order_id)
        .join(Vehicle, Order.vehicle_id == Vehicle.vehicle_id)
        .filter(Vehicle.store_id == store_id)
        .order_by(Review.created_at.desc(), Review.review_id.desc())
        .all()
    )
    summary = _summarize_reviews(db, reviews)
    summary["store_id"] = store_id
    summary["store_name"] = store.store_name
    return summary


__all__ = [
    "create_order_review",
    "ensure_review_feedback_tables",
    "get_order_or_404",
    "get_order_review",
    "get_review_by_id",
    "list_store_reviews",
    "list_vehicle_reviews",
    "reply_to_review",
    "serialize_review",
]
