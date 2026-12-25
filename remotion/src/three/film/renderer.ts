// Renderer "film": mỗi khung cộng dồn nhiều lượt raster, mỗi lượt xê dịch ống kính (xoá phông), thời gian (nhoè chuyển
// động), điểm ảnh (khử răng cưa) và điểm sáng trên từng đèn diện tích (bóng mềm thật). Ánh sáng dội trong bối cảnh đã nướng
// sẵn bằng Blender (remotion/film); nhân vật nhận ánh sáng dội từ lưới điểm đo. Màu phim: LUT AgX của Blender.
// Toạ độ trong file này: mét, Z hướng lên.
import * as THREE from "three";
import * as S from "./shaders";
import { MapArray, type Snapshot } from "./snapshot";
import { atlasLayers } from "../lib/nhanvat";

/* eslint-disable @typescript-eslint/no-explicit-any */
export type SetConfig = {
  title: string; unit: number; bounds: [number[], number[]]; area: string[]; gloss: string[]; sun: string;
  sunNear: { c: number[]; r: number; d: number }; sunFar: { c: number[]; r: number; d: number }; pointOnPeople: string[];
  pano: number[]; probes: { min: number[]; max: number[]; n: number[] }; key?: { light: string; target: number[] };
  solids: { name: string; min: number[]; max: number[] }[]; spots: Record<string, { at: [number, number]; rotz: number; sit?: number }>;
  cam: { x: number[]; y: number[]; z: number[] };
  movers?: Record<string, { name: string; at: number[]; rotz: number }>;
  mirrors?: Record<string, { name: string; at: number[]; n: number[]; w: number; h: number }>;
};
export type FilmProps = { url: string; sets: Record<string, SetConfig>; spp: number; sub: number; debug?: number; nhanVat?: string[]; nguoi?: string };

type Lamp = { m: THREE.Matrix4; sx: number; sy: number; e: number; c: THREE.Vector3; spec: number };
type SetData = {
  cfg: SetConfig; scenes: { stat: THREE.Mesh[]; em: THREE.Mesh | null; floor: THREE.Mesh; steam: THREE.Mesh | null; dust: THREE.Mesh | null; beam: THREE.Mesh | null };
  movers: { id: string; main: THREE.Mesh; cast: THREE.Mesh; m: { value: THREE.Matrix4 }; box: THREE.Box3 }[];
  /** gương phẳng: mặt phẳng n·p = d (mét), các góc tấm gương, lưới để vẽ */
  mirrors: { n: THREE.Vector3; d: number; pts: THREE.Vector3[]; mesh: THREE.Mesh }[];
  shadow: THREE.Mesh[]; lamps: (Lamp & { name: string })[]; sun: { m: THREE.Matrix4; e: number; c: THREE.Vector3; angle: number }; points: { p: THREE.Vector3; c: THREE.Vector3 }[];
  sky: number[]; pano: THREE.Texture; sh: THREE.Data3DTexture; cards: { c: THREE.Vector3; s: number; z: number }[]; dispose: () => void;
};
const V = (...a: number[]) => new THREE.Vector3(...a);
const fr = (x: number) => x - Math.floor(x);
/** Dãy ít trùng 2 chiều; d = kênh (mỗi đèn/ống kính một kênh). */
const seq = (k: number, d: number) => [fr(0.5 + (k + 1) * 0.7548776662 + d * 0.3819660113), fr(0.5 + (k + 1) * 0.569840291 + d * 0.7236067977)];
const vdc = (k: number, b: number) => {
  let f = 1, r = 0;
  for (k++; k; k = Math.floor(k / b)) f /= b, r += f * (k % b);
  return r;
};
const disk = ([u, v]: number[]) => [Math.sqrt(u) * Math.cos(6.2831853 * v), Math.sqrt(u) * Math.sin(6.2831853 * v)];
/** Đường cong màu đi qua các điểm (spline bậc ba tự nhiên), 256 mẫu. */
const curve = (pts: [number, number][]) => {
  const n = pts.length, m = new Array(n).fill(0), c = new Array(n).fill(0), d = new Array(n).fill(0);
  for (let i = 1; i < n - 1; i++) {
    const h0 = pts[i][0] - pts[i - 1][0], h1 = pts[i + 1][0] - pts[i][0];
    const y = 6 * ((pts[i + 1][1] - pts[i][1]) / h1 - (pts[i][1] - pts[i - 1][1]) / h0);
    const w = 2 * (h0 + h1) - h0 * c[i - 1];
    c[i] = h1 / w;
    d[i] = (y - h0 * d[i - 1]) / w;
  }
  for (let i = n - 2; i > 0; i--) m[i] = d[i] - c[i] * m[i + 1];
  return Array.from({ length: 256 }, (_, q) => {
    const x = q / 255;
    let i = 0;
    while (i < n - 2 && x > pts[i + 1][0]) i++;
    const h = pts[i + 1][0] - pts[i][0], a = (pts[i + 1][0] - x) / h, b = 1 - a;
    return Math.min(1, Math.max(0, a * pts[i][1] + b * pts[i + 1][1] + (((a ** 3 - a) * m[i] + (b ** 3 - b) * m[i + 1]) * h * h) / 6));
  });
};

const FOV = 140; // góc bản đồ bóng của đèn diện tích
const UP = V(0, 0, 1);

export class FilmRenderer {
  maps = new MapArray();
  private U: Record<string, { value: any }>;
  private sets = new Map<string, SetData>();
  private rtL: THREE.WebGLRenderTarget[];
  private rtSun: THREE.WebGLRenderTarget[];
  private rtAmb: THREE.WebGLRenderTarget;
  private rMain: THREE.WebGLRenderTarget;
  private rMir: THREE.WebGLRenderTarget;
  private rWall: THREE.WebGLRenderTarget | null = null; // ảnh trong gương; chỉ tạo khi bối cảnh có gương
  private rAcc: THREE.WebGLRenderTarget;
  private rTone: THREE.WebGLRenderTarget;
  private rB: THREE.WebGLRenderTarget[];
  private cam = new THREE.Camera();
  private dyn: { main: THREE.Mesh; cast: THREE.Mesh; amb: THREE.Mesh };
  private quads: Record<string, THREE.Mesh>;
  private partTex: THREE.DataTexture[] = [];
  private studio: THREE.Texture;
  private gl: WebGL2RenderingContext;
  private empty3d = new THREE.Data3DTexture(new Uint8Array(4), 1, 1, 1);
  private lut: THREE.Data3DTexture | null = null;
  private SM = 4096;
  private nv = 0; // số lớp ảnh nhân vật đang nằm trên GPU

