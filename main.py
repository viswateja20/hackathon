from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from geopy.geocoders import Nominatim
from geopy.distance import geodesic
from geopy.exc import GeocoderTimedOut, GeocoderServiceError, GeocoderUnavailable
from pydantic import BaseModel, Field
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote
import secrets
import csv
import io
import json
import random
import time
import math
import os

try:
    from qiskit import QuantumCircuit
    from qiskit_aer import AerSimulator
    QISKIT_AVAILABLE = True
except Exception:
    QuantumCircuit = None
    AerSimulator = None
    QISKIT_AVAILABLE = False

app = FastAPI()
geolocator = Nominatim(user_agent="quantum_logistics_hackathon_advanced_demo")
BASE_DIR = Path(__file__).resolve().parent

FALLBACK_COORDS = {
    "london, uk": (51.5074, -0.1278),
    "cambridge, uk": (52.2053, 0.1218),
    "oxford, uk": (51.7520, -1.2577),
    "brighton, uk": (50.8225, -0.1372),
    "reading, uk": (51.4543, -0.9781),
    "delhi, india": (28.6139, 77.2090),
    "new delhi, india": (28.6139, 77.2090),
    "guntur, india": (16.3067, 80.4365),
    "hyderabad, india": (17.3850, 78.4867),
    "mumbai, india": (19.0760, 72.8777),
    "bengaluru, india": (12.9716, 77.5946),
    "chennai, india": (13.0827, 80.2707),
    "kolkata, india": (22.5726, 88.3639),
}

PRODUCT_PROFILES = {
    "milk": {"sensitivity": 1.35, "default_safe_temp": 4.0, "base_priority": 92},
    "vegetables": {"sensitivity": 0.95, "default_safe_temp": 7.0, "base_priority": 70},
    "ice cream": {"sensitivity": 1.75, "default_safe_temp": -18.0, "base_priority": 98},
    "curd": {"sensitivity": 1.35, "default_safe_temp": 4.0, "base_priority": 90},
    "yogurt": {"sensitivity": 1.3, "default_safe_temp": 4.0, "base_priority": 88},
    "paneer": {"sensitivity": 1.45, "default_safe_temp": 4.0, "base_priority": 94},
    "cheese": {"sensitivity": 1.28, "default_safe_temp": 4.0, "base_priority": 86},
    "butter": {"sensitivity": 1.2, "default_safe_temp": 5.0, "base_priority": 82},
    "chicken": {"sensitivity": 1.55, "default_safe_temp": -2.0, "base_priority": 95},
    "mutton": {"sensitivity": 1.6, "default_safe_temp": -2.0, "base_priority": 95},
    "fish": {"sensitivity": 1.72, "default_safe_temp": -1.0, "base_priority": 97},
    "prawns": {"sensitivity": 1.78, "default_safe_temp": -1.0, "base_priority": 98},
    "vaccine": {"sensitivity": 1.85, "default_safe_temp": 3.0, "base_priority": 99},
    "insulin": {"sensitivity": 1.78, "default_safe_temp": 3.0, "base_priority": 99},
    "chocolate": {"sensitivity": 1.15, "default_safe_temp": 18.0, "base_priority": 72},
    "juice": {"sensitivity": 1.05, "default_safe_temp": 5.0, "base_priority": 76},
    "flowers": {"sensitivity": 1.35, "default_safe_temp": 4.0, "base_priority": 90},
}

VEHICLE_PROFILES = {
    "refrigerated_van": {
        "label": "Refrigerated Van",
        "capacity": 120,
        "cooling_efficiency": 0.85,
        "speed_kmph": 48,
        "fuel_cost_per_km": 0.42,
        "refrigeration_cost_per_hour": 1.8,
        "driver_cost_per_hour": 15,
        "toll_cost_per_km": 0.06,
    },
    "truck": {
        "label": "Truck",
        "capacity": 240,
        "cooling_efficiency": 0.55,
        "speed_kmph": 42,
        "fuel_cost_per_km": 0.62,
        "refrigeration_cost_per_hour": 1.2,
        "driver_cost_per_hour": 18,
        "toll_cost_per_km": 0.1,
    },
    "bike": {
        "label": "Bike",
        "capacity": 28,
        "cooling_efficiency": 0.15,
        "speed_kmph": 25,
        "fuel_cost_per_km": 0.12,
        "refrigeration_cost_per_hour": 0.0,
        "driver_cost_per_hour": 9,
        "toll_cost_per_km": 0.0,
    },
}

DRIVERS = [
    {"name": "Alex", "role": "driver"},
    {"name": "Priya", "role": "driver"},
    {"name": "Sam", "role": "driver"},
    {"name": "Jordan", "role": "driver"},
]

SCENARIOS = {
    "normal": {"traffic_multiplier": 1.0, "ambient_shift": 0.0, "extra_blocks": []},
    "heatwave": {"traffic_multiplier": 1.05, "ambient_shift": 5.0, "extra_blocks": []},
    "traffic_spike": {"traffic_multiplier": 1.25, "ambient_shift": 0.0, "extra_blocks": ["ring", "bypass"]},
    "road_closure": {"traffic_multiplier": 1.18, "ambient_shift": 0.0, "extra_blocks": ["A", "M"]},
}

DEFAULT_COLD_STORAGES = [
    {"name": "Central Cold Hub", "lat": 51.5079, "lon": -0.0877},
    {"name": "North Chill Station", "lat": 52.22, "lon": 0.13},
    {"name": "South Freeze Depot", "lat": 50.84, "lon": -0.14},
]

INDIA_COLD_STORAGE_FALLBACKS = [
    {"name": "Delhi NCR Cold Hub", "lat": 28.6139, "lon": 77.2090},
    {"name": "Gurugram Refrigerated Terminal", "lat": 28.4595, "lon": 77.0266},
    {"name": "Noida Fresh Chain Station", "lat": 28.5355, "lon": 77.3910},
    {"name": "Mumbai Cold Chain Node", "lat": 19.0760, "lon": 72.8777},
    {"name": "Navi Mumbai Ice Depot", "lat": 19.0330, "lon": 73.0297},
    {"name": "Pune Chill Logistics", "lat": 18.5204, "lon": 73.8567},
    {"name": "Bengaluru South Cold Hub", "lat": 12.9716, "lon": 77.5946},
    {"name": "Hyderabad Pharma Cold Port", "lat": 17.3850, "lon": 78.4867},
    {"name": "Chennai Reefer Terminal", "lat": 13.0827, "lon": 80.2707},
    {"name": "Kolkata East Cold Yard", "lat": 22.5726, "lon": 88.3639},
    {"name": "Ahmedabad Freeze Center", "lat": 23.0225, "lon": 72.5714},
    {"name": "Surat Cold Logistics", "lat": 21.1702, "lon": 72.8311},
    {"name": "Jaipur North India Cold Hub", "lat": 26.9124, "lon": 75.7873},
    {"name": "Lucknow Fresh Depot", "lat": 26.8467, "lon": 80.9462},
    {"name": "Visakhapatnam Port Cold Chain", "lat": 17.6868, "lon": 83.2185},
    {"name": "Vijayawada Chill Point", "lat": 16.5062, "lon": 80.6480},
    {"name": "Guntur Agro Cold Hub", "lat": 16.3067, "lon": 80.4365},
    {"name": "Kochi Coastal Cold Hub", "lat": 9.9312, "lon": 76.2673},
    {"name": "Coimbatore Cold Supply Hub", "lat": 11.0168, "lon": 76.9558},
    {"name": "Madurai Freeze Logistics", "lat": 9.9252, "lon": 78.1198},
    {"name": "Thiruvananthapuram Reefers", "lat": 8.5241, "lon": 76.9366},
    {"name": "Mangaluru Coastal Cold Depot", "lat": 12.9141, "lon": 74.8560},
    {"name": "Mysuru Fresh Chain Station", "lat": 12.2958, "lon": 76.6394},
    {"name": "Hubballi Cold Node", "lat": 15.3647, "lon": 75.1240},
    {"name": "Nagpur Central India Cold Hub", "lat": 21.1458, "lon": 79.0882},
    {"name": "Bhopal Reefer Park", "lat": 23.2599, "lon": 77.4126},
    {"name": "Indore Agri Cold Chain", "lat": 22.7196, "lon": 75.8577},
    {"name": "Raipur Cold Freight Center", "lat": 21.2514, "lon": 81.6296},
    {"name": "Patna North-East Gateway Cold Hub", "lat": 25.5941, "lon": 85.1376},
    {"name": "Ranchi Chill Logistics", "lat": 23.3441, "lon": 85.3096},
    {"name": "Bhubaneswar Fresh Cold Park", "lat": 20.2961, "lon": 85.8245},
    {"name": "Cuttack Reefer Yard", "lat": 20.4625, "lon": 85.8830},
    {"name": "Siliguri Gateway Cold Storage", "lat": 26.7271, "lon": 88.3953},
    {"name": "Guwahati Brahmaputra Cold Hub", "lat": 26.1445, "lon": 91.7362},
    {"name": "Agartala North-East Fresh Depot", "lat": 23.8315, "lon": 91.2868},
    {"name": "Varanasi Riverine Cold Chain", "lat": 25.3176, "lon": 82.9739},
    {"name": "Kanpur Industrial Cold Hub", "lat": 26.4499, "lon": 80.3319},
    {"name": "Prayagraj Chill Distribution", "lat": 25.4358, "lon": 81.8463},
    {"name": "Chandigarh Tri-City Cold Node", "lat": 30.7333, "lon": 76.7794},
    {"name": "Ludhiana Punjab Reefer Depot", "lat": 30.9010, "lon": 75.8573},
    {"name": "Amritsar Border Cold Hub", "lat": 31.6340, "lon": 74.8723},
    {"name": "Jammu Himalayan Cold Link", "lat": 32.7266, "lon": 74.8570},
    {"name": "Srinagar Valley Cold Storage", "lat": 34.0837, "lon": 74.7973},
    {"name": "Udaipur Fresh Transit Hub", "lat": 24.5854, "lon": 73.7125},
    {"name": "Jodhpur Desert Cold Chain", "lat": 26.2389, "lon": 73.0243},
    {"name": "Vadodara Industrial Cold Park", "lat": 22.3072, "lon": 73.1812},
    {"name": "Rajkot West India Freeze Yard", "lat": 22.3039, "lon": 70.8022},
    {"name": "Nashik Vineyard Cold Hub", "lat": 19.9975, "lon": 73.7898},
    {"name": "Aurangabad Cold Freight Terminal", "lat": 19.8762, "lon": 75.3433},
    {"name": "Goa Coastal Reefer Station", "lat": 15.4909, "lon": 73.8278},
    {"name": "Puducherry South Bay Cold Hub", "lat": 11.9139, "lon": 79.8145},
    {"name": "Tiruchirappalli Central Tamil Cold Hub", "lat": 10.7905, "lon": 78.7047},
    {"name": "Warangal Telangana Fresh Chain", "lat": 17.9689, "lon": 79.5941},
    {"name": "Nellore Coastal Agro Cold Hub", "lat": 14.4426, "lon": 79.9865},
]

