"""Router API biên bản nhận lại xe và đối chiếu song song giao - nhận (FR-28)."""

from typing import Optional, Set, Tuple

from fastapi import APIRouter, Body, Depends, Request, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.schemas.return_report_schemas import ReturnComparisonConfirmSchema
from app.services.return_report_services import (
    authorize_viewer,
    confirm_return_comparison,
    create_return_report,
    get_handover_return_comparison,
    get_order_or_404,
    get_return_report,
)
from app.utils.report_request_utils import extract_order_id, read_report_request, register_paths
from app.utils.response import create_response
from dependencies.report_auth import get_report_actor, require_report_staff

router = APIRouter(tags=["FR-28 Biên bản nhận lại xe & Đối chiếu"])

_CREATE_RETURN_PATHS = (
    "/api/orders/{order_id}/return-report",
    "/orders/{order_id}/return-report",
    "/orders/{order_id}/return/report",
    "/orders/{order_id}/return-reports",
    "/orders/{order_id}/return/reports",
    "/orders/{order_id}/return/record",
)

_READ_RETURN_PATHS = (
    "/api/orders/{order_id}/return-report",
    "/orders/{order_id}/return-report",
    "/orders/{order_id}/return/report",
    "/orders/{order_id}/return-reports",
    "/orders/{order_id}/return/reports",
    "/orders/{order_id}/return/record",
    "/api/return-reports/{order_id}",
    "/return-reports/{order_id}",
)

_COMPARE_PATHS = (
    "/api/orders/{order_id}/handover-comparison",
    "/orders/{order_id}/handover-comparison",
    "/api/orders/{order_id}/return-report/comparison",
    "/orders/{order_id}/return-report/comparison",
    "/orders/{order_id}/handover/compare",
    "/orders/{order_id}/return/compare",
)


def _register_create_return(handler):
    register_paths(router, _CREATE_RETURN_PATHS, handler)
    register_paths(router, ("/orders/{order_id}/return-report",), handler, methods=("put", "patch"))
    return handler


def _register_read_return(handler):
    register_paths(router, _READ_RETURN_PATHS, handler, methods=("get",))
    return handler


def _register_compare(handler):
    register_paths(router, _COMPARE_PATHS, handler, methods=("get",))
    return handler


@_register_create_return
async def create_return_report_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """FR-28: Nhân viên cửa hàng lập biên bản nhận lại xe theo cùng quy trình (tối thiểu 6 ảnh, km, xăng)."""
    payload, file_items, form_values = await read_report_request(request)
    order = get_order_or_404(db, order_id)
    data = create_return_report(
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
        "Lập biên bản nhận lại xe thành công (đã sẵn sàng đối chiếu ảnh giao và nhận).",
        data,
    )


@router.post("/api/return-report", status_code=status.HTTP_200_OK)
@router.post("/api/return-reports", status_code=status.HTTP_200_OK)
@router.post("/return-reports", status_code=status.HTTP_200_OK)
async def create_return_report_by_body_endpoint(
    request: Request,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """Biến thể API lập biên bản nhận lại nhận order_id trong body."""
    payload, file_items, form_values = await read_report_request(request)
    order_id = extract_order_id(payload, missing_message="Thiếu order_id cho biên bản nhận lại xe.")
    order = get_order_or_404(db, order_id)
    data = create_return_report(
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
        "Lập biên bản nhận lại xe thành công (đã sẵn sàng đối chiếu ảnh giao và nhận).",
        data,
    )


@_register_read_return
def get_return_report_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(get_report_actor),
):
    """FR-28: Xem biên bản nhận lại xe và dữ liệu đối chiếu của đơn thuê."""
    order = get_order_or_404(db, order_id)
    authorize_viewer(db, order, actor[0], actor[1])
    return create_response(
        request,
        status.HTTP_200_OK,
        "Lấy biên bản nhận lại xe thành công",
        get_return_report(db, order),
    )


@_register_compare
def get_handover_comparison_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(get_report_actor),
):
    """FR-28: Hiển thị song song ảnh lúc giao và lúc nhận lại để hai bên đối chiếu."""
    order = get_order_or_404(db, order_id)
    authorize_viewer(db, order, actor[0], actor[1])
    return create_response(
        request,
        status.HTTP_200_OK,
        "Lấy dữ liệu đối chiếu ảnh giao - nhận xe thành công",
        get_handover_return_comparison(db, order),
    )


@router.post("/orders/{order_id}/return-report/staff-confirm", status_code=status.HTTP_200_OK)
@router.post("/api/orders/{order_id}/return-report/staff-confirm", status_code=status.HTTP_200_OK)
def staff_confirm_return_comparison_endpoint(
    request: Request,
    order_id: int,
    payload: Optional[ReturnComparisonConfirmSchema] = Body(default=None),
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """Nhân viên cửa hàng xác nhận sau khi đối chiếu biên bản nhận lại xe."""
    order = get_order_or_404(db, order_id)
    data = confirm_return_comparison(
        db=db,
        order=order,
        actor_user=actor[0],
        role_ids=actor[1],
        actor_side="staff",
        condition_note=payload.condition_note if payload else None,
    )
    return create_response(request, status.HTTP_200_OK, "Nhân viên đã xác nhận đối chiếu nhận lại xe.", data)


@router.post("/orders/{order_id}/return-report/customer-confirm", status_code=status.HTTP_200_OK)
@router.post("/api/orders/{order_id}/return-report/customer-confirm", status_code=status.HTTP_200_OK)
def customer_confirm_return_comparison_endpoint(
    request: Request,
    order_id: int,
    payload: Optional[ReturnComparisonConfirmSchema] = Body(default=None),
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(get_report_actor),
):
    """Khách thuê xác nhận đồng ý đối chiếu ảnh giao - nhận khi trả xe."""
    order = get_order_or_404(db, order_id)
    data = confirm_return_comparison(
        db=db,
        order=order,
        actor_user=actor[0],
        role_ids=actor[1],
        actor_side="customer",
        condition_note=payload.condition_note if payload else None,
    )
    return create_response(request, status.HTTP_200_OK, "Khách thuê đã xác nhận đối chiếu nhận lại xe.", data)
