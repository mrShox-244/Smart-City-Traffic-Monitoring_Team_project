"""MQTT-клиент, потокобезопасное хранилище и опциональная запись в MySQL."""
import calendar
import os
import ssl
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone

import parser as msg_parser

try:
    import db
except Exception:  # pragma: no cover
    db = None

try:
    import analytics
except Exception:  # pragma: no cover
    analytics = None

COLUMN_MAP = {
    "vehicle_count": "vehicle_count",
    "avg_speed": "avg_speed_kmh",
    "occupancy": "occupancy_pct",
    "queue_length": "queue_length_m",
    "visibility": "visibility_m",
}


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None or val.strip() == "":
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def parse_timestamp(value) -> datetime:
    """ISO-строка -> naive datetime в UTC; при ошибке возвращает текущее UTC-время."""
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except (ValueError, TypeError):
        return utc_now_naive()


class DbSink:
    """Потокобезопасная обёртка над db.py с переподключением и паузой после сбоя."""

    def __init__(self, module=None, connect=None, retry_pause: int = 30):
        self.db = module or db
        self.connect = connect or self.db.get_connection
        self.retry_pause = retry_pause
        self._conn = None
        self._lock = threading.Lock()
        self._blocked_until = 0.0

    def _run(self, fn, *args):
        with self._lock:
            if time.monotonic() < self._blocked_until:
                raise RuntimeError("database temporarily unavailable")
            try:
                if self._conn is None:
                    self._conn = self.connect()
                return fn(self._conn, *args)
            except Exception:
                try:
                    if self._conn is not None:
                        self._conn.close()
                except Exception:
                    pass
                self._conn = None
                self._blocked_until = time.monotonic() + self.retry_pause
                raise

    def save_reading(self, topic: str, device: str, data: dict) -> bool:
        row = {
            "device_id": device,
            "topic": topic,
            "run_id": data["run_id"],
            "sequence": data["sequence"],
            "timestamp": parse_timestamp(data["timestamp"]),
            "payload": data,
        }
        for col, key in COLUMN_MAP.items():
            row[col] = data.get(key)
        return self._run(self.db.save_reading, row)

    def save_event(self, device: str, kind: str, severity: str, message: str) -> int:
        event = {
            "device_id": device,
            "event_type": kind,
            "severity": severity,
            "message": message,
            "timestamp": utc_now_naive(),
        }
        return self._run(self.db.save_event, event)

    def history(self, device: str, seconds: int):
        start = utc_now_naive() - timedelta(seconds=seconds)
        rows = self._run(self.db.get_readings, device, start)
        result = []
        for row in rows:
            ts = row["timestamp"]
            if not isinstance(ts, datetime):
                ts = parse_timestamp(ts)
            payload = {key: row.get(col) for col, key in COLUMN_MAP.items()}
            result.append((calendar.timegm(ts.timetuple()), payload))
        return result


def default_sink():
    if db is None or not os.getenv("DB_HOST"):
        return None
    return DbSink()


