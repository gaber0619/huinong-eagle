"""地面车模拟器：在没有真机的情况下，扮演 K230 + STM32H7 的角色。

它做两件真机也会做的事：
1. 每秒 publish 一条遥测到 farm/rover_01/telemetry；
2. subscribe farm/rover_01/cmd，收到灌溉指令就让湿度真的涨上去。

这样你在页面上点「灌溉」，能看到曲线变化——整条下行链路就验证通了。
以后接真机，把这个文件删掉，换成 K230 上的上报代码即可。
"""

import json
import os
import random
import signal
import sys
import time
from datetime import datetime

import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
DEVICE = os.getenv("DEVICE_ID", "rover_01")

TELEMETRY_TOPIC = f"farm/{DEVICE}/telemetry"
STATUS_TOPIC = f"farm/{DEVICE}/status"
CMD_TOPIC = f"farm/{DEVICE}/cmd"

# ------------------------- 设备内部状态 -------------------------

state = {
    "moisture": 20.4,
    "air_temp": 26.0,
    "air_humidity": 61.0,
    "light": 580.0,
    "battery": 92.0,
    "path_progress": 0.0,
    "mode": "patrol",
    "irrigating": 0,
    "spraying": 0,
    "last_command": None,
    "latitude": 39.9042,
    "longitude": 116.4074,
}

# 两类病害，置信度会缓慢波动
diseases = [
    {"class": "leaf_spot", "label": "叶斑病", "confidence": 0.92, "bbox": [120, 80, 200, 160]},
    {"class": "rust", "label": "锈病", "confidence": 0.67, "bbox": [300, 150, 380, 230]},
]


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def clamp(value, low, high):
    return max(low, min(high, value))


def build_prediction() -> dict:
    """模拟 STM32H7 上 CNN-LSTM-Attention 的输出：未来 9 小时，每小时一个点。"""
    # 正常在缓慢变干；灌溉中则短暂回升
    slope = 0.18 if state["irrigating"] > 0 else -0.32
    values = []
    for i in range(9):
        noise = random.uniform(-0.08, 0.08)
        values.append(round(clamp(state["moisture"] + slope * (i + 1) + noise, 5, 40), 1))
    return {
        "horizon_h": 9,
        "model": "CNN-LSTM-Attention",
        "mae": round(random.uniform(1.0, 1.4), 2),
        "values": values,
    }


def tick() -> None:
    """推进一秒的物理世界。"""
    # 灌溉中：湿度回升；否则缓慢变干
    if state["irrigating"] > 0:
        state["moisture"] += 0.28
        state["irrigating"] -= 1
        if state["irrigating"] == 0:
            state["mode"] = "patrol"
    else:
        state["moisture"] -= 0.035 + random.uniform(-0.01, 0.01)
    state["moisture"] = clamp(state["moisture"], 8.0, 35.0)

    # 环境参数随机游走
    state["air_temp"] = clamp(state["air_temp"] + random.uniform(-0.08, 0.08), 15, 38)
    state["air_humidity"] = clamp(state["air_humidity"] + random.uniform(-0.2, 0.2), 30, 95)
    state["light"] = clamp(state["light"] + random.uniform(-6, 6), 0, 1200)

    # 电量缓慢下降
    state["battery"] = clamp(state["battery"] - 0.012, 5, 100)

    # 路径进度循环
    if state["mode"] == "patrol":
        state["path_progress"] = (state["path_progress"] + 0.0015) % 1.0

    # GPS 轻微漂移
    state["latitude"] += random.uniform(-0.000002, 0.000002)
    state["longitude"] += random.uniform(-0.000002, 0.000002)

    # 病害置信度缓慢波动；喷药后下降
    for d in diseases:
        if state["spraying"] > 0:
            d["confidence"] = max(0.05, d["confidence"] - 0.02)
        else:
            d["confidence"] = clamp(d["confidence"] + random.uniform(-0.005, 0.005), 0.05, 0.99)
    if state["spraying"] > 0:
        state["spraying"] -= 1


