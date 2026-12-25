// Diễn viên tổng quát cho shot three.js: đặt theo toạ độ Blender (x, y sàn), rotz độ (0 = nhìn về -Y = về camera),
// ngồi (sit = chiều cao mặt ghế), phụ kiện đặt tên sẵn (acc) để mọi agent vẽ một vai giống hệt nhau.
import type { ReactNode } from "react";
import { B, Box, R, type V3, plastic } from "./kit";
import { type Act, perform } from "./motion";
import { nguoiMoi } from "./nguoi";
import { type CharProps, type Look, type Pose, RobloxChar } from "./Roblox";
import { CapeMesh, capePose } from "./wear";

/** Hệ số chiều cao: R6 của Blender (mặt đứng z≈4.3 ở scale 1) thấp hơn khối gốc ở đây khoảng 8%. */
export const HEIGHT = 0.92;

/** Phụ kiện dựng sẵn. Màu dạng "#rrggbb". */
export type Acc = {
  cape?: { color?: string; dots?: string; sway?: number }; // áo choàng sau lưng (dots: chấm sao phát sáng)
  longHair?: { color?: string; len?: number; trail?: boolean; flow?: number }; // tóc dài tấm sau gáy (len ~5 tới sàn)
  bow?: { color?: string; wobble?: number }; // nơ khổng lồ trên đỉnh đầu
  braid?: { color?: string; n?: number; tie?: string }; // bím tóc sau gáy
  skirt?: string; // váy quanh hông (màu) — tự ẩn khi ngồi
  ruler?: boolean; // thước gỗ đeo chéo sau lưng
  sunglasses?: boolean;
  glasses?: string; // kính cận (màu gọng)
  hat?: { color: string; brim?: boolean }; // mũ chóp tròn
  backpack?: string;
  tie?: string; // cà vạt
  /** Khăn choàng cắt tóc bằng vải mô phỏng (chỉ renderer "film", nhân vật phải đang ngồi ghế: sit). on: 0 chưa có → 1 phủ yên,
   *  vd. on: keys(t, [[7, 0], [8, 1]]) = tung khăn trong 1 giây; bỏ trống = đã choàng. Tay tự nằm dưới khăn, chỉ đầu cử động. */
  barberCape?: { on?: number; color?: string; trim?: string };
};

export type ActorProps = Omit<CharProps, "look" | "pos" | "rotY" | "scale"> & {
  look: Look;
  scale?: number; // 1 = người lớn, ~0.8 trẻ con, ~0.65 em bé
  at: [number, number] | [number, number, number]; // Blender (x, y[, z])
  rotz?: number; // độ, như Blender: 0 nhìn về -Y (camera thường ở -Y), 90 nhìn +X, 180 nhìn +Y
  sit?: number; // chiều cao mặt ghế (Blender z): ngồi, chân co ra trước
  acc?: Acc;
  /** Thời gian của shot (truyền t của render). Có t thì nhân vật tự "sống": thở, đung đưa, chớp mắt — và chạy được act. */
  t?: number;
  /** Động tác theo thời gian (giây tuyệt đối), trộn vào/ra mượt: walk/run/tiptoe (path), turn, jump, talk, pose, wave, cheer,
   *  point, clap, nod, headShake, laugh, jolt, cry, shrug, facepalm, think, dance… Xem agents/API3D.md (motion). */
  act?: Act[];
  idle?: boolean; // false = tắt thở/đung đưa/chớp mắt (vd. nhân vật đóng băng, ngủ say)
  seed?: number; // lệch pha idle giữa các nhân vật (mặc định theo màu áo)
};

const CAPE_DOTS: [number, number][] = [
  [-0.6, 3.6], [0.1, 3.8], [0.55, 3.4], [-0.3, 3.1], [0.4, 2.8], [-0.62, 2.5], [0.05, 2.3], [0.62, 2.1], [-0.35, 1.9], [0.3, 1.6], [-0.65, 1.45], [0.6, 1.2],
];

export const Cape = ({ color = "#15151c", dots, sway = 0 }: { color?: string; dots?: string; sway?: number }) => (
  <group position={[0, 3.95, -0.56]} rotation={[-sway, 0, 0]}>
    <Box size={[1.9, 2.5, 0.08]} pos={[0, -1.2, 0]} color={color} r={0.03} />
    {dots &&
      CAPE_DOTS.map(([x, y], i) => (
        <mesh key={i} position={[x, y - 3.95, -0.05]}>
          <sphereGeometry args={[0.06, 8, 6]} />
          <meshBasicMaterial color={dots} toneMapped={false} />
        </mesh>
      ))}
  </group>
);

export const LongHair = ({ color = "#e6e8f0", len = 5.0, trail = true, flow = 0 }: { color?: string; len?: number; trail?: boolean; flow?: number }) => {
  const m = plastic(color, 0.55);
  return (
    <group position={[0, 0.5, -0.66]} rotation={[-flow, 0, 0]} userData={{ nguoiMac: "toc" }}>
      <Box size={[0.9, len, 0.12]} pos={[0, -len / 2, 0]} mat={m} r={0.04} />
      {!nguoiMoi() && [-0.25, 0, 0.25].map((x) => (
        <Box key={x} size={[0.05, len - 0.3, 0.13]} pos={[x, -len / 2, -0.01]} color="#c8cad6" r={0} shadow={false} />
      ))}
      {trail && <Box size={[0.9, 0.12, 1.4]} pos={[0, -len + 0.06, -0.65]} mat={m} r={0.04} />}
    </group>
  );
};

