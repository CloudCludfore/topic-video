// Bối cảnh cố định của tập (toạ độ Blender trong shotlist, đổi bằng B()). Mỗi set tự mang đèn ngày/đêm.
import { useMemo, type ReactNode } from "react";
import * as THREE from "three";
import { B, Box, Label, R, type Surface, type V3, plastic, rng, surface, useCanvasTexture, isFilm, useGpu } from "./kit";

// ---------- vật liệu procedural ----------
const usePlanks = (seed: number, hue = 28) =>
  useCanvasTexture(
    1024,
    1024,
    (c) => {
      const rand = rng(seed);
      const rows = 8;
      const h = 1024 / rows;
      for (let i = 0; i < rows; i++) {
        let x = -rand() * 400;
        while (x < 1024) {
          const w = 300 + rand() * 260;
          c.fillStyle = `hsl(${hue}, 46%, ${50 + rand() * 10}%)`;
          c.fillRect(x, i * h, w, h);
          c.strokeStyle = "rgba(90,50,20,0.12)";
          c.lineWidth = 2;
          for (let k = 0; k < 5; k++) {
            const y = i * h + 10 + rand() * (h - 20);
            c.beginPath();
            c.moveTo(x, y);
            c.bezierCurveTo(x + w * 0.3, y + 6, x + w * 0.6, y - 6, x + w, y + 2);
            c.stroke();
          }
          c.fillStyle = "rgba(60,30,10,0.5)";
          c.fillRect(x, i * h, 3, h);
          x += w;
        }
        c.fillStyle = "rgba(60,30,10,0.5)";
        c.fillRect(0, i * h, 1024, 3);
      }
    },
    [3, 3],
  );

const useChecker = (a: string, b: string, n: number, rep: [number, number]) =>
  useCanvasTexture(
    256,
    256,
    (c) => {
      const s = 256 / n;
      for (let i = 0; i < n; i++)
        for (let j = 0; j < n; j++) {
          c.fillStyle = (i + j) % 2 ? a : b;
          c.fillRect(i * s, j * s, s, s);
          c.strokeStyle = "rgba(0,0,0,0.08)";
          c.strokeRect(i * s, j * s, s, s);
        }
    },
    rep,
  );

// userData cố định theo loại bề mặt (cùng một object mỗi lần render: R3F không gán lại, engine WebGPU đọc loại)
const SURF = Object.fromEntries(
  (["plaster", "ceiling", "wood", "tile", "fabric", "rug", "woodgrain", "metal"] as Surface[]).map((k) => [k, { surface: k }]),
) as Record<Surface, { surface: Surface }>;

/** Mặt phẳng tường/sàn theo toạ độ three. surf: loại bề mặt cho engine WebGPU. */
const Plane = ({ size, pos, rot, color, map, rough = 0.9, surf }: { size: [number, number]; pos: V3; rot: V3; color?: string; map?: THREE.Texture; rough?: number; surf?: Surface }) => (
  <mesh position={pos} rotation={rot} receiveShadow>
    <planeGeometry args={size} />
    <meshStandardMaterial color={color ?? "#ffffff"} map={map} roughness={rough} userData={surf ? SURF[surf] : undefined} />
  </mesh>
);

/** Phòng hộp: sàn + tường sau (y+), trái, phải, tường trước (y-) tuỳ chọn, trần. Kích thước theo Blender. */
export const RoomShell = ({ hx, hy, h, wall, floor, back = true, front = false, ceiling = "#fbfbf6", floorSurf = "wood" }: {
  hx: number; hy: number; h: number; wall: string; floor: THREE.Texture; back?: boolean; front?: boolean; ceiling?: string;
  floorSurf?: Surface;
}) => (
  <group>
    <Plane size={[hx * 2, hy * 2]} pos={[0, 0, 0]} rot={[-Math.PI / 2, 0, 0]} map={floor} rough={0.6} surf={floorSurf} />
    {back && <Plane size={[hx * 2, h]} pos={[0, h / 2, -hy]} rot={[0, 0, 0]} color={wall} surf="plaster" />}
    {front && <Plane size={[hx * 2, h]} pos={[0, h / 2, hy]} rot={[0, Math.PI, 0]} color={wall} surf="plaster" />}
    <Plane size={[hy * 2, h]} pos={[-hx, h / 2, 0]} rot={[0, Math.PI / 2, 0]} color={wall} surf="plaster" />
    <Plane size={[hy * 2, h]} pos={[hx, h / 2, 0]} rot={[0, -Math.PI / 2, 0]} color={wall} surf="plaster" />
    <mesh position={[0, h, 0]} rotation={[Math.PI / 2, 0, 0]}>
      <planeGeometry args={[hx * 2, hy * 2]} />
      <meshStandardMaterial color={ceiling} emissive={ceiling} emissiveIntensity={0.35} roughness={0.9} userData={SURF.ceiling} />
    </mesh>
    {/* chân tường */}
    <Box size={[hx * 2, 0.35, 0.1]} pos={[0, 0.17, -hy + 0.05]} color="#8a5a34" r={0.02} shadow={false} />
    <Box size={[0.1, 0.35, hy * 2]} pos={[-hx + 0.05, 0.17, 0]} color="#8a5a34" r={0.02} shadow={false} />
    <Box size={[0.1, 0.35, hy * 2]} pos={[hx - 0.05, 0.17, 0]} color="#8a5a34" r={0.02} shadow={false} />
  </group>
);

