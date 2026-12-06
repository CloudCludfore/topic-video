// Dàn diễn viên "Chuyện nhà Bá Thước" (theo shotlist video_20261129_1121), dựng lại bằng three.js.
// Toạ độ đặt vai theo Blender (x, y sàn) để chép thẳng số trong shotlist; rotz giống Blender (0 = nhìn về camera).
import type { ReactNode } from "react";
import { B, Box, R, type V3, plastic } from "../kit";
import { type CharProps, type Face, type Look, type Pose, RobloxChar } from "../Roblox";

const SKIN = "#f7d21e";

export const LOOKS = {
  bo: { skin: SKIN, shirt: "#22222a", pants: "#22222a", shoes: "#111114", hair: "gray", hairColor: "#dcdce6", face: "smile" },
  me: { skin: SKIN, shirt: "#ff8fc0", pants: "#ff8fc0", shoes: "#c2185b", hair: "short", hairColor: "#7a4a2a", face: "smile", trim: "#ffffff" },
  bt: {
    skin: SKIN, shirt: "#1f3a5f", pants: "#2a3a8f", shoes: "#e84a3c", hair: "spiky", hairColor: "#e8a91a", hairLight: "#ffe066",
    face: "happy", trim: "#eef2f8", belt: "#6b4022", headScale: 1.15,
  },
  co: { skin: SKIN, shirt: "#b07bff", pants: "#1d1d22", shoes: "#1d1d22", hair: "pigtails", hairColor: "#e8a23a", face: "sleep", bags: true },
  bi: { skin: SKIN, shirt: "#ff6a3d", pants: "#2f4f8f", shoes: "#ffffff", hair: "cap", hairColor: "#1d1d22", face: "happy" },
  bay: { skin: SKIN, shirt: "#e9e2cf", pants: "#6b5a45", shoes: "#3a2a22", hair: "gray", hairColor: "#e6e6ee", face: "smile" },
} satisfies Record<string, Look>;

export type ActorProps = Omit<CharProps, "look" | "pos" | "rotY"> & {
  at: [number, number] | [number, number, number]; // Blender (x, y[, z])
  rotz?: number; // độ, như Blender
  sit?: number; // chiều cao mặt ghế (Blender z) — ngồi, chân co
};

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

// Hệ số chiều cao: R6 của Blender (mặt đứng z≈4.3) thấp hơn khối gốc ở đây khoảng 8%.
const H = 0.92;
const Generic = ({ look, scale: s0, a, extra }: { look: Look; scale: number; a: ActorProps; extra?: Partial<CharProps> }) => {
  const scale = s0 * H;
  const { pos, pose } = place(a, scale);
  return (
    <RobloxChar
      {...a}
      {...extra}
      head={<>{extra?.head}{a.head}</>}
      body={<>{extra?.body}{a.body}</>}
      hip={<>{extra?.hip}{a.hip}</>}
      look={look}
      pose={pose}
      pos={pos}
      rotY={R(a.rotz ?? 0)}
      scale={scale}
    />
  );
};

// ---------- Bố: đồ đen, tóc bạc dài lê sàn; "vào vai" = áo choàng chăn sao + mặt nghiêm ----------
const CAPE_DOTS: [number, number][] = [
  [-0.6, 3.6], [0.1, 3.8], [0.55, 3.4], [-0.3, 3.1], [0.4, 2.8], [-0.62, 2.5], [0.05, 2.3], [0.62, 2.1], [-0.35, 1.9], [0.3, 1.6], [-0.65, 1.45], [0.6, 1.2],
];
export const Cape = ({ sway = 0 }: { sway?: number }) => (
  <group position={[0, 3.95, -0.56]} rotation={[-sway, 0, 0]}>
    <Box size={[1.9, 2.5, 0.08]} pos={[0, -1.2, 0]} color="#15151c" r={0.03} />
    {CAPE_DOTS.map(([x, y], i) => (
      <mesh key={i} position={[x, y - 3.95, -0.05]}>
        <sphereGeometry args={[0.06, 8, 6]} />
        <meshBasicMaterial color="#ffd84a" toneMapped={false} />
      </mesh>
    ))}
  </group>
);

export const LongHair = ({ len = 5.0, trail = true, flow = 0 }: { len?: number; trail?: boolean; flow?: number }) => {
  const m = plastic("#e6e8f0", 0.55);
  const d = plastic("#c8cad6", 0.6);
  return (
    <group position={[0, 0.5, -0.66]} rotation={[-flow, 0, 0]}>
      <Box size={[0.9, len, 0.12]} pos={[0, -len / 2, 0]} mat={m} r={0.04} />
      {[-0.25, 0, 0.25].map((x) => (
        <Box key={x} size={[0.05, len - 0.3, 0.13]} pos={[x, -len / 2, -0.01]} mat={d} r={0} shadow={false} />
      ))}
      {trail && <Box size={[0.9, 0.12, 1.4]} pos={[0, -len + 0.06, -0.65]} mat={m} r={0.04} />}
    </group>
  );
};