export const Bow = ({ color = "#ff3d8b", wobble = 0 }: { color?: string; wobble?: number }) => (
  <group position={[0, 0.88, 0]} rotation={[0, wobble, 0]} userData={{ nguoiMac: "vai" }}>
    <Box size={[0.62, 0.42, 0.16]} pos={[-0.36, 0.06, 0]} rot={[0, 0, R(20)]} color={color} r={0.08} />
    <Box size={[0.62, 0.42, 0.16]} pos={[0.36, 0.06, 0]} rot={[0, 0, R(-20)]} color={color} r={0.08} />
    <Box size={[0.24, 0.24, 0.2]} pos={[0, 0.02, 0]} color="#e02a76" r={0.06} />
  </group>
);

export const Braid = ({ color = "#7a4a2a", n = 8, tie = "#ff3d8b" }: { color?: string; n?: number; tie?: string }) => (
  <group userData={{ nguoiMac: "toc" }}>
    {Array.from({ length: n }, (_, i) => (
      <Box key={i} size={[0.26, 0.3, 0.26]} pos={[0, -0.2 - i * 0.28, -0.72 - i * 0.02]} color={color} r={0.08} />
    ))}
    <Box size={[0.3, 0.14, 0.3]} pos={[0, -0.2 - n * 0.28 + 0.06, -0.72 - n * 0.02]} color={tie} r={0.05} />
  </group>
);

export const Ruler = ({ len = 2.4 }: { len?: number }) => (
  <group>
    <Box size={[0.4, len, 0.07]} color="#e8c27a" r={0.02} />
    {Array.from({ length: 23 }, (_, i) => (
      <Box
        key={i}
        size={[i % 5 === 0 ? 0.18 : 0.09, 0.025, 0.02]}
        pos={[-0.2 + (i % 5 === 0 ? 0.09 : 0.045), -len / 2 + 0.1 + i * ((len - 0.2) / 22), 0.04]}
        color={i % 5 === 0 ? "#e84a3c" : "#1d1d22"}
        r={0}
        shadow={false}
      />
    ))}
  </group>
);

export const Sunglasses = () => (
  <group position={[0, 0.02, 0.62]}>
    <Box size={[0.42, 0.24, 0.05]} pos={[-0.25, 0, 0]} color="#111114" r={0.06} />
    <Box size={[0.42, 0.24, 0.05]} pos={[0.25, 0, 0]} color="#111114" r={0.06} />
    <Box size={[0.2, 0.05, 0.05]} pos={[0, 0.06, 0]} color="#111114" r={0} />
  </group>
);

export const Glasses = ({ color = "#1d1d22" }: { color?: string }) => (
  <group position={[0, 0.03, 0.62]}>
    {[-0.25, 0.25].map((x) => (
      <mesh key={x} position={[x, 0, 0]}>
        <torusGeometry args={[0.17, 0.03, 8, 20]} />
        <meshStandardMaterial color={color} />
      </mesh>
    ))}
    <Box size={[0.16, 0.04, 0.04]} pos={[0, 0.02, 0]} color={color} r={0} />
  </group>
);

const Hat = ({ color, brim = true }: { color: string; brim?: boolean }) => (
  <group position={[0, nguoiMoi() ? 0.92 : 0.72, 0]} scale={nguoiMoi() ? 1.12 : 1} userData={{ nguoiMac: "vai" }}>
    <mesh castShadow>
      <cylinderGeometry args={[0.6, 0.66, 0.5, 20]} />
      <meshStandardMaterial color={color} roughness={0.6} />
    </mesh>
    {brim && (
      <mesh position={[0, -0.22, 0]} castShadow>
        <cylinderGeometry args={[1.0, 1.0, 0.06, 24]} />
        <meshStandardMaterial color={color} roughness={0.6} />
      </mesh>
    )}
  </group>
);

const place = (a: ActorProps, scale: number): { pos: V3; pose: Pose } => {
  const z = a.at[2] ?? 0;
  const pose: Pose = { ...(a.pose ?? {}) };
  if (a.sit !== undefined) {
    pose.legL = pose.legL ?? [R(-80), 0, R(4)];
    pose.legR = pose.legR ?? [R(-80), 0, R(-4)];
    return { pos: B(a.at[0], a.at[1], a.sit - 1.92 * scale + z), pose };
  }
  return { pos: B(a.at[0], a.at[1], z), pose };
};

/** Diễn viên. Ví dụ: <Actor look={MOM} at={[1.2, 1.6]} rotz={0} acc={{ bow: {} }} pose={{ armR: [R(-90), 0, 0] }} />.
 *  Gắn đạo cụ: handR / handL (gốc = bàn tay), head (tâm đầu), body (thân trên, hông y=2, vai y≈4), hip. */
