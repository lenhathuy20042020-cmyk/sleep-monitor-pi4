import struct
import threading
import time
from collections import deque

import numpy as np

from core.dsp import detect_apnea

SOF = 0x01
TYPE_PHASE = 0x0A13       # (total_phase, breath_phase, heart_phase) - 3x float32 LE
TYPE_BREATH_RATE = 0x0A14 # breath_rate (rpm) - float32 LE
TYPE_HEART_RATE = 0x0A15  # heart_rate (bpm) - float32 LE
TYPE_DISTANCE = 0x0A16    # (flag, distance_m)


def tf_checksum(data: bytes) -> int:
    """Checksum chuẩn TinyFrame: đảo bit phép XOR toàn bộ byte."""
    acc = 0
    for b in data:
        acc ^= b
    return (~acc) & 0xFF


def build_tinyframe(msg_type: int, payload: bytes, frame_id: int = 1) -> bytes:
    """Đóng gói bản tin TinyFrame (dùng để gửi lệnh hoặc kiểm thử parser)."""
    header = struct.pack(">BHHH", SOF, frame_id, len(payload), msg_type)
    head_ck = tf_checksum(header)
    if not payload:
        return header + bytes([head_ck])
    data_ck = tf_checksum(payload)
    return header + bytes([head_ck]) + payload + bytes([data_ck])


class TinyFrameParser:
    """Bộ tách luồng byte UART liên tục thành các khung TinyFrame hợp lệ."""

    def __init__(self):
        self._buf = bytearray()

    def feed(self, chunk: bytes) -> list:
        self._buf.extend(chunk)
        frames = []
        while len(self._buf) >= 8:
            sof_idx = self._buf.find(SOF)
            if sof_idx == -1:
                self._buf.clear()
                break
            if sof_idx > 0:
                del self._buf[:sof_idx]
            if len(self._buf) < 8:
                break

            header = bytes(self._buf[:7])
            head_ck = self._buf[7]
            if tf_checksum(header) != head_ck:
                del self._buf[0]
                continue

            _, _frame_id, length, msg_type = struct.unpack(">BHHH", header)
            if length > 256:
                del self._buf[0]
                continue

            if length == 0:
                del self._buf[:8]
                frames.append((msg_type, b""))
                continue

            total_len = 8 + length + 1
            if len(self._buf) < total_len:
                break

            payload = bytes(self._buf[8:8 + length])
            data_ck = self._buf[8 + length]
            if tf_checksum(payload) != data_ck:
                del self._buf[0]
                continue

            del self._buf[:total_len]
            frames.append((msg_type, payload))
        return frames


class RadarLD6002:
    """Driver đọc HLK-LD6002 qua UART trên Raspberry Pi 4 (đa luồng, không chặn vòng lặp chính)."""

    def __init__(self, port: str = "/dev/ttyAMA0", baudrate: int = 1382400):
        import serial  # Chỉ nạp khi chạy chế độ hardware trên Pi

        self.port = port
        self.baudrate = baudrate
        self.ser = serial.Serial(port, baudrate=baudrate, timeout=0.2)
        self.parser = TinyFrameParser()

        self._lock = threading.Lock()
        self._running = True
        self._breath_phase_win = deque(maxlen=40)
        self._breath_amp_hist = deque(maxlen=30)
        self._last_amp_push = time.time()

        self._state = {
            "hr": 0.0,
            "rr": 0.0,
            "breath_amp": 0.0,
            "motion": 0.0,
            "apnea_flag": 0,
        }

        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()

    def _handle_frame(self, msg_type: int, payload: bytes):
        with self._lock:
            if msg_type == TYPE_HEART_RATE and len(payload) >= 4:
                hr = struct.unpack("<f", payload[:4])[0]
                if 30.0 <= hr <= 180.0:
                    self._state["hr"] = round(float(hr), 1)

            elif msg_type == TYPE_BREATH_RATE and len(payload) >= 4:
                rr = struct.unpack("<f", payload[:4])[0]
                if 0.0 <= rr <= 45.0:
                    self._state["rr"] = round(float(rr), 1)

            elif msg_type == TYPE_PHASE and len(payload) >= 12:
                total_p, breath_p, _heart_p = struct.unpack("<fff", payload[:12])
                self._breath_phase_win.append(float(breath_p))

                if len(self._breath_phase_win) >= 10:
                    arr = np.asarray(self._breath_phase_win, dtype=np.float64)
                    amp = float(np.std(arr))
                    motion = float(np.clip(abs(total_p) / 10.0, 0.0, 1.0))
                    self._state["breath_amp"] = round(amp, 3)
                    self._state["motion"] = round(motion, 2)

                    now = time.time()
                    if now - self._last_amp_push >= 1.0:
                        self._last_amp_push = now
                        self._breath_amp_hist.append(amp)
                        apnea_res = detect_apnea(
                            list(self._breath_amp_hist),
                            sample_interval_sec=1.0,
                            amp_threshold=0.15,
                            min_duration_sec=10.0,
                        )
                        self._state["apnea_flag"] = 1 if apnea_res["is_apnea_now"] else 0

    def _read_loop(self):
        while self._running:
            try:
                chunk = self.ser.read(256)
                if not chunk:
                    continue
                for msg_type, payload in self.parser.feed(chunk):
                    self._handle_frame(msg_type, payload)
            except Exception as exc:
                print(f"[RADAR WARN] Loi doc UART: {exc}")
                time.sleep(0.5)

    def read_radar(self) -> dict:
        with self._lock:
            return dict(self._state)

    def close(self):
        self._running = False
        if self.ser and self.ser.is_open:
            self.ser.close()
