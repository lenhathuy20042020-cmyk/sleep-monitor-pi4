from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MODE = "mock"  # Đổi sang "hardware" khi cắm cảm biến thật trên Raspberry Pi
DB_PATH = BASE_DIR / "data" / "sleep_monitor.db"

WEB_HOST = "0.0.0.0"
WEB_PORT = 5050  # Tách biệt với cổng 8081 của hệ thống AGV

# Cấu hình phần cứng chuẩn bị sẵn cho Raspberry Pi 4 (Ubuntu 22.04)
RADAR_PORT = "/dev/ttyAMA0"
RADAR_BAUD = 1382400
