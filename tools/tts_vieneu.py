#!/usr/bin/env python3
"""Tạo giọng đọc tiếng Việt bằng VieNeu-TTS v3 Turbo (chạy trên máy, miễn phí).

Cách dùng:
    python3 tools/tts_vieneu.py "Lời đọc..." out.wav [--voice "Trúc Ly"] [--speed 1.0]
    python3 tools/tts_vieneu.py @loi_doc.txt out.wav

Giọng mặc định: Trúc Ly (chủ dự án chọn 27/11/2026). Cần onnxruntime==1.22.1.
--speed đổi tốc độ bằng ffmpeg atempo (giữ cao độ), 1.0 là giữ nguyên.
"""
import argparse
import os
import subprocess
import sys
import tempfile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("out")
    ap.add_argument("--voice", default="Trúc Ly")
    ap.add_argument("--speed", type=float, default=1.0)
    a = ap.parse_args()

    text = a.text
    if text.startswith("@"):
        with open(text[1:], encoding="utf-8") as f:
            text = f.read()
    text = " ".join(text.split())

    from vieneu import Vieneu
    import numpy as np
    import soundfile as sf

    tts = Vieneu()
    wav = tts.infer(text, voice=a.voice)
    sr = getattr(tts, "sample_rate", 48000)

    raw = a.out if a.speed == 1.0 else tempfile.mktemp(suffix=".wav")
    sf.write(raw, np.asarray(wav, dtype=np.float32), sr)
    if a.speed != 1.0:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-filter:a",
                        f"atempo={a.speed}", a.out], check=True)
        os.remove(raw)
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.out]))
    print(f"{a.out}: {dur:.2f}s, giọng {a.voice}")


if __name__ == "__main__":
    sys.exit(main())
