"""Tiện ích chuẩn hoá dữ liệu đánh giá (FR-30) và phản hồi cửa hàng (FR-31)."""

import json
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

from app.utils.handover_report_utils import (
    first_image_value,
    iso,
    normalize_images,
    utc_now_naive,
)

COMPLETED_REVIEWABLE_STATUSES = {"Hoàn tất", "Hoàn thành", "Completed"}
MIN_STAR_RATING = 1
MAX_STAR_RATING = 5


def validate_star_rating(raw: Any, field_label: str = "Số sao đánh giá") -> int:
    """Kiểm tra số sao đánh giá phải là số nguyên từ 1 đến 5."""
    if raw is None or isinstance(raw, bool):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{field_label} là bắt buộc và phải từ {MIN_STAR_RATING} đến {MAX_STAR_RATING} sao.",
        )
    try:
        if isinstance(raw, str):
            raw = raw.strip()
        number = float(raw)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{field_label} không hợp lệ (chỉ chấp nhận số nguyên từ 1 đến 5).",
        )

    if not number.is_integer():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{field_label} phải là số nguyên từ 1 đến 5.",
        )
    rating = int(number)
    if rating < MIN_STAR_RATING or rating > MAX_STAR_RATING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{field_label} phải nằm trong khoảng từ {MIN_STAR_RATING} đến {MAX_STAR_RATING} sao.",
        )
    return rating


def normalize_review_tags(raw: Any) -> List[str]:
    """Chuẩn hoá danh sách thẻ nhận xét (mảng, chuỗi JSON hoặc chuỗi phân tách bởi dấu phẩy)."""
    if raw is None or raw == "":
        return []
    items: List[Any]
    if isinstance(raw, (list, tuple)):
        items = list(raw)
    elif isinstance(raw, str):
        stripped = raw.strip()
        if stripped.startswith("["):
            try:
                parsed = json.loads(stripped)
                items = parsed if isinstance(parsed, list) else [stripped]
            except (ValueError, TypeError):
                items = [part for part in stripped.split(",")]
        else:
            items = [part for part in stripped.split(",")]
    else:
        items = [raw]

    seen = set()
    cleaned: List[str] = []
    for item in items:
        text = str(item or "").strip()
        if text and text not in seen:
            seen.add(text)
            cleaned.append(text[:60])
    return cleaned[:10]


def normalize_review_images(
    raw_payload: Dict[str, Any],
    file_items: Optional[List[Tuple[str, Any]]] = None,
    form_values: Optional[List[Tuple[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Chuẩn hoá danh sách ảnh đính kèm trong đánh giá (tùy chọn)."""
    return normalize_images(first_image_value(raw_payload), file_items, form_values)


def build_combined_comment(
    vehicle_comment: Optional[str],
    store_comment: Optional[str],
    general_comment: Optional[str],
) -> str:
    """Tạo chuỗi nhận xét tóm tắt <= 255 ký tự để tương thích cột reviews.comment."""
    if general_comment and general_comment.strip():
        return general_comment.strip()[:255]
    parts = []
    if vehicle_comment and vehicle_comment.strip():
        parts.append(f"Xe: {vehicle_comment.strip()}")
    if store_comment and store_comment.strip():
        parts.append(f"Cửa hàng: {store_comment.strip()}")
    return " | ".join(parts)[:255]


__all__ = [
    "COMPLETED_REVIEWABLE_STATUSES",
    "MAX_STAR_RATING",
    "MIN_STAR_RATING",
    "build_combined_comment",
    "iso",
    "normalize_review_images",
    "normalize_review_tags",
    "utc_now_naive",
    "validate_star_rating",
]
