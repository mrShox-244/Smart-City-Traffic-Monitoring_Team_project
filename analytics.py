"""Аналитика трафика: совместимость с tests/test_analytics.py, app.py и mqtt_client.py."""
from datetime import datetime

FIELDS = {
    "device": "device_id",
    "time": "timestamp",
    "count": "vehicle_count",
    "speed": "avg_speed_kmh",
    "occupancy": "occupancy_pct",
    "queue": "queue_length_m",
    "visibility": "visibility_m",
}

COUNTER_IS_CUMULATIVE = True

THRESHOLDS = {
    "occupancy_max": 0.80,
    "queue_max": 15,
    "visibility_min": 200,
}

DEFAULT_THRESHOLDS = {
    "occupancy_pct": 80,
    "queue_length_m": 150,
    "visibility_m": 200,
}


def thresholds() -> dict:
    return dict(DEFAULT_THRESHOLDS)


def to_datetime(value):
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def counter_growth(counts):
    total = 0
    for previous, current in zip(counts, counts[1:]):
        if current >= previous:
            total += current - previous
        else:
            total += current
    return total


def _get_field(row, primary_key, fallback_key=None):
    if primary_key in row and row[primary_key] is not None:
        return row[primary_key]
    if fallback_key and fallback_key in row:
        return row[fallback_key]
    return None


def traffic_volume(readings, start=None, end=None, cumulative=COUNTER_IS_CUMULATIVE):
    """Поддерживает и вызов (readings, start, end, cumulative=...), и (readings, cumulative=...)."""
    if isinstance(start, bool):
        cumulative = start
        start = None
        end = None

    if start is None and end is None:
        vals = [r.get("vehicle_count") for r in readings if r.get("vehicle_count") is not None]
        if not vals:
            return None
        return counter_growth(vals) if cumulative else sum(vals)

    start_dt = to_datetime(start) if start is not None else None
    end_dt = to_datetime(end) if end is not None else None

    groups = {}
    for reading in readings:
        raw_time = _get_field(reading, FIELDS["time"], "timestamp")
        count = _get_field(reading, FIELDS["count"], "vehicle_count")
        if raw_time is None or count is None:
            continue
        ts = to_datetime(raw_time)
        if start_dt is not None and ts < start_dt:
            continue
        if end_dt is not None and ts > end_dt:
            continue
        device = _get_field(reading, FIELDS["device"], "device_id")
        groups.setdefault(device, []).append((ts, count))

    total = 0
    for pairs in groups.values():
        counts = [count for _, count in sorted(pairs)]
        if cumulative:
            total += counter_growth(counts)
        else:
            total += sum(counts)
    return total


def average(rows, key: str):
    vals = [r.get(key) for r in rows if r.get(key) is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def average_speed(rows):
    if not rows:
        return None
    key = FIELDS["speed"] if FIELDS["speed"] in rows[0] else "avg_speed"
    vals = [r.get(key) for r in rows if r.get(key) is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def compare_intersections(readings):
    groups = {}
    for reading in readings:
        device = _get_field(reading, FIELDS["device"], "device_id")
        occ = _get_field(reading, FIELDS["occupancy"], "occupancy")
        if device is not None and occ is not None:
            groups.setdefault(device, []).append(occ)
    result = [(device, sum(vals) / len(vals)) for device, vals in groups.items()]
    result.sort(key=lambda pair: pair[1], reverse=True)
    return result


def check_alerts(reading, limits=None):
    lim = limits or THRESHOLDS
    alerts = []

    occ = _get_field(reading, FIELDS["occupancy"], "occupancy")
    queue = _get_field(reading, FIELDS["queue"], "queue_length")
    visibility = _get_field(reading, FIELDS["visibility"], "visibility")

    occ_max = lim.get("occupancy_max", lim.get("occupancy_pct", 0.80))
    queue_max = lim.get("queue_max", lim.get("queue_length_m", 15))
    vis_min = lim.get("visibility_min", lim.get("visibility_m", 200))

    if occ is not None and occ > occ_max:
        alerts.append("high_occupancy")
    if queue is not None and queue > queue_max:
        alerts.append("long_queue")
    if visibility is not None and visibility < vis_min:
        alerts.append("poor_visibility")
    return alerts


def check_alarms(data: dict, limits: dict | None = None) -> list:
    lim = limits or DEFAULT_THRESHOLDS
    alarms = []

    occ = data.get("occupancy_pct")
    if occ is not None and occ > lim.get("occupancy_pct", 80):
        alarms.append({
            "type": "high_occupancy",
            "severity": "warning",
            "message": f"Высокая занятость: {occ}%",
        })

    queue = data.get("queue_length_m")
    if queue is not None and queue > lim.get("queue_length_m", 150):
        alarms.append({
            "type": "long_queue",
            "severity": "warning",
            "message": f"Длинная очередь: {queue} м",
        })

    vis = data.get("visibility_m")
    if vis is not None and vis < lim.get("visibility_m", 200):
        alarms.append({
            "type": "poor_visibility",
            "severity": "critical",
            "message": f"Низкая видимость: {vis} м",
        })

    return alarms


def rank_congestion(latest_by_device: dict) -> list:
    ranking = []
    for device, data in latest_by_device.items():
        if not isinstance(data, dict):
            continue
        ranking.append({
            "device": device,
            "occupancy_pct": data.get("occupancy_pct", 0),
            "queue_length_m": data.get("queue_length_m", 0),
        })
    ranking.sort(key=lambda item: item["occupancy_pct"], reverse=True)
    return ranking