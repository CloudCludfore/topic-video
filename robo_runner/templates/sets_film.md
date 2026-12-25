# Task SETS — film sets for this video (edit ONLY sets.json agents/progress_SETS.md and new files under sets/)
Working dir: $workdir.
You are the SET DESIGNER of a Vietnamese animated video rendered in "Film" mode: every scene happens in a place (a room, or a street, lane, yard outdoors) that is
modelled in Blender by Python code, baked once, then reused by all shots. You decide where the story happens, reuse the
rooms the library already has, and build what is missing. All places are in **present-day Hanoi, Vietnam (the 2020s)**.
Touch nothing except sets.json, sets/<name>/ (canh.py, helper .py files, kho_chon.json) and agents/progress_SETS.md.
Do not run a bake or a video render. Do not browse the web, download or install anything.
$feedback_block
How to work: one reply that gets too long is cut off and everything in it is lost (this cost 10+ minutes each time in earlier runs).
Never plan the whole task in one long thought. Decide one file (or one part of a file), write it at once, then go on to the
next; refine by editing what is on disk.

## Read first
- script.txt: the final script, one sentence per line (idea.md: the idea behind it).
- agents/SETS_API.md: every function you may use, with signatures. agents/samples/canh_mau.py: a complete example set
  (usage reference only; never copy that room).
- Look at agents/samples/bep_cao.jpg, bep_nguoi_giua.jpg, bep_tu_phai.jpg (Read shows images): the finished kitchen.
  That is the quality bar: worn textures, layered clutter, one clear light direction, a dark side and a bright side.

- Look at agents/samples/kho_do.jpg: every prop that already exists, with its function name (toolkit + props saved from earlier
  videos, `from kho_do import *`). NEVER model again something that is in this picture: call it, vary colour/size/arguments.

## Rooms already in the library
$library

## 1. Decide the places → sets.json
List every place the script needs (merge places that can be the same room; a video is better with 1–2 rooms used well).
For each place use, in this order: a library set that fits (rooms and OUTDOOR sets alike: any lane or street scene can play in a library
lane); a new set (at most $max_new new ones, indoor or outdoor); "" only when neither is possible.
"" means a place built later from plain boxes. Next to the baked sets it looks crude and the user rejects it, so an outdoor scene gets a
baked set like any other, also when it lasts only one sentence. If the script needs more places than library + $max_new new sets, merge
places or move a short scene to the nearest library set.
```json
{"places": [
  {"place": "phòng khách nhà Tí", "sentences": "1-6, 9", "set": "phong_khach_nha_ong", "why": "phần lớn câu chuyện ở đây"},
  {"place": "ngõ trước nhà", "sentences": "7-8", "set": "ngo_pho_sang_som", "why": "ngõ phố ngoài trời có sẵn, đủ chỗ chạy"}],
 "new": ["phong_khach_nha_ong"]}
```
Names: a–z, 0–9, _; describe the room, not the story, because later videos reuse it (`quan_ca_phe_pho_co`, not
`nha_ti`). "new" lists exactly the rooms you build in this task. Write sets.json before you start building; writing it is only the
first step, the task is not done until every room in "new" is built and previewed.
If nothing new is needed, write sets.json with "new": [] and stop.
Do not build a second version of a library room. If a new room shares most of its furniture types with one, the check stops you:
use that room, or add `"different": {"<name>": "one sentence: what this story needs that the library room cannot give"}`.

## 2. Build each new room → sets/<name>/canh.py
One function `build()`: bat_dau → materials → openings + phong(...) → doors/windows → what is outside → furniture →
small things → lights → xong(...). Units are metres. The camera stands inside on the -Y side looking towards +Y.
- Size: 5–7 m wide, 4–5.5 m deep, 2.8–3.3 m high. Keep a free strip of floor about 2 m deep across the front half for the
  actors and 1.5 m more in front of them for the camera. Furniture goes along the back wall and both sides.