USERS = {
    "admin": {"password": "admin123", "role": "admin"},
    "dispatcher": {"password": "demo123", "role": "dispatcher"},
    "driver": {"password": "driver123", "role": "driver"},
}
TOKENS: dict[str, dict] = {}
LAST_REPORT_ROWS: list[dict] = []
LAST_ALERTS: list[dict] = []
LAST_ETA_UPDATES: list[dict] = []
LAST_ANOMALIES: list[dict] = []
WEATHER_CACHE: dict[str, dict] = {}
GEOCODE_CACHE: dict[str, tuple[float, float]] = {}

PRODUCT_KEYWORD_PROFILES = {
    "dairy": {"keywords": ["milk", "curd", "yogurt", "yoghurt", "butter", "paneer", "cheese", "cream", "lassi", "buttermilk"], "profile": {"sensitivity": 1.32, "default_safe_temp": 4.0, "base_priority": 90}},
    "frozen_dessert": {"keywords": ["ice cream", "gelato", "kulfi", "sorbet", "frozen dessert"], "profile": {"sensitivity": 1.75, "default_safe_temp": -18.0, "base_priority": 98}},
    "frozen_food": {"keywords": ["frozen", "frozen veg", "frozen vegetables", "frozen peas", "frozen snacks", "frozen fries", "frozen meal"], "profile": {"sensitivity": 1.45, "default_safe_temp": -18.0, "base_priority": 92}},
    "poultry_meat": {"keywords": ["chicken", "poultry", "mutton", "lamb", "beef", "pork", "meat"], "profile": {"sensitivity": 1.62, "default_safe_temp": -2.0, "base_priority": 96}},
    "seafood": {"keywords": ["fish", "seafood", "prawn", "shrimp", "crab", "lobster", "salmon", "tuna", "hilsa"], "profile": {"sensitivity": 1.78, "default_safe_temp": -1.0, "base_priority": 98}},
    "produce": {"keywords": ["vegetable", "vegetables", "fruit", "fruits", "greens", "leafy", "salad", "spinach", "tomato", "onion", "potato", "apple", "banana", "grape", "mango"], "profile": {"sensitivity": 0.96, "default_safe_temp": 7.0, "base_priority": 72}},
    "berries_herbs": {"keywords": ["strawberry", "blueberry", "raspberry", "blackberry", "mint", "coriander", "herbs", "microgreens"], "profile": {"sensitivity": 1.2, "default_safe_temp": 3.0, "base_priority": 84}},
    "flowers": {"keywords": ["flower", "flowers", "rose", "jasmine", "lily", "marigold", "orchid", "bouquet"], "profile": {"sensitivity": 1.35, "default_safe_temp": 4.0, "base_priority": 90}},
    "pharma": {"keywords": ["vaccine", "medicine", "drug", "insulin", "pharma", "biologic", "biologics", "injection", "sample", "blood", "plasma"], "profile": {"sensitivity": 1.82, "default_safe_temp": 3.0, "base_priority": 99}},
    "chilled_beverages": {"keywords": ["juice", "smoothie", "cold coffee", "dairy drink", "kombucha", "probiotic drink"], "profile": {"sensitivity": 1.06, "default_safe_temp": 5.0, "base_priority": 78}},
    "beverages_ambient": {"keywords": ["soft drink", "soda", "water", "beverage", "energy drink"], "profile": {"sensitivity": 0.72, "default_safe_temp": 20.0, "base_priority": 55}},
    "bakery": {"keywords": ["bread", "cake", "pastry", "bakery", "bun", "croissant", "muffin", "cookie"], "profile": {"sensitivity": 0.76, "default_safe_temp": 20.0, "base_priority": 60}},
    "chocolate": {"keywords": ["chocolate", "cocoa", "truffle", "praline", "ganache"], "profile": {"sensitivity": 1.16, "default_safe_temp": 18.0, "base_priority": 74}},
    "confectionery": {"keywords": ["sweet", "mithai", "laddu", "barfi", "rasgulla", "kheer"], "profile": {"sensitivity": 1.08, "default_safe_temp": 15.0, "base_priority": 73}},
    "eggs": {"keywords": ["egg", "eggs"], "profile": {"sensitivity": 1.15, "default_safe_temp": 7.0, "base_priority": 80}},
}


class LoginRequest(BaseModel):
    username: str
    password: str


class RouteRequest(BaseModel):
    depot: str
    deliveries: list[str]
    item_units: list[int]
    product_types: list[str]
    current_temperatures: list[float]
    vehicle_type: str = "refrigerated_van"
    vehicle_capacity: int = Field(default=60, ge=1)
    selling_price_per_unit: float = 8.0
    scenario_name: str = "normal"
    alert_channels: list[str] = []
    enable_realtime_reroute: bool = True
    quantum_enabled: bool = True
    quantum_depth: int = Field(default=2, ge=1, le=6)
    quantum_shots: int = Field(default=192, ge=64, le=2048)


class SendAlertsRequest(BaseModel):
    channels: list[str] = []
    alerts: list[dict] = []


class NotifyCustomersRequest(BaseModel):
    channels: list[str] = []
    updates: list[dict] = []


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def serve_frontend():
    return FileResponse(BASE_DIR / "index.html")


@app.get("/index.html")
async def serve_index_page():
    return FileResponse(BASE_DIR / "index.html")


@app.get("/main.html")
async def serve_main_page():
    return FileResponse(BASE_DIR / "main.html")


def normalize_location(value: str) -> str:
    normalized = value.strip().lower().replace("_", " ")
    normalized = normalized.replace(",", ", ")
    normalized = " ".join(normalized.split())
    normalized = normalized.replace(" ,", ",")
    return normalized


def normalize_product(product: str) -> str:
    return " ".join(product.strip().lower().split())


