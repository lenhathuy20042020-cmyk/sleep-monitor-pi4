import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Mặc định "mock" trên laptop; đổi sang "hardware" trên Raspberry Pi 4
MODE = os.getenv("SLEEP_MODE", "mock").lower()
DB_PATH = BASE_DIR / "data" / "sleep_monitor.db"

WEB_HOST = "0.0.0.0"
WEB_PORT = 5050  # Tách biệt với cổng 8081 của hệ thống AGV

# 1. Radar HLK-LD6002 (UART PL011)
RADAR_PORT = "/dev/ttyAMA0"
RADAR_BAUD = 1382400

# 2. Âm thanh I2S (ICS-43434 / INMP441 + MAX98357A)
AUDIO_SAMPLE_RATE = 16000
AUDIO_CHUNK_SEC = 1.5
AUDIO_DEVICE_INDEX = None  # Để None tự chọn card mặc định, hoặc ghi chỉ số thiết bị I2S trên Pi
SNORE_MODEL_PATH = BASE_DIR / "ai" / "snore_model.onnx"
SNORE_THRESHOLD = 0.65

# 3. Môi trường BME680 (I2C)
BME680_I2C_ADDR = 0x77      # Tự động thử dự phòng 0x76 nếu không thấy 0x77
BME680_TEMP_OFFSET = -2.0   # Bù nhiệt tỏa từ bo mạch Raspberry Pi (hiệu chuẩn lại bằng nhiệt ẩm kế)