// ---------- đèn ----------
export const DayLights = ({ key1, warm = "#fff1dc", amb = 1.35 }: { key1?: V3; warm?: string; amb?: number }) => {
  // WebGPU: ít ánh sáng hắt đều (trời) hơn, đèn chính mạnh hơn → có hướng sáng, khối và độ tương phản như ảnh chụp
  // (skill lighting-and-gi: tỉ lệ key/fill rõ ràng, không "phẳng như trời âm u"). WebGL giữ nguyên như cũ.
  const gpu = useGpu() || isFilm(); // film: cùng bộ đèn có hướng như WebGPU
  // đèn chính mặc định: WebGL chéo trước-phải như cũ; WebGPU chiếu ngang từ phía +X (phía cửa sổ của các set) cho
  // khối có sáng/tối rõ thay vì rọi thẳng từ phía camera
  key1 ??= gpu ? B(13, -2, 9) : B(5, -9, 11);
  return (
  <>
    <hemisphereLight args={["#fff8ee", "#b98a5e", gpu ? amb * 0.35 : amb]} />
    <directionalLight
      position={key1}
      intensity={gpu ? 4.2 : 2.2}
      color={warm}
      castShadow
      shadow-mapSize={[2048, 2048]}
      shadow-bias={-0.0012}
      shadow-normalBias={0.1}
      shadow-camera-left={-14}
      shadow-camera-right={14}
      shadow-camera-top={14}
      shadow-camera-bottom={-14}
      shadow-camera-far={60}
    />
    <directionalLight position={B(-8, -6, 6)} intensity={gpu ? 0.45 : 0.6} color="#dfe9ff" />
  </>
  );
};

export const NightLights = ({ lamps }: { lamps: { at: V3; power?: number; color?: string; shadow?: boolean }[] }) => (
  <>
    <hemisphereLight args={["#3a4a8a", "#2a1a2a", 0.55]} />
    <directionalLight position={B(10, 2, 9)} intensity={0.35} color="#8fa8ff" />
    {lamps.map((l, i) => (
      <pointLight
        key={i}
        position={l.at}
        intensity={l.power ?? 40}
        color={l.color ?? "#ffc773"}
        distance={18}
        decay={1.6}
        castShadow={l.shadow}
        shadow-mapSize={[1024, 1024]}
        shadow-bias={-0.002}
      />
    ))}
  </>
);

// ---------- đồ trong nhà ----------
export const Clock = ({ hour, pos }: { hour: number; pos: V3 }) => (
  <group position={pos}>
    <mesh rotation={[Math.PI / 2, 0, 0]} castShadow>
      <cylinderGeometry args={[0.7, 0.7, 0.1, 40]} />
      <meshStandardMaterial color="#ffffff" roughness={0.4} />
    </mesh>
    <mesh position={[0, 0, 0.02]}>
      <torusGeometry args={[0.7, 0.06, 8, 40]} />
      <meshStandardMaterial color="#1d1d22" />
    </mesh>
    {Array.from({ length: 12 }, (_, i) => (
      <Box key={i} size={[0.05, 0.12, 0.02]} pos={[Math.sin((i * Math.PI) / 6) * 0.56, Math.cos((i * Math.PI) / 6) * 0.56, 0.06]} rot={[0, 0, (-i * Math.PI) / 6]} color="#1d1d22" r={0} shadow={false} />
    ))}
    <group position={[0, 0, 0.07]} rotation={[0, 0, (-(hour % 12) * Math.PI) / 6]}>
      <Box size={[0.08, 0.36, 0.03]} pos={[0, 0.16, 0]} color="#1d1d22" r={0} shadow={false} />
    </group>
    <group position={[0, 0, 0.09]} rotation={[0, 0, -((hour % 1) * Math.PI * 2)]}>
      <Box size={[0.05, 0.52, 0.03]} pos={[0, 0.24, 0]} color="#1d1d22" r={0} shadow={false} />
    </group>
  </group>
);