def geocode_open_meteo(location_query: str):
    url = (
        "https://geocoding-api.open-meteo.com/v1/search"
        f"?name={quote(location_query)}&count=1&language=en"
    )
    try:
        with urlopen(url, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
        results = payload.get("results") or []
        if not results:
            return None
        first = results[0]
        lat = first.get("latitude")
        lon = first.get("longitude")
        if lat is None or lon is None:
            return None
        return type("GeoPoint", (), {"latitude": float(lat), "longitude": float(lon)})()
    except Exception:
        return None


def geocode_with_retry(address: str, retries: int = 2):
    normalized = normalize_location(address)
    cached = GEOCODE_CACHE.get(normalized)
    if cached:
        return type("GeoPoint", (), {"latitude": cached[0], "longitude": cached[1]})()

    candidates = [normalized]
    if "," in normalized:
        candidates.append(normalized.replace(",", ", "))
    if "india" not in normalized and "uk" not in normalized and "usa" not in normalized and "united states" not in normalized:
        candidates.extend([f"{normalized}, india", f"{normalized}, uk", f"{normalized}, usa"])

    deduped_candidates = []
    seen = set()
    for candidate in candidates:
        cleaned = " ".join(candidate.split()).strip()
        if cleaned and cleaned not in seen:
            deduped_candidates.append(cleaned)
            seen.add(cleaned)

    for attempt in range(retries + 1):
        for candidate in deduped_candidates:
            try:
                location = geolocator.geocode(candidate, timeout=10)
                if location:
                    GEOCODE_CACHE[normalized] = (float(location.latitude), float(location.longitude))
                    return location
            except (GeocoderTimedOut, GeocoderServiceError, GeocoderUnavailable):
                pass

        for candidate in deduped_candidates:
            location = geocode_open_meteo(candidate)
            if location:
                GEOCODE_CACHE[normalized] = (float(location.latitude), float(location.longitude))
                return location

        if attempt == retries:
            return None
        time.sleep(1)
    return None


def infer_country_hint(location_name: str):
    raw = (location_name or "").strip()
    if not raw:
        return None
    if "," in raw:
        parts = [part.strip() for part in raw.split(",") if part.strip()]
        if parts:
            return parts[-1].lower()
    return None


def get_product_profile(product: str):
    normalized = normalize_product(product)
    if normalized in PRODUCT_PROFILES:
        return PRODUCT_PROFILES[normalized]

    for group in PRODUCT_KEYWORD_PROFILES.values():
        for keyword in group["keywords"]:
            if keyword in normalized:
                return group["profile"]

    return {"sensitivity": 1.0, "default_safe_temp": 5.0, "base_priority": 65}


def classify_temperature_zone(current_temp: float, safe_temp: float):
    delta = current_temp - safe_temp
    if delta <= 0:
        return {"status": "safe", "label": "Safe temperature", "color": "#51cf66", "radius_m": 13000, "delta": round(delta, 2)}
    if delta <= 2:
        return {"status": "warning", "label": "Warning zone", "color": "#ffd43b", "radius_m": 16000, "delta": round(delta, 2)}
    return {"status": "critical", "label": "Critical heat zone", "color": "#ff6b6b", "radius_m": 20000, "delta": round(delta, 2)}


def discover_regional_cold_storages(location_names: list[str], depots: list[dict], max_count: int = 10):
    discovered = []
    seen = set()

    normalized_inputs = [normalize_location(name) for name in location_names if name and name.strip()]
    depot_hints = [infer_country_hint(depot.get("name", "")) for depot in depots]
    all_hints = [hint for hint in depot_hints if hint] + [item.split(",")[-1].strip() for item in normalized_inputs if "," in item]
    is_india_context = any("india" in hint for hint in all_hints)

    def add_storage(storage: dict):
        lat = float(storage["lat"])
        lon = float(storage["lon"])
        key = (round(lat, 4), round(lon, 4))
        if key in seen:
            return False
        seen.add(key)
        discovered.append({
            "name": str(storage["name"]),
            "lat": lat,
            "lon": lon,
        })
        return True

    def distance_to_nearest_depot_km(storage: dict):
        if not depots:
            return 0.0
        return min(
            geodesic((float(storage["lat"]), float(storage["lon"])), (float(depot["lat"]), float(depot["lon"]))).km
            for depot in depots
        )

    query_templates = [
        "cold storage near {location}",
        "refrigerated warehouse near {location}",
        "temperature-controlled warehouse near {location}",
    ]

    for location_name in location_names[:8]:
        normalized_location = " ".join((location_name or "").split()).strip()
        if not normalized_location:
            continue

        for template in query_templates:
            query = template.format(location=normalized_location)
            try:
                matches = geolocator.geocode(query, exactly_one=False, limit=3, timeout=10)
            except (GeocoderTimedOut, GeocoderServiceError, GeocoderUnavailable):
                matches = None

            if not matches:
                continue

            for match in matches:
                add_storage({
                    "name": (match.address or "Regional Cold Station").split(",")[0][:64],
                    "lat": float(match.latitude),
                    "lon": float(match.longitude),
                })
                if len(discovered) >= max_count:
                    discovered.sort(key=distance_to_nearest_depot_km)
                    return discovered[:max_count]

    if is_india_context:
        for storage in sorted(INDIA_COLD_STORAGE_FALLBACKS, key=distance_to_nearest_depot_km):
            add_storage(storage)
            if len(discovered) >= max_count:
                discovered.sort(key=distance_to_nearest_depot_km)
                return discovered[:max_count]

    if discovered:
        discovered.sort(key=distance_to_nearest_depot_km)
        return discovered[:max_count]

    generated = []
    for depot in depots:
        depot_lat = float(depot["lat"])
        depot_lon = float(depot["lon"])
        offset_deg = 0.18
        candidates = [
            (depot_lat + offset_deg, depot_lon),
            (depot_lat, depot_lon + offset_deg),
            (depot_lat - offset_deg, depot_lon - offset_deg),
        ]
        for idx, (lat, lon) in enumerate(candidates, start=1):
            key = (round(lat, 4), round(lon, 4))
            if key in seen:
                continue
            seen.add(key)
            generated.append({
                "name": f"{depot['name']} Cold Station {idx}",
                "lat": lat,
                "lon": lon,
            })
            if len(generated) >= max_count:
                return generated

    if generated:
        generated.sort(key=distance_to_nearest_depot_km)
        return generated[:max_count]

    fallback = INDIA_COLD_STORAGE_FALLBACKS if is_india_context else DEFAULT_COLD_STORAGES
    ordered_fallback = sorted(fallback, key=distance_to_nearest_depot_km)
    return ordered_fallback[:max_count]


def nearest_cold_storage(lat: float, lon: float, cold_storages: list[dict] | None = None):
    storage_pool = cold_storages or DEFAULT_COLD_STORAGES
    closest = min(storage_pool, key=lambda storage: geodesic((lat, lon), (storage["lat"], storage["lon"])).km)
    return {
        "name": closest["name"],
        "lat": closest["lat"],
        "lon": closest["lon"],
        "distance_km": round(geodesic((lat, lon), (closest["lat"], closest["lon"])).km, 2),
    }


def get_traffic_profile() -> tuple[float, str, str]:
    hour = time.localtime().tm_hour
    if 7 <= hour <= 10 or 17 <= hour <= 20:
        return 1.35, "Heavy", "red"
    if 11 <= hour <= 16:
        return 1.15, "Moderate", "yellow"
    return 0.95, "Light", "green"


def fetch_weather(lat: float, lon: float):
    cache_key = f"{round(lat, 2)}:{round(lon, 2)}"
    if cache_key in WEATHER_CACHE:
        return WEATHER_CACHE[cache_key], True

    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,precipitation,wind_speed_10m"
        "&hourly=temperature_2m,precipitation_probability"
        "&forecast_days=1"
    )
    try:
        with urlopen(url, timeout=8) as response:
            data = json.loads(response.read().decode("utf-8"))

        current = data.get("current", {})
        weather = {
            "ambient_temp": float(current.get("temperature_2m", 20.0)),
            "precipitation": float(current.get("precipitation", 0.0)),
            "wind_speed": float(current.get("wind_speed_10m", 0.0)),
            "hourly_temp": (data.get("hourly", {}).get("temperature_2m") or [])[:6],
            "hourly_precip_prob": (data.get("hourly", {}).get("precipitation_probability") or [])[:6],
        }
        WEATHER_CACHE[cache_key] = weather
        return weather, True
    except Exception:
        return {
            "ambient_temp": 20.0,
            "precipitation": 0.0,
            "wind_speed": 5.0,
            "hourly_temp": [20, 21, 20, 19],
            "hourly_precip_prob": [10, 15, 12, 10],
        }, False


def fetch_road_route_for_trip(trip: list[int], nodes: list[dict], disruption_keywords: list[str]):
    if len(trip) < 2:
        return {
            "coordinates": [], "road_names": [], "duration_seconds": 0, "blocked_detected": False,
            "rerouted": False, "avoided_blocked_roads": False, "blocked_route_geometry": [], "blocked_road_names": []
        }
    normalized_blocks = [keyword.strip().lower() for keyword in disruption_keywords if keyword.strip()]

    def route_payload(route_obj: dict):
        geometry = route_obj.get("geometry", {}).get("coordinates", [])
        road_names = []
        for leg in route_obj.get("legs", []):
            for step in leg.get("steps", []):
                road = step.get("name", "").strip()
                if road and road not in road_names:
                    road_names.append(road)

        blocked = any(block in road_name.lower() for block in normalized_blocks for road_name in road_names) if normalized_blocks else False
        return {
            "coordinates": [[point[1], point[0]] for point in geometry],
            "road_names": road_names[:8],
            "duration_seconds": int(route_obj.get("duration", 0)),
            "blocked_detected": blocked,
        }

    def fetch_leg(start_idx: int, end_idx: int):
        coords = f"{nodes[start_idx]['lon']},{nodes[start_idx]['lat']};{nodes[end_idx]['lon']},{nodes[end_idx]['lat']}"
        url = (
            "https://router.project-osrm.org/route/v1/driving/"
            f"{quote(coords, safe=';,.-')}"
            "?overview=full&geometries=geojson&steps=true&alternatives=false"
        )
        data = None
        for timeout_value in (8, 12):
            try:
                with urlopen(url, timeout=timeout_value) as response:
                    data = json.loads(response.read().decode("utf-8"))
                break
            except Exception:
                data = None
        if not data:
            raise ValueError("No leg route")
        routes = data.get("routes", [])
        if data.get("code") != "Ok" or not routes:
            raise ValueError("No leg route")
        candidates = [route_payload(route) for route in routes]
        candidates.sort(key=lambda item: item["duration_seconds"])
        return candidates[0]

    def fetch_full_trip():
        coords = ";".join(f"{nodes[idx]['lon']},{nodes[idx]['lat']}" for idx in trip)
        url = (
            "https://router.project-osrm.org/route/v1/driving/"
            f"{quote(coords, safe=';,.-')}"
            "?overview=full&geometries=geojson&steps=true&alternatives=false"
        )
        data = None
        for timeout_value in (10, 15):
            try:
                with urlopen(url, timeout=timeout_value) as response:
                    data = json.loads(response.read().decode("utf-8"))
                break
            except Exception:
                data = None
        if not data:
            raise ValueError("No full route")
        routes = data.get("routes", [])
        if data.get("code") != "Ok" or not routes:
            raise ValueError("No full route")
        candidates = [route_payload(route) for route in routes]
        candidates.sort(key=lambda item: item["duration_seconds"])
        return candidates[0]

    try:
        full = fetch_full_trip()
        if full.get("coordinates") and len(full["coordinates"]) > 8:
            full["rerouted"] = False
            full["avoided_blocked_roads"] = False
            full["blocked_route_geometry"] = []
            full["blocked_road_names"] = []
            return full
    except Exception:
        pass

    stitched_coordinates = []
    stitched_road_names = []
    total_duration = 0
    blocked_detected = False
    skipped_legs = 0

    for i in range(len(trip) - 1):
        start_idx = trip[i]
        end_idx = trip[i + 1]
        try:
            leg = fetch_leg(start_idx, end_idx)
            leg_coords = leg.get("coordinates", [])
            if leg_coords:
                if stitched_coordinates and stitched_coordinates[-1] == leg_coords[0]:
                    stitched_coordinates.extend(leg_coords[1:])
                else:
                    stitched_coordinates.extend(leg_coords)

            for road_name in leg.get("road_names", []):
                if road_name and road_name not in stitched_road_names:
                    stitched_road_names.append(road_name)

            total_duration += int(leg.get("duration_seconds", 0) or 0)
            blocked_detected = blocked_detected or bool(leg.get("blocked_detected"))
        except Exception:
            leg_distance = geodesic(
                (nodes[start_idx]["lat"], nodes[start_idx]["lon"]),
                (nodes[end_idx]["lat"], nodes[end_idx]["lon"]),
            ).km
            if leg_distance <= 400:
                fallback_leg = [
                    [nodes[start_idx]["lat"], nodes[start_idx]["lon"]],
                    [nodes[end_idx]["lat"], nodes[end_idx]["lon"]],
                ]
                if stitched_coordinates and stitched_coordinates[-1] == fallback_leg[0]:
                    stitched_coordinates.extend(fallback_leg[1:])
                else:
                    stitched_coordinates.extend(fallback_leg)
                if "Road data unavailable (direct short segment)" not in stitched_road_names:
                    stitched_road_names.append("Road data unavailable (direct short segment)")
            else:
                skipped_legs += 1

    if skipped_legs > 0:
        stitched_road_names.append(f"{skipped_legs} long leg(s) skipped: no drivable road route")

    if not stitched_coordinates:
        try:
            full = fetch_full_trip()
            stitched_coordinates = full.get("coordinates", [])
            if full.get("road_names"):
                stitched_road_names.extend([name for name in full.get("road_names", []) if name not in stitched_road_names])
            if full.get("duration_seconds"):
                total_duration = int(full.get("duration_seconds"))
            blocked_detected = blocked_detected or bool(full.get("blocked_detected"))
        except Exception:
            pass

    return {
        "coordinates": stitched_coordinates,
        "road_names": stitched_road_names[:16] if stitched_road_names else ["No drivable route geometry available"],
        "duration_seconds": total_duration if total_duration > 0 else None,
        "blocked_detected": blocked_detected,
        "rerouted": False,
        "avoided_blocked_roads": False,
        "blocked_route_geometry": [],
        "blocked_road_names": [],
    }


