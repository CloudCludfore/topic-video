// 23 shot của "Chuyện nhà Bá Thước #1", chép theo shotlist.md của video_20261129_1121 (toạ độ Blender, thời gian tuyệt đối).
import type { ReactNode } from "react";
import { B, Box, R, type V3, clamp01, lerp, smooth } from "../kit";
import type { Pose } from "../Roblox";
import { BaThuoc, Bi, Bo, CoGiao, Me, Notebook, OngBay, Sweat, Villager } from "./cast";
import {
  BookTower, BroomHead, Confetti, Crumbs, DustPuffs, GiantPencil, JuiceBox, Paper, PopText, QMark, RainCloud, Rays, Sparkles,
  Star, Sunglasses, Zzz, flutter, pop, shake,
} from "./props";
import { Bep, BepLights, Nha, NhaLights, Truong, TruongLights, Xom, XomLights } from "./sets";

type BV = [number, number, number];
export type Cam = { p0: BV; p1: BV; g0: BV; g1: BV; lens: number; orbit?: { c: BV; r: number; a0: number; a1: number; z0: number; z1: number } };
export type Shot = { a: number; b: number; cam: Cam; shake?: (t: number) => V3; render: (t: number) => ReactNode };

const wave = (t: number, frames: number, amp: number, ph = 0) => flutter(t, frames, amp, ph);
const ramp = (t: number, t0: number, t1: number) => smooth((t - t0) / (t1 - t0));
const write = (t: number, ph = 0): Pose => ({
  armR: [R(-62) + wave(t, 6, R(15), ph), 0, R(-8)],
  armL: [R(-48), 0, R(10)],
  head: [R(18), 0, 0],
});

// ---------- cảnh mở/kết dùng chung (s01 = s23) ----------
const Opening = ({ t }: { t: number }) => (
  <>
    <NhaLights />
    <Nha hour={3} />
    <Bo at={[-0.8, 1.2]} sit={0.8} pose={write(t)} />
    <Me at={[0.8, 1.2]} sit={0.8} pose={write(t, 2)} wobble={wave(t, 40, R(6))} />
    <Notebook pos={B(-0.8, 0.35, 1.64)} open />
    <Notebook pos={B(0.8, 0.35, 1.64)} open />
    <BookTower pos={B(0, -0.15, 1.6)} />
    <Sweat t={t} pos={B(-0.8, 0.9, 3.9)} />
    <Sweat t={t} pos={B(0.8, 0.9, 3.9)} seed={0.5} />
    <Lying t={t} />
  </>
);

/** Bá Thước nằm dài trên sofa, đeo kính râm, cầm hộp nước, gác chân. */
const Lying = ({ t }: { t: number }) => (
  <group position={B(-1.0, 4.75, 1.45)} rotation={[0, Math.PI / 2, 0]}>
    <group rotation={[-Math.PI / 2, 0, 0]}>
      <BaThuoc
        at={[0, 0]}
        ruler={false}
        pose={{ armR: [R(-35), 0, R(-15)], armL: [R(-170), 0, R(25)], legR: [R(-35), 0, 0], legL: [R(-8), 0, R(6)], head: [R(-25) + wave(t, 30, R(4)), 0, 0] }}
        head={<Sunglasses />}
        handR={<JuiceBox />}
      />
    </group>
  </group>
);

const opening = (a: number, b: number, cam: Cam): Shot => ({ a, b, cam, render: (t) => <Opening t={t} /> });

const walk = (t: number, speed = 1): Pose => {
  const s = Math.sin(t * Math.PI * 2 * speed);
  return { legL: [s * R(30), 0, 0], legR: [-s * R(30), 0, 0], armL: [-s * R(25), 0, 0], armR: [s * R(25), 0, 0] };
};

/** Toạ độ bàn tay (three) khi tay giơ theo góc x, cho nhân vật đứng ở (bx, by), scale 1, nhìn về -Y Blender. */
const handAt = (bx: number, by: number, angX: number, rootZ = 0, side = 0): V3 => {
  const [x, , z] = B(bx, by, 0);
  return [x + side, rootZ + 3.95 - 2 * Math.cos(angX), z - 2 * Math.sin(angX)];
};

