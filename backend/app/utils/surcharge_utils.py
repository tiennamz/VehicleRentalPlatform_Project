"""Tiện ích chuẩn hoá phí phát sinh và tính toán tất toán đơn thuê (FR-29)."""

from decimal import Decimal, InvalidOperation
import re
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

from app.models.order import Order
from app.models.order_surcharge import OrderSurcharge
from app.utils.handover_report_utils import (
    first_image_value,
    iso,
    normalize_images,
    utc_now_naive,
)

SURCHARGE_STATUS_PENDING = "Chờ tất toán"
SURCHARGE_STATUS_SETTLED = "Đã tất toán"

CHARGE_TYPE_LABELS: Dict[str, str] = {
    "damage": "Hư hỏng",
    "late_return": "Trả xe trễ",
    "fuel": "Nhiên liệu",
    "other": "Phí phát sinh khác",
}

_CHARGE_TYPE_ALIASES: Dict[str, str] = {
    "damage": "damage",
    "hu_hong": "damage",
    "hư_hỏng": "damage",
    "repair": "damage",
    "sua_chua": "damage",
    "sửa_chữa": "damage",
    "late": "late_return",
    "late_return": "late_return",
    "late_fee": "late_return",
    "overtime": "late_return",
    "tra_tre": "late_return",
    "trả_trễ": "late_return",
    "tra_muon": "late_return",
    "trả_muộn": "late_return",
    "fuel": "fuel",
    "xang": "fuel",
    "xăng": "fuel",
    "nhien_lieu": "fuel",
    "nhiên_liệu": "fuel",
    "other": "other",
    "khac": "other",
    "khác": "other",
}

_EVIDENCE_IMAGE_KEYS = (
    "evidence_images",
    "evidence_image_urls",
    "evidenceImages",
    "proof_images",
    "proof_urls",
    "damage_images",
)

ALLOWED_PAYMENT_METHODS = (
    "Tiền mặt",
    "Thẻ tín dụng",
    "Chuyển khoản ngân hàng",
)


def _strip_accents_key(text: str) -> str:
    cleaned = re.sub(r"[\s\-/]+", "_", text.strip().lower())
    cleaned = re.sub(r"[àáạảãâầấậẩẫăằắặẳẵ]", "a", cleaned)
    cleaned = re.sub(r"[èéẹẻẽêềếệểễ]", "e", cleaned)
    cleaned = re.sub(r"[ìíịỉĩ]", "i", cleaned)
    cleaned = re.sub(r"[òóọỏõôồốộổỗơờớợởỡ]", "o", cleaned)
    cleaned = re.sub(r"[ùúụủũưừứựửữ]", "u", cleaned)
    cleaned = re.sub(r"[ỳýỵỷỹ]", "y", cleaned)
    return cleaned.replace("đ", "d")


def normalize_charge_type(raw: Any) -> str:
    """Chuẩn hoá loại phí phát sinh (hư hỏng / trả trễ / nhiên liệu / khác)."""
    if raw is None or str(raw).strip() == "":
        return "damage"
    key = _strip_accents_key(str(raw))
    if key in _CHARGE_TYPE_ALIASES:
        return _CHARGE_TYPE_ALIASES[key]
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Loại phí phát sinh không hợp lệ (chỉ chấp nhận: damage/hư hỏng, late_return/trả trễ, fuel/nhiên liệu, other/khác).",
    )


def parse_positive_amount(raw: Any) -> Decimal:
    """Chuyển đổi và kiểm tra số tiền phí phát sinh phải > 0."""
    if raw is None or isinstance(raw, bool):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Số tiền phí phát sinh là bắt buộc và phải lớn hơn 0.",
        )

    if isinstance(raw, (int, float, Decimal)):
        try:
            amount = Decimal(str(raw))
        except InvalidOperation:
            amount = Decimal("0")
    else:
        text = str(raw).strip().lower()
        text = re.sub(r"(vnđ|vnd|đ|d)", "", text).strip()
        text = re.sub(r"\s+", "", text)
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", text):
            text = text.replace(".", "")
        elif re.fullmatch(r"\d{1,3}(?:,\d{3})+", text):
            text = text.replace(",", "")
        else:
            text = text.replace(",", ".")
        try:
            amount = Decimal(text)
        except InvalidOperation:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Số tiền phí phát sinh không hợp lệ.",
            )

    if amount <= Decimal("0.00"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Số tiền phí phát sinh phải lớn hơn 0.",
        )
    return amount.quantize(Decimal("0.01"))


def extract_surcharge_evidence_value(payload: Any) -> Any:
    """Lấy danh sách ảnh minh chứng từ payload JSON hoặc form."""
    if isinstance(payload, dict):
        lookup = {str(key).lower(): value for key, value in payload.items()}
        for key in _EVIDENCE_IMAGE_KEYS:
            value = lookup.get(key.lower())
            if value not in (None, "", []):
                return value
    return first_image_value(payload)


