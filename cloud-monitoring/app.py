import time

import psutil
from flask import Flask, jsonify, render_template

app = Flask(__name__)


def collect_metrics():
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    return {
        "cpu_percent": psutil.cpu_percent(interval=0.3),
        "memory_total_gb": round(memory.total / (1024 ** 3), 2),
        "memory_used_gb": round(memory.used / (1024 ** 3), 2),
        "memory_available_gb": round(memory.available / (1024 ** 3), 2),
        "memory_percent": memory.percent,
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "disk_used_gb": round(disk.used / (1024 ** 3), 2),
        "disk_percent": disk.percent,
        "timestamp": int(time.time()),
    }


@app.route("/")
def index():
    return render_template("index.html", metrics=collect_metrics())


@app.route("/api/metrics")
def api_metrics():
    return jsonify(collect_metrics())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
