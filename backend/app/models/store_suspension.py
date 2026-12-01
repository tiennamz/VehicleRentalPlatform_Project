"""Model theo dõi trạng thái tạm khóa gian hàng khi tỷ lệ hủy đơn vượt ngưỡng BR-08."""

from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Integer, Numeric, Text

from app.database.database import Base


class StoreSuspension(Base):
    """Lưu lịch sử và trạng thái tạm khóa gian hàng theo quy tắc BR-08 (>20% trong 30 ngày)."""

    __tablename__ = "store_suspensions"

    suspension_id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    store_id = Column(BigInteger, ForeignKey("stores.store_id"), nullable=False, index=True)
    is_locked = Column(Boolean, nullable=False, default=True, index=True)
    reason = Column(Text, nullable=False)
    cancel_rate_percent = Column(Numeric(5, 2), nullable=False)
    cancelled_orders_count = Column(Integer, nullable=False, default=0)
    total_orders_count = Column(Integer, nullable=False, default=0)
    window_days = Column(Integer, nullable=False, default=30)
    threshold_percent = Column(Numeric(5, 2), nullable=False, default=20.00)
    locked_at = Column(DateTime, nullable=False)
    unlocked_at = Column(DateTime, nullable=True)
    unlocked_by = Column(BigInteger, ForeignKey("users.user_id"), nullable=True)
    unlock_reason = Column(Text, nullable=True)
    updated_at = Column(DateTime, nullable=False)