  constructor(private R: THREE.WebGLRenderer, private W: number, private H: number, private P: FilmProps) {
    const gl = (this.gl = R.getContext() as WebGL2RenderingContext);
    for (const e of ["EXT_float_blend", "OES_texture_float_linear", "EXT_color_buffer_float"]) gl.getExtension(e);
    R.debug.onShaderError = (g, p, v, f) => {
      throw new Error(`shader film: ${g.getProgramInfoLog(p)} ${g.getShaderInfoLog(v)} ${(g.getShaderInfoLog(f) || "").slice(0, 1200)}`);
    };
    const shadow = (s: number) => {
      const t = new THREE.WebGLRenderTarget(s, s, { format: THREE.RedFormat, type: THREE.UnsignedByteType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
      const d = new THREE.DepthTexture(s, s, THREE.UnsignedIntType);
      d.compareFunction = THREE.LessEqualCompare;
      d.magFilter = d.minFilter = THREE.LinearFilter;
      t.depthTexture = d;
      return t;
    };
    const rt = (w: number, h: number, type: THREE.TextureDataType, depth = false, count = 1) =>
      new THREE.WebGLRenderTarget(w, h, { type, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: depth, count });
    this.rtL = Array.from({ length: S.NL }, () => shadow(this.SM));
    this.rtSun = [shadow(4096), shadow(4096)];
    this.rtAmb = shadow(1024);
    this.rMain = rt(W, H, THREE.HalfFloatType, true);
    this.rMir = rt(W, H, THREE.HalfFloatType, true);
    this.rAcc = rt(W, H, THREE.FloatType, false, 2);
    this.rTone = rt(W, H, THREE.HalfFloatType);
    this.rB = [0, 1].map(() => rt(W >> 1, H >> 1, THREE.HalfFloatType));
    // đèn không dùng tới vẫn chiếm một sampler bóng: phải có texture thật (đã xoá về "không che") ngay từ đầu
    for (const t of [...this.rtL, ...this.rtSun, this.rtAmb]) R.setRenderTarget(t), R.clear(true, true, false);
    R.setRenderTarget(null);
    const cv = [...curve([[0, 0], [0.6, 0], [0.85, 0.45], [1, 1]]), ...curve([[0, 0], [0.22, 0.225], [0.6, 0.665], [1, 1]])];
    const tCurve = new THREE.DataTexture(new Float32Array(cv.flatMap((x) => [x, 0, 0, 1])), 256, 2, THREE.RGBAFormat, THREE.FloatType);
    tCurve.magFilter = tCurve.minFilter = THREE.LinearFilter;
    tCurve.needsUpdate = true;
    this.studio = studioPano();
    this.empty3d.needsUpdate = true;
    const arr = <T,>(n: number, f: () => T) => Array.from({ length: n }, f);
    this.U = {
      uPass: { value: 0 }, uSeed: { value: 0 }, uK: { value: P.spp }, uDebug: { value: P.debug ?? 0 }, uT: { value: 0 },
      uEye: { value: V() }, uVP: { value: new THREE.Matrix4() }, uCamVP: { value: new THREE.Matrix4() }, uMirror: { value: 1 }, uRef: { value: new THREE.Matrix4() }, uClip: { value: new THREE.Vector4(0, 0, 0, 1) }, tWall: { value: null }, uLive: { value: 0 },
      uL: { value: arr(S.NL, () => ({ p: V(), n: V(0, 0, -1), e: 0, c: V(), w: 0, spec: 0, vp: new THREE.Matrix4(), tex: (2 * Math.tan((FOV * Math.PI) / 360)) / this.SM })) },
      tS: { value: this.rtL.map((r) => r.depthTexture) }, uSunD: { value: V(0, 0, 1) }, uSunC: { value: V() }, uSunVP: { value: arr(2, () => new THREE.Matrix4()) },
      tSun: { value: this.rtSun.map((r) => r.depthTexture) }, uSunTex: { value: [0, 0] }, uAmbD: { value: V(0, 0, 1) }, uAmbVP: { value: new THREE.Matrix4() },
      tAmb: { value: this.rtAmb.depthTexture }, uPt: { value: arr(S.NPT, () => new THREE.Vector4()) }, uPtC: { value: arr(S.NPT, () => V()) },
      uRes: { value: new THREE.Vector2(W, H) }, uBRes: { value: new THREE.Vector2(W >> 1, H >> 1) }, tMir: { value: this.rMir.texture }, tMain: { value: this.rMain.texture },
      tAcc: { value: this.rAcc.textures[0] }, tRaw: { value: this.rAcc.textures[1] }, uInv: { value: 1 / P.spp }, uDust: { value: arr(4, () => V()) },
      uHasSet: { value: false }, uBmin: { value: V() }, uBmax: { value: V(1, 1, 1) }, tPano: { value: this.studio }, uPanoP: { value: V() }, uPanoK: { value: V(1, 1, 1) },
      tSH: { value: this.empty3d }, uSHmin: { value: V() }, uSHmax: { value: V(1, 1, 1) }, uSHn: { value: V(1, 1, 1) },
      uSky: { value: V() }, uGnd: { value: V() }, uFillD: { value: [V(0, 0, 1), V(0, 0, 1)] }, uFillC: { value: [V(), V()] },
      tPart: { value: null }, tMaps: { value: this.maps.tex }, tNV: { value: new THREE.DataArrayTexture(new Uint8Array(4), 1, 1, 1) }, tCurve: { value: tCurve }, tLut: { value: null }, uN: { value: 48 },
    };
    const dynM = this.mat(S.VS_DYN, S.FS_MAIN, { uCast: { value: 0 } }, { ...this.def(), DYN: 1 });
    const mk = (m: THREE.Material) => mesh(new THREE.BufferGeometry(), m);
    this.dyn = {
      main: mk(dynM), cast: mk(this.mat(S.VS_DYN, S.FS_SHADOW, { uCast: { value: 1 } }, {}, { colorWrite: false })),
      amb: mk(this.mat(S.VS_DYN, S.FS_SHADOW, { uCast: { value: 2 } }, {}, { colorWrite: false })),
    };
    const q = (f: string, un = {}, o = {}) => mesh(new THREE.PlaneGeometry(2, 2), this.mat(S.VS_QUAD, f, un, {}, { depthTest: false, depthWrite: false, ...o }));
    const sig = (10 * W) / 720 / 2;
    this.quads = {
      acc: q(S.FS_ACC, {}, ADD), tone: q(S.FS_TONE),
      bx: q(S.FS_BLUR, { tIn: { value: this.rTone.texture }, uStep: { value: new THREE.Vector2(1 / (W >> 1), 0) }, uSig: { value: sig }, uFirst: { value: true } }),
      by: q(S.FS_BLUR, { tIn: { value: this.rB[0].texture }, uStep: { value: new THREE.Vector2(0, 1 / (H >> 1)) }, uSig: { value: sig }, uFirst: { value: false } }),
      grade: q(S.FS_GRADE, { tIn: { value: this.rTone.texture }, tBloom: { value: this.rB[1].texture } }),
    };
  }

  private def() {
    return { NL: S.NL, NPT: S.NPT, LIGHTS: Array.from({ length: S.NL }, (_, i) => `GET(${i})`).join(" ") };
  }
  private mat(vs: string, fs: string, un: Record<string, { value: any }> = {}, def: Record<string, any> = {}, o: Record<string, any> = {}) {
    return new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: vs, fragmentShader: S.COMMON + fs, uniforms: { ...this.U, ...un }, defines: def, side: THREE.DoubleSide, toneMapped: false, ...o });
  }

