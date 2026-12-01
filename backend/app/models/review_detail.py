"""Model lưu chi tiết đánh giá xe và cửa hàng theo từng đơn thuê (FR-30)."""

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, Text

from app.database.database import Base


class ReviewDetail(Base):
    """Mở rộng thông tin chấm điểm xe & cửa hàng gắn với bảng reviews hiện có."""

    __tablename__ = "review_details"

    detail_id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    review_id = Column(BigInteger, ForeignKey("reviews.review_id"), nullable=False, unique=True, index=True)
    order_id = Column(BigInteger, ForeignKey("orders.order_id"), nullable=False, unique=True, index=True)
    store_id = Column(BigInteger, ForeignKey("stores.store_id"), nullable=False, index=True)
    vehicle_id = Column(BigInteger, ForeignKey("vehicles.vehicle_id"), nullable=False, index=True)
    vehicle_rating = Column(Integer, nullable=False)
    store_rating = Column(Integer, nullable=False)
    vehicle_comment = Column(Text, nullable=True)
    store_comment = Column(Text, nullable=True)
    tags_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime, nullable=False)
