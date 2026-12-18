import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
ort.set_default_logger_severity(3)

from ai.features import extract_audio_features


class SnoreDetector:
    def __init__(self, model_path=None, threshold: float = 0.65):
        if model_path is None:
            model_path = Path(__file__).resolve().parent / "snore_model.onnx"
        self.model_path = Path(model_path)
        if not self.model_path.exists():
            raise FileNotFoundError(f"Chưa tìm thấy file mô hình ONNX: {self.model_path}")

        self.threshold = threshold
        self.session = ort.InferenceSession(
            str(self.model_path), providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name
        self.output_names = [o.name for o in self.session.get_outputs()]

    def predict(self, audio: np.ndarray, sr: int = 16000) -> dict:
        t0 = time.perf_counter()
        feat, db_level = extract_audio_features(audio, sr=sr)

        # Lọc ngưỡng yên tĩnh: nếu phòng quá nhỏ tiếng (< 38 dB) thì không cần báo ngáy
        if db_level < 38.0:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "db_level": db_level,
                "is_snore": 0,
                "snore_conf": 0.0,
                "latency_ms": round(latency_ms, 2),
            }

        outputs = self.session.run(self.output_names, {self.input_name: feat.reshape(1, -1)})
        probs = outputs[1][0]  # [p_non_snore, p_snore]
        snore_conf = float(probs[1])
        is_snore = 1 if snore_conf >= self.threshold else 0
        latency_ms = (time.perf_counter() - t0) * 1000.0

        return {
            "db_level": db_level,
            "is_snore": is_snore,
            "snore_conf": round(snore_conf, 3),
            "latency_ms": round(latency_ms, 2),
        }
