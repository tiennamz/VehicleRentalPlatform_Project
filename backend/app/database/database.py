import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.core.config import DB_PASSWORD, DB_PORT, DB_USER, DB_HOST, DB_NAME

try:
    import certifi
    _CA_PATH = certifi.where()
except Exception:
    _CA_PATH = None

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?ssl_verify_cert=true"

IS_SERVERLESS = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
_CONNECT_ARGS = {"connect_timeout": 15}
if _CA_PATH:
    _CONNECT_ARGS["ssl"] = {"ca": _CA_PATH}

engine = create_engine(
    DATABASE_URL,
    # 1. BẮT BUỘC: Kiểm tra kết nối còn sống không trước khi thực thi query.
    # Nếu TiDB đã ngắt, SQLAlchemy sẽ tự hủy kết nối cũ và tạo kết nối mới.
    pool_pre_ping=True,
    
    # 2. Làm mới kết nối định kỳ mỗi 4 phút (240s) trước khi TiDB kịp ngắt
    pool_recycle=240,
    
    # 3. Giới hạn số lượng kết nối mở cùng lúc (phù hợp gói Serverless)
    pool_size=2 if IS_SERVERLESS else 5,
    max_overflow=3 if IS_SERVERLESS else 10,
    
    # 4. Tăng thời gian chờ kết nối lên 15s (phòng lúc TiDB Serverless đang "thức dậy")
    connect_args=_CONNECT_ARGS
)

Base = declarative_base()
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()