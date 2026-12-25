// Render shot three.js của một project robo (engine "three"). Chạy trên host (GPU), cwd bất kỳ.
//
//   node scripts/robo_render.mjs <project_dir> test <res%> <s01,s02|all> --out <dir>   → <dir>/test_sNN.png
//   node scripts/robo_render.mjs <project_dir> anim <res%> --out <frames_dir>          → <frames_dir>/0001.png …
//   node scripts/robo_render.mjs <project_dir> qc <res%> [--every N] --out <dir>        → <dir>/qc.json
//
// QC (kiểm chất lượng trước render full): chạy bước kiểm chồng hình + bố cục (Engine.tsx Checker/framing) trên MỌI
// shot, mỗi N khung (mặc định 15 = 2 lần mỗi giây, ROBO_QC_EVERY), ở độ phân giải thấp; ảnh không giữ lại. Gom cảnh
// báo theo shot, xếp loại "nặng" (xuyên vật/người, cắt đầu, che người đang nói, camera trong vật, 3 giây đầu không rõ
// sự kiện) / "nhẹ", ghi <dir>/qc.json và in "QC sNN nặng|nhẹ t=a–b ×n: …", cuối cùng "QC_SUMMARY nặng=… nhẹ=… shots=…".
//
// Đọc <project_dir>/three/sNN.tsx, DUR trong build2.py, length trong story.json (short 720x1280 / long 1280x720),
// renderer trong story.json ("webgpu": EngineGPU qua Chrome cài trên máy — ROBO_CHROME; "film": EngineFilm, bối cảnh nướng
// sẵn + cộng dồn nhiều lượt vẽ mỗi khung; khác: Engine WebGL).
// NHANH: bundle webpack (engine + @robo3d, src/three/host.tsx) build MỘT lần, cache trong .robo_bundle/<hash mã nguồn>;
// mỗi lần chạy chỉ dịch các shot bằng esbuild (< 1 s) rồi gửi mã qua inputProps. Typecheck (tsc) chạy song song với
// render; shot lỗi type vẫn báo "!!! FAILED sNN". Dòng in ra theo đúng định dạng Blender mà robo_runner/jobs.py đọc:
//   "built sNN", "rendered sNN", "!!! FAILED sNN" (+ chi tiết), "Saved: '<dir>/NNNN.png'".
// GIỚI HẠN RENDER THỬ: khi --out là agents/out_<NAME> (agent cảnh), mỗi shot được render thử tối đa ROBO_TEST_LIMIT
// lần (mặc định 4; đếm trong <out>/.test_counts.json). Quá giới hạn: vẫn typecheck nhưng không render nữa.
import { bundle } from "@remotion/bundler";
import { makeCancelSignal, openBrowser, renderFrames, renderStill, selectComposition } from "@remotion/renderer";
import { build as esbuild } from "esbuild";
import { execFile, execFileSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import zlib from "node:zlib";

const REMOTION = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const THREE_SRC = path.join(REMOTION, "src", "three");
const LIB = path.join(THREE_SRC, "lib");
const FPS = 30;
const SHOT_RE = /^s\d{2}\.tsx$/;
// module mà shot được import (khớp window.__roboMods trong src/three/host.tsx)
const EXTERNALS = new Set(["react", "react/jsx-runtime", "three", "three/tsl", "three/webgpu", "@robo3d"]);
const say = (s) => process.stdout.write(s + "\n");
const fail = (msg) => {
  say(`ERROR: ${msg}`);
  process.exit(1);
};

// tuỳ chọn có giá trị: --out <dir> (bắt buộc), --frames <1|3> (test: số khung mỗi shot; 3 → thêm test_sNN_strip.jpg)
const opts = {};
const pos = [];
{
  const argv = process.argv.slice(2);
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--out" || argv[i] === "--frames" || argv[i] === "--every" || argv[i] === "--range") opts[argv[i].slice(2)] = argv[++i];
    else pos.push(argv[i]);
  }
}
const out = opts.out ? path.resolve(opts.out) : null;
const nFrames = opts.frames === "3" ? 3 : 1;
const [projArg, mode, resArg, only] = pos;
if (!projArg || !["test", "anim", "qc"].includes(mode) || !out) fail("dùng: robo_render.mjs <project_dir> test|anim|qc <res%> [shots] --out <dir>");
const proj = path.resolve(projArg);
// Remotion tìm/tải Chrome headless theo cwd (không thấy node_modules thì tải ~270 MB vào <cwd>/.remotion):
// chạy từ thư mục remotion/ để dùng bản đã có trong remotion/node_modules/.remotion.
process.chdir(REMOTION);
const name = path.basename(proj);
if (!/^[A-Za-z0-9_-]+$/.test(name)) fail(`tên project lạ: ${name}`);
const scale = Math.min(1, Math.max(0.1, Number(resArg || 100) / 100));

const dur = Number((/^DUR\s*=\s*([\d.]+)/m.exec(fs.readFileSync(path.join(proj, "build2.py"), "utf8")) || [])[1]);
if (!dur) fail("không đọc được DUR trong build2.py");
let story = {};
try {
  story = JSON.parse(fs.readFileSync(path.join(proj, "story.json"), "utf8"));
} catch {
  story = {};
}
const long = story.length === "long";
// renderer "webgpu" (project mới): EngineGPU + Chrome cài trên máy (Chrome rút gọn của Remotion thiếu dxil.dll → không
// tạo được thiết bị WebGPU). Project cũ (không có trường này) vẫn dùng Engine WebGL.
// renderer "cine": cùng đường WebGPU (Chrome cài trên máy) nhưng EngineGPU dùng look "cine" (hậu kỳ điện ảnh, xem lib/cine).
const look = story.renderer === "cine" ? "cine" : undefined;
const gpu = story.renderer === "webgpu" || look === "cine";
// chỉ renderer "cine": story.json "cine_look" = "film" (mặc định) | "bright" (ban ngày sáng sạch kiểu quảng cáo đồ chơi);
// ROBO_CINE_LOOK ghi đè (so sánh nhanh hai look). Shot có thể ghi đè riêng: export default { …, look: "bright" }.
const cineLookRaw = process.env.ROBO_CINE_LOOK || story.cine_look;
if (cineLookRaw && !["film", "bright"].includes(cineLookRaw)) fail(`cine_look phải là "film" hoặc "bright", không phải ${JSON.stringify(cineLookRaw)}`);
const cineLook = look === "cine" && cineLookRaw === "bright" ? "bright" : undefined;
// renderer "film": số lượt vẽ mỗi khung (ROBO_FILM_SPP ghi đè). Bước kiểm (qc) không cần ảnh đẹp → ít lượt nhất.
const film = story.renderer === "film";
const FILM = path.join(REMOTION, "film");
// chỉ renderer "film": story.json "film_nguoi" = "chat_lieu" → người vẫn dáng Roblox nhưng vải, da, tóc thật (lib/nguoi.tsx); ROBO_FILM_NGUOI ghi đè ("0" = kiểu cũ)
const nguoiRaw = process.env.ROBO_FILM_NGUOI ?? story.film_nguoi, nguoi = nguoiRaw && nguoiRaw !== "0" ? String(nguoiRaw) : "";
if (nguoi && nguoi !== "chat_lieu") fail(`film_nguoi phải là "chat_lieu", không phải ${JSON.stringify(nguoi)}`);
const filmSpp = Math.max(1, Number(process.env.ROBO_FILM_SPP) || { test: 64, anim: 128, qc: 1 }[mode]);
const CHROME = process.env.ROBO_CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";
if ((gpu || film) && !fs.existsSync(CHROME)) fail(`renderer ${story.renderer} cần Chrome cài trên máy: không thấy ${CHROME} (đặt ROBO_CHROME)`);
const [W, H] = long ? [1280, 720] : [720, 1280];
const total = Math.round(dur * FPS) + 1; // = T(DUR) của Blender (khung 1 = t 0)

