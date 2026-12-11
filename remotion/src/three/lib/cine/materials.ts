// Vật liệu PBR thủ tục cho look "cine" (TSL, chỉ chạy trên WebGPU). Mỗi loại MỘT bộ node dùng chung ở mức module:
// màu là tham số (material.color → materialColor; InstancedMesh.setColorAt cũng nhân vào) → một shader mỗi loại, dù
// bao nhiêu màu. Chi tiết bề mặt (khe ván, vân gỗ, sợi vải, sợi thảm) đi vào normal qua bump đạo hàm màn hình.
// Ý tưởng theo skill threejs-procedural-materials / procedural-fields (nhiễu theo toạ độ, bump từ chiều cao); code tự viết.
import * as THREE from "three/webgpu";
import {
  abs, faceDirection, float, floor, fract, hash, materialColor, max, min, mix, mx_fractal_noise_float, mx_noise_float,
  normalView, positionLocal, positionView, positionWorld, sin, smoothstep, uv, vec3,
} from "three/tsl";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;

/** Pháp tuyến nhiễu từ một node chiều cao h (đơn vị thế giới × scale) — bump theo đạo hàm màn hình, không cần UV/texture. */
export const bumpNormal = (h: N, scale = 1): N => {
  const sx = positionView.dFdx();
  const sy = positionView.dFdy();
  const n = normalView;
  const r1 = sy.cross(n);
  const r2 = n.cross(sx);
  const det = sx.dot(r1).mul(faceDirection);
  const hh = float(h).mul(scale);
  const grad = det.sign().mul(hh.dFdx().mul(r1).add(hh.dFdy().mul(r2)));
  return det.abs().mul(n).sub(grad).normalize();
};

const pw = positionWorld;
const pl = positionLocal;
const n3 = (p: N) => mx_noise_float(p); // −1…1

// ---------- sàn ván gỗ: ván chạy theo trục x (three), so le theo hàng ----------
const PLANK_W = 0.62; // bề ngang ván (đơn vị Blender ≈ 0.22 m với người 4.9)
const PLANK_L = 3.4;
const fRow = floor(pw.z.div(PLANK_W));
const fU = pw.x.add(hash(fRow.add(4096)).mul(PLANK_L)).div(PLANK_L);
const fId = floor(fU);
const fSeam = min(min(fract(fU), float(1).sub(fract(fU))).mul(PLANK_L), min(fract(pw.z.div(PLANK_W)), float(1).sub(fract(pw.z.div(PLANK_W)))).mul(PLANK_W));
const fGroove = smoothstep(0.0, 0.018, fSeam);
const fTone = hash(fId.add(fRow.mul(37)).add(8192));
const fGrain = n3(vec3(pw.x.mul(0.5).add(fId.mul(5.3)), pw.z.mul(22), fRow.mul(1.7)));
const fRing = sin(pw.z.mul(70).add(fGrain.mul(5)).add(fTone.mul(20))).mul(0.5).add(0.5);
const FLOOR = {
  color: materialColor.mul(fTone.mul(0.28).add(0.82)).mul(fGrain.mul(0.1).add(1)).mul(fRing.mul(0.08).add(0.95)).mul(fGroove.mul(0.55).add(0.45)),
  rough: float(0.32).add(fTone.mul(0.16)).add(fRing.mul(0.06)).add(float(1).sub(fGroove).mul(0.4)),
  normal: bumpNormal(fGroove.mul(0.012).add(fGrain.mul(0.0008)), 1),
};

// ---------- tường sơn: loang rất nhẹ + vân lăn sơn nhỏ ----------
const PLASTER = {
  color: materialColor.mul(mx_fractal_noise_float(pw.mul(0.6), 3, 2, 0.5, 1).mul(0.05).add(1)),
  rough: float(0.88).add(n3(pw.mul(4)).mul(0.04)),
  normal: bumpNormal(mx_fractal_noise_float(pw.mul(9), 2, 2, 0.5, 1).mul(0.0015).add(n3(pw.mul(40)).mul(0.0003)), 1),
};

// ---------- vải nhung/dệt: sợi nhỏ + gợn phồng; sheen ở vật liệu ----------
const fabN = n3(pw.mul(70));
const FABRIC = {
  color: materialColor.mul(fabN.mul(0.05).add(1)).mul(n3(pw.mul(1.8)).mul(0.06).add(1)),
  rough: float(0.86),
  normal: bumpNormal(fabN.mul(0.0012).add(mx_fractal_noise_float(pw.mul(3), 2, 2, 0.5, 1).mul(0.006)), 1),
};

// ---------- gỗ đồ đạc đánh véc-ni: thớ chạy theo trục x cục bộ ----------
const vG = n3(vec3(pl.x.mul(0.8), pl.y.mul(14), pl.z.mul(14)));
const vRing = sin(pl.y.mul(34).add(pl.z.mul(21)).add(vG.mul(5))).mul(0.5).add(0.5);
const VARNISH = {
  color: materialColor.mul(vRing.mul(0.16).add(0.9)).mul(vG.mul(0.08).add(1)),
  rough: float(0.4).add(vRing.mul(0.08)),
  normal: bumpNormal(vRing.mul(0.0006), 1),
};

