"""Router API đánh giá sau tất toán (FR-30) và phản hồi một lần của cửa hàng (FR-31)."""

from typing import Set, Tuple

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.services.review_feedback_services import (
    create_order_review,
    get_order_or_404,
    get_order_review,
    get_review_by_id,
    list_store_reviews,
    list_vehicle_reviews,
    reply_to_review,
)
from app.utils.report_request_utils import extract_order_id, read_report_request, register_paths
from app.utils.response import create_response
from dependencies.middleware import get_current_user
from dependencies.report_auth import get_report_actor, require_report_staff

router = APIRouter(tags=["FR-30 & FR-31 Đánh giá & Phản hồi"])

_CREATE_REVIEW_PATHS = (
    "/api/orders/{order_id}/reviews",
    "/orders/{order_id}/reviews",
    "/api/orders/{order_id}/review",
    "/orders/{order_id}/review",
)

_REPLY_REVIEW_PATHS = (
    "/api/reviews/{review_id}/reply",
    "/reviews/{review_id}/reply",
    "/api/reviews/{review_id}/replies",
    "/reviews/{review_id}/replies",
    "/stores/reviews/{review_id}/reply",
)


def _register_create_review(handler):
    for path in _CREATE_REVIEW_PATHS:
        router.post(path, status_code=status.HTTP_201_CREATED)(handler)
    return handler


def _register_reply_review(handler):
    register_paths(router, _REPLY_REVIEW_PATHS, handler)
    return handler


@_register_create_review
async def create_order_review_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """FR-30: Khách đã hoàn tất đơn chấm điểm 1-5 sao và nhận xét về xe và cửa hàng."""
    payload, file_items, form_values = await read_report_request(request)
    order = get_order_or_404(db, order_id)
    data = create_order_review(
        db=db,
        order=order,
        reviewer=current_user,
        raw_payload=payload,
        file_items=file_items,
        form_values=form_values,
    )
    return create_response(request, status.HTTP_201_CREATED, "Gửi đánh giá xe và cửa hàng thành công.", data)


@router.post("/api/reviews", status_code=status.HTTP_201_CREATED)
@router.post("/reviews", status_code=status.HTTP_201_CREATED)
async def create_review_by_body_endpoint(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Biến thể API đánh giá nhận order_id trong body."""
    payload, file_items, form_values = await read_report_request(request)
    order_id = extract_order_id(payload, missing_message="Thiếu order_id cho đánh giá đơn thuê.")
    order = get_order_or_404(db, order_id)
    data = create_order_review(
        db=db,
        order=order,
        reviewer=current_user,
        raw_payload=payload,
        file_items=file_items,
        form_values=form_values,
    )
    return create_response(request, status.HTTP_201_CREATED, "Gửi đánh giá xe và cửa hàng thành công.", data)


@_register_reply_review
async def reply_to_review_endpoint(
    request: Request,
    review_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """FR-31: Cửa hàng phản hồi công khai một lần cho mỗi đánh giá của khách."""
    payload, _, _ = await read_report_request(request)
    data = reply_to_review(
        db=db,
        review_id=review_id,
        actor_user=actor[0],
        role_ids=actor[1],
        raw_payload=payload,
    )
    return create_response(request, status.HTTP_200_OK, "Phản hồi công khai đánh giá thành công.", data)


@router.get("/orders/{order_id}/review", status_code=status.HTTP_200_OK)
@router.get("/orders/{order_id}/reviews", status_code=status.HTTP_200_OK)
@router.get("/api/orders/{order_id}/review", status_code=status.HTTP_200_OK)
def get_order_review_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
):
    """Xem đánh giá công khai và phản hồi cửa hàng của một đơn thuê."""
    order = get_order_or_404(db, order_id)
    return create_response(request, status.HTTP_200_OK, "Lấy đánh giá đơn thuê thành công.", get_order_review(db, order))


@router.get("/vehicles/{vehicle_id}/reviews", status_code=status.HTTP_200_OK)
@router.get("/api/vehicles/{vehicle_id}/reviews", status_code=status.HTTP_200_OK)
def list_vehicle_reviews_endpoint(
    request: Request,
    vehicle_id: int,
    db: Session = Depends(get_db),
):
    """Xem tất cả đánh giá công khai (kèm phản hồi cửa hàng) của một xe."""
    return create_response(
        request,
        status.HTTP_200_OK,
        "Lấy danh sách đánh giá xe thành công.",
        list_vehicle_reviews(db, vehicle_id),
    )


@router.get("/stores/{store_id}/reviews", status_code=status.HTTP_200_OK)
@router.get("/api/stores/{store_id}/reviews", status_code=status.HTTP_200_OK)
def list_store_reviews_endpoint(
    request: Request,
    store_id: int,
    db: Session = Depends(get_db),
):
    """Xem tất cả đánh giá công khai (kèm phản hồi) của một cửa hàng."""
    return create_response(
        request,
        status.HTTP_200_OK,
        "Lấy danh sách đánh giá cửa hàng thành công.",
        list_store_reviews(db, store_id),
    )


@router.get("/reviews/{review_id}", status_code=status.HTTP_200_OK)
@router.get("/api/reviews/{review_id}", status_code=status.HTTP_200_OK)
def get_review_detail_endpoint(
    request: Request,
    review_id: int,
    db: Session = Depends(get_db),
):
    """Xem chi tiết một đánh giá công khai kèm phản hồi cửa hàng (nếu có)."""
    return create_response(
        request,
        status.HTTP_200_OK,
        "Lấy chi tiết đánh giá thành công.",
        get_review_by_id(db, review_id),
    )
