import sys
from pathlib import Path

import librosa
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from ai.features import extract_audio_features

SR = 16000
DATASET_DIR = ROOT_DIR / "data" / "audio_dataset"
MODEL_OUT = ROOT_DIR / "ai" / "snore_model.onnx"


def load_real_dataset():
    snore_files = sorted((DATASET_DIR / "snore").glob("*.wav")) if (DATASET_DIR / "snore").exists() else []
    non_snore_files = sorted((DATASET_DIR / "non_snore").glob("*.wav")) if (DATASET_DIR / "non_snore").exists() else []

    if len(snore_files) < 10 or len(non_snore_files) < 10:
        return None, None

    print(f"[DATA] Dang doc du lieu .wav that: {len(snore_files)} snore, {len(non_snore_files)} non-snore")
    X, y = [], []
    for label, files in [(1, snore_files), (0, non_snore_files)]:
        for fp in files:
            wav, _ = librosa.load(fp, sr=SR, mono=True, duration=2.0)
            feat, _ = extract_audio_features(wav, sr=SR)
            X.append(feat)
            y.append(label)
    return np.vstack(X).astype(np.float32), np.array(y, dtype=np.int64)


def generate_synthetic_dataset(n_per_class: int = 300):
    print(f"[DATA] Chua co .wav that trong {DATASET_DIR} -> sinh {n_per_class * 2} mau mo phong de test pipeline.")
    rng = np.random.default_rng(42)
    t = np.linspace(0.0, 1.5, int(SR * 1.5), endpoint=False)
    X, y = [], []

    # Lớp 1: Tiếng ngáy (hài bậc thấp 90-220 Hz, biến điệu nhịp hít vào 0.7-1.6 Hz, có nhiễu nền)
    for _ in range(n_per_class):
        f0 = rng.uniform(90.0, 210.0)
        mod = 0.5 * (1.0 + np.sin(2 * np.pi * rng.uniform(0.6, 1.5) * t + rng.uniform(0, 6.28)))
        env = np.clip(mod, 0.0, 1.0) ** 2
        sig = (
            1.0 * np.sin(2 * np.pi * f0 * t)
            + rng.uniform(0.3, 0.7) * np.sin(2 * np.pi * 2 * f0 * t)
            + rng.uniform(0.1, 0.4) * np.sin(2 * np.pi * 3 * f0 * t)
        )
        amp = rng.uniform(0.05, 0.35)
        wav = amp * env * sig + rng.uniform(0.002, 0.015) * rng.normal(size=t.size)
        feat, _ = extract_audio_features(wav, sr=SR)
        X.append(feat)
        y.append(1)

    # Lớp 0: Không phải ngáy (phòng yên tĩnh, tiếng quạt đều, tiếng nói/va chạm dải tần cao)
    for i in range(n_per_class):
        kind = i % 3
        if kind == 0:  # Phòng yên tĩnh
            wav = rng.uniform(0.001, 0.008) * rng.normal(size=t.size)
        elif kind == 1:  # Tiếng quạt / máy lạnh (nhiễu rộng + 50/100Hz nhẹ)
            wav = (
                rng.uniform(0.01, 0.04) * rng.normal(size=t.size)
                + 0.005 * np.sin(2 * np.pi * 50.0 * t)
            )
        else:  # Tiếng nói / tiếng động tần số trung-cao (500-2200 Hz)
            f_mid = rng.uniform(500.0, 2000.0)
            burst = np.exp(-((t - rng.uniform(0.2, 1.2)) ** 2) / rng.uniform(0.01, 0.05))
            wav = rng.uniform(0.04, 0.25) * burst * np.sin(2 * np.pi * f_mid * t) + 0.005 * rng.normal(size=t.size)
        feat, _ = extract_audio_features(wav, sr=SR)
        X.append(feat)
        y.append(0)

    return np.vstack(X).astype(np.float32), np.array(y, dtype=np.int64)


def main():
    X, y = load_real_dataset()
    if X is None:
        X, y = generate_synthetic_dataset(n_per_class=300)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("mlp", MLPClassifier(
            hidden_layer_sizes=(32, 16),
            activation="relu",
            max_iter=300,
            early_stopping=True,
            random_state=42,
        )),
    ])
    pipe.fit(X_train, y_train)

    y_pred = pipe.predict(X_test)
    print("\n=== DANH GIA MO HINH (TEST SET) ===")
    print(classification_report(y_test, y_pred, target_names=["Non-Snore", "Snore"]))
    print("Confusion Matrix:")
    print(confusion_matrix(y_test, y_pred))

    # Xuất toàn bộ Pipeline (StandardScaler + MLP) thành 1 file .onnx gọn nhẹ
    initial_type = [("audio_features", FloatTensorType([None, X.shape[1]]))]
    options = {id(pipe): {"zipmap": False}}
    onnx_model = convert_sklearn(pipe, initial_types=initial_type, options=options, target_opset=15)

    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEL_OUT, "wb") as f:
        f.write(onnx_model.SerializeToString())

    size_kb = MODEL_OUT.stat().st_size / 1024.0
    print(f"\n[OK] Da xuat mo hinh ONNX tai: {MODEL_OUT} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