def quantum_feature_factor(
    feature_values: list[float],
    quantum_enabled: bool,
    quantum_depth: int,
    quantum_shots: int,
):
    if not feature_values:
        return 0.5, "classical-heuristic", 0, 0

    if not quantum_enabled or not QISKIT_AVAILABLE:
        return 0.5, "classical-heuristic", 0, 0

    try:
        qubits = min(len(feature_values), 6)
        features = [max(0.0, min(value, 1.0)) for value in feature_values[:qubits]]
        qc = QuantumCircuit(qubits, qubits)

        for idx, value in enumerate(features):
            qc.ry(0.2 + (2.4 * value), idx)

        layers = max(1, quantum_depth)
        for _ in range(layers):
            for idx in range(qubits - 1):
                qc.cx(idx, idx + 1)
            if qubits > 2:
                qc.cx(qubits - 1, 0)
            for idx, value in enumerate(features):
                qc.rz(0.15 + (0.6 * value), idx)

        qc.measure(range(qubits), range(qubits))
        backend = AerSimulator()
        shots = max(64, quantum_shots)
        counts = backend.run(qc, shots=shots).result().get_counts()

        on_probability = 0.0
        for bitstring, count in counts.items():
            on_probability += (bitstring.count("1") / max(qubits, 1)) * (count / shots)

        return round(on_probability, 4), "qiskit-aer", shots, qubits
    except Exception:
        return 0.5, "classical-heuristic", 0, 0


def build_priority_capacity_routes(
    matrix: list[list[float]],
    demands: dict[int, int],
    priorities: dict[int, float],
    vehicle_capacity: int,
    quantum_enabled: bool,
    quantum_depth: int,
    quantum_shots: int,
):
    def classical_score(node_idx: int, current_idx: int):
        distance_km = matrix[current_idx][node_idx]
        distance_component = 1 / max(distance_km, 0.2)
        risk_penalty = priorities.get(node_idx, 0.0)
        return (distance_component * 120) - (risk_penalty * 0.18)

    quantum_stats = {"circuits": 0, "shots": 0, "max_qubits": 0}

    def quantum_score_candidates(feasible_nodes: list[int], current_idx: int):
        if not feasible_nodes:
            return {}, "classical-heuristic"

        if not quantum_enabled or not QISKIT_AVAILABLE:
            return {idx: classical_score(idx, current_idx) for idx in feasible_nodes}, "classical-heuristic"

        try:
            max_qubits = 6
            ranked = sorted(feasible_nodes, key=lambda idx: (matrix[current_idx][idx], priorities.get(idx, 0.0)))
            quantum_nodes = ranked[:max_qubits]
            qc = QuantumCircuit(len(quantum_nodes), len(quantum_nodes))

            local_priorities = [max(priorities.get(node_idx, 0.0), 0.1) for node_idx in quantum_nodes]
            max_priority = max(local_priorities) if local_priorities else 1.0
            local_distances = [max(matrix[current_idx][node_idx], 0.1) for node_idx in quantum_nodes]
            max_distance = max(local_distances) if local_distances else 1.0

            for qubit, node_idx in enumerate(quantum_nodes):
                normalized_priority = max(priorities.get(node_idx, 0.0), 0.1) / max(max_priority, 0.1)
                normalized_distance = max(matrix[current_idx][node_idx], 0.1) / max(max_distance, 0.1)
                distance_preference = 1 - normalized_distance
                low_risk_preference = 1 - normalized_priority
                route_first_preference = (distance_preference * 0.75) + (low_risk_preference * 0.25)
                theta = 0.2 + (route_first_preference * 2.4)
                qc.ry(theta, qubit)

            layers = max(1, quantum_depth)
            for _ in range(layers):
                for qubit in range(len(quantum_nodes) - 1):
                    qc.cx(qubit, qubit + 1)
                if len(quantum_nodes) > 2:
                    qc.cx(len(quantum_nodes) - 1, 0)
                for qubit, node_idx in enumerate(quantum_nodes):
                    normalized_priority = max(priorities.get(node_idx, 0.0), 0.1) / max(max_priority, 0.1)
                    normalized_distance = max(matrix[current_idx][node_idx], 0.1) / max(max_distance, 0.1)
                    route_phase = ((1 - normalized_distance) * 0.7) + ((1 - normalized_priority) * 0.3)
                    qc.rz(0.08 + (0.5 * route_phase), qubit)

            qc.measure(range(len(quantum_nodes)), range(len(quantum_nodes)))
            backend = AerSimulator()
            shots = max(64, quantum_shots)
            counts = backend.run(qc, shots=shots).result().get_counts()

            quantum_stats["circuits"] += 1
            quantum_stats["shots"] += shots
            quantum_stats["max_qubits"] = max(quantum_stats["max_qubits"], len(quantum_nodes))

            quantum_probabilities = {node_idx: 0.0 for node_idx in quantum_nodes}
            for bitstring, count in counts.items():
                bits = bitstring[::-1]
                for qubit, bit in enumerate(bits[:len(quantum_nodes)]):
                    if bit == "1":
                        quantum_probabilities[quantum_nodes[qubit]] += count / shots
                        
            combined_scores = {}
            for node_idx in feasible_nodes:
                base = classical_score(node_idx, current_idx)
                q_prob = quantum_probabilities.get(node_idx, 0.0)
                combined_scores[node_idx] = (base * 0.82) + (q_prob * 18)

            return combined_scores, "qiskit-aer"
        except Exception:
            return {idx: classical_score(idx, current_idx) for idx in feasible_nodes}, "classical-heuristic"

    unserved = set(demands.keys())
    unserved.discard(0)
    trips = []
    route_backend = "classical-heuristic"

    while unserved:
        current = 0
        remaining_capacity = vehicle_capacity
        trip = [0]
        while True:
            feasible = [idx for idx in unserved if demands[idx] <= remaining_capacity]
            if not feasible:
                break
            scored, backend_name = quantum_score_candidates(feasible, current)
            if backend_name != "classical-heuristic":
                route_backend = backend_name
            nxt = max(feasible, key=lambda idx: (scored.get(idx, 0.0), -matrix[current][idx], -priorities.get(idx, 0.0)))
            trip.append(nxt)
            remaining_capacity -= demands[nxt]
            current = nxt
            unserved.remove(nxt)
        trip.append(0)
        trips.append(trip)

    return trips, route_backend, quantum_stats


def compute_stop_arrival_minutes(trip: list[int], matrix: list[list[float]], total_eta_seconds: int):
    if len(trip) < 2:
        return {}
    leg_distances = [matrix[trip[i]][trip[i + 1]] for i in range(len(trip) - 1)]
    total_distance = sum(leg_distances)
    total_eta_minutes = total_eta_seconds / 60.0
    arrivals = {}
    cumulative = 0.0
    for i in range(len(trip) - 1):
        cumulative += leg_distances[i]
        stop = trip[i + 1]
        if stop == 0:
            continue
        arrival = total_eta_minutes if total_distance <= 0 else (cumulative / total_distance) * total_eta_minutes
        arrivals.setdefault(stop, round(arrival, 2))
    return arrivals


