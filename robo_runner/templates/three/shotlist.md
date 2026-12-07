# Shot list — SAMPLE "Bật đèn" (0–6.0 s, 30 fps, 720x1280 vertical, engine three.js)

Script and voice are final. One file per shot: three/sNN.tsx (`export default { a, b, cam, render }`).
Coordinates are Blender style (Z up, camera on the -Y side), passed through `B()` / `at`. Camera: p0 → p1 while
looking g0 → g1, lens in mm (36 mm sensor). Faces of the subject stay in the upper 55% of the frame (captions
sit at 60–72% height). The camera always moves slightly. Backgrounds are always filled.

## Cast (three/cast.tsx — every shot imports these, never redefines them)
- **Dad** — `<Dad … />`: blue shirt #2f6fe0, dark pants, short dark-brown hair, glasses.
- **Kid** — `<Kid … />`: orange shirt #ff9a1f, spiky yellow hair, scale 0.8, big head.

## Sets
- **phong_khach** — `<Room hx={9} hy={8} h={7.5} wall="#fff0c8" floor="wood" />`, window on the right wall
  (`WindowPane` at B(8.85, 1, 3.8), rotated -90°), teal sofa at (-4, 5), light switch on the back wall at (1.5, 7.95, 4.4)
  with a label "ĐÈN" above it. Night version: `NightLights` with a desk lamp, dark window.

| # | t (s) | Lời | Bối cảnh / hành động | Camera (p0 → p1, target, lens) |
|---|---|---|---|---|
| 1 | 0.00–2.10 | "Ở nhà mình, công tắc đèn cao quá đầu." | phong_khach day. Kid stands on a stool at (1.5, 6.6) facing the switch (rotz 180), right arm stretched up (R(-165)). Acting: Kid hops a little (jump 1.3 s); Dad `run` 0.3–1.5 s along (-6, 1) → (-1.5, 3), ends facing rotz 20, `jolt` at 1.5 s, face shock. | (0.6,-7.0,4.2) → (0.2,-6.2,4.0), target (0,1.5,2.8), 24mm |
| 2 | 2.10–4.00 | "Tách! Cả nhà sáng bừng." | phong_khach, side view of Kid at the switch; Acting: Kid presses (pose 2.9–3.3 s) then `cheer` 3.3–4.0 s; at 3.0 s the switch flips, PopText "TÁCH!" pops, sparkles, short shake 3.0–3.3 s. | (5.2,4.2,4.6) → (4.8,4.6,4.5), target (1.4,7.2,4.3), 26mm |
| 3 | 4.00–6.00 | "Nhưng tối nay bố ngủ quên trên bàn." | phong_khach night; desk at (0,0), Dad sits on a stool at (0,1.15) slumped asleep (torso R(45)), breathing, `nod` 4.9–5.4 s, notebook, Zzz. | orbit around (0,0.6,2.4), r 6.5, -25° → 20°, z 4.6 → 4.2, 28mm |

## Agents
- A: s01–s03
