"""Traffic analytics: volume, average speed, intersection comparison, alerts.

A reading is a dict, for example one row returned by db.get_readings().
"""
from datetime import datetime

# Names of the fields in a reading.
# They match the columns of the "readings" table in db_init.sql.
FIELDS = {
    "device": "device_id",
    "time": "timestamp",
    "count": "vehicle_count",     # see COUNTER_IS_CUMULATIVE below
    "speed": "avg_speed",         # km/h
    "occupancy": "occupancy",     # share of the road, 0.0-1.0 (0.65 = 65%)
    "queue": "queue_length",      # vehicles waiting
    "visibility": "visibility",   # metres
}

# True:  vehicle_count only grows (100, 110, 125), so we add the differences.
# False: vehicle_count is new vehicles in each reading, so we add the values.
COUNTER_IS_CUMULATIVE = True

# Alert limits. An alert starts only when the limit is crossed, not when equal.
THRESHOLDS = {
    "occupancy_max": 0.80,  # 80% (write 80 if the sensor sends 0-100)
    "queue_max": 15,        # vehicles: above this the queue is too long
    "visibility_min": 200,  # metres: below this driving is dangerous
}


def to_datetime(value):
    """Accept a datetime (from MySQL) or an ISO string (from JSON)."""
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def counter_growth(counts):
    """Return how much a growing counter increased, even if it restarted."""
    total = 0
    for previous, current in zip(counts, counts[1:]):
        if current >= previous:
            total += current - previous
        else:
            total += current  # the counter restarted from 0
    return total


def traffic_volume(readings, start, end, cumulative=COUNTER_IS_CUMULATIVE):
    """Return how many vehicles passed from start to end (both included)."""
    start = to_datetime(start)
    end = to_datetime(end)
    groups = {}  # each device has its own counter
    for reading in readings:
        time = to_datetime(reading[FIELDS["time"]])
        count = reading.get(FIELDS["count"])
        if start <= time <= end and count is not None:
            device = reading[FIELDS["device"]]
            groups.setdefault(device, []).append((time, count))

    total = 0
    for pairs in groups.values():
        counts = [count for time, count in sorted(pairs)]
        if cumulative:
            total += counter_growth(counts)
        else:
            total += sum(counts)
    return total


def average(values):
    """Return the mean without None values, or None if nothing is left."""
    numbers = [value for value in values if value is not None]
    if not numbers:
        return None
    return sum(numbers) / len(numbers)


def average_speed(readings):
    """Return the mean speed in km/h, or None if there is no data."""
    return average([reading.get(FIELDS["speed"]) for reading in readings])


def compare_intersections(readings):
    """Return [(device, average occupancy), ...], the busiest first."""
    groups = {}
    for reading in readings:
        occupancy = reading.get(FIELDS["occupancy"])
        if occupancy is not None:
            device = reading[FIELDS["device"]]
            groups.setdefault(device, []).append(occupancy)

    result = [(device, average(values)) for device, values in groups.items()]
    return sorted(result, key=lambda pair: pair[1], reverse=True)


def check_alerts(reading, thresholds=THRESHOLDS):
    """Return a list of alert names for one reading (empty list = all OK)."""
    alerts = []
    occupancy = reading.get(FIELDS["occupancy"])
    queue = reading.get(FIELDS["queue"])
    visibility = reading.get(FIELDS["visibility"])

    # Separate ifs, not elif: several alerts can happen at the same time.
    if occupancy is not None and occupancy > thresholds["occupancy_max"]:
        alerts.append("high_occupancy")
    if queue is not None and queue > thresholds["queue_max"]:
        alerts.append("long_queue")
    if visibility is not None and visibility < thresholds["visibility_min"]:
        alerts.append("poor_visibility")
    return alerts