const srcDir = path.join(proj, "three");
const allFiles = fs.existsSync(srcDir) ? fs.readdirSync(srcDir).filter((f) => SHOT_RE.test(f)).sort() : [];
if (!allFiles.length) fail("chưa có three/sNN.tsx nào");
// test vài shot: chỉ typecheck + dịch đúng các shot đó (nhanh hơn, và shot đang viết dở của agent khác không làm hỏng)
const want = mode === "test" && only && only !== "all" ? only.split(",").map((s) => s.trim()).filter(Boolean) : null;
const files = want ? allFiles.filter((f) => want.includes(f.slice(0, 3))) : allFiles;
const ids = files.map((f) => f.slice(0, 3));
if (!files.length) {
  for (const id of want) say(`built ${id}\n!!! FAILED ${id}\n  không có three/${id}.tsx`);
  process.exit(0);
}
const times = {};
for (const f of files) {
  const text = fs.readFileSync(path.join(srcDir, f), "utf8");
  const a = /\ba\s*:\s*(-?[\d.]+)/.exec(text);
  const b = /\bb\s*:\s*(-?[\d.]+)/.exec(text);
  times[f.slice(0, 3)] = a && b ? [Number(a[1]), Number(b[1])] : null;
}

// ---------- giới hạn render thử của agent cảnh ----------
const LIMIT = Math.max(1, Number(process.env.ROBO_TEST_LIMIT || 4));
const agentOut = mode === "test" && /[\\/]agents[\\/]out_[A-Za-z0-9_-]+$/.test(out);
const countsFile = path.join(out, ".test_counts.json");
let counts = {};
if (agentOut) {
  try {
    counts = JSON.parse(fs.readFileSync(countsFile, "utf8"));
  } catch {
    counts = {};
  }
}
const overLimit = new Set(agentOut ? ids.filter((id) => (counts[id] ?? 0) >= LIMIT) : []);

// ---------- typecheck (chạy nền, song song với dịch + render) ----------
// Mỗi lần chạy một thư mục riêng (nhiều agent render thử song song không xoá đè nhau); xong thì dọn.
const ROBO_WS = path.join(THREE_SRC, "robo");
const work = path.join(ROBO_WS, `${name}__${process.pid}_${Date.now().toString(36)}`);
const cleanup = () => {
  try {
    fs.rmSync(work, { recursive: true, force: true });
  } catch {}
};
process.on("exit", cleanup);
for (const sig of ["SIGINT", "SIGTERM", "SIGBREAK"]) process.on(sig, () => process.exit(130));
// dọn workspace bỏ lại của các lần chạy bị giết giữa chừng (cũ hơn 3 giờ)
try {
  for (const d of fs.readdirSync(ROBO_WS)) {
    const p = path.join(ROBO_WS, d);
    if (Date.now() - fs.statSync(p).mtimeMs > 3 * 3600e3) fs.rmSync(p, { recursive: true, force: true });
  }
} catch {}
fs.mkdirSync(work, { recursive: true });
const shared = ["cast.tsx"].filter((f) => fs.existsSync(path.join(srcDir, f))); // file dùng chung mà shot import
for (const f of [...shared, ...files]) fs.copyFileSync(path.join(srcDir, f), path.join(work, f));
const rel = (p) => path.relative(work, p).split(path.sep).join("/");
fs.writeFileSync(
  path.join(work, "tsconfig.json"),
  JSON.stringify(
    {
      compilerOptions: {
        target: "ES2022", module: "ESNext", moduleResolution: "bundler", jsx: "react-jsx", strict: false, skipLibCheck: true,
        noEmit: true, baseUrl: ".", paths: { "@robo3d": [rel(path.join(LIB, "index.ts"))] }, types: [],
      },
      files: [...shared, ...files, rel(path.join(THREE_SRC, film ? "EngineFilm.tsx" : gpu ? "EngineGPU.tsx" : "Engine.tsx"))],
    },
    null,
    1,
  ),
);
const tscDone = new Promise((resolve) => {
  execFile(process.execPath, [path.join(REMOTION, "node_modules", "typescript", "bin", "tsc"), "-p", path.join(work, "tsconfig.json")],
    { cwd: work, encoding: "utf8", maxBuffer: 16 << 20 }, (err, stdout, stderr) => {
      const errs = {};
      if (err) {
        const text = `${stdout ?? ""}${stderr ?? ""}`;
        for (const ln of text.split(/\r?\n/)) {
          const m = /^(s\d{2}|cast)\.tsx\((\d+),(\d+)\): (error .*)$/.exec(ln.trim());
          if (m) (errs[m[1]] ??= []).push(`${m[1]}.tsx:${m[2]}:${m[3]} ${m[4]}`);
        }
        if (errs.cast) {
          // cast.tsx hỏng thì mọi shot import nó đều hỏng theo: báo lỗi cast ở từng shot
          for (const id of ids) (errs[id] ??= []).unshift(...errs.cast);
          delete errs.cast;
        }
        if (!Object.keys(errs).length && text.trim()) say(`tsc: ${text.trim().split(/\r?\n/).slice(0, 10).join(" | ")}`);
      }
      for (const id of ids) if (!times[id] && !errs[id]) errs[id] = [`${id}.tsx: thiếu a/b dạng số (export default { a: 1.2, b: 3.4, … })`];
      resolve(errs);
    });
});

