"""Flask availability and JSON API tests. No MQTT broker or MySQL needed."""
import importlib
import importlib.util

import pytest

# Until app.py is written, the tests are skipped instead of failing
pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("app") is None, reason="app.py is not added yet"
)


@pytest.fixture
def flask_app():
    module = importlib.import_module("app")
    if not hasattr(module, "app") and not hasattr(module, "create_app"):
        pytest.skip("app.py has no Flask app yet")
    # Supports both "app = Flask(__name__)" and "def create_app()"
    app = module.create_app() if hasattr(module, "create_app") else module.app
    app.config["TESTING"] = True
    return app


@pytest.fixture
def client(flask_app):
    return flask_app.test_client()


def test_home_page_returns_200(client):
    response = client.get("/")
    assert response.status_code == 200


def test_home_page_is_html(client):
    response = client.get("/")
    assert response.mimetype == "text/html"


def test_api_routes_return_json(flask_app, client):
    # Finds every GET /api/... route that has no <parameters> in its URL
    urls = [
        rule.rule
        for rule in flask_app.url_map.iter_rules()
        if rule.rule.startswith("/api/") and "GET" in rule.methods and not rule.arguments
    ]
    if not urls:
        pytest.skip("no /api/ routes yet")

    for url in urls:
        response = client.get(url)
        assert response.is_json, f"{url} did not return JSON"
        assert response.status_code != 500, f"{url} crashed"


def test_unknown_page_returns_404(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
