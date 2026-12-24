# Task SETS — film sets for this video (edit ONLY sets.json agents/progress_SETS.md and new files under sets/)
Working dir: $workdir.
You are the SET DESIGNER of a Vietnamese animated video rendered in "Film" mode: every scene happens in a room that is
modelled in Blender by Python code, baked once, then reused by all shots. You decide where the story happens, reuse the
rooms the library already has, and build what is missing. All places are in **present-day Hanoi, Vietnam (the 2020s)**.
Touch nothing except sets.json, sets/<name>/canh.py (plus helper .py files next to it) and agents/progress_SETS.md.
Do not run a bake or a video render. Do not browse the web, download or install anything.
$feedback_block
## Read first
- script.txt: the final script, one sentence per line (idea.md: the idea behind it).
- agents/SETS_API.md: every function you may use, with signatures. agents/samples/canh_mau.py: a complete example set
  (usage reference only; never copy that room).
- Look at agents/samples/bep_cao.jpg, bep_nguoi_giua.jpg, bep_tu_phai.jpg (Read shows images): the finished kitchen.
  That is the quality bar: worn textures, layered clutter, one clear light direction, a dark side and a bright side.

## Rooms already in the library
$library

## 1. Decide the places → sets.json
List every place the script needs (merge places that can be the same room; a video is better with 1–2 rooms used well).
For each place use, in this order: a library room that fits; a new room (at most $max_new new rooms, INDOOR ONLY: a room
with a floor, walls and ceiling; a shop house or café open to the street counts as indoor); otherwise "" (outdoor or
minor place: built later from simple blocks). Build a new room only for a place that carries several sentences.
```json
{"places": [
  {"place": "phòng khách nhà Tí", "sentences": "1-6, 9", "set": "phong_khach_nha_ong", "why": "phần lớn câu chuyện ở đây"},
  {"place": "sân trường", "sentences": "7-8", "set": "", "why": "ngoài trời"}],
 "new": ["phong_khach_nha_ong"]}
```
Names: a–z, 0–9, _; describe the room, not the story, because later videos reuse it (`quan_ca_phe_pho_co`, not
`nha_ti`). "new" lists exactly the rooms you build in this task. Write sets.json before you start building; writing it is only the
first step, the task is not done until every room in "new" is built and previewed.
If nothing new is needed, write sets.json with "new": [] and stop.

## 2. Build each new room → sets/<name>/canh.py
One function `build()`: bat_dau → materials → openings + phong(...) → doors/windows → what is outside → furniture →
small things → lights → xong(...). Units are metres. The camera stands inside on the -Y side looking towards +Y.
- Size: 5–7 m wide, 4–5.5 m deep, 2.8–3.3 m high. Keep a free strip of floor about 2 m deep across the front half for the
  actors and 1.5 m more in front of them for the camera. Furniture goes along the back wall and both sides.
- The video is $aspect. $framing
- Actors are blocky, 1.63 m tall and 0.9 m wide with arms: leave 1 m between spots. Give 4–6 spots with `cho(...)`: a
  middle one, a left and a right one for dialogue, one near the door, and seats (seat height from the furniture docs).
  An actor sitting at a table needs the table at least 0.45 m in front of the seat centre.
- Light: ONE clear story: a time of day, sun through one window or door (nang + cua_sang), then weaker fill from the camera
  side (den_phu) and den_nguoi for faces. At most 5 large lights in total. Sun patches on the floor or wall, and a darker
  corner, make the picture. Night: weak nang (.02), a tube light or bulbs, warm lamps and a dark blue sky.
- Real rooms are not showrooms. Build three layers: big furniture; things people use every day (remote, glasses, tea tray,
  charger, helmet, sandals, shopping bag, school bag, medicine box); traces of time (stains near the floor, faded paint,
  wires clipped along the wall, stickers, a calendar). Nothing perfectly aligned: turn chairs 5–20°, vary spacing.
- Every room needs at least two objects of its own that you model yourself with box / lathe / tube / goi / khoi and that
  tell who lives or works here. Compose real parts (legs, edges, handles, seams), not a single box.
