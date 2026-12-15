"""全局配置。所有「可以改但不该写死」的东西都放这里。"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# MQTT
MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TELEMETRY_TOPIC = os.getenv("MQTT_TELEMETRY_TOPIC", "farm/+/telemetry")
MQTT_STATUS_TOPIC = os.getenv("MQTT_STATUS_TOPIC", "farm/+/status")

# HTTP
HTTP_HOST = os.getenv("HTTP_HOST", "127.0.0.1")
HTTP_PORT = int(os.getenv("PORT", "5000"))

# 数据
DB_PATH = os.getenv("DB_PATH", os.path.join(BASE_DIR, "data", "huinong.db"))

# 业务
SOIL_THRESHOLD = float(os.getenv("SOIL_THRESHOLD", "18"))
