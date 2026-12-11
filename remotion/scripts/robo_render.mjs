// Render shot three.js của một project robo (engine "three"). Chạy trên host (GPU), cwd bất kỳ.
//
//   node scripts/robo_render.mjs <project_dir> test <res%> <s01,s02|all> --out <dir>   → <dir>/test_sNN.png
//   node scripts/robo_render.mjs <project_dir> anim <res%> --out <frames_dir>          → <frames_dir>/0001.png …
//
// Đọc <project_dir>/three/sNN.tsx, DUR trong build2.py, length trong story.json (short 720x1280 / long 1280x720),
// renderer trong story.json ("webgpu": EngineGPU qua Chrome cài trên máy — ROBO_CHROME; khác: Engine WebGL).
// NHANH: bundle webpack (engine + @robo3d, src/three/host.tsx) build MỘT lần, cache trong .robo_bundle/<hash mã nguồn>;
// mỗi lần chạy chỉ dịch các shot bằng esbuild (< 1 s) rồi gửi mã qua inputProps. Typecheck (tsc) chạy song song với
// render; shot lỗi type vẫn báo "!!! FAILED sNN". Dòng in ra theo đúng định dạng Blender mà robo_runner/jobs.py đọc:
//   "built sNN", "rendered sNN", "!!! FAILED sNN" (+ chi tiết), "Saved: '<dir>/NNNN.png'".
// GIỚI HẠN RENDER THỬ: khi --out là agents/out_<NAME> (agent cảnh), mỗi shot được render thử tối đa ROBO_TEST_LIMIT
// lần (mặc định 4; đếm trong <out>/.test_counts.json). Quá giới hạn: vẫn typecheck nhưng không render nữa.
import { bundle } from "@remotion/bundler";
import { openBrowser, renderFrames, renderStill, selectComposition } from "@remotion/renderer";
import { build as esbuild } from "esbuild";
import { execFile, execFileSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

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
    if (argv[i] === "--out" || argv[i] === "--frames") opts[argv[i].slice(2)] = argv[++i];
    else pos.push(argv[i]);
  }
}
const out = opts.out ? path.resolve(opts.out) : null;
const nFrames = opts.frames === "3" ? 3 : 1;
const [projArg, mode, resArg, only] = pos;
if (!projArg || !["test", "anim"].includes(mode) || !out) fail("dùng: robo_render.mjs <project_dir> test|anim <res%> [shots] --out <dir>");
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
const CHROME = process.env.ROBO_CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";
if (gpu && !fs.existsSync(CHROME)) fail(`renderer ${story.renderer} cần Chrome cài trên máy: không thấy ${CHROME} (đặt ROBO_CHROME)`);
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
      files: [...shared, ...files, rel(path.join(THREE_SRC, gpu ? "EngineGPU.tsx" : "Engine.tsx"))],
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

// ---------- render ----------
const chromiumOptions = { gl: "angle" };
const browserOpts = gpu ? { browserExecutable: CHROME, chromeMode: "chrome-for-testing" } : {};
const shotSrc = (id) => {
  const [a, b] = times[id] ?? [0, 0];
  return compileErrors[id] ? { id, a, b, error: compileErrors[id].join("\n") } : { id, a, b, code: code[id] };
};
const props = (list) => ({
  gpu, ...(look ? { look } : {}), shots: list.map(shotSrc), check: mode === "test", flat: process.env.ROBO_LOOK === "flat", w: W, h: H, dur: total,
});
fs.mkdirSync(out, { recursive: true });