  // ---------- dữ liệu nướng sẵn ----------
  // Đường dẫn dạng /raw/<bối cảnh>/<file, dấu chấm thành "~">: không có đuôi .bin để trình tải file (IDM…) không chặn lấy.
  private async raw(path: string) {
    const r = await fetch(`${this.P.url}/raw/${path.replaceAll(".", "~")}`);
    if (!r.ok) throw new Error(`thiếu dữ liệu bối cảnh ${path} (${r.status}) — chạy: python -m robo_runner.film_sets build ${path.split("/")[0]}`);
    const b = await r.arrayBuffer();
    if (!b.byteLength) throw new Error(`dữ liệu bối cảnh ${path} rỗng`);
    return b;
  }
  private async loadLut(name: string) {
    if (this.lut) return;
    const n = 48;
    const t = (this.lut = new THREE.Data3DTexture(new Float32Array(await this.raw(`${name}/lut.bin`)), n, n, n));
    t.type = THREE.FloatType;
    t.minFilter = t.magFilter = THREE.LinearFilter;
    t.needsUpdate = true;
    this.U.tLut.value = t;
  }
  async loadSet(name: string): Promise<SetData> {
    const hit = this.sets.get(name);
    if (hit) return hit;
    const cfg = this.P.sets[name];
    if (!cfg) throw new Error(`không có bối cảnh film "${name}"; đang có: ${Object.keys(this.P.sets).join(", ") || "(chưa nướng bối cảnh nào)"}`);
    const json = async (f: string) => JSON.parse(new TextDecoder().decode(await this.raw(`${name}/${f}`)));
    const J = await json("canh.json"), lm = await json("lm.json");
    const trash: { dispose: () => void }[] = [];
    const keep = <T extends { dispose: () => void }>(x: T) => (trash.push(x), x);
    const geo = async (n: string) => {
      const [v, i] = await Promise.all([this.raw(`${name}/${n}.v.bin`), this.raw(`${name}/${n}.i.bin`)]);
      const b = new THREE.InterleavedBuffer(new Float32Array(v), 12);
      const g = keep(new THREE.BufferGeometry());
      g.setAttribute("position", new THREE.InterleavedBufferAttribute(b, 3, 0));
      g.setAttribute("normal", new THREE.InterleavedBufferAttribute(b, 3, 3));
      g.setAttribute("uv2", new THREE.InterleavedBufferAttribute(b, 2, 6));
      g.setAttribute("mat", new THREE.InterleavedBufferAttribute(b, 4, 8));
      g.setIndex(new THREE.BufferAttribute(new Uint32Array(i), 1));
      return g;
    };
    const img = async (n: string) => {
      const bm = await createImageBitmap(new Blob([await this.raw(`${name}/${n}`)], { type: "image/png" }), { imageOrientation: "flipY", premultiplyAlpha: "none", colorSpaceConversion: "none" });
      const t = keep(new THREE.Texture(bm as any));
      t.flipY = false;
      t.colorSpace = n.includes("_c") ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.minFilter = THREE.LinearMipmapLinearFilter;
      t.anisotropy = 16;
      t.onUpdate = () => bm.close(); // đã lên GPU: trả 268 MB RAM mỗi ảnh
      t.needsUpdate = true;
      return t;
    };
    const half = async (n: string, w: number, h: number, wrap = false) => {
      const t = keep(new THREE.DataTexture(new Uint16Array(await this.raw(`${name}/${n}`)), w, h, THREE.RGBAFormat, THREE.HalfFloatType));
      t.magFilter = THREE.LinearFilter;
      t.minFilter = THREE.LinearMipmapLinearFilter;
      t.generateMipmaps = true;
      if (wrap) t.wrapS = THREE.RepeatWrapping;
      t.needsUpdate = true;
      return t;
    };
    const opt = (k: string) => (J[k] ? geo(k) : null);
    const [gs, gd, ge, gt, gh, gb, sc, snr, dc, dnr, sl, dl, pano, shb] = await Promise.all([
      geo("san"), geo("do"), geo("em"), opt("tia"), opt("hoi"), opt("bui"), img("san_c.png"), img("san_nr.png"), img("do_c.png"), img("do_nr.png"),
      half("san_l.bin", lm.san[0], lm.san[1]), half("do_l.bin", lm.do[0], lm.do[1]), half("pano.bin", 2048, 1024, true), this.raw(`${name}/sh.bin`), this.loadLut(name),
    ]);
    const n = cfg.probes.n;
    const sh = keep(new THREE.Data3DTexture(new Float32Array(shb), n[0], n[1], n[2] * 9));
    sh.type = THREE.FloatType;
    sh.minFilter = sh.magFilter = THREE.LinearFilter;
    sh.needsUpdate = true;
    const stat = (c: THREE.Texture, nr: THREE.Texture, l: THREE.Texture, def = {}) =>
      keep(this.mat(S.VS_STATIC, S.FS_MAIN, { tCol: { value: c }, tNR: { value: nr }, tLM: { value: l } }, { ...this.def(), ...def }));
    const cast = keep(this.mat(S.VS_STATIC, S.FS_SHADOW, {}, {}, { colorWrite: false }));
    const movers = await Promise.all(Object.keys(cfg.movers ?? {}).map(async (id) => {
      const [g, c, nr] = await Promise.all([geo(`dong_${id}`), img(`dong_${id}_c.png`), img(`dong_${id}_nr.png`)]);
      const m = { value: new THREE.Matrix4() };
      const p = g.attributes.position as THREE.InterleavedBufferAttribute, box = new THREE.Box3(), v = V();
      for (let i = 0; i < p.count; i++) box.expandByPoint(v.fromBufferAttribute(p, i));
      return {
        id, m, box, main: mesh(g, keep(this.mat(S.VS_STATIC, S.FS_MAIN, { tCol: { value: c }, tNR: { value: nr }, uMove: m }, { ...this.def(), MOVE: 1 }))),
        cast: mesh(g, keep(this.mat(S.VS_STATIC, S.FS_SHADOW, { uMove: m }, { MOVE: 1 }, { colorWrite: false }))),
      };
    }));
    // gương: mỗi mặt phẳng một lưới con (dùng chung đỉnh) vì mỗi mặt phẳng cần một lượt soi riêng
    const mirrors: SetData["mirrors"] = [];
    if (J.mirrors?.length) {
      const g = await geo("guong"), fs = keep(this.mat(S.VS_STATIC, S.FS_GUONG));
      const p = g.attributes.position as THREE.InterleavedBufferAttribute, plane = g.attributes.mat as THREE.InterleavedBufferAttribute, ix = g.index!.array;
      (J.mirrors as { n: number[]; d: number }[]).forEach((m, k) => {
        const own = Array.from(ix).filter((i) => Math.round(plane.getX(i)) === k);
        const part = keep(new THREE.BufferGeometry());
        for (const a of ["position", "normal", "uv2", "mat"]) part.setAttribute(a, g.attributes[a]);
        part.setIndex(new THREE.BufferAttribute(new Uint32Array(own), 1));
        mirrors.push({ n: V(...m.n), d: m.d, pts: [...new Set(own)].map((i) => V(p.getX(i), p.getY(i), p.getZ(i))), mesh: mesh(part, fs) });
      });
    }
    const lamp = (l: any) => ({ name: l.name, m: new THREE.Matrix4().fromArray(l.m), sx: l.sx, sy: l.sy, e: l.e, c: V(...l.c), spec: cfg.gloss.includes(l.name) ? 1 : 0 });
    const byName = (k: string) => {
      const l = J.lights.find((x: any) => x.name === k);
      if (!l) throw new Error(`set.json của ${name}: không có đèn ${k}`);
      return l;
    };
    const sun = byName(cfg.sun);
    // tấm hơi nước: nhớ tâm + độ lệch ngang từng đỉnh để mỗi khung xoay tấm về phía máy quay
    const cards: SetData["cards"] = [];
    if (gh) {
      const p = gh.attributes.position as THREE.InterleavedBufferAttribute, m = gh.attributes.mat as THREE.InterleavedBufferAttribute;
      const box = new Map<number, THREE.Box3>();
      for (let i = 0; i < p.count; i++) box.set(m.getX(i), (box.get(m.getX(i)) ?? new THREE.Box3()).expandByPoint(V(p.getX(i), p.getY(i), p.getZ(i))));
      const uv = gh.attributes.uv2;
      for (let i = 0; i < p.count; i++) {
        const c = box.get(m.getX(i))!.getCenter(V());
        cards.push({ c, s: Math.hypot(p.getX(i) - c.x, p.getY(i) - c.y) * (uv.getX(i) < 0.5 ? -1 : 1), z: p.getZ(i) });
      }
    }
    const premul = { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor };
    const data: SetData = {
      cfg,
      scenes: {
        stat: [mesh(gd, stat(dc, dnr, dl))], floor: mesh(gs, stat(sc, snr, sl, { FLOOR: 1 })), em: mesh(ge, keep(this.mat(S.VS_STATIC, S.FS_EMIS))),
        steam: gh && mesh(gh, keep(this.mat(S.VS_STATIC, S.FS_STEAM, {}, {}, premul)), 5), dust: gb && mesh(gb, keep(this.mat(S.VS_DUST, S.FS_DUST))),
        beam: gt && mesh(gt, keep(this.mat(S.VS_STATIC, S.FS_BEAM, {}, {}, ADD))),
      },
      movers, mirrors, shadow: [mesh(gd, cast), mesh(gs, cast)],
      lamps: cfg.area.map((k) => lamp(byName(k))),
      sun: { m: new THREE.Matrix4().fromArray(sun.m), e: sun.e, c: V(...sun.c), angle: sun.angle },
      points: cfg.pointOnPeople.map((k) => byName(k)).map((l: any) => ({ p: V(l.m[12], l.m[13], l.m[14]), c: V(...l.c).multiplyScalar(l.e / (4 * Math.PI) / Math.PI) })),
      sky: J.sky, pano, sh, cards, dispose: () => trash.forEach((x) => x.dispose()),
    };
    for (const [k, old] of [...this.sets].slice(0, Math.max(0, this.sets.size - 1))) old.dispose(), this.sets.delete(k); // giữ tối đa 2 bối cảnh trong VRAM
    this.sets.set(name, data);
    return data;
  }

