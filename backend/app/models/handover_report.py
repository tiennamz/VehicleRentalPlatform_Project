"""Model lưu biên bản giao xe (FR-26)."""

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, Numeric, String, Text

from app.database.database import Base


class HandoverReport(Base):
    """Biên bản bàn giao xe: tối thiểu 6 ảnh, số km và mức xăng hiện tại."""

    __tablename__ = "handover_reports"

    report_id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    order_id = Column(BigInteger, ForeignKey("orders.order_id"), nullable=False, index=True)
    handover_id = Column(BigInteger, ForeignKey("handover_records.handover_id"), nullable=True)
    staff_id = Column(BigInteger, ForeignKey("users.user_id"), nullable=True)
    direction = Column(String(20), nullable=False, default="OUT")
    mileage_km = Column(Numeric(12, 2), nullable=True)
    fuel_percent = Column(Numeric(5, 2), nullable=True)
    fuel_label = Column(String(100), nullable=True)
    image_urls_json = Column(Text, nullable=False, default="[]")
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False)
