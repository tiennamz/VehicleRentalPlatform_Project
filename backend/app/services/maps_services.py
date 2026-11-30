import json
import math
import re
import urllib.parse
import urllib.request
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import GOOGLE_MAPS_API_KEY
from app.models.store import Store
from app.models.vehicle import Vehicle
from app.services.delivery_services import get_delivery_config

DEFAULT_ORIGIN_COORDS = (16.0544, 108.2022)  # Trung tâm Đà Nẵng


def _http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 12) -> Any:
    req_headers = {
        "Accept": "application/json",
        "User-Agent": "VRP-Go-Backend/1.0",
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _search_google_places(query: str) -> List[Dict[str, Any]]:
    if not GOOGLE_MAPS_API_KEY:
        return []
    params = urllib.parse.urlencode(
        {
            "query": query,
            "language": "vi",
            "region": "vn",
            "key": GOOGLE_MAPS_API_KEY,
        }
    )
    url = f"https://maps.googleapis.com/maps/api/place/textsearch/json?{params}"
    data = _http_get_json(url)
    if data.get("status") not in ("OK", "ZERO_RESULTS"):
        return []
    results = []
    for item in (data.get("results") or [])[:5]:
        loc = (item.get("geometry") or {}).get("location") or {}
        if loc.get("lat") is None or loc.get("lng") is None:
            continue
        results.append(
            {
                "place_id": item.get("place_id") or "",
                "name": item.get("name") or item.get("formatted_address") or query,
                "formatted_address": item.get("formatted_address") or item.get("name") or query,
                "lat": float(loc["lat"]),
                "lng": float(loc["lng"]),
                "provider": "google_maps",
            }
        )
    return results


def _search_osm_photon(query: str) -> List[Dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "q": query,
            "limit": 8,
        }
    )
    url = f"https://photon.komoot.io/api/?{params}"
    data = _http_get_json(url, timeout=10)
    features = data.get("features") if isinstance(data, dict) else None
    if not isinstance(features, list):
        return []

    vn_results: List[Dict[str, Any]] = []
    other_results: List[Dict[str, Any]] = []
    for feat in features:
        coords = (feat.get("geometry") or {}).get("coordinates") or []
        if len(coords) < 2:
            continue
        lng, lat = float(coords[0]), float(coords[1])
        props = feat.get("properties") or {}
        parts = []
        for key in ("name", "street", "housenumber", "district", "city", "state", "country"):
            val = props.get(key)
            if val and str(val).strip() and str(val).strip() not in parts:
                parts.append(str(val).strip())
        formatted = ", ".join(parts) if parts else query
        short_name = props.get("name") or formatted.split(",")[0].strip()
        item = {
            "place_id": str(props.get("osm_id") or ""),
            "name": short_name,
            "formatted_address": formatted,
            "lat": lat,
            "lng": lng,
            "provider": "osm_photon",
        }
        if str(props.get("countrycode") or "").upper() == "VN":
            vn_results.append(item)
        else:
            other_results.append(item)

    return (vn_results or other_results)[:5]


def _search_osm_nominatim(query: str) -> List[Dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "q": query,
            "format": "jsonv2",
            "countrycodes": "vn",
            "accept-language": "vi",
            "limit": 5,
        }
    )
    url = f"https://nominatim.openstreetmap.org/search?{params}"
    data = _http_get_json(url)
    if not isinstance(data, list):
        return []
    results = []
    for item in data[:5]:
        if item.get("lat") is None or item.get("lon") is None:
            continue
        display_name = item.get("display_name") or query
        short_name = item.get("name") or display_name.split(",")[0].strip()
        results.append(
            {
                "place_id": str(item.get("place_id") or ""),
                "name": short_name,
                "formatted_address": display_name,
                "lat": float(item["lat"]),
                "lng": float(item["lon"]),
                "provider": "osm_nominatim",
            }
        )
    return results


