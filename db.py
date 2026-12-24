"""Модуль работы с базой данных для Smart City Traffic Monitoring."""

import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


def get_connection():
    """Создаёт подключение к MySQL на основе переменных окружения."""
    import mysql.connector

    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "smart_city_traffic"),
        connection_timeout=int(os.getenv("DB_TIMEOUT", "3")),
    )


def _is_sqlite(conn) -> bool:
    """Определяет, является ли подключение объектом sqlite3."""
    return type(conn).__module__.startswith("sqlite3")


def _format_ts(value: Any) -> str:
    """Приводит timestamp к строке формата 'YYYY-MM-DD HH:MM:SS.mmm'."""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    return str(value)


def save_reading(conn, data: Dict[str, Any]) -> bool:
    """
    Сохраняет показание датчика в таблицу readings.

    Обязательные ключи в data: device_id, topic, run_id, sequence, timestamp.
    Повторная вставка с теми же (topic, run_id, sequence) игнорируется.

    Возвращает True, если запись добавлена, и False, если это дубликат.
    """
    sqlite = _is_sqlite(conn)
    placeholder = "?" if sqlite else "%s"
    insert_cmd = "INSERT OR IGNORE" if sqlite else "INSERT IGNORE"

    columns = (
        "device_id",
        "topic",
        "run_id",
        "sequence",
        "timestamp",
        "vehicle_count",
        "avg_speed",
        "occupancy",
        "queue_length",
        "visibility",
        "payload",
    )

    payload_val = data.get("payload")
    if isinstance(payload_val, (dict, list)):
        payload_val = json.dumps(payload_val, ensure_ascii=False)

    values: Tuple[Any, ...] = (
        data["device_id"],
        data["topic"],
        data["run_id"],
        int(data["sequence"]),
        _format_ts(data["timestamp"]),
        data.get("vehicle_count"),
        data.get("avg_speed"),
        data.get("occupancy"),
        data.get("queue_length"),
        data.get("visibility"),
        payload_val,
    )

    placeholders = ", ".join([placeholder] * len(columns))
    cols_sql = ", ".join(columns)
    sql = f"{insert_cmd} INTO readings ({cols_sql}) VALUES ({placeholders})"

    cursor = conn.cursor()
    try:
        cursor.execute(sql, values)
        conn.commit()
        return cursor.rowcount > 0
    finally:
        cursor.close()


def get_readings(
    conn,
    device: str,
    from_ts: Optional[Any] = None,
    to_ts: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    Возвращает список показаний для указанного устройства за период [from_ts, to_ts].
    """
    sqlite = _is_sqlite(conn)
    placeholder = "?" if sqlite else "%s"

    sql = f"""
        SELECT
            id, device_id, topic, run_id, sequence, timestamp,
            vehicle_count, avg_speed, occupancy, queue_length, visibility, payload
        FROM readings
        WHERE device_id = {placeholder}
    """
    params: List[Any] = [device]

    if from_ts is not None:
        sql += f" AND timestamp >= {placeholder}"
        params.append(_format_ts(from_ts))

    if to_ts is not None:
        sql += f" AND timestamp <= {placeholder}"
        params.append(_format_ts(to_ts))

    sql += " ORDER BY timestamp ASC, sequence ASC"

    cursor = conn.cursor()
    try:
        cursor.execute(sql, tuple(params))
        col_names = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        return [dict(zip(col_names, row)) for row in rows]
    finally:
        cursor.close()


def save_event(conn, event: Dict[str, Any]) -> int:
    """
    Сохраняет событие в таблицу events.

    Обязательные ключи в event: device_id, event_type, message, timestamp.
    Необязательный ключ: severity (по умолчанию 'info').

    Возвращает id созданной записи.
    """
    sqlite = _is_sqlite(conn)
    placeholder = "?" if sqlite else "%s"

    sql = f"""
        INSERT INTO events (device_id, event_type, severity, message, timestamp)
        VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
    """
    values = (
        event["device_id"],
        event["event_type"],
        event.get("severity", "info"),
        event["message"],
        _format_ts(event["timestamp"]),
    )

    cursor = conn.cursor()
    try:
        cursor.execute(sql, values)
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        cursor.close()