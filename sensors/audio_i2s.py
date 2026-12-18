import threading
import time

import numpy as np

from ai.snore_detector import SnoreDetector


class AudioI2S:
    """Driver thu âm I2S (ICS-43434 / INMP441), chạy suy luận tiếng ngáy ONNX và phát âm báo MAX98357A."""

    def __init__(self, model_path, sr: int = 16000, chunk_sec: float = 1.5, device=None, threshold: float = 0.65):
        import sounddevice as sd

        self.sd = sd
        self.sr = sr
        self.chunk_samples = int(sr * chunk_sec)
        self.device = device
        self.detector = SnoreDetector(model_path=model_path, threshold=threshold)

        self._lock = threading.Lock()
        self._running = True
        self._latest = {"db_level": 35.0, "is_snore": 0, "snore_conf": 0.0}

        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    def _capture_loop(self):
        while self._running:
            try:
                audio = self.sd.rec(
                    self.chunk_samples,
                    samplerate=self.sr,
                    channels=1,
                    dtype="float32",
                    device=self.device,
                )
                self.sd.wait()
                res = self.detector.predict(audio.squeeze(), sr=self.sr)
                with self._lock:
                    self._latest = {
                        "db_level": res["db_level"],
                        "is_snore": res["is_snore"],
                        "snore_conf": res["snore_conf"],
                    }
            except Exception as exc:
                print(f"[AUDIO WARN] Loi thu am I2S: {exc}")
                time.sleep(1.0)

    def read_audio(self) -> dict:
        with self._lock:
            return dict(self._latest)

    def play_alert_tone(self, freq_hz: float = 660.0, duration_sec: float = 0.4, volume: float = 0.25):
        """Phát tiếng bíp cảnh báo nhẹ qua mạch khuếch đại loa I2S MAX98357A."""
        try:
            t = np.linspace(0.0, duration_sec, int(self.sr * duration_sec), endpoint=False)
            tone = (volume * np.sin(2.0 * np.pi * freq_hz * t)).astype(np.float32)
            self.sd.play(tone, samplerate=self.sr, device=self.device)
        except Exception as exc:
            print(f"[AUDIO WARN] Khong phat duoc am thanh: {exc}")

    def close(self):
        self._running = False
