import { loadFont } from "@remotion/google-fonts/SpaceMono";
import {
  AbsoluteFill, Audio, Easing, interpolate, random, staticFile, useCurrentFrame, useVideoConfig,
} from "remotion";
import { findStatStart, useVoiceEnergy } from "./Effects";
import { CLAMP, FONT, Subtitles, findKeywordStart } from "./Shared";
import { VideoShell } from "./Shell";
import type { SceneData, VideoProps } from "./types";

// Template HUD / FUI: giao diện khoa học viễn tưởng (theo style 22-hud của mg-styles-15).
// Đường viền mọc dần theo tầng, radar quét, số chạy rồi chốt, khung khóa mục tiêu co từ 1.4 về 1.0
// đúng lúc con số (hoặc từ khóa đầu tiên) được đọc, sau đó cả khung chuyển sang màu cam cảnh báo.

const { fontFamily: monoFamily } = loadFont("normal", {
  weights: ["400", "700"],
  subsets: ["latin", "latin-ext", "vietnamese"],
});
const MONO = `"${monoFamily}", Consolas, monospace`;

const CYAN = "#00E5FF";
const ORANGE = "#FF6A00";
const DIM = "#0e7482";
const BG = "#031114";
// Tâm và bán kính vòng radar; khoảng y 520-1120 nằm giữa tiêu đề và hàng từ khóa
const CX = 540;
const CY = 820;
// Mép trên phần HUD: chừa chỗ cho nhãn chương của ChapterBar (Shell.tsx) ở góc trên trái
const TOP_Y = 104;
const R = 300;
const outC = Easing.out(Easing.cubic);

/** Tiến độ mọc nét (0..1) của một phần tử, bắt đầu từ frame `delay`. */
const draw = (frame: number, delay: number, dur = 14) =>
  interpolate(frame, [delay, delay + dur], [0, 1], { ...CLAMP, easing: outC });

/** Số chạy: các chữ số nhảy ngẫu nhiên `n` frame rồi chốt giá trị thật, ký tự khác giữ nguyên. */
const roll = (frame: number, f0: number, final: string, id: string, n = 4): string | null => {
  if (frame < f0) return null;
  const f = frame - f0;
  if (f >= n) return final;
  return Array.from(final).map((c, i) => (/\d/.test(c) ? String(Math.floor(random(`${id}-${i}-${f}`) * 10)) : c)).join("");
};

const typed = (frame: number, f0: number, s: string, cps = 1.2) =>
  Array.from(s).slice(0, Math.max(0, Math.floor((frame - f0) * cps))).join("");

const pad = (v: number, n: number) => String(Math.floor(v)).padStart(n, "0");

export const HudVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={BG}
    renderScene={(scene, i, frames) => <HudScene scene={scene} index={i} frames={frames} />}
  />
);