export const WindowPane = ({ night, size, pos, rot }: { night?: boolean; size: [number, number]; pos: V3; rot: V3 }) => {
  const day = useCanvasTexture(128, 128, (c) => {
    const g = c.createLinearGradient(0, 0, 0, 128);
    g.addColorStop(0, "#7fc4ff");
    g.addColorStop(1, "#d8f0ff");
    c.fillStyle = g;
    c.fillRect(0, 0, 128, 128);
    c.fillStyle = "rgba(255,255,255,0.9)";
    for (const [x, y, r] of [[30, 40, 12], [46, 36, 15], [62, 42, 11], [92, 84, 10], [106, 80, 13]]) {
      c.beginPath();
      c.arc(x, y, r, 0, Math.PI * 2);
      c.fill();
    }
  });
  const nightTex = useCanvasTexture(128, 128, (c) => {
    const g = c.createLinearGradient(0, 0, 0, 128);
    g.addColorStop(0, "#0e1838");
    g.addColorStop(1, "#1a2a5a");
    c.fillStyle = g;
    c.fillRect(0, 0, 128, 128);
    c.fillStyle = "#fff6c8";
    c.beginPath();
    c.arc(92, 34, 14, 0, Math.PI * 2);
    c.fill();
    c.fillStyle = "#162452";
    c.beginPath();
    c.arc(86, 30, 12, 0, Math.PI * 2);
    c.fill();
    c.fillStyle = "#ffffff";
    const rand = rng(3);
    for (let i = 0; i < 18; i++) c.fillRect(rand() * 128, rand() * 90, 2, 2);
  });
  const frame = plastic("#fbf7ef", 0.4);
  const [w, h] = size;
  const gpu = useGpu();
  // WebGPU: nắng (ngày) / trăng (đêm) chiếu XUYÊN cửa sổ thành vệt sáng trên sàn, người đi qua có bóng.
  // Đèn spot đặt ngoài tường (tường không đổ bóng nên ánh sáng lọt vào), hướng xuống sàn trong phòng.
  const target = useMemo(() => new THREE.Object3D(), []);
  const beam = gpu && (
    <>
      <primitive object={target} position={[0, -pos[1], 3.2]} />
      <spotLight
        position={[0, 6.5, -4.5]}
        target={target}
        angle={Math.atan((Math.max(w, h) * 0.5) / 10)}
        penumbra={0.45}
        decay={0}
        intensity={night ? 1 : 6}
        color={night ? "#a9c0ff" : "#ffe3b0"}
        castShadow
        shadow-mapSize={[1024, 1024]}
        shadow-bias={-0.0008}
        shadow-normalBias={0.04}
      />
    </>
  );
  return (
    <group position={pos} rotation={rot}>
      {beam}
      <mesh position={[0, 0, 0.01]}>
        <planeGeometry args={size} />
        <meshBasicMaterial map={night ? nightTex : day} toneMapped={false} />
      </mesh>
      <Box size={[w + 0.3, 0.18, 0.2]} pos={[0, h / 2 + 0.05, 0.08]} mat={frame} r={0.03} />
      <Box size={[w + 0.5, 0.22, 0.4]} pos={[0, -h / 2 - 0.06, 0.15]} mat={frame} r={0.03} />
      <Box size={[0.18, h + 0.1, 0.2]} pos={[-w / 2 - 0.05, 0, 0.08]} mat={frame} r={0.03} />
      <Box size={[0.18, h + 0.1, 0.2]} pos={[w / 2 + 0.05, 0, 0.08]} mat={frame} r={0.03} />
      <Box size={[0.1, h, 0.12]} pos={[0, 0, 0.08]} mat={frame} r={0.02} />
    </group>
  );
};

export const CeilingFan = ({ angle, at, h = 7.5 }: { angle: number; at: [number, number]; h?: number }) => (
  <group position={B(at[0], at[1], 6.9)}>
    <mesh position={[0, (h - 6.9) / 2, 0]}>
      <cylinderGeometry args={[0.06, 0.06, h - 6.9, 8]} />
      <meshStandardMaterial color="#d8d8d8" />
    </mesh>
    <group rotation={[0, angle, 0]}>
      <mesh castShadow>
        <cylinderGeometry args={[0.3, 0.3, 0.22, 20]} />
        <meshStandardMaterial color="#f2f2f2" roughness={0.4} />
      </mesh>
      {[0, 1, 2, 3].map((i) => (
        <group key={i} rotation={[0, (i * Math.PI) / 2, 0]}>
          <Box size={[1.8, 0.05, 0.4]} pos={[1.15, -0.05, 0]} rot={[R(8), 0, 0]} color="#ffffff" r={0.02} />
        </group>
      ))}
    </group>
  </group>
);

const Rackets = ({ at }: { at: [number, number] }) => (
  <group position={B(at[0], at[1], 0)}>
    {[
      { x: 0, col: "#3fa0ff", tilt: R(-10), web: true },
      { x: 0.45, col: "#ff8fc0", tilt: R(8), web: false },
    ].map((r, i) => (
      <group key={i} position={[r.x, 0, 0]} rotation={[R(-14), 0, r.tilt]}>
        <Box size={[0.08, 1.6, 0.08]} pos={[0, 0.8, 0]} color="#333333" r={0.02} />
        <mesh position={[0, 2.05, 0]} castShadow>
          <torusGeometry args={[0.42, 0.05, 8, 28]} />
          <meshStandardMaterial color={r.col} roughness={0.4} />
        </mesh>
        {r.web &&
          [0, 1, 2, 3].map((k) => (
            <Box key={k} size={[0.01, 0.9, 0.01]} pos={[0, 2.05, 0.06]} rot={[0, 0, (k * Math.PI) / 4]} color="#ffffff" r={0} shadow={false} />
          ))}
      </group>
    ))}
  </group>
);

// ---------- NHÀ — phòng khách ----------
export type NhaOpts = {
  night?: boolean;
  hour?: number;
  fan?: number; // góc quạt
  stools?: boolean;
  desk?: boolean;
  calendar?: string;
};

