"""MQTT 桥接：后端和「设备世界」之间唯一的一扇门。

职责只有三件：
1. 订阅 farm/+/telemetry 和 farm/+/status；
2. 把收到的 JSON 交给 Store；
3. 把下行指令发布到 farm/<device>/cmd。

它不关心数据怎么展示，也不关心 SQLite 怎么建表——这样换传输方式时只改这一个文件。
"""

import json
import logging
import os

import paho.mqtt.client as mqtt

import config

log = logging.getLogger("mqtt")


class MqttBridge:
    def __init__(self, store, on_snapshot):
        self.store = store
        self.on_snapshot = on_snapshot
        self.client: mqtt.Client | None = None
        self.connected = False

    # ---------- 生命周期 ----------

    def start(self) -> None:
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"huinong-flask-{os.getpid()}",
            clean_session=True,
        )
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect
        # Broker 暂时没起来时，paho 会按 1~10 秒退避一直重连，后端不会崩
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)
        self.client.connect_async(config.MQTT_HOST, config.MQTT_PORT, keepalive=30)
        self.client.loop_start()
        log.info("MQTT 桥接启动 -> %s:%s", config.MQTT_HOST, config.MQTT_PORT)

    def stop(self) -> None:
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()

    # ---------- 回调 ----------

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            self.connected = True
            client.subscribe(config.MQTT_TELEMETRY_TOPIC, qos=0)
            client.subscribe(config.MQTT_STATUS_TOPIC, qos=1)
            log.info("已连接 Broker，订阅 %s / %s", config.MQTT_TELEMETRY_TOPIC, config.MQTT_STATUS_TOPIC)
        else:
            self.connected = False
            log.warning("连接 Broker 失败：%s", reason_code)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected = False
        log.warning("与 Broker 断开：%s（会自动重连）", reason_code)

    def _on_message(self, client, userdata, msg):
        parts = msg.topic.split("/")
        if len(parts) != 3:
            return
        _, device, kind = parts

        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            log.warning("收到非法 JSON（%s）：%s", msg.topic, exc)
            return

        if kind == "status":
            self.store.set_status(device, bool(payload.get("online")))
            log.info("设备 %s 状态：%s", device, "在线" if payload.get("online") else "离线")
            return

        if kind != "telemetry":
            return

        payload.setdefault("device", device)
        try:
            snapshot = self.store.ingest(payload)
        except Exception:
            log.exception("处理遥测失败：%s", msg.topic)
            return

        self.on_snapshot(snapshot)

    # ---------- 下行 ----------

    def publish_command(self, device: str, command: dict) -> bool:
        if not self.client or not self.connected:
            return False
        info = self.client.publish(
            f"farm/{device}/cmd",
            json.dumps(command, ensure_ascii=False),
            qos=1,
        )
        return info.rc == mqtt.MQTT_ERR_SUCCESS
