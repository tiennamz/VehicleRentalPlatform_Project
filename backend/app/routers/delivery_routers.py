from typing import Optional
from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.user import User
from app.schemas.delivery_schemas import (
    DeliveryConfigSchema,
    DeliveryFeeCalculateRequestSchema,
)
from app.services.delivery_services import (
    get_delivery_config,
    update_delivery_config,
    calculate_and_validate_delivery_fee,
)
from app.services.maps_services import (
    resolve_delivery_distance_from_store,
    search_delivery_places,
)
from app.utils.response import create_response
from dependencies.middleware import check_admin

router = APIRouter(tags=["Delivery Configuration & Fee Calculation"])


@router.get("/delivery-config", status_code=status.HTTP_200_OK)
def get_delivery_config_endpoint(
    request: Request,
    db: Session = Depends(get_db),
):
    cfg = get_delivery_config(db)
    data = {
        "allow_store_pickup": cfg["allow_store_pickup"],
        "allow_home_delivery": cfg["allow_home_delivery"],
        "max_delivery_radius_km": float(cfg["max_delivery_radius_km"]),
        "delivery_base_fee": float(cfg["delivery_base_fee"]),
        "delivery_fee_per_km": float(cfg["delivery_fee_per_km"]),
    }
    return create_response(request, status.HTTP_200_OK, "Lấy cấu hình giao nhận thành công", data)


@router.put("/admin/delivery-config", status_code=status.HTTP_200_OK)
def update_delivery_config_endpoint(
    request: Request,
    config_data: DeliveryConfigSchema,
    current_user: User = Depends(check_admin),
    db: Session = Depends(get_db),
):
    cfg = update_delivery_config(db, config_data)
    data = {
        "allow_store_pickup": cfg["allow_store_pickup"],
        "allow_home_delivery": cfg["allow_home_delivery"],
        "max_delivery_radius_km": float(cfg["max_delivery_radius_km"]),
        "delivery_base_fee": float(cfg["delivery_base_fee"]),
        "delivery_fee_per_km": float(cfg["delivery_fee_per_km"]),
    }
    return create_response(request, status.HTTP_200_OK, "Cập nhật cấu hình giao nhận thành công", data)


@router.post("/delivery-config/calculate-fee", status_code=status.HTTP_200_OK)
def calculate_delivery_fee_endpoint(
    request: Request,
    calc_req: DeliveryFeeCalculateRequestSchema,
    db: Session = Depends(get_db),
):
    res = calculate_and_validate_delivery_fee(
        db=db,
        delivery_method=calc_req.delivery_method,
        delivery_distance_km=calc_req.delivery_distance_km,
        delivery_address=calc_req.delivery_address,
    )
    data = {
        "delivery_method": res["delivery_method"],
        "delivery_address": res["delivery_address"],
        "delivery_distance_km": float(res["delivery_distance_km"]),
        "delivery_fee": float(res["delivery_fee"]),
        "max_delivery_radius_km": float(res["max_delivery_radius_km"]),
    }
    return create_response(request, status.HTTP_200_OK, "Tính phí giao nhận xe thành công", data)


@router.get("/delivery-config/places", status_code=status.HTTP_200_OK)
def search_delivery_places_endpoint(
    request: Request,
    q: str = Query(..., min_length=2, description="Từ khóa địa chỉ giao xe"),
    vehicle_id: Optional[int] = Query(None, description="ID xe để ưu tiên khu vực cửa hàng"),
    db: Session = Depends(get_db),
):
    places = search_delivery_places(db=db, query=q, vehicle_id=vehicle_id)
    return create_response(request, status.HTTP_200_OK, "Tìm kiếm địa điểm giao xe thành công", places)


class ResolveDeliveryDistanceSchema(BaseModel):
    vehicle_id: Optional[int] = None
    address: str
    lat: float
    lng: float


@router.post("/delivery-config/resolve-distance", status_code=status.HTTP_200_OK)
def resolve_delivery_distance_endpoint(
    request: Request,
    payload: ResolveDeliveryDistanceSchema,
    db: Session = Depends(get_db),
):
    result = resolve_delivery_distance_from_store(
        db=db,
        vehicle_id=payload.vehicle_id,
        dest_lat=payload.lat,
        dest_lng=payload.lng,
        dest_address=payload.address,
    )
    return create_response(request, status.HTTP_200_OK, "Đã tính khoảng cách và phí giao xe từ bản đồ", result)
