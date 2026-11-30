"""Router API biên bản giao xe (FR-26).

Endpoint nhận JSON hoặc multipart/form-data. Toàn bộ nghiệp vụ nằm ở
app.services.handover_report_services; router chỉ đọc payload, phân quyền
và trả response theo chuẩn của dự án.
"""

import json
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.services.handover_report_services import (
    authorize_viewer,
    create_handover_report,
    get_handover_report,
    get_order_or_404,
    role_ids_of,
)
from app.utils.response import create_response
from dependencies.middleware import RoleID, _get_token, get_current_user

router = APIRouter(tags=["FR-26 Biên bản giao xe"])

_REPORTABLE_ROLES = {RoleID.ADMIN, RoleID.STAFF, RoleID.STORE_OWNER}
_ORDER_ID_KEYS = ("order_id", "orderId", "order")


def get_report_actor(
    user: User = Depends(get_current_user),
    token: str = Depends(_get_token),
) -> Tuple[User, Set[int]]:
    """Lấy người dùng hiện tại kèm role (DB trước, fallback sang JWT)."""
    return user, role_ids_of(user, token)


def require_report_staff(
    actor: Tuple[User, Set[int]] = Depends(get_report_actor),
) -> Tuple[User, Set[int]]:
    user, role_ids = actor
    if not role_ids.intersection(_REPORTABLE_ROLES):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ nhân viên cửa hàng, chủ cửa hàng hoặc quản trị viên được lập biên bản giao xe.",
        )
    return actor


async def _read_request(request: Request) -> Tuple[Dict[str, Any], List[Tuple[str, Any]], List[Tuple[str, Any]]]:
    """Đọc payload JSON hoặc form, trả về (payload, files, form_values)."""
    content_type = request.headers.get("content-type", "").lower()
    if "json" in content_type:
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        if isinstance(payload, list):
            payload = {"images": payload}
        if not isinstance(payload, dict):
            payload = {}
        return payload, [], []

    payload: Dict[str, Any] = {}
    file_items: List[Tuple[str, Any]] = []
    form_values: List[Tuple[str, Any]] = []
    try:
        form = await request.form()
    except Exception:
        form = {}
    for key, value in form.multi_items():
        if hasattr(value, "filename"):
            file_items.append((key, value))
            continue
        form_values.append((key, value))
        if key in payload:
            if isinstance(payload[key], list):
                payload[key].append(value)
            else:
                payload[key] = [payload[key], value]
        else:
            payload[key] = value

    embedded = payload.get("data") or payload.get("payload")
    if isinstance(embedded, str):
        try:
            parsed = json.loads(embedded)
            if isinstance(parsed, dict):
                for key, value in parsed.items():
                    payload.setdefault(key, value)
        except (ValueError, TypeError):
            pass
    return payload, file_items, form_values


def _extract_order_id(payload: Dict[str, Any]) -> int:
    lookup = {str(key).lower(): value for key, value in payload.items()}
    raw = next((lookup[key.lower()] for key in _ORDER_ID_KEYS if key.lower() in lookup), None)
    if raw in (None, ""):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thiếu order_id cho biên bản giao xe.",
        )
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="order_id không hợp lệ.")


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
    for path in _CREATE_PATHS:
        router.post(path, status_code=status.HTTP_200_OK)(handler)
    for method in ("put", "patch"):
        getattr(router, method)("/orders/{order_id}/handover-report", status_code=status.HTTP_200_OK)(handler)
    return handler


def _register_read_endpoint(handler):
    for path in _READ_PATHS:
        router.get(path, status_code=status.HTTP_200_OK)(handler)
    return handler


@_register_create_endpoint
async def create_handover_report_endpoint(
    request: Request,
    order_id: int,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """FR-26: Nhân viên cửa hàng lập biên bản giao xe cho một đơn thuê."""
    payload, file_items, form_values = await _read_request(request)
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
    payload, file_items, form_values = await _read_request(request)
    order_id = _extract_order_id(payload)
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