def build_leg_spoilage_projection(
    trip_local: list[int],
    matrix: list[list[float]],
    local_nodes: list[dict],
    demands: dict[int, int],
    product_local: dict[int, str],
    safe_temp_local: dict[int, float],
    curr_temp_local: dict[int, float],
    vehicle_profile: dict,
    base_duration_seconds: int,
    eta_seconds: int,
    scenario_ambient_shift: float,
):
    if len(trip_local) < 2:
        return []

    leg_distances = [matrix[trip_local[i]][trip_local[i + 1]] for i in range(len(trip_local) - 1)]
    total_distance = max(sum(leg_distances), 0.001)
    cooling_eff = max(0.0, min(vehicle_profile.get("cooling_efficiency", 0.0), 1.0))

    leg_results = []
    for leg_idx in range(len(trip_local) - 1):
        start_local = trip_local[leg_idx]
        end_local = trip_local[leg_idx + 1]
        leg_distance = max(leg_distances[leg_idx], 0.0)
        leg_weight = leg_distance / total_distance
        leg_base_seconds = max(int(base_duration_seconds * leg_weight), 1)
        leg_eta_seconds = max(int(eta_seconds * leg_weight), 1)
        jam_delay_minutes = max((leg_eta_seconds - leg_base_seconds) / 60.0, 0.0)
        leg_hours = leg_eta_seconds / 3600.0
        jam_hours = jam_delay_minutes / 60.0

        remaining_stops = [stop for stop in trip_local[leg_idx + 1:] if stop != 0]
        if not remaining_stops:
            remaining_stops = [end_local] if end_local != 0 else []

        if not remaining_stops:
            leg_results.append({
                "from": local_nodes[start_local]["name"],
                "to": local_nodes[end_local]["name"],
                "distance_km": round(leg_distance, 2),
                "base_minutes": round(leg_base_seconds / 60.0, 2),
                "eta_minutes": round(leg_eta_seconds / 60.0, 2),
                "jam_delay_minutes": round(jam_delay_minutes, 2),
                "spoilage_probability": 0.0,
                "thermal_breach_warning": False,
                "warning_message": "",
            })
            continue

        def cargo_priority(stop_idx: int):
            profile = get_product_profile(product_local.get(stop_idx, ""))
            safe_temp = safe_temp_local.get(stop_idx, 5.0)
            return (
                profile.get("sensitivity", 1.0),
                -safe_temp,
                demands.get(stop_idx, 0),
            )

        cargo_stop = max(remaining_stops, key=cargo_priority)
        cargo_product = product_local.get(cargo_stop, "cargo")
        cargo_profile = get_product_profile(cargo_product)
        cargo_safe_temp = float(safe_temp_local.get(cargo_stop, cargo_profile["default_safe_temp"]))
        cargo_current_temp = float(curr_temp_local.get(cargo_stop, cargo_safe_temp))

        destination_weather, _ = fetch_weather(local_nodes[end_local]["lat"], local_nodes[end_local]["lon"])
        ambient_temp = float(destination_weather.get("ambient_temp", 20.0)) + scenario_ambient_shift
        ambient_gap = max(ambient_temp - cargo_current_temp, 0.0)

        passive_heat_gain = ambient_gap * min(1.0, leg_hours * (0.55 - (cooling_eff * 0.25)))
        jam_heat_gain = jam_hours * (2.1 - (cooling_eff * 1.35))
        projected_temp = cargo_current_temp + max(passive_heat_gain, 0.0) + max(jam_heat_gain, 0.0)

        breach_margin = projected_temp - cargo_safe_temp
        logistic_input = (
            (breach_margin * 0.95)
            + (jam_hours * 2.1)
            + (max(ambient_temp - cargo_safe_temp, 0.0) * 0.07)
            + (cargo_profile.get("sensitivity", 1.0) * 0.35)
        )
        spoilage_probability = round(100 / (1 + math.exp(-logistic_input)), 2)
        breach_warning = spoilage_probability >= 65 or breach_margin >= 1.0

        warning_message = ""
        if breach_warning:
            warning_message = (
                f"Thermal Breach Warning: {cargo_product} on leg "
                f"{local_nodes[start_local]['name']} → {local_nodes[end_local]['name']} "
                f"may exceed safe temp by {round(max(breach_margin, 0), 2)}°C "
                f"(risk {spoilage_probability}%)."
            )

        leg_results.append({
            "from": local_nodes[start_local]["name"],
            "to": local_nodes[end_local]["name"],
            "distance_km": round(leg_distance, 2),
            "base_minutes": round(leg_base_seconds / 60.0, 2),
            "eta_minutes": round(leg_eta_seconds / 60.0, 2),
            "jam_delay_minutes": round(jam_delay_minutes, 2),
            "cargo_product": cargo_product,
            "cargo_units": int(demands.get(cargo_stop, 0)),
            "cargo_current_temp": round(cargo_current_temp, 2),
            "cargo_safe_temp": round(cargo_safe_temp, 2),
            "ambient_temp": round(ambient_temp, 2),
            "projected_temp": round(projected_temp, 2),
            "spoilage_probability": spoilage_probability,
            "thermal_breach_warning": breach_warning,
            "warning_message": warning_message,
        })

    return leg_results


