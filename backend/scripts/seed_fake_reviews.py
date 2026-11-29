import random
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

# Ensure backend/ is on sys.path when executed directly
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.database import SessionLocal
from app.models.order import Order
from app.models.price_table import PriceTable
from app.models.review import Review
from app.models.user import User
from app.models.vehicle import Vehicle

COMMENTS_5_STAR = [
    "Xe chạy rất êm, sạch sẽ và tiết kiệm xăng. Chủ xe hỗ trợ nhiệt tình!",
    "Xe mới, nhận trả xe nhanh gọn, đúng giờ. Rất đáng trải nghiệm.",
    "Động cơ khỏe, phanh và đèn hoạt động tốt, đi đường dài rất yên tâm.",
    "Dịch vụ tuyệt vời, xe đẹp như hình, giá cả hợp lý.",
    "Chủ cửa hàng thân thiện, thủ tục đơn giản, xe vận hành mượt mà.",
    "Rất hài lòng với chất lượng xe, sẽ tiếp tục ủng hộ lần sau!",
]

COMMENTS_4_STAR = [
    "Xe chạy ổn định, tiết kiệm nhiên liệu, thủ tục nhận xe nhanh.",
    "Xe sạch đẹp, vận hành tốt, nhân viên tư vấn nhiệt tình.",
    "Chất lượng xe tốt trong tầm giá, giao xe đúng hẹn.",
    "Xe đi êm, phù hợp di chuyển trong thành phố, khá hài lòng.",
]

# Deterministic 4-5 star patterns so every vehicle gets an average in [4.0, 5.0]
RATING_PATTERNS = [
    [5, 5, 4, 5],       # 4.75
    [5, 4, 5],          # 4.67
    [5, 5, 5, 5],       # 5.00
    [4, 5, 4, 5],       # 4.50
    [5, 5, 4, 5, 5],    # 4.80
    [4, 4, 5, 4],       # 4.25
    [5, 4, 5, 4, 5],    # 4.60
    [4, 5, 4],          # 4.33
    [5, 5, 4, 4, 5],    # 4.60
    [4, 4, 4, 5],       # 4.25
    [5, 5, 5, 4],       # 4.75
    [5, 4, 5, 5],       # 4.75
]


def main() -> None:
    rng = random.Random(20261128)
    db = SessionLocal()
    try:
        vehicles = (
            db.query(Vehicle)
            .filter(Vehicle.status != "Đã xóa")
            .order_by(Vehicle.vehicle_id.asc())
            .all()
        )
        if not vehicles:
            print("No active vehicles found.")
            return

        # Prefer seeded customer accounts (user_id >= 60002), fallback to any users
        reviewers = (
            db.query(User)
            .filter(User.user_id >= 60002)
            .order_by(User.user_id.asc())
            .all()
        )
        if not reviewers:
            reviewers = db.query(User).order_by(User.user_id.asc()).limit(10).all()
        if not reviewers:
            print("No users found to assign as reviewers.")
            return

        created_reviews = 0
        base_date = datetime(2026, 10, 1, 8, 0, 0)

        for idx, vehicle in enumerate(vehicles):
            existing_count = (
                db.query(Review)
                .join(Order, Review.order_id == Order.order_id)
                .filter(Order.vehicle_id == vehicle.vehicle_id)
                .count()
            )
            if existing_count > 0:
                print(
                    f"Skip vehicle {vehicle.vehicle_id} ({vehicle.brand} {vehicle.model}): "
                    f"already has {existing_count} review(s)."
                )
                continue

            price_row = (
                db.query(PriceTable)
                .filter(PriceTable.vehicle_id == vehicle.vehicle_id)
                .order_by(PriceTable.price_id.asc())
                .first()
            )
            daily_amount = Decimal(str(price_row.amount)) if price_row and price_row.amount else Decimal("200000")
            deposit_amount = (daily_amount * Decimal("0.40")).quantize(Decimal("0.01"))
            remaining_amount = daily_amount - deposit_amount

            pattern = RATING_PATTERNS[idx % len(RATING_PATTERNS)]
            for r_idx, stars in enumerate(pattern):
                reviewer = reviewers[(idx * 3 + r_idx) % len(reviewers)]
                start_dt = base_date + timedelta(days=r_idx * 4 + (idx % 3))
                end_dt = start_dt + timedelta(days=1)
                review_dt = end_dt + timedelta(hours=2)

                order = Order(
                    renter_id=reviewer.user_id,
                    vehicle_id=vehicle.vehicle_id,
                    price_id=price_row.price_id if price_row else None,
                    start_time=start_dt,
                    end_time=end_dt,
                    delivery_method="Nhận tại cửa hàng",
                    delivery_distance_km=Decimal("0"),
                    delivery_fee=Decimal("0"),
                    rental_amount=daily_amount,
                    deposit_amount=deposit_amount,
                    remaining_amount=remaining_amount,
                    total_amount=daily_amount,
                    note="Đơn hàng mẫu đã hoàn thành",
                    order_status="Hoàn thành",
                    created_at=start_dt - timedelta(days=1),
                    store_responded_at=start_dt - timedelta(hours=12),
                )
                db.add(order)
                db.flush()

                comment_pool = COMMENTS_5_STAR if stars == 5 else COMMENTS_4_STAR
                comment = rng.choice(comment_pool)
                review = Review(
                    order_id=order.order_id,
                    reviewer_id=reviewer.user_id,
                    rating=stars,
                    comment=comment,
                    created_at=review_dt,
                )
                db.add(review)
                created_reviews += 1

            avg = sum(pattern) / len(pattern)
            print(
                f"Seeded {len(pattern)} reviews for vehicle {vehicle.vehicle_id} "
                f"({vehicle.brand} {vehicle.model}) -> avg {avg:.2f} stars"
            )

        db.commit()
        print(f"Done! Created {created_reviews} fake 4-5 star reviews.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
