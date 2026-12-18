from flask import Flask, jsonify, render_template


def create_app(db, session_id: int, mock_suite=None):
    app = Flask(__name__, template_folder="templates")

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/api/live")
    def api_live():
        return jsonify(db.get_live_snapshot(session_id))

    @app.route("/api/simulate/<event>", methods=["POST"])
    def api_simulate(event):
        if mock_suite is None:
            return jsonify({"ok": False, "msg": "Không ở chế độ giả lập"}), 400
        if event == "apnea":
            mock_suite.trigger_apnea(15)
        elif event == "snore":
            mock_suite.trigger_snore(10)
        return jsonify({"ok": True, "event": event})

    return app
