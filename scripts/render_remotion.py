"""Dựng video affiliate bằng Remotion (cách dựng mặc định từ 2026-12-11), một lệnh từ đầu đến cuối.

Cấu trúc dự án giống make_video.py:
    <project>/script.txt   mỗi dòng một câu; dòng đầu là câu hook
    <project>/clips/       ảnh sản phẩm (jpg/png/webp) và/hoặc clip (mp4/mov), theo thứ tự tên file

Các bước:
    1. Tạo giọng (VieNeu, mặc định Trúc Ly) từng câu  -> <project>/out/voice.wav
    2. Căn thời gian từng chữ (align_words.py)        -> <project>/out/remotion.json
    3. Chép clips/, voice.wav, remotion.json vào remotion/public/projects/<tên>/
    4. Xuất bằng Remotion 1080x1920 30fps             -> <project>/out/video.mp4

Chạy:
    python3 scripts/render_remotion.py <project>
    python3 scripts/render_remotion.py <project> --reuse-voice   # giữ giọng đã tạo, chỉ dựng lại hình
"""
import argparse, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from make_video import make_voice  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("--voice", default="Trúc Ly")
    ap.add_argument("--tempo", type=float, default=1.1, help="tốc độ giọng, 1.0 = gốc")
    ap.add_argument("--cut", type=float, default=1.3, help="độ dài mỗi cảnh (giây)")
    ap.add_argument("--reuse-voice", action="store_true", help="dùng lại out/line_XX.wav đã có")
    a = ap.parse_args()

    proj = a.project.resolve()
    name = proj.name
    out_dir = proj / "out"
    out_dir.mkdir(exist_ok=True)
    lines = [l.strip() for l in (proj / "script.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    if not lines or not any((proj / "clips").iterdir()):
        sys.exit("Cần script.txt có nội dung và ít nhất 1 ảnh hoặc clip trong clips/")

    if a.reuse_voice and (out_dir / "voice.wav").exists():
        print("1/4 Dùng lại giọng đã có")
    else:
        print(f"1/4 Tạo giọng {a.voice} cho {len(lines)} câu...")
        make_voice(lines, out_dir, a.voice, a.tempo)

    print("2/4 Căn thời gian từng chữ...")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "align_words.py"), str(proj)], check=True)

    print("3/4 Chép dữ liệu sang Remotion...")
    dst = ROOT / "remotion" / "public" / "projects" / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(proj / "clips", dst / "clips")
    for f in ("voice.wav", "remotion.json"):
        shutil.copy2(out_dir / f, dst / f)

    out = out_dir / "video.mp4"
    print(f"4/4 Xuất {out} ...")
    props = f'{{"project":"{name}","cutSeconds":{a.cut}}}'
    subprocess.run(["npx", "remotion", "render", "AffiliateVideo", str(out), f"--props={props}",
                    "--codec", "h264", "--crf", "20", "--log", "error"],
                   cwd=ROOT / "remotion", check=True)
    print("Xong.")


if __name__ == "__main__":
    main()
