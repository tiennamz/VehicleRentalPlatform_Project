from sqlalchemy import Column, BigInteger, Integer, DateTime, String, Text, ForeignKey
from app.database.database import Base
from sqlalchemy.orm import relationship
    
class Notification(Base):
    __tablename__ = "notifications"
    notification_id = Column(BigInteger().with_variant(Integer, 'sqlite'), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.user_id"))
    title = Column(String(255))
    content = Column(Text)
    notification_type = Column(String(255))
    send_at = Column(DateTime)

    user = relationship("User", back_populates="notifications")