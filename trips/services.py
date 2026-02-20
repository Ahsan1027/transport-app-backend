import requests
from datetime import datetime, timedelta
from typing import List, Tuple, Optional

OSRM_BASE = "https://router.project-osrm.org/route/v1/driving"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
AVG_SPEED_MPH = 50
MAX_DRIVE_HRS = 11
MAX_WINDOW_HRS = 14
MIN_BREAK_AFTER_DRIVE_HRS = 8
BREAK_DURATION_HRS = 0.5
REQUIRED_OFF_HRS = 10
CYCLE_70_HRS = 70
CYCLE_8_DAYS = 8
PICKUP_DROPOFF_HRS = 1
FUEL_STOP_MILES = 1000
FUEL_STOP_MINS = 30


def geocode(place: str) -> Optional[Tuple[float, float]]:
    place = (place or "").strip()
    if not place:
        return None
    queries = [place]
    if "," not in place:
        queries.append(f"{place}, USA")
    try:
        for q in queries:
            r = requests.get(
                NOMINATIM,
                params={"q": q, "format": "json", "limit": 1},
                headers={"User-Agent": "TransportELD/1.0 (Trip Planner)"},
                timeout=15,
            )
            if r.status_code == 200 and r.json():
                d = r.json()[0]
                return (float(d["lat"]), float(d["lon"]))
        return None
    except Exception:
        return None


def get_route(coords: List[Tuple[float, float]]) -> Optional[dict]:
    if len(coords) < 2:
        return None
    pts = ";".join(f"{lon},{lat}" for lat, lon in coords)
    try:
        r = requests.get(
            f"{OSRM_BASE}/{pts}",
            params={"overview": "full", "geometries": "geojson"},
            timeout=15,
        )
        if r.status_code != 200:
            return None
        data = r.json()
        if data.get("code") != "Ok":
            return None
        route = data["routes"][0]
        distance_mi = route["distance"] / 1609.34
        duration_hrs = route["duration"] / 3600
        return {
            "geometry": route["geometry"],
            "distance_miles": round(distance_mi, 2),
            "duration_hrs": round(duration_hrs, 2),
        }
    except Exception:
        return None


def _straight_line_leg(start: Tuple[float, float], end: Tuple[float, float]) -> dict:
    import math
    lat1, lon1 = start
    lat2, lon2 = end
    R = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance_mi = R * c
    duration_hrs = distance_mi / AVG_SPEED_MPH
    return {
        "geometry": {"coordinates": [[lon1, lat1], [lon2, lat2]], "type": "LineString"},
        "distance_miles": round(distance_mi, 2),
        "duration_hrs": round(duration_hrs, 2),
    }


def get_route_legs(
    current: Tuple[float, float],
    pickup: Tuple[float, float],
    dropoff: Tuple[float, float],
) -> Tuple[Optional[dict], Optional[dict]]:
    leg1 = get_route([current, pickup])
    if not leg1:
        leg1 = _straight_line_leg(current, pickup)
    leg2 = get_route([pickup, dropoff])
    if not leg2:
        leg2 = _straight_line_leg(pickup, dropoff)
    return leg1, leg2


def build_timeline(
    start_dt: datetime,
    drive_to_pickup_hrs: float,
    drive_to_dropoff_hrs: float,
    cycle_used_hrs: float,
) -> List[dict]:
    """Build duty timeline with HOS: 70hr/8day, 11hr drive, 14hr window, 30min break after 8hr drive."""
    events = []
    t = start_dt
    t = t.replace(minute=0, second=0, microsecond=0)

    def add(status: str, duration_hrs: float, label: str = ""):
        nonlocal t
        end = t + timedelta(hours=duration_hrs)
        events.append(
            {
                "start": t.isoformat(),
                "end": end.isoformat(),
                "status": status,
                "duration_hrs": duration_hrs,
                "label": label,
            }
        )
        t = end

    add("on_duty", PICKUP_DROPOFF_HRS, "Pickup")
    drive_hrs_remaining = drive_to_pickup_hrs
    drive_accum = 0
    while drive_hrs_remaining > 0:
        segment = min(MAX_DRIVE_HRS - drive_accum, drive_hrs_remaining)
        if drive_accum >= MIN_BREAK_AFTER_DRIVE_HRS and drive_accum > 0:
            add("off_duty", BREAK_DURATION_HRS, "Break")
            drive_accum = 0
        add("driving", segment, "Driving")
        drive_accum += segment
        drive_hrs_remaining -= segment
    add("off_duty", BREAK_DURATION_HRS, "Break")
    drive_accum = 0

    add("on_duty", PICKUP_DROPOFF_HRS, "Dropoff")
    drive_hrs_remaining = drive_to_dropoff_hrs
    while drive_hrs_remaining > 0:
        segment = min(MAX_DRIVE_HRS - drive_accum, drive_hrs_remaining)
        if drive_accum >= MIN_BREAK_AFTER_DRIVE_HRS and drive_accum > 0:
            add("off_duty", BREAK_DURATION_HRS, "Break")
            drive_accum = 0
        add("driving", segment, "Driving")
        drive_accum += segment
        drive_hrs_remaining -= segment

    add("sleeper_berth", REQUIRED_OFF_HRS, "Sleeper")
    return events


def timeline_to_daily_logs(events: List[dict]) -> List[dict]:
    from collections import defaultdict

    slot_grid = defaultdict(lambda: [0] * 96)
    status_to_row = {"off_duty": 0, "sleeper_berth": 1, "driving": 2, "on_duty": 3}

    for ev in events:
        start = datetime.fromisoformat(ev["start"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(ev["end"].replace("Z", "+00:00"))
        row = status_to_row.get(ev["status"], 0)
        cur = start
        while cur < end:
            day_start = cur.replace(hour=0, minute=0, second=0, microsecond=0)
            slot = int(cur.hour * 4 + cur.minute / 15)
            if 0 <= slot < 96:
                slot_grid[day_start][slot] = row + 1
            cur += timedelta(minutes=15)

    result = []
    for day_start in sorted(slot_grid.keys()):
        row_counts = [0.0, 0.0, 0.0, 0.0]
        for s in slot_grid[day_start]:
            if 1 <= s <= 4:
                row_counts[s - 1] += 0.25
        on_duty_today = row_counts[2] + row_counts[3]
        result.append(
            {
                "date": day_start.strftime("%Y-%m-%d"),
                "month": day_start.month,
                "day": day_start.day,
                "year": day_start.year,
                "total_hours": {
                    "off_duty": round(row_counts[0], 2),
                    "sleeper_berth": round(row_counts[1], 2),
                    "driving": round(row_counts[2], 2),
                    "on_duty": round(row_counts[3], 2),
                },
                "on_duty_today": round(on_duty_today, 2),
                "slots": slot_grid[day_start],
                "miles_driving_today": round(row_counts[2] * AVG_SPEED_MPH, 0),
            }
        )
    return result


def recap_70hr_8day(logs: List[dict], cycle_used_hrs: float) -> List[dict]:
    for i, log in enumerate(logs):
        start_idx = max(0, i - 7)
        last_7_days = logs[start_idx : i + 1]
        total_7 = sum(d["on_duty_today"] for d in last_7_days)
        log["recap_70"] = {
            "total_7_days_hrs": round(total_7, 2),
            "available_tomorrow_hrs": round(max(0, CYCLE_70_HRS - total_7), 2),
        }
    return logs