export const Nha = ({ night, hour = 3, fan = 0, stools = true, desk = true, calendar = "11" }: NhaOpts) => {
  const floor = usePlanks(7);
  return (
    <group>
      <RoomShell hx={9} hy={8} h={7.5} wall="#fff0c8" floor={floor} />
      {/* cửa ra vào */}
      <group position={B(5, 7.95, 2.25)}>
        <Box size={[2.2, 4.5, 0.1]} mat={surface("woodgrain", "#8a5a34")} r={0.03} />
        <mesh position={[0.8, -0.1, 0.08]}>
          <sphereGeometry args={[0.1, 10, 8]} />
          <meshStandardMaterial color="#f2c230" metalness={0.6} roughness={0.3} />
        </mesh>
      </group>
      <Clock hour={hour} pos={B(0, 7.88, 5.6)} />
      <group position={B(2.6, 7.93, 4.6)}>
        <Box size={[1.0, 1.4, 0.04]} color="#ffffff" r={0} />
        <Box size={[1.0, 0.32, 0.05]} pos={[0, 0.54, 0.01]} color="#e8323a" r={0} />
        <Label lines={[calendar]} size={[0.8, 0.8]} pos={[0, -0.16, 0.04]} opts={{ size: 300, color: "#1d1d22" }} />
      </group>
      <WindowPane night={night} size={[3, 2.5]} pos={B(8.85, 1, 3.8)} rot={[0, -Math.PI / 2, 0]} />
      {/* sofa đỏ */}
      <group position={B(-3.2, 4.8, 0)}>
        <Box size={[4.5, 0.9, 1.6]} pos={[0, 0.55, 0]} mat={surface("fabric", "#e8323a")} r={0.16} />
        <Box size={[4.5, 1.5, 0.45]} pos={[0, 1.45, -0.6]} mat={surface("fabric", "#cf2a32")} r={0.18} />
        <Box size={[0.45, 1.3, 1.6]} pos={[-2.3, 0.85, 0]} mat={surface("fabric", "#cf2a32")} r={0.18} />
        <Box size={[0.45, 1.3, 1.6]} pos={[2.3, 0.85, 0]} mat={surface("fabric", "#cf2a32")} r={0.18} />
      </group>
      {/* thảm vàng */}
      <Box size={[8, 0.04, 6]} pos={B(0, 0.5, 0.02)} mat={surface("rug", "#ffd23a")} r={0} shadow={false} />
      {/* đèn cây */}
      <group position={B(-7.6, 6.6, 0)}>
        <mesh position={[0, 2, 0]}>
          <cylinderGeometry args={[0.08, 0.08, 4, 8]} />
          <meshStandardMaterial color="#3a3a3a" />
        </mesh>
        <mesh position={[0, 4.1, 0]}>
          <coneGeometry args={[0.6, 0.8, 20, 1, true]} />
          <meshStandardMaterial color="#fff3d6" emissive="#ffcf7a" emissiveIntensity={night ? 1.6 : 0.3} side={THREE.DoubleSide} />
        </mesh>
      </group>
      <Rackets at={[-8.3, 7.3]} />
      {desk && (
        <group>
          {/* bàn học */}
          <Box size={[3.0, 0.14, 1.6]} pos={B(0, 0, 1.53)} mat={surface("woodgrain", "#a0682f")} r={0.04} />
          {[[-1.35, -0.65], [1.35, -0.65], [-1.35, 0.65], [1.35, 0.65]].map(([x, y], i) => (
            <Box key={i} size={[0.14, 1.46, 0.14]} pos={B(x, y, 0.73)} mat={surface("woodgrain", "#8a5a28")} r={0.03} />
          ))}
          {/* đèn bàn xanh lá */}
          <group position={B(1.2, 0.3, 1.6)}>
            <mesh position={[0, 0.05, 0]}>
              <cylinderGeometry args={[0.22, 0.25, 0.1, 16]} />
              <meshStandardMaterial color="#7be06a" />
            </mesh>
            <mesh position={[0, 0.45, 0]}>
              <cylinderGeometry args={[0.04, 0.04, 0.8, 8]} />
              <meshStandardMaterial color="#5cb84d" />
            </mesh>
            <mesh position={[0, 0.85, 0.12]} rotation={[R(30), 0, 0]}>
              <coneGeometry args={[0.28, 0.35, 16, 1, true]} />
              <meshStandardMaterial color="#7be06a" emissive="#fff2b0" emissiveIntensity={night ? 0.8 : 0} side={THREE.DoubleSide} />
            </mesh>
          </group>
        </group>
      )}
      {stools &&
        [-0.8, 0.8].map((x) => (
          <mesh key={x} position={B(x, 1.2, 0.4)} castShadow receiveShadow>
            <cylinderGeometry args={[0.35, 0.35, 0.8, 18]} />
            <meshStandardMaterial color="#3fa0ff" roughness={0.5} />
          </mesh>
        ))}
      <CeilingFan angle={fan} at={[0, 0.5]} />
    </group>
  );
};

/** Đèn của phòng khách theo giờ. */
export const NhaLights = ({ night }: { night?: boolean }) =>
  night ? (
    <NightLights
      lamps={[
        { at: B(-7.6, 6.6, 4.0), power: 45 },
        { at: B(1.0, 0.0, 2.6), power: 28, color: "#fff0b8", shadow: true },
        { at: B(0, -3, 6.5), power: 10, color: "#ffd9a0" },
      ]}
    />
  ) : (
    <DayLights />
  );