const failedLog = {}; // shot → lỗi runtime bắt được qua console
const checks = {}; // shot → cảnh báo chồng hình (không trùng)
const onBrowserLog = (log) => {
  const m = /!!! FAILED (s\d{2}): ([\s\S]*)/.exec(log.text ?? "");
  if (m && !failedLog[m[1]]) failedLog[m[1]] = m[2];
  const c = /ROBO_CHECK (s\d{2}) (t=[\d.]+): (.*)/.exec(log.text ?? "");
  if (c) (checks[c[1]] ??= []).push(`${c[2]} ${c[3]}`);
};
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
  return null;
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
  const browser = await openBrowser("chrome", { chromiumOptions, ...browserOpts });
  const rendered = {};
  try {
    const composition = renderIds.length ? await selectComposition({ serveUrl, id: "Robo", inputProps, chromiumOptions, ...browserOpts, puppeteerInstance: browser }) : null;
    for (const id of renderIds) {
      const [a, b] = times[id];
      const fr = (u) => Math.min(total - 1, Math.max(0, Math.round((a + (b - a) * u) * FPS)));
      // khung giữa luôn là test_sNN.png; --frames 3 thêm đầu/cuối shot rồi ghép test_sNN_strip.jpg (đầu | giữa | cuối)
      // JPEG: dải PNG ~340 KB (~450 KB base64) — agent đọc 2 dải một lượt là vượt ~900 KB, Kiro cắt hội thoại
      // và báo TOOL_USE_RESULT_MISMATCH; JPEG q3 chỉ ~50–80 KB
      const shotsAt = nFrames === 3 ? [[0.1, `_${id}_1`], [0.5, ""], [0.9, `_${id}_3`]] : [[0.5, ""]];
      const pngs = [];
      try {
        for (const [u, tag] of shotsAt) {
          const output = path.join(out, tag ? `.tmp${tag}.png` : `test_${id}.png`);
          await renderStill({ composition, serveUrl, inputProps, output, frame: fr(u), scale, imageFormat: "png", puppeteerInstance: browser, chromiumOptions, ...browserOpts, onBrowserLog, overwrite: true, logLevel: "error" });
          pngs.push(output);
        }
      } catch (e) {
        failedLog[id] ??= String(e?.message ?? e);
      }
      if (pngs.length === 3) {
        const strip = path.join(out, `test_${id}_strip.jpg`);
        try {
          execFileSync(ffmpeg, ["-y", "-loglevel", "error", "-i", pngs[0], "-i", pngs[1], "-i", pngs[2], "-filter_complex", `${long ? "vstack" : "hstack"}=inputs=3`, "-q:v", "3", strip], { stdio: "ignore" });
          rendered[id] = `strip ${id}: ${strip.split(path.sep).join("/")} (đầu | giữa | cuối shot)`;
        } catch {
          rendered[id] = `strip ${id}: không ghép được (thiếu ffmpeg?) — xem test_${id}.png`;
        }
        for (const p of [pngs[0], pngs[2]]) fs.rmSync(p, { force: true });
      }
      if (agentOut) counts[id] = (counts[id] ?? 0) + 1;
    }
  } finally {
    await browser.close({ silent: true });
  }
  if (agentOut) fs.writeFileSync(countsFile, JSON.stringify(counts));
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
      if (agentOut) {
        const left = LIMIT - (counts[id] ?? 0);
        say(left > 0 ? `  (${id}: còn ${left} lần render thử)` : `  (${id}: đây là lần render thử CUỐI — giữ bản này, ghi chỗ còn chưa ổn vào progress)`);
      }
    }
  }
} else {
  const tmp = path.join(out, ".robo_render");
  fs.rmSync(tmp, { recursive: true, force: true });
  const pad = (n) => String(n).padStart(4, "0");
  const inputProps = props(ids.filter((id) => times[id]));
  const composition = await selectComposition({ serveUrl, id: "Robo", inputProps, chromiumOptions, ...browserOpts });
  await renderFrames({
    composition, serveUrl, outputDir: tmp, inputProps, imageFormat: "png", scale, chromiumOptions, ...browserOpts, onBrowserLog, logLevel: "error",
    concurrency: process.env.ROBO_THREE_CONCURRENCY || null,
    onStart: () => say(`built all (${total} khung, ${composition.width}x${composition.height})`),
    onFrameUpdate: (_n, idx) => say(`Saved: '${out.split(path.sep).join("/")}/${pad(idx + 1)}.png'`),
  });
  for (const f of fs.readdirSync(tmp)) {
    const m = /(\d+)\.png$/.exec(f);
    if (m) fs.renameSync(path.join(tmp, f), path.join(out, `${pad(Number(m[1]) + 1)}.png`));
  }
  fs.rmSync(tmp, { recursive: true, force: true });
  const tsErrors = await tscDone;
  const bad = new Set([...Object.keys(compileErrors), ...Object.keys(tsErrors)]);
  for (const id of bad) reportFailed(id, [...(compileErrors[id] ?? []), ...(tsErrors[id] ?? [])].join("\n"));
  for (const [id, detail] of Object.entries(failedLog)) if (!bad.has(id)) reportFailed(id, detail);
  say("DONE");
}
process.exit(0);
