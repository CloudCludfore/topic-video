// Render shot three.js của một project robo (engine "three"). Chạy trên host (GPU), cwd bất kỳ.
//
//   node scripts/robo_render.mjs <project_dir> test <res%> <s01,s02|all> --out <dir>   → <dir>/test_sNN.png
//   node scripts/robo_render.mjs <project_dir> anim <res%> --out <frames_dir>          → <frames_dir>/0001.png …
//
// Đọc <project_dir>/three/sNN.tsx, DUR trong build2.py, length trong story.json (short 720x1280 / long 1280x720),
// renderer trong story.json ("webgpu": EngineGPU qua Chrome cài trên máy — ROBO_CHROME; khác: Engine WebGL).
// Chép shot vào src/three/robo/<project>/ (gitignore), typecheck (shot lỗi type → thay bằng shot đỏ + báo lỗi),
// bundle MỘT lần rồi render. Dòng in ra theo đúng định dạng Blender mà robo_runner/jobs.py đang đọc:
//   "built sNN", "rendered sNN", "!!! FAILED sNN" (+ chi tiết), "Saved: '<dir>/NNNN.png'".
import { bundle } from "@remotion/bundler";
import { openBrowser, renderFrames, renderStill, selectComposition } from "@remotion/renderer";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const REMOTION = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const LIB = path.join(REMOTION, "src", "three", "lib");
const FPS = 30;
const SHOT_RE = /^s\d{2}\.tsx$/;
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
const gpu = story.renderer === "webgpu";
const CHROME = process.env.ROBO_CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";
if (gpu && !fs.existsSync(CHROME)) fail(`renderer webgpu cần Chrome cài trên máy: không thấy ${CHROME} (đặt ROBO_CHROME)`);
const [W, H] = long ? [1280, 720] : [720, 1280];
const total = Math.round(dur * FPS) + 1; // = T(DUR) của Blender (khung 1 = t 0)

const srcDir = path.join(proj, "three");
const allFiles = fs.existsSync(srcDir) ? fs.readdirSync(srcDir).filter((f) => SHOT_RE.test(f)).sort() : [];
if (!allFiles.length) fail("chưa có three/sNN.tsx nào");
// test vài shot: chỉ typecheck + bundle đúng các shot đó (nhanh hơn, và shot đang viết dở của agent khác không làm hỏng)
const want = mode === "test" && only && only !== "all" ? only.split(",").map((s) => s.trim()).filter(Boolean) : null;
const files = want ? allFiles.filter((f) => want.includes(f.slice(0, 3))) : allFiles;
const ids = files.map((f) => f.slice(0, 3));
if (!files.length) {
  for (const id of want) say(`built ${id}\n!!! FAILED ${id}\n  không có three/${id}.tsx`);
  process.exit(0);
}

