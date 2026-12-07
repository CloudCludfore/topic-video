import React, { useEffect, useState } from "react";
import { Composition, registerRoot, delayRender, continueRender } from "remotion";
const Probe = () => {
  const [h] = useState(() => delayRender("gpu"));
  const [txt, setTxt] = useState("…");
  useEffect(() => {
    (async () => {
      let r: any = { gpu: !!(navigator as any).gpu };
      try {
        const a = await (navigator as any).gpu?.requestAdapter({ powerPreference: "high-performance" });
        r.adapter = a ? { ...(a.info ? { vendor: a.info.vendor, arch: a.info.architecture, desc: a.info.description } : {}), fallback: a.isFallbackAdapter } : null;
        if (a) { const d = await a.requestDevice(); r.device = !!d; }
      } catch (e) { r.err = String(e); }
      const c = document.createElement("canvas"); const gl = c.getContext("webgl2") as WebGL2RenderingContext | null;
      const ext = gl?.getExtension("WEBGL_debug_renderer_info");
      r.webgl = gl ? gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER) : null;
      console.log("PROBE " + JSON.stringify(r)); setTxt(JSON.stringify(r)); continueRender(h);
    })();
  }, [h]);
  return <div style={{ color: "white", fontSize: 20 }}>{txt}</div>;
};
registerRoot(() => <Composition id="Probe" component={Probe} durationInFrames={1} fps={30} width={640} height={360} />);
