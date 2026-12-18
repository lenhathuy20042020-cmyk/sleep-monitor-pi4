from config.settings import (
    AUDIO_CHUNK_SEC,
    AUDIO_DEVICE_INDEX,
    AUDIO_SAMPLE_RATE,
    BME680_I2C_ADDR,
    BME680_TEMP_OFFSET,
    RADAR_BAUD,
    RADAR_PORT,
    SNORE_MODEL_PATH,
    SNORE_THRESHOLD,
)
from sensors.audio_i2s import AudioI2S
from sensors.env_bme680 import EnvBME680
from sensors.radar_ld6002 import RadarLD6002


class HardwareSensorSuite:
    """Gom 3 cảm biến thật với giao diện đồng nhất MockSensorSuite, tự cô lập lỗi từng mạch."""

    def __init__(self):
        self.radar = None
        self.audio = None
        self.env = None

        try:
            self.radar = RadarLD6002(port=RADAR_PORT, baudrate=RADAR_BAUD)
            print(f"[HW OK] Radar HLK-LD6002 san sang tai {RADAR_PORT} @ {RADAR_BAUD}")
        except Exception as exc:
            print(f"[HW WARN] Chua khoi tao duoc Radar HLK-LD6002: {exc}")

        try:
            self.audio = AudioI2S(
                model_path=SNORE_MODEL_PATH,
                sr=AUDIO_SAMPLE_RATE,
                chunk_sec=AUDIO_CHUNK_SEC,
                device=AUDIO_DEVICE_INDEX,
                threshold=SNORE_THRESHOLD,
            )
            print("[HW OK] Audio I2S + SnoreDetector ONNX san sang")
        except Exception as exc:
            print(f"[HW WARN] Chua khoi tao duoc Audio I2S: {exc}")

        try:
            self.env = EnvBME680(i2c_addr=BME680_I2C_ADDR, temp_offset=BME680_TEMP_OFFSET)
            print("[HW OK] Cam bien moi truong BME680 (I2C) san sang")
        except Exception as exc:
            print(f"[HW WARN] Chua khoi tao duoc BME680: {exc}")

    def read_radar(self) -> dict:
        if self.radar:
            return self.radar.read_radar()
        return {"hr": 0.0, "rr": 0.0, "breath_amp": 0.0, "motion": 0.0, "apnea_flag": 0}

    def read_audio(self) -> dict:
        if self.audio:
            return self.audio.read_audio()
        return {"db_level": 0.0, "is_snore": 0, "snore_conf": 0.0}

    def read_env(self) -> dict:
        if self.env:
            return self.env.read_env()
        return {"temp": 0.0, "hum": 0.0, "press": 0.0, "voc": 0.0}

    def close(self):
        for dev in (self.radar, self.audio, self.env):
            if dev:
                dev.close()