export const HudScene = ({ scene, index, frames }: { scene: SceneData; index: number; frames: number }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const energy = useVoiceEnergy(scene.audio);

  const keywords = (scene.keywords ?? []).map((k) => k.trim()).filter(Boolean).slice(0, 3);
  const kwStarts = keywords.map((k, i) => {
    const s = findKeywordStart(scene.cues, k);
    return s != null ? Math.round(s * fps) : Math.round((frames * (i + 1)) / (keywords.length + 1));
  });
  const statAt = scene.stat ? findStatStart(scene.cues, scene.stat) : null;
  // Khóa mục tiêu lúc con số được đọc; không có số thì lúc từ khóa đầu tiên; chừa ~0.6s đầu cho phần dựng khung
  const lockF = Math.max(18, statAt != null ? Math.round(statAt * fps)
    : kwStarts.length ? kwStarts[0] : Math.round(frames * 0.4));
  const lockLabel = (statAt != null && scene.stat) || keywords[0] || "";
  const locked = frame >= lockF;
  const col = locked ? ORANGE : CYAN;
  // Giật hình nhẹ vài frame ngay lúc khóa
  const glitch = locked && frame < lockF + 6 ? (random(`hud-g-${frame}`) - 0.5) * 16 : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: BG, overflow: "hidden" }}>
      <AbsoluteFill style={{
        background: `radial-gradient(ellipse at 50% 40%, ${locked ? "#1a0a03" : "#06262c"}, ${BG} 70%)`,
      }} />
      <HexGrid frame={frame} />
      <AbsoluteFill style={{ transform: `translateX(${glitch}px)` }}>
        <FrameCorners frame={frame} col={col} index={index} />
        <HudHeading text={scene.heading} frame={frame} col={col} index={index} />
        <SideColumns frame={frame} col={col} energy={energy} />
        <Scope frame={frame} lockF={lockF} label={lockLabel} isStat={statAt != null} energy={energy} />
        <KeywordRows keywords={keywords} starts={kwStarts} frame={frame} col={col} />
        <Telemetry frame={frame} frames={frames} col={col} energy={energy} index={index} />
      </AbsoluteFill>
      <Subtitles cues={scene.cues} keywords={scene.keywords} top={1420} />
      {/* Scanline + vignette phủ toàn khung cho đều chất liệu màn hình */}
      <AbsoluteFill style={{
        background: "repeating-linear-gradient(0deg, rgba(0,0,0,0.22) 0 2px, transparent 2px 4px)",
        pointerEvents: "none",
      }} />
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 45%, transparent 55%, rgba(0,0,0,0.6))" }} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Lưới lục giác lan ra từ tâm radar ----------

const HexGrid = ({ frame }: { frame: number }) => {
  const reveal = interpolate(frame, [0, 24], [0, 1400], { ...CLAMP, easing: outC });
  const mask = `radial-gradient(circle at ${CX}px ${CY}px, #000 ${reveal - 120}px, transparent ${reveal}px)`;
  return (
    <AbsoluteFill style={{ WebkitMaskImage: mask, maskImage: mask, opacity: 0.35 }}>
      <svg width={1080} height={1920}>
        <defs>
          <pattern id="hex" width={34.64} height={60} patternUnits="userSpaceOnUse">
            <path d="M17.32 0 L34.64 10 L34.64 30 L17.32 40 L0 30 L0 10 Z M17.32 40 L17.32 60"
              fill="none" stroke={DIM} strokeWidth={1} />
          </pattern>
        </defs>
        <rect width={1080} height={1920} fill="url(#hex)" />
      </svg>
    </AbsoluteFill>
  );
};

// ---------- Khung góc màn hình + thanh trạng thái ----------

const FrameCorners = ({ frame, col, index }: { frame: number; col: string; index: number }) => {
  const p = draw(frame, 0, 10);
  const arm = 70 * p;
  const corners: [number, number, number, number][] = [
    [30, TOP_Y, 1, 1], [1050, TOP_Y, -1, 1], [30, 1890, 1, -1], [1050, 1890, -1, -1],
  ];
  const rec = Math.floor(frame / 15) % 2 === 0;
  return (
    <AbsoluteFill>
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        {corners.map(([x, y, sx, sy], i) => (
          <path key={i} d={`M${x} ${y + sy * arm} L${x} ${y} L${x + sx * arm} ${y}`} fill="none" stroke={col} strokeWidth={3} />
        ))}
      </svg>
      <div style={{
        position: "absolute", top: TOP_Y + 14, left: 50, right: 50, display: "flex", justifyContent: "space-between",
        fontFamily: MONO, fontSize: 22, color: col, opacity: p, letterSpacing: 2,
      }}>
        <span><span style={{ color: "#ff3355", opacity: rec ? 1 : 0.25 }}>●</span> REC · SEQ {pad(index + 1, 2)}</span>
        <span>T+{pad(frame / 30, 2)}:{pad(frame % 30, 2)}</span>
      </div>
    </AbsoluteFill>
  );
};

// ---------- Tiêu đề cảnh: gõ máy trong khung viền trái ----------

