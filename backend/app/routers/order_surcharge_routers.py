"""Router API ghi nhận phí phát sinh (hư hỏng / trả trễ) và tất toán đơn thuê (FR-29)."""

from typing import Set, Tuple

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.services.order_surcharge_services import (
    authorize_viewer,
    create_order_surcharge,
    delete_pending_surcharge,
    get_order_or_404,
    list_order_surcharges,
    settle_order_with_surcharges,
)
from app.utils.report_request_utils import extract_order_id, read_report_request, register_paths
from app.utils.response import create_response
from dependencies.report_auth import get_report_actor, require_report_staff

router = APIRouter(tags=["FR-29 Phí phát sinh & Tất toán đơn"])

_CREATE_SURCHARGE_PATHS = (
    "/api/orders/{order_id}/surcharges",
    "/orders/{order_id}/surcharges",
    "/orders/{order_id}/surcharge",
    "/api/orders/{order_id}/extra-fees",
    "/orders/{order_id}/extra-fees",
)

_LIST_SURCHARGE_PATHS = (
    "/api/orders/{order_id}/surcharges",
    "/orders/{order_id}/surcharges",
    "/api/orders/{order_id}/extra-fees",
    "/orders/{order_id}/extra-fees",
)

_SETTLE_ORDER_PATHS = (
    "/api/orders/{order_id}/settle",
    "/orders/{order_id}/settle",
    "/api/orders/{order_id}/settlement",
    "/orders/{order_id}/settlement",
)


def _register_create_surcharge(handler):
    register_paths(router, _CREATE_SURCHARGE_PATHS, handler)
    return handler


def _register_list_surcharge(handler):
    register_paths(router, _LIST_SURCHARGE_PATHS, handler, methods=("get",))
    return handler


def _register_settle_order(handler):
    register_paths(router, _SETTLE_ORDER_PATHS, handler)
    return handler


@_register_create_surcharge
async def create_order_surcharge_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """FR-29: Nhân viên cửa hàng ghi nhận phí hư hỏng / trả trễ kèm mô tả và ảnh minh chứng trước khi tất toán."""
    payload, file_items, form_values = await read_report_request(request)
    order = get_order_or_404(db, order_id)
    data = create_order_surcharge(
        db=db,
        order=order,
        staff=actor[0],
        role_ids=actor[1],
        raw_payload=payload,
        file_items=file_items,
        form_values=form_values,
    )
    return create_response(
        request,
        status.HTTP_200_OK,
        "Ghi nhận phí phát sinh kèm mô tả và ảnh minh chứng thành công.",
        data,
    )


@router.post("/api/surcharges", status_code=status.HTTP_200_OK)
@router.post("/surcharges", status_code=status.HTTP_200_OK)
async def create_order_surcharge_by_body_endpoint(
    request: Request,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """Biến thể API ghi nhận phí phát sinh nhận order_id trong body."""
    payload, file_items, form_values = await read_report_request(request)
    order_id = extract_order_id(payload, missing_message="Thiếu order_id cho khoản phí phát sinh.")
    order = get_order_or_404(db, order_id)
    data = create_order_surcharge(
        db=db,
        order=order,
        staff=actor[0],
        role_ids=actor[1],
        raw_payload=payload,
        file_items=file_items,
        form_values=form_values,
    )
    return create_response(
        request,
        status.HTTP_200_OK,
        "Ghi nhận phí phát sinh kèm mô tả và ảnh minh chứng thành công.",
        data,
    )


@_register_list_surcharge
def list_order_surcharges_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(get_report_actor),
):
    """Xem danh sách phí phát sinh và bảng tạm tính tất toán của đơn thuê."""
    order = get_order_or_404(db, order_id)
    authorize_viewer(db, order, actor[0], actor[1])
    return create_response(
        request,
        status.HTTP_200_OK,
        "Lấy danh sách phí phát sinh thành công",
        list_order_surcharges(db, order),
    )


@router.delete("/orders/{order_id}/surcharges/{surcharge_id}", status_code=status.HTTP_200_OK)
@router.delete("/api/orders/{order_id}/surcharges/{surcharge_id}", status_code=status.HTTP_200_OK)
def delete_pending_surcharge_endpoint(
    request: Request,
    order_id: int,
    surcharge_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """Xóa một khoản phí phát sinh chưa tất toán của đơn thuê."""
    order = get_order_or_404(db, order_id)
    data = delete_pending_surcharge(
        db=db,
        order=order,
        surcharge_id=surcharge_id,
        staff=actor[0],
        role_ids=actor[1],
    )
    return create_response(request, status.HTTP_200_OK, "Đã xóa khoản phí phát sinh chờ tất toán.", data)


@_register_settle_order
async def settle_order_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """FR-29: Tất toán đơn thuê và chốt toàn bộ các khoản phí phát sinh đã ghi nhận."""
    payload, _, _ = await read_report_request(request)
    order = get_order_or_404(db, order_id)
    data = settle_order_with_surcharges(
        db=db,
        order=order,
        staff=actor[0],
        role_ids=actor[1],
        raw_payload=payload,
    )
    return create_response(request, status.HTTP_200_OK, "Tất toán đơn thuê thành công.", data)