const seedOf = (s: string) => [...s].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) % 997, 7) / 97;

export const Actor = (a: ActorProps) => {
  const props = a;
  const scale = (props.scale ?? 1) * HEIGHT;
  let live: { blink: boolean; mouth: number; lift: number; squash: number; talking: boolean; seated: boolean } = { blink: false, mouth: 0, lift: 0, squash: 1, talking: false, seated: props.sit !== undefined };
  if (props.t !== undefined) {
    const at0: [number, number, number] = [props.at[0], props.at[1], props.at[2] ?? 0];
    const p = perform(props.t, {
      at: at0, rotz: props.rotz ?? 0, pose: props.pose ?? {}, acts: props.act ?? [], idle: props.idle !== false,
      seed: props.seed ?? seedOf(props.look.shirt + props.look.hairColor), sitting: props.sit !== undefined, scale, sit: props.sit, seatDrop: 1.92,
    });
    a = { ...props, at: p.at, rotz: p.rotz, pose: p.pose };
    live = { blink: p.blink, mouth: p.mouth, lift: p.lift, squash: p.squash, talking: p.talking, seated: p.seated };
  }
  const acc = a.acc ?? {};
  const placed = place(a, scale);
  const pos = placed.pos;
  const cape = acc.barberCape ? Math.min(1, Math.max(0, acc.barberCape.on ?? 1)) : 0;
  if (cape > 0 && a.sit === undefined) throw new Error(`${a.name ?? "nhân vật"}: acc.barberCape chỉ dùng khi đang ngồi ghế (truyền sit)`);
  const pose = capePose(placed.pose, cape);
  const head: ReactNode = (
    <>
      {acc.longHair && <LongHair {...acc.longHair} trail={acc.longHair.trail ?? a.sit === undefined} len={acc.longHair.len ?? (a.sit !== undefined ? 3.4 : 5)} />}
      {acc.bow && <Bow {...acc.bow} />}
      {acc.braid && <Braid {...acc.braid} />}
      {acc.sunglasses && <Sunglasses />}
      {acc.glasses && <Glasses color={acc.glasses} />}
      {acc.hat && <Hat {...acc.hat} />}
      {a.head}
    </>
  );
  const body: ReactNode = (
    <>
      {acc.cape && <Cape {...acc.cape} />}
      {acc.ruler && (
        <group position={[0, 3.0, -0.58]} rotation={[0, Math.PI, R(35)]}>
          <Ruler />
        </group>
      )}
      {acc.backpack && <Box size={[1.5, 1.6, 0.6]} pos={[0, 3.0, -0.8]} color={acc.backpack} r={0.15} />}
      {acc.tie && <Box size={[0.22, 1.1, 0.05]} pos={[0, 3.25, 0.52]} color={acc.tie} r={0.03} />}
      {a.body}
    </>
  );
  const hip: ReactNode = (
    <>
      {acc.skirt && a.sit === undefined && (
        <mesh position={[0, 1.55, 0]} castShadow>
          <cylinderGeometry args={[1.08, 1.22, 0.9, 24]} />
          <meshStandardMaterial color={acc.skirt} roughness={0.6} />
        </mesh>
      )}
      {cape > 0 && <CapeMesh on={cape} color={acc.barberCape?.color ?? "#1f9d93"} trim={acc.barberCape?.trim ?? "#f1efe8"} scale={scale} />}
      {a.hip}
    </>
  );
  return (
    <RobloxChar
      look={a.look}
      pose={pose}
      pos={pos}
      rotY={R(a.rotz ?? 0)}
      scale={scale}
      face={a.face}
      name={a.name}
      sitting={live.seated}
      talking={live.talking}
      blink={live.blink}
      mouth={live.mouth}
      lift={live.lift}
      squash={live.squash}
      head={head}
      body={body}
      hip={hip}
      handR={a.handR}
      handL={a.handL}
    />
  );
};

/** Vở / sách (nằm phẳng). */
export const Notebook = ({ pos = [0, 0, 0], rot = [0, 0, 0], color = "#3fa0ff", open }: { pos?: V3; rot?: V3; color?: string; open?: boolean }) => (
  <group position={pos} rotation={rot}>
    <Box size={[0.7, 0.07, 0.5]} color={color} r={0.02} />
    {open && <Box size={[0.66, 0.02, 0.46]} pos={[0, 0.045, 0]} color="#ffffff" r={0} />}
  </group>
);

/** Giọt mồ hôi rơi (lặp theo t). */
export const Sweat = ({ t, pos, seed = 0 }: { t: number; pos: V3; seed?: number }) => (
  <group position={pos}>
    {[0, 1, 2].map((i) => {
      const ph = ((((t * 1.6 + i / 3 + seed) % 1) + 1) % 1);
      return (
        <mesh key={i} position={[(i - 1) * 0.35, -ph * 1.2, 0.2 + ph * 0.3]} scale={[1, 1.4, 1]}>
          <sphereGeometry args={[0.08, 10, 8]} />
          <meshStandardMaterial color="#a0e0ff" roughness={0.1} transparent opacity={1 - ph} />
        </mesh>
      );
    })}
  </group>
);
