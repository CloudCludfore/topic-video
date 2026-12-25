# three.js Phim (renderer "film": baked light + many passes per frame, WebGL)

How to work: one reply that gets too long is cut off and everything in it is lost (this cost 10+ minutes each time in earlier runs).
Never plan the whole task in one long thought. Decide one file (or one part of a file), write it at once, then go on to the
next; refine by editing what is on disk.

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
   - Furniture is frozen, except what API3D.md lists under "Furniture that can MOVE" for that set. When the story turns or pushes such a
     thing, move it for real: `const deg = keys(t, [[12, 180], [12.7, 320]])`, then `<FilmSet … move={{ ghe: { rotz: deg } }} />` AND
     `rotz={deg}` on the person sitting in it. Never turn only the person: the backrest would go through the body. An angle lasts: later shots
     repeat it until the story turns it back. If the script turns something that is not listed, show it another way (the person turns the head).
   - Barber cape: `acc={{ barberCape: { on, color } }}` on the seated Actor (simulated cloth; on: keys 0 → 1 over ~1 s = thrown on, omitted = worn).
     Never build a cape, blanket or robe around a person from cones or boxes: arms and shoes poke through and QC rejects it. While worn, arms and
     torso stay still under the cloth: act with the head and face only.
   - Optional: at most ONE `<FilmArea>` as a rim/accent light. pointLight only for a small practical.
   - Outdoor sets (marked OUTDOOR in API3D.md) work the same way. Their sky and sun are baked in: no Sky, Ground, DayLights. For action put the
     camera in the lane looking along it, with lens 24–30 and `follow`; filmCam is for people who stand and talk.
   - Movable things can also fall: `move={{ xe1: { at: [x, y], rotz, lean: keys(t, [[t0, 0], [t0 + 0.4, 62, "in"]]), z: 0.2 } }}` (lean > 0 = to its own left side;
     a motorbike lies on the ground at about 62; `pitch` tips forwards).
2. Own set for places with no baked set (last choice, only if the shotlist row really has none): Room/Yard/furniture blocks + DayLights (or NightLights) + one `<FilmArea>` as a
   soft key. Rendered with the same camera and soft shadows but without bounced light, so it looks simpler: use a warm
   wall colour, fill the background with furniture, avoid big empty walls.

Rules that win over everything else:
- Characters are the plain `<Actor>` components from ./cast; the only exception is `<NhanVat id="…" t={t} … />` for a character listed under
  "Custom characters" in API3D.md, when the shotlist asks for it. No CineActor, no Cine* set, no gpu.tsx block, no
  "three/webgpu" or "three/tsl".
- People: the engine gives every Actor woven clothes, matte warm skin, strand hair and softened colours by itself (videos made before this keep the
  plain plastic look). Never rebuild clothes, hair or faces. Worn items: `acc` first; one you model yourself (scarf, apron, bag) goes in the
  Actor's `body` / `hip` prop and becomes cloth by itself. On the head (`head` prop) wrap cloth in `<group userData={{ nguoiMac: "vai" }}>`.
- Materials: meshStandardMaterial / meshPhysicalMaterial / meshBasicMaterial with colour, roughness, metalness,
  emissive and a colour `map`. Custom ShaderMaterial, onBeforeCompile, sprites and points are not drawn.
- Opacity is dithered (fine for small fades); do not build glass boxes or smoke out of transparent shells.
- The engine owns renderer, passes, tone mapping, exposure, fog, environment and bloom: never touch them.
- Camera in a baked set: `cam: filmCam("<set>", [{ at, h, sit, rotz }, …], { from })`. It finds the place in the room where every face is seen, nobody
  hides anybody and bare floor + ceiling is smallest. Give each person's place at the moment that matters (h 4.9 adult, 3.9 child; sit = seat height;
  rotz = where the face really points, the same number the Actor gets: with a true rotz it finds the face in a mirror by itself, with a false one you get a back), `keep: [[x, y, z]]` for a prop that must be visible, `from`/`sweep` for the side. Use frameGroup / dollyIn / orbit only
  for a special move, starting as close as filmCam does.
- "khung trống" in a test render or in QC = too much bare floor and ceiling (more than half is rejected). Fix it by coming closer and cutting at thigh or chest, by
  bringing people together, or with something in the foreground; never by tilting the camera. `wide: true` in the shot object excuses one deliberate
  wide shot per short video (one in eight shots of a long one).
- "không thấy mặt ai" = the shot shows only backs. Turn the main person to the camera, shoot from the side they look to, or catch the face in the mirror. A person who
  walks into the room walks toward the camera or across the frame, never away from it, above all in the first shot.
- An action shot has ONE hero object or event (the runaway cart, the crash, the rope, the passing train). Name it before placing the camera; in every test frame
  it must be readable at a glance, not covered by a bystander, 35–60 % of the frame width, in the upper 55 %. Recipe that works on a street: camera about 7–9 units
  AHEAD of the moving object and 4–5 to one side, height 3–4.5, looking back at it, lens 28–36, so it charges at the viewer; the people who chase it stand
  behind it and beside it (≥ 2.5 units off its line), one left, one right, all facing the camera. Never put a bystander between camera and hero, never a big back in front,
  never a lone arm at the edge (move that person out of the shot).
- Place people by arithmetic before the first render: with f = unit(target − cam), right = unit(f.y, −f.x, 0), up = right × f and k = (P − cam)·f, a point P is
  drawn at x = 0.5 + (P − cam)·right / k / (18 / lens) / 2 and y = 0.5 − (P − cam)·up / k / (32 / lens) / 2 (tall 9:16 frame, 0…1 from top left). An adult is 2.2 wide with arms and 4.9 high. Keep
  every body between 0.03 and 0.97 and the bodies' x ranges apart; check the first, middle and last moment of the shot.
- Someone on a `walk` / `run` path always faces the way they move: `face` only acts after they arrive. To see a runner's face, put the camera ahead of them (further along
  the path) or give them `lookBack`; changing `face` or `rotz` does nothing while they run.
- Mirrors listed for a set are real: they show the room behind the camera and all actors. A person facing the mirror: camera behind and beside them,
  `const face = filmMirror("<set>", [x, y, z of the face])`, `{ ...filmCam("<set>", [{ at, h, sit }], { from, keep: [face] }), focus: face }`. Give filmCam only
  the person who looks into the mirror; a tall frame has no space for a second one, who stands on the far side of the chair or out of the frame, never between the
  camera and the glass. (x, y, z) is the front of the face: about 0.12 × h in front of the head centre, z = sit + 0.54 × h when seated, 0.9 × h standing. The whole
  room is visible in it, so never put helper objects or a second copy of a person behind the camera.
- Every camera: lens 28–50 mm, one slow move, whole path inside the set's camera bounds. Focus is automatic on the
  character nearest the frame centre; for a prop or a rack focus set `cam.focus`.
- Everything that moves is a pure function of t (no useFrame, Date, Math.random). The engine evaluates render(t) several
  times inside one frame for motion blur, so a value that jumps between two t shows a ghost: cut hard changes on a
  whole frame (t = n/30) or ease them.
- After a test render clear every "! chồng hình", "! bố cục" and "camera nằm trong tường" line.
- Budget: a test frame takes a few seconds and only one film render runs well at a time. Render all your shots in one
  command and fix everything in one pass before the next.
