import os
import platform
import socket
import threading
import time
from datetime import datetime, timezone

import psutil
from flask import Flask, jsonify, render_template

app = Flask(__name__)

_rate_lock = threading.Lock()
_previous = {"at": None, "disk": None, "net": None}


def bytes_label(value):
    value = float(value or 0)
    units = ["B", "KB", "MB", "GB", "TB"]
    for unit in units:
        if abs(value) < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} TB"


def safe_call(fn, default=None):
    try:
        return fn()
    except (psutil.Error, OSError, RuntimeError, AttributeError):
        return default


def rate(current, previous, elapsed):
    if previous is None or elapsed <= 0:
        return 0.0
    return max(0.0, (current - previous) / elapsed)


def collect_metrics():
    now = time.time()
    cpu_percent = psutil.cpu_percent(interval=0.2)
    per_cpu = psutil.cpu_percent(interval=None, percpu=True)
    cpu_times = psutil.cpu_times()
    cpu_stats = psutil.cpu_stats()
    freq = safe_call(psutil.cpu_freq)
    load = safe_call(psutil.getloadavg, (None, None, None))
    memory = psutil.virtual_memory()
    swap = psutil.swap_memory()
    boot = psutil.boot_time()

    disks = []
    for part in psutil.disk_partitions(all=False):
        usage = safe_call(lambda part=part: psutil.disk_usage(part.mountpoint))
        if usage is None:
            continue
        disks.append({
            "device": part.device,
            "mountpoint": part.mountpoint,
            "fstype": part.fstype,
            "total": usage.total,
            "used": usage.used,
            "free": usage.free,
            "percent": usage.percent,
            "total_label": bytes_label(usage.total),
            "used_label": bytes_label(usage.used),
            "free_label": bytes_label(usage.free),
        })

    disk_io = safe_call(psutil.disk_io_counters)
    net_io = safe_call(lambda: psutil.net_io_counters(pernic=True), {}) or {}
    if_stats = safe_call(psutil.net_if_stats, {}) or {}
    if_addrs = safe_call(psutil.net_if_addrs, {}) or {}

    with _rate_lock:
        elapsed = 0 if _previous["at"] is None else now - _previous["at"]
        prev_disk = _previous["disk"]
        prev_net = _previous["net"] or {}
        _previous["at"] = now
        _previous["disk"] = disk_io
        _previous["net"] = net_io

    disk_io_payload = None
    if disk_io is not None:
        disk_io_payload = {
            "read_count": disk_io.read_count,
            "write_count": disk_io.write_count,
            "read_bytes": disk_io.read_bytes,
            "write_bytes": disk_io.write_bytes,
            "read_bytes_label": bytes_label(disk_io.read_bytes),
            "write_bytes_label": bytes_label(disk_io.write_bytes),
            "read_bytes_per_sec": round(rate(disk_io.read_bytes, getattr(prev_disk, "read_bytes", None), elapsed), 1),
            "write_bytes_per_sec": round(rate(disk_io.write_bytes, getattr(prev_disk, "write_bytes", None), elapsed), 1),
            "read_time_ms": getattr(disk_io, "read_time", None),
            "write_time_ms": getattr(disk_io, "write_time", None),
            "busy_time_ms": getattr(disk_io, "busy_time", None),
        }

    interfaces = []
    for name, counters in net_io.items():
        stats = if_stats.get(name)
        addresses = []
        for addr in if_addrs.get(name, []):
            addresses.append({
                "family": str(addr.family).replace("AddressFamily.", ""),
                "address": addr.address,
                "netmask": addr.netmask,
            })
        previous = prev_net.get(name)
        interfaces.append({
            "name": name,
            "is_up": bool(stats.isup) if stats else None,
            "speed_mbps": stats.speed if stats else None,
            "mtu": stats.mtu if stats else None,
            "addresses": addresses,
            "bytes_sent": counters.bytes_sent,
            "bytes_recv": counters.bytes_recv,
            "bytes_sent_label": bytes_label(counters.bytes_sent),
            "bytes_recv_label": bytes_label(counters.bytes_recv),
            "packets_sent": counters.packets_sent,
            "packets_recv": counters.packets_recv,
            "errin": counters.errin,
            "errout": counters.errout,
            "dropin": counters.dropin,
            "dropout": counters.dropout,
            "sent_per_sec": round(rate(counters.bytes_sent, getattr(previous, "bytes_sent", None), elapsed), 1),
            "recv_per_sec": round(rate(counters.bytes_recv, getattr(previous, "bytes_recv", None), elapsed), 1),
        })

    connections = safe_call(lambda: psutil.net_connections(kind="inet"), []) or []
    connection_status = {}
    for conn in connections:
        status = conn.status or "UNKNOWN"
        connection_status[status] = connection_status.get(status, 0) + 1

    temperatures = []
    for chip, entries in (safe_call(psutil.sensors_temperatures, {}) or {}).items():
        for entry in entries:
            temperatures.append({
                "chip": chip,
                "label": entry.label or chip,
                "current": entry.current,
                "high": entry.high,
                "critical": entry.critical,
            })

    fans = []
    for chip, entries in (safe_call(psutil.sensors_fans, {}) or {}).items():
        for entry in entries:
            fans.append({
                "chip": chip,
                "label": entry.label or chip,
                "rpm": entry.current,
            })

    battery = safe_call(psutil.sensors_battery)
    battery_payload = None
    if battery is not None:
        battery_payload = {
            "percent": battery.percent,
            "plugged": battery.power_plugged,
            "seconds_left": battery.secsleft,
        }

    process_status = {}
    ranked = []
    for proc in psutil.process_iter(["pid", "name", "status", "cpu_percent", "memory_percent", "num_threads"]):
        info = proc.info
        status = info.get("status") or "unknown"
        process_status[status] = process_status.get(status, 0) + 1
        ranked.append({
            "pid": info.get("pid"),
            "name": info.get("name") or "unknown",
            "status": status,
            "cpu_percent": info.get("cpu_percent") or 0.0,
            "memory_percent": round(info.get("memory_percent") or 0.0, 2),
            "threads": info.get("num_threads"),
        })

    uname = platform.uname()
    return {
        "source": "host",
        "collected_at": datetime.fromtimestamp(now, timezone.utc).isoformat(),
        "timestamp": int(now),
        "host": {
            "hostname": socket.gethostname(),
            "system": uname.system,
            "release": uname.release,
            "version": uname.version,
            "machine": uname.machine,
            "processor": uname.processor or platform.processor(),
            "python": platform.python_version(),
            "boot_time": datetime.fromtimestamp(boot, timezone.utc).isoformat(),
            "uptime_seconds": int(now - boot),
            "logged_in_sessions": len(safe_call(psutil.users, []) or []),
            "pid": os.getpid(),
        },
        "cpu": {
            "percent": cpu_percent,
            "per_cpu": per_cpu,
            "logical_count": psutil.cpu_count(logical=True),
            "physical_count": psutil.cpu_count(logical=False),
            "freq_current_mhz": getattr(freq, "current", None),
            "freq_min_mhz": getattr(freq, "min", None),
            "freq_max_mhz": getattr(freq, "max", None),
            "times": cpu_times._asdict(),
            "stats": cpu_stats._asdict(),
            "load_1": None if load[0] is None else round(load[0], 2),
            "load_5": None if load[1] is None else round(load[1], 2),
            "load_15": None if load[2] is None else round(load[2], 2),
        },
        "memory": {
            **{key: getattr(memory, key) for key in memory._fields},
            "total_label": bytes_label(memory.total),
            "used_label": bytes_label(memory.used),
            "available_label": bytes_label(memory.available),
            "free_label": bytes_label(memory.free),
            "active_label": bytes_label(getattr(memory, "active", 0)) if hasattr(memory, "active") else None,
            "inactive_label": bytes_label(getattr(memory, "inactive", 0)) if hasattr(memory, "inactive") else None,
            "buffers_label": bytes_label(getattr(memory, "buffers", 0)) if hasattr(memory, "buffers") else None,
            "cached_label": bytes_label(getattr(memory, "cached", 0)) if hasattr(memory, "cached") else None,
            "shared_label": bytes_label(getattr(memory, "shared", 0)) if hasattr(memory, "shared") else None,
        },
        "swap": {
            **swap._asdict(),
            "total_label": bytes_label(swap.total),
            "used_label": bytes_label(swap.used),
            "free_label": bytes_label(swap.free),
        },
        "disks": disks,
        "disk_io": disk_io_payload,
        "network": interfaces,
        "connections": {
            "total": len(connections),
            "by_status": connection_status,
        },
        "sensors": {
            "temperatures": temperatures,
            "fans": fans,
            "battery": battery_payload,
        },
        "processes": {
            "count": len(ranked),
            "by_status": process_status,
            "top_cpu": sorted(ranked, key=lambda item: item["cpu_percent"], reverse=True)[:8],
            "top_memory": sorted(ranked, key=lambda item: item["memory_percent"], reverse=True)[:8],
        },
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/metrics")
def api_metrics():
    return jsonify(collect_metrics())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