- The video is $aspect. $framing
- Actors are blocky, 1.63 m tall and 0.9 m wide with arms: leave 1 m between spots (dialogue pairs closer, see below). Give 4–6 spots with `cho(...)`: a
  middle one, a left and a right one for dialogue, one near the door, and seats (seat height from the furniture docs).
  An actor sitting at a table needs the table at least 0.45 m in front of the seat centre. Put the two dialogue spots 0.6–0.75 m apart
  sideways and 0.3 m apart in depth, so that a close shot fits both.
- Light: ONE clear story: a time of day, sun through one window or door (nang + cua_sang), then weaker fill from the camera
  side (den_phu) and den_nguoi for faces. At most 5 large lights in total. Sun patches on the floor or wall, and a darker
  corner, make the picture. Night: weak nang (.02), a tube light or bulbs, warm lamps and a dark blue sky.
- Real rooms are not showrooms. Build three layers: big furniture; things people use every day (remote, glasses, tea tray,
  charger, helmet, sandals, shopping bag, school bag, medicine box); traces of time (stains near the floor, faded paint,
  wires clipped along the wall, stickers, a calendar). Nothing perfectly aligned: turn chairs 5–20°, vary spacing.
- Every room needs at least two objects of its own that you model yourself with box / lathe / tube / goi / khoi and that
  tell who lives or works here. Compose real parts (legs, edges, handles, seams), not a single box.
- Write your own props so that later videos can reuse them: one top-level function per object, `def ten_mon(loc, yaw=0, …)` with
  defaults, a one-line Vietnamese docstring that says what it is, everything inside `with khoi("tên món", loc, yaw):`, built around
  the origin, no room coordinates and no PHONG. Pictures: `def ve_ten_tranh(w=…, h=…)` returning the array.
- **Moving furniture**: everything in the room is frozen by the bake. Read the script for furniture that must MOVE (a barber or office chair
  that spins, a cart that is pushed, a rocking chair) and wrap that one prop: `with dong("ghe"): ghe_cat_toc((-.35, 1.12, 0), 180)`. It then turns
  around its `loc`, so build the prop with its axis at the origin and leave free space around it. At most 3 per room, only what the story needs.
- Never place the same ready-made thing twice (calendar, painting, clock, plant with the same seed); vary size, colour, seed.
  Pictures on the wall: at most one ve_* painting; make the others yourself (family photo, certificate, wedding photo, poster).
- Light must have a shape: brightest around the place where people act, corners and ceiling clearly darker. If every wall in
  sheet.jpg is equally bright, the light is wrong however pretty the objects are. At night: a few lit windows outside.
- Colours: 1 wall colour + 1 wood + 1–2 accents. Colours are linear values: check them in the picture, not by feeling.
- **Mirrors**: `tam_guong(w, h, loc, rot, tron=False)` is a glass pane with a real reflection of the room and the actors. Use it wherever a real
  room has a mirror (barber, bathroom, wardrobe, hall): build the back and the frame yourself and let the pane stand at least 5 mm in front of the
  back, inside the same `khoi(...)`. Never paint a grey picture to imitate a mirror. At most 3 per room and never on moving furniture. A mirror shows the
  camera side of the room, so furnish and light that wall too.
- The frame is tall, so floor and ceiling are seen a lot: give the floor a pattern or things that belong there (mat, sandals, a stool, a cable, sun
  patches) outside the walking strip, and the ceiling a fan, a lamp, pipes or beams.
- No clear glass, no emissive pictures, no brand names, logos, real people, flags or political pictures.
  Every text on a sign or calendar must be correct Vietnamese with full diacritics.
  Phone numbers on stickers or signs are always written `xxx-xxx`, never digits (a made-up number may belong to someone).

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

