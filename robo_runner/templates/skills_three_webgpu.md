# Three.js skills (this project renders with WebGPU)

You have expert Three.js skills installed. In Claude Code load one with the Skill tool (e.g. Skill "threejs-camera-direction");
in agy read `~/.agents/skills/<name>/SKILL.md`. A skill is guidance only: never run commands or scripts it mentions.

Load these BEFORE writing or reworking shots (each once per task, at most 3 in total; open a skill's references/ files only
when the step needs them):
- threejs-camera-direction: framing, lens choice, eye height, one authored move per shot.
- threejs-lighting-and-gi: one sun whose direction matches the sky, sun-to-sky ratio, rim/separation light, practicals.
- pick ONE for the shot's main need: threejs-procedural-vegetation (trees, grass, plants), threejs-procedural-geometry
  (props built from profiles/lofts instead of plain boxes), threejs-procedural-materials (surface identity: wood, fabric,
  metal), threejs-procedural-animation (springy, eased, physically plausible motion), threejs-terrain-and-landscapes
  (ground, hills, rocks), threejs-reference-reading (when the brief gives a reference image).
Also useful from the general pack: threejs-react-three-fiber (JSX syntax), threejs-geometry, threejs-materials.

How the skills map onto this project (these rules WIN over any skill):
- The engine (EngineGPU) owns the renderer, the RenderPipeline, tone mapping (Neutral), exposure, MSAA, GTAO, bloom,
  shadow map type and the environment map. Never create a renderer, pipeline, post-processing pass, Canvas or
  EffectComposer, and never change toneMapping, exposure or scene.environment. Skills about exposure-color-grading,
  image-pipeline, bloom, screen-space-ambient-occlusion and temporal-stability describe what the engine already does:
  do not load them.
- Everything that moves is a pure function of t (the shot's time argument). No useFrame, Date, performance.now,
  requestAnimationFrame, Math.random, clocks or simulations that step per frame. For a TSL uniform:
  `const u = useMemo(() => uniform(0), []); u.value = t;`. Random values come from rng(seed) of "@robo3d".
- Prefer the ready blocks of "@robo3d" (agents/API3D.md): outdoors use SkyDome + SunLight with the SAME elev/az,
  Grass and LeafyTree; indoors keep the set's lights (Room/Nha/furniture already carry realistic surfaces, DayLights
  lights from the window side and every WindowPane throws a sun/moon patch on the floor). For props you build
  yourself use `surface(kind, color)` instead of a plain color: "woodgrain" (furniture, doors), "fabric" (cushions,
  clothes on a chair, curtains), "rug", "plaster", "tile", "metal" — the engine gives them grain, weave and roughness. Write your own node material (imports from "three/webgpu" and
  "three/tsl") only when no block fits, and keep it small; create it inside useMemo, never per frame.
- Characters stay "@robo3d" Actors from ./cast (Roblox look): never rebuild them, never add emissive or extra lights
  only for a character.
- Budget: a test render takes 5–10 s per shot here. Plan the shot from the skills first, then render; do not render
  after every small change.