// ---------- dịch shot bằng esbuild ----------
const extPlugin = {
  name: "robo-ext",
  setup(b) {
    b.onResolve({ filter: /.*/ }, (a) => {
      if (EXTERNALS.has(a.path)) return { path: a.path, namespace: "robo-ext" };
      if (a.kind === "entry-point" || a.path.startsWith(".")) return undefined; // shot + ./cast … trong three/ của project
      return { errors: [{ text: `import "${a.path}" không được phép (chỉ "@robo3d", "react", "three", "three/tsl", "three/webgpu", "./cast")` }] };
    });
    b.onLoad({ filter: /.*/, namespace: "robo-ext" }, (a) => ({ contents: `module.exports = window.__roboMods[${JSON.stringify(a.path)}];`, loader: "js" }));
  },
};
const compileErrors = {};
const code = {};
await Promise.all(
  ids.map(async (id) => {
    if (overLimit.has(id)) return;
    try {
      const r = await esbuild({
        entryPoints: [path.join(srcDir, `${id}.tsx`)], bundle: true, write: false, format: "cjs", platform: "browser",
        jsx: "automatic", target: "es2020", logLevel: "silent", plugins: [extPlugin],
      });
      code[id] = r.outputFiles[0].text;
    } catch (e) {
      compileErrors[id] = (e.errors ?? []).map((x) => `${x.location ? `${path.basename(x.location.file)}:${x.location.line}:${x.location.column} ` : ""}${x.text}`);
      if (!compileErrors[id].length) compileErrors[id] = [String(e?.message ?? e)];
    }
  }),
);

// ---------- bundle dựng sẵn (cache theo hash mã engine + lib + host + phiên bản gói) ----------
const hash = crypto.createHash("sha256");
const walk = (d) => {
  for (const f of fs.readdirSync(d, { withFileTypes: true }).sort((x, y) => (x.name < y.name ? -1 : 1))) {
    const p = path.join(d, f.name);
    if (f.isDirectory()) {
      if (!["robo", "spike", "short"].includes(f.name)) walk(p);
    } else if (/\.(tsx?|json)$/.test(f.name)) hash.update(p.slice(THREE_SRC.length)).update(fs.readFileSync(p));
  }
};
walk(THREE_SRC);
hash.update(fs.readFileSync(path.join(REMOTION, "package.json")));
const BUNDLES = path.join(REMOTION, ".robo_bundle");
const bundleDir = path.join(BUNDLES, hash.digest("hex").slice(0, 16));
if (!fs.existsSync(path.join(bundleDir, "index.html"))) {
  const tmp = `${bundleDir}.tmp${process.pid}`;
  try {
    await bundle({ entryPoint: path.join(THREE_SRC, "host.tsx"), outDir: tmp, enableCaching: false });
  } catch (e) {
    fs.rmSync(tmp, { recursive: true, force: true });
    fail(`bundle lỗi: ${String(e?.message ?? e).split("\n").slice(0, 12).join(" | ")}`);
  }
  try {
    fs.renameSync(tmp, bundleDir); // agent khác build xong trước thì dùng bản của nó
  } catch {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
  // dọn bundle cũ (mã engine đã đổi) quá 1 giờ — render đang dùng bản cũ đã xong từ lâu
  for (const d of fs.readdirSync(BUNDLES)) {
    const p = path.join(BUNDLES, d);
    try {
      if (p !== bundleDir && Date.now() - fs.statSync(p).mtimeMs > 3600e3) fs.rmSync(p, { recursive: true, force: true });
    } catch {}
  }
}
const serveUrl = bundleDir;

// ---------- bối cảnh nướng sẵn (renderer "film") ----------
// Trang render lấy dữ liệu (~370 MB/bối cảnh) qua cổng nội bộ, đường dẫn /raw/<bối cảnh>/<file> với dấu chấm đổi thành "~":
// đuôi .bin / .png làm IDM và các trình tải khác nhảy vào chặn.
let filmProps = null;
if (film) {
  const sets = {};
  for (const n of fs.existsSync(path.join(FILM, "sets")) ? fs.readdirSync(path.join(FILM, "sets")) : []) {
    const cfg = path.join(FILM, "sets", n, "set.json");
    if (/^[a-z][a-z0-9_]*$/.test(n) && fs.existsSync(cfg) && ["canh.json", "lm.json", "sh.bin", "do_l.bin"].every((f) => fs.existsSync(path.join(FILM, "data", n, f)))) {
      sets[n] = JSON.parse(fs.readFileSync(cfg, "utf8"));
      // hình thật của từng món đồ (nhiều hộp nhỏ) cho bước kiểm; thiếu thì dùng một hộp bao như cũ
      const hop = path.join(FILM, "data", n, "hop.json");
      if (fs.existsSync(hop)) JSON.parse(fs.readFileSync(hop, "utf8")).forEach((p, i) => sets[n].solids[i] && (sets[n].solids[i].parts = p));
    }
  }
  if (!Object.keys(sets).length) fail("renderer film: chưa có bối cảnh nào được nướng — chạy: python -m robo_runner.film_sets build bep_viet");
  // nhân vật dựng riêng (film/nhan_vat): chỉ nạp những vai mà các shot đang render có nhắc tới
  const NV = path.join(FILM, "nhan_vat"), text = Object.values(code).join("\n");
  const nhanVat = (fs.existsSync(NV) ? fs.readdirSync(NV) : []).filter((n) => /^[a-z][a-z0-9_]*$/.test(n) && fs.existsSync(path.join(NV, n, "khung.json")) && text.includes(`"${n}"`));
  const srv = http.createServer((q, r) => {
    const m = /^\/raw\/([a-z][a-z0-9_]*)\/([A-Za-z0-9_~]+)$/.exec(q.url ?? "");
    const mac = m?.[1] === "khan_cat_toc"; // đồ mặc mô phỏng vải (nhỏ, nằm trong git)
    const nv = nhanVat.includes(m?.[1]);
    const f = m && (mac || nv || sets[m[1]]) ? path.join(FILM, mac ? "mac" : nv ? "nhan_vat" : "data", m[1], m[2].replaceAll("~", ".")) : null;
    r.setHeader("Access-Control-Allow-Origin", "*");
    if (!f || !fs.existsSync(f)) return void r.writeHead(404).end();
    r.writeHead(200, { "Content-Type": "application/octet-stream", "Content-Length": fs.statSync(f).size, "Cache-Control": "no-store" });
    fs.createReadStream(f).on("error", () => r.destroy()).pipe(r);
  });
  await new Promise((ok, no) => srv.once("error", no).listen(0, "127.0.0.1", ok));
  srv.unref();
  filmProps = { url: `http://127.0.0.1:${srv.address().port}`, sets, spp: filmSpp, sub: mode === "qc" ? 1 : 8, debug: Number(process.env.ROBO_FILM_DEBUG) || 0, nhanVat, nguoi: nguoi || undefined };
}

// ---------- render ----------
const chromiumOptions = { gl: "angle" };
// film: mỗi tab giữ ~2,5 GB texture trong VRAM và tự dùng hết GPU → một tab; mỗi khung có thể lâu hơn mức chờ 30 s mặc định
const wait = film ? { timeoutInMilliseconds: 300000 } : {};
const concurrency = film ? Number(process.env.ROBO_FILM_CONCURRENCY) || 1 : process.env.ROBO_THREE_CONCURRENCY || null;
const browserOpts = gpu || film ? { browserExecutable: CHROME, chromeMode: "chrome-for-testing" } : {};
const shotSrc = (id) => {
  const [a, b] = times[id] ?? [0, 0];
  return compileErrors[id] ? { id, a, b, error: compileErrors[id].join("\n") } : { id, a, b, code: code[id] };
};
const props = (list) => ({
  gpu, ...(filmProps ? { film: filmProps } : {}), ...(look ? { look } : {}), ...(cineLook ? { cineLook } : {}), shots: list.map(shotSrc), check: mode === "test" || mode === "qc", flat: process.env.ROBO_LOOK === "flat", w: W, h: H, dur: total,
});
fs.mkdirSync(out, { recursive: true });

const failedLog = {}; // shot → lỗi runtime bắt được qua console
const checks = {}; // shot → cảnh báo chồng hình (không trùng)
// Card đồ hoạ có thể mất ngữ cảnh WebGL giữa chừng (hết VRAM, driver khởi động lại): trang vẫn chạy và cho ra khung trắng trơn.
let lost = false;
let onLost = null;
/** Phim: ảnh thật 1–2 MB, ảnh trắng trơn ~19 KB ở 720×1280. */
const blank = (f) => film && fs.statSync(f).size < W * H * scale * scale * 0.05;
const onBrowserLog = (log) => {
  if (/WebGLRenderer: Context Lost/i.test(log.text ?? "")) {
    lost = true;
    onLost?.();
  }
  if (process.env.ROBO_LOG) say(`[trang] ${String(log.text ?? "").slice(0, 600)}`);
  const m = /!!! FAILED (s\d{2}): ([\s\S]*)/.exec(log.text ?? "");
  if (m && !failedLog[m[1]]) failedLog[m[1]] = m[2];
  const c = /ROBO_CHECK (s\d{2}) (t=[\d.]+): (.*)/.exec(log.text ?? "");
  if (c) (checks[c[1]] ??= []).push(`${c[2]} ${c[3]}`);
  const mf = /ROBO_FACE (s\d{2}) t=([\d.]+): (\d+) \d+ ([\d.]+)/.exec(log.text ?? "");
  if (mf) {
    (faces[mf[1]] ??= {})[mf[2]] = Number(mf[3]);
    (heights[mf[1]] ??= {})[mf[2]] = Number(mf[4]);
  }
  const e = /ROBO_BARE (s\d{2}) t=([\d.]+): ([\d.]+) ([\d.]+)( wide)?/.exec(log.text ?? "");
  if (e) {
    const l = (bareness[e[1]] ??= []), x = { t: Number(e[2]), tran: Number(e[3]), san: Number(e[4]) };
    const i = l.findIndex((q) => q.t === x.t); // lượt dựng đầu tiên máy quay chưa vào chỗ: lấy số đo cuối của mỗi khung
    if (i < 0) l.push(x);
    else l[i] = x;
    if (e[5]) wides.add(e[1]);
  }
  const f = /ROBO_FRAME (s\d{2}) (t=[\d.]+): (.*)/.exec(log.text ?? "");
  if (f) (frames[f[1]] ??= []).push(`${f[2]}: ${f[3]}`);
};
const faces = {}; // shot → { t: số người thấy được mặt } (renderer film)
const heights = {}; // shot → { t: người lớn nhất cao mấy phần khung }
const bareness = {}; // shot → [{ t, tran, san }] phần khung chỉ có trần/sàn trơn (renderer film)
const wides = new Set(); // shot khai báo wide: true (toàn cảnh cố ý)
const frames = {}; // shot → cảnh báo bố cục khung (đầu bị cắt, bị che, chồng nhau trên màn hình, cỡ, mép)
const ffmpeg = process.env.FFMPEG_EXE || "ffmpeg";
// ---------- gợi ý sửa kèm lỗi (agent đọc là sửa được ngay, không phải đoán) ----------
let exportNames = null; // tên export của @robo3d (đọc lười từ src/three/lib)
const robo3dNames = () => {
  if (exportNames) return exportNames;
  exportNames = new Set();
  for (const f of fs.readdirSync(LIB)) {
    if (!/\.tsx?$/.test(f)) continue;
    const text = fs.readFileSync(path.join(LIB, f), "utf8");
    for (const m of text.matchAll(/^export\s+(?:const|function|class|let|type|interface|enum)\s+([A-Za-z_$][\w$]*)/gm)) exportNames.add(m[1]);
  }
  return exportNames;
};
const editDist = (a, b) => {
  a = a.toLowerCase();
  b = b.toLowerCase();
  const d = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    let prev = d[0];
    d[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const t = d[j];
      d[j] = Math.min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = t;
    }
  }
  return d[b.length];
};
const nearest = (x) =>
  [...robo3dNames()]
    .map((n) => [editDist(x, n) - (n.toLowerCase().includes(x.toLowerCase()) ? 2 : 0), n])
    .filter(([k]) => k <= Math.max(2, Math.floor(x.length / 2)))
    .sort((p, q) => p[0] - q[0])
    .slice(0, 3)
    .map(([, n]) => n);
