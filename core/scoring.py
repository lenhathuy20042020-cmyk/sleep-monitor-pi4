def calculate_sleep_score(vitals: list, audio_events: list, env_records: list) -> dict:
    """Tính Sleep Score (0-100) và tổng hợp nhận xét từ dữ liệu một phiên ngủ."""
    if not vitals:
        return {
            "total_score": 0,
            "grade": "Chưa đủ dữ liệu",
            "breakdown": {"vitals": 0, "respiratory": 0, "audio": 0, "environment": 0},
            "metrics": {},
            "recommendations": ["Cần ghi nhận thêm dữ liệu để đánh giá phiên ngủ."],
        }

    # 1. Điểm ổn định sinh hiệu (tối đa 40)
    hrs = [v["heart_rate"] for v in vitals if v.get("heart_rate") is not None]
    rrs = [v["breath_rate"] for v in vitals if v.get("breath_rate") is not None and v.get("apnea_flag", 0) == 0]
    motions = [v["motion"] for v in vitals if v.get("motion") is not None]

    avg_hr = sum(hrs) / len(hrs) if hrs else 0.0
    avg_rr = sum(rrs) / len(rrs) if rrs else 0.0
    avg_motion = sum(motions) / len(motions) if motions else 0.0

    vital_score = 40.0
    if avg_hr < 48 or avg_hr > 85:
        vital_score -= min(15.0, abs(avg_hr - 65.0) * 0.5)
    if avg_rr < 10 or avg_rr > 20:
        vital_score -= min(10.0, abs(avg_rr - 15.0) * 1.5)
    if avg_motion > 0.35:
        vital_score -= min(15.0, (avg_motion - 0.35) * 30.0)
    vital_score = max(0.0, round(vital_score, 1))

    # 2. Điểm an toàn hô hấp / Ngưng thở (tối đa 30)
    apnea_events = 0
    prev_flag = 0
    apnea_samples = 0
    for v in vitals:
        flag = int(v.get("apnea_flag", 0) or 0)
        if flag == 1:
            apnea_samples += 1
            if prev_flag == 0:
                apnea_events += 1
        prev_flag = flag

    resp_score = max(0.0, round(30.0 - apnea_events * 8.0, 1))

    # 3. Điểm âm thanh / Tiếng ngáy (tối đa 15)
    if audio_events:
        snore_count = sum(1 for a in audio_events if int(a.get("is_snore", 0) or 0) == 1)
        snore_ratio = (snore_count / len(audio_events)) * 100.0
        avg_db = sum(a["db_level"] for a in audio_events if a.get("db_level") is not None) / len(audio_events)
    else:
        snore_ratio = 0.0
        avg_db = 35.0

    audio_score = 15.0
    audio_score -= min(10.0, snore_ratio * 0.4)
    if avg_db > 45.0:
        audio_score -= min(5.0, (avg_db - 45.0) * 0.3)
    audio_score = max(0.0, round(audio_score, 1))

    # 4. Điểm môi trường BME680 (tối đa 15)
    if env_records:
        avg_temp = sum(e["temperature"] for e in env_records if e.get("temperature") is not None) / len(env_records)
        avg_hum = sum(e["humidity"] for e in env_records if e.get("humidity") is not None) / len(env_records)
        avg_voc = sum(e["voc_ohms"] for e in env_records if e.get("voc_ohms") is not None) / len(env_records)
    else:
        avg_temp, avg_hum, avg_voc = 25.0, 55.0, 180000.0

    env_score = 15.0
    if avg_temp < 21.0 or avg_temp > 27.0:
        env_score -= min(5.0, abs(avg_temp - 24.0) * 1.2)
    if avg_hum < 40.0 or avg_hum > 68.0:
        env_score -= min(5.0, abs(avg_hum - 55.0) * 0.25)
    if avg_voc < 120000.0:
        env_score -= min(5.0, (120000.0 - avg_voc) / 20000.0)
    env_score = max(0.0, round(env_score, 1))

    total = round(vital_score + resp_score + audio_score + env_score, 1)
    if total >= 85:
        grade = "Tốt"
    elif total >= 70:
        grade = "Khá"
    elif total >= 50:
        grade = "Trung bình"
    else:
        grade = "Cần lưu ý"

    recs = []
    if apnea_events > 0:
        recs.append(f"Phát hiện {apnea_events} đợt nghi ngờ ngưng thở ({apnea_samples}s), cần theo dõi tư thế nằm nghiêng.")
    if snore_ratio >= 10.0:
        recs.append(f"Tỷ lệ tiếng ngáy chiếm {snore_ratio:.1f}% thời lượng phiên ghi.")
    if avg_temp > 27.0:
        recs.append(f"Nhiệt độ phòng khá cao ({avg_temp:.1f}°C), nên hạ về khoảng 23–26°C để ngủ sâu hơn.")
    if avg_voc < 120000.0:
        recs.append(f"Chỉ số khí VOC thấp ({avg_voc/1000:.0f} kΩ), nên tăng thông gió phòng ngủ.")
    if not recs:
        recs.append("Các chỉ số sinh hiệu và môi trường phòng ngủ đang ở mức ổn định.")

    return {
        "total_score": total,
        "grade": grade,
        "breakdown": {
            "vitals": vital_score,
            "respiratory": resp_score,
            "audio": audio_score,
            "environment": env_score,
        },
        "metrics": {
            "avg_hr": round(avg_hr, 1),
            "avg_rr": round(avg_rr, 1),
            "apnea_events": apnea_events,
            "snore_ratio_pct": round(snore_ratio, 1),
            "avg_db": round(avg_db, 1),
            "avg_temp": round(avg_temp, 1),
            "avg_hum": round(avg_hum, 1),
            "avg_voc_kohm": round(avg_voc / 1000.0, 1),
        },
        "recommendations": recs,
    }
