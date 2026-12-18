import shutil
import sys
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_SNORE = ROOT_DIR / "data" / "audio_dataset" / "snore"
OUT_NON = ROOT_DIR / "data" / "audio_dataset" / "non_snore"


def find_zip_path() -> Path:
    if len(sys.argv) > 1:
        p = Path(sys.argv[1]).expanduser()
        if p.exists():
            return p
        raise FileNotFoundError(f"Khong tim thay file: {p}")

    # Tự tìm file archive*.zip hoặc *snor*.zip mới nhất trong Downloads của Windows
    candidates = []
    users_dir = Path("/mnt/c/Users")
    if users_dir.exists():
        for dl in users_dir.glob("*/Downloads"):
            for pat in ("*snor*.zip", "archive*.zip"):
                candidates.extend(dl.glob(pat))

    if not candidates:
        raise FileNotFoundError(
            "Khong tu tim thay file .zip trong Downloads. Hay truyen duong dan thu cong:\n"
            "python scripts/prepare_snore_data.py /mnt/c/Users/<TenUser>/Downloads/archive.zip"
        )
    candidates.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return candidates[0]


def main():
    zip_path = find_zip_path()
    print(f"[INFO] Dang giai nen: {zip_path}")

    OUT_SNORE.mkdir(parents=True, exist_ok=True)
    OUT_NON.mkdir(parents=True, exist_ok=True)

    # Dọn dữ liệu cũ (nếu có) trước khi nạp bộ mới
    for d in (OUT_SNORE, OUT_NON):
        for f in d.glob("*.wav"):
            f.unlink()

    snore_cnt = 0
    non_cnt = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir() or not info.filename.lower().endswith(".wav"):
                continue
            parts = [p.lower() for p in Path(info.filename).parts]
            parent = parts[-2] if len(parts) >= 2 else ""

            if parent in ("1", "snore", "snoring"):
                snore_cnt += 1
                target = OUT_SNORE / f"snore_{snore_cnt:04d}.wav"
            elif parent in ("0", "non_snore", "non-snore", "nonsnore", "other"):
                non_cnt += 1
                target = OUT_NON / f"non_snore_{non_cnt:04d}.wav"
            else:
                continue

            with zf.open(info) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)

    print(f"[OK] Da tach xong du lieu that:")
    print(f"  - Snore     : {snore_cnt} file -> {OUT_SNORE}")
    print(f"  - Non-Snore : {non_cnt} file -> {OUT_NON}")


if __name__ == "__main__":
    main()