  // ---------- một khung ----------
  private draw(target: THREE.WebGLRenderTarget | null, ...m: (THREE.Mesh | null)[]) {
    const s = new THREE.Scene();
    s.matrixWorldAutoUpdate = false;
    s.children = m.filter((x): x is THREE.Mesh => !!x);
    this.R.setRenderTarget(target);
    this.R.render(s, this.cam);
    s.children = [];
  }
  /** Nhìn thẳng (không soi gương). */
  private look1(eye?: THREE.Vector3) {
    this.U.uMirror.value = 1;
    this.U.uRef.value.identity();
    this.U.uClip.value.set(0, 0, 0, 1);
    if (eye) this.U.uEye.value.copy(eye);
  }
  /** Soi gương qua mặt phẳng n·p = d (n quay về phía người xem). */
  private lookIn(n: THREE.Vector3, d: number, eye: THREE.Vector3) {
    const { x, y, z } = n;
    this.U.uMirror.value = -1;
    this.U.uRef.value.set(1 - 2 * x * x, -2 * x * y, -2 * x * z, 2 * d * x, -2 * x * y, 1 - 2 * y * y, -2 * y * z, 2 * d * y, -2 * x * z, -2 * y * z, 1 - 2 * z * z, 2 * d * z, 0, 0, 0, 1);
    this.U.uClip.value.set(x, y, z, -d);
    this.U.uEye.value.copy(eye).applyMatrix4(this.U.uRef.value);
  }
  private shadowMap(t: THREE.WebGLRenderTarget, vp: THREE.Matrix4, m: (THREE.Mesh | null)[]) {
    this.U.uVP.value.copy(vp);
    this.look1();
    this.R.setRenderTarget(t);
    this.R.clear(true, true, false);
    this.draw(t, ...m);
  }
  private sync(float = false) {
    const g = this.gl;
    if (float) g.readPixels(0, 0, 1, 1, g.RGBA, g.FLOAT, new Float32Array(4));
    else g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, new Uint8Array(4));
  }

  /** capture(j) trả cảnh tại thời điểm con thứ j/n của khung. t = giây tuyệt đối, frame = số khung (hạt giống nhiễu). */
  async frame(frame: number, t: number, capture: (j: number, n: number) => Snapshot) {
    const { R, U, W, H } = this;
    const K = this.P.spp, n = Math.min(this.P.sub, K);
    this.maps.begin();
    this.atlas();
    const snaps = Array.from({ length: n }, (_, j) => capture(j, n));
    const mid = snaps[n >> 1];
    const set = mid.set ? await this.loadSet(mid.set) : null;
    if (!this.lut) {
      const any = Object.keys(this.P.sets)[0];
      if (!any) throw new Error("renderer film cần ít nhất một bối cảnh đã nướng (python -m robo_runner.film_sets build bep_viet)");
      await this.loadLut(any);
    }
    // bảng thông số mảnh của từng thời điểm
    const wide = S.PART_ROW * S.PART_W;
    snaps.forEach((s, j) => {
      let x = this.partTex[j];
      if (!s.rows) return;
      if (!x || x.image.height !== s.rows) {
        x?.dispose();
        x = this.partTex[j] = new THREE.DataTexture(s.parts, wide, s.rows, THREE.RGBAFormat, THREE.FloatType);
      }
      x.image.data = s.parts as any;
      x.needsUpdate = true;
    });
    const L = this.lights(mid, set);
    U.uSeed.value = frame;
    U.uT.value = t;
    U.uHasSet.value = !!set;
    U.tPano.value = set?.pano ?? this.studio;
    U.tSH.value = set?.sh ?? this.empty3d;
    if (set) {
      U.uPanoP.value.set(...(set.cfg.pano as [number, number, number]));
      U.uPanoK.value.set(1, 1, 1);
      U.uBmin.value.set(...(set.cfg.bounds[0] as [number, number, number]));
      U.uBmax.value.set(...(set.cfg.bounds[1] as [number, number, number]));
      U.uSHmin.value.set(...(set.cfg.probes.min as [number, number, number]));
      U.uSHmax.value.set(...(set.cfg.probes.max as [number, number, number]));
      U.uSHn.value.set(...(set.cfg.probes.n as [number, number, number]));
    }
    (U.uDust.value as THREE.Vector3[]).forEach((d, i) => d.set(0.05 * Math.sin(t * 0.31 + i * 2.1), 0.04 * Math.sin(t * 0.23 + i * 1.3), 0.03 * Math.sin(t * 0.17 + i * 4.2)));
    const focus = focusDistance(mid);
    // vùng bóng che ánh sáng dội: quanh nhân vật + đạo cụ
    const b = mid.bounds.isEmpty() ? new THREE.Box3(V(-1, -1, 0), V(1, 1, 1)) : mid.bounds;
    // đồ cử động không có bóng che nướng sẵn: kéo vùng này ra cho trùm cả nó
    for (const q of set?.movers ?? []) b.union(q.box.clone().applyMatrix4(mid.move[q.id] ?? new THREE.Matrix4()));
    const ac = b.getCenter(V()), ar = Math.min(3.2, Math.max(0.5, b.getSize(V()).length() / 2 + 0.1));
    const wasClear = R.autoClear, tm = R.toneMapping, cs = R.outputColorSpace, sh = R.shadowMap.enabled;
    R.autoClear = false;
    R.toneMapping = THREE.NoToneMapping;
    R.outputColorSpace = THREE.LinearSRGBColorSpace;
    R.shadowMap.enabled = false;
    R.setClearColor(0, 0);
    R.setRenderTarget(this.rAcc);
    R.clear(true, false, false);
    const rx = V(), ry = V(), fw = V(), eye = V(), s = V();
    const orth = (r: number, f: number) => new THREE.Matrix4().makeOrthographic(-r, r, r, -r, 0, f);
    const mov = set?.movers ?? [];
    const sees = set?.mirrors.length ? new Set(snaps.flatMap((s) => [...this.seen(set, s)])) : new Set<SetData["mirrors"][number]>();
    const statS = [...(set?.shadow ?? []), ...mov.map((q) => q.cast)];
    for (let k = 0; k < K; k++) {
      const j = Math.min(n - 1, Math.floor(((((k * 37) % K) + 0.5) / K) * n));
      const sn = snaps[j];
      const has = !!sn.batch;
      for (const q of mov) q.m.value = sn.move[q.id] ?? new THREE.Matrix4();
      U.uPass.value = k;
      U.tPart.value = this.partTex[j] ?? null;
      const D = this.dyn;
      if (has) D.main.geometry = D.cast.geometry = D.amb.geometry = sn.batch!.geo;
      // đèn diện tích: mỗi lượt một điểm sáng + một bản đồ bóng cứng → cộng lại thành bóng mềm
      L.lamps.forEach((l, i) => {
        const u = U.uL.value[i];
        if (!l) return void (u.e = 0);
        const [a, c] = seq(k, i + 1);
        u.p.set((a - 0.5) * l.sx, (c - 0.5) * l.sy, 0).applyMatrix4(l.m);
        u.n.set(0, 0, -1).transformDirection(l.m);
        u.e = l.e, u.c.copy(l.c), u.spec = l.spec, u.w = Math.sqrt(l.sx * l.sy) * 0.5;
        const q = Math.tan((FOV * Math.PI) / 360) * 0.03;
        u.vp.copy(look(u.p, u.n, V(0, 1, 0).transformDirection(l.m), new THREE.Matrix4().makePerspective(-q, q, q, -q, 0.03, 30)));
        this.shadowMap(this.rtL[i], u.vp, [...statS, has ? D.cast : null]);
      });
      U.uSunC.value.copy(L.sun?.c ?? V());
      if (L.sun) {
        const d = disk(seq(k, 7)), a = Math.tan(L.sun.angle / 2);
        rx.crossVectors(Math.abs(L.sun.d.z) > 0.95 ? V(1, 0, 0) : UP, L.sun.d).normalize();
        ry.crossVectors(L.sun.d, rx);
        s.copy(L.sun.d).addScaledVector(rx, d[0] * a).addScaledVector(ry, d[1] * a).normalize();
        U.uSunD.value.copy(s);
        L.sun.maps.forEach((m, i) => {
          U.uSunTex.value[i] = (2 * m.r) / 4096;
          if (i && k % 8 && set) return; // bản đồ xa của bối cảnh nướng sẵn: đổi hướng thưa hơn là đủ
          U.uSunVP.value[i].copy(look(m.c.clone().addScaledVector(s, m.d), s.clone().negate(), Math.abs(s.z) > 0.95 ? V(1, 0, 0) : UP, orth(m.r, m.d * 2 + m.r)));
          this.shadowMap(this.rtSun[i], U.uSunVP.value[i], [...statS, has ? D.cast : null]);
        });
      }
      const z = 1 - (2 * (k + 0.5)) / K, w = k * 2.399963, q = Math.sqrt(1 - z * z);
      const d = V(q * Math.cos(w), q * Math.sin(w), z);
      U.uAmbD.value.copy(d);
      U.uAmbVP.value.copy(look(ac.clone().addScaledVector(d, ar * 1.5), d.clone().negate(), Math.abs(d.z) > 0.9 ? V(1, 0, 0) : UP, orth(ar, ar * 4)));
      this.shadowMap(this.rtAmb, U.uAmbVP.value, [has ? D.amb : null, ...mov.map((q) => q.cast)]);

      // máy quay: điểm trên ống kính + xê dịch dưới điểm ảnh
      const c = sn.cam, tan = Math.tan((sn.fov * Math.PI) / 360), dist = focus.d;
      rx.setFromMatrixColumn(c, 0).normalize();
      ry.setFromMatrixColumn(c, 1).normalize();
      fw.setFromMatrixColumn(c, 2).normalize().negate();
      const lens = ((0.018 * H) / W) / tan; // tiêu cự thật (m), cảm biến ngang 36 mm như fovFor trong Engine.tsx
      const [lx, ly] = disk(seq(k, 11)).map((x) => (x * lens) / focus.f / 2);
      eye.setFromMatrixPosition(c).addScaledVector(rx, lx).addScaledVector(ry, ly);
      const hh = tan * dist, hw = (hh * W) / H, near = 0.03, m = near / dist;
      const ox = ((vdc(k, 2) - 0.5) / W) * 2 * hw, oy = ((vdc(k, 3) - 0.5) / H) * 2 * hh;
      const pr = new THREE.Matrix4().makePerspective((-hw - lx + ox) * m, (hw - lx + ox) * m, (hh - ly + oy) * m, (-hh - ly + oy) * m, near, 80);
      const vm = new THREE.Matrix4().makeBasis(rx, ry, fw.clone().negate()).setPosition(eye).invert();
      U.uEye.value.copy(eye);
      U.uCamVP.value.copy(pr.multiply(vm));
      U.uVP.value.copy(U.uCamVP.value);
      const clr = (r: THREE.WebGLRenderTarget) => {
        R.setRenderTarget(r);
        R.clear(true, true, false);
        this.gl.clearBufferfv(this.gl.COLOR, 0, L.clear);
      };
      if (set) {
        const things = [...set.scenes.stat, ...mov.map((q) => q.main), has ? D.main : null, set.scenes.em];
        this.lookIn(UP, 0, eye);
        clr(this.rMir);
        this.draw(this.rMir, ...things, ...set.mirrors.map((q) => q.mesh));
        U.uMirror.value = 1;
        // gương treo tường: vẽ cả cảnh đã lật, chỉ trong ô chữ nhật mà tấm gương chiếm trên màn hình, rồi dán vào khung chính
        clr(this.rMain);
        for (const g of set.mirrors) {
          const live = sees.has(g);
          if (live) {
            const w = this.wall(), q = this.onScreen(g, U.uCamVP.value, 2);
            this.lookIn(g.n, g.d, eye);
            w.scissor.set(...(q ?? [0, 0, 1, 1]));
            w.scissorTest = true;
            clr(w);
            if (q) this.draw(w, ...things, set.scenes.floor, ...set.mirrors.filter((x) => x !== g).map((x) => x.mesh));
          }
          this.look1(eye);
          U.uLive.value = live ? 1 : 0;
          this.draw(this.rMain, g.mesh);
          U.uLive.value = 0;
        }
        this.look1(eye);
        if (set.scenes.steam && k === 0) this.faceCards(set, eye);
      }
      this.look1(eye);
      if (!set) clr(this.rMain);
      if (set) this.draw(this.rMain, ...set.scenes.stat, ...mov.map((q) => q.main), set.scenes.floor, has ? D.main : null, set.scenes.em, set.scenes.dust, set.scenes.steam);
      else if (has) this.draw(this.rMain, D.main);
      this.draw(this.rAcc, this.quads.acc);
      if (set?.scenes.beam) this.draw(this.rAcc, set.scenes.beam);
      if (k % 16 === 15) {
        this.sync(true); // chờ GPU theo nhịp để hàng lệnh không dồn (trình duyệt không bị coi là treo)
        await new Promise((r) => setTimeout(r));
      }
    }
    this.draw(this.rTone, this.quads.tone);
    this.draw(this.rB[0], this.quads.bx);
    this.draw(this.rB[1], this.quads.by);
    this.draw(null, this.quads.grade);
    this.sync();
    R.autoClear = wasClear;
    R.toneMapping = tm;
    R.outputColorSpace = cs;
    R.shadowMap.enabled = sh;
    return mid;
  }

  /** Ảnh nướng sẵn của các nhân vật có trong video (lib/nhanvat.tsx): một texture mảng, chỉ dựng khi có nhân vật. */
  private atlas() {
    const { size, layers } = atlasLayers();
    const now = this.U.tNV.value as THREE.DataArrayTexture;
    if (!layers.length || this.nv === layers.length) return;
    this.nv = layers.length;
    const px = new Uint8Array(size * size * 4 * layers.length);
    layers.forEach((l, i) => px.set(l, i * size * size * 4));
    const t = new THREE.DataArrayTexture(px, size, size, layers.length);
    t.magFilter = THREE.LinearFilter;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.generateMipmaps = true;
    t.anisotropy = 8;
    t.needsUpdate = true;
    now.dispose();
    this.U.tNV.value = t;
  }

  private wall() {
    if (!this.rWall) {
      this.rWall = new THREE.WebGLRenderTarget(this.W, this.H, { type: THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: true });
      this.U.tWall.value = this.rWall.texture;
    }
    return this.rWall;
  }
  /** Ô chữ nhật (điểm ảnh) mà tấm gương chiếm trên màn hình; null = ngoài khung hoặc nhìn từ phía sau. */
  private onScreen(g: SetData["mirrors"][number], vp: THREE.Matrix4, pad = 0): [number, number, number, number] | null {
    const { W, H } = this, v = new THREE.Vector4();
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, behind = 0;
    for (const p of g.pts) {
      v.set(p.x, p.y, p.z, 1).applyMatrix4(vp);
      if (v.w < 0.03) behind++;
      else x0 = Math.min(x0, v.x / v.w), x1 = Math.max(x1, v.x / v.w), y0 = Math.min(y0, v.y / v.w), y1 = Math.max(y1, v.y / v.w);
    }
    if (behind === g.pts.length) return null;
    if (behind) return [0, 0, W, H]; // tấm gương vắt qua sau lưng máy quay: vẽ cả khung cho chắc
    const a = Math.max(0, Math.floor((x0 * 0.5 + 0.5) * W) - pad), b = Math.min(W, Math.ceil((x1 * 0.5 + 0.5) * W) + pad);
    const c = Math.max(0, Math.floor((y0 * 0.5 + 0.5) * H) - pad), d = Math.min(H, Math.ceil((y1 * 0.5 + 0.5) * H) + pad);
    return b > a && d > c ? [a, c, b - a, d - c] : null;
  }
  /** Những gương đáng vẽ thật ở khung này: nhìn thấy mặt trước, to nhất trước, tối đa 3 mặt phẳng (thêm nữa thì chậm). */
  private seen(set: SetData, s: Snapshot) {
    const tan = Math.tan((s.fov * Math.PI) / 360), n = 0.03, a = this.W / this.H;
    const vp = new THREE.Matrix4().makePerspective(-tan * n * a, tan * n * a, tan * n, -tan * n, n, 80).multiply(s.cam.clone().invert());
    const eye = V().setFromMatrixPosition(s.cam);
    return new Set(set.mirrors.map((g) => ({ g, r: g.n.dot(eye) - g.d > 0.01 ? this.onScreen(g, vp, 12) : null }))
      .filter((x) => x.r).sort((p, q) => q.r![2] * q.r![3] - p.r![2] * p.r![3]).slice(0, 3).map((x) => x.g));
  }

  private faceCards(set: SetData, eye: THREE.Vector3) {
    const p = set.scenes.steam!.geometry.attributes.position as THREE.InterleavedBufferAttribute;
    set.cards.forEach(({ c, s, z }, i) => {
      const dx = eye.x - c.x, dy = eye.y - c.y, l = Math.hypot(dx, dy) || 1;
      p.setXYZ(i, c.x - (dy / l) * s, c.y + (dx / l) * s, z);
    });
    p.data.needsUpdate = true;
  }

  /** Đèn của khung: bối cảnh nướng sẵn mang đèn riêng (+ FilmArea, đèn điểm của shot); không có thì đổi từ đèn R3F. */
  private lights(s: Snapshot, set: SetData | null) {
    const { U } = this;
    const lamps: (Lamp | null)[] = [];
    if (set) {
      const key = set.cfg.key;
      for (const l of set.lamps) {
        const m = l.m.clone();
        if (key && s.key && l.name === key.light) {
          const d = V(...s.key).sub(V(...key.target)); // dời đèn theo người: giữ nguyên góc rọi
          m.setPosition(l.m.elements[12] + d.x, l.m.elements[13] + d.y, l.m.elements[14] + d.z);
        }
        lamps.push({ ...l, m });
      }
    }
    for (const a of s.areas) {
      const f = a.to.clone().sub(a.p).normalize();
      const x = V().crossVectors(f, Math.abs(f.z) > 0.95 ? V(0, 1, 0) : UP).normalize();
      const m = new THREE.Matrix4().makeBasis(x, V().crossVectors(x, f), f.negate()).setPosition(a.p);
      lamps.push({ m, sx: a.size[0], sy: a.size[1], e: a.power, c: V(a.color.r, a.color.g, a.color.b), spec: 1 });
    }
    if (lamps.length > S.NL) console.log(`ROBO_FRAME_WARN quá ${S.NL} đèn diện tích: bỏ ${lamps.length - S.NL} đèn cuối`);
    while (lamps.length < S.NL) lamps.push(null);
    lamps.length = S.NL;
    const pts = [...(set?.points ?? []).map((p) => ({ ...p, w: 1 })), ...s.points.map((p) => ({ ...p, w: 0 }))].slice(0, S.NPT);
    for (let i = 0; i < S.NPT; i++) {
      const p = pts[i];
      U.uPtC.value[i].copy(p ? p.c : V());
      if (p) U.uPt.value[i].set(p.p.x, p.p.y, p.p.z, p.w);
    }
    if (set) {
      const d = V(0, 0, 1).transformDirection(set.sun.m);
      const near = set.cfg.sunNear, far = set.cfg.sunFar;
      const maps = [near, far].map((m) => ({ c: V(...m.c), r: m.r, d: m.d }));
      return { lamps, clear: [...set.sky, 1000], sun: { d, c: set.sun.c.clone().multiplyScalar(set.sun.e), angle: set.sun.angle, maps } };
    }
    // cảnh dựng bằng khối @robo3d (chưa nướng): nắng = đèn hướng mạnh nhất, đèn hướng khác thành ánh sáng phụ, trời = hemisphere
    const suns = [...s.suns].sort((a, b) => Number(b.shadow) - Number(a.shadow) || b.e - a.e);
    const main = suns.find((x) => x.shadow) ?? null;
    const fills = suns.filter((x) => x !== main).slice(0, 2);
    [0, 1].forEach((i) => {
      const f = fills[i];
      U.uFillC.value[i].copy(f ? V(f.color.r, f.color.g, f.color.b).multiplyScalar(f.e / Math.PI) : V());
      if (f) U.uFillD.value[i].copy(f.dir);
    });
    const G = 1.25; // AgX nén mạnh hơn ACES/Neutral của hai engine kia
    U.uSky.value.copy(s.hemi.sky).multiplyScalar(G);
    U.uGnd.value.copy(s.hemi.gnd).multiplyScalar(G);
    U.uPanoK.value.copy(s.hemi.sky).multiplyScalar(1.2).addScalar(0.05);
    const c = s.bounds.isEmpty() ? V(0, 0, 1) : s.bounds.getCenter(V());
    const r = s.all.isEmpty() ? 5 : Math.min(12, s.all.getSize(V()).length() / 2);
    const cc = s.all.isEmpty() ? V() : s.all.getCenter(V());
    const bg = s.bg ?? new THREE.Color(0, 0, 0);
    return {
      lamps, clear: [bg.r, bg.g, bg.b, -1000],
      sun: main && {
        d: main.dir.clone(), c: V(main.color.r, main.color.g, main.color.b).multiplyScalar(main.e * G), angle: 0.05,
        maps: [{ c, r: 2.2, d: 15 }, { c: cc, r, d: 15 }],
      },
    };
  }
}

