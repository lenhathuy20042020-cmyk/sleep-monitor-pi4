import math
import random
import time


class MockSensorSuite:
    def __init__(self):
        self.t0 = time.time()
        self.apnea_until = 0.0
        self.snore_until = 0.0

    def trigger_apnea(self, seconds: int = 15):
        self.apnea_until = time.time() + seconds

    def trigger_snore(self, seconds: int = 10):
        self.snore_until = time.time() + seconds

    def read_radar(self) -> dict:
        now = time.time()
        elapsed = now - self.t0
        is_apnea = now < self.apnea_until

        hr = round(66.0 + 4.0 * math.sin(elapsed / 20.0) + random.uniform(-1.5, 1.5), 1)
        if is_apnea:
            rr = 0.0
            breath_amp = round(random.uniform(0.02, 0.08), 3)
        else:
            rr = round(15.0 + 1.5 * math.sin(elapsed / 15.0) + random.uniform(-0.5, 0.5), 1)
            breath_amp = round(0.85 + random.uniform(-0.1, 0.1), 3)

        motion = round(random.uniform(0.05, 0.25), 2)
        return {
            "hr": hr,
            "rr": rr,
            "breath_amp": breath_amp,
            "motion": motion,
            "apnea_flag": 1 if is_apnea else 0,
        }

    def read_audio(self) -> dict:
        is_snore = time.time() < self.snore_until
        if is_snore:
            return {
                "db_level": round(random.uniform(54.0, 66.0), 1),
                "is_snore": 1,
                "snore_conf": round(random.uniform(0.82, 0.96), 2),
            }
        return {
            "db_level": round(random.uniform(31.0, 38.0), 1),
            "is_snore": 0,
            "snore_conf": round(random.uniform(0.02, 0.14), 2),
        }

    def read_env(self) -> dict:
        return {
            "temp": round(26.5 + random.uniform(-0.2, 0.2), 1),
            "hum": round(60.0 + random.uniform(-1.0, 1.0), 1),
            "press": round(1011.5 + random.uniform(-0.3, 0.3), 1),
            "voc": round(185000 + random.uniform(-4000, 4000), 0),
        }