const REACT_NAMES = new Set(["useMemo", "useRef", "useState", "useEffect", "useLayoutEffect", "useCallback", "Fragment"]);
const hintFor = (ln) => {
  let m;
  if (/ENOSPC|no space left on device/i.test(ln))
    return "Ổ đĩa của máy đầy — lỗi máy, KHÔNG phải lỗi shot. Đừng render thử lại; ghi vào progress để người dùng dọn ổ.";
  if ((m = /Duplicate identifier '([\w$]+)'|conflicts with local declaration of '([\w$]+)'/.exec(ln)))
    return `'${m[1] ?? m[2]}' khai báo hai lần (thường: import từ "@robo3d" rồi lại khai báo const ${m[1] ?? m[2]}). Đổi tên biến của bạn hoặc bỏ khỏi import.`;
  if ((m = /has no exported member (?:named )?'([\w$]+)'/.exec(ln))) {
    const near = nearest(m[1]);
    return `"@robo3d" không có '${m[1]}'.${near.length ? ` Có phải: ${near.join(", ")}?` : ""} Danh sách đầy đủ trong agents/API3D.md.`;
  }
  if ((m = /Cannot find name '([\w$]+)'|\b([\w$]+) is not defined\b/.exec(ln))) {
    const x = m[1] ?? m[2];
    if (REACT_NAMES.has(x)) return `Thêm: import { ${x} } from "react";`;
    if (robo3dNames().has(x)) return `Thêm ${x} vào import { … } from "@robo3d".`;
    const near = nearest(x);
    return `'${x}' chưa được khai báo/import.${near.length ? ` Trong "@robo3d" có: ${near.join(", ")}.` : ""}`;
  }
  if ((m = /'([\w$]+)' does not exist in type|Property '([\w$]+)' does not exist on type/.exec(ln)))
    return `Prop/thuộc tính '${m[1] ?? m[2]}' không có — xem chữ ký component trong agents/API3D.md rồi dùng đúng tên prop.`;
  if (/TS1382|Did you mean `\{'>'\}`/.test(ln)) return "Trong JSX, ký tự > ở dạng chữ phải viết {'>'} (hoặc đưa vào chuỗi).";
  // ---- lỗi GPU / shader WebGPU (EngineGPU bắt qua three + thiết bị GPU) ----
  if (/Device Lost|device (?:was )?lost|GPUDevice.*lost/i.test(ln))
    return "Mất thiết bị GPU — thường là lỗi máy/driver, render lại một lần. Nếu lặp lại: shot quá nặng (quá nhiều đèn bóng, vòng lặp dài trong shader, tạo material/geometry mới mỗi khung) — giảm bớt.";
  if (/out of memory|OutOfMemory|GPUOutOfMemoryError/i.test(ln))
    return "GPU hết bộ nhớ: đừng tạo geometry/texture/material mới mỗi khung (dùng useMemo), giảm kích thước texture canvas.";
  if (/cannot (?:be )?(?:initialize|assign)|type mismatch|no matching (?:overload|call)|cannot convert|expected '?\w+'?, found|'(?:f32|i32|u32|vec[234](?:f|i|u)?|bool)' (?:cannot|can't)|invalid (?:type|conversion)/i.test(ln))
    return "Shader sai kiểu (WGSL): trong TSL dùng float()/int()/vec2()/vec3()/vec4() đúng kiểu, không trộn f32 với vec3; trong wgslFn khai báo kiểu biến khớp giá trị (let k: vec3f = …). Không chắc thì bỏ vật liệu node, dùng meshStandardMaterial.";
  if (/unresolved (?:identifier|value|call target|type)|undeclared identifier|unknown (?:identifier|function|type)|use of undeclared/i.test(ln))
    return "Shader dùng tên chưa có (WGSL): kiểm tra tên hàm/biến trong wgslFn (hàm WGSL viết thường: mix, clamp, normalize…; tham số phải khai báo trong fn(...)). Ưu tiên node TSL có sẵn trong \"three/tsl\" thay vì viết WGSL tay.";
  if (/maxBindGroups|maxSampledTexturesPerShaderStage|maxUniformBuffer|maxStorageBuffer|binding.*(?:limit|exceed)|exceeds? .*limit|too many (?:bindings|uniforms|textures)/i.test(ln))
    return "Vượt giới hạn binding/uniform/texture của GPU: bớt texture trên một vật liệu, gộp uniform, đừng tạo uniform()/texture() mới trong mỗi khung.";
  if (/Render pipeline creation failed|pipeline creation failed|Invalid ShaderModule|Invalid RenderPipeline|Uncaptured WebGPU|GPUValidationError/i.test(ln))
    return "Vật liệu node/shader của shot này không dựng được trên WebGPU (vật ra đen/biến mất). Sửa node TSL/wgslFn theo dòng lỗi ở trên, hoặc thay bằng meshStandardMaterial; tạo material một lần (useMemo), đừng tạo mới mỗi khung.";
  if (/^TSL:|NodeBuilder:|TSL: /.test(ln))
    return "Lỗi node TSL: dùng node đúng cách (Fn() phải được gọi, .assign()/.toVar() chỉ trong Fn(), số tham số khớp layout).";
  return null;
};
// ---------- lệch tông (render thử): độ sáng / bão hoà / cháy đen-trắng của từng shot so với các shot khác ----------
// Đọc PNG bằng zlib có sẵn (không thêm gói): chỉ 8 bit RGB/RGBA không interlace — đúng loại Remotion ghi ra. Lấy mẫu
// mỗi 2 điểm ảnh mỗi 2 hàng (vẫn phải bỏ lọc mọi hàng). Lịch sử: <out>/.style_stats.json (lần render mới nhất mỗi shot).
const pngStats = (file) => {
  const buf = fs.readFileSync(file);
  if (buf.readUInt32BE(0) !== 0x89504e47) return null;
  let off = 8, w = 0, h = 0, depth = 0, ctype = 0, inter = 0;
  const idat = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off);
    const type = buf.toString("latin1", off + 4, off + 8);
    const data = buf.subarray(off + 8, off + 8 + len);
    if (type === "IHDR") [w, h, depth, ctype, inter] = [data.readUInt32BE(0), data.readUInt32BE(4), data[8], data[9], data[12]];
    else if (type === "IDAT") idat.push(data);
    else if (type === "IEND") break;
    off += 12 + len;
  }
  if (depth !== 8 || inter !== 0 || (ctype !== 2 && ctype !== 6)) return null;
  const bpp = ctype === 6 ? 4 : 3;
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const stride = w * bpp;
  let prev = Buffer.alloc(stride);
  let cur = Buffer.alloc(stride);
  let n = 0, lum = 0, sat = 0, black = 0, white = 0;
  for (let y = 0; y < h; y++) {
    const base = y * (stride + 1);
    const f = raw[base];
    for (let x = 0; x < stride; x++) {
      const v = raw[base + 1 + x];
      const a = x >= bpp ? cur[x - bpp] : 0;
      const b = prev[x];
      const c = x >= bpp ? prev[x - bpp] : 0;
      let p;
      if (f === 0) p = 0;
      else if (f === 1) p = a;
      else if (f === 2) p = b;
      else if (f === 3) p = (a + b) >> 1;
      else {
        const q = a + b - c, pa = Math.abs(q - a), pb = Math.abs(q - b), pc = Math.abs(q - c);
        p = pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
      }
      cur[x] = (v + p) & 255;
    }
    if (!(y & 1)) {
      for (let x = 0; x < stride; x += 2 * bpp) {
        const r = cur[x], g = cur[x + 1], bl = cur[x + 2];
        const mx = Math.max(r, g, bl), mn = Math.min(r, g, bl);
        lum += 0.2126 * r + 0.7152 * g + 0.0722 * bl;
        if (mx > 0) sat += (mx - mn) / mx;
        if (mx <= 4) black++;
        if (mn >= 251) white++;
        n++;
      }
    }
    [prev, cur] = [cur, prev];
  }
  if (!n) return null;
  const r2 = (x) => Math.round(x * 1000) / 1000;
  return { lum: r2(lum / n / 255), sat: r2(sat / n), black: r2((100 * black) / n), white: r2((100 * white) / n) };
};
const median = (a) => {
  const s = [...a].sort((x, y) => x - y);
  return s.length % 2 ? s[s.length >> 1] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
};
// ---------- khung trống: trần + sàn trơn chiếm quá nhiều khung (trung vị cả shot; chỉ bối cảnh nướng sẵn) ----------
const BARE = { heavy: 0.52, light: 0.45, small: 0.42 }; // small: khung đã hơi trống mà người lớn nhất còn thấp hơn mức này thì cũng là nặng
/** Cảnh báo khung trống của một shot, dạng dòng "t=…: …" như frames; nặng = quá BARE.heavy. Shot wide: true được miễn, trong hạn mức. */
const bareFor = (id) => {
  const l = bareness[id];
  if (!l?.length) return [];
  const cap = long ? Math.max(1, Math.floor(allFiles.length / 8)) : 1;
  const nth = [...wides].sort().indexOf(id);
  if (nth >= 0 && nth < cap) return [];
  const tran = median(l.map((x) => x.tran)), san = median(l.map((x) => x.san)), k = median(l.map((x) => x.tran + x.san));
  if (k < BARE.light) return [];
  const p = (x) => `${Math.round(x * 100)}%`;
  const h = Object.values(heights[id] ?? {}), nho = h.length > 0 && median(h) < BARE.small;
  const msg = `${k >= BARE.heavy || nho ? "khung trống" : "khung hơi trống"}: ${p(k)} khung chỉ là trần (${p(tran)}) và sàn (${p(san)}) trơn${nho ? `, người lớn nhất chỉ cao ${p(median(h))} khung` : ""} → đặt lại máy bằng filmCam("bối cảnh", [{ at, h, sit, rotz }, …], { from }): `
    + `nó tự tìm góc gần, ít trần/sàn; hoặc cắt ngang đùi/ngực thay vì toàn thân, cho người đứng gần nhau và lệch lớp trước–sau${nth >= cap ? `; đã quá hạn mức ${cap} shot wide: true` : ""}`;
  const ts = [Math.min(...l.map((x) => x.t)), Math.max(...l.map((x) => x.t))];
  return [...new Set(ts)].map((t) => `t=${t.toFixed(2)}: ${msg}`);
};
// ---------- không thấy mặt ai: cả shot chỉ có lưng (chỉ bối cảnh nướng sẵn) ----------
const FACE = { heavy: 0.6, light: 0.35 };
const faceFor = (id) => {
  const l = Object.entries(faces[id] ?? {});
  const khong = l.filter(([, n]) => !n).map(([t]) => Number(t)).sort((a, b) => a - b);
  const k = khong.length / Math.max(1, l.length);
  if (k < FACE.light) return [];
  const msg = `${k >= FACE.heavy ? "không thấy mặt ai" : "ít thấy mặt"}: ${Math.round(k * 100)}% thời gian shot chỉ thấy lưng → nhân vật chính phải quay mặt về máy, `
    + `hoặc thấy mặt trong gương (filmMirror + keep); đưa đúng rotz của từng người vào filmCam và đổi from sang phía họ nhìn; đang đi thì đi ngang hoặc đi về phía máy`;
  return [...new Set([khong[0], khong[khong.length - 1]])].map((t) => `t=${t.toFixed(2)}: ${msg}`);
};
// ngưỡng: độ sáng lệch > 35% so với trung vị các shot khác, bão hoà > 40%, cháy đen/trắng > 5% khung (và hơn trung vị ≥ 3%)
const DRIFT = { lum: 0.35, sat: 0.4, clip: 5 };
const driftFor = (id, all) => {
  const others = Object.entries(all).filter(([k]) => k !== id).map(([, v]) => v);
  const me = all[id];
  if (!me || others.length < 2) return [];
  const pct = (x) => `${Math.round(x * 100)}%`;
  const out = [];
  const ml = median(others.map((o) => o.lum));
  if (ml > 0.02 && Math.abs(me.lum - ml) / ml > DRIFT.lum)
    out.push(`${me.lum < ml ? "tối hơn hẳn" : "sáng hơn hẳn"} (shot này độ sáng ${pct(me.lum)}, trung bình ${pct(ml)}) — chỉnh đèn/màu tường cho cùng tông các shot khác`);
  const ms = median(others.map((o) => o.sat));
  if (ms > 0.02 && Math.abs(me.sat - ms) / ms > DRIFT.sat)
    out.push(`${me.sat > ms ? "rực màu quá" : "nhạt màu quá"} (shot này độ bão hoà ${pct(me.sat)}, trung bình ${pct(ms)}) — dùng màu cùng bảng màu các shot khác`);
  for (const [k, label] of [["black", "cháy đen"], ["white", "cháy trắng"]]) {
    const mk = median(others.map((o) => o[k] ?? 0));
    if (me[k] > DRIFT.clip && me[k] - mk >= 3)
      out.push(`${label} ${me[k].toFixed(1)}% khung (shot này ${me[k].toFixed(1)}%, trung bình ${mk.toFixed(1)}%) — ${k === "black" ? "thêm đèn / bỏ vùng tối kín" : "giảm đèn / bỏ màu trắng phát sáng"}`);
  }
  return out;
};
// ---------- QC: xếp loại cảnh báo ----------
// [loại, nặng?, mẫu]: thứ tự quan trọng (mẫu đầu tiên khớp thắng)
const QC_KINDS = [
  ["xuyên người", true, /chồng lên/],
  ["xuyên vật", true, /đứng xuyên vào/],
  ["đồ xuyên người ngồi", true, /đâm xuyên qua người/],
  ["lòi khỏi áo", true, /lòi xuyên qua/],
  ["camera trong vật", true, /^camera nằm trong/],
  ["khung bị che", true, /^khung bị che/],
  ["3 giây đầu", true, /^mở đầu/],
  ["cắt đầu", true, /^đầu .*(bị cắt|nằm ngoài)|^cận mặt .*cắt mất/],
  ["che người đang nói", true, /\(đang nói\) chỉ thấy/],
  ["khung trống", true, /^khung trống/],
  ["không thấy mặt", true, /^không thấy mặt ai/],
  ["ít thấy mặt", false, /^ít thấy mặt/],
  ["khung hơi trống", false, /^khung hơi trống/],
  ["bị che", false, /chỉ thấy/],
  ["chồng trên màn hình", false, /chồng nhau .* trên màn hình/],
  ["cỡ nhân vật", false, /quá nhỏ|sát mép → lùi|chân và đầu sát mép/],
  ["sát mép", false, /nằm sát mép/],
];
const qcKind = (msg) => {
  for (const [kind, serious, re] of QC_KINDS) if (re.test(msg)) return { kind, serious };
  return { kind: "khác", serious: false };
};
/** Gom cảnh báo của một shot: cùng loại + cùng nội dung (bỏ số) = một mục, nhớ khoảng thời gian và số lần. */
const qcGroup = (lines) => {
  const groups = new Map();
  for (const ln of lines) {
    const m = /^t=([\d.]+):? (.*)$/.exec(ln);
    if (!m) continue;
    const t = Number(m[1]);
    const msg = m[2].trim();
    const { kind, serious } = qcKind(msg);
    const key = `${kind}|${msg.split("→")[0].replace(/-?\d+(?:[.,]\d+)?%?/g, "#")}`;
    const g = groups.get(key);
    if (!g) groups.set(key, { kind, serious, t0: t, t1: t, n: 1, ts: new Set([t]), msg });
    else if (!g.ts.has(t)) {
      g.ts.add(t);
      g.n++;
      g.t0 = Math.min(g.t0, t);
      g.t1 = Math.max(g.t1, t);
    }
  }
  return [...groups.values()]
    .map(({ ts, ...g }) => g)
    .sort((a, b) => Number(b.serious) - Number(a.serious) || a.t0 - b.t0);
};
const reportFailed = (id, detail) => {
  say(`!!! FAILED ${id}`);
  const lines = String(detail).split(/\r?\n/).slice(0, 30);
  for (const ln of lines) say(`  ${ln}`);
  const hints = [...new Set(lines.map(hintFor).filter(Boolean))].slice(0, 5);
  for (const h of hints) say(`  → Sửa: ${h}`);
};