const ADD = { transparent: true, depthTest: false, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor };
const mesh = (g: THREE.BufferGeometry, m: THREE.Material, order = 0) => {
  const x = new THREE.Mesh(g, m);
  x.frustumCulled = false;
  x.renderOrder = order;
  return x;
};
/** Ma trận nhìn-chiếu từ eye theo hướng dir. */
const look = (eye: THREE.Vector3, dir: THREE.Vector3, up: THREE.Vector3, proj: THREE.Matrix4) => {
  const r = V().crossVectors(dir, up).normalize(), u = V().crossVectors(r, dir);
  return proj.multiply(new THREE.Matrix4().makeBasis(r, u, dir.clone().negate()).setPosition(eye).invert());
};
/** Khoảng lấy nét (m) và khẩu độ. Shot có cam.focus thì theo đó; không thì nét vào mặt người gần giữa khung nhất — trung
 *  bình có trọng số trơn, nên nét chuyển dần chứ không nhảy khi người di chuyển. */
const focusDistance = (s: Snapshot) => {
  const eye = V().setFromMatrixPosition(s.cam), f = V().setFromMatrixColumn(s.cam, 2).normalize().negate();
  const along = (p: THREE.Vector3) => p.clone().sub(eye).dot(f);
  if (s.focus) return { d: Math.max(0.15, along(s.focus.p)), f: 2.2 / Math.max(0.05, s.focus.aperture) };
  let w = 0, q = 0;
  for (const a of s.actors) {
    const z = along(a.p);
    if (z < 0.15) continue;
    const off = a.p.clone().sub(eye).addScaledVector(f, -z).length() / z / Math.tan((s.fov * Math.PI) / 360);
    const k = Math.exp(-((off / 0.45) ** 2)) + 1e-4;
    w += k, q += k / Math.max(0.15, z - a.r * 0.25); // mặt trước đầu, không phải tâm đầu
  }
  if (w) return { d: w / q, f: 2.8 };
  return { d: s.look ? Math.max(0.3, along(s.look)) : 2.5, f: 4 };
};
/** Ảnh phản chiếu mặc định khi không có bối cảnh nướng sẵn: trời sáng dần lên trên + hai hộp đèn (đốm bóng trên nhựa). */
const studioPano = () => {
  const w = 128, h = 64, d = new Float32Array(w * h * 4);
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      const el = (y + 0.5) / h, az = (x + 0.5) / w, i = (y * w + x) * 4;
      const box = el > 0.62 && el < 0.8 && ((az > 0.06 && az < 0.2) || (az > 0.62 && az < 0.72)) ? 5 : 0;
      const v = (el < 0.5 ? 0.35 + 0.3 * el : 0.6 + 0.8 * (el - 0.5)) + box;
      d[i] = v, d[i + 1] = v * 0.98, d[i + 2] = v * 0.95, d[i + 3] = 1;
    }
  const t = new THREE.DataTexture(d, w, h, THREE.RGBAFormat, THREE.FloatType);
  t.wrapS = THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.needsUpdate = true;
  return t;
};
