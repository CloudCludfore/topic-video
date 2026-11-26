import { useVideoConfig } from "remotion";
import { findStatStart, formatStat, parseStat } from "./Effects";
import { type Page, findKeywordStart } from "./Shared";
import type { ChapterColors } from "./Shell";
import type { SceneData } from "./types";

// Phần dùng chung của các template port từ mg-styles-15: mốc thời gian từ khóa/con số, đếm số, thanh chương nền sáng.

export type SceneProps = { scene: SceneData; index: number; frames: number };

export type Beats = { keywords: string[]; kwStarts: number[]; statF: number | null };

/** Từ khóa (tối đa `max`) và frame chúng được đọc; con số và frame nó được đọc (đoán theo tỉ lệ cảnh nếu không khớp). */
export const useBeats = (scene: SceneData, frames: number, max = 3): Beats => {
  const { fps } = useVideoConfig();
  const keywords = (scene.keywords ?? []).map((k) => k.trim()).filter(Boolean).slice(0, max);
  const kwStarts = keywords.map((k, i) => {
    const s = findKeywordStart(scene.cues, k);
    return s != null ? Math.round(s * fps) : Math.round((frames * (i + 1)) / (keywords.length + 1));
  });
  const statAt = scene.stat ? findStatStart(scene.cues, scene.stat) : null;
  const statF = scene.stat ? (statAt != null ? Math.round(statAt * fps) : Math.round(frames * 0.4)) : null;
  return { keywords, kwStarts, statF };
};

/** Con số đang đếm ở tiến độ p (0..1); không đọc được số thì trả nguyên văn. */
export const countUp = (stat: string, p: number) => {
  const parsed = parseStat(stat);
  return parsed && Number.isFinite(parsed.value) ? formatStat(parsed, parsed.value * p) : stat;
};

/** Từ thứ i của trang phụ đề có đang được đọc ở giây t không. */
export const isActive = (page: Page, i: number, t: number) =>
  t >= page.words[i].start && (i === page.words.length - 1 || t < page.words[i + 1].start);

/** Cỡ chữ để chuỗi vừa bề rộng `width` (ước lượng mỗi ký tự rộng `ratio` em), không vượt `max`. */
export const fitSize = (text: string, width: number, max: number, ratio = 0.6) =>
  Math.min(max, width / Math.max(1, Array.from(text).length * ratio));

/** Thanh chương cho template nền sáng: rãnh mờ màu mực, chương hiện tại màu nhấn, không glow. */
export const lightChapter = (ink: string, current: string, paper: string, num: string, radius = 5): ChapterColors => ({
  track: `${ink}26`, done: ink, current, glow: false, labelBg: ink, labelText: paper, labelNum: num, radius,
});

/** Đổi sáng/tối một màu hex (f < 1 tối đi, f > 1 sáng lên). */
export const shade = (hex: string, f: number) => {
  const n = parseInt(hex.slice(1), 16);
  const ch = (v: number) => Math.round(Math.max(0, Math.min(255, f > 1 ? v + (255 - v) * (f - 1) : v * f)));
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map(ch);
  return `#${((1 << 24) | (r << 16) | (g << 8) | b).toString(16).slice(1)}`;
};

export const isDark = (hex: string) => {
  const n = parseInt(hex.slice(1), 16);
  return 0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255) < 140;
};

// ---------- Đường vẽ dần (line-art, cel) ----------

export type Pt = [number, number];

/** Phần đầu của đường gấp khúc ứng với tiến độ p (0..1); điểm cuối là đầu bút. */
export const partial = (pts: Pt[], p: number): Pt[] => {
  if (p <= 0 || pts.length < 2) return [];
  const seg: number[] = [];
  let total = 0;
  for (let i = 1; i < pts.length; i++) {
    const d = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    seg.push(d);
    total += d;
  }
  let left = total * Math.min(p, 1);
  const out: Pt[] = [pts[0]];
  for (let i = 1; i < pts.length; i++) {
    if (left >= seg[i - 1]) {
      out.push(pts[i]);
      left -= seg[i - 1];
    } else {
      const k = seg[i - 1] ? left / seg[i - 1] : 0;
      out.push([pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * k, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * k]);
      break;
    }
  }
  return out;
};

export const ptsD = (pts: Pt[], close = false) =>
  pts.length ? `M${pts.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(" L")}${close ? " Z" : ""}` : "";

/** Đa giác đều/vòng tròn dưới dạng điểm (n điểm, khép kín). */
export const ring = (cx: number, cy: number, r: number, n = 72, start = -Math.PI / 2): Pt[] =>
  Array.from({ length: n + 1 }, (_, i) => {
    const a = start + (i / n) * Math.PI * 2;
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  });
