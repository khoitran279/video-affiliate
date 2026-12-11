"""Dựng video affiliate 9:16 tự động: kịch bản + clip -> video có giọng, phụ đề, nhạc nền.

Ghi chú: cách dựng mặc định nay là Remotion (scripts/render_remotion.py). File này vẫn cung cấp
make_voice() cho bản Remotion và dùng được làm phương án dự phòng chỉ cần ffmpeg.

Cấu trúc thư mục dự án:
    <project>/script.txt   mỗi dòng một câu; dòng đầu là câu hook
    <project>/clips/       clip quay sẵn (mp4/mov) và/hoặc ảnh sản phẩm (jpg/png/webp), theo thứ tự tên file
    <project>/music.*      nhạc nền (tuỳ chọn, phải có bản quyền)

Chạy:
    python3 scripts/make_video.py <project>                 # mặc định kiểu B (karaoke)
    python3 scripts/make_video.py <project> --style all     # xuất cả 3 kiểu chữ
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 48000
W, H, FPS = 1080, 1920, 30
GAP = 0.12            # khoảng lặng giữa các câu (giây)
MAX_WORDS = 5         # số từ tối đa mỗi cụm phụ đề

# ASS màu dạng &HAABBGGRR
STYLES = {
    # A: chữ trắng viền đen dày, từng cụm từ, giữa-dưới màn hình
    "khoi": dict(
        font="Inter Black", size=84, primary="&H00FFFFFF", secondary="&H00FFFFFF",
        outline_col="&H00000000", back="&H64000000", outline=7, shadow=0, border=1,
        margin_v=620, karaoke=False, upper=False,
        hook=dict(size=120, primary="&H00FFFFFF", outline_col="&H00000000", border=1,
                  outline=9, margin_v=0, align=5, box=False),
    ),
    # B: karaoke, từ đang đọc sáng vàng, chữ in hoa
    "karaoke": dict(
        font="Inter Black", size=88, primary="&H0000D7FF", secondary="&H00FFFFFF",
        outline_col="&H00000000", back="&H64000000", outline=6, shadow=0, border=1,
        margin_v=700, karaoke=True, upper=True,
        hook=dict(size=124, primary="&H0000D7FF", outline_col="&H00000000", border=1,
                  outline=9, margin_v=0, align=5, box=False),
    ),
    # C: hook trên băng nền đen phía trên, phụ đề gọn trong hộp nền mờ phía dưới
    "bang": dict(
        font="Inter ExtraBold", size=68, primary="&H00FFFFFF", secondary="&H00FFFFFF",
        outline_col="&H50000000", back="&H50000000", outline=18, shadow=0, border=3,
        margin_v=560, karaoke=False, upper=False,
        hook=dict(size=96, primary="&H00FFFFFF", outline_col="&H00000000", border=3,
                  outline=28, margin_v=330, align=8, box=True),
    ),
}


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def probe_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return float(json.loads(out.stdout)["format"]["duration"])


# ---------- 1. Giọng đọc ----------
def make_voice(lines, out_dir, voice, tempo):
    from vieneu import Vieneu
    tts = Vieneu()
    pieces, timeline, t = [], [], 0.0
    gap = np.zeros(int(GAP * SR), dtype=np.float32)
    for i, line in enumerate(lines):
        raw = out_dir / f"line_{i:02d}_raw.wav"
        fast = out_dir / f"line_{i:02d}.wav"
        sf.write(raw, np.asarray(tts.infer(line, voice=voice), dtype=np.float32), SR)
        # Tăng tốc nhẹ, giữ nguyên cao độ; cắt lặng đầu/cuối cho nhịp nhanh
        af = (f"silenceremove=start_periods=1:start_threshold=-45dB,"
              f"areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
              f"atempo={tempo}")
        run(["ffmpeg", "-y", "-i", str(raw), "-af", af, "-ar", str(SR), "-ac", "1", str(fast)])
        audio, _ = sf.read(fast, dtype="float32")
        dur = len(audio) / SR
        timeline.append((t, t + dur, line))
        pieces += [audio, gap]
        t += dur + GAP
    voice_path = out_dir / "voice.wav"
    sf.write(voice_path, np.concatenate(pieces), SR)
    return voice_path, timeline


# ---------- 2. Phụ đề ----------
def ass_time(s):
    cs = int(round(s * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def chunk_words(words):
    """Chia câu thành các cụm đều nhau, tối đa MAX_WORDS từ, ngắt ở dấu câu trước."""
    clauses, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[,.!?…:;]$", w):
            clauses.append(cur)
            cur = []
    if cur:
        clauses.append(cur)
    chunks = []
    for c in clauses:
        n = -(-len(c) // MAX_WORDS)          # số cụm cần cho mệnh đề này
        size = -(-len(c) // n)               # chia đều, tránh cụm 1 từ lẻ loi
        chunks += [c[i:i + size] for i in range(0, len(c), size)]
    return chunks


def make_ass(timeline, style_name, path):
    st = STYLES[style_name]
    hk = st["hook"]
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{st['font']},{st['size']},{st['primary']},{st['secondary']},{st['outline_col']},{st['back']},0,0,0,0,100,100,2,0,{st['border']},{st['outline']},{st['shadow']},2,80,80,{st['margin_v']},1
Style: Hook,{st['font']},{hk['size']},{hk['primary']},{hk['primary']},{hk['outline_col']},&H00000000,0,0,0,0,100,100,2,0,{hk['border']},{hk['outline']},0,{hk['align']},70,70,{hk['margin_v']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for idx, (start, end, line) in enumerate(timeline):
        text = line.upper() if st["upper"] else line
        if idx == 0:
            # Câu hook: to, giữa màn hình, hiện ngay từ khung hình đầu, pop nhẹ khi vào
            pop = r"{\fscx80\fscy80\t(0,120,\fscx100\fscy100)}"
            events.append(f"Dialogue: 1,{ass_time(0)},{ass_time(end + GAP)},Hook,,0,0,0,,{pop}{text}")
            continue
        words = text.split()
        total_chars = sum(len(w) for w in words) or 1
        dur = end - start
        t = start
        for chunk in chunk_words(words):
            c_dur = dur * sum(len(w) for w in chunk) / total_chars
            if st["karaoke"]:
                body = "".join(
                    f"{{\\k{max(1, round(c_dur * len(w) / sum(len(x) for x in chunk) * 100))}}}{w} "
                    for w in chunk).rstrip()
            else:
                body = " ".join(chunk)
            events.append(f"Dialogue: 0,{ass_time(t)},{ass_time(t + c_dur)},Sub,,0,0,0,,{body}")
            t += c_dur
    path.write_text(head + "\n".join(events) + "\n", encoding="utf-8")


# ---------- 3. Hình ----------
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def image_seg_cmd(img, length, variant, seg):
    """Biến 1 ảnh tĩnh thành cảnh động.
    variant 0: toàn cảnh (nền mờ + ảnh trọn khung, zoom nhẹ) - thấy trọn sản phẩm, đúng màu thật.
    variant 1/2/3: cận cảnh phủ kín 9:16 - zoom vào giữa / trượt trái->phải / trượt phải->trái."""
    n = max(1, round(length * FPS))
    if variant == 0:
        z = "1+0.06*on/{n}".format(n=n)
        fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"boxblur=30:2,eq=brightness=-0.12[bg];"
              f"[0:v]scale={W * 2}:-2,zoompan=z='{z}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2'"
              f":d={n}:s={W}x{W}:fps={FPS}[fg];"
              f"[bg][fg]overlay=0:(H-h)/2-140,fps={FPS},format=yuv420p,setsar=1[v]")
    else:
        mode = (variant - 1) % 3
        x = {0: "iw/2-iw/zoom/2",
             1: f"(iw-iw/zoom)*on/{n}",
             2: f"(iw-iw/zoom)*(1-on/{n})"}[mode]
        z = f"1.12+0.10*on/{n}" if mode == 0 else "1.18"
        fc = (f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
              f"zoompan=z='{z}':x='{x}':y='ih/2-ih/zoom/2':d={n}:s={W}x{H}:fps={FPS},"
              f"format=yuv420p,setsar=1[v]")
    return ["ffmpeg", "-y", "-loop", "1", "-i", str(img), "-filter_complex", fc, "-map", "[v]",
            "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(seg)]


def make_visual(clips, total, out_dir, cut):
    """Cắt clip/ảnh thành các cảnh ~cut giây, xoay vòng giữa các nguồn, phủ hết thời lượng giọng."""
    seg_dir = out_dir / "segs"
    seg_dir.mkdir(exist_ok=True)
    is_img = [c.suffix.lower() in IMAGE_EXT for c in clips]
    durations = [0.0 if im else probe_duration(c) for c, im in zip(clips, is_img)]
    offsets = [0.0] * len(clips)
    fills = 0
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"fps={FPS},format=yuv420p,setsar=1")
    segs, t, i = [], 0.0, 0
    while t < total:
        k = i % len(clips)
        length = min(cut, total - t + 0.05)
        seg = seg_dir / f"seg_{i:03d}.mp4"
        if is_img[k]:
            # Ảnh: cảnh chẵn toàn cảnh, cảnh lẻ cận cảnh (xoay vòng zoom/pan) để nhịp không đều đều
            if i % 2 == 0:
                variant = 0
            else:
                fills += 1
                variant = fills
            run(image_seg_cmd(clips[k], length, variant, seg))
            segs.append(seg)
            t += length
            i += 1
            continue
        if offsets[k] + length > durations[k]:
            offsets[k] = 0.0
        run(["ffmpeg", "-y", "-ss", f"{offsets[k]:.3f}", "-t", f"{length:.3f}", "-i", str(clips[k]),
             "-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(seg)])
        segs.append(seg)
        offsets[k] += length
        t += length
        i += 1
    listfile = seg_dir / "list.txt"
    listfile.write_text("".join(f"file '{s.name}'\n" for s in segs))
    visual = out_dir / "visual.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listfile), "-c", "copy", str(visual)])
    return visual


# ---------- 4. Ghép ----------
def render(visual, voice, music, ass, total, out):
    ass_arg = str(ass).replace(":", r"\:")
    cmd = ["ffmpeg", "-y", "-i", str(visual), "-i", str(voice)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        af = (f"[2:a]volume=0.12,afade=t=out:st={max(0, total - 1):.2f}:d=1[m];"
              f"[1:a][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]")
    else:
        af = "[1:a]alimiter=limit=0.95[a]"
    cmd += ["-filter_complex", f"[0:v]ass='{ass_arg}'[v];{af}", "-map", "[v]", "-map", "[a]",
            "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    run(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("--style", default="karaoke", choices=[*STYLES, "all"])
    ap.add_argument("--voice", default="Trúc Ly")
    ap.add_argument("--tempo", type=float, default=1.1, help="tốc độ giọng, 1.0 = gốc")
    ap.add_argument("--cut", type=float, default=1.3, help="độ dài mỗi cảnh (giây)")
    a = ap.parse_args()

    proj = a.project
    lines = [l.strip() for l in (proj / "script.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    clips = sorted(p for p in (proj / "clips").iterdir() if p.suffix.lower() in VIDEO_EXT | IMAGE_EXT)
    music = next((p for p in proj.glob("music.*")), None)
    if not lines or not clips:
        sys.exit("Cần script.txt có nội dung và ít nhất 1 clip hoặc ảnh trong clips/")
    out_dir = proj / "out"
    out_dir.mkdir(exist_ok=True)

    print(f"1/4 Tạo giọng {a.voice} cho {len(lines)} câu...")
    voice, timeline = make_voice(lines, out_dir, a.voice, a.tempo)
    total = timeline[-1][1] + 0.6
    print(f"2/4 Cắt {len(clips)} clip thành cảnh {a.cut}s, tổng {total:.1f}s...")
    visual = make_visual(clips, total, out_dir, a.cut)
    for name in (STYLES if a.style == "all" else [a.style]):
        ass = out_dir / f"subs_{name}.ass"
        make_ass(timeline, name, ass)
        out = out_dir / f"video_{name}.mp4"
        print(f"3/4 Phụ đề kiểu '{name}'  4/4 Xuất {out}")
        render(visual, voice, music, ass, total, out)
    print("Xong.")


if __name__ == "__main__":
    main()
