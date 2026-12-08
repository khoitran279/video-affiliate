"""Căn thời gian từng chữ cho giọng đã tạo bởi make_video.py, xuất dữ liệu cho bản dựng Remotion.

Đầu vào: <project>/script.txt và <project>/out/line_XX.wav (giọng từng câu, đã chỉnh tốc độ).
Đầu ra:  <project>/out/remotion.json  (hook, các trang phụ đề có mốc thời gian từng chữ, danh sách ảnh)

Cách căn: faster-whisper nghe từng câu và cho mốc thời gian từng từ nó nghe được. Chữ nhận dạng
có thể sai chính tả, nên chỉ dùng MỐC THỜI GIAN của nó, còn chữ hiển thị luôn lấy từ kịch bản:
vị trí ký tự trong kịch bản được ánh xạ tuyến tính sang vị trí ký tự trong bản nghe -> thời gian.

Chạy: python3 scripts/align_words.py <project>
"""
import json, sys
from pathlib import Path

import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent))
from make_video import GAP, IMAGE_EXT, VIDEO_EXT, chunk_words  # noqa: E402


def interp(x, xs, ys):
    if x <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            a = (x - xs[i - 1]) / ((xs[i] - xs[i - 1]) or 1)
            return ys[i - 1] + a * (ys[i] - ys[i - 1])
    return ys[-1]


def align_line(model, wav, words, dur):
    """Trả về [(start, end)] cho từng chữ của câu, tính bằng giây tính từ đầu câu."""
    segs, _ = model.transcribe(str(wav), language="vi", word_timestamps=True, beam_size=5)
    heard = [w for s in segs for w in (s.words or []) if w.word.strip()]
    # Bản đồ "vị trí ký tự đã nghe" -> thời gian (mỗi từ nghe được: đầu từ = start, cuối từ = end)
    xs, ys, c = [0.0], [heard[0].start if heard else 0.0], 0.0
    for w in heard:
        n = len(w.word.strip())
        xs += [c + 1e-3, c + n]
        ys += [w.start, w.end]
        c += n
    total_heard = c or 1.0
    if not heard:
        xs, ys, total_heard = [0.0, 1.0], [0.0, dur], 1.0
    total_script = sum(len(w) for w in words) or 1
    out, c = [], 0
    for w in words:
        s = interp(c / total_script * total_heard, xs, ys)
        e = interp((c + len(w)) / total_script * total_heard, xs, ys)
        out.append([s, max(e, s + 0.06)])
        c += len(w)
    # Chữ nối tiếp nhau, không chồng, không vượt độ dài câu
    for i in range(len(out) - 1):
        out[i][1] = min(out[i][1], out[i + 1][0]) if out[i + 1][0] > out[i][0] else out[i][1]
    out[-1][1] = min(max(out[-1][1], out[-1][0] + 0.1), dur)
    return out


def main():
    proj = Path(sys.argv[1])
    out_dir = proj / "out"
    lines = [l.strip() for l in (proj / "script.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")

    t, hook, pages = 0.0, None, []
    for i, line in enumerate(lines):
        wav = out_dir / f"line_{i:02d}.wav"
        info = sf.info(wav)
        dur = info.frames / info.samplerate
        if i == 0:
            hook = {"text": line, "startMs": 0, "endMs": round((t + dur + GAP) * 1000)}
        else:
            words = line.split()
            times = align_line(model, wav, words, dur)
            k = 0
            for chunk in chunk_words(words):
                ws = [{"text": w, "startMs": round((t + times[k + j][0]) * 1000),
                       "endMs": round((t + times[k + j][1]) * 1000)} for j, w in enumerate(chunk)]
                k += len(chunk)
                pages.append({"startMs": ws[0]["startMs"], "endMs": ws[-1]["endMs"], "words": ws})
        t += dur + GAP

    # Trang phụ đề nối liền nhau: mỗi trang hiện đến khi trang sau bắt đầu (tối đa +0.4s)
    for a, b in zip(pages, pages[1:]):
        a["endMs"] = min(b["startMs"], a["endMs"] + 400)
    media = sorted(p.name for p in (proj / "clips").iterdir()
                   if p.suffix.lower() in IMAGE_EXT | VIDEO_EXT)
    data = {"durationMs": round((t - GAP + 0.6) * 1000), "hook": hook, "pages": pages,
            "media": media, "voice": "voice.wav"}
    (out_dir / "remotion.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã ghi {out_dir / 'remotion.json'}: {len(pages)} trang phụ đề, {data['durationMs'] / 1000:.1f}s")


if __name__ == "__main__":
    main()
