"""Model lưu phản hồi công khai một lần của cửa hàng cho mỗi đánh giá (FR-31)."""

from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Integer, Text

from app.database.database import Base


class ReviewReply(Base):
    """Mỗi đánh giá chỉ có tối đa một phản hồi công khai từ cửa hàng (review_id unique)."""

    __tablename__ = "review_replies"

    reply_id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    review_id = Column(BigInteger, ForeignKey("reviews.review_id"), nullable=False, unique=True, index=True)
    store_id = Column(BigInteger, ForeignKey("stores.store_id"), nullable=False, index=True)
    replied_by = Column(BigInteger, ForeignKey("users.user_id"), nullable=False)
    reply_content = Column(Text, nullable=False)
    is_public = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False)
