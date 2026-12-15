"""Flask 后端入口：REST + SSE + MQTT 桥接。

启动方式（必须这样启动，不要用 flask run，否则 MQTT 桥接不会启动）：
    cd backend
    python app.py
"""

import json
import logging
import queue
import threading
import time
import uuid
from datetime import datetime

from flask import Flask, Response, jsonify, request

import config
from mqtt_bridge import MqttBridge
from store import Store

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

app = Flask(__name__)
app.json.ensure_ascii = False  # 返回的 JSON 里中文不转义，方便调试

store = Store(config.DB_PATH, threshold=config.SOIL_THRESHOLD)

# 每个打开 /api/stream 的浏览器，对应一个队列
_subscribers: set[queue.Queue] = set()
_subscribers_lock = threading.Lock()

STARTED_AT = time.time()


def broadcast(snapshot: dict) -> None:
    """把一条快照推给所有 SSE 连接。

    MQTT 线程调用这里，所以只做「塞队列」这种极快的操作，
    绝不能在锁里做网络 IO，否则一个慢客户端会拖住所有客户端。
    """
    data = json.dumps(snapshot, ensure_ascii=False)
    with _subscribers_lock:
        for q in list(_subscribers):
            try:
                q.put_nowait(data)
            except queue.Full:
                # 消费太慢的客户端直接丢这一条，不能让它把内存撑爆
                pass


bridge = MqttBridge(store, broadcast)


# ----------------------------- 接口 -----------------------------


@app.get("/api/health")
def health():
    return jsonify(
        {
            "ok": True,
            "mqtt_connected": bridge.connected,
            "sse_clients": len(_subscribers),
            "uptime_s": round(time.time() - STARTED_AT, 1),
        }
    )


@app.get("/api/latest")
def latest():
    return jsonify({"ok": True, "data": store.latest()})


@app.get("/api/history")
def history():
    try:
        minutes = int(request.args.get("minutes", 10))
    except ValueError:
        minutes = 10
    minutes = min(max(minutes, 1), 24 * 60)
    return jsonify({"ok": True, "data": store.history(minutes)})


@app.get("/api/stream")
def stream():
    q: queue.Queue = queue.Queue(maxsize=200)
    with _subscribers_lock:
        _subscribers.add(q)

    def generate():
        try:
            # 告诉浏览器断线后 2 秒重连
            yield "retry: 2000\n\n"
            # 新连接先把最新一条补上，页面不用等下一秒
            current = store.latest()
            if current:
                yield f"data: {json.dumps(current, ensure_ascii=False)}\n\n"
            while True:
                try:
                    item = q.get(timeout=15)
                    yield f"data: {item}\n\n"
                except queue.Empty:
                    # 15 秒没数据就发个注释，防止代理/浏览器把连接判死
                    yield ": keep-alive\n\n"
        finally:
            with _subscribers_lock:
                _subscribers.discard(q)

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


ALLOWED_ACTIONS = {"irrigate", "spray", "fertilize", "return_home", "stop"}


@app.post("/api/commands")
def commands():
    body = request.get_json(silent=True) or {}
    action = body.get("action")
    device = body.get("device") or "rover_01"

    if action not in ALLOWED_ACTIONS:
        return jsonify({"ok": False, "error": f"不支持的指令：{action}"}), 400

    command = {
        "id": uuid.uuid4().hex[:8],
        "action": action,
        "params": body.get("params") or {},
        "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
    }

    if not bridge.publish_command(device, command):
        return (
            jsonify({"ok": False, "error": "MQTT 未连接，指令没有发出去"}),
            503,
        )

    return jsonify({"ok": True, "command": command})


# ----------------------------- 启动 -----------------------------

if __name__ == "__main__":
    bridge.start()
    print(f"后端启动：http://{config.HTTP_HOST}:{config.HTTP_PORT}")
    print(f"数据库：{config.DB_PATH}")
    app.run(
        host=config.HTTP_HOST,
        port=config.HTTP_PORT,
        threaded=True,
        use_reloader=False,  # 自动重载会开两个进程，MQTT 会重复连接
    )
