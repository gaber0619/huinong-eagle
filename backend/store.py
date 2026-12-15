"""内存缓存 + SQLite 历史。

两个职责，别混：
1. latest：只保留最新一条。新打开的页面通过 /api/latest 立刻拿到，不用等下一秒。
2. telemetry 表：按时间存历史，供曲线回放和事后分析。

SQLite 连接是「一个连接 + 一把锁」的用法：
简单、够用，单机 1Hz 写入毫无压力。并发再高就要换连接池或换库。
"""

import json
import os
import sqlite3
import threading
from datetime import datetime, timedelta

from decision import build_advice


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Store:
    def __init__(self, db_path: str, threshold: float = 18.0):
        self.db_path = db_path
        self.threshold = threshold

        parent = os.path.dirname(db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)

        self._lock = threading.Lock()
        self._latest = None
        self._status: dict[str, bool] = {}

        # check_same_thread=False：允许 MQTT 线程和 Flask 线程共用这个连接。
        # 代价是必须自己用 Lock 保证同一时刻只有一个线程在读写。
        self._db = sqlite3.connect(db_path, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS telemetry (
                    id             INTEGER PRIMARY KEY AUTOINCREMENT,
                    device         TEXT    NOT NULL,
                    ts             TEXT    NOT NULL,
                    soil_moisture  REAL,
                    air_temp       REAL,
                    air_humidity   REAL,
                    battery        REAL,
                    payload        TEXT    NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON telemetry(ts);
                """
            )
            self._db.commit()

    def set_status(self, device: str, online: bool) -> None:
        with self._lock:
            self._status[device] = online
            if self._latest and self._latest.get("device") == device:
                self._latest["online"] = online

    def ingest(self, payload: dict) -> dict:
        """收到一条遥测：补字段 → 算建议 → 更新缓存 → 落库。"""
        snapshot = dict(payload)
        device = snapshot.get("device", "unknown")
        snapshot["received_at"] = now_iso()
        snapshot["online"] = self._status.get(device, True)
        snapshot["advice"] = build_advice(snapshot, self.threshold)

        soil = (snapshot.get("soil") or {}).get("moisture")
        env = snapshot.get("env") or {}
        rover = snapshot.get("rover") or {}

        with self._lock:
            self._latest = snapshot
            self._db.execute(
                """INSERT INTO telemetry
                   (device, ts, soil_moisture, air_temp, air_humidity, battery, payload)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    device,
                    snapshot.get("ts") or now_iso(),
                    soil,
                    env.get("air_temp"),
                    env.get("air_humidity"),
                    rover.get("battery"),
                    json.dumps(snapshot, ensure_ascii=False),
                ),
            )
            self._db.commit()

        return snapshot

    def latest(self) -> dict | None:
        with self._lock:
            return dict(self._latest) if self._latest else None

    def history(self, minutes: int = 10) -> list[dict]:
        since = (datetime.now().astimezone() - timedelta(minutes=minutes)).isoformat(
            timespec="seconds"
        )
        with self._lock:
            rows = self._db.execute(
                """SELECT ts, soil_moisture, air_temp, battery
                   FROM telemetry
                   WHERE ts >= ?
                   ORDER BY id ASC
                   LIMIT 2000""",
                (since,),
            ).fetchall()
        return [
            {"ts": r[0], "soil": r[1], "temp": r[2], "battery": r[3]} for r in rows
        ]
