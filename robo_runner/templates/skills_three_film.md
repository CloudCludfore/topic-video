# three.js Phim (renderer "film": baked light + many passes per frame, WebGL)

The engine already does what three.js skills teach: soft area-light shadows, bounced light, reflections, real depth of
field, motion blur, anti-aliasing and the AgX grade. Do NOT load any three.js skill in this mode. Read agents/API3D.md
("Baked film sets", film.tsx, cine/camera.ts) and agents/samples/film_*.tsx instead.

Two kinds of shot:
1. Baked set (first choice): `<FilmSet name="bep_viet" keyAt={[x, y, z]} />` + actors + small props. Nothing else.
   ("bep_viet" is only the example here: use the set named in your shotlist row.)
   - The set brings its room, furniture, sun, sky, bounced light, beams, dust and steam. Never add DayLights,
     NightLights, Room, floor or walls. Never rebuild or cover its furniture.
   - keyAt = the point the key light aims at (Blender coords): chest/face of the main character. Keep it fixed in a shot.
   - People: `{...filmSpot("bep_viet", "giua")}` spreads at/rotz/sit of a ready spot; otherwise use the free floor.
   - Optional: at most ONE `<FilmArea>` as a rim/accent light. pointLight only for a small practical.
2. Own set for places with no baked set: Room/Yard/furniture blocks + DayLights (or NightLights) + one `<FilmArea>` as a
   soft key. Rendered with the same camera and soft shadows but without bounced light, so it looks simpler: use a warm
   wall colour, fill the background with furniture, avoid big empty walls.

Rules that win over everything else:
- Characters are the plain `<Actor>` components from ./cast. No CineActor, no Cine* set, no gpu.tsx block, no
  "three/webgpu" or "three/tsl".
- Materials: meshStandardMaterial / meshPhysicalMaterial / meshBasicMaterial with colour, roughness, metalness,
  emissive and a colour `map`. Custom ShaderMaterial, onBeforeCompile, sprites and points are not drawn.
- Opacity is dithered (fine for small fades); do not build glass boxes or smoke out of transparent shells.
- The engine owns renderer, passes, tone mapping, exposure, fog, environment and bloom: never touch them.
- Camera: lens 28–50 mm, one slow move, whole path inside the set's camera bounds. Focus is automatic on the
  character nearest the frame centre; for a prop or a rack focus set `cam.focus`.
- Everything that moves is a pure function of t (no useFrame, Date, Math.random). The engine evaluates render(t) several
  times inside one frame for motion blur, so a value that jumps between two t shows a ghost: cut hard changes on a
  whole frame (t = n/30) or ease them.
- After a test render clear every "! chồng hình", "! bố cục" and "camera nằm trong tường" line.
- Budget: a test frame takes a few seconds and only one film render runs well at a time. Render all your shots in one
  command and fix everything in one pass before the next.