class TrafficState:
    """Потокобезопасное состояние устройств, истории и событий."""

    def __init__(self, stale_after: int = 10, history_size: int = 3600, sink=None):
        self.stale_after = stale_after
        self.sink = sink
        self._lock = threading.Lock()
        self._devices = {}
        self._history = {}
        self._events = deque(maxlen=200)
        self._active_alarms = {}
        self._history_size = history_size
        self.connected = False
        self.rejected = 0
        self.last_error = ""

    def set_error(self, text: str) -> None:
        with self._lock:
            self.last_error = text

    def set_connected(self, value: bool) -> None:
        with self._lock:
            self.connected = bool(value)

    def _reject(self, reason: str, text: str) -> str:
        with self._lock:
            self.rejected += 1
            self.last_error = text
        return reason

    def handle(self, topic: str, payload: str) -> str:
        parsed = msg_parser.parse_message(topic, payload)
        if parsed is None:
            supported = msg_parser.TOPIC_RE.fullmatch(topic)
            return self._reject(
                "invalid" if supported else "unsupported_topic",
                f"bad message on {topic}",
            )

        device, data = parsed
        errors = msg_parser.validate_reading(data)
        if errors:
            return self._reject("invalid", f"{device}: {errors[0]}")

        now = time.time()
        with self._lock:
            self._devices[device] = {"data": data, "received": now}
            self._history.setdefault(device, deque(maxlen=self._history_size)).append((now, data))

        if self.sink is not None:
            try:
                self.sink.save_reading(topic, device, data)
            except Exception as exc:
                self.set_error(f"db: {exc}")

        self._check_alarms(device, data)
        return "ok"

    def _check_alarms(self, device: str, data: dict) -> None:
        if analytics is None or not hasattr(analytics, "check_alarms"):
            return
        try:
            alarms = analytics.check_alarms(data)
        except Exception as exc:
            self.set_error(f"analytics: {exc}")
            return

        current = {a["type"] for a in alarms}
        with self._lock:
            prev = self._active_alarms.get(device, set())
            new_alarms = [a for a in alarms if a["type"] not in prev]
            self._active_alarms[device] = current

        for alarm in new_alarms:
            self.add_event(device, alarm["type"], alarm["severity"], alarm["message"])

    def add_event(self, device: str, kind: str, severity: str, message: str) -> None:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            self._events.appendleft({
                "time": stamp,
                "device": device,
                "type": kind,
                "severity": severity,
                "text": message,
            })
        if self.sink is not None:
            try:
                self.sink.save_event(device, kind, severity, message)
            except Exception as exc:
                self.set_error(f"db: {exc}")

    def snapshot(self) -> dict:
        now = time.time()
        with self._lock:
            devices = {
                name: {
                    "data": item["data"],
                    "age": round(now - item["received"], 1),
                    "stale": (now - item["received"]) > self.stale_after,
                }
                for name, item in self._devices.items()
            }
            return {
                "connected": self.connected,
                "rejected": self.rejected,
                "last_error": self.last_error,
                "devices": devices,
            }

    def events(self) -> list:
        with self._lock:
            return list(self._events)

    def history(self, device: str, seconds: int) -> list:
        if self.sink is not None:
            try:
                rows = self.sink.history(device, seconds)
                if rows:
                    return rows
            except Exception as exc:
                self.set_error(f"db: {exc}")
        cutoff = time.time() - seconds
        with self._lock:
            return [(t, d) for t, d in self._history.get(device, ()) if t >= cutoff]

    def devices_seen(self) -> list:
        with self._lock:
            return sorted(self._devices)


class MqttListener:
    """MQTT-подписчик с TLS (8883 по умолчанию) и автопереподключением."""

    def __init__(self, state: TrafficState):
        self.state = state
        self.host = os.getenv("MQTT_HOST", "mqtt.digi2t.uz")
        self.port = int(os.getenv("MQTT_PORT", "8883"))
        self.user = os.getenv("MQTT_USERNAME") or os.getenv("MQTT_USER")
        self.password = os.getenv("MQTT_PASSWORD")
        self.use_tls = _env_bool("MQTT_TLS", default=(self.port == 8883))
        self.ca_cert = os.getenv("MQTT_CA_CERT") or None
        self.tls_insecure = _env_bool("MQTT_TLS_INSECURE", default=False)
        prefix = os.getenv("MQTT_TOPIC_PREFIX", "group05").strip()
        self.subscription = prefix if prefix.endswith("#") else prefix.rstrip("/") + "/#"
        self.client = None

    def start(self) -> None:
        import paho.mqtt.client as mqtt

        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        except AttributeError:  # paho-mqtt 1.x
            self.client = mqtt.Client()

        if self.user:
            self.client.username_pw_set(self.user, self.password)

        if self.use_tls:
            self.client.tls_set(
                ca_certs=self.ca_cert,
                cert_reqs=ssl.CERT_NONE if self.tls_insecure else ssl.CERT_REQUIRED,
            )
            if self.tls_insecure:
                self.client.tls_insecure_set(True)

        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        try:
            self.client.connect_async(self.host, self.port, keepalive=30)
            self.client.loop_start()
        except Exception as exc:
            self.state.set_error(f"mqtt: {exc}")

    def _on_connect(self, client, userdata, *args) -> None:
        client.subscribe(self.subscription)
        self.state.set_connected(True)

    def _on_disconnect(self, client, userdata, *args) -> None:
        self.state.set_connected(False)

    def _on_message(self, client, userdata, message) -> None:
        try:
            payload = message.payload.decode("utf-8", "replace")
            self.state.handle(message.topic, payload)
        except Exception as exc:
            self.state.set_error(f"handler: {exc}")