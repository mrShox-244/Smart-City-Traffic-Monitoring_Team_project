"""Разбор и проверка MQTT-сообщений группы 5 (Smart City Traffic).

ВАЖНО: перед защитой сверить META и FIELDS с официальным MQTT Project Data Dictionary,
чтобы валидатор не отбрасывал реальные сообщения с брокера.
"""
import json
import re

TOPIC_RE = re.compile(r"group05/traffic/(intersection\d+)")

META = {
    "device_id": str,
    "timestamp": str,
    "run_id": str,
    "sequence": int,
    "synthetic": bool,
}

FIELDS = {
    "vehicle_count":    {"type": int,   "min": 0,   "max": 10000, "unit": "veh"},
    "avg_speed_kmh":    {"type": float, "min": 0,   "max": 200,   "unit": "km/h"},
    "traffic_flow_vph": {"type": float, "min": 0,   "max": 10000, "unit": "veh/h"},
    "occupancy_pct":    {"type": float, "min": 0,   "max": 100,   "unit": "%"},
    "queue_length_m":   {"type": float, "min": 0,   "max": 2000,  "unit": "m"},
    "light_state":      {"type": str,   "choices": ("red", "yellow", "green"), "unit": ""},
    "visibility_m":     {"type": float, "min": 0,   "max": 20000, "unit": "m"},
    "temperature_c":    {"type": float, "min": -50, "max": 60,    "unit": "°C"},
    "humidity_pct":     {"type": float, "min": 0,   "max": 100,   "unit": "%"},
    "noise_db":         {"type": float, "min": 0,   "max": 150,   "unit": "dB"},
    "pedestrian_count": {"type": int,   "min": 0,   "max": 10000, "unit": "ped"},
    "wind_speed_ms":    {"type": float, "min": 0,   "max": 100,   "unit": "m/s"},
}


def parse_message(topic, payload):
    """Возвращает (device, data) или None, если топик, JSON или device_id неверные."""
    match = TOPIC_RE.fullmatch(topic)
    if not match:
        return None
    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None

    device = match.group(1)
    if "device_id" in data and isinstance(data["device_id"], str) and data["device_id"] != device:
        return None
    return device, data


def _type_ok(value, expected):
    if expected is bool:
        return isinstance(value, bool)
    if isinstance(value, bool):
        return False
    if expected is float:
        return isinstance(value, (int, float))
    return isinstance(value, expected)


def validate_reading(data):
    """Возвращает список ошибок. Пустой список = сообщение корректно."""
    errors = []
    for key, expected in META.items():
        if key not in data:
            errors.append(f"missing {key}")
        elif not _type_ok(data[key], expected):
            errors.append(f"bad type {key}")
    for key, rule in FIELDS.items():
        if key not in data:
            errors.append(f"missing {key}")
            continue
        value = data[key]
        if not _type_ok(value, rule["type"]):
            errors.append(f"bad type {key}")
            continue
        if "choices" in rule and value not in rule["choices"]:
            errors.append(f"bad value {key}")
        if "min" in rule and not rule["min"] <= value <= rule["max"]:
            errors.append(f"out of range {key}")
    return errors