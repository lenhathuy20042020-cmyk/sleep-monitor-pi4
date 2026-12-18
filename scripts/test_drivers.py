import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sensors.radar_ld6002 import (
    TYPE_BREATH_RATE,
    TYPE_HEART_RATE,
    TYPE_PHASE,
    TinyFrameParser,
    build_tinyframe,
)


def main():
    parser = TinyFrameParser()

    pkt_hr = build_tinyframe(TYPE_HEART_RATE, struct.pack("<f", 72.5))
    pkt_rr = build_tinyframe(TYPE_BREATH_RATE, struct.pack("<f", 16.2))
    pkt_ph = build_tinyframe(TYPE_PHASE, struct.pack("<fff", 1.10, 0.85, 0.22))

    # Tạo 1 gói cố tình sai checksum để kiểm tra khả năng loại gói nhiễu
    bad_pkt = bytearray(pkt_hr)
    bad_pkt[-1] ^= 0xFF

    # Ghép rác đầu khung + gói đúng + gói lỗi + gói đúng, rồi cắt nhỏ mỗi 5 byte như luồng UART thật
    stream = b"\x00\xFF\x55" + pkt_hr + bytes(bad_pkt) + pkt_rr + pkt_ph
    decoded = []
    for i in range(0, len(stream), 5):
        decoded.extend(parser.feed(stream[i:i + 5]))

    assert len(decoded) == 3, f"Ky vong 3 goi hop le, nhan duoc {len(decoded)}"

    hr = struct.unpack("<f", decoded[0][1])[0]
    rr = struct.unpack("<f", decoded[1][1])[0]
    ph = struct.unpack("<fff", decoded[2][1])

    print("=== KIEM THU PARSER TINYFRAME (HLK-LD6002) ===")
    print(f"Goi hop le giai ma duoc : {len(decoded)}/3 (da loai bo 1 goi sai checksum + rac UART)")
    print(f"Heart Rate (0x0A15)     : {hr:.1f} BPM")
    print(f"Breath Rate (0x0A14)    : {rr:.1f} RPM")
    print(f"Phase (0x0A13)          : total={ph[0]:.2f}, breath={ph[1]:.2f}, heart={ph[2]:.2f}")
    print("[PASS] Parser HLK-LD6002 hoat dong chinh xac!")


if __name__ == "__main__":
    main()
