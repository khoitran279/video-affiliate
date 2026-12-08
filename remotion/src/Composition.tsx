import {
  AbsoluteFill,
  Audio,
  CalculateMetadataFunction,
  Composition,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

// Dữ liệu do scripts/align_words.py tạo ra (out/remotion.json)
type Word = { text: string; startMs: number; endMs: number };
type Page = { startMs: number; endMs: number; words: Word[] };
type VideoData = {
  durationMs: number;
  hook: { text: string; startMs: number; endMs: number };
  pages: Page[];
  media: string[];
  voice: string;
};

type Props = {
  project: string; // thư mục trong public/projects/
  cutSeconds: number; // độ dài mỗi cảnh
  data?: VideoData;
};

const FPS = 30;
const YELLOW = "#FFD700";
const FONT = "Inter, sans-serif";
const VIDEO_EXT = /\.(mp4|mov|m4v|mkv)$/i;

const src = (project: string, file: string) => staticFile(`projects/${project}/${file}`);

const calculateMetadata: CalculateMetadataFunction<Props> = async ({ props }) => {
  const res = await fetch(src(props.project, "remotion.json"));
  const data = (await res.json()) as VideoData;
  return {
    durationInFrames: Math.ceil((data.durationMs / 1000) * FPS),
    props: { ...props, data },
  };
};

export const MyComposition = () => {
  return (
    <Composition
      id="AffiliateVideo"
      component={AffiliateVideo}
      durationInFrames={450}
      fps={FPS}
      width={1080}
      height={1920}
      defaultProps={{ project: "vay-da-be-gai", cutSeconds: 1.3 } as Props}
      calculateMetadata={calculateMetadata}
    />
  );
};

// ---------- Chữ viền đen kiểu TikTok ----------
const outlined = (size: number, stroke: number): React.CSSProperties => ({
  fontFamily: FONT,
  fontWeight: 900,
  fontSize: size,
  lineHeight: 1.12,
  letterSpacing: 1,
  WebkitTextStroke: `${stroke * 2}px black`,
  paintOrder: "stroke fill",
  textAlign: "center",
});

// ---------- Cảnh từ ảnh ----------
// variant 0: toàn cảnh (nền mờ + ảnh trọn khung, zoom nhẹ) - thấy trọn sản phẩm, đúng màu
// variant 1/2/3: cận cảnh phủ kín - zoom vào giữa / trượt trái->phải / trượt phải->trái
const ImageScene: React.FC<{ file: string; variant: number; frames: number }> = ({
  file,
  variant,
  frames,
}) => {
  const frame = useCurrentFrame();
  const p = interpolate(frame, [0, frames], [0, 1], { extrapolateRight: "clamp" });
  if (variant === 0) {
    const z = 1 + 0.06 * p;
    return (
      <AbsoluteFill style={{ backgroundColor: "black" }}>
        <Img
          src={file}
          style={{
            position: "absolute",
            width: "100%",
            height: "100%",
            objectFit: "cover",
            filter: "blur(40px) brightness(0.78)",
            transform: "scale(1.15)",
          }}
        />
        <div
          style={{
            position: "absolute",
            left: 0,
            top: (1920 - 1080) / 2 - 140,
            width: 1080,
            height: 1080,
            overflow: "hidden",
          }}
        >
          <Img
            src={file}
            style={{ width: "100%", height: "100%", objectFit: "contain", transform: `scale(${z})` }}
          />
        </div>
      </AbsoluteFill>
    );
  }
  const mode = (variant - 1) % 3;
  const z = mode === 0 ? 1.12 + 0.1 * p : 1.18;
  // dịch ngang tối đa khi phóng 1.18: (1 - 1/1.18)/2 bề rộng ảnh
  const maxShift = ((1 - 1 / z) / 2) * 100;
  const x = mode === 0 ? 0 : mode === 1 ? maxShift * (1 - 2 * p) : -maxShift * (1 - 2 * p);
  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "black" }}>
      <Img
        src={file}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${z}) translateX(${x}%)`,
        }}
      />
    </AbsoluteFill>
  );
};

const Visuals: React.FC<{ project: string; media: string[]; totalFrames: number; cut: number }> = ({
  project,
  media,
  totalFrames,
  cut,
}) => {
  const cutFrames = Math.round(cut * FPS);
  const scenes: React.ReactNode[] = [];
  let fills = 0;
  const offsets: Record<number, number> = {};
  for (let i = 0, from = 0; from < totalFrames; i++, from += cutFrames) {
    const k = i % media.length;
    const file = src(project, `clips/${media[k]}`);
    const dur = Math.min(cutFrames, totalFrames - from);
    let node: React.ReactNode;
    if (VIDEO_EXT.test(media[k])) {
      const start = offsets[k] ?? 0;
      offsets[k] = start + dur;
      node = (
        <OffthreadVideo
          src={file}
          muted
          trimBefore={start}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      );
    } else {
      const variant = i % 2 === 0 ? 0 : ++fills;
      node = <ImageScene file={file} variant={variant} frames={dur} />;
    }
    scenes.push(
      <Sequence key={i} from={from} durationInFrames={dur} premountFor={15}>
        {node}
      </Sequence>,
    );
  }
  return <>{scenes}</>;
};

// ---------- Hook: to, giữa màn hình, nảy nhẹ khi vào ----------
const Hook: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame, fps, config: { damping: 12, stiffness: 200 } });
  const scale = interpolate(s, [0, 1], [0.8, 1]);
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: "0 70px" }}>
      <div style={{ ...outlined(124, 9), color: YELLOW, transform: `scale(${scale})` }}>
        {text.toUpperCase()}
      </div>
    </AbsoluteFill>
  );
};

// ---------- Phụ đề theo từng chữ: chữ đang đọc vàng + nảy, chữ khác trắng ----------
const CaptionPage: React.FC<{ page: Page }> = ({ page }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const nowMs = page.startMs + (frame / fps) * 1000;
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 220 }, durationInFrames: 6 });
  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          left: 80,
          right: 80,
          bottom: 700,
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          columnGap: 22,
          transform: `scale(${interpolate(enter, [0, 1], [0.9, 1])})`,
        }}
      >
        {page.words.map((w, i) => {
          const active = nowMs >= w.startMs && nowMs < w.endMs;
          const startF = ((w.startMs - page.startMs) / 1000) * fps;
          const pop = spring({ frame: frame - startF, fps, config: { damping: 10, stiffness: 300 }, durationInFrames: 5 });
          const scale = active ? interpolate(pop, [0, 1], [1, 1.12]) : 1;
          return (
            <span
              key={i}
              style={{
                ...outlined(88, 6),
                color: active ? YELLOW : "white",
                display: "inline-block",
                transform: `scale(${scale})`,
              }}
            >
              {w.text.toUpperCase()}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

export const AffiliateVideo: React.FC<Props> = ({ project, cutSeconds, data }) => {
  const { fps, durationInFrames } = useVideoConfig();
  if (!data) return null;
  const f = (ms: number) => Math.round((ms / 1000) * fps);
  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <Visuals project={project} media={data.media} totalFrames={durationInFrames} cut={cutSeconds} />
      <Audio src={src(project, data.voice)} />
      <Sequence from={0} durationInFrames={Math.max(1, f(data.hook.endMs))}>
        <Hook text={data.hook.text} />
      </Sequence>
      {data.pages.map((p, i) => (
        <Sequence key={i} from={f(p.startMs)} durationInFrames={Math.max(1, f(p.endMs) - f(p.startMs))}>
          <CaptionPage page={p} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
