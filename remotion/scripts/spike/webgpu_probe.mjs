import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
const serveUrl = await bundle({ entryPoint: path.resolve("scripts/spike/probe_entry.tsx") });
const flags = process.argv.slice(2);
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";
for (const [gl, exe] of [["angle", CHROME], ["vulkan", CHROME]]) {
  const chromiumOptions = { gl };
  const extra = { browserExecutable: exe, chromeMode: "chrome-for-testing" };
  try {
    const composition = await selectComposition({ serveUrl, id: "Probe", chromiumOptions, ...extra });
    await renderStill({ composition, serveUrl, output: path.resolve(`out/probe_${gl}.png`), chromiumOptions, ...extra, overwrite: true, logLevel: "error",
      onBrowserLog: (l) => { if (l.text.startsWith("PROBE")) console.log(gl, l.text); } });
  } catch (e) { console.log(gl, "ERR", String(e?.message ?? e).slice(0, 200)); }
}
