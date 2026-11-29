import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request
from decimal import Decimal
from typing import Any, Dict, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import PAYOS_API_KEY, PAYOS_CHECKSUM_KEY, PAYOS_CLIENT_ID
from app.models.order import Order
from app.models.transaction import Transaction
from app.services.booking_eligibility_services import INACTIVE_ORDER_STATUSES, get_utc_now

PAYOS_API_BASE = "https://api-merchant.payos.vn/v2/payment-requests"


def _ensure_payos_configured() -> None:
    if not PAYOS_CLIENT_ID or not PAYOS_API_KEY or not PAYOS_CHECKSUM_KEY:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Hệ thống chưa cấu hình thông tin kết nối PayOS.",
        )


def _sign_data(data: Dict[str, Any], checksum_key: str) -> str:
    sorted_keys = sorted(data.keys())
    parts = []
    for k in sorted_keys:
        val = data[k]
        if val is None:
            val_str = ""
        elif isinstance(val, (dict, list)):
            val_str = json.dumps(val, separators=(",", ":"), ensure_ascii=False)
        else:
            val_str = str(val)
        parts.append(f"{k}={val_str}")
    raw = "&".join(parts)
    return hmac.new(
        checksum_key.encode("utf-8"),
        raw.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _payos_request(method: str, url: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    headers = {
        "x-client-id": PAYOS_CLIENT_ID,
        "x-api-key": PAYOS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "VRP-Go-Backend/1.0",
    }
    body_bytes = None
    if payload is not None:
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(url, data=body_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw_resp = resp.read().decode("utf-8")
            return json.loads(raw_resp)
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"PayOS trả về lỗi HTTP {e.code}: {err_body}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Không thể kết nối cổng thanh toán PayOS: {str(e)}",
        )


def _mark_order_paid(
    db: Session,
    order: Order,
    payos_order_code: int,
    amount_vnd: Optional[int] = None,
) -> Transaction:
    txn_code = f"PAYOS-{payos_order_code}"
    now_utc = get_utc_now()

    txn = (
        db.query(Transaction)
        .filter(
            Transaction.order_id == order.order_id,
            Transaction.transaction_code == txn_code,
        )
        .first()
    )
    if not txn:
        txn = (
            db.query(Transaction)
            .filter(
                Transaction.order_id == order.order_id,
                Transaction.transaction_type == "Đặt cọc",
                Transaction.status == "Thành công",
            )
            .order_by(Transaction.transaction_id.desc())
            .first()
        )

    if txn:
        if txn.status != "Thành công":
            txn.status = "Thành công"
            txn.paid_at = now_utc
    else:
        txn = Transaction(
            order_id=order.order_id,
            transaction_code=txn_code,
            payment_method="Chuyển khoản ngân hàng",
            amount=Decimal(str(amount_vnd)) if amount_vnd is not None else (order.deposit_amount or Decimal("0.00")),
            transaction_type="Đặt cọc",
            status="Thành công",
            paid_at=now_utc,
        )
        db.add(txn)

    if order.order_status == "Chờ thanh toán" or not order.order_status:
        order.order_status = "Đang thuê"
    order.confirmation_deadline = None

    db.commit()
    db.refresh(order)
    db.refresh(txn)
    return txn


def create_payos_deposit_link(
    db: Session,
    order_id: int,
    user_id: int,
    return_url: str,
    cancel_url: str,
) -> Dict[str, Any]:
    _ensure_payos_configured()

    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy đơn thuê #{order_id}",
        )
    if order.renter_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền thanh toán cọc cho đơn thuê này.",
        )
    if order.order_status in INACTIVE_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Đơn thuê đang ở trạng thái '{order.order_status}', không thể thanh toán cọc.",
        )

    existing_paid_txn = (
        db.query(Transaction)
        .filter(
            Transaction.order_id == order.order_id,
            Transaction.transaction_type == "Đặt cọc",
            Transaction.status == "Thành công",
        )
        .order_by(Transaction.transaction_id.desc())
        .first()
    )
    if existing_paid_txn and order.order_status != "Chờ thanh toán":
        return {
            "already_paid": True,
            "order": order,
            "transaction": existing_paid_txn,
        }

    amount_vnd = int(round(float(order.deposit_amount or 0)))
    if amount_vnd < 2000:
        amount_vnd = 2000

    # Unique integer orderCode for PayOS (max 9007199254740991)
    payos_order_code = int(f"{order.order_id}{int(time.time()) % 100000:05d}")
    description = f"COC DON {order.order_id}"[:25]
    expired_at = int(time.time()) + 30 * 60

    sig_payload = {
        "amount": amount_vnd,
        "cancelUrl": cancel_url,
        "description": description,
        "orderCode": payos_order_code,
        "returnUrl": return_url,
    }
    signature = _sign_data(sig_payload, PAYOS_CHECKSUM_KEY)

    request_body = {
        "orderCode": payos_order_code,
        "amount": amount_vnd,
        "description": description,
        "returnUrl": return_url,
        "cancelUrl": cancel_url,
        "expiredAt": expired_at,
        "items": [
            {
                "name": f"Dat coc don thue #{order.order_id}",
                "quantity": 1,
                "price": amount_vnd,
            }
        ],
        "signature": signature,
    }

    resp = _payos_request("POST", PAYOS_API_BASE, request_body)
    if resp.get("code") != "00" or not resp.get("data"):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"PayOS từ chối tạo mã thanh toán: {resp.get('desc') or resp}",
        )

    data = resp["data"]
    pending_txn = Transaction(
        order_id=order.order_id,
        transaction_code=f"PAYOS-{payos_order_code}",
        payment_method="Chuyển khoản ngân hàng",
        amount=Decimal(str(amount_vnd)),
        transaction_type="Đặt cọc",
        status="Đang xử lý",
        paid_at=None,
    )
    try:
        db.add(pending_txn)
        db.commit()
    except Exception:
        db.rollback()

    return {
        "already_paid": False,
        "order_id": order.order_id,
        "payos_order_code": payos_order_code,
        "payment_link_id": data.get("paymentLinkId"),
        "checkout_url": data.get("checkoutUrl"),
        "qr_code": data.get("qrCode"),
        "amount": data.get("amount", amount_vnd),
        "description": data.get("description", description),
        "account_number": data.get("accountNumber"),
        "account_name": data.get("accountName"),
        "bin": data.get("bin"),
        "currency": data.get("currency", "VND"),
        "status": data.get("status", "PENDING"),
    }