def get_current_role(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing token")
    token = authorization.split(" ", 1)[1].strip()
    session = TOKENS.get(token)
    if not session:
        raise HTTPException(status_code=401, detail="Invalid token")
    return session["role"]


def choose_vehicle(vehicle_type: str, requested_capacity: int):
    profile = VEHICLE_PROFILES.get(vehicle_type, VEHICLE_PROFILES["refrigerated_van"])
    effective_capacity = max(1, min(requested_capacity, profile["capacity"]))
    return profile, effective_capacity


def estimate_trip_co2_kg(vehicle_key: str, distance_km: float):
    factors = {
        "refrigerated_van": 0.26,
        "truck": 0.48,
        "bike": 0.02,
    }
    return round(distance_km * factors.get(vehicle_key, 0.3), 2)


def detect_trip_anomalies(trip: dict, trip_monitor: list[dict], road: dict):
    anomalies = []
    avg_delay = (sum(item["delay_minutes"] for item in trip_monitor) / max(len(trip_monitor), 1)) if trip_monitor else 0
    if avg_delay >= 18:
        worst_stop = max(trip_monitor, key=lambda item: item.get("delay_minutes", 0)) if trip_monitor else None
        anomalies.append({
            "type": "unexpected_stop",
            "severity": "high" if avg_delay >= 30 else "medium",
            "message": (
                f"Unexpected stop pattern detected near {worst_stop['name']} "
                f"(avg delay {round(avg_delay, 1)} min)"
                if worst_stop
                else f"Unexpected stop pattern detected (avg delay {round(avg_delay, 1)} min)"
            ),
            "trip_driver": trip["driver"],
            "location": worst_stop["name"] if worst_stop else trip.get("depot"),
            "lat": worst_stop["lat"] if worst_stop else None,
            "lon": worst_stop["lon"] if worst_stop else None,
        })

    for stop in trip_monitor:
        temp_diff = abs(stop["current_temp"] - stop["ambient_temp"])
        if temp_diff >= 28:
            anomalies.append({
                "type": "temp_spoofing",
                "severity": "critical",
                "message": f"Potential temperature spoofing at {stop['name']} (sensor delta {round(temp_diff, 1)}°C)",
                "location": stop["name"],
            })

    if road.get("rerouted") and road.get("blocked_detected"):
        anomalies.append({
            "type": "route_deviation",
            "severity": "medium",
            "message": "Route deviation detected due to blocked-road avoidance",
            "trip_driver": trip["driver"],
        })

    return anomalies[:8]


def build_failure_recovery_plan(trip: dict, trip_monitor: list[dict], vehicle_key: str, cold_storages: list[dict]):
    high_risk_stops = [stop for stop in trip_monitor if stop["status"] == "critical" or stop["temperature_zone_status"] == "critical"]
    if not high_risk_stops:
        return None

    backup_vehicle_key = "refrigerated_van" if vehicle_key != "refrigerated_van" else "truck"
    backup_vehicle = VEHICLE_PROFILES[backup_vehicle_key]["label"]

    split_plan = []
    for stop in high_risk_stops:
        units = int(stop.get("units", 0))
        primary_units = max(units // 2, 1) if units > 1 else units
        secondary_units = max(units - primary_units, 0)
        split_plan.append({
            "delivery": stop["name"],
            "primary_units": primary_units,
            "secondary_units": secondary_units,
        })

    primary_storage = nearest_cold_storage(high_risk_stops[0]["lat"], high_risk_stops[0]["lon"], cold_storages)
    secondary_storage = nearest_cold_storage(high_risk_stops[-1]["lat"], high_risk_stops[-1]["lon"], cold_storages)

    return {
        "trigger": "Refrigeration failure risk",
        "nearest_cold_hub": primary_storage,
        "secondary_cold_hub": secondary_storage,
        "inventory_split": split_plan,
        "backup_vehicle_dispatch": {
            "vehicle": backup_vehicle,
            "dispatch_eta_minutes": 18,
            "driver": random.choice(DRIVERS)["name"],
        },
    }


def build_customer_eta_updates(delivery_monitoring: list[dict], server_time_epoch: int):
    updates = []
    for item in delivery_monitoring:
        delayed = item["delay_minutes"] > 0
        updates.append({
            "delivery": item["name"],
            "eta_epoch": item["eta_epoch"],
            "delay_minutes": item["delay_minutes"],
            "status": "delayed" if delayed else "on_time",
            "message": (
                f"Your order for {item['product']} is delayed by {round(item['delay_minutes'], 1)} min. "
                f"Updated ETA sent."
                if delayed
                else f"Your order for {item['product']} is on schedule."
            ),
            "generated_at_epoch": server_time_epoch,
        })
    return updates


def assign_deliveries_to_depots(depots: list[dict], deliveries: list[dict]):
    assignment: dict[int, list[int]] = {idx: [] for idx in range(len(depots))}
    for delivery_idx, delivery in enumerate(deliveries):
        nearest_depot_idx = min(
            range(len(depots)),
            key=lambda depot_idx: geodesic((delivery["lat"], delivery["lon"]), (depots[depot_idx]["lat"], depots[depot_idx]["lon"])).km,
        )
        assignment[nearest_depot_idx].append(delivery_idx)
    return assignment


@app.post("/auth/login")
async def login(payload: LoginRequest):
    user = USERS.get(payload.username)
    if not user or user["password"] != payload.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = secrets.token_hex(16)
    TOKENS[token] = {"username": payload.username, "role": user["role"], "created": int(time.time())}
    return {"token": token, "role": user["role"]}


@app.post("/process-route")
async def process_route(payload: RouteRequest, role: str = Depends(get_current_role)):
    if role not in {"admin", "dispatcher", "driver"}:
        raise HTTPException(status_code=403, detail="Forbidden")

    if not payload.deliveries:
        raise HTTPException(status_code=400, detail="Provide at least one delivery")
    if len(payload.deliveries) != len(payload.item_units):
        raise HTTPException(status_code=400, detail="Deliveries and item units must match")
    if len(payload.deliveries) != len(payload.product_types):
        raise HTTPException(status_code=400, detail="Deliveries and product types must match")
    if len(payload.deliveries) != len(payload.current_temperatures):
        raise HTTPException(status_code=400, detail="Deliveries and current temperatures must match")

    scenario = SCENARIOS.get(payload.scenario_name, SCENARIOS["normal"])
    vehicle_profile, effective_capacity = choose_vehicle(payload.vehicle_type, payload.vehicle_capacity)
    traffic_mult, traffic_level, traffic_light = get_traffic_profile()
    now_epoch = int(time.time())

    depots_clean = [payload.depot.strip()] if payload.depot.strip() else []
    if not depots_clean:
        raise HTTPException(status_code=400, detail="Provide at least one depot")

    depots = []
    unresolved_depots = []
    for idx, depot_name in enumerate(dict.fromkeys(depots_clean)):
        geo = geocode_with_retry(depot_name)
        if geo:
            depots.append({"id": idx, "name": depot_name, "lat": geo.latitude, "lon": geo.longitude})
            continue
        fallback = FALLBACK_COORDS.get(normalize_location(depot_name))
        if fallback:
            depots.append({"id": idx, "name": depot_name, "lat": fallback[0], "lon": fallback[1]})
        else:
            unresolved_depots.append(depot_name)
    if unresolved_depots:
        raise HTTPException(status_code=400, detail=f"Could not locate depots: {', '.join(unresolved_depots)}")

    depot_country_hint = infer_country_hint(depots[0]["name"]) if depots else None

    deliveries = []
    unresolved_deliveries = []
    for idx, name in enumerate(payload.deliveries):
        delivery_name = name.strip()
        delivery_query = delivery_name
        if depot_country_hint and "," not in delivery_name:
            delivery_query = f"{delivery_name}, {depot_country_hint}"

        geo = geocode_with_retry(delivery_query)
        if geo:
            deliveries.append({"id": idx, "name": delivery_name, "lat": geo.latitude, "lon": geo.longitude})
            continue
        fallback = FALLBACK_COORDS.get(normalize_location(delivery_name))
        if fallback:
            deliveries.append({"id": idx, "name": delivery_name, "lat": fallback[0], "lon": fallback[1]})
        else:
            unresolved_deliveries.append(delivery_name)
    if unresolved_deliveries:
        raise HTTPException(status_code=400, detail=f"Could not locate deliveries: {', '.join(unresolved_deliveries)}")

    cold_storage_locations = discover_regional_cold_storages(
        [depot["name"] for depot in depots] + [delivery["name"] for delivery in deliveries],
        depots,
    )

    disruptions = scenario["extra_blocks"]
    delivery_to_depot = assign_deliveries_to_depots(depots, deliveries)

    all_nodes = []
    item_units_by_node = {}
    delivery_monitoring = []
    temperature_zones = []
    alerts = []
    anomaly_alerts = []
    emergency_actions = []
    failure_recovery_plans = []
    all_trips = []
    carbon_leaderboard = []
    risk_scores = {}
    risk_status = {}
    route_order = []
    connector_weather_ok = True
    baseline_cost_reference = 0.0
    quantum_backend_used = "classical-heuristic"
    quantum_circuits_executed = 0
    quantum_shots_total = 0
    quantum_qubits_max = 0

    node_id = 0
    depot_node_id_map = {}
    for depot in depots:
        depot_node_id_map[depot["id"]] = node_id
        all_nodes.append({"id": node_id, "name": depot["name"], "lat": depot["lat"], "lon": depot["lon"], "node_type": "depot"})
        item_units_by_node[node_id] = 0
        risk_scores[node_id] = round(random.uniform(2, 8), 2)
        risk_status[node_id] = "safe"
        node_id += 1

    delivery_global_node_map = {}
    for i, delivery in enumerate(deliveries):
        g_id = node_id
        delivery_global_node_map[i] = g_id
        all_nodes.append({"id": g_id, "name": delivery["name"], "lat": delivery["lat"], "lon": delivery["lon"], "node_type": "delivery"})
        item_units_by_node[g_id] = payload.item_units[i]
        risk_scores[g_id] = 0.0
        risk_status[g_id] = "safe"
        node_id += 1

    driver_cursor = 0
    total_cost = 0.0
    total_revenue = 0.0

    for depot_idx, delivery_indices in delivery_to_depot.items():
        if not delivery_indices:
            continue

        local_nodes = [{"id": 0, "name": depots[depot_idx]["name"], "lat": depots[depot_idx]["lat"], "lon": depots[depot_idx]["lon"]}]
        local_to_global = {0: depot_node_id_map[depot_idx]}

        for local_id, d_idx in enumerate(delivery_indices, start=1):
            d = deliveries[d_idx]
            local_nodes.append({"id": local_id, "name": d["name"], "lat": d["lat"], "lon": d["lon"]})
            local_to_global[local_id] = delivery_global_node_map[d_idx]

        matrix = []
        for start in local_nodes:
            row = []
            for end in local_nodes:
                row.append(geodesic((start["lat"], start["lon"]), (end["lat"], end["lon"])).km)
            matrix.append(row)

        demands = {0: 0}
        priorities = {0: 0.0}
        safe_temp_local = {0: 0.0}
        curr_temp_local = {0: 0.0}
        product_local = {0: "depot"}

        for local_id, d_idx in enumerate(delivery_indices, start=1):
            units = payload.item_units[d_idx]
            product = payload.product_types[d_idx]
            current_temp = payload.current_temperatures[d_idx]
            profile = get_product_profile(product)
            safe_temp = profile["default_safe_temp"]
            temp_over = max((current_temp + scenario["ambient_shift"]) - safe_temp, 0)

            baseline_minutes = (matrix[0][local_id] / max(vehicle_profile["speed_kmph"], 1)) * 60
            time_limit = max(45, int(baseline_minutes * 1.25))
            delay_pressure = max(baseline_minutes - time_limit, 0) / max(time_limit, 1)

            score = (
                (temp_over * 22)
                + (delay_pressure * 45)
                + ((units / max(effective_capacity, 1)) * 10)
                + (profile["sensitivity"] * 8)
                + (matrix[0][local_id] * 0.08)
            )
            demands[local_id] = units
            priorities[local_id] = round(score, 2)
            safe_temp_local[local_id] = safe_temp
            curr_temp_local[local_id] = current_temp + scenario["ambient_shift"]
            product_local[local_id] = product

        trips_local, route_backend, route_quantum_stats = build_priority_capacity_routes(
            matrix,
            demands,
            priorities,
            effective_capacity,
            payload.quantum_enabled,
            payload.quantum_depth,
            payload.quantum_shots,
        )
        if route_backend != "classical-heuristic":
            quantum_backend_used = route_backend
        quantum_circuits_executed += route_quantum_stats["circuits"]
        quantum_shots_total += route_quantum_stats["shots"]
        quantum_qubits_max = max(quantum_qubits_max, route_quantum_stats["max_qubits"])

        for trip_local in trips_local:
            road = fetch_road_route_for_trip(trip_local, local_nodes, disruptions)

            base_duration = road["duration_seconds"] if road["duration_seconds"] else int((sum(matrix[trip_local[i]][trip_local[i + 1]] for i in range(len(trip_local)-1)) / max(vehicle_profile["speed_kmph"], 1)) * 3600)
            eta_feature_factor, eta_backend, eta_shots, eta_qubits = quantum_feature_factor(
                [
                    min(traffic_mult / 1.5, 1.0),
                    min(scenario["traffic_multiplier"] / 1.5, 1.0),
                    min(base_duration / 7200, 1.0),
                    min(len(trip_local) / 10, 1.0),
                ],
                payload.quantum_enabled,
                payload.quantum_depth,
                payload.quantum_shots,
            )
            if eta_backend != "classical-heuristic":
                quantum_backend_used = eta_backend
                quantum_circuits_executed += 1
                quantum_shots_total += eta_shots
                quantum_qubits_max = max(quantum_qubits_max, eta_qubits)

            eta_quantum_multiplier = 0.9 + (eta_feature_factor * 0.22)
            eta_seconds = max(int(base_duration * traffic_mult * scenario["traffic_multiplier"] * eta_quantum_multiplier), 1)
            if payload.enable_realtime_reroute and (road["blocked_detected"] or traffic_level == "Heavy"):
                eta_seconds = max(int(eta_seconds * 0.93), 1)

            leg_spoilage = build_leg_spoilage_projection(
                trip_local,
                matrix,
                local_nodes,
                demands,
                product_local,
                safe_temp_local,
                curr_temp_local,
                vehicle_profile,
                base_duration,
                eta_seconds,
                scenario["ambient_shift"],
            )
            for leg in leg_spoilage:
                if leg.get("thermal_breach_warning") and leg.get("warning_message"):
                    alerts.append({
                        "type": "thermal_breach_warning",
                        "delivery": leg.get("to", "Unknown"),
                        "message": leg["warning_message"],
                        "recommended_action": "Pre-cool cargo, reroute now, or divert to nearest cold station",
                    })

            arrivals = compute_stop_arrival_minutes(trip_local, matrix, eta_seconds)
            trip_monitor = []
            trip_emergency = []
            trip_weather = []

            for stop_local in trip_local:
                global_id = local_to_global[stop_local]
                route_order.append(global_id)
                if stop_local == 0:
                    continue

                weather, weather_ok = fetch_weather(local_nodes[stop_local]["lat"], local_nodes[stop_local]["lon"])
                connector_weather_ok = connector_weather_ok and weather_ok
                profile = get_product_profile(product_local[stop_local])
                safe_temp = safe_temp_local[stop_local]
                current_temp = curr_temp_local[stop_local]
                ambient_temp = weather["ambient_temp"] + scenario["ambient_shift"]
                ambient_over = max(ambient_temp - safe_temp, 0)
                temp_over = max(current_temp - safe_temp, 0)
                arrival_minutes = arrivals.get(stop_local, eta_seconds / 60)
                expected_limit = max(45, int(((matrix[0][stop_local] / max(vehicle_profile["speed_kmph"], 1)) * 60) * 1.25))
                delay_minutes = max(arrival_minutes - expected_limit, 0)

                cooling_relief = (vehicle_profile["cooling_efficiency"] * 10)
                weather_risk = (ambient_over * 5) + (weather["precipitation"] * 2) + (weather["wind_speed"] * 0.3)
                disruption_risk = 10 if road["blocked_detected"] else 0
                traffic_risk = 8 if traffic_level == "Heavy" else (4 if traffic_level == "Moderate" else 1)

                risk_feature_factor, risk_backend, risk_shots, risk_qubits = quantum_feature_factor(
                    [
                        min(temp_over / 10, 1.0),
                        min(delay_minutes / 60, 1.0),
                        min(weather["precipitation"] / 20, 1.0),
                        min(ambient_over / 10, 1.0),
                        min(traffic_risk / 10, 1.0),
                    ],
                    payload.quantum_enabled,
                    payload.quantum_depth,
                    payload.quantum_shots,
                )
                if risk_backend != "classical-heuristic":
                    quantum_backend_used = risk_backend
                    quantum_circuits_executed += 1
                    quantum_shots_total += risk_shots
                    quantum_qubits_max = max(quantum_qubits_max, risk_qubits)

                raw_risk = min(
                    (temp_over * 14 * profile["sensitivity"])
                    + (weather_risk * profile["sensitivity"])
                    + (delay_minutes * 0.6)
                    + traffic_risk
                    + disruption_risk
                    - cooling_relief
                    + random.uniform(1, 5),
                    99,
                )

                quantum_risk_scale = 0.22 + (risk_feature_factor * 0.16)
                risk = round(max(raw_risk * quantum_risk_scale, 1), 2)
                risk_scores[global_id] = risk

                if risk >= 55:
                    status = "critical"
                elif risk >= 30:
                    status = "watch"
                else:
                    status = "safe"
                risk_status[global_id] = status

                zone = classify_temperature_zone(current_temp, safe_temp)
                monitor = {
                    "id": global_id,
                    "name": local_nodes[stop_local]["name"],
                    "lat": local_nodes[stop_local]["lat"],
                    "lon": local_nodes[stop_local]["lon"],
                    "product": product_local[stop_local],
                    "units": demands[stop_local],
                    "current_temp": round(current_temp, 2),
                    "safe_temp": round(safe_temp, 2),
                    "ambient_temp": round(ambient_temp, 2),
                    "weather_precipitation": weather["precipitation"],
                    "temp_delta": zone["delta"],
                    "temperature_zone_status": zone["status"],
                    "predicted_arrival_minutes": round(arrival_minutes, 2),
                    "eta_epoch": now_epoch + int(arrival_minutes * 60),
                    "delay_minutes": round(delay_minutes, 2),
                    "risk": risk,
                    "status": status,
                    "priority_score": priorities[stop_local],
                }
                trip_monitor.append(monitor)
                delivery_monitoring.append(monitor)

                temperature_zones.append({
                    "id": global_id,
                    "name": local_nodes[stop_local]["name"],
                    "lat": local_nodes[stop_local]["lat"],
                    "lon": local_nodes[stop_local]["lon"],
                    "product": product_local[stop_local],
                    "current_temp": round(current_temp, 2),
                    "safe_temp": round(safe_temp, 2),
                    "temp_delta": zone["delta"],
                    "status": zone["status"],
                    "label": zone["label"],
                    "color": zone["color"],
                    "radius_m": zone["radius_m"],
                })

                if status == "critical" or temp_over >= 3 or delay_minutes >= 25:
                    storage = nearest_cold_storage(local_nodes[stop_local]["lat"], local_nodes[stop_local]["lon"], cold_storage_locations)
                    action = {
                        "delivery": local_nodes[stop_local]["name"],
                        "trip_index": len(all_trips) + 1,
                        "cold_storage": storage,
                        "reason": "High spoilage risk"
                    }
                    emergency_actions.append(action)
                    trip_emergency.append(action)

                if status in {"critical", "watch"}:
                    alerts.append({
                        "type": "critical temp" if status == "critical" else "delay risk",
                        "delivery": local_nodes[stop_local]["name"],
                        "message": f"{local_nodes[stop_local]['name']} is {status.upper()} (risk {risk}%)",
                        "recommended_action": "Reroute or cold-storage diversion",
                    })

                trip_weather.append({
                    "location": local_nodes[stop_local]["name"],
                    "ambient_temp": round(ambient_temp, 2),
                    "precipitation": weather["precipitation"],
                })

            sampled = road["coordinates"][::max(1, len(road["coordinates"]) // 18)] if road["coordinates"] else []
            if road["coordinates"] and (not sampled or sampled[-1] != road["coordinates"][-1]):
                sampled.append(road["coordinates"][-1])
            timeline_points = []
            for i, point in enumerate(sampled):
                progress = (i / max(len(sampled) - 1, 1))
                timeline_points.append({
                    "lat": point[0],
                    "lon": point[1],
                    "timestamp_epoch": now_epoch + int(progress * eta_seconds),
                    "temp_trend": round(20 + scenario["ambient_shift"] + (progress * 2), 2),
                    "risk_trend": round(20 + (progress * 45), 2),
                })

            trip_distance = round(sum(matrix[trip_local[i]][trip_local[i + 1]] for i in range(len(trip_local) - 1)), 2)
            trip_hours = eta_seconds / 3600
            fuel_cost = trip_distance * vehicle_profile["fuel_cost_per_km"]
            toll_cost = trip_distance * vehicle_profile["toll_cost_per_km"]
            refrigeration_cost = trip_hours * vehicle_profile["refrigeration_cost_per_hour"]
            driver_cost = trip_hours * vehicle_profile["driver_cost_per_hour"]
            late_penalty = sum(item["delay_minutes"] * 0.8 for item in trip_monitor)
            trip_cost = round(fuel_cost + toll_cost + refrigeration_cost + driver_cost + late_penalty, 2)
            trip_revenue = round(sum(item_units_by_node[item["id"]] for item in trip_monitor) * payload.selling_price_per_unit, 2)
            trip_profit = round(trip_revenue - trip_cost, 2)
            total_cost += trip_cost
            total_revenue += trip_revenue
            baseline_cost_reference += (trip_distance * 0.72) + (trip_hours * 20) + (sum(item["delay_minutes"] for item in trip_monitor) * 1.25)

            trip_co2_kg = estimate_trip_co2_kg(payload.vehicle_type, trip_distance)
            avg_delay_trip = sum(item["delay_minutes"] for item in trip_monitor) / max(len(trip_monitor), 1)
            carbon_component = max(0.0, 100 - (trip_co2_kg * 3.5))
            cost_component = max(0.0, 100 - (trip_cost * 0.35))
            on_time_component = max(0.0, 100 - (avg_delay_trip * 2.2))
            green_score = round((carbon_component * 0.5) + (cost_component * 0.25) + (on_time_component * 0.25), 2)

            driver = DRIVERS[driver_cursor % len(DRIVERS)]["name"]
            driver_cursor += 1

            trip_shell = {
                "depot": depots[depot_idx]["name"],
                "driver": driver,
                "vehicle": vehicle_profile["label"],
            }
            trip_anomalies = detect_trip_anomalies(trip_shell, trip_monitor, road)
            if trip_anomalies:
                anomaly_alerts.extend(trip_anomalies)
                for anomaly in trip_anomalies:
                    alerts.append({
                        "type": f"anomaly:{anomaly['type']}",
                        "delivery": anomaly.get("location", depots[depot_idx]["name"]),
                        "message": anomaly["message"],
                        "recommended_action": "Investigate driver telemetry and apply fallback route",
                    })

            failure_recovery = build_failure_recovery_plan(trip_shell, trip_monitor, payload.vehicle_type, cold_storage_locations)
            if failure_recovery:
                failure_recovery_plans.append({
                    "trip_index": len(all_trips) + 1,
                    "depot": depots[depot_idx]["name"],
                    **failure_recovery,
                })

            all_trips.append({
                "depot": depots[depot_idx]["name"],
                "driver": driver,
                "vehicle": vehicle_profile["label"],
                "stops": [local_nodes[idx]["name"] for idx in trip_local],
                "load": sum(demands[idx] for idx in trip_local if idx != 0),
                "distance_km": trip_distance,
                "route_geometry": road["coordinates"],
                "road_names": road["road_names"],
                "base_duration_seconds": base_duration,
                "eta_seconds": eta_seconds,
                "eta_end_epoch": now_epoch + eta_seconds,
                "traffic_level": traffic_level,
                "traffic_light": traffic_light,
                "rerouted": road["rerouted"],
                "disruption_detected": road["blocked_detected"],
                "monitor": trip_monitor,
                "weather": trip_weather,
                "timeline": timeline_points,
                "turn_by_turn": road["road_names"] if road["road_names"] else ["Continue on current route"],
                "leg_spoilage": leg_spoilage,
                "cost": {
                    "fuel": round(fuel_cost, 2),
                    "tolls": round(toll_cost, 2),
                    "refrigeration": round(refrigeration_cost, 2),
                    "driver": round(driver_cost, 2),
                    "late_penalty": round(late_penalty, 2),
                    "total": trip_cost,
                    "revenue": trip_revenue,
                    "profit": trip_profit,
                },
                "carbon_optimizer": {
                    "co2_kg": trip_co2_kg,
                    "cost_score": round(cost_component, 2),
                    "on_time_score": round(on_time_component, 2),
                    "green_score": green_score,
                },
                "temperature_suitability": {
                    "safe_stops": sum(1 for item in trip_monitor if item["temperature_zone_status"] == "safe"),
                    "warning_stops": sum(1 for item in trip_monitor if item["temperature_zone_status"] == "warning"),
                    "critical_stops": sum(1 for item in trip_monitor if item["temperature_zone_status"] == "critical"),
                    "is_temperature_safe": all(item["temperature_zone_status"] != "critical" for item in trip_monitor),
                },
                "emergency_actions": trip_emergency,
                "failure_recovery": failure_recovery,
                "anomalies": trip_anomalies,
            })

            carbon_leaderboard.append({
                "trip_index": len(all_trips),
                "driver": driver,
                "vehicle": vehicle_profile["label"],
                "distance_km": trip_distance,
                "co2_kg": trip_co2_kg,
                "green_score": green_score,
                "profit": trip_profit,
            })

    high_risk_count = sum(1 for item in delivery_monitoring if item["status"] == "critical")
    watch_count = sum(1 for item in delivery_monitoring if item["status"] == "watch")
    safe_count = len(delivery_monitoring) - high_risk_count - watch_count
    on_time_count = sum(1 for item in delivery_monitoring if item["delay_minutes"] <= 0)
    on_time_pct = round((on_time_count / max(len(delivery_monitoring), 1)) * 100, 2)

    safe_temp_count = sum(1 for item in delivery_monitoring if item["temperature_zone_status"] == "safe")
    warning_temp_count = sum(1 for item in delivery_monitoring if item["temperature_zone_status"] == "warning")
    critical_temp_count = sum(1 for item in delivery_monitoring if item["temperature_zone_status"] == "critical")

    total_profit = round(total_revenue - total_cost, 2)
    baseline_profit = round(total_revenue - baseline_cost_reference, 2)
    net_profit_uplift = round(total_profit - baseline_profit, 2)
    net_profit_uplift_pct = round((net_profit_uplift / max(abs(baseline_profit), 1)) * 100, 2)
    customer_eta_updates = build_customer_eta_updates(delivery_monitoring, now_epoch)

    carbon_leaderboard.sort(key=lambda item: (-item["green_score"], item["co2_kg"]))
    for idx, row in enumerate(carbon_leaderboard, start=1):
        row["rank"] = idx

    monitoring = {
        "high_risk_count": high_risk_count,
        "watch_count": watch_count,
        "safe_count": safe_count,
        "avg_risk": round(sum(item["risk"] for item in delivery_monitoring) / max(len(delivery_monitoring), 1), 2),
        "reroute_recommended": any(trip["rerouted"] or trip["disruption_detected"] for trip in all_trips),
        "live_triggers": {
            "traffic": traffic_level,
            "temperature_alerts": sum(1 for item in delivery_monitoring if item["current_temp"] > item["safe_temp"]),
            "delay_alerts": sum(1 for item in delivery_monitoring if item["delay_minutes"] > 0),
            "anomaly_alerts": len(anomaly_alerts),
        },
        "temperature_zone_summary": {
            "safe": safe_temp_count,
            "warning": warning_temp_count,
            "critical": critical_temp_count,
        },
        "system_summary": "Our system dynamically adjusts delivery routes based on temperature, product type, time constraints, and real-time conditions to minimize spoilage."
    }

    connectors = {
        "osrm_routing": True,
        "open_meteo_weather": connector_weather_ok,
        "google_here_traffic": False,
        "iot_temperature_feed": False,
        "incident_feed": False,
    }

    kpis = {
        "on_time_pct": on_time_pct,
        "spoilage_avoided_estimate": max(0, safe_count + watch_count - high_risk_count),
        "spoilage_prevented_pct": round((max(safe_count + watch_count, 1) / max(len(delivery_monitoring), 1)) * 100, 2),
        "reroutes": sum(1 for trip in all_trips if trip["rerouted"]),
        "total_cost": round(total_cost, 2),
        "total_revenue": round(total_revenue, 2),
        "total_profit": total_profit,
        "net_profit_uplift": net_profit_uplift,
        "net_profit_uplift_pct": net_profit_uplift_pct,
        "co2_total_kg": round(sum(item["co2_kg"] for item in carbon_leaderboard), 2),
        "green_savings_kg": round(max((sum(trip["distance_km"] for trip in all_trips) * 0.58) - sum(item["co2_kg"] for item in carbon_leaderboard), 0), 2),
    }

    global LAST_REPORT_ROWS, LAST_ALERTS, LAST_ETA_UPDATES, LAST_ANOMALIES
    LAST_REPORT_ROWS = delivery_monitoring
    LAST_ALERTS = alerts
    LAST_ETA_UPDATES = customer_eta_updates
    LAST_ANOMALIES = anomaly_alerts

    return {
        "nodes": all_nodes,
        "route_order": route_order,
        "trips": all_trips,
        "item_units": item_units_by_node,
        "risk_scores": risk_scores,
        "risk_status": risk_status,
        "delivery_monitoring": delivery_monitoring,
        "temperature_zones": temperature_zones,
        "emergency_actions": emergency_actions,
        "failure_recovery_plans": failure_recovery_plans,
        "monitoring": monitoring,
        "kpis": kpis,
        "alerts": alerts,
        "anomalies": anomaly_alerts,
        "customer_eta_updates": customer_eta_updates,
        "carbon_optimizer": {
            "leaderboard": carbon_leaderboard,
            "objective": "Minimize CO2 + Cost while maximizing On-Time score",
        },
        "quantum_engine": {
            "backend": quantum_backend_used,
            "qiskit_available": QISKIT_AVAILABLE,
            "quantum_enabled": payload.quantum_enabled,
            "depth": payload.quantum_depth,
            "shots": payload.quantum_shots,
            "circuits_executed": quantum_circuits_executed,
            "shots_executed_total": quantum_shots_total,
            "max_qubits_used": quantum_qubits_max,
        },
        "vehicle_profile": vehicle_profile,
        "effective_vehicle_capacity": effective_capacity,
        "connectors": connectors,
        "cold_storages": cold_storage_locations,
        "primary_depot": depots[0]["name"],
        "scenario": payload.scenario_name,
        "server_time_epoch": now_epoch,
        "algorithm": "Quantum-Assisted Dynamic Logistics Optimizer",
        "message": f"Optimized {len(all_trips)} trip(s) from {depots[0]['name']} with weather, costs and live constraints.",
    }


@app.post("/alerts/send")
async def send_alerts(payload: SendAlertsRequest, role: str = Depends(get_current_role)):
    if role not in {"admin", "dispatcher"}:
        raise HTTPException(status_code=403, detail="Only admin/dispatcher can send alerts")

    supported_channels = {"sms", "email", "whatsapp"}
    requested_channels = payload.channels or ["email"]
    channels = [channel.lower().strip() for channel in requested_channels if channel.strip()]
    alerts = payload.alerts or LAST_ALERTS

    if not channels:
        channels = ["email"]
    if not alerts:
        return {"sent": 0, "failed": 0, "message": "No alerts to send", "receipts": []}

    receipts = []
    for channel in channels:
        for alert in alerts:
            if channel not in supported_channels:
                receipts.append({
                    "channel": channel,
                    "status": "failed",
                    "id": secrets.token_hex(6),
                    "message": alert.get("message", "Alert"),
                    "reason": "Unsupported channel"
                })
                continue

            receipts.append({
                "channel": channel,
                "status": "sent",
                "id": secrets.token_hex(6),
                "message": alert.get("message", "Alert"),
                "type": alert.get("type", "general"),
                "timestamp_epoch": int(time.time()),
            })

    sent_count = sum(1 for receipt in receipts if receipt["status"] == "sent")
    failed_count = sum(1 for receipt in receipts if receipt["status"] == "failed")
    return {"sent": sent_count, "failed": failed_count, "receipts": receipts[:80]}


@app.get("/customer/eta")
async def customer_eta_updates(role: str = Depends(get_current_role)):
    if role not in {"admin", "dispatcher", "driver"}:
        raise HTTPException(status_code=403, detail="Forbidden")
    return {
        "count": len(LAST_ETA_UPDATES),
        "updates": LAST_ETA_UPDATES,
        "server_epoch": int(time.time()),
    }


@app.post("/customer/notify")
async def notify_customers(payload: NotifyCustomersRequest, role: str = Depends(get_current_role)):
    if role not in {"admin", "dispatcher"}:
        raise HTTPException(status_code=403, detail="Only admin/dispatcher can notify customers")

    supported_channels = {"sms", "email", "whatsapp"}
    channels = [channel.lower().strip() for channel in (payload.channels or ["sms", "email"]) if channel.strip()]
    updates = payload.updates or LAST_ETA_UPDATES

    if not updates:
        return {"sent": 0, "failed": 0, "receipts": [], "message": "No ETA updates available"}

    receipts = []
    for update in updates:
        for channel in channels:
            if channel not in supported_channels:
                receipts.append({
                    "channel": channel,
                    "delivery": update.get("delivery"),
                    "status": "failed",
                    "reason": "Unsupported channel",
                })
                continue
            receipts.append({
                "channel": channel,
                "delivery": update.get("delivery"),
                "status": "sent",
                "message": update.get("message"),
                "eta_epoch": update.get("eta_epoch"),
                "delay_minutes": update.get("delay_minutes", 0),
                "timestamp_epoch": int(time.time()),
            })

    sent = sum(1 for receipt in receipts if receipt["status"] == "sent")
    failed = sum(1 for receipt in receipts if receipt["status"] == "failed")
    return {"sent": sent, "failed": failed, "receipts": receipts[:150]}


@app.get("/anomalies")
async def anomalies(role: str = Depends(get_current_role)):
    if role not in {"admin", "dispatcher", "driver"}:
        raise HTTPException(status_code=403, detail="Forbidden")
    return {"count": len(LAST_ANOMALIES), "anomalies": LAST_ANOMALIES}


@app.get("/report/csv")
async def export_csv(role: str = Depends(get_current_role)):
    if role not in {"admin", "dispatcher", "driver"}:
        raise HTTPException(status_code=403, detail="Forbidden")

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "name", "product", "current_temp", "safe_temp", "ambient_temp",
        "temperature_zone_status", "predicted_arrival_minutes", "eta_epoch", "delay_minutes", "risk", "status"
    ])
    for row in LAST_REPORT_ROWS:
        writer.writerow([
            row.get("id"), row.get("name"), row.get("product"), row.get("current_temp"), row.get("safe_temp"),
            row.get("ambient_temp"), row.get("temperature_zone_status"), row.get("predicted_arrival_minutes"),
            row.get("eta_epoch"), row.get("delay_minutes"), row.get("risk"), row.get("status")
        ])

    return PlainTextResponse(output.getvalue(), media_type="text/csv")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))