def build_payload() -> dict:
    return {
        "device": DEVICE,
        "ts": now_iso(),
        "field": {"id": "A12", "crop": "冬小麦", "area_mu": 4.2},
        "gps": {"lat": round(state["latitude"], 6), "lon": round(state["longitude"], 6)},
        "env": {
            "air_temp": round(state["air_temp"], 1),
            "air_humidity": round(state["air_humidity"], 1),
            "light": round(state["light"]),
        },
        "soil": {"moisture": round(state["moisture"], 1), "sensor_id": "soil_A12_03"},
        "prediction": build_prediction(),
        "disease": [dict(d) for d in diseases],
        "rover": {
            "battery": round(state["battery"], 1),
            "mode": state["mode"],
            "path_progress": round(state["path_progress"], 3),
            "speed_mps": 0.35,
            "last_command": state["last_command"],
        },
    }


# ------------------------- MQTT 回调 -------------------------


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code != 0:
        print(f"[sim] 连接 Broker 失败：{reason_code}", flush=True)
        return
    print(f"[sim] 已连接 Broker {MQTT_HOST}:{MQTT_PORT}", flush=True)
    client.subscribe(CMD_TOPIC, qos=1)
    # retained=True：后端/新客户端一连上就能看到「在线」
    client.publish(
        STATUS_TOPIC,
        json.dumps({"device": DEVICE, "online": True, "ts": now_iso()}, ensure_ascii=False),
        qos=1,
        retain=True,
    )


def on_message(client, userdata, msg):
    try:
        cmd = json.loads(msg.payload.decode("utf-8"))
    except json.JSONDecodeError:
        return

    action = cmd.get("action")
    print(f"[sim] 收到指令：{action} {cmd.get('params') or {}}", flush=True)
    state["last_command"] = {"id": cmd.get("id"), "action": action, "ts": cmd.get("ts")}

    if action == "irrigate":
        water_mm = (cmd.get("params") or {}).get("water_mm", 12)
        state["moisture"] = clamp(state["moisture"] + water_mm * 0.45, 8, 35)
        state["irrigating"] = 20
        state["mode"] = "irrigating"
    elif action == "spray":
        state["spraying"] = 10
        state["mode"] = "spraying"
    elif action == "stop":
        state["mode"] = "idle"
    elif action == "return_home":
        state["mode"] = "returning"


def main() -> None:
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"sim-{DEVICE}",
        clean_session=True,
    )
    client.on_connect = on_connect
    client.on_message = on_message

    # 遗嘱：设备异常断电时，Broker 替它发「离线」
    client.will_set(
        STATUS_TOPIC,
        json.dumps({"device": DEVICE, "online": False, "ts": now_iso()}, ensure_ascii=False),
        qos=1,
        retain=True,
    )

    client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=30)
    client.loop_start()

    def shutdown(*_):
        print("\n[sim] 正在退出，发布离线状态…", flush=True)
        try:
            client.publish(
                STATUS_TOPIC,
                json.dumps({"device": DEVICE, "online": False, "ts": now_iso()}, ensure_ascii=False),
                qos=1,
                retain=True,
            )
            time.sleep(0.2)
            client.loop_stop()
            client.disconnect()
        finally:
            sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    print(f"[sim] 开始上报：{TELEMETRY_TOPIC}（Ctrl+C 退出）", flush=True)
    tick_count = 0
    while True:
        tick()
        payload = build_payload()
        client.publish(TELEMETRY_TOPIC, json.dumps(payload, ensure_ascii=False), qos=0)
        tick_count += 1
        if tick_count % 10 == 0:
            print(
                f"[sim] 湿度 {payload['soil']['moisture']}% | "
                f"温度 {payload['env']['air_temp']}°C | "
                f"电量 {payload['rover']['battery']}% | 模式 {payload['rover']['mode']}",
                flush=True,
            )
        time.sleep(1)


if __name__ == "__main__":
    main()
