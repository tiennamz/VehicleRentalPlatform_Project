"""Tiện ích chuẩn hoá và đối chiếu song song biên bản nhận lại xe (FR-28)."""

from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

from app.utils.handover_report_utils import (
    HANDOVER_REPORT_MIN_IMAGES,
    HANDOVER_REQUIRED_ANGLES,
    extract_fuel,
    first_image_value,
    format_number,
    iso,
    normalize_angle,
    normalize_images,
    parse_number,
    utc_now_naive,
)

RETURN_REPORT_DIRECTION_IN = "IN"
RETURN_REPORT_MIN_IMAGES = HANDOVER_REPORT_MIN_IMAGES
RETURN_REQUIRED_ANGLES = HANDOVER_REQUIRED_ANGLES

CANONICAL_ANGLE_ORDER: Tuple[str, ...] = (
    "front",
    "rear",
    "left",
    "right",
    "interior",
    "dashboard",
)

ANGLE_DISPLAY_LABELS: Dict[str, str] = {
    "front": "Mặt trước",
    "rear": "Mặt sau",
    "left": "Bên trái",
    "right": "Bên phải",
    "interior": "Nội thất",
    "dashboard": "Đồng hồ / Mức xăng",
}

_RETURN_IMAGE_KEYS = (
    "return_images",
    "return_photos",
    "return_image_urls",
    "return_photo_urls",
    "returnImages",
    "returnPhotos",
)


def extract_return_image_value(payload: Any) -> Any:
    """Ưu tiên các field ảnh nhận lại, fallback sang danh sách field ảnh chung của FR-26."""
    if isinstance(payload, dict):
        lookup = {str(key).lower(): value for key, value in payload.items()}
        for key in _RETURN_IMAGE_KEYS:
            value = lookup.get(key.lower())
            if value not in (None, "", []):
                return value
    return first_image_value(payload)


def validate_return_images(images: List[Dict[str, Any]]) -> None:
    """Kiểm tra biên bản nhận lại xe có tối thiểu 6 ảnh đúng quy trình như lúc giao."""
    if len(images) < RETURN_REPORT_MIN_IMAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Biên bản nhận lại xe cần tối thiểu 6 ảnh xe theo các góc quy định.",
        )

    angles = [str(image.get("angle")).strip() for image in images if image.get("angle")]
    if len(angles) >= RETURN_REPORT_MIN_IMAGES:
        normalized = [normalize_angle(angle) for angle in angles]
        if len(set(normalized)) < RETURN_REPORT_MIN_IMAGES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="6 ảnh biên bản nhận lại xe phải chụp ở 6 góc khác nhau.",
            )
        if all(angle in RETURN_REQUIRED_ANGLES for angle in normalized) \
                and not RETURN_REQUIRED_ANGLES.issubset(set(normalized)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Biên bản nhận lại xe thiếu một số góc quy định (trước, sau, trái, phải, nội thất, đồng hồ).",
            )


def merge_return_note(existing: Optional[str], mileage: Optional[float], fuel: Any, note: Any) -> str:
    """Tạo ghi chú tình trạng cho bản ghi HandoverRecord chiều IN."""
    previous = (existing or "").strip()
    if "FR-28" in previous:
        previous = ""
    parts = []
    if previous:
        parts.append(previous[:120])
    parts.append(
        "FR-28 | Số km nhận lại: {} | Mức xăng: {}".format(
            format_number(mileage) or "?",
            str(fuel).strip() if fuel is not None else "?",
        )
    )
    if note not in (None, ""):
        parts.append(f"Ghi chú: {str(note).strip()[:80]}")
    return " | ".join(parts)[:255]


def _index_images_by_angle(
    images: List[Dict[str, Any]],
) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """Tách ảnh có góc chụp rõ ràng để ghép cặp theo góc và giữ danh sách ảnh chưa gắn góc."""
    by_angle: Dict[str, Dict[str, Any]] = {}
    untagged: List[Dict[str, Any]] = []
    extra_angles: List[str] = []

    for image in images:
        if not isinstance(image, dict) or not image.get("url"):
            continue
        raw_angle = image.get("angle")
        canonical = normalize_angle(raw_angle) if raw_angle else "unknown"
        normalized_item = {
            "url": image["url"],
            "angle": canonical if canonical != "unknown" else raw_angle,
        }
        if canonical == "unknown" or canonical in by_angle:
            untagged.append(normalized_item)
            continue
        by_angle[canonical] = normalized_item
        if canonical not in CANONICAL_ANGLE_ORDER:
            extra_angles.append(canonical)

    return by_angle, untagged, extra_angles


def build_side_by_side_comparison(
    handover_images: List[Dict[str, Any]],
    return_images: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Ghép song song ảnh lúc giao (OUT) và lúc nhận lại (IN) theo từng góc để hai bên đối chiếu."""
    out_by_angle, out_untagged, out_extras = _index_images_by_angle(handover_images)
    in_by_angle, in_untagged, in_extras = _index_images_by_angle(return_images)

    ordered_angles: List[str] = list(CANONICAL_ANGLE_ORDER)
    for extra in out_extras + in_extras:
        if extra not in ordered_angles:
            ordered_angles.append(extra)

    pairs: List[Dict[str, Any]] = []
    for angle in ordered_angles:
        out_img = out_by_angle.get(angle)
        in_img = in_by_angle.get(angle)
        if angle not in CANONICAL_ANGLE_ORDER and not out_img and not in_img:
            continue
        pairs.append({
            "angle": angle,
            "angle_label": ANGLE_DISPLAY_LABELS.get(angle, angle),
            "handover_image": out_img,
            "return_image": in_img,
            "handover_url": out_img["url"] if out_img else None,
            "return_url": in_img["url"] if in_img else None,
            "has_both": bool(out_img and in_img),
        })

    # Ghép tuần tự các ảnh không gắn tên góc để vẫn hiển thị song song cho hai bên xem.
    max_untagged = max(len(out_untagged), len(in_untagged))
    for idx in range(max_untagged):
        out_img = out_untagged[idx] if idx < len(out_untagged) else None
        in_img = in_untagged[idx] if idx < len(in_untagged) else None
        pairs.append({
            "angle": f"extra_{idx + 1}",
            "angle_label": f"Ảnh đối chiếu #{idx + 1}",
            "handover_image": out_img,
            "return_image": in_img,
            "handover_url": out_img["url"] if out_img else None,
            "return_url": in_img["url"] if in_img else None,
            "has_both": bool(out_img and in_img),
        })

    return pairs


__all__ = [
    "ANGLE_DISPLAY_LABELS",
    "CANONICAL_ANGLE_ORDER",
    "RETURN_REPORT_DIRECTION_IN",
    "RETURN_REPORT_MIN_IMAGES",
    "RETURN_REQUIRED_ANGLES",
    "build_side_by_side_comparison",
    "extract_fuel",
    "extract_return_image_value",
    "iso",
    "merge_return_note",
    "normalize_angle",
    "normalize_images",
    "parse_number",
    "utc_now_naive",
    "validate_return_images",
]