// ---------- BẾP ----------
export const Bep = ({ t }: { t: number }) => {
  const tile = useChecker("#ffffff", "#bfe6f2", 8, [3, 2]);
  const floorTile = useChecker("#e3e3e3", "#d0d0d0", 8, [3, 3]);
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[10, 10]} />
        <meshStandardMaterial map={floorTile} roughness={0.5} />
      </mesh>
      <mesh position={B(0, 4, 3.5)} receiveShadow>
        <planeGeometry args={[10, 7]} />
        <meshStandardMaterial map={tile} roughness={0.4} />
      </mesh>
      {[-5, 5].map((x) => (
        <mesh key={x} position={B(x, -1, 3.5)} rotation={[0, x < 0 ? Math.PI / 2 : -Math.PI / 2, 0]} receiveShadow>
          <planeGeometry args={[10, 7]} />
          <meshStandardMaterial map={tile} roughness={0.4} />
        </mesh>
      ))}
      <mesh position={B(0, -1, 7)} rotation={[Math.PI / 2, 0, 0]}>
        <planeGeometry args={[10, 10]} />
        <meshStandardMaterial color="#fbfbf6" />
      </mesh>
      {/* tủ bếp dài sát tường sau */}
      <Box size={[9.6, 1.9, 1.0]} pos={B(0, 3.45, 0.95)} color="#f2e6d0" r={0.05} />
      <Box size={[9.6, 0.1, 1.1]} pos={B(0, 3.42, 1.95)} color="#8a6a4a" r={0.02} />
      <Box size={[9.6, 1.4, 0.8]} pos={B(0, 3.55, 5.0)} color="#f2e6d0" r={0.05} />
      <WindowPane night size={[2.2, 1.6]} pos={B(2.5, 3.95, 3.8)} rot={[0, 0, 0]} />
      {/* tủ lạnh mint */}
      <Box size={[1.6, 3.6, 1.4]} pos={B(-4, 3.2, 1.8)} color="#9fe6cf" r={0.15} />
      <Box size={[0.08, 0.8, 0.08]} pos={B(-3.4, 2.45, 2.6)} color="#ffffff" r={0.03} />
      {/* đảo bếp */}
      <Box size={[4.0, 1.84, 1.4]} pos={B(0, 0.6, 0.92)} color="#b07a45" r={0.05} />
      <Box size={[4.2, 0.1, 1.5]} pos={B(0, 0.6, 1.88)} color="#f4efe6" r={0.03} />
      {/* bếp ga + lửa xanh + nồi canh */}
      <group position={B(-1.2, 0.6, 1.93)}>
        <Box size={[1.2, 0.1, 1.0]} color="#1d1d22" r={0.03} />
        <mesh position={[0, 0.09, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[0.32, 0.05, 8, 24]} />
          <meshBasicMaterial color="#4fc3ff" toneMapped={false} />
        </mesh>
        <mesh position={[0, 0.42, 0]} castShadow>
          <cylinderGeometry args={[0.55, 0.5, 0.6, 28]} />
          <meshStandardMaterial color="#c9ced6" metalness={0.8} roughness={0.25} />
        </mesh>
        <mesh position={[0, 0.7, 0]}>
          <cylinderGeometry args={[0.5, 0.5, 0.02, 28]} />
          <meshStandardMaterial color="#6fbf4a" roughness={0.3} />
        </mesh>
        <Steam t={t} />
      </group>
    </group>
  );
};

/** Hơi nước bay lên (lặp). */
export const Steam = ({ t }: { t: number }) => (
  <group position={[0, 0.8, 0]}>
    {[0, 1, 2, 3, 4].map((i) => {
      const ph = (((t * 0.7 + i / 5) % 1) + 1) % 1;
      return (
        <mesh key={i} position={[Math.sin(i * 2.1 + t) * 0.2, ph * 1.6, Math.cos(i * 1.7) * 0.15]} scale={0.25 + ph * 0.35}>
          <sphereGeometry args={[1, 12, 8]} />
          <meshStandardMaterial color="#ffffff" transparent opacity={0.55 * (1 - ph)} depthWrite={false} />
        </mesh>
      );
    })}
  </group>
);

export const BepLights = () => (
  <>
    <hemisphereLight args={["#ffe9c8", "#6a5a5a", 0.8]} />
    <pointLight position={B(0, 0, 6.5)} intensity={60} color="#ffd59a" distance={16} decay={1.5} castShadow shadow-mapSize={[1024, 1024]} shadow-bias={-0.002} />
    <directionalLight position={B(3, -8, 6)} intensity={0.5} color="#bcd0ff" />
  </>
);

