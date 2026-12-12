# three.js Điện ảnh (renderer "cine": WebGPU + cinematic grade)

This project uses the cinematic library lib/cine, exported by "@robo3d" (agents/API3D.md, PART 1). The library already
holds the lighting, material and camera knowledge: do NOT load any three.js skill (Skill tool / ~/.agents/skills) in
this mode. Read API3D.md and the approved sample shots agents/samples/cine_*.tsx instead.

Priority rule (follow it in this order):
1. Use an existing component as-is: CineLivingRoom (and any other Cine* set in API3D.md), CineActor, Curtain,
   LightShafts, Dust, CineSteam, WaterSurface, Cushion/RoundedBox/Lathe/LeafCluster, Clutter.
2. Compose existing components and style helpers: place props on the layout constants (CINE_LIVING.seats, .table,
   .window, CINE_TEA…), colours from CINE_PALETTE / shade(), surfaces from cineMaterial(kind, color), randomness from
   hash1/pick (never Math.random), motion from wind(t, pos) so everything sways with the same WIND.
3. Only if no component fits: a small custom TSL node material (imports from "three/webgpu" and "three/tsl") built
   with the style.ts helpers (noiseNode, fbmNode, windNode, bumpNormal), created inside useMemo, driven by a uniform
   set from t. Write "hiệu ứng mới: <what and why>" in your progress note.

Rules that win over everything else:
- Characters: every character is `<CineActor style="roblox" …>` from ./cast (same props as <Actor>: look, scale, acc,
  at, rotz, sit, t, act, face). Never rebuild a character, never make it emissive, never add a light only for it.
- Sets carry their own light: CineLivingRoom already has sun, sky and fill for `hour` ("morning" | "afternoon" |
  "night"). Do not add DayLights/NightLights or extra key lights. Outdoors use SkyDome + SunLight with the SAME
  elev/az as CINE_SUN[hour], plus Grass and LeafyTree.
- The engine owns renderer, post-processing, tone mapping (AgX), exposure, bloom, AO and the colour grade. Never
  create a renderer, Canvas, pipeline or pass; never touch toneMapping, exposure, scene.environment or fog.
- Camera: use a cine/camera.ts helper (dollyIn, pushInFace, overShoulder, twoShot, establishing, truck, orbitAround,
  crane, dollyZoom, whipPan…) or a Cam path like the samples. One move per shot, small handheld at most.
- Framing: for 2–4 people in one shot use `frameGroup([A, B, …], {h, fill, from})`; it picks the camera side where
  nobody blocks anybody and fits everyone with margin. Indoors wrap the cam in `safeCam(cam, {ceil, bounds, avoid})`
  so it stays under the ceiling, inside the walls and out of furniture. After a test render read every
  "! bố cục sNN …" line (head cut, blocked, overlap, too small, at the edge): each one names the fix; apply it.
- Everything that moves is a pure function of t: no useFrame, Date, performance.now, Math.random, clocks or
  per-frame simulations.
- Budget: a test render is ~10 s per shot. Plan from shotlist.md, API3D.md and the samples first; render all your
  shots in one command; fix everything in one pass before the next render.