const HudHeading = ({ text, frame, col, index }: { text: string; frame: number; col: string; index: number }) => {
  const p = draw(frame, 4, 12);
  const chars = Array.from(text.normalize("NFC"));
  const n = Math.max(0, Math.min(chars.length, Math.floor((frame - 8) * 1.2)));
  const cursor = Math.floor(frame / 5) % 2 === 0;
  return (
    <div style={{ position: "absolute", top: TOP_Y + 66, left: 70, right: 70, opacity: p }}>
      <div style={{ fontFamily: MONO, fontSize: 24, color: DIM, letterSpacing: 4, marginBottom: 10 }}>
        {"// MỤC "}{pad(index + 1, 2)}{" · ĐANG PHÂN TÍCH"}
      </div>
      <div style={{
        position: "relative", padding: "18px 26px",
        borderLeft: `4px solid ${col}`, background: `linear-gradient(90deg, ${col}22, transparent 85%)`,
        fontFamily: FONT, fontSize: 56, fontWeight: 800, lineHeight: 1.22, color: "#e8fdff",
        textShadow: `0 0 18px ${col}88`,
      }}>
        {chars.slice(0, n).join("")}
        <span style={{ display: "inline-block", width: 0, overflow: "visible", color: col, opacity: cursor ? 1 : 0 }}>▍</span>
        {/* Phần chưa gõ vẫn chiếm chỗ để khung không co giãn khi gõ */}
        <span style={{ color: "transparent", textShadow: "none" }}>{chars.slice(n).join("")}</span>
        <div style={{ position: "absolute", right: 0, top: 0, width: 40 * p, height: 4, background: col }} />
      </div>
    </div>
  );
};

// ---------- Cột dữ liệu hai bên: số chạy và đồng hồ mức giọng đọc ----------

const SideColumns = ({ frame, col, energy }: { frame: number; col: string; energy: number }) => {
  const rows = 12;
  const p = draw(frame, 10, 16);
  const bars = 20;
  const lit = Math.round(energy * bars);
  return (
    <>
      <div style={{
        position: "absolute", left: 40, top: CY - 240, fontFamily: MONO, fontSize: 19, lineHeight: "36px",
        color: DIM, opacity: p, whiteSpace: "pre",
      }}>
        {Array.from({ length: rows }, (_, r) => {
          // Mỗi dòng đổi giá trị theo chu kỳ 20 frame, lệch pha giữa các dòng
          const cycle = Math.floor((frame + r * 7) / 20);
          const f0 = cycle * 20 - r * 7;
          const v = pad(random(`col-${r}-${cycle}`) * 99999, 5);
          const s = roll(frame, f0, v, `cr-${r}-${cycle}`) ?? v;
          return <div key={r} style={{ color: frame - f0 < 4 ? col : DIM }}>{r % 3 === 0 ? "▸" : " "}{s}</div>;
        })}
      </div>
      <div style={{ position: "absolute", right: 40, top: CY - 240, width: 90, opacity: p }}>
        <div style={{ fontFamily: MONO, fontSize: 18, color: DIM, marginBottom: 10, textAlign: "right" }}>VOX</div>
        {Array.from({ length: bars }, (_, i) => {
          const on = bars - i <= lit;
          return (
            <div key={i} style={{
              height: 14, marginBottom: 7, marginLeft: "auto", width: 30 + (i % 4 === 0 ? 30 : 0),
              background: on ? col : `${DIM}55`, boxShadow: on ? `0 0 10px ${col}` : "none",
            }} />
          );
        })}
      </div>
    </>
  );
};

// ---------- Vòng radar, khung khóa mục tiêu, nhãn trung tâm ----------

// Các đoạn cung ngắt quãng, sinh một lần theo seed cố định
const SEGMENTS = (() => {
  const out: [number, number][] = [];
  let a = 0;
  for (let i = 0; a < 360 && i < 40; i++) {
    const len = 6 + random(`seg-l-${i}`) * 34;
    out.push([a, Math.min(359.9, a + len)]);
    a += len + 4 + random(`seg-g-${i}`) * 12;
  }
  return out;
})();
const BLIPS = Array.from({ length: 7 }, (_, i) => ({
  ang: random(`blip-a-${i}`) * 360, r: 0.25 + random(`blip-r-${i}`) * 0.6,
}));