// ---------- TRƯỜNG — lớp học ----------
export const Truong = () => {
  const floor = useChecker("#f6ead0", "#ecdcb8", 8, [5, 4]);
  return (
    <group>
      <RoomShell hx={9} hy={8} h={7} wall="#fff2a8" floor={floor} front floorSurf="tile" />
      {/* bảng xanh + chữ phấn */}
      <group position={B(0, 7.95, 4)}>
        <Box size={[8.4, 3.4, 0.1]} color="#8a5a34" r={0.03} />
        <Box size={[8, 3, 0.06]} pos={[0, 0, 0.04]} color="#2f6b4a" r={0} />
        <Label lines={["TRẢ BÀI"]} size={[5, 1.6]} pos={[0, 0.3, 0.09]} opts={{ size: 150, color: "#f4f4ec" }} />
      </group>
      {/* bàn cô giáo */}
      <Box size={[3.0, 0.14, 1.3]} pos={B(0, 6.0, 1.6)} color="#a0682f" r={0.04} />
      <Box size={[2.8, 1.5, 1.1]} pos={B(0, 6.0, 0.78)} color="#8a5a28" r={0.04} />
      {/* cửa sổ trái + tia nắng */}
      {[-4.5, 0, 4.5].map((y) => (
        <group key={y}>
          <WindowPane size={[2.2, 2.4]} pos={B(-8.95, y, 3.9)} rot={[0, Math.PI / 2, 0]} />
          <mesh position={B(-5.5, y - 1.2, 2.6)} rotation={[0, R(20), R(38)]}>
            <planeGeometry args={[1.6, 8]} />
            <meshBasicMaterial color="#fff4c0" transparent opacity={0.13} depthWrite={false} blending={THREE.AdditiveBlending} side={THREE.DoubleSide} />
          </mesh>
        </group>
      ))}
      {/* tường sau lớp: 3 poster + giá sách */}
      {[["#ff6d8f", -5], ["#3fd0ff", -1.5], ["#7be06a", 2]].map(([c, x]) => (
        <Box key={x as number} size={[2.0, 2.6, 0.04]} pos={B(x as number, -7.95, 4.4)} color={c as string} r={0} />
      ))}
      <group position={B(6, -7.6, 0)}>
        <Box size={[3, 3.6, 0.7]} pos={[0, 1.8, 0]} color="#a0682f" r={0.04} />
        {Array.from({ length: 12 }, (_, i) => (
          <Box key={i} size={[0.2, 0.9, 0.5]} pos={[-1.2 + (i % 6) * 0.45, 1.0 + Math.floor(i / 6) * 1.4, -0.05]} color={["#e84a3c", "#3fa0ff", "#ffd23a", "#7be06a"][i % 4]} r={0.02} />
        ))}
      </group>
      {/* bàn học sinh hai chỗ + ghế băng */}
      {[[-3.5, 1], [3.5, 1], [-3.5, -3], [3.5, -3]].map(([x, y]) => (
        <group key={`${x}${y}`}>
          <Box size={[3.2, 0.12, 1.2]} pos={B(x, y, 1.45)} color="#c08a4a" r={0.03} />
          <Box size={[3.0, 1.4, 0.1]} pos={B(x, y - 0.55, 0.75)} color="#a0682f" r={0.02} />
          <Box size={[3.2, 0.14, 0.7]} pos={B(x, y - 0.95, 0.85)} color="#a0682f" r={0.03} />
          {[-1.4, 1.4].map((dx) => (
            <Box key={dx} size={[0.12, 0.85, 0.12]} pos={B(x + dx, y - 0.95, 0.42)} color="#8a5a28" r={0.02} />
          ))}
        </group>
      ))}
    </group>
  );
};

export const TruongLights = () => <DayLights key1={B(-14, 2, 12)} amb={1.25} />;

// ---------- XÓM — ngõ đêm ----------
export const Xom = () => {
  const concrete = useCanvasTexture(
    256,
    256,
    (c) => {
      const rand = rng(11);
      c.fillStyle = "#8d8d92";
      c.fillRect(0, 0, 256, 256);
      for (let i = 0; i < 900; i++) {
        c.fillStyle = `rgba(${rand() > 0.5 ? "255,255,255" : "0,0,0"},0.05)`;
        c.fillRect(rand() * 256, rand() * 256, 3, 3);
      }
      c.fillStyle = "rgba(0,0,0,0.15)";
      c.fillRect(0, 126, 256, 3);
    },
    [2, 12],
  );
  const lit = (k: number) => k !== 1;
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={B(0, 6, 0)} receiveShadow>
        <planeGeometry args={[30, 50]} />
        <meshStandardMaterial map={concrete} roughness={0.9} />
      </mesh>
      {/* tường rào + mái tôn + nhà hai bên */}
      {[-1, 1].map((s) =>
        [-12, -4, 4, 12, 20].map((y, k) => (
          <group key={`${s}${y}`}>
            {!(s > 0 && k === 1) && <Box size={[0.3, 2.2, 7.8]} pos={B(s * 2.6, y, 1.1)} color={k % 2 ? "#d9cfbf" : "#cfc4b0"} r={0.03} />}
            <Box size={[6, 4.5, 7.4]} pos={B(s * 6.2, y, 2.25)} color={["#e8d2b0", "#c9e0d0", "#e6c8c8", "#d6d6ea", "#e8dca0"][k]} r={0.05} />
            <Box size={[7, 0.12, 8.2]} pos={B(s * 5.6, y, 4.6)} rot={[0, 0, s * R(-12)]} color="#7d8794" r={0.02} />
            {(s < 0 ? lit(k) : k === 1) && (
              <group position={B(s * 3.18, y, 3.0)} rotation={[0, s < 0 ? Math.PI / 2 : -Math.PI / 2, 0]}>
                <mesh>
                  <planeGeometry args={[1.8, 1.4]} />
                  <meshBasicMaterial color="#ffd98a" toneMapped={false} />
                </mesh>
                {s < 0 && (
                  // bóng phụ huynh cúi viết
                  <group position={[0.2, -0.45, 0.01]}>
                    <mesh position={[0, 0.62, 0]}>
                      <planeGeometry args={[0.36, 0.36]} />
                      <meshBasicMaterial color="#3a2a1a" />
                    </mesh>
                    <mesh position={[0, 0.2, 0]}>
                      <planeGeometry args={[0.6, 0.5]} />
                      <meshBasicMaterial color="#3a2a1a" />
                    </mesh>
                  </group>
                )}
              </group>
            )}
          </group>
        )),
      )}
      {/* đèn đường */}
      <group position={B(2.2, 2, 0)}>
        <mesh position={[0, 2.6, 0]}>
          <cylinderGeometry args={[0.07, 0.09, 5.2, 8]} />
          <meshStandardMaterial color="#4a4a52" />
        </mesh>
        <Box size={[0.9, 0.08, 0.08]} pos={[-0.4, 5.2, 0]} color="#4a4a52" r={0} />
        <mesh position={[-0.8, 5.05, 0]}>
          <sphereGeometry args={[0.2, 12, 8]} />
          <meshBasicMaterial color="#ffe6a0" toneMapped={false} />
        </mesh>
      </group>
    </group>
  );
};