if (mode === "test") {
  const renderIds = ids.filter((id) => times[id] && !compileErrors[id] && !overLimit.has(id));
  const inputProps = props(renderIds);
  let browser = await openBrowser("chrome", { chromiumOptions, ...browserOpts });
  const rendered = {};
  const styleFile = path.join(out, ".style_stats.json");
  let style = {};
  try {
    style = JSON.parse(fs.readFileSync(styleFile, "utf8"));
  } catch {
    style = {};
  }
  for (const k of Object.keys(style)) if (!allFiles.includes(`${k}.tsx`)) delete style[k]; // shot đã xoá
  let styleMs = 0;
  try {
    const composition = renderIds.length ? await selectComposition({ serveUrl, id: "Robo", inputProps, chromiumOptions, ...browserOpts, ...wait, puppeteerInstance: browser }) : null;
    for (const id of renderIds) {
      const [a, b] = times[id];
      const fr = (u) => Math.min(total - 1, Math.max(0, Math.round((a + (b - a) * u) * FPS)));
      // khung giữa luôn là test_sNN.png; --frames 3 thêm đầu/cuối shot rồi ghép test_sNN_strip.jpg (đầu | giữa | cuối)
      // JPEG: dải PNG ~340 KB (~450 KB base64) — agent đọc 2 dải một lượt là vượt ~900 KB, Kiro cắt hội thoại
      // và báo TOOL_USE_RESULT_MISMATCH; JPEG q3 chỉ ~50–80 KB
      // ROBO_TEST_AT="0.1,0.3,0.5,0.7,0.9": tự chọn các điểm (tỉ lệ trong shot, ≥ 3 điểm) để soi cảnh hành động dày hơn
      const at = nFrames === 3 ? (process.env.ROBO_TEST_AT ?? "").split(",").map(Number).filter((x) => x > 0 && x < 1) : [];
      const us = at.length >= 3 ? at : [0.1, 0.5, 0.9];
      const mid = us.length >> 1;
      const shotsAt = nFrames === 3 ? us.map((u, i) => [u, i === mid ? "" : `_${id}_${i + 1}`]) : [[0.5, ""]];
      const pngs = [];
      try {
        for (const [u, tag] of shotsAt) {
          const output = path.join(out, tag ? `.tmp${tag}.png` : `test_${id}.png`);
          for (let k = 0; ; k++) {
            lost = false;
            await renderStill({ composition, serveUrl, inputProps, output, frame: fr(u), scale, imageFormat: "png", puppeteerInstance: browser, chromiumOptions, ...browserOpts, onBrowserLog, overwrite: true, logLevel: "error", ...wait });
            if (!lost && !blank(output)) break;
            if (k === 2) throw new Error("ảnh ra trắng trơn 3 lần liền: card đồ hoạ mất ngữ cảnh WebGL (hết VRAM?) — không phải lỗi của shot");
            say(`! ${id}: card đồ hoạ mất ngữ cảnh, mở lại trình duyệt rồi chụp lại`);
            await browser.close({ silent: true });
            browser = await openBrowser("chrome", { chromiumOptions, ...browserOpts });
          }
          pngs.push(output);
        }
      } catch (e) {
        failedLog[id] ??= String(e?.message ?? e);
      }
      const main = path.join(out, `test_${id}.png`);
      if (failedLog[id]) delete style[id];
      else if (pngs.includes(main)) {
        const t0 = performance.now();
        try {
          const st = pngStats(main);
          if (st) style[id] = st;
        } catch {}
        styleMs += performance.now() - t0;
      }
      if (nFrames === 3 && pngs.length === shotsAt.length) {
        const strip = path.join(out, `test_${id}_strip.jpg`);
        try {
          execFileSync(ffmpeg, ["-y", "-loglevel", "error", ...pngs.flatMap((p) => ["-i", p]), "-filter_complex", `${long ? "vstack" : "hstack"}=inputs=${pngs.length}`, "-q:v", "3", strip], { stdio: "ignore" });
          rendered[id] = `strip ${id}: ${strip.split(path.sep).join("/")} (đầu | giữa | cuối shot)`;
        } catch {
          rendered[id] = `strip ${id}: không ghép được (thiếu ffmpeg?) — xem test_${id}.png`;
        }
        for (const p of pngs.filter((p) => p !== main)) fs.rmSync(p, { force: true });
      }
      if (agentOut) counts[id] = (counts[id] ?? 0) + 1;
    }
  } finally {
    await browser.close({ silent: true });
  }
  if (agentOut) fs.writeFileSync(countsFile, JSON.stringify(counts));
  try {
    fs.writeFileSync(styleFile, JSON.stringify(style));
  } catch {}
  if (process.env.ROBO_STYLE_DEBUG) say(`style stats: ${styleMs.toFixed(0)} ms`);
  const tsErrors = await tscDone;
  for (const id of want ?? ids) {
    if (!ids.includes(id)) {
      say(`built ${id}`);
      reportFailed(id, `không có three/${id}.tsx`);
      continue;
    }
    say(`built ${id}`);
    const errs = [...(compileErrors[id] ?? []), ...(tsErrors[id] ?? [])];
    if (errs.length) {
      reportFailed(id, errs.join("\n"));
      continue;
    }
    if (overLimit.has(id)) {
      say(`LIMIT ${id}: đã render thử ${counts[id]} lần (tối đa ${LIMIT}) — không render nữa. Typecheck vẫn OK.`);
      say(`  Giữ bản hiện tại; ghi chỗ còn chưa ổn vào progress rồi chuyển sang việc khác.`);
      continue;
    }
    if (rendered[id]) say(rendered[id]);
    if (failedLog[id]) reportFailed(id, failedLog[id]);
    else {
      say(`rendered ${id}`);
      for (const w of [...new Set(checks[id] ?? [])].slice(0, 12)) say(`  ! chồng hình ${id} ${w}`);
      for (const w of [...new Set(frames[id] ?? [])].slice(0, 8)) say(`  ! bố cục ${id} ${w}`);
      for (const w of [...bareFor(id).slice(0, 1), ...faceFor(id).slice(0, 1)]) say(`  ! bố cục ${id} ${w}`);
      for (const w of driftFor(id, style)) say(`  ! lệch tông ${id}: ${w}`);
      if (agentOut) {
        const left = LIMIT - (counts[id] ?? 0);
        say(left > 0 ? `  (${id}: còn ${left} lần render thử)` : `  (${id}: đây là lần render thử CUỐI — giữ bản này, ghi chỗ còn chưa ổn vào progress)`);
      }
    }
  }
} else if (mode === "qc") {
  const every = Math.max(1, Math.round(Number(opts.every || process.env.ROBO_QC_EVERY || 15)));
  const tmp = path.join(out, ".qc_frames");
  fs.rmSync(tmp, { recursive: true, force: true });
  const runIds = ids.filter((id) => times[id] && !compileErrors[id]);
  const inputProps = props(runIds);
  const composition = await selectComposition({ serveUrl, id: "Robo", inputProps, chromiumOptions, ...browserOpts, ...wait });
  const n = Math.ceil(total / every);
  let done = 0;
  await renderFrames({
    composition, serveUrl, outputDir: tmp, inputProps, imageFormat: "jpeg", jpegQuality: 40, scale, everyNthFrame: every,
    chromiumOptions, ...browserOpts, onBrowserLog, logLevel: "error", concurrency, ...wait,
    onStart: () => say(`built all (QC: ${n} khung mẫu / ${total}, mỗi ${every} khung)`),
    onFrameUpdate: () => {
      done++;
      if (done % 20 === 0 || done === n) say(`QC khung ${done}/${n}`);
    },
  });
  fs.rmSync(tmp, { recursive: true, force: true });
  const tsErrors = await tscDone;
  const bad = new Set([...Object.keys(compileErrors), ...Object.keys(tsErrors)]);
  for (const id of bad) reportFailed(id, [...(compileErrors[id] ?? []), ...(tsErrors[id] ?? [])].join("\n"));
  for (const [id, detail] of Object.entries(failedLog)) if (!bad.has(id)) reportFailed(id, detail);
  const shots = {};
  let heavy = 0;
  let light = 0;
  for (const id of ids) {
    // checks: "t=1.20 <msg>", frames: "t=1.20: <msg>" (định dạng của onBrowserLog ở trên)
    const items = qcGroup([...(checks[id] ?? []), ...(frames[id] ?? []), ...bareFor(id), ...faceFor(id)]);
    if (!items.length) continue;
    shots[id] = items;
    for (const g of items) {
      if (g.serious) heavy++;
      else light++;
      const span = g.t0 === g.t1 ? `t=${g.t0.toFixed(2)}` : `t=${g.t0.toFixed(2)}–${g.t1.toFixed(2)}`;
      say(`QC ${id} ${g.serious ? "nặng" : "nhẹ"} ${span} ×${g.n}: [${g.kind}] ${g.msg}`);
    }
  }
  const failed = [...new Set([...bad, ...Object.keys(failedLog)])].sort();
  const bare = Object.fromEntries(Object.entries(bareness).map(([id, l]) => [id, { tran: median(l.map((x) => x.tran)), san: median(l.map((x) => x.san)), tong: median(l.map((x) => x.tran + x.san)) }]));
  const report = { version: 1, bare, at: new Date().toISOString(), every, fps: FPS, samples: n, heavy, light, failed, shots };
  fs.mkdirSync(out, { recursive: true });
  fs.writeFileSync(path.join(out, "qc.json"), JSON.stringify(report, null, 1));
  const heavyShots = Object.entries(shots).filter(([, g]) => g.some((x) => x.serious)).map(([id]) => id);
  say(`QC_SUMMARY nặng=${heavy} nhẹ=${light} shots=${heavyShots.join(",") || "-"}`);
  say("DONE");
} else {
  const tmp = path.join(out, `.robo_render_${process.pid}`); // riêng từng lượt: hai lượt lỡ chạy chồng nhau không xoá ảnh của nhau
  fs.rmSync(tmp, { recursive: true, force: true });
  const pad = (n) => String(n).padStart(4, "0");
  const inputProps = props(ids.filter((id) => times[id]));
  const composition = await selectComposition({ serveUrl, id: "Robo", inputProps, chromiumOptions, ...browserOpts, ...wait });
  // --range a-b (số khung đếm từ 1): chỉ render đoạn đó, các khung khác giữ nguyên
  const [ra, rb] = (opts.range ?? "").split("-").map(Number);
  const end = Math.min(total, rb || total) - 1;
  let next = Math.max(0, (ra || 1) - 1);
  let fakeAt = Number(process.env.ROBO_FAKE_LOST) || 0; // thử nghiệm: giả vờ mất ngữ cảnh ở khung này (một lần)
  say(`built all (${total} khung, ${composition.width}x${composition.height})`);
  for (let stuck = 0, crash = 0; next <= end; ) {
    fs.rmSync(tmp, { recursive: true, force: true });
    const good = new Set();
    const { cancelSignal, cancel } = makeCancelSignal();
    lost = false;
    onLost = cancel;
    try {
      await renderFrames({
        composition, serveUrl, outputDir: tmp, inputProps, imageFormat: "png", scale, chromiumOptions, ...browserOpts, onBrowserLog, logLevel: "error",
        concurrency, ...wait, frameRange: [next, end], cancelSignal,
        onStart: () => {},
        onFrameUpdate: (_n, idx) => {
          if (lost) return;
          // cất từng khung ngay khi xong (tên tệp = số khung thật, từ 0): lượt này có chết giữa chừng cũng không mất gì
          const f = fs.readdirSync(tmp).find((x) => Number(/(\d+)\.png$/.exec(x)?.[1] ?? -1) === idx);
          if (!f || blank(path.join(tmp, f))) {
            lost = true;
            cancel();
            return;
          }
          fs.renameSync(path.join(tmp, f), path.join(out, `${pad(idx + 1)}.png`));
          good.add(idx);
          say(`Saved: '${out.split(path.sep).join("/")}/${pad(idx + 1)}.png'`);
          if (fakeAt && idx + 1 >= fakeAt) {
            fakeAt = 0;
            lost = true;
            cancel();
          }
        },
      });
    } catch (e) {
      if (!lost && (!film || ++crash > 3)) throw e;
      lost = true;
    }
    onLost = null;
    let n = 0;
    while (good.has(next + n)) n++;
    if (lost && n > 0) n--; // khung ngay trước lúc hỏng có thể vẽ dở: làm lại cho chắc
    next += n;
    if (next > end) break;
    stuck = n ? 0 : stuck + 1;
    if (stuck >= 4) throw new Error(`card đồ hoạ mất ngữ cảnh WebGL liên tục ở khung ${next + 1} (hết VRAM?) — đóng bớt chương trình dùng card rồi render lại`);
    say(`! khung ${next + 1}: card đồ hoạ mất ngữ cảnh (ảnh trắng), mở lại trình duyệt rồi render tiếp từ đây`);
    await new Promise((ok) => setTimeout(ok, 5000));
  }
  fs.rmSync(tmp, { recursive: true, force: true });
  const tsErrors = await tscDone;
  const bad = new Set([...Object.keys(compileErrors), ...Object.keys(tsErrors)]);
  for (const id of bad) reportFailed(id, [...(compileErrors[id] ?? []), ...(tsErrors[id] ?? [])].join("\n"));
  for (const [id, detail] of Object.entries(failedLog)) if (!bad.has(id)) reportFailed(id, detail);
  say("DONE");
}
process.exit(0);