def _search_osm_with_fallback(query: str) -> List[Dict[str, Any]]:
    try:
        photon_res = _search_osm_photon(query)
        if photon_res:
            return photon_res
    except Exception:
        pass
    try:
        nom_res = _search_osm_nominatim(query)
        if nom_res:
            return nom_res
    except Exception:
        pass
    return []


def search_delivery_places(db: Session, query: str, vehicle_id: Optional[int] = None) -> List[Dict[str, Any]]:
    cleaned = (query or "").strip()
    if len(cleaned) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vui lòng nhập ít nhất 2 ký tự để tìm kiếm địa điểm.",
        )

    city_hint = ""
    if vehicle_id:
        vehicle = (
            db.query(Vehicle)
            .options(joinedload(Vehicle.store).joinedload(Store.city))
            .filter(Vehicle.vehicle_id == vehicle_id)
            .first()
        )
        if vehicle and vehicle.store and vehicle.store.city and vehicle.store.city.city_name:
            city_hint = vehicle.store.city.city_name

    # Chỉ ghép city_hint khi người dùng chưa nhập dấu phẩy hoặc tên tỉnh/thành phố khác
    lowered = cleaned.lower()
    has_explicit_region = "," in cleaned or any(
        kw in lowered
        for kw in (
            "hà nội", "ha noi", "hồ chí minh", "ho chi minh", "hcm", "sài gòn",
            "đà nẵng", "da nang", "huế", "hội an", "nha trang", "đà lạt",
            "cần thơ", "hải phòng", "vũng tàu", "bình dương", "đồng nai",
        )
    )
    full_query = cleaned
    if city_hint and not has_explicit_region:
        full_query = f"{cleaned}, {city_hint}"

    if GOOGLE_MAPS_API_KEY:
        try:
            g_results = _search_google_places(full_query)
            if g_results:
                return g_results
            if full_query != cleaned:
                g_results = _search_google_places(cleaned)
                if g_results:
                    return g_results
        except Exception:
            pass

    osm_results = _search_osm_with_fallback(full_query)
    if osm_results:
        return osm_results
    if full_query != cleaned:
        osm_results = _search_osm_with_fallback(cleaned)
        if osm_results:
            return osm_results

    # OpenStreetMap không hỗ trợ Google Plus Code (VD: 2W36+FR2) -> thử tách bỏ Plus Code
    without_plus_code = re.sub(
        r"\b[23456789CFGHJMPQRVWX]{4,8}\+[23456789CFGHJMPQRVWX]{2,4}\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip(" ,")
    if without_plus_code and without_plus_code != cleaned and len(without_plus_code) >= 2:
        return _search_osm_with_fallback(without_plus_code)

    return []


def _resolve_store_origin(store: Optional[Store]) -> Tuple[float, float, str, str]:
    if not store:
        return DEFAULT_ORIGIN_COORDS[0], DEFAULT_ORIGIN_COORDS[1], "Cửa hàng VRP-GO", "Đà Nẵng"

    store_name = store.store_name or "Cửa hàng VRP-GO"
    city_name = store.city.city_name if store.city else ""
    store_addr = ", ".join([p for p in [store.address, city_name] if p]) or "Đà Nẵng"

    if store.latitude is not None and store.longitude is not None:
        return float(store.latitude), float(store.longitude), store_name, store_addr

    # Geocode store address if coordinates are not yet saved
    for candidate in [store_addr, f"{city_name}, Việt Nam" if city_name else ""]:
        if not candidate:
            continue
        if GOOGLE_MAPS_API_KEY:
            try:
                res = _search_google_places(candidate)
                if res:
                    return res[0]["lat"], res[0]["lng"], store_name, store_addr
            except Exception:
                pass
        try:
            res = _search_osm_nominatim(candidate)
            if res:
                return res[0]["lat"], res[0]["lng"], store_name, store_addr
        except Exception:
            pass

    return DEFAULT_ORIGIN_COORDS[0], DEFAULT_ORIGIN_COORDS[1], store_name, store_addr


def _google_driving_distance(origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float) -> Optional[Tuple[float, Optional[str]]]:
    if not GOOGLE_MAPS_API_KEY:
        return None
    params = urllib.parse.urlencode(
        {
            "origins": f"{origin_lat},{origin_lng}",
            "destinations": f"{dest_lat},{dest_lng}",
            "mode": "driving",
            "language": "vi",
            "key": GOOGLE_MAPS_API_KEY,
        }
    )
    url = f"https://maps.googleapis.com/maps/api/distancematrix/json?{params}"
    data = _http_get_json(url)
    if data.get("status") != "OK":
        return None
    rows = data.get("rows") or []
    elements = (rows[0].get("elements") or []) if rows else []
    if not elements or elements[0].get("status") != "OK":
        return None
    dist_m = (elements[0].get("distance") or {}).get("value")
    dur_text = (elements[0].get("duration") or {}).get("text")
    if dist_m is None:
        return None
    return round(float(dist_m) / 1000.0, 2), dur_text


def _osrm_driving_distance(origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float) -> Optional[Tuple[float, Optional[str]]]:
    url = (
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{origin_lng},{origin_lat};{dest_lng},{dest_lat}?overview=false"
    )
    data = _http_get_json(url, timeout=8)
    routes = data.get("routes") or []
    if data.get("code") != "Ok" or not routes:
        return None
    dist_m = routes[0].get("distance")
    dur_s = routes[0].get("duration")
    if dist_m is None:
        return None
    dur_text = f"khoảng {max(1, round(float(dur_s) / 60))} phút" if dur_s else None
    return round(float(dist_m) / 1000.0, 2), dur_text


def resolve_delivery_distance_from_store(
    db: Session,
    vehicle_id: Optional[int],
    dest_lat: float,
    dest_lng: float,
    dest_address: str,
) -> Dict[str, Any]:
    store: Optional[Store] = None
    if vehicle_id:
        vehicle = (
            db.query(Vehicle)
            .options(joinedload(Vehicle.store).joinedload(Store.city))
            .filter(Vehicle.vehicle_id == vehicle_id)
            .first()
        )
        if vehicle:
            store = vehicle.store

    origin_lat, origin_lng, store_name, store_addr = _resolve_store_origin(store)

    distance_km: Optional[float] = None
    duration_text: Optional[str] = None
    provider = "haversine"

    g_res = None
    try:
        g_res = _google_driving_distance(origin_lat, origin_lng, dest_lat, dest_lng)
    except Exception:
        g_res = None

    if g_res is not None:
        distance_km, duration_text = g_res
        provider = "google_maps"
    else:
        try:
            o_res = _osrm_driving_distance(origin_lat, origin_lng, dest_lat, dest_lng)
            if o_res is not None:
                distance_km, duration_text = o_res
                provider = "osrm_driving"
        except Exception:
            pass

    if distance_km is None:
        distance_km = round(_haversine_km(origin_lat, origin_lng, dest_lat, dest_lng), 2)
        provider = "haversine"

    # Đảm bảo tối thiểu 0.5 km nếu rất gần
    if distance_km < 0.5:
        distance_km = 0.5

    cfg = get_delivery_config(db)
    max_radius = float(cfg["max_delivery_radius_km"])
    base_fee = cfg["delivery_base_fee"]
    fee_per_km = cfg["delivery_fee_per_km"]
    delivery_fee = (base_fee + fee_per_km * Decimal(str(distance_km))).quantize(Decimal("0.01"))
    within_radius = distance_km <= max_radius

    return {
        "store_name": store_name,
        "store_address": store_addr,
        "origin_lat": origin_lat,
        "origin_lng": origin_lng,
        "dest_address": dest_address.strip(),
        "dest_lat": dest_lat,
        "dest_lng": dest_lng,
        "distance_km": distance_km,
        "duration_text": duration_text,
        "delivery_fee": float(delivery_fee),
        "max_delivery_radius_km": max_radius,
        "within_radius": within_radius,
        "provider": provider,
    }