export const XomLights = () => (
  <>
    <color attach="background" args={["#13204a"]} />
    <hemisphereLight args={["#4a5aa8", "#2a2238", 1.3]} />
    <directionalLight position={B(-6, -10, 14)} intensity={1.1} color="#9fb4ff" />
    <pointLight position={B(1.4, 2, 5.0)} intensity={140} color="#ffcf7a" distance={16} decay={1.4} castShadow shadow-mapSize={[1024, 1024]} shadow-bias={-0.002} />
    <pointLight position={B(-2.2, -4, 3)} intensity={25} color="#ffd98a" distance={8} />
    <pointLight position={B(-2.2, 4, 3)} intensity={25} color="#ffd98a" distance={8} />
    <pointLight position={B(1.8, -4.6, 2.6)} intensity={30} color="#ffd98a" distance={7} />
  </>
);

// ---------- đồ vật chung (dùng cho mọi bối cảnh; toạ độ Blender qua `at`, rotz độ) ----------
type Place = { at: [number, number] | [number, number, number]; rotz?: number };
/** solid: tên đồ vật cho bước kiểm chồng hình (renderer báo khi người đứng xuyên qua nó). */
const placed = ({ at, rotz = 0 }: Place, solid?: string) => ({
  position: B(at[0], at[1], at[2] ?? 0),
  rotation: [0, R(rotz), 0] as V3,
  userData: solid ? { robo: { kind: "solid", name: solid } } : undefined,
});
/** Bọc đồ vật tự dựng để bước kiểm chồng hình biết nó là vật rắn: <Solid name="bàn học">…</Solid>. */
export const Solid = ({ name, children }: { name: string; children: ReactNode }) => <group userData={{ robo: { kind: "solid", name } }}>{children}</group>;