const arcPath = (r: number, a0: number, a1: number) => {
  const p = (a: number) => [CX + r * Math.cos((a - 90) * Math.PI / 180), CY + r * Math.sin((a - 90) * Math.PI / 180)];
  const [x0, y0] = p(a0);
  const [x1, y1] = p(a1);
  return `M${x0} ${y0} A${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1} ${y1}`;
};

const Scope = ({ frame, lockF, label, isStat, energy }: {
  frame: number; lockF: number; label: string; isStat: boolean; energy: number;
}) => {
  const locked = frame >= lockF;
  const col = locked ? ORANGE : CYAN;
  const sinceLock = frame - lockF;
  const rings = [R, R - 30, R - 95, R * 0.42].map((r, i) => ({ r, p: draw(frame, i * 4, 16) }));
  const tickP = draw(frame, 6, 18);
  const spin = frame * 0.4;
  const sweep = frame * 6; // 180°/giây
  const radarOn = interpolate(frame, [14, 22], [0, 1], CLAMP);

  // Khung khóa: co từ 1.4 về 1.0 trong 8 frame, kiểu ra nhanh vào chậm
  const k = locked ? interpolate(sinceLock, [0, 8], [1.4, 1], { ...CLAMP, easing: outC }) : 1.4;
  const hs = 190 * k;
  const arm = 46;
  // Sóng cảnh báo lan ra từ tâm khi khóa
  const wave = locked ? interpolate(sinceLock, [0, 22], [0, 1100], { ...CLAMP, easing: outC }) : 0;
  const waveA = locked ? interpolate(sinceLock, [0, 22], [0.9, 0], CLAMP) : 0;
  const flash = locked ? interpolate(sinceLock, [0, 4], [0.35, 0], CLAMP) : 0;

  const value = isStat ? roll(frame, lockF, label, "stat", 5) : typed(frame, lockF, label, 1.5);
  const len = Array.from(label).length;
  const fontSize = isStat ? 120 : len <= 8 ? 84 : len <= 16 ? 62 : 46;
  const alertBlink = locked && (sinceLock > 12 || Math.floor(sinceLock / 2) % 2 === 0);
  // Tách kênh màu mạnh lúc khóa rồi dịu lại
  const ca = locked ? interpolate(sinceLock, [0, 10], [8, 1.5], CLAMP) : 1.5;

  return (
    <AbsoluteFill>
      {/* Vệt quét radar: conic-gradient xoay theo frame, cắt tròn */}
      <div style={{
        position: "absolute", left: CX - (R - 30), top: CY - (R - 30), width: 2 * (R - 30), height: 2 * (R - 30),
        borderRadius: "50%", opacity: radarOn * (locked ? 0.5 : 1),
        background: `conic-gradient(from ${sweep - 100}deg, transparent 0deg, ${col}55 100deg, transparent 100.5deg)`,
      }} />
      <svg width={1080} height={1920} style={{ position: "absolute", filter: `drop-shadow(0 0 6px ${col})` }}>
        {rings.map(({ r, p }, i) => {
          const c = 2 * Math.PI * r;
          return (
            <circle key={i} cx={CX} cy={CY} r={r} fill="none" stroke={i === 2 ? DIM : col}
              strokeWidth={i === 0 ? 3 : 1.5} strokeDasharray={c} strokeDashoffset={c * (1 - p)}
              transform={`rotate(-90 ${CX} ${CY})`} />
          );
        })}
        {/* Vòng vạch chia xoay chậm */}
        <g transform={`rotate(${spin} ${CX} ${CY})`}>
          {Array.from({ length: 120 }, (_, i) => {
            if (i / 120 > tickP) return null;
            const a = (i * 3 - 90) * Math.PI / 180;
            const big = i % 10 === 0;
            const l = big ? 18 : i % 5 === 0 ? 11 : 6;
            const r0 = R + 8;
            return (
              <line key={i} x1={CX + r0 * Math.cos(a)} y1={CY + r0 * Math.sin(a)}
                x2={CX + (r0 + l) * Math.cos(a)} y2={CY + (r0 + l) * Math.sin(a)}
                stroke={big ? col : DIM} strokeWidth={big ? 2 : 1} />
            );
          })}
        </g>
        {/* Cung ngắt quãng xoay ngược chiều */}
        <g transform={`rotate(${-spin * 1.8} ${CX} ${CY})`} opacity={draw(frame, 10, 12)}>
          {SEGMENTS.map(([a0, a1], i) => (
            <path key={i} d={arcPath(R - 55, a0, a1)} fill="none" stroke={col} strokeWidth={i % 3 === 0 ? 6 : 2} />
          ))}
        </g>
        {/* Tâm ngắm */}
        <g stroke={DIM} strokeWidth={1} opacity={draw(frame, 12, 10)}>
          <line x1={CX - R + 30} y1={CY} x2={CX + R - 30} y2={CY} />
          <line x1={CX} y1={CY - R + 30} x2={CX} y2={CY + R - 30} />
        </g>
        {/* Điểm sáng: bừng lên khi vệt quét đi qua rồi tắt dần */}
        {radarOn > 0 ? BLIPS.map((b, i) => {
          const diff = (((sweep - b.ang) % 360) + 360) % 360;
          const a = Math.exp(-diff / 70) * radarOn;
          const rad = (b.ang - 90) * Math.PI / 180;
          return <circle key={i} cx={CX + Math.cos(rad) * (R - 30) * b.r} cy={CY + Math.sin(rad) * (R - 30) * b.r}
            r={5 + 3 * a} fill={col} opacity={a} />;
        }) : null}
        {/* Khung khóa 4 góc */}
        {locked ? (
          <g stroke={col} strokeWidth={5} fill="none">
            {[[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([sx, sy], i) => {
              const x = CX + sx * hs;
              const y = CY + sy * hs * 0.62;
              return <path key={i} d={`M${x} ${y - sy * arm} L${x} ${y} L${x - sx * arm} ${y}`} />;
            })}
          </g>
        ) : null}
        {waveA > 0 ? <circle cx={CX} cy={CY} r={wave} fill="none" stroke={ORANGE} strokeWidth={6} opacity={waveA} /> : null}
        {/* Vòng thở theo giọng đọc */}
        <circle cx={CX} cy={CY} r={R * 0.42 + 22 * energy} fill="none" stroke={col} strokeWidth={1} opacity={0.5 * energy} />
      </svg>
      {value ? (
        <div style={{
          position: "absolute", left: CX - 230, width: 460, top: CY, transform: "translateY(-50%)",
          textAlign: "center", fontFamily: isStat ? MONO : FONT, fontWeight: isStat ? 700 : 800, fontSize,
          lineHeight: 1.1, color: "#fff4ea",
          textShadow: `${ca}px 0 #ff2d6f, ${-ca}px 0 #22e4ff, 0 0 24px ${col}`,
        }}>
          {value}
        </div>
      ) : null}
      <div style={{
        position: "absolute", left: 0, right: 0, top: CY + R + 34, textAlign: "center",
        fontFamily: MONO, fontWeight: 700, fontSize: 30, letterSpacing: 6, color: col,
        opacity: locked ? (alertBlink ? 1 : 0.2) : draw(frame, 16, 8) * 0.8,
      }}>
        {locked ? "▲ ĐÃ KHÓA MỤC TIÊU ▲" : `ĐANG QUÉT · ${pad((frame * 7) % 360, 3)}°`}
      </div>
      {flash > 0 ? <AbsoluteFill style={{ background: ORANGE, opacity: flash, mixBlendMode: "screen" }} /> : null}
    </AbsoluteFill>
  );
};

// ---------- Hàng từ khóa: gõ ra đúng lúc được đọc, kèm % khớp ----------

const KeywordRows = ({ keywords, starts, frame, col }: {
  keywords: string[]; starts: number[]; frame: number; col: string;
}) => (
  <div style={{ position: "absolute", top: CY + R + 90, left: 90, right: 90 }}>
    {keywords.map((kw, i) => {
      const f0 = starts[i];
      if (frame < f0) return <div key={i} style={{ height: 62 }} />;
      const line = draw(frame, f0, 8);
      const match = (90 + random(`kw-m-${kw}`) * 9.9).toFixed(1) + "%";
      return (
        <div key={i} style={{
          position: "relative", height: 54, marginBottom: 8, display: "flex", alignItems: "center",
          justifyContent: "space-between", fontFamily: MONO, fontSize: 30, color: "#e8fdff",
        }}>
          <div style={{ position: "absolute", left: 0, bottom: 0, height: 2, width: `${line * 100}%`, background: col }} />
          <span><span style={{ color: col }}>{"> "}</span>{typed(frame, f0 + 2, kw.toUpperCase(), 1.6)}</span>
          <span style={{ color: col, fontSize: 24 }}>KHỚP {roll(frame, f0 + 4, match, `kw-${i}`)}</span>
        </div>
      );
    })}
  </div>
);

// ---------- Panel đo tín hiệu ở đáy khung: sparkline cuộn + tiến độ phân tích ----------

const Telemetry = ({ frame, frames, col, energy, index }: {
  frame: number; frames: number; col: string; energy: number; index: number;
}) => {
  const p = draw(frame, 18, 16);
  const W = 900;
  const H = 120;
  const n = 60;
  // Sparkline cuộn sang trái: mỗi điểm là nhiễu cố định theo chỉ số tuyệt đối, cộng mức giọng đọc hiện tại ở đầu phải
  const shift = Math.floor(frame / 2);
  const pts = Array.from({ length: n }, (_, i) => {
    const k = shift + i;
    const base = 0.35 + 0.3 * Math.sin(k * 0.21 + index) + 0.25 * (random(`tel-${index}-${k}`) - 0.5);
    const v = i === n - 1 ? Math.max(base, energy) : base;
    return `${(i / (n - 1)) * W},${H - Math.max(0.04, Math.min(0.96, v)) * H}`;
  }).join(" ");
  const prog = Math.min(1, frame / Math.max(1, frames));
  const pct = (prog * 100).toFixed(1);
  return (
    <div style={{ position: "absolute", left: 90, right: 90, top: 1590, opacity: p }}>
      <div style={{
        display: "flex", justifyContent: "space-between", fontFamily: MONO, fontSize: 22, letterSpacing: 3,
        color: DIM, marginBottom: 10,
      }}>
        <span>TÍN HIỆU · KÊNH {pad(index + 1, 2)}</span>
        <span style={{ color: col }}>{(energy * 100).toFixed(0).padStart(3, "0")} dB*</span>
      </div>
      <svg width={W} height={H} style={{ display: "block", border: `1px solid ${DIM}`, background: `${col}0d` }}>
        {[0.25, 0.5, 0.75].map((y) => (
          <line key={y} x1={0} x2={W} y1={H * y} y2={H * y} stroke={DIM} strokeWidth={1} strokeDasharray="4 8" />
        ))}
        <polyline points={pts} fill="none" stroke={col} strokeWidth={2.5}
          style={{ filter: `drop-shadow(0 0 4px ${col})` }} />
      </svg>
      <div style={{ marginTop: 18, height: 10, background: `${DIM}55`, position: "relative" }}>
        <div style={{ width: `${prog * 100}%`, height: "100%", background: col, boxShadow: `0 0 10px ${col}` }} />
      </div>
      <div style={{
        marginTop: 8, display: "flex", justifyContent: "space-between",
        fontFamily: MONO, fontSize: 20, letterSpacing: 2, color: DIM,
      }}>
        <span>PHÂN TÍCH</span>
        <span style={{ color: col }}>{pct}%</span>
      </div>
    </div>
  );
};
