import numpy as np
from scipy.signal import butter, sosfiltfilt


def bandpass_filter(signal: np.ndarray, fs: float, lowcut: float, highcut: float, order: int = 4) -> np.ndarray:
    """Lọc thông dải pha không (zero-phase) dùng bộ lọc Butterworth dạng SOS."""
    sig = np.asarray(signal, dtype=np.float64)
    if sig.size < 40:
        return sig
    nyq = 0.5 * fs
    low = max(lowcut / nyq, 1e-4)
    high = min(highcut / nyq, 0.999)
    sos = butter(order, [low, high], btype="bandpass", output="sos")
    return sosfiltfilt(sos, sig - np.mean(sig))


def _dominant_freq_hz(filtered_signal: np.ndarray, fs: float, f_min: float, f_max: float) -> float:
    """Tìm tần số trội trong dải quan tâm bằng FFT có zero-padding để tăng độ phân giải."""
    n = filtered_signal.size
    if n < 16:
        return 0.0
    windowed = filtered_signal * np.hanning(n)
    n_fft = max(4096, 1 << (n - 1).bit_length())
    spectrum = np.abs(np.fft.rfft(windowed, n=n_fft))
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / fs)

    mask = (freqs >= f_min) & (freqs <= f_max)
    if not np.any(mask):
        return 0.0
    sub_spec = spectrum[mask]
    sub_freqs = freqs[mask]
    return float(sub_freqs[np.argmax(sub_spec)])


def extract_vital_rates(phase_signal: np.ndarray, fs: float = 20.0) -> dict:
    """Trích xuất nhịp tim (BPM), nhịp thở (RPM) và biên độ thở RMS từ tín hiệu pha thô radar."""
    sig = np.asarray(phase_signal, dtype=np.float64)
    if sig.size < int(fs * 4):
        return {"heart_rate": 0.0, "breath_rate": 0.0, "breath_amp": 0.0}

    hr_wave = bandpass_filter(sig, fs, lowcut=0.8, highcut=2.5, order=4)
    rr_wave = bandpass_filter(sig, fs, lowcut=0.1, highcut=0.6, order=4)

    hr_hz = _dominant_freq_hz(hr_wave, fs, 0.8, 2.5)
    rr_hz = _dominant_freq_hz(rr_wave, fs, 0.1, 0.6)
    breath_amp = float(np.sqrt(np.mean(rr_wave ** 2)))

    return {
        "heart_rate": round(hr_hz * 60.0, 1),
        "breath_rate": round(rr_hz * 60.0, 1),
        "breath_amp": round(breath_amp, 3),
    }


def detect_apnea(
    breath_amp_series,
    sample_interval_sec: float = 1.0,
    amp_threshold: float = 0.15,
    min_duration_sec: float = 10.0,
) -> dict:
    """Phát hiện sự kiện ngưng thở khi biên độ pha hô hấp phẳng kéo dài >= min_duration_sec."""
    amps = np.asarray(breath_amp_series, dtype=np.float64)
    if amps.size == 0:
        return {"is_apnea_now": False, "apnea_events": 0, "longest_apnea_sec": 0.0}

    min_samples = max(1, int(round(min_duration_sec / sample_interval_sec)))
    events = 0
    longest_run = 0
    current_run = 0

    for val in amps:
        if val < amp_threshold:
            current_run += 1
            if current_run > longest_run:
                longest_run = current_run
        else:
            if current_run >= min_samples:
                events += 1
            current_run = 0

    is_apnea_now = current_run >= min_samples
    if is_apnea_now:
        events += 1

    return {
        "is_apnea_now": bool(is_apnea_now),
        "apnea_events": int(events),
        "longest_apnea_sec": round(longest_run * sample_interval_sec, 1),
    }
