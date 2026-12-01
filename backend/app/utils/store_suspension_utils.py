"""Tiện ích tính toán tỷ lệ hủy đơn của cửa hàng trong 30 ngày theo BR-08."""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.models.order import Order

BR08_WINDOW_DAYS = 30
BR08_MAX_CANCEL_RATE_PERCENT = Decimal("20.00")
STORE_CANCEL_MARKER = "[Cửa hàng hủy]"

STORE_CANCELLED_STATUSES = {
    "Cửa hàng từ chối",
    "Từ chối",
    "Đã từ chối",
    "Rejected",
}

GENERIC_CANCELLED_STATUSES = {
    "Đã hủy",
    "Cancelled",
}


def get_order_event_timestamp(order: Order) -> Optional[datetime]:
    """Lấy mốc thời gian đại diện của đơn thuê (ưu tiên thời điểm cửa hàng phản hồi/hủy)."""
    ref = order.store_responded_at or order.cancelled_at or order.created_at
    return ref.replace(tzinfo=None) if ref is not None else None


def is_store_cancelled_order(order: Order) -> bool:
    """Xác định đơn bị hủy/từ chối do phía cửa hàng (phân biệt với khách tự hủy hoặc hết hạn)."""
    status_text = str(order.order_status or "").strip()
    if status_text in STORE_CANCELLED_STATUSES:
        return True
    if status_text in GENERIC_CANCELLED_STATUSES:
        has_rejection = bool(order.rejection_reason and str(order.rejection_reason).strip())
        has_marker = STORE_CANCEL_MARKER in str(order.cancel_reason or "")
        return has_rejection or has_marker
    return False


def compute_store_cancellation_metrics(
    orders: List[Order],
    window_days: int = BR08_WINDOW_DAYS,
    threshold_percent: Decimal = BR08_MAX_CANCEL_RATE_PERCENT,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Tính tỷ lệ hủy đơn do cửa hàng trong `window_days` ngày gần nhất."""
    ref_now = (now or datetime.utcnow()).replace(tzinfo=None)
    safe_days = max(1, int(window_days or BR08_WINDOW_DAYS))
    window_start = ref_now - timedelta(days=safe_days)
    threshold = Decimal(str(threshold_percent)).quantize(Decimal("0.01"))

    window_orders: List[Order] = []
    store_cancelled: List[Order] = []
    customer_cancelled = 0
    completed_count = 0

    for order in orders:
        ts = get_order_event_timestamp(order)
        if ts is None or ts < window_start or ts > ref_now:
            continue
        window_orders.append(order)
        status_text = str(order.order_status or "").strip()
        if is_store_cancelled_order(order):
            store_cancelled.append(order)
        elif status_text in GENERIC_CANCELLED_STATUSES:
            customer_cancelled += 1
        elif status_text in {"Hoàn tất", "Hoàn thành", "Completed"}:
            completed_count += 1

    total_count = len(window_orders)
    cancelled_count = len(store_cancelled)
    if total_count > 0:
        cancel_rate = (
            Decimal(cancelled_count) * Decimal("100") / Decimal(total_count)
        ).quantize(Decimal("0.01"))
    else:
        cancel_rate = Decimal("0.00")

    exceeds_threshold = total_count > 0 and cancel_rate > threshold
    latest_store_cancel_at: Optional[datetime] = None
    for cancelled_order in store_cancelled:
        ts = get_order_event_timestamp(cancelled_order)
        if ts is not None and (latest_store_cancel_at is None or ts > latest_store_cancel_at):
            latest_store_cancel_at = ts

    return {
        "window_days": safe_days,
        "window_start": window_start.isoformat(),
        "window_end": ref_now.isoformat(),
        "total_orders": total_count,
        "store_cancelled_orders": cancelled_count,
        "customer_cancelled_orders": customer_cancelled,
        "completed_orders": completed_count,
        "cancel_rate_percent": float(cancel_rate),
        "threshold_percent": float(threshold),
        "exceeds_threshold": exceeds_threshold,
        "latest_store_cancel_at": latest_store_cancel_at,
    }


__all__ = [
    "BR08_MAX_CANCEL_RATE_PERCENT",
    "BR08_WINDOW_DAYS",
    "GENERIC_CANCELLED_STATUSES",
    "STORE_CANCELLED_STATUSES",
    "STORE_CANCEL_MARKER",
    "compute_store_cancellation_metrics",
    "get_order_event_timestamp",
    "is_store_cancelled_order",
]
