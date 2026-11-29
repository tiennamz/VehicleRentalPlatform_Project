"""Router quản lý người dùng (khóa/mở khóa tài khoản & xem/xét duyệt GPLX) cho chủ cửa hàng."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.schemas.verification_schemas import ReviewKYCRequestSchema
from app.services.store_user_management_services import (
    list_users_for_store_owner,
    update_user_account_status,
)
from app.services.verification_services import review_driver_license
from app.utils.response import create_response
from dependencies.middleware import check_store_staff_or_admin

router = APIRouter(prefix="/stores/users", tags=["Store User Management"])


class AccountStatusUpdateSchema(BaseModel):
    status: str


@router.get("", status_code=status.HTTP_200_OK)
def list_store_users_endpoint(
    request: Request,
    q: Optional[str] = Query(None, description="Tìm theo tên, email, SĐT hoặc số GPLX"),
    account_status: Optional[str] = Query(None, description="Lọc theo trạng thái tài khoản"),
    license_status: Optional[str] = Query(None, description="Lọc theo trạng thái GPLX"),
    db: Session = Depends(get_db),
    current_user: User = Depends(check_store_staff_or_admin),
):
    data = list_users_for_store_owner(
        db=db,
        q=q,
        account_status=account_status,
        license_status=license_status,
    )
    return create_response(request, status.HTTP_200_OK, "Lấy danh sách người dùng thành công", data)


@router.patch("/{user_id}/status", status_code=status.HTTP_200_OK)
def update_store_user_status_endpoint(
    request: Request,
    user_id: int,
    payload: AccountStatusUpdateSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(check_store_staff_or_admin),
):
    data = update_user_account_status(
        db=db,
        target_user_id=user_id,
        new_status=payload.status,
        actor_user_id=current_user.user_id,
    )
    return create_response(request, status.HTTP_200_OK, "Cập nhật trạng thái tài khoản thành công", data)


@router.post("/licenses/{license_id}/review", status_code=status.HTTP_200_OK)
def review_store_user_license_endpoint(
    request: Request,
    license_id: int,
    review_data: ReviewKYCRequestSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(check_store_staff_or_admin),
):
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    result = review_driver_license(
        db=db,
        license_id=license_id,
        staff_user_id=current_user.user_id,
        review_data=review_data,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    response_data = {
        "drivers_license_id": result.drivers_license_id,
        "user_id": result.user_id,
        "license_number": result.license_number,
        "verification_status": result.verification_status,
        "rejected_reason": result.rejected_reason,
        "verified_at": result.verified_at.isoformat() if result.verified_at else None,
        "verified_by": result.verified_by,
    }
    return create_response(request, status.HTTP_200_OK, "Đã cập nhật trạng thái giấy phép lái xe", response_data)
