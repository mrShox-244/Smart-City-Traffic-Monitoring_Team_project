from parser import parse_message

TOPIC = "group05/traffic/intersection01"

def test_valid_message():
    assert parse_message(TOPIC, '{"a": 1}') == ("intersection01", {"a": 1})

def test_bad_json():
    assert parse_message(TOPIC, "{oops") is None

def test_wrong_topic():
    assert parse_message("group01/x", '{"a": 1}') is None

def test_not_object():
    assert parse_message(TOPIC, "[1, 2]") is None