"""Dependency xác thực dùng chung cho các API biên bản/phí phát sinh."""

from typing import Set, Tuple

from fastapi import Depends, HTTPException, status

from app.models.user import User
from dependencies.middleware import RoleID, _get_token, get_current_user, get_user_role_ids

REPORTABLE_ROLES = {RoleID.ADMIN, RoleID.STAFF, RoleID.STORE_OWNER}


def get_report_actor(
    user: User = Depends(get_current_user),
    token: str = Depends(_get_token),
) -> Tuple[User, Set[int]]:
    """Lấy người dùng hiện tại kèm role (DB trước, fallback sang JWT)."""
    return user, get_user_role_ids(user, token=token)


def require_report_staff(
    actor: Tuple[User, Set[int]] = Depends(get_report_actor),
) -> Tuple[User, Set[int]]:
    user, role_ids = actor
    if not role_ids.intersection(REPORTABLE_ROLES):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ nhân viên cửa hàng, chủ cửa hàng hoặc quản trị viên được thực hiện thao tác này.",
        )
    return actor
