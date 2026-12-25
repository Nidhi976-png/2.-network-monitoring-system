"""SQLite database setup and helpers for NetWatch."""

import os
import sqlite3
import threading

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database")
DB_PATH = os.path.join(DB_DIR, "monitor.db")

_local = threading.local()


def get_db():
    conn = getattr(_local, "conn", None)
    if conn is None:
        os.makedirs(DB_DIR, exist_ok=True)
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        _local.conn = conn
    return conn


def init_db():
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS devices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            ip_address TEXT NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'UNKNOWN',
            last_checked TEXT,
            last_latency REAL,
            failures INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS monitoring_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL DEFAULT (datetime('now')),
            status TEXT NOT NULL,
            latency_ms REAL,
            error_message TEXT,
            FOREIGN KEY (device_id) REFERENCES devices (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL DEFAULT (datetime('now')),
            event TEXT NOT NULL,
            status TEXT NOT NULL,
            message TEXT NOT NULL,
            FOREIGN KEY (device_id) REFERENCES devices (id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_devices_status ON devices (status);
        CREATE INDEX IF NOT EXISTS idx_logs_device ON monitoring_logs (device_id);
        CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON monitoring_logs (timestamp);
        CREATE INDEX IF NOT EXISTS idx_alerts_device ON alerts (device_id);
        CREATE INDEX IF NOT EXISTS idx_alerts_timestamp ON alerts (timestamp);
        """
    )
    conn.commit()

    count = conn.execute("SELECT COUNT(*) AS total FROM devices").fetchone()["total"]
    if count == 0:
        defaults = [
            ("Gateway", "192.168.1.1", "Default network gateway"),
            ("Router", "192.168.1.254", "Local network router"),
            ("Localhost", "127.0.0.1", "Loopback address for self-test"),
            ("Google DNS", "8.8.8.8", "Public DNS resolver"),
        ]
        conn.executemany(
            "INSERT INTO devices (name, ip_address, description) VALUES (?, ?, ?)",
            defaults,
        )
        conn.commit()


def fetch_all_devices():
    rows = get_db().execute(
        "SELECT * FROM devices ORDER BY id ASC"
    ).fetchall()
    return [dict(row) for row in rows]


def create_device(name: str, ip_address: str, description: str = ""):
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO devices (name, ip_address, description, status, last_checked, last_latency, failures) VALUES (?, ?, ?, 'UNKNOWN', NULL, NULL, 0)",
        (name, ip_address, description),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM devices WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return dict(row)


def update_device(device_id: int, name: str, ip_address: str, description: str = ""):
    conn = get_db()
    cursor = conn.execute(
        "UPDATE devices SET name = ?, ip_address = ?, description = ? WHERE id = ?",
        (name, ip_address, description, device_id),
    )
    conn.commit()
    if cursor.rowcount == 0:
        return None
    row = conn.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    return dict(row)


def delete_device(device_id: int):
    conn = get_db()
    cursor = conn.execute("DELETE FROM devices WHERE id = ?", (device_id,))
    conn.commit()
    return cursor.rowcount > 0


def get_recent_logs(limit: int = 100, status_filter: str = "all"):
    query = """
        SELECT ml.id, ml.device_id, d.name AS device_name, d.ip_address, ml.timestamp,
               ml.status, ml.latency_ms, ml.error_message
        FROM monitoring_logs ml
        JOIN devices d ON d.id = ml.device_id
    """
    params = []
    normalized = (status_filter or "all").lower()

    if normalized == "online":
        query += " WHERE ml.status = 'ONLINE'"
    elif normalized == "offline":
        query += " WHERE ml.status = 'OFFLINE'"
    elif normalized == "failures":
        query += " WHERE ml.status = 'OFFLINE' OR ml.error_message IS NOT NULL"

    query += " ORDER BY ml.id DESC LIMIT ?"
    params.append(max(1, int(limit)))

    rows = get_db().execute(query, params).fetchall()
    return [dict(row) for row in rows]


def get_recent_alerts(limit: int = 100):
    rows = get_db().execute(
        """
        SELECT a.id, a.device_id, a.timestamp, a.event, a.status, a.message,
               d.name, d.ip_address
        FROM alerts a
        JOIN devices d ON d.id = a.device_id
        ORDER BY a.id DESC
        LIMIT ?
        """,
        (max(1, int(limit)),),
    ).fetchall()
    return [dict(row) for row in rows]


def get_statistics_data(device_id: int = None):
    conn = get_db()

    online_count = conn.execute("SELECT COUNT(*) AS total FROM monitoring_logs WHERE status = 'ONLINE'").fetchone()["total"]
    offline_count = conn.execute("SELECT COUNT(*) AS total FROM monitoring_logs WHERE status = 'OFFLINE'").fetchone()["total"]

    latency_data = []
    if device_id is not None:
        rows = conn.execute(
            """
            SELECT timestamp, latency_ms
            FROM monitoring_logs
            WHERE device_id = ?
            ORDER BY id DESC
            LIMIT 30
            """,
            (device_id,),
        ).fetchall()
        latency_data = [
            {"timestamp": row["timestamp"], "latency_ms": row["latency_ms"]}
            for row in reversed(rows)
        ]
    else:
        rows = conn.execute(
            """
            SELECT device_id, timestamp, latency_ms
            FROM monitoring_logs
            ORDER BY id DESC
            LIMIT 60
            """
        ).fetchall()
        latency_data = [
            {"timestamp": row["timestamp"], "latency_ms": row["latency_ms"], "device_id": row["device_id"]}
            for row in reversed(rows)
        ]

    availability = []
    for device in fetch_all_devices():
        total = conn.execute(
            "SELECT COUNT(*) AS total FROM monitoring_logs WHERE device_id = ?",
            (device["id"],),
        ).fetchone()["total"]
        success = conn.execute(
            "SELECT COUNT(*) AS total FROM monitoring_logs WHERE device_id = ? AND status = 'ONLINE'",
            (device["id"],),
        ).fetchone()["total"]
        percent = round((success / total) * 100, 2) if total else 0
        availability.append(
            {
                "device_id": device["id"],
                "name": device["name"],
                "ip_address": device["ip_address"],
                "availability": percent,
            }
        )

    return {
        "online_offline_counts": {
            "online": online_count,
            "offline": offline_count,
        },
        "latency_history": latency_data,
        "availability": availability,
    }


def reset_db():
    conn = get_db()
    conn.executescript(
        """
        DROP TABLE IF EXISTS monitoring_logs;
        DROP TABLE IF EXISTS alerts;
        DROP TABLE IF EXISTS devices;
        """
    )
    conn.commit()
    init_db()
