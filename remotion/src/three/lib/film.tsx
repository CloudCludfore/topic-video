// Khối CHỈ cho renderer "film" (story.json "renderer": "film", three.js Phim): bối cảnh nướng sẵn bằng Blender và đèn
// diện tích (bóng mềm). Danh sách bối cảnh, chỗ đứng và đồ đạc của từng bối cảnh nằm trong mục "Baked film sets" của API3D.md.
import * as THREE from "three";
import type { V3 } from "./kit";

type FilmCfg = {
  unit: number; solids: { name: string; min: number[]; max: number[] }[];
  spots: Record<string, { at: [number, number]; rotz: number; sit?: number }>;
};
const cfgOf = (name: string): FilmCfg => {
  const f = (window as unknown as { __roboFilm?: { sets: Record<string, FilmCfg> } }).__roboFilm;
  if (!f) throw new Error('FilmSet / filmSpot chỉ dùng được với renderer "film"');
  const c = f.sets[name];
  if (!c) throw new Error(`không có bối cảnh film "${name}"; đang có: ${Object.keys(f.sets).join(", ") || "(chưa nướng bối cảnh nào)"}`);
  return c;
};

/** Chỗ đứng/ngồi đặt sẵn trong một bối cảnh nướng sẵn → { at, rotz, sit? } để trải vào nhân vật: <Kid t={t} {...filmSpot("bep_viet", "giua")} />. */
export const filmSpot = (set: string, spot: string): { at: [number, number]; rotz: number; sit?: number } => {
  const s = cfgOf(set).spots;
  const p = s[spot];
  if (!p) throw new Error(`bối cảnh ${set} không có chỗ "${spot}"; có: ${Object.keys(s).join(", ")}`);
  return p.sit === undefined ? { at: p.at, rotz: p.rotz } : { at: p.at, rotz: p.rotz, sit: p.sit };
};

const invisible = new THREE.MeshBasicMaterial();
/** Bối cảnh nướng sẵn: trọn căn phòng có vân bề mặt, nắng, ánh sáng dội, tia nắng, hơi nước. Mỗi shot đặt ĐÚNG MỘT, không
 *  kèm DayLights/Room. keyAt = điểm (Blender x, y, z) đèn chính rọi vào, đặt ở ngực–mặt nhân vật chính (bỏ trống: giữa phòng). */
export const FilmSet = ({ name, keyAt }: { name: string; keyAt?: [number, number, number] }) => {
  const c = cfgOf(name);
  return (
    <group userData={{ filmSet: name, filmKey: keyAt ? keyAt.map((x) => x / c.unit) : null }}>
      {c.solids.map((s, i) => {
        const [a, b] = [s.min, s.max].map((v) => v.map((x) => x * c.unit));
        return (
          <group key={i} userData={{ robo: { kind: "solid", name: s.name }, filmProxy: true }}>
            <mesh position={[(a[0] + b[0]) / 2, (a[2] + b[2]) / 2, -(a[1] + b[1]) / 2]} material={invisible}>
              <boxGeometry args={[b[0] - a[0], b[2] - a[2], b[1] - a[1]]} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};

/** Đèn diện tích bóng mềm (như softbox): đặt ở at, rọi về to (toạ độ B(...)), size = rộng × cao, power ~ 5–40. Dùng làm đèn
 *  viền/đèn nhấn trong FilmSet (tối đa 1 đèn thêm) hoặc chiếu cảnh tự dựng bằng khối @robo3d (tối đa 6). */
export const FilmArea = ({ at, to, size = [3, 3], power = 16, color = "#ffe2c0" }: { at: V3; to: V3; size?: [number, number]; power?: number; color?: string }) => (
  <group position={at} userData={{ filmArea: { to, size, power, color } }} />
);
