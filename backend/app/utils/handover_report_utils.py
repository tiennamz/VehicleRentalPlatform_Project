"""Các hàm tiện ích dùng riêng cho biên bản giao xe (FR-26)."""

import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

HANDOVER_REPORT_MIN_IMAGES = 6
HANDOVER_REPORT_DIRECTION_OUT = "OUT"

# Sáu góc quy định của biên bản 6 góc; chấp nhận thêm tên tiếng Việt / tiếng Anh.
HANDOVER_REQUIRED_ANGLES = {"front", "rear", "left", "right", "interior", "dashboard"}
_ANGLE_ALIASES = {
    "front": "front",
    "truoc": "front", "trước": "front", "mat_truoc": "front", "mặt_trước": "front",
    "dau_xe": "front", "đầu_xe": "front", "front_view": "front",
    "rear": "rear", "back": "rear",
    "sau": "rear", "mat_sau": "rear", "mặt_sau": "rear", "duoi_xe": "rear", "đuôi_xe": "rear",
    "left": "left", "left_side": "left",
    "trai": "left", "trái": "left", "ben_trai": "left", "bên_trái": "left",
    "right": "right", "right_side": "right",
    "phai": "right", "phải": "right", "ben_phai": "right", "bên_phải": "right",
    "interior": "interior", "inside": "interior", "cabin": "interior",
    "noi_that": "interior", "nội_thất": "interior", "noithat": "interior",
    "dashboard": "dashboard", "odometer": "dashboard", "dong_ho": "dashboard",
    "đồng_hồ": "dashboard", "xang": "dashboard", "xăng": "dashboard",
    "fuel": "dashboard", "fuel_gauge": "dashboard", "mat_dong_ho": "dashboard",
}

_IMAGE_KEYS = (
    "images", "photos", "image_urls", "photo_urls", "handover_images",
    "vehicle_images", "imageUrls", "photoUrls", "image", "photo",
)
_IMAGE_URL_KEYS = ("url", "img_url", "image_url", "image", "src", "base64", "data", "path")
_IMAGE_ANGLE_KEYS = ("angle", "view", "type", "img_type", "label", "name", "position", "goc")

_FUEL_WORDS = {
    "đầy": 100.0, "day": 100.0, "full": 100.0, "f": 100.0, "đầy bình": 100.0,
    "rỗng": 0.0, "rong": 0.0, "empty": 0.0, "e": 0.0, "hết xăng": 0.0,
    "half": 50.0, "nửa": 50.0, "nửa bình": 50.0, "một nửa": 50.0,
}


def iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


def utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def format_number(value: Optional[float]) -> Optional[str]:
    if value is None:
        return None
    number = float(value)
    return str(int(number)) if number.is_integer() else f"{number:g}"


