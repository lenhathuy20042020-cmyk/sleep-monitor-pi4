import sqlite3
from datetime import datetime
from pathlib import Path


class SleepDatabase:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self):
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS sleep_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    mode TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS vital_signs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    ts TEXT NOT NULL,
                    heart_rate REAL,
                    breath_rate REAL,
                    breath_amp REAL,
                    motion REAL,
                    apnea_flag INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS audio_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    ts TEXT NOT NULL,
                    db_level REAL,
                    is_snore INTEGER DEFAULT 0,
                    snore_conf REAL
                );
                CREATE TABLE IF NOT EXISTS environment (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    ts TEXT NOT NULL,
                    temperature REAL,
                    humidity REAL,
                    pressure REAL,
                    voc_ohms REAL
                );
                CREATE TABLE IF NOT EXISTS ext_sensors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    ts TEXT NOT NULL,
                    sensor_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
            """)

    def start_session(self, mode: str) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO sleep_sessions (started_at, mode) VALUES (?, ?)",
                (now, mode),
            )
            return cur.lastrowid

    def insert_vital(self, session_id: int, d: dict):
        now = datetime.now().strftime("%H:%M:%S")
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO vital_signs
                   (session_id, ts, heart_rate, breath_rate, breath_amp, motion, apnea_flag)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (session_id, now, d["hr"], d["rr"], d["breath_amp"], d["motion"], d["apnea_flag"]),
            )

    def insert_audio(self, session_id: int, d: dict):
        now = datetime.now().strftime("%H:%M:%S")
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO audio_events
                   (session_id, ts, db_level, is_snore, snore_conf)
                   VALUES (?, ?, ?, ?, ?)""",
                (session_id, now, d["db_level"], d["is_snore"], d["snore_conf"]),
            )

    def insert_env(self, session_id: int, d: dict):
        now = datetime.now().strftime("%H:%M:%S")
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO environment
                   (session_id, ts, temperature, humidity, pressure, voc_ohms)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (session_id, now, d["temp"], d["hum"], d["press"], d["voc"]),
            )

    def get_live_snapshot(self, session_id: int, history_limit: int = 60) -> dict:
        with self._connect() as conn:
            vitals = conn.execute(
                """SELECT ts, heart_rate, breath_rate, breath_amp, motion, apnea_flag
                   FROM vital_signs WHERE session_id = ?
                   ORDER BY id DESC LIMIT ?""",
                (session_id, history_limit),
            ).fetchall()
            audio = conn.execute(
                """SELECT ts, db_level, is_snore, snore_conf
                   FROM audio_events WHERE session_id = ?
                   ORDER BY id DESC LIMIT 1""",
                (session_id,),
            ).fetchone()
            env = conn.execute(
                """SELECT ts, temperature, humidity, pressure, voc_ohms
                   FROM environment WHERE session_id = ?
                   ORDER BY id DESC LIMIT 1""",
                (session_id,),
            ).fetchone()

        history = [dict(r) for r in reversed(vitals)]
        return {
            "latest_vital": history[-1] if history else None,
            "latest_audio": dict(audio) if audio else None,
            "latest_env": dict(env) if env else None,
            "history": history,
        }

    def list_sessions(self) -> list:
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT s.id, s.started_at, s.mode, COUNT(v.id) AS sample_count
                   FROM sleep_sessions s
                   LEFT JOIN vital_signs v ON v.session_id = s.id
                   GROUP BY s.id
                   ORDER BY s.id DESC"""
            ).fetchall()
        return [dict(r) for r in rows]

    def get_session_data(self, session_id: int):
        with self._connect() as conn:
            session = conn.execute(
                "SELECT id, started_at, mode FROM sleep_sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            if not session:
                return None
            vitals = [
                dict(r)
                for r in conn.execute(
                    """SELECT ts, heart_rate, breath_rate, breath_amp, motion, apnea_flag
                       FROM vital_signs WHERE session_id = ? ORDER BY id ASC""",
                    (session_id,),
                ).fetchall()
            ]
            audio_events = [
                dict(r)
                for r in conn.execute(
                    """SELECT ts, db_level, is_snore, snore_conf
                       FROM audio_events WHERE session_id = ? ORDER BY id ASC""",
                    (session_id,),
                ).fetchall()
            ]
            environment = [
                dict(r)
                for r in conn.execute(
                    """SELECT ts, temperature, humidity, pressure, voc_ohms
                       FROM environment WHERE session_id = ? ORDER BY id ASC""",
                    (session_id,),
                ).fetchall()
            ]

        return {
            "session": dict(session),
            "vitals": vitals,
            "audio_events": audio_events,
            "environment": environment,
        }
