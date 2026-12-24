"""Тесты для модуля db.py с использованием SQLite в памяти."""

import sqlite3
import pytest

from db import get_readings, save_event, save_reading


@pytest.fixture
def conn():
    """Создаёт временную БД SQLite в памяти с нужными таблицами."""
    connection = sqlite3.connect(":memory:")
    connection.executescript(
        """
        CREATE TABLE readings (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id       TEXT NOT NULL,
            topic           TEXT NOT NULL,
            run_id          TEXT NOT NULL,
            sequence        INTEGER NOT NULL,
            timestamp       TEXT NOT NULL,
            vehicle_count   INTEGER,
            avg_speed       REAL,
            occupancy       REAL,
            queue_length    INTEGER,
            visibility      REAL,
            payload         TEXT,
            UNIQUE (topic, run_id, sequence)
        );

        CREATE TABLE events (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id       TEXT NOT NULL,
            event_type      TEXT NOT NULL,
            severity        TEXT NOT NULL DEFAULT 'info',
            message         TEXT NOT NULL,
            timestamp       TEXT NOT NULL
        );
        """
    )
    yield connection
    connection.close()


def test_save_and_get_reading(conn):
    sample = {
        "device_id": "crossroad_01",
        "topic": "traffic/crossroad_01/data",
        "run_id": "run_2026_01",
        "sequence": 1,
        "timestamp": "2026-12-24 14:00:00",
        "vehicle_count": 12,
        "avg_speed": 48.5,
        "occupancy": 0.65,
        "queue_length": 4,
        "visibility": 500.0,
        "payload": {"raw": "ok"},
    }

    inserted = save_reading(conn, sample)
    assert inserted is True

    rows = get_readings(conn, device="crossroad_01")
    assert len(rows) == 1
    assert rows[0]["device_id"] == "crossroad_01"
    assert rows[0]["vehicle_count"] == 12
    assert rows[0]["avg_speed"] == 48.5
    assert rows[0]["occupancy"] == 0.65
    assert rows[0]["queue_length"] == 4
    assert rows[0]["visibility"] == 500.0


def test_get_readings_filters_by_device_and_time(conn):
    base = [
        {
            "device_id": "crossroad_01",
            "topic": "traffic/crossroad_01",
            "run_id": "r1",
            "sequence": 1,
            "timestamp": "2026-12-24 10:00:00",
            "vehicle_count": 5,
        },
        {
            "device_id": "crossroad_01",
            "topic": "traffic/crossroad_01",
            "run_id": "r1",
            "sequence": 2,
            "timestamp": "2026-12-24 12:00:00",
            "vehicle_count": 15,
        },
        {
            "device_id": "crossroad_01",
            "topic": "traffic/crossroad_01",
            "run_id": "r1",
            "sequence": 3,
            "timestamp": "2026-12-24 15:00:00",
            "vehicle_count": 8,
        },
        {
            "device_id": "crossroad_02",
            "topic": "traffic/crossroad_02",
            "run_id": "r1",
            "sequence": 1,
            "timestamp": "2026-12-24 12:00:00",
            "vehicle_count": 20,
        },
    ]
    for item in base:
        save_reading(conn, item)

    rows = get_readings(
        conn,
        device="crossroad_01",
        from_ts="2026-12-24 11:00:00",
        to_ts="2026-12-24 14:00:00",
    )
    assert len(rows) == 1
    assert rows[0]["sequence"] == 2
    assert rows[0]["vehicle_count"] == 15


def test_duplicate_reading_is_ignored(conn):
    sample = {
        "device_id": "crossroad_01",
        "topic": "traffic/crossroad_01",
        "run_id": "run_dup",
        "sequence": 42,
        "timestamp": "2026-12-24 14:30:00",
        "vehicle_count": 7,
    }

    first = save_reading(conn, sample)
    second = save_reading(conn, sample)

    assert first is True
    assert second is False

    rows = get_readings(conn, device="crossroad_01")
    assert len(rows) == 1


def test_save_event(conn):
    event = {
        "device_id": "crossroad_01",
        "event_type": "high_occupancy",
        "severity": "warning",
        "message": "Occupancy exceeded threshold",
        "timestamp": "2026-12-24 14:35:00",
    }

    event_id = save_event(conn, event)
    assert event_id >= 1

    cursor = conn.cursor()
    cursor.execute(
        "SELECT device_id, event_type, severity, message FROM events WHERE id = ?",
        (event_id,),
    )
    row = cursor.fetchone()
    cursor.close()

    assert row == (
        "crossroad_01",
        "high_occupancy",
        "warning",
        "Occupancy exceeded threshold",
    )