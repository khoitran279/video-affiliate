# Bản dựng Remotion cho video affiliate

Dùng chung giọng và kịch bản với `scripts/make_video.py`, phụ đề căn theo từng chữ.

1. Tạo giọng (nếu chưa có): `python3 scripts/make_video.py <project>`
2. Căn thời gian từng chữ: `python3 scripts/align_words.py <project>` -> `<project>/out/remotion.json`
3. Chép vào `remotion/public/projects/<tên>/`: thư mục `clips/`, `out/voice.wav`, `out/remotion.json`
4. Xuất: `cd remotion && npx remotion render AffiliateVideo out/<tên>.mp4 --props='{"project":"<tên>","cutSeconds":1.3}' --crf 20`

Xem trước và chỉnh: `npx remotion studio`. `public/projects/` không đưa lên repo (ảnh của shop).