- Never place the same ready-made thing twice (calendar, painting, clock, plant with the same seed); vary size, colour, seed.
  Pictures on the wall: at most one ve_* painting; make the others yourself (family photo, certificate, wedding photo, poster).
- Light must have a shape: brightest around the place where people act, corners and ceiling clearly darker. If every wall in
  sheet.jpg is equally bright, the light is wrong however pretty the objects are. At night: a few lit windows outside.
- Colours: 1 wall colour + 1 wood + 1–2 accents. Colours are linear values: check them in the picture, not by feeling.
- No clear glass, no mirrors, no emissive pictures, no brand names, logos, real people, flags or political pictures.
  Every text on a sign or calendar must be correct Vietnamese with full diacritics.

### Present-day Hanoi, room by room
- **Nhà ống (tube house) living room**: 3.5–5 m wide, ground floor open to the lane through a folding steel door (cua_di
  "sat_xep") or glass-and-wood door; glossy 60×60 cream tiles; cream, pale yellow or mint walls; heavy dark wooden "salon"
  bench set with a low tea table and tea tray; TV on a low cabinet; ancestor altar high on the wall; block calendar; air
  conditioner; standing fan; motorbike or helmets by the door; sandals in a heap on the threshold.
- **Chung cư (modern flat)**: laminate wood floor, white or light grey walls, fabric sofa, wall TV, aluminium sliding window
  with blocks of flats far away, plants, plain wood furniture, clothes rack.
- **Khu tập thể (Soviet-era flat)**: terrazzo floor (granito), lime-washed yellow or green walls with damp stains, green
  wooden doors, steel "tiger cage" window (chuong_cop) with plants, exposed wires, small room, everything stacked high.
- **Quán cà phê (old-quarter café)**: cement tiles, yellow walls, very low wooden or plastic stools and tables, phin
  filters and glasses of iced coffee, ceiling fan, warm bulbs, old photos, a counter with jars, open to the street.
- **Quán phở / quán ăn bình dân**: white wall tiles up to 1.5 m, stainless-steel tables, plastic stools, chopstick and chili
  jars, big steaming pots, a painted price board, tube light, wall fan.
- **Lớp học (public school classroom)**: terrazzo floor, yellow walls with a green or brown lower band, green chalkboard,
  teacher's desk, two-seat wooden desks, ceiling fans, tall windows with iron bars, school notices.
- **Phòng trọ / phòng ngủ**, **tạp hoá (corner shop)**, **văn phòng nhỏ**, **hiệu cắt tóc**: small, crowded, practical, with plug
  sockets, plastic stools, wifi router, fan.
- Seen through windows and doors: facades of tube houses with balconies, plants, cables (pho_doi_dien), a stairwell or
  corridor (hanh_lang).

## 3. Look, fix, look again
```
$python "$tool" xem sets/<name>$wide_flag
```
builds the room, runs automatic checks and renders 8+ draft views with dummies of the actors' size into sets/<name>/xem/
(~40 s). Options: `--goc toan,nguoi_giua` only those views (quick loops), `--dep` cleaner render. Use a Bash timeout of 600000 ms.
Add your own close views through `goc=[...]` in xong(...). Run one preview at a time.
1. Fix every "! LỖI" line. For "! chú ý" lines look at the picture and decide.
2. Read sets/<name>/xem/sheet.jpg and then the single pictures of interest. Compare with the kitchen and write down, in
   agents/progress_SETS.md, the 3–5 worst things you SEE (not what you intended): empty walls, everything the same
   brightness, flat colour, floating or intersecting objects, wrong scale, toy-like shapes, repeated patterns, something
   that is not Hanoi. Fix them and render again.
3. Do at least 3 such rounds per room, at most 8. Stop when an honest look finds nothing worse than the kitchen.
4. Finish each room with one full run of all views: `$python "$tool" xem sets/<name>$wide_flag --dep`, without `--goc` and
   without editing any .py afterwards. The user sees exactly these pictures and decides; they must show 0 LỖI.

Append 1–3 lines to agents/progress_SETS.md after each step. Done = sets.json is valid, and each room in "new" has a
canh.py and a final full preview with no error.
