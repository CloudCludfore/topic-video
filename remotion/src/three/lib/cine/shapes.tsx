// Khối mềm cho look "cine": hộp vát cạnh, gối phồng, trụ bo, lá cây. Hình học dựng một lần và cache theo tham số
// (nhiều vật cùng kích thước dùng chung một BufferGeometry). Kích thước theo three (x, y = cao, z) như Box của kit.
import { useMemo } from "react";
import * as THREE from "three/webgpu";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { V3 } from "../kit";
import { cineMaterial, type CineMatKind } from "./materials";

const geoCache = new Map<string, THREE.BufferGeometry>();
const cached = (key: string, make: () => THREE.BufferGeometry) => {
  let g = geoCache.get(key);
  if (!g) {
    g = make();
    geoCache.set(key, g);
  }
  return g;
};

/** Hình học hộp vát cạnh (dùng chung theo kích thước). size three [x, y, z], bevel = bán kính bo. */
export const roundedBoxGeo = (size: V3, bevel = 0.05, seg = 3) =>
  cached(`rb|${size.join()}|${bevel}|${seg}`, () => new RoundedBoxGeometry(size[0], size[1], size[2], seg, Math.min(bevel, Math.min(...size) / 2 - 1e-4)));

type MatProps = { kind?: CineMatKind; color?: string; mat?: THREE.Material };
const useMat = ({ kind = "plaster", color = "#ffffff", mat }: MatProps) => mat ?? cineMaterial(kind, color);

/** Hộp vát cạnh (bevel) với vật liệu cine. size/pos/rot theo three; shadow = đổ + nhận bóng. */
export const RoundedBox = ({ size, pos = [0, 0, 0], rot = [0, 0, 0], bevel = 0.05, shadow = true, ...m }: {
  size: V3; pos?: V3; rot?: V3; bevel?: number; shadow?: boolean;
} & MatProps) => (
  <mesh geometry={roundedBoxGeo(size, bevel)} material={useMat(m)} position={pos} rotation={rot} castShadow={shadow} receiveShadow />
);

/** Hình học gối phồng: hộp bo được thổi phồng giữa mặt, góc dẹt lại (như gối nhồi bông). puff 0…1. */
export const cushionGeo = (size: V3, puff = 0.6) =>
  cached(`cu|${size.join()}|${puff}`, () => {
    const g = mergeVertices(new RoundedBoxGeometry(size[0], size[1], size[2], 6, Math.min(...size) * 0.45).deleteAttribute("normal").deleteAttribute("uv"));
    const p = g.attributes.position;
    const hx = size[0] / 2, hy = size[1] / 2, hz = size[2] / 2;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i) / hx, y = p.getY(i) / hy, z = p.getZ(i) / hz;
      // phồng theo trục mỏng nhất (z hoặc y): lớn ở giữa, về 0 ở mép
      const thinZ = size[2] <= size[1];
      const a = x, b = thinZ ? y : z;
      const bulge = Math.max(0, 1 - a * a) * Math.max(0, 1 - b * b);
      const k = 1 + puff * 0.55 * bulge;
      const corner = 1 - 0.12 * puff * Math.abs(a * b); // góc hơi co vào
      if (thinZ) p.setXYZ(i, x * hx * corner, y * hy * corner, z * hz * k);
      else p.setXYZ(i, x * hx * corner, y * hy * k, z * hz * corner);
    }
    g.computeVertexNormals();
    return g;
  });

/** Gối/đệm phồng. size three [rộng, cao, dày]: trục mỏng nhất (y hoặc z) được thổi phồng. Mặc định vải (fabric). */
export const Cushion = ({ size, pos = [0, 0, 0], rot = [0, 0, 0], puff = 0.6, kind = "fabric", color = "#c4683f", mat }: {
  size: V3; pos?: V3; rot?: V3; puff?: number;
} & MatProps) => (
  <mesh geometry={cushionGeo(size, puff)} material={useMat({ kind, color, mat })} position={pos} rotation={rot} castShadow receiveShadow />
);