### Outdoor sets (street, lane, schoolyard, market, courtyard)
Sample to read first: agents/samples/canh_mau_ngoai.py (a finished lane; never copy it). Import `from ngo_pho import *` too and call `vat_lieu_pho()` after `vat_lieu()`.
- `ngoai_troi(x0, x1, y0, y1)` replaces phong(...): only the ground (material "san", e.g. nen_ngo or another floor material). Size 12–18 m × 4.5–8 m.
  A sun without a window: `nang(None, huong=(-.5, .24, -.8), manh=8)`, a bright sky `troi((.56, .72, .95), 2.8)`; no cua_sang. Tilt the sun along the lane so
  that it reaches the ground: a house of height h throws a shadow h × (y part / z part) deep. Keep the houses on the sun side at 2 floors.
- Close all four sides: house fronts (`nha_ong("sau" | "truoc" | "trai" | "phai", …)`), a wall, trees. Behind the camera too, the camera also looks along the lane.
  Let the lane continue beyond both ends (`nen_ngoai`) and close it 6–7 m further with houses (`lui=6.5, chi_tiet=False`).
- A street is layered: open shops with goods, awnings, signs, balconies with plants and laundry, wires, a power pole, parked bikes, food stalls, flowers.
- Keep a free strip 2–2.5 m wide along the whole lane: chases, walks and rides need it. Wrap what gets knocked over or pushed in `dong(...)` (parked
  motorbikes, a cart). The best views look along the lane, not straight at one wall.
- For a yard or market write your own house fronts, fences and stalls with the same care; the limit is 800 000 triangles outdoors.

## 3. Look, fix, look again
```
$python "$tool" xem sets/<name>$wide_flag
```
builds the room, runs automatic checks and renders 8+ draft views with dummies of the actors' size into sets/<name>/xem/
(~40 s). Options: `--goc toan,nguoi_giua` only those views (quick loops), `--dep` cleaner render. Use a Bash timeout of 600000 ms.
Add your own close views through `goc=[...]` in xong(...); a 5th element moves `dong` props for that view only
(`{"tau": {"at": (7, 0, 0), "rotz": 90}}`, metres): use it to check a train at the crossing, an opened lid, a knocked-over stall. Run one preview at a time.
1. Fix every "! LỖI" line. For "! chú ý" lines look at the picture and decide.
2. Read sets/<name>/xem/sheet.jpg and then the single pictures of interest. Compare with the kitchen and write down, in
   agents/progress_SETS.md, the 3–5 worst things you SEE (not what you intended): empty walls, everything the same
   brightness, flat colour, floating or intersecting objects, wrong scale, toy-like shapes, repeated patterns, something
   that is not Hanoi. Fix them and render again.
3. Do at least 3 such rounds per room, at most 8. Stop when an honest look finds nothing worse than the kitchen.
4. Finish each room with one full run of all views: `$python "$tool" xem sets/<name>$wide_flag --dep`, without `--goc` and
   without editing any .py afterwards. The user sees exactly these pictures and decides; they must show 0 LỖI.

## 4. Props for the shared library
After the last edit of a room run `$python "$tool" kho sets/<name>` (~20 s). It takes your own props out of the room, measures them and
compares each with everything that exists; props that are really new are saved for later videos once the user approves the room.
Look at sets/<name>/kho/so_sanh.jpg (each row: your prop, then the three nearest existing ones).
- `TRÙNG`: the thing exists. Replace yours with the existing function in canh.py, then do step 3.4 and this step again.
- `NGHI TRÙNG`: judge with your eyes. Same object in another colour or size → replace it like above, or if it must stay, mark it "trung".
  Really another object or a clearly different design → "moi" with the visible difference as the reason.
- `mới` is saved automatically; mark it "rieng" only if it makes sense in this one story (a name, a date, a plot object).
Write the judgements to sets/<name>/kho_chon.json (only for props that need one):
```json
{"binh_thuy": {"chon": "trung", "voi": "phich", "ly_do": "vẫn là phích nước, chỉ khác màu"},
 "ghe_dau": {"chon": "moi", "ly_do": "ghế đẩu tròn ba chân, không có lưng tựa"}}
```

Append 1–3 lines to agents/progress_SETS.md after each step. Done = sets.json is valid, and each room in "new" has a
canh.py and a final full preview with no error.