// ---------- chép vào workspace riêng của lần chạy này + typecheck ----------
// Mỗi lần chạy một thư mục riêng (nhiều agent render thử song song không xoá đè nhau); xong thì dọn.
const ROBO_WS = path.join(REMOTION, "src", "three", "robo");
const work = path.join(ROBO_WS, `${name}__${process.pid}_${Date.now().toString(36)}`);
let bundleDir = null;
const cleanup = () => {
  for (const d of [work, bundleDir]) if (d) try { fs.rmSync(d, { recursive: true, force: true }); } catch {}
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
const times = {};
const shared = ["cast.tsx"].filter((f) => fs.existsSync(path.join(srcDir, f))); // file dùng chung mà shot import
for (const f of shared) fs.writeFileSync(path.join(work, f), fs.readFileSync(path.join(srcDir, f), "utf8"));
for (const f of files) {
  const text = fs.readFileSync(path.join(srcDir, f), "utf8");
  fs.writeFileSync(path.join(work, f), text);
  const a = /\ba\s*:\s*(-?[\d.]+)/.exec(text);
  const b = /\bb\s*:\s*(-?[\d.]+)/.exec(text);
  times[f.slice(0, 3)] = a && b ? [Number(a[1]), Number(b[1])] : null;
}
const rel = (p) => path.relative(work, p).split(path.sep).join("/");
fs.writeFileSync(
  path.join(work, "tsconfig.json"),
  JSON.stringify(
    {
      compilerOptions: {
        target: "ES2022", module: "ESNext", moduleResolution: "bundler", jsx: "react-jsx", strict: false, skipLibCheck: true,
        noEmit: true, baseUrl: ".", paths: { "@robo3d": [rel(path.join(LIB, "index.ts"))] }, types: [],
      },
      files: [...shared, ...files, rel(path.join(REMOTION, "src", "three", gpu ? "EngineGPU.tsx" : "Engine.tsx"))],
    },
    null,
    1,
  ),
);
const tsErrors = {};
try {
  execFileSync(process.execPath, [path.join(REMOTION, "node_modules", "typescript", "bin", "tsc"), "-p", path.join(work, "tsconfig.json")], {
    cwd: work, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"],
  });
} catch (e) {
  const text = `${e.stdout ?? ""}${e.stderr ?? ""}`;
  for (const ln of text.split(/\r?\n/)) {
    const m = /^(s\d{2}|cast)\.tsx\((\d+),(\d+)\): (error .*)$/.exec(ln.trim());
    if (m) (tsErrors[m[1]] ??= []).push(`${m[1]}.tsx:${m[2]}:${m[3]} ${m[4]}`);
  }
  if (tsErrors.cast) {
    // cast.tsx hỏng thì mọi shot import nó đều hỏng theo: báo lỗi cast ở từng shot
    for (const id of ids) (tsErrors[id] ??= []).unshift(...tsErrors.cast);
    delete tsErrors.cast;
  }
  if (!Object.keys(tsErrors).length && text.trim()) say(`tsc: ${text.trim().split(/\r?\n/).slice(0, 10).join(" | ")}`);
}
for (const id of ids) if (!times[id] && !tsErrors[id]) tsErrors[id] = [`${id}.tsx: thiếu a/b dạng số (export default { a: 1.2, b: 3.4, … })`];

const good = ids.filter((id) => !tsErrors[id]);
const lines = [
  'import { Composition, registerRoot } from "remotion";',
  ...(gpu
    ? ['import { EngineGPU as Engine } from "../../EngineGPU";', 'import type { NamedShot } from "../../Engine";']
    : ['import { Engine, type NamedShot } from "../../Engine";']),
  ...good.map((id) => `import ${id} from "./${id}";`),
  "const CAM = { p0: [0, -10, 4], p1: [0, -10, 4], g0: [0, 0, 3], g1: [0, 0, 3], lens: 30 } as const;",
  "const broken = (id: string, a: number, b: number): NamedShot => ({ id, a, b, cam: { ...CAM, p0: [0, -10, 4], p1: [0, -10, 4], g0: [0, 0, 3], g1: [0, 0, 3] }, render: () => { throw new Error(`${id}: lỗi typecheck`); } });",
  "const SHOTS: NamedShot[] = [",
  ...ids
    .map((id) => (tsErrors[id] ? (times[id] ? `  broken("${id}", ${times[id][0]}, ${times[id][1]}),` : null) : `  { ...${id}, id: "${id}" },`))
    .filter(Boolean),
  "].sort((x, y) => x.a - y.a);",
  "const Comp = (p: { check?: boolean; flat?: boolean }) => <Engine shots={SHOTS} check={!!p.check} flat={!!p.flat} />;",
  `registerRoot(() => <Composition id="Robo" component={Comp} defaultProps={{ check: false, flat: false }} fps={${FPS}} width={${W}} height={${H}} durationInFrames={${total}} />);`,
];
fs.writeFileSync(path.join(work, "index.tsx"), lines.join("\n") + "\n");

// ---------- bundle + render ----------
const chromiumOptions = { gl: "angle" };
const browserOpts = gpu ? { browserExecutable: CHROME, chromeMode: "chrome-for-testing" } : {};
let serveUrl;
try {
  serveUrl = await bundle({
    entryPoint: path.join(work, "index.tsx"),
    // workspace mỗi lần một tên nên cache webpack gần như không trúng, lại bị nhiều tiến trình ghi cùng lúc: tắt
    enableCaching: process.env.ROBO_THREE_WEBPACK_CACHE === "1",
    onDirectoryCreated: (d) => (bundleDir = d),
    webpackOverride: (c) => ({ ...c, resolve: { ...c.resolve, alias: { ...(c.resolve?.alias ?? {}), "@robo3d": path.join(LIB, "index.ts") } } }),
  });
} catch (e) {
  fail(`bundle lỗi: ${String(e?.message ?? e).split("\n").slice(0, 12).join(" | ")}`);
}
// render thử: bật kiểm chồng hình; ROBO_LOOK=flat: tắt env/AO/bóng mềm (so sánh, hoặc máy yếu)
const inputProps = { check: mode === "test", flat: process.env.ROBO_LOOK === "flat" };
const composition = await selectComposition({ serveUrl, id: "Robo", inputProps, chromiumOptions, ...browserOpts });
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
const reportFailed = (id, detail) => {
  say(`!!! FAILED ${id}`);
  for (const ln of String(detail).split(/\r?\n/).slice(0, 30)) say(`  ${ln}`);
};

if (mode === "test") {
  const browser = await openBrowser("chrome", { chromiumOptions, ...browserOpts });
  try {
    for (const id of want ?? ids) {
      if (!ids.includes(id)) {
        reportFailed(id, `không có three/${id}.tsx`);
        continue;
      }
      say(`built ${id}`);
      if (tsErrors[id]) {
        reportFailed(id, tsErrors[id].join("\n"));
        continue;
      }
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
          say(`strip ${id}: ${strip.split(path.sep).join("/")} (đầu | giữa | cuối shot)`);
        } catch {
          say(`strip ${id}: không ghép được (thiếu ffmpeg?) — xem test_${id}.png`);
        }
        for (const p of [pngs[0], pngs[2]]) fs.rmSync(p, { force: true });
      }
      if (failedLog[id]) reportFailed(id, failedLog[id]);
      else {
        say(`rendered ${id}`);
        for (const w of [...new Set(checks[id] ?? [])].slice(0, 12)) say(`  ! chồng hình ${id} ${w}`);
      }
    }
  } finally {
    await browser.close({ silent: true });
  }
} else {
  for (const [id, errs] of Object.entries(tsErrors)) reportFailed(id, errs.join("\n"));
  const tmp = path.join(out, ".robo_render");
  fs.rmSync(tmp, { recursive: true, force: true });
  const pad = (n) => String(n).padStart(4, "0");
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
  for (const [id, detail] of Object.entries(failedLog)) if (!tsErrors[id]) reportFailed(id, detail);
  say("DONE");
}
process.exit(0);
