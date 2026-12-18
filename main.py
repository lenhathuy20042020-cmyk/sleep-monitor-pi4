import threading
import time
from config.settings import DB_PATH, MODE, WEB_HOST, WEB_PORT
from core.database import SleepDatabase
from sensors.mock_sensors import MockSensorSuite
from web.app import create_app


def build_sensor_suite(mode: str):
    if mode == "hardware":
        from sensors.hardware_suite import HardwareSensorSuite
        return HardwareSensorSuite(), None
    mock = MockSensorSuite()
    return mock, mock


def sensor_worker(db: SleepDatabase, session_id: int, suite, stop_event: threading.Event):
    tick = 0
    while not stop_event.is_set():
        db.insert_vital(session_id, suite.read_radar())
        db.insert_audio(session_id, suite.read_audio())
        if tick % 5 == 0:
            db.insert_env(session_id, suite.read_env())
        tick += 1
        stop_event.wait(1.0)


def main():
    db = SleepDatabase(DB_PATH)
    session_id = db.start_session(MODE)
    suite, mock_suite = build_sensor_suite(MODE)
    stop_event = threading.Event()

    t = threading.Thread(
        target=sensor_worker,
        args=(db, session_id, suite, stop_event),
        daemon=True,
    )
    t.start()

    print(f"[OK] Session #{session_id} ({MODE}) dang chay tai http://localhost:{WEB_PORT}")
    app = create_app(db, session_id, mock_suite)
    try:
        app.run(host=WEB_HOST, port=WEB_PORT, debug=False, use_reloader=False)
    finally:
        stop_event.set()
        if hasattr(suite, "close"):
            suite.close()


if __name__ == "__main__":
    main()
