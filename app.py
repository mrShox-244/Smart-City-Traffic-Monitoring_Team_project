"""Flask-дашборд: Smart City Traffic Monitoring (группа 5)."""
import io
import os
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from flask import Flask, Response, jsonify, render_template, request

import analytics
import parser as msg_parser
from mqtt_client import MqttListener, TrafficState, default_sink


def load_env(path=".env"):
    """Читает KEY=VALUE из .env (если файл есть). Уже заданные переменные не трогает."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


def create_app(state=None, start_mqtt=True):
    app = Flask(__name__)
    load_env()
    state = state or TrafficState(stale_after=int(os.getenv("STALE_AFTER", "10")), sink=default_sink())
    app.config["STATE"] = state
    if start_mqtt:
        MqttListener(state).start()

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.get("/api/schema")
    def schema():
        fields = [{"key": k, "unit": v["unit"]} for k, v in msg_parser.FIELDS.items()]
        return jsonify(fields=fields)

    @app.get("/api/devices")
    def devices():
        return jsonify(state.snapshot())

    @app.get("/api/events")
    def events():
        return jsonify(events=state.events())

    @app.get("/api/analytics")
    def analytics_api():
        try:
            minutes = max(1, min(int(request.args.get("minutes", 5)), 1440))
        except ValueError:
            minutes = 5
        snap = state.snapshot()["devices"]
        per_device = {}
        for name in snap:
            rows = [r[1] for r in state.history(name, minutes * 60)]
            per_device[name] = {"avg_speed_kmh": analytics.average(rows, "avg_speed_kmh"),
                                "volume": analytics.traffic_volume(rows)}
        ranking = analytics.rank_congestion({n: d["data"] for n, d in snap.items()})
        return jsonify(minutes=minutes, devices=per_device, ranking=ranking,
                       thresholds=analytics.thresholds())

    @app.get("/plot/<kind>.png")
    def plot(kind):
        specs = {
            "speed": [("avg_speed_kmh", "Средняя скорость, км/ч")],
            "congestion": [("occupancy_pct", "Занятость, %"), ("queue_length_m", "Очередь, м")],
        }
        if kind not in specs:
            return jsonify(error="unknown plot"), 404
        device = request.args.get("device", "")
        try:
            minutes = max(1, min(int(request.args.get("minutes", 5)), 1440))
        except ValueError:
            minutes = 5
        rows = state.history(device, minutes * 60)
        fig, axes = plt.subplots(len(specs[kind]), 1, figsize=(7, 2.6 * len(specs[kind])), squeeze=False)
        for ax, (key, title) in zip(axes[:, 0], specs[kind]):
            points = [(datetime.fromtimestamp(t), d[key]) for t, d in rows if d.get(key) is not None]
            if points:
                ax.plot(*zip(*points))
                ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
                ax.tick_params(axis="x", labelsize=7)
            else:
                ax.text(0.5, 0.5, "Нет данных", ha="center", va="center", transform=ax.transAxes)
            ax.set_title(f"{title} ({device or 'устройство не выбрано'})", fontsize=10)
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        return Response(buf.getvalue(), mimetype="image/png")

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5000, threaded=True)
