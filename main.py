import threading
import time
from config.settings import DB_PATH, MODE, WEB_HOST, WEB_PORT
from core.database import SleepDatabase
from sensors.mock_sensors import MockSensorSuite
from web.app import create_app


def sensor_worker(db: SleepDatabase, session_id: int, suite: MockSensorSuite):
    tick = 0
    while True:
        db.insert_vital(session_id, suite.read_radar())
        db.insert_audio(session_id, suite.read_audio())
        if tick % 5 == 0:
            db.insert_env(session_id, suite.read_env())
        tick += 1
        time.sleep(1.0)


def main():
    db = SleepDatabase(DB_PATH)
    session_id = db.start_session(MODE)
    mock_suite = MockSensorSuite()

    t = threading.Thread(target=sensor_worker, args=(db, session_id, mock_suite), daemon=True)
    t.start()

    print(f"[OK] Session #{session_id} ({MODE}) dang chay tai http://localhost:{WEB_PORT}")
    app = create_app(db, session_id, mock_suite)
    app.run(host=WEB_HOST, port=WEB_PORT, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
