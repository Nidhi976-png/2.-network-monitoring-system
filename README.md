# NetWatch – Python-Based Network Monitoring and Alert System

## Project Objective

NetWatch is a college-level Python mini project for monitoring multiple network devices using real ICMP ping checks. It performs live availability checks, measures latency, detects outages, stores results in SQLite, raises alerts, and shows dashboard metrics and charts.

## Key Features

- Real ping checks against configured IP addresses
- Device add, edit, and delete operations
- Live dashboard with summary cards
- Automatic monitoring with configurable intervals
- SQLite-backed logging and alert history
- Latency and availability graphs using Chart.js
- CSV export for logs and alerts
- Responsive dark dashboard UI

## Technology Stack

- Python 3
- Flask
- SQLite
- JavaScript + HTML + CSS
- Chart.js
- System ping utilities

## System Architecture

Frontend Dashboard -> Python Flask API -> Monitoring Engine -> OS Ping Command -> Network Devices -> SQLite Logs/Alerts

The frontend never simulates the network state. The backend executes real ping commands from the host system and stores actual results.

## Installation

```bash
cd network-monitor
python -m venv venv
```

### Linux/macOS

```bash
source venv/bin/activate
pip install -r requirements.txt
```

### Windows

```powershell
venv\Scripts\activate
pip install -r requirements.txt
```

## Run the Application

```bash
python app.py
```

Open: http://localhost:5051

## Monitoring Behavior

The application uses the operating system ping utility:

- Linux/macOS: `ping -c 1 -W 1 <IP>`
- Windows: `ping -n 1 -w 1000 <IP>`

The backend automatically chooses the correct command based on the operating system. If a device is reachable, the tool records the latency in milliseconds. If it fails, the application records the error reason and marks the device offline.

## Database Structure

SQLite database file: `database/monitor.db`

Tables:

- `devices`
  - id
  - name
  - ip_address
  - description
  - status
  - last_checked
  - last_latency
  - failures
  - created_at

- `monitoring_logs`
  - id
  - device_id
  - timestamp
  - status
  - latency_ms
  - error_message

- `alerts`
  - id
  - device_id
  - timestamp
  - event
  - status
  - message

## API Endpoints

- `GET /api/devices`
- `POST /api/devices`
- `PUT /api/devices/<id>`
- `DELETE /api/devices/<id>`
- `GET /api/status`
- `GET /api/logs`
- `GET /api/alerts`
- `POST /api/monitoring/start`
- `POST /api/monitoring/stop`
- `GET /api/monitoring/status`
- `GET /api/statistics`
- `GET /api/export/logs`
- `GET /api/export/alerts`

## Demo Guide

To demonstrate the project safely:

1. Start the app.
2. Open the dashboard in the browser.
3. Add devices such as `127.0.0.1`, `8.8.8.8`, or your router IP.
4. Click Start Monitoring.
5. Watch the status table update automatically.
6. Disconnect or disable one target device temporarily (or stop the service on a local host if testing locally).
7. Observe the status change from ONLINE to OFFLINE.
8. Check the alert panel and monitoring logs.
9. Restore connectivity and watch the device recover.
10. View the latency graph and export logs as CSV.

> Important: only monitor devices you explicitly control or are authorized to test.

## Project Structure

```text
network-monitor/
├── app.py
├── database.py
├── requirements.txt
├── README.md
├── database/
│   └── monitor.db
├── exports/
├── services/
│   ├── __init__.py
│   ├── ping_service.py
│   ├── monitoring_service.py
│   └── alert_service.py
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── dashboard.js
└── templates/
    └── index.html
```

## Expected Outcomes Mapping

- Multiple IP availability: handled by backend ping service
- Latency measurement: recorded in `monitoring_logs` and displayed on graphs
- Unreachable detection: status transitions to OFFLINE
- Alerts: generated when ONLINE -> OFFLINE and OFFLINE -> ONLINE
- Log persistence: SQLite database stores all checks and events
- Dashboards and graphs: frontend shows metrics and charts

## Notes

This project is designed to run locally on a student’s machine and is safe for classroom demonstration. It performs only simple availability checks with the system `ping` utility and does not scan ports or inspect packets.