/** Trụ tròn vát mép (chân bàn, chậu, cốc thẳng): bán kính trên/dưới, cao h; bevel bo mép trên & dưới. */
export const RoundedCylinder = ({ rTop, rBottom = rTop, h, pos = [0, 0, 0], rot = [0, 0, 0], bevel = 0.03, seg = 24, open = false, ...m }: {
  rTop: number; rBottom?: number; h: number; pos?: V3; rot?: V3; bevel?: number; seg?: number; open?: boolean;
} & MatProps) => {
  const geo = cached(`rc|${rTop}|${rBottom}|${h}|${bevel}|${seg}|${open}`, () => {
    const b = Math.min(bevel, h / 2, rTop, rBottom);
    const pts: THREE.Vector2[] = [];
    if (!open) pts.push(new THREE.Vector2(0, -h / 2));
    for (let i = 0; i <= 4; i++) {
      const a = -Math.PI / 2 + (i / 4) * (Math.PI / 2);
      pts.push(new THREE.Vector2(rBottom - b + Math.cos(a) * b, -h / 2 + b + Math.sin(a) * b));
    }
    for (let i = 0; i <= 4; i++) {
      const a = (i / 4) * (Math.PI / 2);
      pts.push(new THREE.Vector2(rTop - b + Math.cos(a) * b, h / 2 - b + Math.sin(a) * b));
    }
    pts.push(new THREE.Vector2(0, h / 2));
    return new THREE.LatheGeometry(pts, seg);
  });
  return <mesh geometry={geo} material={useMat(m)} position={pos} rotation={rot} castShadow receiveShadow />;
};

/** Hình học vật tròn xoay từ biên dạng [bán kính, cao][] (cốc, bình, chậu). Cache theo biên dạng. */
export const latheGeo = (profile: [number, number][], seg = 28) =>
  cached(`la|${profile.flat().join()}|${seg}`, () => new THREE.LatheGeometry(profile.map(([r, y]) => new THREE.Vector2(r, y)), seg));

/** Vật tròn xoay theo biên dạng [bán kính, cao][] (từ dưới lên; muốn có thành dày thì đi lên mặt ngoài rồi xuống mặt trong). */
export const Lathe = ({ profile, pos = [0, 0, 0], rot = [0, 0, 0], seg = 28, ...m }: {
  profile: [number, number][]; pos?: V3; rot?: V3; seg?: number;
} & MatProps) => (
  <mesh geometry={latheGeo(profile, seg)} material={useMat(m)} position={pos} rotation={rot} castShadow receiveShadow />
);

/** Hình học một chiếc lá: phiến thon hai đầu, cong nhẹ dọc gân; gốc ở (0,0,0), lá dài theo +y. UV: u ngang, v dọc. */
export const leafGeo = (len = 1, wid = 0.4, curl = 0.25) =>
  cached(`lf|${len}|${wid}|${curl}`, () => {
    const g = new THREE.PlaneGeometry(1, 1, 4, 8);
    g.translate(0, 0.5, 0);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const v = p.getY(i);
      const u = p.getX(i) * 2; // −1…1
      const w = Math.sin(Math.PI * Math.pow(v, 0.8)) * wid * 0.5;
      p.setXYZ(i, u * w, v * len, curl * len * (v * v) - Math.abs(u) * w * 0.35); // cong về sau + lòng máng
    }
    g.computeVertexNormals();
    return g;
  });

/** Một cụm lá instanced (một draw call): leaves = [vị trí, quay Euler thứ tự YXZ (r[0] = nghiêng ra, r[1] = phương), tỉ lệ]. */
export const LeafCluster = ({ leaves, color = "#4f7d3a", len = 1, wid = 0.4, curl = 0.25 }: {
  leaves: { p: V3; r: V3; s: number }[]; color?: string; len?: number; wid?: number; curl?: number;
}) => {
  const mesh = useMemo(() => {
    const m = new THREE.InstancedMesh(leafGeo(len, wid, curl), cineMaterial("leaf", color), leaves.length);
    const o = new THREE.Object3D();
    const c = new THREE.Color();
    o.rotation.order = "YXZ";
    leaves.forEach((l, i) => {
      o.position.set(...l.p);
      o.rotation.set(...l.r);
      o.scale.setScalar(l.s);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      m.setColorAt(i, c.setScalar(0.85 + ((i * 0.37) % 0.3)));
    });
    m.castShadow = true;
    m.receiveShadow = true;
    return m;
  }, [leaves, color, len, wid, curl]);
  return <primitive object={mesh} />;
};