export const SHOTS: Shot[] = [
  // 1
  opening(0, 1.64, { p0: [0.5, -6.8, 4.4], p1: [0.2, -5.9, 4.2], g0: [-0.2, 2.5, 2.7], g1: [-0.2, 2.5, 2.7], lens: 24 }),
  // 2 — cận bố mẹ; mẹ đẩy vở sang chồng "XONG", bố lật trang
  {
    a: 1.64,
    b: 4.0,
    cam: { p0: [1.4, -3.8, 3.7], p1: [1.0, -3.2, 3.6], g0: [0, 1.2, 3.0], g1: [0, 1.2, 3.0], lens: 32 },
    render: (t) => {
      const push = ramp(t, 2.6, 2.9);
      const flip = ramp(t, 3.3, 3.55);
      return (
        <>
          <Opening t={t} />
          <Notebook pos={B(0.8 + push * 0.6, 0.35 - push * 0.2, 1.64 + 0.08 + push * 0.24)} color="#2f86e0" />
          {push > 0.9 && (
            <>
              <Notebook pos={B(1.4, 0.15, 1.66)} />
              <Notebook pos={B(1.42, 0.13, 1.74)} />
            </>
          )}
          <group position={B(-0.8 - 0.0, 0.35, 1.7)} rotation={[0, 0, Math.PI * flip]}>
            <Box size={[0.33, 0.01, 0.46]} pos={[-0.17, 0, 0]} color="#ffffff" r={0} />
          </group>
          <Sweat t={t * 1.6} pos={B(-0.9, 0.8, 4.0)} seed={0.2} />
        </>
      );
    },
  },
  // 3 — Bá Thước đi vào, đập tờ đề xuống bàn
  {
    a: 4.0,
    b: 5.9,
    cam: { p0: [-1.5, -5.5, 2.4], p1: [-0.8, -5.0, 2.6], g0: [0, 0.5, 2.6], g1: [0, 0.5, 2.6], lens: 28 },
    shake: (t) => shake(t, 5.3, 5.6, 0.12),
    render: (t) => {
      const w = ramp(t, 4.0, 5.0);
      const x = lerp(-3.5, -1.9, w);
      const slam = ramp(t, 5.05, 5.3);
      const lean = ramp(t, 5.3, 5.55) * R(12);
      const arm = t < 5.05 ? R(-150) : lerp(R(-150), R(-70), slam);
      const hand = handAt(x, -0.6, arm, 0, 0);
      const onDesk = t >= 5.3;
      return (
        <>
          <NhaLights />
          <Nha hour={3} stools={false} />
          <Bo at={[-1.2, 1.6]} pose={{ torso: [lean, 0, 0], head: [lean * 0.5, 0, 0] }} />
          <Me at={[1.2, 1.6]} pose={{ torso: [lean, 0, 0], head: [lean * 0.5, 0, 0] }} wobble={wave(t, 40, R(6))} />
          <BaThuoc
            at={[x, -0.6]}
            rotz={90}
            pose={{ ...(w < 1 ? walk(t, 1.5) : {}), armL: [arm, 0, R(-10)] }}
          />
          {onDesk ? (
            <Paper kind="de" pos={B(0, 0.2, 1.62)} w={1.2} />
          ) : (
            <Paper kind="de" pos={[hand[0] * 0.8 + 0.25, hand[1] * 0.8 + 0.2, -0.6 + 0.3]} rot={[R(-60), 0, 0]} w={1.2} />
          )}
          <DustPuffs t={t} t0={5.3} pos={B(0, 0.2, 1.62)} />
        </>
      );
    },
  },
  // 4 — nhìn xuống tờ đề; bố mẹ chồm vào
  {
    a: 5.9,
    b: 8.1,
    cam: { p0: [0, -2.0, 5.0], p1: [0, -1.6, 4.4], g0: [0, 0.2, 1.65], g1: [0, 0.3, 1.65], lens: 30 },
    render: (t) => {
      const lean = ramp(t, 6.8, 7.3) * R(35);
      return (
        <>
          <NhaLights />
          <Nha hour={3} stools={false} />
          <Paper kind="de" pos={B(0, 0.3, 1.62)} />
          <group position={B(1.15, 0.2, 1.65)} rotation={[-Math.PI / 2, 0, R(80)]}>
            <group rotation={[Math.PI / 2, 0, 0]}>
              <Box size={[0.4, 0.06, 2.4]} color="#e8c27a" r={0.02} />
            </group>
          </group>
          <Bo at={[-0.7, 1.3]} pose={{ torso: [lean, 0, 0], head: [R(10), 0, 0] }} flow={-lean} />
          <Me at={[0.7, 1.3]} pose={{ torso: [lean, 0, 0], head: [R(10), 0, 0] }} wobble={wave(t, 20, R(10))} />
        </>
      );
    },
  },
  // 5 — Bố "trùm cuối": áo choàng, khoanh tay, tia đỏ
  {
    a: 8.1,
    b: 10.32,
    cam: { p0: [0.6, -5.0, 1.2], p1: [0.3, -4.2, 1.5], g0: [0, 0, 4.0], g1: [0, 0, 4.3], lens: 26 },
    shake: (t) => shake(t, 9.6, 9.8, 0.18),
    render: (t) => {
      const k = ramp(t, 8.4, 8.7);
      return (
        <>
          <NhaLights />
          <pointLight position={B(0, 2.5, 4.5)} intensity={40} color="#ff2a2a" distance={10} />
          <Nha hour={3} desk={false} stools={false} />
          <Rays t={t} pos={B(0, 1.4, 4.6)} />
          <Bo
            at={[0, 0.5]}
            cape
            sway={Math.abs(wave(t, 24, R(12)))}
            flow={Math.abs(wave(t, 24, R(8), 1))}
            pose={{ armL: [R(-80) * k, 0, R(-52) * k], armR: [R(-80) * k, 0, R(52) * k], head: [R(-5), 0, 0] }}
          />
          <BaThuoc at={[1.8, -2.2]} rotz={180} pose={{ head: [R(-22), 0, 0] }} />
        </>
      );
    },
  },
  // 6 — "5 PHÚT!"
  {
    a: 10.32,
    b: 11.83,
    cam: { p0: [-0.8, -6.0, 3.6], p1: [-0.4, -5.4, 3.8], g0: [0, 0.5, 4.2], g1: [0, 0.5, 4.2], lens: 30 },
    render: (t) => {
      const k = ramp(t, 10.35, 10.55);
      const s = pop(t, 10.6, 0.3);
      return (
        <>
          <NhaLights />
          <Nha hour={3} desk={false} stools={false} />
          <Bo at={[0, 0.5]} cape sway={Math.abs(wave(t, 24, R(10)))} pose={{ armR: [R(-100) * k, 0, R(-8)] }} />
          <Me at={[3, 3]} rotz={-15} pose={{ armL: [0, 0, R(28)], armR: [0, 0, R(-28)] }} wobble={wave(t, 40, R(6))} />
          <group rotation={[0, 0, wave(t, 20, R(4))]}>
            <PopText lines={["5 PHÚT!"]} pos={B(-0.55, -1.6, 5.4)} s={s} w={2.6} h={1.0} />
          </group>
        </>
      );
    },
  },
  // 7 — nối 3 cán chổi thành bút chì khổng lồ
  {
    a: 11.83,
    b: 14.67,
    cam: { p0: [0, -9.5, 3.4], p1: [0, -8.5, 3.6], g0: [0, 0.3, 3.2], g1: [0, 0.3, 3.2], lens: 26 },
    render: (t) => {
      const joins = [12.6, 13.0, 13.4];
      const parts = joins.filter((j) => t >= j).length;
      const flying = joins.findIndex((j) => t < j && t > j - 0.35);
      const cover = pop(t, 13.8, 0.3);
      const center = B(0, -0.75, 3.2);
      return (
        <>
          <NhaLights />
          <Nha hour={3} desk={false} stools={false} />
          <Bo at={[0, 0.5]} cape sway={Math.abs(wave(t, 24, R(10)))} pose={{ armL: [R(-70), 0, R(-25)], armR: [R(-70), 0, R(25)] }} />
          <group position={center}>
            <GiantPencil parts={parts} cover={Math.min(cover, 1)} />
            {flying >= 0 && (
              <mesh
                position={[-2 + flying * 2 + lerp(-5, 0, ramp(t, joins[flying] - 0.35, joins[flying])), lerp(3, 0, ramp(t, joins[flying] - 0.35, joins[flying])), 0]}
                rotation={[0, 0, Math.PI / 2 + t * 6]}
              >
                <cylinderGeometry args={[0.09, 0.09, 1.96, 10]} />
                <meshStandardMaterial color="#a0682f" />
              </mesh>
            )}
          </group>
          {joins.map((j, i) =>
            t >= j ? (
              <BroomHead key={i} pos={B(-1.6 + i * 1.4, -1.0 - i * 0.2, Math.max(0.3, 3.0 - (t - j) * 8))} rot={[0, 0, t >= j + 0.3 ? R(90) : 0]} />
            ) : null,
          )}
          {joins.map((j, i) => (
            <Sparkles key={i} t={t} t0={j} pos={[center[0] - 1 + i, center[1], center[2]]} n={8} r={0.6} />
          ))}
          <Sparkles t={t} t0={13.8} pos={center} n={18} r={2.2} />
          <BaThuoc at={[2.6, -0.5]} rotz={-15} pose={{ armL: [R(-45), 0, R(-15)], armR: [R(-45), 0, R(15)] }} handR={<Notebook pos={[0.3, 0, 0.2]} rot={[R(80), 0, 0]} />} />
        </>
      );
    },
  },
  // 8 — giơ bút, chạm quạt
  {
    a: 14.67,
    b: 16.17,
    cam: { p0: [1.5, -5.5, 1.6], p1: [1.2, -5.0, 1.8], g0: [0, 0.5, 4.6], g1: [0, 0.5, 5.8], lens: 22 },
    render: (t) => {
      const k = ramp(t, 14.7, 15.8);
      const ang = lerp(R(-70), R(-160), k);
      const hand = handAt(0, 0.5, ang);
      const tilt = lerp(0, R(42), k);
      return (
        <>
          <NhaLights />
          <Nha hour={3} desk={false} stools={false} fan={t * Math.PI * 2} />
          <Bo at={[0, 0.5]} cape sway={Math.abs(wave(t, 24, R(10)))} pose={{ armL: [ang, 0, R(-20)], armR: [ang, 0, R(20)] }} />
          <group position={hand} rotation={[0, 0, tilt]}>
            <group position={[1.2, 0, 0]}>
              <GiantPencil />
            </group>
          </group>
          <Sparkles t={t} t0={16.0} pos={B(3.0, 0.5, 6.9)} n={10} r={0.7} />
        </>
      );
    },
  },
  // 9 — bị quạt quay tít
  {
    a: 16.17,
    b: 18.13,
    cam: { p0: [0, 0, 0], p1: [0, 0, 0], g0: [0, 0.5, 4.0], g1: [0, 0.5, 4.0], lens: 22, orbit: { c: [0, 0.5, 4.0], r: 6.5, a0: -30, a1: 30, z0: 3.0, z1: 3.4 } },
    shake: (t) => shake(t, 16.17, 18.13, 0.12),
    render: (t) => {
      const spin = (t - 16.17) * Math.PI * 2 * 3;
      return (
        <>
          <NhaLights />
          <Nha hour={3} desk={false} stools={false} fan={spin + 16.17 * Math.PI * 2} />
          <group position={B(0, 0.5, 0)} rotation={[0, spin, 0]}>
            {/* bút móc cánh quạt, bố treo lủng lẳng, văng ra ngoài */}
            <group position={[1.4, 6.6, 0]} rotation={[0, 0, R(-35)]}>
              <GiantPencil len={4} />
            </group>
            <group position={[2.6, 0.9, 0]} rotation={[0, 0, R(-38)]}>
              <Bo at={[0, 0]} cape sway={R(70)} flow={R(80)} face="shock" trail={false} hairLen={3.4} rotz={-90} pose={{ armL: [R(-175), 0, 0], armR: [R(-175), 0, 0], legL: [R(-20), 0, R(25)], legR: [R(20), 0, R(-15)] }} />
            </group>
            {Array.from({ length: 20 }, (_, i) => {
              const r = 2 + (i % 4);
              const a = (i / 20) * Math.PI * 2;
              const y = 1 + ((i * 7) % 5);
              return i % 4 === 3 ? (
                <Notebook key={i} pos={[Math.cos(a) * r, y, Math.sin(a) * r]} rot={[i, a, i * 0.5]} />
              ) : (
                <Paper key={i} pos={[Math.cos(a) * r, y, Math.sin(a) * r]} rot={[i, a, i * 0.3]} w={0.7} upright />
              );
            })}
          </group>
          <Me at={[4, 3]} rotz={-20} face="shock" pose={{ torso: [R(40), 0, 0], armL: [R(-160), 0, R(-20)], armR: [R(-160), 0, R(20)] }} wobble={wave(t, 10, R(15))} />
          <BaThuoc at={[-3.5, 2.5]} rotz={20} face="shock" pose={{ torso: [R(40), 0, 0], armL: [R(-160), 0, R(-20)], armR: [R(-160), 0, R(20)] }} />
        </>
      );
    },
  },
  // 10 — 11 giờ đêm, bố vẫn đang tẩy
  {
    a: 18.13,
    b: 20.53,
    cam: { p0: [-1.6, -5.2, 4.6], p1: [-1.0, -4.6, 4.4], g0: [0, 0.6, 3.0], g1: [0, 0.6, 3.0], lens: 28 },
    render: (t) => {
      const amt = ramp(t, 18.13, 20.53);
      return (
        <>
          <NhaLights night />
          <Nha night hour={11} stools={false} />
          <mesh position={B(0, 1.2, 0.4)} castShadow>
            <cylinderGeometry args={[0.35, 0.35, 0.8, 18]} />
            <meshStandardMaterial color="#3fa0ff" />
          </mesh>
          <Bo
            at={[0, 0.95]}
            sit={0.8}
            cape
            sway={R(25)}
            pose={{ armR: [R(-58) + (Math.floor(t * 10) % 2 ? 0.4 : -0.4) * 0.5, 0, R(-20)], armL: [R(-45), 0, R(15)], head: [R(22), 0, R(6)] }}
            handR={<Box size={[0.6, 0.3, 0.35]} pos={[0, -0.1, 0.2]} color="#ff8fc0" r={0.05} />}
          />
          <Paper kind="blank" erase={Math.round(4 + amt * 10)} pos={B(0, -0.1, 1.62)} />
          <Crumbs amount={0.3 + amt} pos={B(0, -0.1, 1.62)} />
          <Crumbs amount={amt} pos={B(0, -1.4, 0)} spread={[2.4, 1.2]} floor />
          <group position={B(-8.2, 2.5, 0)}>
            <group position={[0, 1.6, 0]} rotation={[0, 0, R(80)]}>
              <GiantPencil len={3} />
            </group>
            <group position={[0.3, 4.2, 0.2]} rotation={[0, 0, R(20)]}>
              <GiantPencil len={2.6} parts={1} />
            </group>
          </group>
        </>
      );
    },
  },
  // 11 — mẹ vừa đảo nồi canh vừa vẽ
  {
    a: 20.53,
    b: 22.4,
    cam: { p0: [0.8, -5.0, 3.8], p1: [0.4, -4.4, 3.7], g0: [0, 1.2, 3.0], g1: [0, 1.2, 3.0], lens: 30 },
    render: (t) => {
      const c = ((t * 30) / 20) * Math.PI * 2;
      return (
        <>
          <BepLights />
          <Bep t={t} />
          <Me
            at={[0, 1.8]}
            face="happy"
            wobble={wave(t, 40, R(6))}
            pose={{ armR: [R(-55) + Math.sin(c) * R(8), Math.cos(c) * R(10), R(-28)], armL: [R(-52) + wave(t, 4, R(6)), 0, R(25)], head: [R(10), 0, 0] }}
            handR={
              <mesh position={[0, -0.45, 0]}>
                <cylinderGeometry args={[0.05, 0.05, 1.1, 8]} />
                <meshStandardMaterial color="#c9ced6" metalness={0.8} roughness={0.25} />
              </mesh>
            }
          />
          <Paper kind="chart" n={2} pos={B(1.3, 0.4, 1.95)} w={1.3} />
        </>
      );
    },
  },
  // 12 — sơ đồ cột tự hiện
  {
    a: 22.4,
    b: 23.92,
    cam: { p0: [1.4, -1.0, 4.0], p1: [1.3, -0.7, 3.6], g0: [1.3, 0.4, 1.95], g1: [1.3, 0.4, 1.95], lens: 30 },
    render: (t) => {
      const cols = ["#3fd0ff", "#ffd23a", "#ff4d6d", "#7be06a", "#b07bff", "#ff9a1f"];
      const hs = [0.3, 0.5, 0.4, 0.6, 0.25, 0.55];
      return (
        <>
          <BepLights />
          <Bep t={t} />
          <Me at={[0.3, 1.8]} face="happy" wobble={wave(t, 40, R(6))} pose={{ armL: [R(-60), 0, R(25)], head: [R(25), 0, 0] }} />
          <Paper kind="chart" n={0} pos={B(1.3, 0.4, 1.95)} w={1.3} />
          {cols.map((col, i) => {
            const s = pop(t, 22.6 + i * 0.16, 0.2);
            if (s <= 0) return null;
            return (
              <group key={i} position={B(1.3 - 0.42 + i * 0.16, 0.42, 1.955)}>
                <Box size={[0.1, hs[i] * s, 0.1]} pos={[0, (hs[i] * s) / 2, 0]} color={col} r={0.01} />
              </group>
            );
          })}
          <Sparkles t={t} t0={23.5} pos={B(1.3, 0.4, 2.3)} n={16} r={0.8} />
        </>
      );
    },
  },
  // 13 — nửa đêm, giấy bố chỉ có một cột điện
  {
    a: 23.92,
    b: 26.92,
    cam: { p0: [0.4, -3.8, 4.2], p1: [0.1, -1.6, 3.0], g0: [0, 0.4, 2.4], g1: [0, -0.3, 1.65], lens: 30 },
    render: (t) => (
      <>
        <NhaLights night />
        <Nha night hour={12} stools={false} />
        <mesh position={B(0, 1.2, 0.4)}>
          <cylinderGeometry args={[0.35, 0.35, 0.8, 18]} />
          <meshStandardMaterial color="#3fa0ff" />
        </mesh>
        <Bo at={[0, 1.15]} sit={0.8} cape sway={R(30)} face="sleep" hairLen={1.4} trail={false} pose={{ torso: [R(42), 0, 0], armL: [R(-95), 0, R(-10)], armR: [R(-95), 0, R(10)], head: [R(-10), 0, R(10)] }} />
        <Zzz t={t} pos={B(0.6, 0.2, 3.6)} size={0.8} />
        <Paper kind="pole" erase={14} pos={B(0, -0.35, 1.62)} />
        <Crumbs amount={1} pos={B(0.2, -0.2, 1.62)} />
        <Crumbs amount={1} pos={B(0, -1.4, 0)} spread={[3, 1.4]} floor />
        <group position={B(1.5, -2.2, 0.25)} rotation={[0, R(15), 0]}>
          <group rotation={[(t - 24) * 0.6, 0, 0]}>
            <GiantPencil />
          </group>
        </group>
      </>
    ),
  },
  // 14 — cô giáo lê bước vào lớp
  {
    a: 26.92,
    b: 28.5,
    cam: { p0: [5, 7.2, 4.6], p1: [4.2, 7.0, 4.4], g0: [0, 0, 2.5], g1: [0, 1, 2.6], lens: 24 },
    render: (t) => {
      const w = ramp(t, 26.92, 28.5);
      return (
        <>
          <TruongLights />
          <Truong />
          <Classroom t={t} />
          <CoGiao
            at={[lerp(7, 1.5, w), lerp(5, 4.8, w)]}
            rotz={90}
            pose={{ ...walk(t, 0.8), armL: [R(-80), 0, R(-25)], armR: [R(-80), 0, R(25)], head: [R(12), 0, 0] }}
            handL={<Box size={[0.9, 0.4, 0.7]} pos={[-0.7, 0, 0.3]} color="#ffffff" r={0.03} />}
          />
          <Zzz t={t} pos={B(lerp(7, 1.5, w), lerp(5, 4.8, w), 5.6)} size={0.6} />
        </>
      );
    },
  },
  // 15 — cô giáo ngáp, búng bài về phía lớp
  {
    a: 28.5,
    b: 30.08,
    cam: { p0: [0.5, 1.0, 4.4], p1: [0.3, 1.8, 4.3], g0: [0, 4.6, 3.9], g1: [0, 4.6, 3.9], lens: 32 },
    render: (t) => {
      const flicks = [28.9, 29.3, 29.7];
      const fl = flicks.reduce((m, f) => (t >= f - 0.15 && t < f + 0.15 ? 1 : m), 0);
      return (
        <>
          <TruongLights />
          <Truong />
          <CoGiao
            at={[0, 4.6]}
            pose={{ head: [R(-10) + wave(t, 45, R(4)), 0, 0], armR: [lerp(R(-50), R(-95), fl), 0, R(-15)], armL: [R(-80), 0, R(20)] }}
            handL={<Box size={[0.9, 0.4, 0.7]} pos={[-0.5, 0, 0.3]} color="#ffffff" r={0.03} />}
          />
          <Zzz t={t} pos={B(0.6, 4.4, 5.6)} size={0.6} />
          {flicks.map((f, i) => {
            const u = clamp01((t - f) / 0.9);
            if (t < f) return null;
            return (
              <Paper
                key={i}
                kind="blank"
                w={0.8}
                upright
                pos={B(lerp(-0.7, (i - 1) * 1.2, u), lerp(3.8, 1.2, u), lerp(3.6, 4.6, Math.sin(u * Math.PI)) - u * 0.6)}
                rot={[u * 6, u * 4 + i, u * 2]}
              />
            );
          })}
        </>
      );
    },
  },
  // 16 — Mẹ được 10 điểm + sao đỏ
  {
    a: 30.08,
    b: 32.6,
    cam: { p0: [3.2, 4.6, 3.6], p1: [3.4, 4.0, 3.5], g0: [3.6, 1.0, 3.3], g1: [3.6, 1.0, 3.3], lens: 30 },
    render: (t) => {
      const up = ramp(t, 30.1, 30.5);
      const s = pop(t, 31.6, 0.35);
      return (
        <>
          <TruongLights />
          <Truong />
          <Classroom t={t} skip={["me", "bo"]} />
          <Me at={[4.3, 0.1]} rotz={180} sit={0.92} face="happy" wobble={wave(t, 12, R(14))} pose={{ armL: [R(-150) * up, 0, R(-18)], armR: [R(-150) * up, 0, R(18)] }} />
          {up > 0.5 && <Paper kind="ten" upright pos={B(4.3, 1.2, 4.55)} rot={[0, Math.PI, 0]} w={1.3} />}
          <Star pos={B(4.3, 1.2, 5.45)} s={s * 0.4} spin={(t - 31.6) * 3} />
          <Confetti t={t} t0={31.6} pos={B(4.0, 0.8, 3.6)} />
          <Bo at={[2.7, 0.1]} rotz={160} sit={0.92} trail={false} pose={{ armL: [R(-75), 0, wave(t, 8, R(18)) - R(10)], armR: [R(-75), 0, -wave(t, 8, R(18)) + R(10)] }} />
        </>
      );
    },
  },
  // 17 — Bố được 3 điểm, mây mưa
  {
    a: 32.6,
    b: 35.26,
    cam: { p0: [2.4, 4.4, 3.6], p1: [2.6, 3.8, 3.4], g0: [2.7, 1.0, 3.2], g1: [2.7, 1.0, 3.2], lens: 32 },
    render: (t) => (
      <>
        <TruongLights />
        <Truong />
        <Classroom t={t} skip={["me", "bo"]} />
        <Bo at={[2.7, 0.1]} rotz={180} sit={0.92} trail={false} face="shock" pose={{ armL: [R(-150), 0, R(-18)], armR: [R(-150), 0, R(18)], head: [R(8), 0, 0] }} />
        <Paper kind="three" n={t >= 33.8 ? 1 : 0} upright pos={B(2.7, 1.2, 4.55)} rot={[0, Math.PI, 0]} w={1.3} />
        <RainCloud t={t} pos={B(2.7, 0.3, 6.0)} on={ramp(t, 34.2, 34.5)} />
        <Me at={[4.3, 0.1]} rotz={150} sit={0.92} wobble={wave(t, 40, R(6))} pose={{ head: [0, R(-25), 0] }} />
      </>
    ),
  },
  // 18 — Bá Thước lặng lẽ giơ tay
  {
    a: 35.26,
    b: 36.9,
    cam: { p0: [-3.0, 5.5, 3.8], p1: [-3.4, 4.4, 3.6], g0: [-4.0, 0.1, 3.0], g1: [-4.0, 0.1, 3.0], lens: 30 },
    render: (t) => {
      const k = ramp(t, 35.5, 36.3);
      return (
        <>
          <TruongLights />
          <Truong />
          <Classroom t={t} skip={["bt", "bi"]} turn={k} />
          <BaThuoc at={[-4.3, 0.1]} rotz={180} sit={0.92} pose={{ armR: [R(-175) * k, 0, R(-6) * k] }} />
          <Bi at={[-2.7, 0.1]} rotz={180} sit={0.92} pose={{ head: [0, R(-40) * k, 0] }} />
        </>
      );
    },
  },
  // 19 — "Thưa cô, thế ai chấm bài cho cô ạ?"
  {
    a: 36.9,
    b: 39.26,
    cam: { p0: [-4.0, 2.8, 3.2], p1: [-4.1, 2.4, 3.1], g0: [-4.3, 0.1, 2.9], g1: [-4.3, 0.1, 2.9], lens: 34 },
    render: (t) => (
      <>
        <TruongLights />
        <Truong />
        <Classroom t={t} skip={["bt", "bi"]} turn={1} />
        <BaThuoc
          at={[-4.3, 0.1]}
          rotz={180}
          sit={0.92}
          pose={{ armR: [R(-175), 0, R(-6)], armL: [R(-40), 0, R(15)], head: [0, wave(t, 30, R(8)), wave(t, 30, R(6), 1)] }}
          handL={<Notebook pos={[0, 0, 0.3]} rot={[R(70), 0, 0]} />}
        />
        <Bi at={[-2.7, 0.1]} rotz={180} sit={0.92} pose={{ head: [0, R(-40), 0] }} />
        <QMark pos={B(-4.3, 0.1, 5.4)} s={pop(t, 38.5, 0.3) * (1 + wave(t, 12, 0.06))} />
      </>
    ),
  },
  // 20 — cô giáo đứng hình rồi khẽ cười
  {
    a: 39.26,
    b: 41.22,
    cam: { p0: [0.6, 1.4, 4.3], p1: [0.2, 2.4, 4.2], g0: [0, 4.6, 3.9], g1: [0, 4.6, 3.9], lens: 34 },
    render: (t) => {
      const smile = t >= 40.4;
      return (
        <>
          <TruongLights />
          <Truong />
          <CoGiao at={[0, 4.6]} face={smile ? "smile" : "shock"} pose={{ head: [smile ? R(10) : 0, 0, smile ? R(6) : 0], armL: [R(-40), 0, R(10)], armR: [R(-40), 0, R(-10)] }} />
          {Array.from({ length: 6 }, (_, i) => {
            const u = clamp01((t - 39.4 - i * 0.06) / 0.9);
            return (
              <Paper
                key={i}
                kind="blank"
                w={0.8}
                pos={B(-0.6 + i * 0.25 + Math.sin(u * 6 + i) * 0.3, 3.6 - i * 0.05, lerp(2.6, 0.03 + i * 0.005, smooth(u)))}
                rot={[Math.sin(u * 5 + i) * 0.5 * (1 - u), i, 0]}
              />
            );
          })}
        </>
      );
    },
  },
  // 21 — tối đó, Bá Thước kèm bố vẽ lại
  {
    a: 41.22,
    b: 44.26,
    cam: { p0: [1.4, -5.0, 3.8], p1: [0.8, -4.2, 3.6], g0: [0, 0.6, 2.6], g1: [0, 0.6, 2.6], lens: 30 },
    render: (t) => {
      const n = Math.max(0, Math.min(6, Math.floor((t - 41.9) / 0.4) + 1));
      return (
        <>
          <NhaLights night />
          <Nha night hour={8} stools={false} />
          {[-0.6, 0.9].map((x) => (
            <mesh key={x} position={B(x, 1.25, 0.4)}>
              <cylinderGeometry args={[0.35, 0.35, 0.8, 18]} />
              <meshStandardMaterial color="#3fa0ff" />
            </mesh>
          ))}
          <Bo at={[-0.6, 0.95]} sit={0.8} face="happy" pose={{ ...write(t), head: [R(22), R(-10), 0] }} />
          <BaThuoc
            at={[0.9, 0.95]}
            sit={0.8}
            ruler={false}
            face="happy"
            pose={{ armR: [R(-70), 0, R(-25) + wave(t, 24, R(8))], head: [R(15), R(15), 0] }}
            handR={
              <group position={[0, -0.6, 0.2]} rotation={[R(90), 0, 0]}>
                <Box size={[0.4, 2.4, 0.07]} color="#e8c27a" r={0.02} />
              </group>
            }
          />
          <Paper kind="poles" n={n} pos={B(0, -0.1, 1.62)} />
          <Me at={[-3.2, 4.8]} sit={1.0} wobble={wave(t, 40, R(6))} />
        </>
      );
    },
  },
  // 22 — ngõ đêm, nhà nào cũng có phụ huynh làm bài
  {
    a: 44.26,
    b: 46.06,
    cam: { p0: [-3, -14, 3.2], p1: [-1, -10, 3.4], g0: [1, 4, 3.2], g1: [1, 8, 3.2], lens: 26 },
    render: (t) => (
      <>
        <XomLights />
        <Xom />
        <Box size={[1.2, 0.1, 0.9]} pos={B(1.3, -4, 1.2)} color="#a0682f" r={0.03} />
        <Box size={[1.0, 1.15, 0.7]} pos={B(1.3, -4, 0.58)} color="#8a5a28" r={0.03} />
        <OngBay
          at={[2.4, -4]}
          sit={0.7}
          rotz={-90}
          pose={{ ...write(t), armL: [R(-60), 0, R(10) + wave(t, 10, R(20))], head: [R(20), 0, 0] }}
          handL={<Box size={[0.7, 0.04, 0.5]} pos={[0, -0.2, 0.2]} rot={[0, 0, wave(t, 10, R(20))]} color="#c9a46a" r={0.02} />}
        />
        <Notebook pos={B(1.3, -4, 1.28)} open />
        <Bi at={[2.3, -5.4]} sit={0.5} rotz={-70} face="sleep" pose={{ torso: [R(30), 0, R(10)], head: [R(20), 0, R(15)] }} />
        <Zzz t={t} pos={B(1.8, -5.4, 3.0)} size={0.6} />
      </>
    ),
  },
  // 23 — kết vòng lặp về s01
  opening(46.06, 48.9, { p0: [0.1, -5.6, 4.0], p1: [0.5, -6.8, 4.4], g0: [-0.2, 2.5, 2.7], g1: [-0.2, 2.5, 2.7], lens: 24 }),
];

/** Lớp học: các vai ngồi cố định (bỏ vai nào shot tự dựng). */
function Classroom({ t, skip = [], turn = 0 }: { t: number; skip?: string[]; turn?: number }) {
  return (
    <>
      {!skip.includes("bt") && <BaThuoc at={[-4.3, 0.1]} rotz={180} sit={0.92} />}
      {!skip.includes("bi") && <Bi at={[-2.7, 0.1]} rotz={180} sit={0.92} />}
      {!skip.includes("bo") && <Bo at={[2.7, 0.1]} rotz={180} sit={0.92} trail={false} pose={{ head: [0, R(40) * turn, 0] }} />}
      {!skip.includes("me") && <Me at={[4.3, 0.1]} rotz={180} sit={0.92} wobble={wave(t, 40, R(6))} pose={{ head: [0, R(40) * turn, 0] }} />}
      {[-5, -2, 2, 5].map((x, i) => (
        <Villager key={x} i={i} at={[x, -3.9]} rotz={180} sit={0.92} />
      ))}
    </>
  );
}
