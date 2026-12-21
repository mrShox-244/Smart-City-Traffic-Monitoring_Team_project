import json
import re

TOPIC_RE = re.compile(r"group05/traffic/(intersection\d+)")

def parse_message(topic, payload):
    """Возвращает (device, data) или None, если сообщение неверное."""
    match = TOPIC_RE.fullmatch(topic)
    if not match:
        return None
    try:
        data = json.loads(payload)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    return match.group(1), data