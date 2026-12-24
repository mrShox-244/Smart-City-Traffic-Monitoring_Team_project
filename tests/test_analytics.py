from analytics import (
    FIELDS,
    THRESHOLDS,
    average_speed,
    check_alerts,
    compare_intersections,
    traffic_volume,
)


def make(device="A", time="2026-12-24T10:00:00", count=10, speed=40,
         occupancy=0.5, queue=5, visibility=1000):
    """Build one normal reading; each test changes only what it needs."""
    return {
        FIELDS["device"]: device,
        FIELDS["time"]: time,
        FIELDS["count"]: count,
        FIELDS["speed"]: speed,
        FIELDS["occupancy"]: occupancy,
        FIELDS["queue"]: queue,
        FIELDS["visibility"]: visibility,
    }


def test_volume_counts_only_the_period():
    readings = [
        make(time="2026-12-24T09:59:59", count=100),
        make(time="2026-12-24T10:00:00", count=10),
        make(time="2026-12-24T11:00:00", count=20),
        make(time="2026-12-24T11:00:01", count=100),
    ]
    total = traffic_volume(
        readings, "2026-12-24T10:00:00", "2026-12-24T11:00:00",
        cumulative=False)
    assert total == 30


def test_volume_with_growing_counters():
    readings = [
        make(device="A", time="2026-12-24T10:00:00", count=100),
        make(device="B", time="2026-12-24T10:00:00", count=500),
        make(device="A", time="2026-12-24T10:30:00", count=110),
        make(device="B", time="2026-12-24T10:30:00", count=505),
        make(device="A", time="2026-12-24T11:00:00", count=4),  # restarted
    ]
    total = traffic_volume(
        readings, "2026-12-24T10:00:00", "2026-12-24T11:00:00",
        cumulative=True)
    assert total == 10 + 5 + 4


def test_average_speed():
    readings = [make(speed=30), make(speed=50), make(speed=None)]
    assert average_speed(readings) == 40


def test_average_speed_without_data():
    assert average_speed([]) is None


def test_compare_intersections_busiest_first():
    readings = [
        make(device="A", occupancy=0.25),
        make(device="B", occupancy=1.0),
        make(device="A", occupancy=0.5),
        make(device="B", occupancy=0.75),
    ]
    assert compare_intersections(readings) == [("B", 0.875), ("A", 0.375)]


def test_no_alerts_for_normal_reading():
    assert check_alerts(make()) == []


def test_high_occupancy_alert():
    assert check_alerts(make(occupancy=0.95)) == ["high_occupancy"]


def test_long_queue_alert():
    assert check_alerts(make(queue=30)) == ["long_queue"]


def test_poor_visibility_alert():
    assert check_alerts(make(visibility=50)) == ["poor_visibility"]


def test_several_alerts_together():
    reading = make(occupancy=0.95, queue=30, visibility=50)
    assert check_alerts(reading) == [
        "high_occupancy", "long_queue", "poor_visibility"]


def test_value_equal_to_limit_is_not_an_alert():
    reading = make(
        occupancy=THRESHOLDS["occupancy_max"],
        queue=THRESHOLDS["queue_max"],
        visibility=THRESHOLDS["visibility_min"],
    )
    assert check_alerts(reading) == []