// ---------- gốm men: gần như phẳng, lốm đốm men rất nhẹ ----------
const CERAMIC = {
  color: materialColor.mul(n3(pl.mul(9)).mul(0.03).add(1)),
  rough: float(0.22).add(n3(pl.mul(5)).mul(0.04)),
  normal: null as N,
};

// ---------- thảm: hoa văn theo UV mặt trên (viền + ô quả trám) + sợi lông ----------
const u0 = uv().x;
const v0 = uv().y;
const edge = min(min(u0, float(1).sub(u0)), min(v0, float(1).sub(v0)));
const band1 = smoothstep(0.045, 0.05, edge).mul(float(1).sub(smoothstep(0.08, 0.085, edge)));
const band2 = smoothstep(0.11, 0.115, edge).mul(float(1).sub(smoothstep(0.13, 0.135, edge)));
const dia = abs(fract(u0.mul(5)).sub(0.5)).add(abs(fract(v0.mul(3.5)).sub(0.5)));
const diaLine = smoothstep(0.3, 0.32, dia).mul(float(1).sub(smoothstep(0.36, 0.38, dia))).mul(smoothstep(0.15, 0.155, edge));
const pile = n3(pw.mul(110));
const RUG = {
  color: mix(mix(materialColor, vec3(0.86, 0.8, 0.68), max(band1, diaLine.mul(0.8))), materialColor.mul(0.45), band2)
    .mul(pile.mul(0.12).add(1))
    .mul(n3(pw.mul(1.3)).mul(0.06).add(1)),
  rough: float(0.97),
  normal: bumpNormal(pile.mul(0.0015).add(diaLine.mul(-0.002)), 1),
};

// ---------- kính: phản chiếu môi trường, gần như trong suốt ----------
const GLASS = { color: materialColor, rough: float(0.04), normal: null as N };

// ---------- giấy/bìa sách mờ (dùng InstancedMesh.setColorAt cho từng cuốn) ----------
const PAPER = {
  color: materialColor.mul(n3(pw.mul(18)).mul(0.04).add(1)),
  rough: float(0.72),
  normal: null as N,
};

// ---------- lá cây: gân giữa + gân bên theo UV (u ngang lá, v dọc lá) ----------
const lu = abs(uv().x.sub(0.5));
const mid = float(1).sub(smoothstep(0.0, 0.03, lu));
const side = smoothstep(0.82, 0.98, sin(uv().y.sub(lu.mul(0.9)).mul(46)).mul(0.5).add(0.5)).mul(smoothstep(0.03, 0.08, lu));
const LEAF = {
  color: materialColor.mul(mix(float(0.8), float(1.15), uv().y)).mul(mid.mul(0.35).add(side.mul(0.12)).add(1)),
  rough: float(0.55).add(mid.mul(0.1)),
  normal: bumpNormal(mid.mul(-0.004).add(side.mul(-0.001)), 1),
};

const KINDS = { floor: FLOOR, plaster: PLASTER, fabric: FABRIC, varnish: VARNISH, ceramic: CERAMIC, rug: RUG, glass: GLASS, paper: PAPER, leaf: LEAF };

/** Các loại vật liệu cine: floor (sàn ván), plaster (tường sơn), fabric (nhung/dệt sofa), varnish (gỗ véc-ni),
 *  ceramic (gốm men), rug (thảm hoa văn theo UV), glass (kính), paper (bìa sách/giấy), leaf (lá, hai mặt). */
export type CineMatKind = keyof typeof KINDS;

const cache = new Map<string, THREE.Material>();

/** Vật liệu cine dùng chung theo (kind, color) — gọi thoải mái trong render, cùng tham số trả cùng object. */
export const cineMaterial = (kind: CineMatKind, color: THREE.ColorRepresentation = "#ffffff"): THREE.Material => {
  const key = `${kind}|${new THREE.Color(color).getHexString()}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const k = KINDS[kind];
  const phys = kind === "fabric" || kind === "ceramic" || kind === "varnish" || kind === "glass";
  const m = phys ? new THREE.MeshPhysicalNodeMaterial() : new THREE.MeshStandardNodeMaterial();
  m.color = new THREE.Color(color);
  m.colorNode = k.color;
  m.roughnessNode = k.rough;
  if (k.normal) m.normalNode = k.normal;
  m.metalness = 0;
  const p = m as THREE.MeshPhysicalNodeMaterial;
  if (kind === "fabric") {
    p.sheen = 1;
    p.sheenColor = new THREE.Color(color).lerp(new THREE.Color("#ffffff"), 0.45);
    p.sheenRoughness = 0.45;
  }
  if (kind === "ceramic") {
    p.clearcoat = 1;
    p.clearcoatRoughness = 0.08;
  }
  if (kind === "varnish") {
    p.clearcoat = 0.55;
    p.clearcoatRoughness = 0.22;
  }
  if (kind === "glass") {
    m.transparent = true;
    m.opacity = 0.14;
    m.depthWrite = false;
    p.ior = 1.5;
  }
  if (kind === "leaf") m.side = THREE.DoubleSide;
  cache.set(key, m);
  return m;
};
