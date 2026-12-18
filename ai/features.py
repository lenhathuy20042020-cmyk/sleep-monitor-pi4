import numpy as np
from scipy.fftpack import dct
from scipy.signal import stft


def _hz_to_mel(hz: np.ndarray) -> np.ndarray:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def _mel_to_hz(mel: np.ndarray) -> np.ndarray:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def _mel_filterbank(sr: int, n_fft: int, n_mels: int = 26, fmin: float = 50.0, fmax: float = 4000.0) -> np.ndarray:
    mel_pts = np.linspace(_hz_to_mel(fmin), _hz_to_mel(fmax), n_mels + 2)
    hz_pts = _mel_to_hz(mel_pts)
    bins = np.floor((n_fft + 1) * hz_pts / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float64)

    for m in range(1, n_mels + 1):
        f_left, f_center, f_right = bins[m - 1], bins[m], bins[m + 1]
        if f_center > f_left:
            fb[m - 1, f_left:f_center] = (np.arange(f_left, f_center) - f_left) / (f_center - f_left)
        if f_right > f_center:
            fb[m - 1, f_center:f_right] = (f_right - np.arange(f_center, f_right)) / (f_right - f_center)
    return fb


def extract_audio_features(audio: np.ndarray, sr: int = 16000, n_mfcc: int = 13):
    """Trả về (vector 30 đặc trưng float32, mức âm lượng dB ước lượng)."""
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if x.size < sr:
        x = np.pad(x, (0, sr - x.size))
    x = x - np.mean(x)

    rms = float(np.sqrt(np.mean(x ** 2) + 1e-12))
    db_level = float(np.clip(20.0 * np.log10(rms + 1e-9) + 94.0, 25.0, 100.0))
    zcr = float(np.mean(np.abs(np.diff(np.signbit(x)))))

    x_norm = x / (np.max(np.abs(x)) + 1e-9)

    n_fft = 512
    freqs, _, Zxx = stft(x_norm, fs=sr, nperseg=n_fft, noverlap=256)
    mag = np.abs(Zxx) + 1e-10
    power = mag ** 2

    # Tiếng ngáy tập trung mạnh ở dải tần thấp 80-500 Hz
    low_mask = (freqs >= 80.0) & (freqs <= 500.0)
    low_ratio = float(np.sum(power[low_mask, :]) / (np.sum(power) + 1e-10))
    centroid = float(np.sum(freqs[:, None] * mag) / (np.sum(mag) + 1e-10)) / (sr / 2.0)

    fb = _mel_filterbank(sr, n_fft, n_mels=26, fmin=50.0, fmax=4000.0)
    mel_spec = np.dot(fb, power)
    log_mel = np.log(mel_spec + 1e-10)
    mfccs = dct(log_mel, type=2, axis=0, norm="ortho")[:n_mfcc, :]

    feat = np.concatenate([
        np.mean(mfccs, axis=1),
        np.std(mfccs, axis=1),
        [rms, zcr, low_ratio, centroid],
    ]).astype(np.float32)

    return feat, round(db_level, 1)
