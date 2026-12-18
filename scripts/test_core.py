import sqlite3
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import DB_PATH
from core.dsp import detect_apnea, extract_vital_rates
from core.scoring import calculate_sleep_score


def test_dsp():
    fs = 20.0
    t = np.arange(0, 30.0, 1.0 / fs)
    rng = np.random.default_rng(42)

    # Giả lập pha thô radar: nhịp tim 68 BPM (1.133 Hz) + nhịp thở 15 RPM (0.25 Hz) + nhiễu nền
    raw_phase = (
        0.25 * np.sin(2 * np.pi * (68.0 / 60.0) * t)
        + 1.00 * np.sin(2 * np.pi * (15.0 / 60.0) * t)
        + 0.15 * rng.normal(size=t.size)
    )
    res = extract_vital_rates(raw_phase, fs=fs)
    print("=== KIEM THU DSP (Muc tieu: 68.0 BPM | 15.0 RPM) ===")
    print(f"Ket qua tach song: HR = {res['heart_rate']} BPM | RR = {res['breath_rate']} RPM | Breath Amp = {res['breath_amp']}")

    # Giả lập chuỗi biên độ thở 30 giây, trong đó 12 giây cuối phẳng (< 0.15)
    amp_series = [0.75] * 18 + [0.04] * 12
    apnea_res = detect_apnea(amp_series, sample_interval_sec=1.0, amp_threshold=0.15, min_duration_sec=10.0)
    print(f"Phat hien ngung tho: {apnea_res}\n")


def test_scoring():
    print("=== KIEM THU CHAM DIEM GIAC NGU (SLEEP SCORE) ===")
    if not DB_PATH.exists():
        print("Chua co file DB, bo qua phan doc SQLite.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    session = conn.execute("SELECT id, started_at FROM sleep_sessions ORDER BY id DESC LIMIT 1").fetchone()
    if not session:
        print("DB chua co phien ngu nao.")
        return

    sid = session["id"]
    vitals = [dict(r) for r in conn.execute("SELECT * FROM vital_signs WHERE session_id = ?", (sid,)).fetchall()]
    audios = [dict(r) for r in conn.execute("SELECT * FROM audio_events WHERE session_id = ?", (sid,)).fetchall()]
    envs = [dict(r) for r in conn.execute("SELECT * FROM environment WHERE session_id = ?", (sid,)).fetchall()]
    conn.close()

    report = calculate_sleep_score(vitals, audios, envs)
    print(f"Phien #{sid} ({session['started_at']}) -> Diem: {report['total_score']}/100 ({report['grade']})")
    print(f"Chi tiet diem: {report['breakdown']}")
    print(f"Chi so trung binh: {report['metrics']}")
    for rec in report["recommendations"]:
        print(f"  - {rec}")


if __name__ == "__main__":
    test_dsp()
    test_scoring()
