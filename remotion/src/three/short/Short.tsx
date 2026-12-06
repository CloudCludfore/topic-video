// Bài thử Short đầy đủ: 23 shot chạy qua Engine chung + âm thanh mix + phụ đề HTML (pipeline thật thì ffmpeg ghép).
// Dữ liệu ngoài (public dir): mix.m4a, caps.json (từ captions.ass của project robo).
import { useEffect, useState } from "react";
import { AbsoluteFill, Audio, cancelRender, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Engine } from "../Engine";
import { SHOTS } from "./shots";

const NAMED = SHOTS.map((s, i) => ({ ...s, id: `s${String(i + 1).padStart(2, "0")}` }));

type Cap = { a: number; b: number; s: [string, boolean][] };

const Captions = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const [caps, setCaps] = useState<Cap[] | null>(null);
  const [handle] = useState(() => delayRender("caps.json"));
  useEffect(() => {
    fetch(staticFile("caps.json"))
      .then((r) => r.json())
      .then((j) => {
        setCaps(j);
        continueRender(handle);
      })
      .catch((e) => cancelRender(e));
  }, [handle]);
  if (!caps) return null;
  const t = frame / fps;
  const c = caps.find((x) => t >= x.a && t < x.b);
  if (!c) return null;
  const k = Math.min(1, (t - c.a) / 0.08);
  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          top: 853,
          left: 27,
          right: 27,
          transform: `translateY(-50%) scale(${0.8 + 0.2 * k})`,
          textAlign: "center",
          fontFamily: '"Segoe UI Black", "Segoe UI", Arial',
          fontWeight: 900,
          fontSize: 96,
          lineHeight: 1.05,
          WebkitTextStroke: "16px #000",
          paintOrder: "stroke fill",
          textShadow: "0 6px 0 rgba(0,0,0,0.45)",
        }}
      >
        {c.s.map(([txt, red], i) => (
          <span key={i} style={{ color: red ? "#ff2b2b" : "#ffffff" }}>
            {txt}
          </span>
        ))}
      </div>
    </AbsoluteFill>
  );
};

export const ThreeShort = () => (
  <AbsoluteFill>
    <Engine shots={NAMED} />
    <Captions />
    <Audio src={staticFile("mix.m4a")} />
  </AbsoluteFill>
);
