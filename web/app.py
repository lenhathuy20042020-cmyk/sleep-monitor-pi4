import csv
import io
from flask import Flask, Response, jsonify, render_template
from core.scoring import calculate_sleep_score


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

    @app.route("/api/sessions")
    def api_sessions():
        return jsonify({
            "active_session_id": session_id,
            "sessions": db.list_sessions(),
        })

    @app.route("/api/report/<int:target_id>")
    def api_report(target_id):
        data = db.get_session_data(target_id)
        if not data:
            return jsonify({"ok": False, "msg": "Không tìm thấy phiên ngủ"}), 404

        vitals = data["vitals"]
        report = calculate_sleep_score(vitals, data["audio_events"], data["environment"])

        # Giảm mẫu hiển thị tối đa ~300 điểm nếu phiên chạy xuyên đêm để biểu đồ luôn mượt
        step = max(1, len(vitals) // 300)
        chart_series = vitals[::step]

        return jsonify({
            "ok": True,
            "session": data["session"],
            "sample_count": len(vitals),
            "report": report,
            "chart_series": chart_series,
        })

    @app.route("/api/export/<int:target_id>.csv")
    def api_export_csv(target_id):
        data = db.get_session_data(target_id)
        if not data:
            return Response("Không tìm thấy phiên ngủ", status=404)

        vitals = data["vitals"]
        audios = data["audio_events"]
        envs = data["environment"]
        report = calculate_sleep_score(vitals, audios, envs)

        # Ghép nhanh dữ liệu âm thanh và môi trường theo mốc thời gian
        env_by_ts = {e["ts"]: e for e in envs}
        last_env = envs[0] if envs else {}

        buf = io.StringIO()
        buf.write("\ufeff")  # UTF-8 BOM để Excel trên Windows không lỗi dấu tiếng Việt
        writer = csv.writer(buf)

        # Phần đầu: Tóm tắt điểm giấc ngủ
        writer.writerow(["BÁO CÁO PHÂN TÍCH GIẤC NGỦ", f"Phiên #{target_id}"])
        writer.writerow(["Thời điểm bắt đầu", data["session"]["started_at"], "Chế độ", data["session"]["mode"]])
        writer.writerow(["Tổng điểm (Sleep Score)", f"{report['total_score']}/100", "Xếp loại", report["grade"]])
        writer.writerow([
            "Chi tiết điểm",
            f"Sinh hiệu: {report['breakdown']['vitals']}/40",
            f"Hô hấp: {report['breakdown']['respiratory']}/30",
            f"Âm thanh: {report['breakdown']['audio']}/15",
            f"Môi trường: {report['breakdown']['environment']}/15",
        ])
        writer.writerow([])

        # Phần thân: Bảng chuỗi thời gian chi tiết
        writer.writerow([
            "Thoi_gian", "Nhip_tim_BPM", "Nhip_tho_RPM", "Bien_do_tho", "Cu_dong", "Co_ngung_tho",
            "Am_thanh_dB", "Co_ngay", "Do_tin_cay_ngay",
            "Nhiet_do_C", "Do_am_pct", "Ap_suat_hPa", "VOC_Ohms",
        ])

        for i, v in enumerate(vitals):
            a = audios[i] if i < len(audios) else {}
            if v["ts"] in env_by_ts:
                last_env = env_by_ts[v["ts"]]
            writer.writerow([
                v["ts"],
                v["heart_rate"],
                v["breath_rate"],
                v["breath_amp"],
                v["motion"],
                v["apnea_flag"],
                a.get("db_level", ""),
                a.get("is_snore", ""),
                a.get("snore_conf", ""),
                last_env.get("temperature", ""),
                last_env.get("humidity", ""),
                last_env.get("pressure", ""),
                last_env.get("voc_ohms", ""),
            ])

        filename = f"sleep_report_session_{target_id}.csv"
        return Response(
            buf.getvalue(),
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    return app