/** Bàn gỗ: w×d, mặt bàn cao h. */
export const Table = ({ w = 3, d = 1.6, h = 1.6, color = "#a0682f", ...p }: Place & { w?: number; d?: number; h?: number; color?: string }) => (
  <group {...placed(p, "Table")}>
    <Box size={[w, 0.14, d]} pos={[0, h - 0.07, 0]} mat={surface("woodgrain", color)} r={0.04} />
    {[[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([sx, sz], i) => (
      <Box key={i} size={[0.14, h - 0.14, 0.14]} pos={[sx * (w / 2 - 0.15), (h - 0.14) / 2, sz * (d / 2 - 0.15)]} mat={surface("woodgrain", color)} r={0.03} />
    ))}
  </group>
);

/** Ghế đẩu tròn, cao h. */
export const Stool = ({ h = 0.8, r = 0.35, color = "#3fa0ff", ...p }: Place & { h?: number; r?: number; color?: string }) => (
  <group {...placed(p, "Stool")}>
    <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
      <cylinderGeometry args={[r, r, h, 18]} />
      <meshStandardMaterial color={color} roughness={0.5} />
    </mesh>
  </group>
);

/** Ghế tựa: mặt ngồi cao h, lưng ghế phía +Y Blender khi rotz=0 (người ngồi nhìn -Y). */
export const Chair = ({ h = 0.9, color = "#c08a4a", ...p }: Place & { h?: number; color?: string }) => (
  <group {...placed(p, "Chair")}>
    <Box size={[1.1, 0.12, 1.1]} pos={[0, h, 0]} mat={surface("woodgrain", color)} r={0.03} />
    <Box size={[1.1, 1.3, 0.12]} pos={[0, h + 0.7, -0.5]} mat={surface("woodgrain", color)} r={0.03} />
    {[[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([sx, sz], i) => (
      <Box key={i} size={[0.1, h, 0.1]} pos={[sx * 0.45, h / 2, sz * 0.45]} mat={surface("woodgrain", color)} r={0.02} />
    ))}
  </group>
);

/** Sofa (nhìn về -Y khi rotz=0), dài w; mặt đệm cao ~1.0. */
export const Sofa = ({ w = 4.5, color = "#e8323a", ...p }: Place & { w?: number; color?: string }) => (
  <group {...placed(p, "Sofa")}>
    <Box size={[w, 0.9, 1.6]} pos={[0, 0.55, 0]} mat={surface("fabric", color)} r={0.16} />
    <Box size={[w, 1.5, 0.45]} pos={[0, 1.45, -0.6]} mat={surface("fabric", color)} r={0.18} />
    <Box size={[0.45, 1.3, 1.6]} pos={[-w / 2 - 0.05, 0.85, 0]} mat={surface("fabric", color)} r={0.18} />
    <Box size={[0.45, 1.3, 1.6]} pos={[w / 2 + 0.05, 0.85, 0]} mat={surface("fabric", color)} r={0.18} />
  </group>
);

/** Giường: đệm cao ~1.0, gối ở phía +Y Blender khi rotz=0. */
export const Bed = ({ w = 3, l = 5, color = "#7fb3ff", ...p }: Place & { w?: number; l?: number; color?: string }) => (
  <group {...placed(p, "Bed")}>
    <Box size={[w, 0.6, l]} pos={[0, 0.3, 0]} mat={surface("woodgrain", "#a0682f")} r={0.05} />
    <Box size={[w - 0.1, 0.35, l - 0.1]} pos={[0, 0.78, 0]} mat={surface("fabric", "#ffffff")} r={0.1} />
    <Box size={[w - 0.1, 0.12, l * 0.62]} pos={[0, 1.0, l * 0.18]} mat={surface("fabric", color)} r={0.05} />
    <Box size={[w * 0.6, 0.3, 0.7]} pos={[0, 1.08, -l / 2 + 0.5]} mat={surface("fabric", "#ffffff")} r={0.12} />
    <Box size={[w, 1.6, 0.2]} pos={[0, 0.8, -l / 2]} mat={surface("woodgrain", "#8a5a28")} r={0.05} />
  </group>
);

/** Cửa ra vào (dựng sát tường; mặt cửa nhìn về -Y khi rotz=0). */
export const Door = ({ w = 2.2, h = 4.5, color = "#8a5a34", ...p }: Place & { w?: number; h?: number; color?: string }) => (
  <group {...placed(p)}>
    <Box size={[w, h, 0.12]} pos={[0, h / 2, 0]} mat={surface("woodgrain", color)} r={0.03} />
    <mesh position={[w / 2 - 0.35, h * 0.48, 0.1]}>
      <sphereGeometry args={[0.1, 10, 8]} />
      <meshStandardMaterial color="#f2c230" metalness={0.6} roughness={0.3} />
    </mesh>
  </group>
);

/** Cây xanh low-poly (thân + tán), cao ~h. */
export const Tree = ({ h = 6, leaf = "#4caf50", ...p }: Place & { h?: number; leaf?: string }) => (
  <group {...placed(p, "Tree")}>
    <mesh position={[0, h * 0.25, 0]} castShadow>
      <cylinderGeometry args={[0.25, 0.35, h * 0.5, 8]} />
      <meshStandardMaterial color="#8a5a34" roughness={0.8} />
    </mesh>
    {[[0, 0.62, 0, 0.34], [-0.18, 0.78, 0.1, 0.26], [0.2, 0.8, -0.1, 0.24]].map(([x, y, z, r], i) => (
      <mesh key={i} position={[x * h, y * h, z * h]} castShadow>
        <icosahedronGeometry args={[r * h, 0]} />
        <meshStandardMaterial color={leaf} roughness={0.7} flatShading />
      </mesh>
    ))}
  </group>
);

/** Đèn đường (cột + bóng sáng); thêm pointLight riêng nếu cần chiếu sáng. */
export const StreetLamp = ({ h = 5.2, ...p }: Place & { h?: number }) => (
  <group {...placed(p, "StreetLamp")}>
    <mesh position={[0, h / 2, 0]}>
      <cylinderGeometry args={[0.07, 0.09, h, 8]} />
      <meshStandardMaterial color="#4a4a52" />
    </mesh>
    <Box size={[0.9, 0.08, 0.08]} pos={[-0.4, h, 0]} color="#4a4a52" r={0} />
    <mesh position={[-0.8, h - 0.15, 0]}>
      <sphereGeometry args={[0.2, 12, 8]} />
      <meshBasicMaterial color="#ffe6a0" toneMapped={false} />
    </mesh>
  </group>
);

/** Bầu trời (màu nền) — dùng cho cảnh ngoài trời. */
export const Sky = ({ color = "#8fd0ff" }: { color?: string }) => <color attach="background" args={[color]} />;

/** Mặt đất ngoài trời (cỏ / bê tông / cát) cỡ w×l, tâm tại `at`. */
export const Ground = ({ w = 60, l = 60, color = "#7cc46a", at = [0, 0] as [number, number] }: { w?: number; l?: number; color?: string; at?: [number, number] }) => (
  <mesh rotation={[-Math.PI / 2, 0, 0]} position={B(at[0], at[1], 0)} receiveShadow>
    <planeGeometry args={[w, l]} />
    <meshStandardMaterial color={color} roughness={0.9} />
  </mesh>
);

const FloorTex = ({ kind, hx, hy, h, wall, ceiling, front }: { kind: string; hx: number; hy: number; h: number; wall: string; ceiling?: string; front?: boolean }) => {
  const wood = usePlanks(7);
  const tile = useChecker("#f6ead0", "#ecdcb8", 8, [Math.max(1, Math.round(hx / 2)), Math.max(1, Math.round(hy / 2))]);
  const plain = useCanvasTexture(8, 8, (c) => {
    c.fillStyle = kind.startsWith("#") ? kind : "#c8925a";
    c.fillRect(0, 0, 8, 8);
  });
  const floor = kind === "wood" ? wood : kind === "tile" ? tile : plain;
  return <RoomShell hx={hx} hy={hy} h={h} wall={wall} floor={floor} ceiling={ceiling} front={front} floorSurf={kind === "tile" ? "tile" : kind === "wood" ? "wood" : "plaster"} />;
};

/** Phòng kín dựng sẵn: sàn (floor = "wood" | "tile" | "#màu"), tường 3 phía (+ tường trước nếu front), trần.
 *  Kích thước Blender: x từ -hx..hx, y từ -hy..hy, cao h. Camera nên đặt bên trong phòng. */
export const Room = ({ hx = 9, hy = 8, h = 7.5, wall = "#fff0c8", floor = "wood", ceiling, front }: {
  hx?: number; hy?: number; h?: number; wall?: string; floor?: string; ceiling?: string; front?: boolean;
}) => <FloorTex kind={floor} hx={hx} hy={hy} h={h} wall={wall} ceiling={ceiling} front={front} />;
