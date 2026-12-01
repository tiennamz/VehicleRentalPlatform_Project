"""Router API cho quy tắc BR-08: Tạm khóa gian hàng khi tỷ lệ hủy đơn vượt 20% trong 30 ngày."""

from typing import Optional, Set, Tuple

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.schemas.store_suspension_schemas import (
    StoreCancelOrderSchema,
    StoreEvaluateBatchSchema,
    StoreUnlockSchema,
)
from app.services.store_suspension_services import (
    evaluate_all_stores_br08,
    evaluate_store_cancellation_br08,
    get_store_or_404,
    list_suspended_stores,
    store_cancel_order_with_br08,
    unlock_store_suspension,
)
from app.utils.response import create_response
from app.utils.store_suspension_utils import BR08_MAX_CANCEL_RATE_PERCENT, BR08_WINDOW_DAYS
from dependencies.middleware import RoleID, check_operator
from dependencies.report_auth import get_report_actor, require_report_staff

router = APIRouter(tags=["BR-08 Tạm khóa gian hàng theo tỷ lệ hủy"])


def _authorize_store_status_viewer(store_owner_id: Optional[int], actor: Tuple[User, Set[int]]) -> None:
    user, role_ids = actor
    if RoleID.ADMIN in role_ids or RoleID.STAFF in role_ids:
        return
    if store_owner_id == user.user_id and RoleID.STORE_OWNER in role_ids:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Bạn không có quyền xem hoặc kiểm tra trạng thái khóa của cửa hàng này.",
    )


@router.get("/stores/{store_id}/cancellation-status", status_code=status.HTTP_200_OK)
@router.get("/api/stores/{store_id}/cancellation-status", status_code=status.HTTP_200_OK)
@router.get("/stores/{store_id}/br08-status", status_code=status.HTTP_200_OK)
def get_store_cancellation_status_endpoint(
    request: Request,
    store_id: int,
    window_days: int = Query(BR08_WINDOW_DAYS, ge=1, le=365),
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(get_report_actor),
):
    """BR-08: Kiểm tra tỷ lệ hủy đơn 30 ngày gần nhất và trạng thái tạm khóa của cửa hàng."""
    store = get_store_or_404(db, store_id)
    _authorize_store_status_viewer(store.owner_id, actor)
    data = evaluate_store_cancellation_br08(
        db=db,
        store_id=store_id,
        window_days=window_days,
        threshold_percent=BR08_MAX_CANCEL_RATE_PERCENT,
        auto_lock=True,
    )
    return create_response(request, status.HTTP_200_OK, "Kiểm tra trạng thái tỷ lệ hủy đơn BR-08 thành công.", data)


@router.post("/stores/{store_id}/evaluate-cancellation-lock", status_code=status.HTTP_200_OK)
@router.post("/api/stores/{store_id}/evaluate-cancellation-lock", status_code=status.HTTP_200_OK)
def evaluate_store_lock_endpoint(
    request: Request,
    store_id: int,
    payload: Optional[StoreEvaluateBatchSchema] = Body(default=None),
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """Đánh giá lại tỷ lệ hủy đơn của một cửa hàng và áp dụng tạm khóa nếu vượt 20%."""
    store = get_store_or_404(db, store_id)
    _authorize_store_status_viewer(store.owner_id, actor)
    data = evaluate_store_cancellation_br08(
        db=db,
        store_id=store_id,
        window_days=payload.window_days if payload else BR08_WINDOW_DAYS,
        threshold_percent=payload.threshold_percent if payload else BR08_MAX_CANCEL_RATE_PERCENT,
        auto_lock=True,
        force=True,
    )
    return create_response(request, status.HTTP_200_OK, "Đánh giá quy tắc tạm khóa BR-08 thành công.", data)


@router.post("/stores/br08/evaluate-all", status_code=status.HTTP_200_OK)
@router.post("/api/stores/br08/evaluate-all", status_code=status.HTTP_200_OK)
def evaluate_all_stores_endpoint(
    request: Request,
    payload: Optional[StoreEvaluateBatchSchema] = Body(default=None),
    current_user: User = Depends(check_operator),
    db: Session = Depends(get_db),
):
    """Vận hành viên / Admin rà soát toàn bộ cửa hàng theo quy tắc BR-08."""
    data = evaluate_all_stores_br08(
        db=db,
        window_days=payload.window_days if payload else BR08_WINDOW_DAYS,
        threshold_percent=payload.threshold_percent if payload else BR08_MAX_CANCEL_RATE_PERCENT,
    )
    return create_response(request, status.HTTP_200_OK, "Rà soát tạm khóa gian hàng theo BR-08 thành công.", data)


@router.get("/stores/br08/suspended", status_code=status.HTTP_200_OK)
@router.get("/api/stores/br08/suspended", status_code=status.HTTP_200_OK)
def list_suspended_stores_endpoint(
    request: Request,
    current_user: User = Depends(check_operator),
    db: Session = Depends(get_db),
):
    """Xem danh sách gian hàng đang bị tạm khóa theo BR-08."""
    return create_response(
        request,
        status.HTTP_200_OK,
        "Lấy danh sách gian hàng đang tạm khóa thành công.",
        list_suspended_stores(db),
    )


@router.post("/stores/orders/{order_id}/store-cancel", status_code=status.HTTP_200_OK)
@router.post("/api/stores/orders/{order_id}/store-cancel", status_code=status.HTTP_200_OK)
def store_cancel_order_endpoint(
    request: Request,
    order_id: int,
    payload: StoreCancelOrderSchema,
    db: Session = Depends(get_db),
    actor: Tuple[User, Set[int]] = Depends(require_report_staff),
):
    """Cửa hàng hủy/từ chối đơn thuê và tự động kiểm tra khóa gian hàng nếu vượt 20% trong 30 ngày."""
    data = store_cancel_order_with_br08(
        db=db,
        order_id=order_id,
        actor_user=actor[0],
        role_ids=actor[1],
        reason=payload.reason,
    )
    return create_response(
        request,
        status.HTTP_200_OK,
        "Đã ghi nhận cửa hàng hủy đơn và cập nhật đánh giá BR-08.",
        data,
    )


@router.post("/stores/{store_id}/unlock", status_code=status.HTTP_200_OK)
@router.post("/api/stores/{store_id}/unlock", status_code=status.HTTP_200_OK)
def unlock_store_endpoint(
    request: Request,
    store_id: int,
    payload: Optional[StoreUnlockSchema] = Body(default=None),
    current_user: User = Depends(check_operator),
    db: Session = Depends(get_db),
):
    """Quản trị viên / vận hành viên mở khóa gian hàng đang bị tạm khóa."""
    data = unlock_store_suspension(
        db=db,
        store_id=store_id,
        admin_user=current_user,
        unlock_reason=payload.unlock_reason if payload else None,
    )
    return create_response(request, status.HTTP_200_OK, "Đã mở khóa gian hàng thành công.", data)
