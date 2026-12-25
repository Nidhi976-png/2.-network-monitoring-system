from __future__ import annotations

import csv
import io
from typing import Any, Dict

from flask import Flask, Response, jsonify, render_template, request

from database import (
    create_device,
    delete_device,
    fetch_all_devices,
    get_db,
    get_recent_alerts,
    get_recent_logs,
    get_statistics_data,
    init_db,
    update_device,
)
from services.monitoring_service import monitoring_service
from services.ping_service import is_valid_ip

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

init_db()


@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/devices")
def api_get_devices():
    return jsonify({"devices": fetch_all_devices()})


@app.post("/api/devices")
def api_create_device():
    payload = request.get_json(silent=True) or {}
    name = (payload.get("name") or "").strip()
    ip_address = (payload.get("ip_address") or "").strip()
    description = (payload.get("description") or "").strip()

    if not name:
        return jsonify({"error": "Device name is required."}), 400
    if not is_valid_ip(ip_address):
        return jsonify({"error": "Invalid IP address."}), 400

    device = create_device(name, ip_address, description)
    return jsonify({"device": device}), 201


@app.put("/api/devices/<int:device_id>")
def api_update_device(device_id: int):
    payload = request.get_json(silent=True) or {}
    name = (payload.get("name") or "").strip()
    ip_address = (payload.get("ip_address") or "").strip()
    description = (payload.get("description") or "").strip()

    if not name:
        return jsonify({"error": "Device name is required."}), 400
    if not is_valid_ip(ip_address):
        return jsonify({"error": "Invalid IP address."}), 400

    device = update_device(device_id, name, ip_address, description)
    if device is None:
        return jsonify({"error": "Device not found."}), 404
    return jsonify({"device": device})


@app.delete("/api/devices/<int:device_id>")
def api_delete_device(device_id: int):
    deleted = delete_device(device_id)
    if not deleted:
        return jsonify({"error": "Device not found."}), 404
    return jsonify({"message": "Device deleted successfully."})


@app.get("/api/status")
def api_status():
    devices = fetch_all_devices()
    online_count = sum(1 for device in devices if device.get("status") == "ONLINE")
    offline_count = sum(1 for device in devices if device.get("status") == "OFFLINE")
    latencies = [
        float(device["last_latency"])
        for device in devices
        if device.get("last_latency") is not None and device.get("last_latency") != ""
    ]
    average_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0

    alerts = get_recent_alerts(50)
    active_alerts = sum(1 for device in devices if device.get("status") == "OFFLINE")

    return jsonify(
        {
            "total_devices": len(devices),
            "online_devices": online_count,
            "offline_devices": offline_count,
            "average_latency": average_latency,
            "active_alerts": active_alerts,
            "alerts": alerts,
        }
    )


@app.get("/api/logs")
def api_logs():
    status_filter = (request.args.get("status") or "all").lower()
    limit = request.args.get("limit", default=100, type=int)
    logs = get_recent_logs(limit=limit, status_filter=status_filter)
    return jsonify({"logs": logs})


@app.get("/api/alerts")
def api_alerts():
    limit = request.args.get("limit", default=100, type=int)
    alerts = get_recent_alerts(limit=limit)
    return jsonify({"alerts": alerts})


@app.post("/api/monitoring/start")
def api_start_monitoring():
    payload = request.get_json(silent=True) or {}
    interval = payload.get("interval", 10)
    monitoring_service.set_interval(interval)
    return jsonify(monitoring_service.start())


@app.post("/api/monitoring/stop")
def api_stop_monitoring():
    return jsonify(monitoring_service.stop())


@app.get("/api/monitoring/status")
def api_monitoring_status():
    return jsonify(monitoring_service.status())


@app.get("/api/statistics")
def api_statistics():
    device_id = request.args.get("device_id", type=int)
    stats = get_statistics_data(device_id)
    return jsonify(stats)


@app.get("/api/export/logs")
def export_logs():
    rows = get_recent_logs(limit=5000, status_filter="all")
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["id", "device_id", "device_name", "ip_address", "timestamp", "status", "latency_ms", "error_message"],
    )
    writer.writeheader()
    for row in rows:
        writer.writerow({
            "id": row["id"],
            "device_id": row["device_id"],
            "device_name": row["device_name"],
            "ip_address": row["ip_address"],
            "timestamp": row["timestamp"],
            "status": row["status"],
            "latency_ms": row["latency_ms"],
            "error_message": row["error_message"] or "",
        })
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=monitoring_logs.csv"})


@app.get("/api/export/alerts")
def export_alerts():
    rows = get_recent_alerts(limit=5000)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=["id", "timestamp", "device_name", "ip_address", "event", "status", "message"])
    writer.writeheader()
    for row in rows:
        writer.writerow({
            "id": row["id"],
            "timestamp": row["timestamp"],
            "device_name": row["name"],
            "ip_address": row["ip_address"],
            "event": row["event"],
            "status": row["status"],
            "message": row["message"],
        })
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=alert_history.csv"})


@app.errorhandler(400)
def bad_request(error):
    return jsonify({"error": "Bad request."}), 400


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Resource not found."}), 404


@app.errorhandler(500)
def internal_server_error(error):
    return jsonify({"error": "Server error. Please try again later."}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5051, debug=True)