export const Bo = (a: ActorProps & { cape?: boolean; sway?: number; hairLen?: number; trail?: boolean; flow?: number }) => (
  <Generic
    look={LOOKS.bo}
    scale={1}
    a={{ ...a, face: a.face ?? (a.cape ? "stern" : undefined) }}
    extra={{
      head: <LongHair len={a.hairLen ?? (a.sit !== undefined ? 3.4 : 5.0)} trail={a.trail ?? a.sit === undefined} flow={a.flow} />,
      body: a.cape ? <Cape sway={a.sway} /> : undefined,
    }}
  />
);

// ---------- Mẹ: đồ hồng, bím tóc dài, váy, nơ khổng lồ ----------
export const Bow = ({ wobble = 0 }: { wobble?: number }) => (
  <group position={[0, 0.88, 0]} rotation={[0, wobble, 0]}>
    <Box size={[0.62, 0.42, 0.16]} pos={[-0.36, 0.06, 0]} rot={[0, 0, R(20)]} color="#ff3d8b" r={0.08} />
    <Box size={[0.62, 0.42, 0.16]} pos={[0.36, 0.06, 0]} rot={[0, 0, R(-20)]} color="#ff3d8b" r={0.08} />
    <Box size={[0.24, 0.24, 0.2]} pos={[0, 0.02, 0]} color="#e02a76" r={0.06} />
  </group>
);
export const Me = (a: ActorProps & { wobble?: number }) => (
  <Generic
    look={LOOKS.me}
    scale={1}
    a={a}
    extra={{
      head: (
        <>
          <Bow wobble={a.wobble ?? 0} />
          {Array.from({ length: 8 }, (_, i) => (
            <Box key={i} size={[0.26, 0.3, 0.26]} pos={[0, -0.2 - i * 0.28, -0.72 - i * 0.02]} color="#7a4a2a" r={0.08} />
          ))}
          <Box size={[0.3, 0.14, 0.3]} pos={[0, -2.42, -0.88]} color="#ff3d8b" r={0.05} />
        </>
      ),
      hip:
        a.sit === undefined ? (
          <mesh position={[0, 1.55, 0]} castShadow>
            <cylinderGeometry args={[1.08, 1.22, 0.9, 24]} />
            <meshStandardMaterial color="#ff6fae" roughness={0.6} />
          </mesh>
        ) : undefined,
    }}
  />
);

// ---------- Bá Thước: tóc vàng tua tủa, thước gỗ khổng lồ sau lưng ----------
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
export const BaThuoc = (a: ActorProps & { ruler?: boolean }) => (
  <Generic
    look={LOOKS.bt}
    scale={0.8}
    a={a}
    extra={{
      body:
        a.ruler === false ? undefined : (
          <group position={[0, 3.0, -0.58]} rotation={[0, Math.PI, R(35)]}>
            <Ruler />
          </group>
        ),
    }}
  />
);

export const CoGiao = (a: ActorProps) => <Generic look={LOOKS.co} scale={1} a={a} />;
export const Bi = (a: ActorProps) => <Generic look={LOOKS.bi} scale={0.65} a={a} />;
export const OngBay = (a: ActorProps) => <Generic look={LOOKS.bay} scale={1} a={a} />;

const VILLAGER_SHIRTS = ["#3fd0ff", "#7be06a", "#ffd23a", "#ff6d8f"];
export const Villager = (a: ActorProps & { i: number; face?: Face }) => (
  <Generic
    look={{
      skin: SKIN,
      shirt: VILLAGER_SHIRTS[a.i % 4],
      pants: a.i % 2 ? "#2f3f6f" : "#3a3a44",
      shoes: "#222222",
      hair: (["short", "cap", "pigtails", "short"] as const)[a.i % 4],
      hairColor: ["#3a2a1a", "#1d1d22", "#e8a23a", "#7a4a2a"][a.i % 4],
      face: "smile",
    }}
    scale={0.7}
    a={a}
  />
);

// ---------- đạo cụ cầm tay ----------
export const Notebook = ({ pos = [0, 0, 0], rot = [0, 0, 0], color = "#3fa0ff", open }: { pos?: V3; rot?: V3; color?: string; open?: boolean }) => (
  <group position={pos} rotation={rot}>
    <Box size={[0.7, 0.07, 0.5]} color={color} r={0.02} />
    {open && <Box size={[0.66, 0.02, 0.46]} pos={[0, 0.045, 0]} color="#ffffff" r={0} />}
  </group>
);

export const Hand = ({ children, rot = [0, 0, 0] }: { children: ReactNode; rot?: V3 }) => <group rotation={rot}>{children}</group>;

/** Giọt mồ hôi rơi (lặp). */
export const Sweat = ({ t, pos, seed = 0 }: { t: number; pos: V3; seed?: number }) => (
  <group position={pos}>
    {[0, 1, 2].map((i) => {
      const ph = ((t * 1.6 + i / 3 + seed) % 1 + 1) % 1;
      return (
        <mesh key={i} position={[(i - 1) * 0.35, -ph * 1.2, 0.2 + ph * 0.3]} scale={[1, 1.4, 1]}>
          <sphereGeometry args={[0.08, 10, 8]} />
          <meshStandardMaterial color="#a0e0ff" roughness={0.1} transparent opacity={1 - ph} />
        </mesh>
      );
    })}
  </group>
);
