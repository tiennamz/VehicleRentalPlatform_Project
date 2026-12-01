"""Dùng chung cho các API biên bản/phí phát sinh: đọc JSON hoặc multipart."""

import json
from typing import Any, Dict, List, Tuple

from fastapi import HTTPException, Request, status

_ORDER_ID_KEYS = ("order_id", "orderId", "order")


async def read_report_request(
    request: Request,
) -> Tuple[Dict[str, Any], List[Tuple[str, Any]], List[Tuple[str, Any]]]:
    """Trả về (payload, files, form_values) từ JSON hoặc form-data."""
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


def extract_order_id(payload: Dict[str, Any], missing_message: str = "Thiếu order_id.") -> int:
    lookup = {str(key).lower(): value for key, value in payload.items()}
    raw = next((lookup[key.lower()] for key in _ORDER_ID_KEYS if key.lower() in lookup), None)
    if raw in (None, ""):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=missing_message)
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="order_id không hợp lệ.")


def register_paths(router, paths, handler, methods=("post",)) -> None:
    """Đăng ký nhiều path tương thích cho cùng một handler."""
    for method in methods:
        register = getattr(router, method)
        for path in paths:
            register(path, status_code=status.HTTP_200_OK)(handler)
