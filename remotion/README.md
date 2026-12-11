# Bản dựng Remotion cho video affiliate

Cách dựng mặc định (chốt 2026-12-11). Một lệnh từ đầu đến cuối:

    python3 scripts/render_remotion.py <project>                # tạo giọng + căn chữ + xuất <project>/out/video.mp4
    python3 scripts/render_remotion.py <project> --reuse-voice  # giữ giọng cũ, chỉ dựng lại

Các bước thủ công bên dưới chỉ để tham khảo / gỡ lỗi.

1. Tạo giọng (nếu chưa có): `python3 scripts/make_video.py <project>`
2. Căn thời gian từng chữ: `python3 scripts/align_words.py <project>` -> `<project>/out/remotion.json`
3. Chép vào `remotion/public/projects/<tên>/`: thư mục `clips/`, `out/voice.wav`, `out/remotion.json`
4. Xuất: `cd remotion && npx remotion render AffiliateVideo out/<tên>.mp4 --props='{"project":"<tên>","cutSeconds":1.3}' --crf 20`

Xem trước và chỉnh: `npx remotion studio`. `public/projects/` không đưa lên repo (ảnh của shop).
