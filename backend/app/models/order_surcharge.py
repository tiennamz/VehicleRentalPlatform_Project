"""Model lưu phí phát sinh khi trả xe (FR-29)."""

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, Numeric, String, Text

from app.database.database import Base


class OrderSurcharge(Base):
    """Khoản phí hư hỏng / trả trễ được nhân viên ghi nhận trước khi tất toán."""

    __tablename__ = "order_surcharges"

    surcharge_id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    order_id = Column(BigInteger, ForeignKey("orders.order_id"), nullable=False, index=True)
    handover_id = Column(BigInteger, ForeignKey("handover_records.handover_id"), nullable=True)
    staff_id = Column(BigInteger, ForeignKey("users.user_id"), nullable=True)
    charge_type = Column(String(50), nullable=False, default="damage")
    amount = Column(Numeric(14, 2), nullable=False)
    description = Column(Text, nullable=False)
    image_urls_json = Column(Text, nullable=False, default="[]")
    status = Column(String(40), nullable=False, default="Chờ tất toán")
    created_at = Column(DateTime, nullable=False)
    settled_at = Column(DateTime, nullable=True)
