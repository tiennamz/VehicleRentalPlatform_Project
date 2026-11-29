"""Service quản lý người dùng và xét duyệt GPLX cho giao diện chủ cửa hàng."""

from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.drivers_license import DriverLicense
from app.models.user import User
from app.utils.cloudinary_helper import build_viewable_kyc_url
from dependencies.middleware import ROLE_NAMES, get_user_role_ids


VALID_ACCOUNT_STATUSES = {"Hoạt động", "Không hoạt động"}


def _serialize_driver_license(lic: Optional[DriverLicense]) -> Optional[Dict[str, Any]]:
    if not lic:
        return None
    return {
        "drivers_license_id": lic.drivers_license_id,
        "user_id": lic.user_id,
        "license_number": lic.license_number,
        "license_class": lic.license_class,
        "issue_date": lic.issue_date.isoformat() if lic.issue_date else None,
        "expiry_date": lic.expiry_date.isoformat() if lic.expiry_date else None,
        "img_license_front": build_viewable_kyc_url(getattr(lic, "img_license_front", None)),
        "img_license_back": build_viewable_kyc_url(getattr(lic, "img_license_back", None)),
        "verification_status": lic.verification_status,
        "rejected_reason": lic.rejected_reason,
        "verified_at": lic.verified_at.isoformat() if lic.verified_at else None,
        "verified_by": lic.verified_by,
    }


def _serialize_user_row(user: User) -> Dict[str, Any]:
    role_ids = sorted(get_user_role_ids(user))
    role_names = [ROLE_NAMES.get(rid, str(rid)) for rid in role_ids]
    return {
        "user_id": user.user_id,
        "fullname": user.fullname,
        "email": user.email,
        "phone_number": user.phone_number,
        "address": user.address,
        "gender": user.gender,
        "avatar_url": user.avatar_url,
        "status": user.status or "Hoạt động",
        "role_ids": role_ids,
        "role_names": role_names,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "driver_license": _serialize_driver_license(user.drivers_license),
    }


def list_users_for_store_owner(
    db: Session,
    q: Optional[str] = None,
    account_status: Optional[str] = None,
    license_status: Optional[str] = None,
) -> Dict[str, Any]:
    """Lấy danh sách người dùng kèm thông tin GPLX và thống kê tổng quan."""
    all_users: List[User] = (
        db.query(User)
        .options(joinedload(User.drivers_license), joinedload(User.user_roles))
        .order_by(User.created_at.desc(), User.user_id.desc())
        .all()
    )

    summary = {
        "total": len(all_users),
        "active": sum(1 for u in all_users if (u.status or "Hoạt động") == "Hoạt động"),
        "locked": sum(1 for u in all_users if u.status == "Không hoạt động"),
        "pending_license": sum(
            1 for u in all_users if u.drivers_license and u.drivers_license.verification_status == "Đang chờ"
        ),
        "approved_license": sum(
            1 for u in all_users if u.drivers_license and u.drivers_license.verification_status == "Đã xác thực"
        ),
        "rejected_license": sum(
            1 for u in all_users if u.drivers_license and u.drivers_license.verification_status == "Bị từ chối"
        ),
    }

    q_clean = (q or "").strip().lower()
    acct_clean = (account_status or "").strip()
    lic_clean = (license_status or "").strip()

    filtered: List[User] = []
    for u in all_users:
        u_status = u.status or "Hoạt động"
        if acct_clean and u_status != acct_clean:
            continue

        lic_status = u.drivers_license.verification_status if u.drivers_license else "Chưa nộp"
        if lic_clean and lic_status != lic_clean:
            continue

        if q_clean:
            haystack = " ".join([
                str(u.fullname or ""),
                str(u.email or ""),
                str(u.phone_number or ""),
                str(u.drivers_license.license_number if u.drivers_license else ""),
            ]).lower()
            if q_clean not in haystack:
                continue

        filtered.append(u)

    return {
        "summary": summary,
        "users": [_serialize_user_row(u) for u in filtered],
    }


def update_user_account_status(
    db: Session,
    target_user_id: int,
    new_status: str,
    actor_user_id: int,
) -> Dict[str, Any]:
    """Khóa hoặc mở khóa tài khoản người dùng."""
    clean_status = (new_status or "").strip()
    if clean_status not in VALID_ACCOUNT_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Trạng thái tài khoản không hợp lệ. Chỉ chấp nhận 'Hoạt động' hoặc 'Không hoạt động'.",
        )

    if target_user_id == actor_user_id and clean_status == "Không hoạt động":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể tự khóa tài khoản đang đăng nhập.",
        )

    user = (
        db.query(User)
        .options(joinedload(User.drivers_license), joinedload(User.user_roles))
        .filter(User.user_id == target_user_id)
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy người dùng với ID {target_user_id}.",
        )

    user.status = clean_status
    db.commit()
    db.refresh(user)
    return _serialize_user_row(user)
