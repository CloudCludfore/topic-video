// Render bản thử Backyard: ảnh tĩnh 3 khung mỗi bản + video đủ 4 s của mỗi bản, in thời gian.
// node scripts/spike/render_spike.mjs [still|video|all]
import path from "node:path";
import fs from "node:fs";
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";
const mode = process.argv[2] ?? "all";
const OUT = path.resolve("out/spike");
fs.mkdirSync(OUT, { recursive: true });
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const cfg = {
  Before: { chromiumOptions: { gl: "angle" } },
  After: { chromiumOptions: { gl: "angle" }, browserExecutable: CHROME, chromeMode: "chrome-for-testing" },
};
let t0 = Date.now();
const serveUrl = await bundle({ entryPoint: path.resolve("src/three/spike/entry.tsx") });
console.log("bundle", ((Date.now() - t0) / 1000).toFixed(1), "s");
const onBrowserLog = (l) => { if (l.type === "error" || /error|warn/i.test(l.text)) console.log("  [browser]", l.text.slice(0, 300)); };
for (const id of ["Before", "After"]) {
  const c = cfg[id];
  const composition = await selectComposition({ serveUrl, id, ...c });
  if (mode !== "video") {
    for (const f of [15, 60, 105]) {
      t0 = Date.now();
      await renderStill({ composition, serveUrl, frame: f, output: path.join(OUT, `${id}_${f}.png`), overwrite: true, logLevel: "error", onBrowserLog, ...c });
      console.log(id, "still", f, ((Date.now() - t0) / 1000).toFixed(1), "s");
    }
  }
  if (mode !== "still") {
    t0 = Date.now();
    await renderMedia({ composition, serveUrl, codec: "h264", outputLocation: path.join(OUT, `${id}.mp4`), overwrite: true, logLevel: "error", onBrowserLog, ...c });
    console.log(id, "video", composition.durationInFrames, "frames", ((Date.now() - t0) / 1000).toFixed(1), "s");
  }
}
