import sys
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.database import SessionLocal
from app.models.order import Order
from app.models.price_table import PriceTable
from app.models.transaction import Transaction
from app.models.user import User
from app.models.vehicle import Vehicle

SEED_NOTE = "[SEED_NOV_2026_REPORT]"

# (day_in_nov_2026, hours, delivery_fee_vnd)
SCHEDULE_PLAN = [
    # Tuần 1 (02-08/11)
    (3, 4, 0),
    (5, 6, 50000),
    (7, 5, 0),
    (8, 8, 60000),
    # Tuần 2 (09-15/11)
    (10, 4, 0),
    (12, 5, 45000),
    (14, 6, 0),
    (15, 3, 50000),
    # Tuần 3 (16-22/11)
    (17, 5, 0),
    (19, 4, 55000),
    (21, 7, 0),
    (22, 6, 40000),
    # Tuần 4 (23-29/11)
    (24, 5, 0),
    (26, 4, 50000),
    (28, 6, 0),
    (29, 8, 65000),
]


def main() -> None:
    db = SessionLocal()
    try:
        already = db.query(Order).filter(Order.note == SEED_NOTE).count()
        if already > 0:
            print(f"Already seeded {already} November 2026 completed orders. Skipping.")
            return

        vehicles = (
            db.query(Vehicle)
            .filter(Vehicle.status != "Đã xóa")
            .order_by(Vehicle.vehicle_id.asc())
            .all()
        )
        renters = (
            db.query(User)
            .filter(User.user_id >= 60002)
            .order_by(User.user_id.asc())
            .all()
        )
        if not vehicles or not renters:
            print("Missing vehicles or renters.")
            return

        total_rental = Decimal("0.00")
        total_delivery = Decimal("0.00")
        total_commission = Decimal("0.00")

        for idx, (day, hours, deliv_vnd) in enumerate(SCHEDULE_PLAN):
            v = vehicles[idx % len(vehicles)]
            r = renters[idx % len(renters)]
            price_row = (
                db.query(PriceTable)
                .filter(PriceTable.vehicle_id == v.vehicle_id)
                .order_by(PriceTable.price_id.desc())
                .first()
            )
            unit_price = Decimal(str(price_row.amount)) if price_row and price_row.amount else Decimal("200000.00")
            rental_amount = (unit_price * Decimal(hours)).quantize(Decimal("0.01"))
            delivery_fee = Decimal(str(deliv_vnd)).quantize(Decimal("0.01"))
            total_amount = (rental_amount + delivery_fee).quantize(Decimal("0.01"))
            deposit_amount = (total_amount * Decimal("0.40")).quantize(Decimal("0.01"))
            remaining_amount = (total_amount - deposit_amount).quantize(Decimal("0.01"))
            commission_rate = Decimal("12.00")
            commission_amount = (rental_amount * commission_rate / Decimal("100")).quantize(Decimal("0.01"))

            start_dt = datetime(2026, 11, day, 8 + (idx % 3), 0, 0)
            end_dt = start_dt + timedelta(hours=hours)
            created_dt = start_dt - timedelta(hours=3)

            order = Order(
                renter_id=r.user_id,
                vehicle_id=v.vehicle_id,
                price_id=price_row.price_id if price_row else None,
                start_time=start_dt,
                end_time=end_dt,
                delivery_method="Giao tận nơi" if deliv_vnd > 0 else "Nhận tại cửa hàng",
                delivery_address="Quận Hải Châu, Đà Nẵng" if deliv_vnd > 0 else None,
                delivery_distance_km=Decimal("2.00") if deliv_vnd > 0 else Decimal("0.00"),
                delivery_fee=delivery_fee,
                rental_amount=rental_amount,
                deposit_amount=deposit_amount,
                remaining_amount=remaining_amount,
                total_amount=total_amount,
                note=SEED_NOTE,
                order_status="Hoàn thành",
                created_at=created_dt,
                store_responded_at=created_dt + timedelta(minutes=15),
                commission_rate=commission_rate,
                commission_amount=commission_amount,
            )
            db.add(order)
            db.flush()

            db.add(
                Transaction(
                    order_id=order.order_id,
                    transaction_code=f"PAYOS-NOV-{order.order_id}-DEP",
                    payment_method="Chuyển khoản ngân hàng",
                    amount=deposit_amount,
                    transaction_type="Đặt cọc",
                    status="Thành công",
                    paid_at=created_dt + timedelta(minutes=5),
                )
            )
            db.add(
                Transaction(
                    order_id=order.order_id,
                    transaction_code=f"TXN-NOV-{order.order_id}-REM",
                    payment_method="Tiền mặt",
                    amount=remaining_amount,
                    transaction_type="Thanh toán phần còn lại",
                    status="Thành công",
                    paid_at=end_dt,
                )
            )

            total_rental += rental_amount
            total_delivery += delivery_fee
            total_commission += commission_amount

            print(
                f"Order #{order.order_id} | {start_dt.strftime('%d/%m/%Y')} | "
                f"{v.brand} {v.model} ({hours}h) | Thuê: {rental_amount:,.0f}đ | "
                f"Giao: {delivery_fee:,.0f}đ | Tổng: {total_amount:,.0f}đ | HH 12%: {commission_amount:,.0f}đ"
            )

        db.commit()
        net_payout = total_rental - total_commission + total_delivery
        print(
            f"\nDone! Seeded {len(SCHEDULE_PLAN)} completed orders in Nov 2026.\n"
            f"Total rental: {total_rental:,.0f}đ | Total delivery: {total_delivery:,.0f}đ | "
            f"Total gross: {(total_rental + total_delivery):,.0f}đ | "
            f"Commission (12% rental): {total_commission:,.0f}đ | Net payout: {net_payout:,.0f}đ"
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