def normalize_angle(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[\s\-/]+", "_", text)
    text = re.sub(r"[àáạảãâầấậẩẫăằắặẳẵ]", "a", text)
    text = re.sub(r"[èéẹẻẽêềếệểễ]", "e", text)
    text = re.sub(r"[ìíịỉĩ]", "i", text)
    text = re.sub(r"[òóọỏõôồốộổỗơờớợởỡ]", "o", text)
    text = re.sub(r"[ùúụủũưừứựửữ]", "u", text)
    text = re.sub(r"[ỳýỵỷỹ]", "y", text)
    text = text.replace("đ", "d")
    if text in _ANGLE_ALIASES:
        return _ANGLE_ALIASES[text]
    for alias, canonical in _ANGLE_ALIASES.items():
        if alias in text:
            return canonical
    return text or "unknown"


def parse_number(value: Any) -> Optional[float]:
    """Chuyển km / phần trăm về float, chấp nhận chuỗi có đơn vị và dấu phẩy."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).strip().lower()
    if not text:
        return None
    text = re.sub(r"(km|kilometers?|ki[-_]?lo[-_]?met|odometer|percent|%)", "", text).strip()
    text = re.sub(r"\s+", "", text)
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", text):  # 12.345 -> 12345
        text = text.replace(".", "")
    elif re.fullmatch(r"\d{1,3},\d{3}", text):  # 12,345 -> 12345
        text = text.replace(",", "")
    text = text.replace(",", ".")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else None


def extract_fuel(raw: Any) -> Tuple[Optional[float], Any]:
    """Trả về (mức xăng dạng %, giá trị gốc để hiển thị lại cho client)."""
    if raw is None:
        return None, None
    if isinstance(raw, dict):
        for key in ("value", "level", "percent", "amount", "level_percent"):
            if key in raw:
                raw = raw[key]
                break
    if isinstance(raw, bool):
        return None, raw
    if isinstance(raw, (int, float)):
        # Giữ số cho response trả về đúng kiểu number; vẫn lưu % vào DB.
        return float(raw), None

    text = str(raw).strip()
    lowered = text.lower()
    if lowered in _FUEL_WORDS:
        return _FUEL_WORDS[lowered], text

    fraction = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*/\s*(\d+(?:[.,]\d+)?)", lowered)
    if fraction:
        numerator = parse_number(fraction.group(1))
        denominator = parse_number(fraction.group(2))
        if numerator is not None and denominator not in (None, 0):
            return numerator / denominator * 100.0, text

    return parse_number(text), text


def as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    if isinstance(value, dict):
        # Dạng map: {"front": "https://...", "rear": "https://...", ...}
        if value and all(isinstance(item, (str, int, float)) for item in value.values()):
            return [{"url": url, "angle": angle} for angle, url in value.items()]
        return [value]
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.startswith(("[", "{")):
            try:
                return as_list(json.loads(stripped))
            except (ValueError, TypeError):
                pass
        return [value]
    return [value]


def first_image_value(payload: Any) -> Any:
    """Lấy danh sách ảnh từ payload, không phân biệt hoa thường của tên field."""
    if not isinstance(payload, dict):
        return None
    lookup = {str(key).lower(): value for key, value in payload.items()}
    for key in _IMAGE_KEYS:
        value = lookup.get(key.lower())
        if value not in (None, "", []):
            return value
    return None


def normalize_images(
    images_value: Any,
    file_items: Optional[List[Tuple[str, Any]]] = None,
    form_values: Optional[List[Tuple[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Chuẩn hoá ảnh từ JSON (URL/base64) hoặc multipart files."""
    images: List[Dict[str, Any]] = []

    for item in as_list(images_value):
        if isinstance(item, str):
            url, angle = item.strip(), None
        elif isinstance(item, dict):
            url_value = next((item[key] for key in _IMAGE_URL_KEYS if item.get(key) not in (None, "")), "")
            url = str(url_value).strip() if url_value not in (None, "") else ""
            angle_value = next((item[key] for key in _IMAGE_ANGLE_KEYS if item.get(key) not in (None, "")), None)
            if isinstance(angle_value, (list, tuple)):
                angle_value = angle_value[0] if angle_value else None
            angle = str(angle_value).strip() if angle_value not in (None, "") else None
        else:
            continue
        if url:
            images.append({"url": url, "angle": angle})

    for field_name, upload in (file_items or []):
        filename = getattr(upload, "filename", None)
        if not filename:
            continue
        # angle có thể gửi qua field "<name>_angle" hoặc dùng chung "angle"/"view".
        angle_value = _first_value(form_values or [], (f"{field_name}_angle", "angle", "view", "goc"))
        images.append({
            "url": f"uploaded://{filename}",
            "angle": str(angle_value).strip() if angle_value not in (None, "") else None,
        })

    return images


def _first_value(items: List[Tuple[str, Any]], keys: Tuple[str, ...]) -> Any:
    lookup = {str(key).lower(): value for key, value in items}
    for key in keys:
        value = lookup.get(key.lower())
        if value not in (None, "", []):
            return value
    return None


def validate_images(images: List[Dict[str, Any]]) -> None:
    if len(images) < HANDOVER_REPORT_MIN_IMAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Biên bản giao xe cần tối thiểu 6 ảnh xe theo các góc quy định.",
        )

    angles = [str(image.get("angle")).strip() for image in images if image.get("angle")]
    if len(angles) >= HANDOVER_REPORT_MIN_IMAGES:
        normalized = [normalize_angle(angle) for angle in angles]
        if len(set(normalized)) < HANDOVER_REPORT_MIN_IMAGES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="6 ảnh biên bản giao xe phải chụp ở 6 góc khác nhau.",
            )
        if all(angle in HANDOVER_REQUIRED_ANGLES for angle in normalized) \
                and not HANDOVER_REQUIRED_ANGLES.issubset(set(normalized)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Biên bản giao xe thiếu một số góc quy định (trước, sau, trái, phải, nội thất, đồng hồ).",
            )


def merge_report_note(existing: Optional[str], mileage: Optional[float], fuel: Any, note: Any) -> str:
    previous = (existing or "").strip()
    if "FR-26" in previous:
        previous = ""
    parts = []
    if previous:
        parts.append(previous[:120])
    parts.append(
        "FR-26 | Số km: {} | Mức xăng: {}".format(
            format_number(mileage) or "?", str(fuel).strip() if fuel is not None else "?"
        )
    )
    if note not in (None, ""):
        parts.append(f"Ghi chú: {str(note).strip()[:80]}")
    return " | ".join(parts)[:255]
