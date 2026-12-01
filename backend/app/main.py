from fastapi import FastAPI, Depends, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from app.database.database import Base, engine, get_db, SessionLocal
from app.routers.auth_routers import router as auth_routers
from app.routers.user_routers import router as user_routers
from app.routers.verification_routers import router as verification_routers
from app.routers.audit_routers import router as audit_routers
from app.routers.booking_eligibility_routers import router as booking_eligibility_routers
from app.routers.delivery_routers import router as delivery_routers
from app.routers.payment_routers import router as payment_router
from sqlalchemy.orm import Session
from app.utils.response import handle_exception, create_response
from sqlalchemy import text
from app.core.config import API_KEY, AUTH_DOMAIN, PROJECT_ID, STORAGE_BUCKET, MESSAGING_SENDER_ID, APP_ID, MEASUREMENT_ID
from app.routers.store import router as store_router
from app.routers.vehicle import router as vehicle_router
from app.routers.store_order_confirmation_routers import router as store_order_confirmation_routers
from app.routers.order_cancellation_history_routers import router as order_cancellation_history_routers
from app.routers.handover_confirmation_routers import router as handover_confirmation_routers
from app.routers.handover_report_routers import router as handover_report_routers
from app.routers.return_report_routers import router as return_report_routers
from app.routers.order_surcharge_routers import router as order_surcharge_routers
from app.routers.review_feedback_routers import router as review_feedback_routers
from app.routers.store_suspension_routers import router as store_suspension_routers
from app.routers.reconciliation_routers import router as reconciliation_routers
from app.routers.favorite_vehicle_routers import router as favorite_vehicle_router
from app.routers.system_config_routers import router as system_config_routers
from app.routers.city_analytics_routers import router as city_analytics_routers
from app.routers.store_user_management_routers import router as store_user_management_routers
from app.services.order_expiration_services import auto_cancel_expired_orders
from app.services.handover_report_services import ensure_handover_report_table
from app.services.return_report_services import ensure_return_report_tables
from app.services.order_surcharge_services import ensure_order_surcharge_table
from app.services.review_feedback_services import ensure_review_feedback_tables
from app.services.store_suspension_services import ensure_store_suspension_table
from app.services.order_reminder_services import send_order_reminders
import os
import threading
import time

IS_SERVERLESS = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))

app = FastAPI(
    title='Vehicle Rental Platform',
    version='1.0.0',
    root_path="/api" if IS_SERVERLESS else "",
)


class StripApiPrefixMiddleware:
    """Cho phép backend nhận cả route dạng /api/... (Vercel) và /... (local)."""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope.get("type") in ("http", "websocket"):
            path = scope.get("path", "")
            if path == "/api":
                scope = dict(scope, path="/", root_path="/api")
            elif path.startswith("/api/"):
                scope = dict(scope, path=path[4:], root_path="/api")
        await self.asgi_app(scope, receive, send)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://vehiclerentalplatform-two.vercel.app",
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(StripApiPrefixMiddleware)

handle_exception(app)


def _warm_db_pool():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        pass

def _auto_cancel_expired_orders():
    while True:
        db = SessionLocal()
        try:
            cancelled_count = auto_cancel_expired_orders(db)
            if cancelled_count > 0:
                print(
                    f"[ORDER EXPIRATION] Đã tự động hủy "
                    f"{cancelled_count} đơn quá hạn."
                )
        except Exception as e:
            print(f"[ORDER EXPIRATION] Lỗi: {e}")
        finally:
            db.close()
        time.sleep(30)


def _send_order_reminders():
    while True:
        db = SessionLocal()
        try:
            result = send_order_reminders(db)
            if result["total"] > 0:
                print(
                    f"[ORDER REMINDER] Đã tạo {result['total']} thông báo "
                    f"(nhận xe: {result['pickup']}, trả xe: {result['return']})."
                )
        except Exception as e:
            db.rollback()
            print(f"[ORDER REMINDER] Lỗi: {e}")
        finally:
            db.close()
        time.sleep(30)


@app.on_event("startup")
def warm_up_database_pool():
    if IS_SERVERLESS or os.getenv("TESTING") == "1":
        # Không spawn daemon thread vòng lặp vô hạn trên Serverless (Vercel) hoặc khi chạy pytest
        return
    ensure_handover_report_table()
    ensure_return_report_tables()
    ensure_order_surcharge_table()
    ensure_review_feedback_tables()
    ensure_store_suspension_table()
    threading.Thread(target=_warm_db_pool, daemon=True).start()
    threading.Thread(
        target=_auto_cancel_expired_orders,
        daemon=True
    ).start()
    threading.Thread(
        target=_send_order_reminders,
        daemon=True
    ).start()


if os.getenv("AUTO_CREATE_TABLES", "false").lower() == "true":
    try:
        Base.metadata.create_all(bind=engine)
    except Exception as e:
        print(f"Warning: Could not connect to database on startup: {e}")


@app.get('/', tags=['Check system'])
def root_status():
    return {"status": "ok", "service": "VRP-GO API"}


@app.get('/cron/maintenance', tags=['Check system'])
def run_order_maintenance(db: Session = Depends(get_db)):
    cancelled = auto_cancel_expired_orders(db)
    reminders = send_order_reminders(db)
    return {"cancelled_expired": cancelled, "reminders": reminders}



@app.get('/health/check', tags=['Check system'])
def check_system(request: Request, db: Session = Depends(get_db)):
    try: 
        db.execute(text('SELECT 1'))
        return create_response(
            request,
            status.HTTP_200_OK,
            'Success'
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Can't connect to server: {str(e)}"
        )


@app.get('/firebase')
def get_firebase_config():
    api_key = API_KEY
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Not found Firebase'config"
        )
    return {
        "apiKey": API_KEY,
        "authDomain": AUTH_DOMAIN,
        "projectId": PROJECT_ID,
        "storageBucket": STORAGE_BUCKET,
        "messagingSenderId": MESSAGING_SENDER_ID,
        "appId": APP_ID,
        "measurementId": MEASUREMENT_ID
    }

app.include_router(auth_routers)
app.include_router(user_routers)
app.include_router(verification_routers)
app.include_router(audit_routers)
app.include_router(order_cancellation_history_routers)
app.include_router(handover_confirmation_routers)
app.include_router(handover_report_routers)
app.include_router(return_report_routers)
app.include_router(order_surcharge_routers)
app.include_router(review_feedback_routers)
app.include_router(store_suspension_routers)
app.include_router(reconciliation_routers)
app.include_router(booking_eligibility_routers)
app.include_router(delivery_routers)
app.include_router(store_router)
app.include_router(vehicle_router)
app.include_router(store_order_confirmation_routers)
app.include_router(favorite_vehicle_router)
app.include_router(system_config_routers)
app.include_router(city_analytics_routers)
app.include_router(payment_router)
app.include_router(store_user_management_routers)