def normalize_and_validate_evidence_images(
    raw_payload: Dict[str, Any],
    file_items: Optional[List[Tuple[str, Any]]] = None,
    form_values: Optional[List[Tuple[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Chuẩn hoá và bắt buộc tối thiểu 1 ảnh minh chứng cho khoản phí phát sinh."""
    images = normalize_images(extract_surcharge_evidence_value(raw_payload), file_items, form_values)
    if not images:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Khoản phí phát sinh phải kèm theo ít nhất 1 ảnh minh chứng.",
        )
    return images


def normalize_payment_method(raw: Optional[str]) -> str:
    """Đảm bảo phương thức thanh toán khớp Enum trong bảng transactions."""
    if not raw or not str(raw).strip():
        return "Tiền mặt"
    cleaned = str(raw).strip()
    if cleaned in ALLOWED_PAYMENT_METHODS:
        return cleaned
    lowered = cleaned.lower()
    if lowered in {"cash", "tien_mat", "tiền mặt"}:
        return "Tiền mặt"
    if lowered in {"card", "credit_card", "the_tin_dung", "thẻ tín dụng"}:
        return "Thẻ tín dụng"
    if lowered in {"bank", "bank_transfer", "chuyen_khoan", "chuyển khoản", "chuyển khoản ngân hàng"}:
        return "Chuyển khoản ngân hàng"
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Phương thức thanh toán không hợp lệ (Tiền mặt, Thẻ tín dụng, Chuyển khoản ngân hàng).",
    )


def calculate_settlement_breakdown(
    order: Order,
    surcharges: List[OrderSurcharge],
) -> Dict[str, Any]:
    """Tính toán tổng kết tài chính khi tất toán đơn có kèm phí phát sinh."""
    delivery = max(Decimal("0.00"), Decimal(str(order.delivery_fee or 0))).quantize(Decimal("0.01"))
    rental = max(Decimal("0.00"), Decimal(str(order.rental_amount or 0))).quantize(Decimal("0.01"))
    if rental <= Decimal("0.00") and order.total_amount:
        rental = max(Decimal("0.00"), Decimal(str(order.total_amount)) - delivery).quantize(Decimal("0.01"))

    base_total = (rental + delivery).quantize(Decimal("0.01"))
    deposit = max(Decimal("0.00"), Decimal(str(order.deposit_amount or 0))).quantize(Decimal("0.01"))
    remaining = max(Decimal("0.00"), Decimal(str(order.remaining_amount or 0))).quantize(Decimal("0.01"))

    total_surcharge = sum(
        (Decimal(str(item.amount or 0)) for item in surcharges),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))
    pending_surcharge = sum(
        (Decimal(str(item.amount or 0)) for item in surcharges if item.status == SURCHARGE_STATUS_PENDING),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))
    settled_surcharge = sum(
        (Decimal(str(item.amount or 0)) for item in surcharges if item.status == SURCHARGE_STATUS_SETTLED),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    final_total = (base_total + total_surcharge).quantize(Decimal("0.01"))
    deposit_deducted = min(deposit, total_surcharge).quantize(Decimal("0.01"))
    deposit_refund = max(Decimal("0.00"), deposit - total_surcharge).quantize(Decimal("0.01"))
    extra_beyond_deposit = max(Decimal("0.00"), total_surcharge - deposit).quantize(Decimal("0.01"))
    net_settlement = (remaining + total_surcharge).quantize(Decimal("0.01"))

    return {
        "rental_amount": float(rental),
        "delivery_fee": float(delivery),
        "base_total_amount": float(base_total),
        "deposit_amount": float(deposit),
        "remaining_amount": float(remaining),
        "surcharge_count": len(surcharges),
        "pending_count": sum(1 for item in surcharges if item.status == SURCHARGE_STATUS_PENDING),
        "settled_count": sum(1 for item in surcharges if item.status == SURCHARGE_STATUS_SETTLED),
        "total_surcharge_amount": float(total_surcharge),
        "pending_surcharge_amount": float(pending_surcharge),
        "settled_surcharge_amount": float(settled_surcharge),
        "final_total_amount": float(final_total),
        "deposit_deducted_amount": float(deposit_deducted),
        "deposit_refund_amount": float(deposit_refund),
        "extra_payable_beyond_deposit": float(extra_beyond_deposit),
        "net_settlement_amount": float(net_settlement),
    }


__all__ = [
    "ALLOWED_PAYMENT_METHODS",
    "CHARGE_TYPE_LABELS",
    "SURCHARGE_STATUS_PENDING",
    "SURCHARGE_STATUS_SETTLED",
    "calculate_settlement_breakdown",
    "extract_surcharge_evidence_value",
    "iso",
    "normalize_and_validate_evidence_images",
    "normalize_charge_type",
    "normalize_payment_method",
    "parse_positive_amount",
    "utc_now_naive",
]
