"""Router API biên bản giao xe (FR-26).

Endpoint nhận JSON hoặc multipart/form-data. Toàn bộ nghiệp vụ nằm ở
app.services.handover_report_services; router chỉ đọc payload, phân quyền
và trả response theo chuẩn của dự án.
"""

from typing import Set, Tuple

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.services.handover_report_services import (
    authorize_viewer,
    create_handover_report,
    get_handover_report,
    get_order_or_404,
)
from app.utils.report_request_utils import extract_order_id, read_report_request, register_paths
from app.utils.response import create_response
from dependencies.report_auth import get_report_actor, require_report_staff

router = APIRouter(tags=["FR-26 Biên bản giao xe"])



_CREATE_PATHS = (
    "/api/orders/{order_id}/handover-report",
    "/orders/{order_id}/handover-report",
    "/orders/{order_id}/handover/report",
    "/orders/{order_id}/handover/reports",
    "/orders/{order_id}/handover-reports",
    "/orders/{order_id}/handover/record",
    "/orders/{order_id}/handover",
)

_READ_PATHS = (
    "/api/orders/{order_id}/handover-report",
    "/orders/{order_id}/handover-report",
    "/orders/{order_id}/handover/report",
    "/orders/{order_id}/handover/reports",
    "/orders/{order_id}/handover-reports",
    "/orders/{order_id}/handover/record",
    "/api/handover-reports/{order_id}",
    "/handover-reports/{order_id}",
)


def _register_create_endpoint(handler):
    """Đăng ký handler cho nhiều path tương thích với client."""
    register_paths(router, _CREATE_PATHS, handler)
    register_paths(router, ("/orders/{order_id}/handover-report",), handler, methods=("put", "patch"))
    return handler


def _register_read_endpoint(handler):
    register_paths(router, _READ_PATHS, handler, methods=("get",))
    return handler


@_register_create_endpoint
async def create_handover_report_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """FR-26: Nhân viên cửa hàng lập biên bản giao xe cho một đơn thuê."""
    payload, file_items, form_values = await read_report_request(request)
    order = get_order_or_404(db, order_id)
    data = create_handover_report(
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
        "Lập biên bản giao xe thành công (tối thiểu 6 ảnh, số km và mức xăng).",
        data,
    )


@router.post("/api/handover-report", status_code=status.HTTP_200_OK)
@router.post("/api/handover-reports", status_code=status.HTTP_200_OK)
@router.post("/handover-reports", status_code=status.HTTP_200_OK)
async def create_handover_report_by_body_endpoint(
    request: Request,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """Biến thể API nhận order_id trong body thay vì trên path."""
    payload, file_items, form_values = await read_report_request(request)
    order_id = extract_order_id(payload, missing_message="Thiếu order_id cho biên bản giao xe.")
    order = get_order_or_404(db, order_id)
    data = create_handover_report(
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
        "Lập biên bản giao xe thành công (tối thiểu 6 ảnh, số km và mức xăng).",
        data,
    )


@_register_read_endpoint
def get_handover_report_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(get_report_actor),
):
    """FR-26: Xem lại biên bản giao xe (ảnh, số km, mức xăng) của đơn thuê."""
    order = get_order_or_404(db, order_id)
    authorize_viewer(db, order, actor[0], actor[1])
    return create_response(
        request,
        status.HTTP_200_OK,
        "Lấy biên bản giao xe thành công",
        get_handover_report(db, order),
    )