def check_payos_deposit_status(
    db: Session,
    order_id: int,
    user_id: int,
    payos_order_code: int,
) -> Dict[str, Any]:
    _ensure_payos_configured()

    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy đơn thuê #{order_id}",
        )
    if order.renter_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền kiểm tra thanh toán của đơn thuê này.",
        )

    existing_paid_txn = (
        db.query(Transaction)
        .filter(
            Transaction.order_id == order.order_id,
            Transaction.transaction_type == "Đặt cọc",
            Transaction.status == "Thành công",
        )
        .order_by(Transaction.transaction_id.desc())
        .first()
    )
    if existing_paid_txn and order.order_status != "Chờ thanh toán":
        return {
            "paid": True,
            "payos_status": "PAID",
            "order": order,
            "transaction": existing_paid_txn,
        }

    resp = _payos_request("GET", f"{PAYOS_API_BASE}/{payos_order_code}")
    if resp.get("code") != "00" or not resp.get("data"):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Không thể kiểm tra trạng thái PayOS: {resp.get('desc') or resp}",
        )

    data = resp["data"]
    payos_status = str(data.get("status") or "PENDING").upper()
    amount_paid = int(data.get("amountPaid") or 0)
    amount_total = int(data.get("amount") or 0)

    if payos_status == "PAID" or (amount_total > 0 and amount_paid >= amount_total):
        txn = _mark_order_paid(
            db=db,
            order=order,
            payos_order_code=payos_order_code,
            amount_vnd=amount_total or None,
        )
        return {
            "paid": True,
            "payos_status": "PAID",
            "order": order,
            "transaction": txn,
        }

    if payos_status in {"CANCELLED", "EXPIRED"}:
        pending_txn = (
            db.query(Transaction)
            .filter(
                Transaction.order_id == order.order_id,
                Transaction.transaction_code == f"PAYOS-{payos_order_code}",
                Transaction.status == "Đang xử lý",
            )
            .first()
        )
        if pending_txn:
            pending_txn.status = "Thất bại"
            db.commit()

    return {
        "paid": False,
        "payos_status": payos_status,
        "order": order,
        "transaction": None,
    }


def process_payos_webhook(db: Session, payload: Dict[str, Any]) -> Dict[str, Any]:
    _ensure_payos_configured()

    data = payload.get("data")
    signature = payload.get("signature")
    if not isinstance(data, dict) or not signature:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payload webhook PayOS không hợp lệ.",
        )

    expected_sig = _sign_data(data, PAYOS_CHECKSUM_KEY)
    if not hmac.compare_digest(expected_sig, str(signature)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chữ ký webhook PayOS không hợp lệ.",
        )

    payos_order_code = data.get("orderCode")
    if not payos_order_code:
        return {"processed": False, "reason": "missing_orderCode"}

    txn_code = f"PAYOS-{payos_order_code}"
    txn = db.query(Transaction).filter(Transaction.transaction_code == txn_code).first()
    if not txn:
        return {"processed": False, "reason": "transaction_not_found"}

    order = db.query(Order).filter(Order.order_id == txn.order_id).first()
    if not order:
        return {"processed": False, "reason": "order_not_found"}

    if payload.get("code") == "00" and payload.get("success") is True:
        _mark_order_paid(
            db=db,
            order=order,
            payos_order_code=int(payos_order_code),
            amount_vnd=int(data.get("amount") or 0) or None,
        )
        return {"processed": True, "order_id": order.order_id, "status": "PAID"}

    return {"processed": False, "reason": "payment_not_successful"}
