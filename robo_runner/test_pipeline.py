"""Test offline GĐ6a+b+c: scaffold, scripttext, máy trạng thái pipeline (job giả, không gọi agent/VieNeu thật).

Chạy: python robo_runner/test_pipeline.py — mọi thứ ghi vào thư mục tạm (ROBO_ROOT / ROBO_STATE_DIR riêng).
"""

import json
import os
import re
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="robo_gd6_"))
os.environ["ROBO_ROOT"] = str(TMP / "videos")
os.environ["ROBO_STATE_DIR"] = str(TMP / "state")
os.environ["ROBO_TEMPLATE"] = "mau"
os.environ.setdefault("ROBO_RUNNER_TOKEN", "x" * 32)
sys.path.insert(0, str(Path(__file__).resolve().parent))

# project mẫu giả (không chép project thật)
MAU = TMP / "videos" / "mau"
for rel, text in {
    "lib.py": "# lib\n", "build2.py": "import lib\nDUR = 62.9  # old\nFPS = 30\nrender_setup(RES)\nSHOTS.sort(key=lambda s: s[1])\n",
    "make_captions.py": "KEY = {'abc', 'xyz'}\nprint(KEY)\n", "shots/__init__.py": "",
    "shots/kit_b.py": '"""Kit B."""\nGRASS = 1\n_P = 2\n\n\ndef pig(loc, s=1.0):\n    """Một con heo."""\n\n\ndef _hid():\n    pass\n',
    "shots/kit_c.py": "def broken(:\n", "shots/s01.py": "# shot riêng, không được chép\n",
    "agents/run_agent.sh": "#!/bin/sh\nclaude -p x --effort high --model m\n", "agents/API.md": "# api\n", "agents/brief_A.md": "# brief cũ\n",
    "agents/brief_common.md": "# common cũ\n", "shotlist.md": "| 1 | cũ |\n", "shots/s02.py": "#\n", "shots/s03.py": "#\n",
    "vieneu/fit.py": "# fit\n", "fonts/a.ttf": "f", "script.txt": "Kịch bản cũ.\n",
}.items():
    (MAU / rel).parent.mkdir(parents=True, exist_ok=True)
    (MAU / rel).write_text(text, encoding="utf-8")
(TMP / "state").mkdir()

import agents  # noqa: E402
import audio  # noqa: E402
import jobs  # noqa: E402
import pipeline  # noqa: E402
import publish  # noqa: E402
import scaffold  # noqa: E402
import scripttext  # noqa: E402
import tts  # noqa: E402
from jobs import Busy, Job  # noqa: E402
from projects import ProjectError, list_projects, project_dir, state_dir  # noqa: E402

REAL_START_TEST, REAL_START_FULL, REAL_START_QC = jobs.start_test, jobs.start_full, jobs.start_qc  # luồng chung thay bằng job giả; engine three test bản thật

# Luồng chung dùng IDEAS cố định (5 hình thức đầu): tắt luật "hình thức lâu chưa dùng", phần riêng bên dưới test nó.
REQUIRED_FORMS = pipeline.required_forms
pipeline.required_forms = lambda project: []

N = 0


def ok(cond, what):
    global N
    if not cond:
        raise AssertionError(what)
    N += 1


def raises(exc, fn, *a):
    try:
        fn(*a)
    except exc as e:
        return str(e)
    raise AssertionError(f"{fn.__name__}{a} không ném {exc.__name__}")


# ---------- scaffold ----------
r = scaffold.create("thu")
d = project_dir("thu")
for f in ("lib.py", "build2.py", "make_captions.py", "shots/kit_b.py", "agents/run_agent.sh", "vieneu/fit.py",
          "fonts/a.ttf", "idea.md"):
    ok((d / f).is_file(), f"scaffold thiếu {f}")
for f in ("shots/s01.py", "agents/brief_A.md", "script.txt"):
    ok(not (d / f).exists(), f"scaffold chép thừa {f}")
ok("DUR = 60.0" in (d / "build2.py").read_text(encoding="utf-8"), "DUR chưa đặt 60")
ok("KEY = set()" in (d / "make_captions.py").read_text(encoding="utf-8"), "KEY chưa xoá")
_b2 = (d / "build2.py").read_text(encoding="utf-8")
ok((d / "depth.py").is_file(), "scaffold thiếu depth.py")
ok("render_setup(RES)\nimport depth; depth.pre()\n" in _b2 and "SHOTS.sort(key=lambda s: s[1])\ndepth.post(SHOTS)" in _b2,
   "build2.py chưa gắn depth")
ok(scaffold._add_depth(_b2) == _b2, "gắn depth 2 lần")
raises(ProjectError, scaffold._add_depth, "DUR = 1\n")
ok((d / "cam.py").is_file(), "scaffold thiếu cam.py")
_kc = pipeline.kit_catalogue(d)
ok("## cam.py" in _kc and "def orbit(" in _kc and "def slowmo(" in _kc and "def freeze(" in _kc and "_run" not in _kc,
   "KITS.md thiếu mục cam.py")
_dt = (Path(pipeline.__file__).parent / "templates" / "director.md").read_text(encoding="utf-8")
ok("cam.py" in _dt and "2–4 special shots" in _dt, "director.md chưa dặn shot điện ảnh")
ok((d / "vieneu" / "trucly").is_dir(), "thiếu vieneu/trucly")
raises(ProjectError, scaffold.create, "thu")
raises(ProjectError, scaffold.create, "Bad-Name")
raises(ProjectError, scaffold.create, "../x")
ok(not list((TMP / "videos").glob(".*scaffold.tmp")), "còn thư mục tạm")

# ---------- tên tự do ----------
ok(scaffold.slug("Không Trọng Lực!") == "khong_trong_luc", scaffold.slug("Không Trọng Lực!"))
ok(scaffold.slug("Đường đua 2 — xe tăng") == "duong_dua_2_xe_tang", "slug đ/ký tự lạ")
ok(scaffold.slug("!!!") == "video" and len(scaffold.slug("ab " * 100)) <= 60, "slug rỗng/dài")
r1 = scaffold.create_titled("  Mưa   là kẹo ")
r2 = scaffold.create_titled("Mưa là kẹo")
ok(r1["name"] == "mua_la_keo" and r2["name"] == "mua_la_keo_2" and r1["title"] == "Mưa là kẹo", f"{r1} {r2}")
ok(json.loads((state_dir("mua_la_keo_2") / "meta.json").read_text(encoding="utf-8"))["title"] == "Mưa là kẹo",
   "meta.json")
r3 = scaffold.create_titled("   ")  # không nhập tên -> tên tạm theo giờ, chưa có tiêu đề
ok(re.fullmatch(r"video_\d{8}_\d{4}", r3["name"]) and r3["title"] == "" and
   not (state_dir(r3["name"]) / "meta.json").exists(), f"tạo không tên: {r3}")
r4 = scaffold.create_titled("")
ok(r4["name"] == r3["name"] + "_2" or r4["name"] != r3["name"], f"tên tạm trùng: {r4}")
ok(pipeline._title_of(r3["name"]) == r3["name"], "chưa có tiêu đề phải dùng tên thư mục")
pipeline.set_title(r3["name"], "  Mưa   kẹo ")
pipeline.set_title(r3["name"], "Không ghi đè")
ok(pipeline._title_of(r3["name"]) == "Mưa kẹo", "set_title")
pipeline.set_title("mua_la_keo", "Khác")
ok(pipeline._title_of("mua_la_keo") == "Mưa là kẹo", "set_title ghi đè tiêu đề user đặt")
ok(next(x for x in list_projects() if x["name"] == r3["name"])["title"] == "Mưa kẹo", "list_projects thiếu title")
raises(ProjectError, scaffold.create_titled, "x" * 201)
ok(scaffold.create_titled("../../etc")["name"] == "etc", "tên có ../ phải thành tên an toàn")

# ---------- scripttext ----------
GOOD = "\n".join(f"Câu số {i} kể chuyện một thế giới không có trọng lực rất vui." for i in range(20)) + "\n"
ok(scripttext.check(GOOD, GOOD) == [], f"kịch bản tốt bị báo lỗi: {scripttext.check(GOOD, GOOD)}")
ok(any("không kết thúc" in e for e in scripttext.check(GOOD + "Thiếu dấu\n", GOOD)), "không bắt thiếu dấu câu")
two = GOOD.replace("vui.\n", "vui. Hai câu.\n", 1)
ok(any("nhiều hơn một câu" in e for e in scripttext.check(two, GOOD)), "không bắt 2 câu/dòng")
ok(any("câu" in e and "bằng nhau" in e for e in scripttext.check(GOOD, GOOD + "Thêm.\n")), "không bắt lệch số câu")
ok(any("Độ dài" in e for e in scripttext.check("Ngắn quá.\n", "Ngắn quá.\n")), "không bắt quá ngắn")
ok(scripttext.check("", "") == ["script.txt rỗng"], "không bắt rỗng")

# ---------- pipeline với job giả ----------
LAUNCHED = []
SEQ = [0]


def fake_job(project, kind, name=None, cb=None):
    SEQ[0] += 1
    j = Job(id=f"j{SEQ[0]}", project=project, kind=kind, params={"name": name} if name else {})
    j.on_end = cb
    jobs.JOBS[j.id] = j
    LAUNCHED.append(j)
    return j


def fake_agent(project, name, tries, after=None, effort=None, read=()):
    j = fake_job(project, "agent", name, after)
    j.params["effort"] = effort
    return j


agents.start_agent = fake_agent
TTS_CALLS = []


def fake_tts(project, voice, sub, on_end=None):
    TTS_CALLS.append((project, voice, sub))
    return fake_job(project, "tts", None, on_end)


tts.start = fake_tts


def finish(job, status="done", message="xong", **params):
    job.status, job.message = status, message
    job.params.update(params)
    job.on_end(job)


def P(p="thu"):
    return pipeline.view(p)["pipeline"]


# chưa có quy trình
ok(pipeline.view("thu")["pipeline"] is None, "view khi chưa có quy trình")
raises(ProjectError, pipeline.approve, "thu")
raises(ProjectError, pipeline.start, "thu", "idea", "", "", 60)
raises(ProjectError, pipeline.start, "thu", "xx", "a", "", 60)
raises(ProjectError, pipeline.start, "thu", "suggest", "", "", 10)
raises(ProjectError, pipeline.start, "thu", "suggest", "a" * 3000, "", 60)

# gợi ý không từ khoá
v = pipeline.start("thu", "suggest", "", "", 60)
s = v["pipeline"]
ok(s["step"] == "ideas" and s["status"] == "running", "start suggest -> ideas running")
brief = (d / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("No keywords given" in brief and "$" not in brief.replace("$ ", ""), "brief ý tưởng sai")
ok(LAUNCHED[-1].params["name"] == "WRITER", "không chạy WRITER")
raises(Busy, pipeline.start, "thu", "suggest", "", "", 60)
raises(ProjectError, pipeline.retry, "thu")

# WRITER ghi ideas.json hỏng -> failed -> chạy lại
(d / "ideas.json").write_text("[1,2]", encoding="utf-8")
finish(LAUNCHED[-1])
ok(P()["steps"]["ideas"]["status"] == "failed", "ideas.json hỏng không báo lỗi")
pipeline.retry("thu")
ok(P()["status"] == "running" and not (d / "ideas.json").exists(), "retry ideas")
old_job = LAUNCHED[-2]
# công thức Shorts: >= STRANGE_MIN ý neu_thi_sao (ý 1 là neu_thi_sao), các hình thức khác không trùng,
# >= LOOP_MIN ý kết vòng lặp (vong_lap/ket_mo ở ý 3, 4)
IDEA_FORMS = ["neu_thi_sao", "neu_thi_sao", "hanh_trinh", "neu_thi_sao", "nhat_ky"]
IDEA_SETTINGS = ["nha", "truong", "xom", "cho", "cong_vien"]  # 3 ý neu_thi_sao ở 3 bối cảnh khác nhau
IDEAS = [{"title": f"Ý {i}", "premise": f"Nếu {i} thì sao?", "pitch": "Luật lạ. Hài. Twist.",
          "form": IDEA_FORMS[i], "ending": list(pipeline.ENDINGS)[(i + 1) % len(pipeline.ENDINGS)],
          "setting": IDEA_SETTINGS[i]}
         for i in range(5)]
(d / "ideas.json").write_text(json.dumps(IDEAS, ensure_ascii=False), encoding="utf-8")
finish(old_job)  # job cũ kết thúc muộn: bị bỏ qua
ok(P()["step"] == "ideas" and P()["status"] == "running", "callback job cũ làm đổi trạng thái")
# agent thoát mã 1 nhưng đã ghi đủ ideas.json -> Chạy lại nhận luôn, không gọi WRITER lần nữa
finish(LAUNCHED[-1], "error", "Lỗi (mã thoát 1)")
ok(P()["status"] == "failed", "agent lỗi không làm bước ideas failed")
n_launch = len(LAUNCHED)
pipeline.retry("thu")
s = P()
ok(s["step"] == "pick" and s["status"] == "waiting" and len(s["ideas"]) == 5, "ideas -> pick waiting")
ok(len(LAUNCHED) == n_launch, "retry ideas đã có ideas.json hợp lệ vẫn chạy lại WRITER")
ok(jobs._env()["PYTHONUTF8"] == "1", "tiến trình con chưa bật UTF-8")
# test vừa xong, on_end (chế độ tự động) chạy full ngay: Blender đã thoát nên không được báo bận
bj = Job(id="bj", project="thu", kind="test", params={})
bj.status, bj.finishing = "done", True
jobs.JOBS[bj.id] = bj
jobs._check_blender_free()
bj.status, bj.finishing = "running", False
raises(Busy, jobs._check_blender_free)
jobs.JOBS.pop(bj.id)

# chọn ý tưởng
raises(ProjectError, pipeline.pick, "thu", 7, "")
pipeline.pick("thu", 2, "")
s = P()
ok(s["step"] == "script" and s["status"] == "running" and "Nếu 2 thì sao?" in s["idea"], "pick -> script")
ok("Nếu 2 thì sao?" in (d / "idea.md").read_text(encoding="utf-8"), "idea.md chưa ghi")
ok(pipeline._title_of("thu") == "Ý 2", f"tiêu đề chưa lấy từ ý tưởng chọn: {pipeline._title_of('thu')}")
ok("Nếu 2 thì sao?" in (d / "agents" / "brief_WRITER.md").read_text(encoding="utf-8"), "brief script thiếu idea")

# sửa kịch bản khi WRITER đang chạy -> Busy
import studio  # noqa: E402
raises(Busy, studio.write_file, "thu", "script", "x.", None)

# WRITER xong nhưng không ghi script.txt
finish(LAUNCHED[-1])
ok(P()["steps"]["script"]["status"] == "failed", "thiếu script.txt không báo lỗi")
pipeline.retry("thu")

# kịch bản lỗi -> chặn duyệt
(d / "script.txt").write_text("Ngắn quá.\n", encoding="utf-8")
(d / "vieneu" / "script.txt").write_text("Ngắn quá.\n", encoding="utf-8")
finish(LAUNCHED[-1])
v = pipeline.view("thu")
ok(v["pipeline"]["step"] == "approve_script" and v["pipeline"]["status"] == "waiting", "script -> approve waiting")
ok(v["script_problems"], "không có script_problems")
raises(ProjectError, pipeline.approve, "thu")

# viết lại
pipeline.rewrite("thu")
ok(P()["step"] == "script" and P()["status"] == "running", "rewrite -> script running")
(d / "script.txt").write_text(GOOD, encoding="utf-8")
(d / "vieneu" / "script.txt").write_text(GOOD, encoding="utf-8")
finish(LAUNCHED[-1])
ok(pipeline.view("thu")["script_problems"] == [], "kịch bản tốt vẫn báo lỗi")

# runner khởi động lại khi đang chạy: mất job -> failed
pipeline.rewrite("thu")
jobs.JOBS.pop(LAUNCHED[-1].id)
s = P()
ok(s["status"] == "failed" and "Mất job" in s["steps"]["script"]["error"], "không phát hiện mất job")
pipeline.retry("thu")
finish(LAUNCHED[-1])

# hủy
raises(ProjectError, pipeline.cancel, "thu")

# duyệt -> tts
pipeline.approve("thu")
s = P()
ok(s["steps"]["approve_script"]["status"] == "ok" and s["step"] == "tts" and s["status"] == "running", "approve -> tts")
ok(studio.state("thu")["approvals"]["script"]["valid"], "studio chưa ghi duyệt")
raises(Busy, pipeline.start, "thu", "suggest", "", "", 60)
pipeline.cancel("thu")
job = LAUNCHED[-1]
finish(job, "cancelled")  # job giả không có proc: jobs.cancel không đổi gì, tự kết thúc như tiến trình bị kill
ok(P()["steps"]["tts"]["status"] == "cancelled", "tts chưa ghi cancelled")
pipeline.retry("thu")
import time  # noqa: E402

finish(LAUNCHED[-1], dur=63)
s = P()
ok(s["step"] == "direct" and s["status"] == "failed" and "words.json" in s["steps"]["direct"]["error"],
   "tts -> direct thiếu words.json phải failed")
ok(s["steps"]["tts"]["status"] == "ok", "tts chưa ok")

# ---------- GĐ6b: DIRECTOR ----------
(d / "words.json").write_text("[]", encoding="utf-8")
(d / "vieneu" / "starts.json").write_text("[]", encoding="utf-8")
pipeline.retry("thu")
s = P()
ok(s["step"] == "direct" and s["status"] == "running" and LAUNCHED[-1].params["name"] == "DIRECTOR", "direct running")
brief = (d / "agents" / "brief_DIRECTOR.md").read_text(encoding="utf-8")
ok("$workdir" not in brief and "$seconds" not in brief and "$blender" not in brief and "60 s" in brief,
   "brief DIRECTOR chưa thay biến")
ok(brief.startswith("# Task DIRECTOR") and "agents/KITS.md" in brief and "$kits" not in brief, "brief DIRECTOR sai tiêu đề/kit")
kits = (d / "agents" / "KITS.md").read_text(encoding="utf-8")
ok("## shots/kit_b.py" in kits and "Kit B." in kits and "GRASS" in kits and "_P" not in kits, f"KITS.md sai: {kits}")
ok("- `def pig(loc, s=1.0)` — Một con heo." in kits and "_hid" not in kits, f"KITS.md thiếu hàm: {kits}")
ok("## shots/kit_c.py" in kits and "không đọc được" in kits, "kit lỗi cú pháp phải được ghi chú, không làm hỏng")
ok(LAUNCHED[-1].params["effort"] == "medium", "DIRECTOR phải chạy effort medium")
sh = (d / "agents" / "run_agent.sh").read_text(encoding="utf-8")
ok(agents.EFFORT_VAR in sh and agents.EFFORT_FLAG not in sh and agents.RUNNER_MARK in sh
   and b"\r" not in (d / "agents" / "run_agent.sh").read_bytes(),
   f"run_agent.sh phải là bản của runner (effort + model dự phòng, LF): {sh}")
ok("--effort high" in (MAU / "agents" / "run_agent.sh").read_text(encoding="utf-8"), "không được sửa project mẫu")

# patch_runner: chỉ thay script đúng bản scaffold cũ (mẫu + vá effort), không đụng project gốc hay script sửa tay
old_sh = (MAU / "agents" / "run_agent.sh").read_text(encoding="utf-8").replace(agents.EFFORT_FLAG, agents.EFFORT_VAR)
f_sh = d / "agents" / "run_agent.sh"
f_sh.write_text(old_sh, encoding="utf-8", newline="")
ok(not agents.patch_runner("thu") and f_sh.read_text(encoding="utf-8") == old_sh, "agent đang chạy thì không được thay script")
f_sh.write_text(agents.runner_script(), encoding="utf-8", newline="")
scaffold.create("thu_sh")
d_sh = project_dir("thu_sh")
f_sh = d_sh / "agents" / "run_agent.sh"
f_sh.write_text(old_sh, encoding="utf-8", newline="")
ok(agents.patch_runner("thu_sh") and agents.RUNNER_MARK in f_sh.read_text(encoding="utf-8"), "patch_runner phải thay bản scaffold cũ")
ok((d_sh / "agents" / "run_agent.sh.bak").read_text(encoding="utf-8") == old_sh, "patch_runner phải sao lưu bản cũ")
f_sh.write_text(old_sh + "# sửa tay\n", encoding="utf-8", newline="")
ok(not agents.patch_runner("thu_sh") and "# sửa tay" in f_sh.read_text(encoding="utf-8"), "script sửa tay không được thay")
_sh_saved = f_sh.read_bytes()
f_sh.unlink()
ok(agents.patch_runner("thu_sh") is False, "thiếu run_agent.sh thì patch_runner trả False, không ném lỗi")
f_sh.write_bytes(_sh_saved)
_prev = __import__("subprocess").run(["git", "show", "add280a:robo_runner/templates/run_agent.sh"], capture_output=True,
                       cwd=Path(agents.__file__).parent)
if _prev.returncode == 0:  # bản runner cũ (có model dự phòng, chưa theo dõi Kiro) phải được nâng lên bản mới
    f_sh.write_bytes(_prev.stdout.replace(b"\r\n", b"\n"))
    ok(agents.patch_runner("thu_sh") and agents.RUNNER_MARK in f_sh.read_text(encoding="utf-8"),
       "patch_runner phải thay bản runner cũ (add280a)")
    f_sh.write_bytes(_prev.stdout.replace(b"\r\n", b"\n") + b"# edited by hand\n")
    ok(not agents.patch_runner("thu_sh"), "bản runner cũ đã sửa tay thì không được thay")
    f_sh.write_bytes(_sh_saved)
_srv_src =(Path(agents.__file__).parent / "server.py").read_text(encoding="utf-8")  # không import: server bật modelfwd
ok("agents.patch_runner(p)" in _srv_src, "nút chạy agent tay phải vá script như quy trình (patch_runner)")
mau_before = (MAU / "agents" / "run_agent.sh").read_bytes()
ok(not agents.patch_runner(MAU.name) and (MAU / "agents" / "run_agent.sh").read_bytes() == mau_before,
   "không được vá project mẫu")
fj = Job(id="fwdt", kind="agent", project="thu", params={"name": "A"}, total=3)
agents._agent_line(fj, "try 1: api")
ok("API Error" in fj.message and "thử lại" in fj.message, f"message lần thử sai: {fj.message}")
agents._agent_line(fj, "model: gemini-4-neon-xhigh")
ok(fj.params.get("model") == "gemini-4-neon-xhigh" and "gemini-4-neon-xhigh" in fj.message, "phải ghi model dự phòng")
agents._agent_line(fj, "model: ../evil")
ok(fj.params.get("model") == "gemini-4-neon-xhigh", "tên model lạ phải bị bỏ qua")

# tiến độ trực tiếp: dòng cuối transcript của phiên DIRECTOR đang chạy
agents.CLAUDE_PROJECTS = TMP / "claude"
tdir = agents._transcript_dir("thu")
tdir.mkdir(parents=True)
ok(pipeline.view("thu")["activity"] is None, "chưa có transcript thì activity phải None")
tr = tdir / "abcdef01-0000-0000-0000-000000000000.jsonl"
lines = [{"type": "user", "message": {"role": "user", "content": "Read agents/brief_DIRECTOR.md and carry out"}},
         {"type": "assistant", "timestamp": "2026-11-25T06:20:00.000Z", "message": {"content": [
             {"type": "tool_use", "name": "Read", "input": {"file_path": str(d / "agents" / "KITS.md")}}]}}]
tr.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
act = pipeline.view("thu")["activity"]
ok(act and act["text"] == "Read: agents/KITS.md" and act["kind"] == "use" and abs(act["t"] - 1795587600) < 1,
   f"activity sai: {act}")
with open(tr, "a", encoding="utf-8") as f:
    f.write(json.dumps({"type": "assistant", "timestamp": "2026-11-25T06:21:00Z", "message": {"content": [
        {"type": "tool_use", "name": "Write", "input": {"file_path": str(d / "shotlist.md")}}]}}) + "\n")
ok(pipeline.view("thu")["activity"]["text"] == "Write: shotlist.md", "activity không cập nhật dòng mới")
for f in ("shotlist.md", "brief_common.md", "brief_A.md", "shot_s01.py", "shot_s02.py"):
    ok((d / "agents" / "samples" / f).is_file(), f"thiếu mẫu {f}")
ok(not (d / "shotlist.md").exists() and not (d / "shots" / "s01.py").exists(), "mẫu chép nhầm vào project")


def direction(rows, briefs):
    (d / "shotlist.md").write_text("# Shotlist\n| # | t (s) | Lời |\n|---|---|---|\n" +
                                   "".join(f"| {i} | 0–2 | x |\n" for i in rows), encoding="utf-8")
    (d / "agents" / "brief_common.md").write_text("# common\n", encoding="utf-8")
    for b in d.glob("agents/brief_[A-Z].md"):
        b.unlink()
    for n, sh in briefs.items():
        (d / "agents" / f"brief_{n}.md").write_text(
            f"# Task {n} — build shots {' '.join(sh)} (create ONLY these shots/sNN.py files)\nRead.\n",
            encoding="utf-8")


# shotlist/brief sai: trùng shot, thiếu shot
direction([1, 2, 3, 4, 5], {"A": ["s01", "s02"], "B": ["s02", "s03"]})
probs = pipeline.direction_problems("thu")[0]
ok(any("s02 nằm trong cả" in e for e in probs) and any("s04, s05" in e for e in probs), f"không bắt lỗi brief: {probs}")
ok(any("liên tục" in e for e in (direction([1, 3], {"A": ["s01"]}) or pipeline.direction_problems("thu")[0])),
   "không bắt shotlist nhảy số")
direction([1, 2, 3, 4, 5], {"A": ["s01", "s02"], "B": ["s02", "s03"]})
finish(LAUNCHED[-1])
v = pipeline.view("thu")
ok(v["pipeline"]["status"] == "failed" and v["pipeline"]["steps"]["direct"]["invalid"], "brief sai không báo lỗi")
ok(v["direction_problems"], "view thiếu direction_problems")
n_launch = len(LAUNCHED)
raises(ProjectError, pipeline.retry, "thu")  # vẫn sai, còn shotlist -> không chạy lại DIRECTOR
ok(len(LAUNCHED) == n_launch, "retry khi brief vẫn sai lại chạy agent")

# sửa tay cho hợp lệ -> retry đi tiếp sang scenes, chạy tối đa theo Busy
direction([1, 2, 3, 4, 5, 6], {"C": ["s05", "s06"], "A": ["s01", "s02"], "B": ["s03", "s04"]})
ok(pipeline.direction_problems("thu") == ([], {"A": ["s01", "s02"], "B": ["s03", "s04"], "C": ["s05", "s06"]}),
   f"brief hợp lệ bị báo lỗi: {pipeline.direction_problems('thu')}")
RUNNING = []
real_fake = agents.start_agent


def limited(project, name, tries, after=None, effort=None):
    live = [j for j in RUNNING if j.status == "running"]
    if len(live) >= 2:
        raise Busy("Đã có 2 agent đang chạy")
    j = real_fake(project, name, tries, after, effort)
    RUNNING.append(j)
    return j


agents.start_agent = limited
pipeline.retry("thu")
v = pipeline.view("thu")
s = v["pipeline"]
ok(s["steps"]["direct"]["status"] == "ok" and s["step"] == "scenes" and s["status"] == "running", "retry -> scenes")
st = {x["name"]: x["status"] for x in v["scenes"]}
ok(st == {"A": "running", "B": "running", "C": "pending"}, f"hàng đợi sai: {st}")
ok("Đã có 2 agent" in s["message"], "message không nói lý do chờ")
ok(RUNNING[0].params["effort"] == "high" and "activity" in v["scenes"][0], "agent cảnh phải chạy effort high + có activity")
ok(studio.state("thu")["approvals"]["script"]["valid"], "duyệt kịch bản mất sau khi DIRECTOR ghi shotlist")

# A hỏng vì proxy (400 orphaned tool_result ở mọi lần thử) -> tự chạy lại phiên mới; hết lượt thì failed
# nhưng hàng đợi vẫn chạy C (agent lỗi không chặn agent khác)
orphan = d / "agents" / "A.json"
orphan.write_text(json.dumps({"is_error": True, "result": "API Error: 400 orphaned tool_result in conversation history."}),
                  encoding="utf-8")


def last(name):
    return [j for j in RUNNING if j.params["name"] == name][-1]


finish(last("A"), "error", "agent lỗi")
sa = {x["name"]: x for x in pipeline.view("thu")["scenes"]}["A"]
ok(sa["status"] == "running" and "orphaned" in sa["note"] and last("A") is not RUNNING[0],
   f"lỗi orphaned phải tự chạy lại: {sa}")
for i in range(pipeline.SCENE_PROXY_RELAUNCH):
    finish(last("A"), "error", "agent lỗi")
st = {x["name"]: x for x in pipeline.view("thu")["scenes"]}
ok(st["A"]["status"] == "failed" and "vì lỗi proxy" in st["A"]["error"], f"hết lượt chạy lại phải failed: {st['A']}")
ok(sum(j.params["name"] == "A" for j in RUNNING) == 1 + pipeline.SCENE_PROXY_RELAUNCH, "số lần chạy A sai")
ok(st["B"]["status"] == "running" and st["C"]["status"] == "running" and P()["status"] == "running",
   f"agent lỗi không được chặn hàng đợi: {[(k, v['status']) for k, v in st.items()]}")
finish(last("B"), "error", "agent lỗi")  # agent lỗi thường (không phải proxy): không tự chạy lại
ok({x["name"]: x["status"] for x in pipeline.view("thu")["scenes"]}["B"] == "failed", "lỗi thường không được tự chạy lại")
finish(last("C"), "error", "agent lỗi")
ok(P()["status"] == "failed" and "A:" in P()["steps"]["scenes"]["error"], "hết agent chạy phải báo scenes lỗi")
orphan.unlink()
pipeline.retry("thu")
st = {x["name"]: x["status"] for x in pipeline.view("thu")["scenes"]}
ok(st == {"A": "running", "B": "running", "C": "pending"}, f"retry sau lỗi proxy sai: {st}")

ja, jb = last("A"), last("B")
for x in ("s01", "s02"):
    (d / "shots" / f"{x}.py").write_text("#\n", encoding="utf-8")
finish(ja)
st = {x["name"]: x["status"] for x in pipeline.view("thu")["scenes"]}
ok(st == {"A": "ok", "B": "running", "C": "running"}, f"A xong không chạy C: {st}")
jc = last("C")
finish(jb)  # B "xong" nhưng không ghi s03/s04 -> tự chạy lại (tối đa SCENE_RELAUNCH lần) rồi mới failed
sb = {x["name"]: x for x in pipeline.view("thu")["scenes"]}["B"]
ok(sb["status"] == "running" and RUNNING[-1].params["name"] == "B" and "s03, s04" in sb["note"] and not sb["error"],
   f"agent thiếu shot phải được tự chạy lại: {sb}")
for i in range(pipeline.SCENE_RELAUNCH):
    finish(RUNNING[-1])
sb = {x["name"]: x for x in pipeline.view("thu")["scenes"]}["B"]
ok(sb["status"] == "failed" and f"đã tự chạy lại {pipeline.SCENE_RELAUNCH} lần" in sb["error"],
   f"hết lượt tự chạy lại phải failed: {sb}")
ok(sum(j.params["name"] == "B" for j in RUNNING[RUNNING.index(jb):]) == 1 + pipeline.SCENE_RELAUNCH,
   "số lần chạy B sai")
ok(P()["status"] == "running", "còn C đang chạy mà đã dừng")
finish(jc, "error", "agent lỗi")
s = P()
ok(s["status"] == "failed" and "B:" in s["steps"]["scenes"]["error"] and "C:" in s["steps"]["scenes"]["error"],
   "scenes không báo lỗi")

# chạy lại: A giữ ok, B và C chạy lại
pipeline.retry("thu")
st = {x["name"]: x["status"] for x in pipeline.view("thu")["scenes"]}
ok(st == {"A": "ok", "B": "running", "C": "running"}, f"retry scenes sai: {st}")
# hủy
pipeline.cancel("thu")
for j in RUNNING[-2:]:
    finish(j, "cancelled")
s = P()
ok(s["status"] == "cancelled" and s["step"] == "scenes", "hủy scenes")
# runner khởi động lại giữa chừng: job agent mất -> failed
pipeline.retry("thu")
jobs.JOBS.pop(RUNNING[-1].id).status = "lost"
s = P()
ok(s["status"] == "running" or s["status"] == "failed", "reconcile scenes")
ok(any(x["error"] and "Mất job" in x["error"] for x in pipeline.view("thu")["scenes"]), "không phát hiện mất job agent")

# xong hết -> test -> sheet -> approve_shots
TESTS = []


def fake_test(project, only, res, on_end=None):
    j = fake_job(project, "test", None, on_end)
    j.params.update(shots=only, res=res)
    TESTS.append(j)
    return j


jobs.start_test = fake_test
pipeline.make_sheet = lambda p: {"path": "sheet.jpg", "mtime": 1, "count": 6}
for x in ("s03", "s04", "s05", "s06"):
    (d / "shots" / f"{x}.py").write_text("#\n", encoding="utf-8")
finish(RUNNING[-2])  # job còn lại kết thúc
s = P()
ok(s["status"] == "failed", "mất job phải làm scenes failed khi các agent khác xong")
n_launch = len(RUNNING)
pipeline.retry("thu")  # agent lỗi nhưng đủ file shot (vd. chạy tay ở tab Agent) -> coi như xong, không chạy đè
ok(len(RUNNING) == n_launch, "đủ file shot mà retry vẫn chạy lại agent")
ok(any("coi như xong" in (x["note"] or "") for x in pipeline.view("thu")["scenes"]), "thiếu ghi chú coi như xong")
for j in [j for j in RUNNING if j.status == "running"]:
    finish(j)
s = P()
ok(s["step"] == "test" and s["status"] == "running" and TESTS, f"scenes -> test: {s['step']} {s['status']}")
ok(TESTS[-1].params["shots"] == ["s01", "s02", "s03", "s04", "s05", "s06"] and TESTS[-1].params["res"] == 40,
   "test sai shot/độ phân giải")
TESTS[-1].failed = {"s04": "Traceback"}
finish(TESTS[-1])
s = P()
ok(s["step"] == "approve_shots" and s["status"] == "waiting" and s["sheet"]["count"] == 6, "test -> sheet -> duyệt hình")
ok("s04" in s["message"], "message không nêu shot lỗi")
raises(ProjectError, pipeline.retry, "thu")

# duyệt hình: còn shot chấm Lỗi -> chặn
studio.review("thu", "s04", False, "lỗi")
raises(ProjectError, pipeline.approve_shots, "thu")
studio.review("thu", "s04", True, "")
# ---------- GĐ6c: duyệt hình -> tự chạy full -> SOUND -> âm thanh -> phụ đề -> ghép -> soạn đăng ----------
FULLS, AUD, COMP = [], [], []


def fake_full(project, res, source, on_end=None):
    j = fake_job(project, "full", None, on_end)
    j.params.update(res=res, source=source)
    FULLS.append(j)
    return j


def fake_audio(project, step, after=None):
    j = fake_job(project, "audio", None, after)
    j.params.update(step=step)
    AUD.append(j)
    return j


def fake_compose(project, source, force, on_end=None):
    j = fake_job(project, "compose", None, on_end)
    j.params.update(source=source, force=force)
    COMP.append(j)
    return j


jobs.start_full, jobs.start_compose, audio.start = fake_full, fake_compose, fake_audio
audio._load = lambda p: {"lufs": {"mix": {"i": -19.0, "lra": 5.0, "tp": -1.5}}}

pipeline.approve_shots("thu")
s = P()
ok(s["steps"]["approve_shots"]["status"] == "ok" and s["step"] == "full" and s["status"] == "running",
   f"duyệt hình -> full running: {s['step']} {s['status']}")
ok(FULLS and FULLS[-1].params == {"res": 100, "source": "frames"}, "full sai res/source")
raises(ProjectError, pipeline.approve_shots, "thu")
raises(ProjectError, pipeline.skip, "thu")  # đang chạy thì không bỏ qua được

# hủy full rồi sửa shot -> mất duyệt hình
pipeline.cancel("thu")
finish(FULLS[-1], "cancelled")
ok(P()["status"] == "cancelled", "hủy full")
raises(ProjectError, pipeline.skip, "thu")  # full là bước bắt buộc
time.sleep(0.02)
(d / "shots" / "s03.py").write_text("# sửa\n", encoding="utf-8")
s = P()
ok(s["step"] == "approve_shots" and s["status"] == "waiting", "sửa shot sau duyệt không mất duyệt hình")
ok(s["steps"]["full"]["status"] == "pending", "full chưa reset")
pipeline.approve_shots("thu")
ok(P()["status"] == "running" and len(FULLS) == 2, "duyệt lại -> full chạy lại")

# tạm dừng: full chạy xong rồi dừng trước SOUND
n_agents = len(LAUNCHED)
pipeline.pause("thu")
ok(P().get("pause") is True, "pause chưa ghi")
pipeline.resume("thu")  # bỏ yêu cầu tạm dừng
ok("pause" not in P(), "resume không bỏ yêu cầu tạm dừng")
pipeline.pause("thu")
(d / "voice.m4a").write_bytes(b"m4a")
finish(FULLS[-1])
s = P()
ok(s["step"] == "sound" and s["status"] == "paused" and s["steps"]["full"]["status"] == "ok", f"pause sau full: {s}")
ok(len([j for j in LAUNCHED[n_agents:] if j.kind == "agent"]) == 0, "đã tạm dừng mà vẫn chạy agent")
raises(ProjectError, pipeline.pause, "thu")
pipeline.resume("thu")
s = P()
ok(s["step"] == "sound" and s["status"] == "running" and LAUNCHED[-1].params["name"] == "SOUND", "resume -> SOUND")
ok(LAUNCHED[-1].params["effort"] == "medium", "SOUND phải chạy effort medium")
brief = (d / "agents" / "brief_SOUND.md").read_text(encoding="utf-8")
ok("$" not in brief and f"{pipeline.duration(d):g} s" in brief, "brief SOUND chưa thay biến")
ok(agents.brief_files(brief.splitlines()[0]) == ["audio/make_audio.py", "make_captions.py"], "file SOUND sai")
ok(pipeline.direction_problems("thu")[0] == [], f"brief SOUND bị coi là agent cảnh: {pipeline.direction_problems('thu')}")

# SOUND xong nhưng không ghi gì -> failed; chạy lại, ghi đủ -> audio
finish(LAUNCHED[-1])
s = P()
err = s["steps"]["sound"]["error"] or ""
ok(s["status"] == "failed" and "make_audio.py" in err and "KEY" in err, f"SOUND thiếu file không lỗi: {err}")

# chạy lại khi project khác chiếm hết chỗ agent: bước chờ (không lỗi), tự chạy khi có chỗ
def full_agent(project, name, tries, after=None, effort=None):
    raise jobs.Full("Đã có 6 agent đang chạy (tối đa 6)")


agents.start_agent = full_agent
n_launch = len(LAUNCHED)
pipeline.retry("thu")
s = pipeline.view("thu")["pipeline"]
ok(s["step"] == "sound" and s["status"] == "running" and s["steps"]["sound"].get("wait")
   and "chờ chỗ trống" in s["message"] and len(LAUNCHED) == n_launch, f"đủ agent phải chờ, không lỗi: {s}")
t = pipeline._TIMERS.get("thu")
ok(t is not None and t.is_alive(), "chờ chỗ mà không hẹn thử lại")
t.cancel()
pipeline._tick("thu")  # vẫn đủ chỗ -> vẫn chờ
ok(P()["steps"]["sound"].get("wait") and P()["status"] == "running", "tick khi vẫn đủ agent phải tiếp tục chờ")
pipeline._TIMERS["thu"].cancel()
agents.start_agent = fake_agent
pipeline._tick("thu")
s = P()
ok(s["status"] == "running" and not s["steps"]["sound"].get("wait") and len(LAUNCHED) == n_launch + 1
   and LAUNCHED[-1].params["name"] == "SOUND" and s["steps"]["sound"]["job"] == LAUNCHED[-1].id,
   f"có chỗ phải tự chạy SOUND: {s}")
finish(LAUNCHED[-1])  # vẫn chưa ghi file -> failed như trước
_bs = d / "agents" / "brief_SOUND.md"
ok("NEW ROUND" not in _bs.read_text(encoding="utf-8"), "lần đầu soạn tiếng: brief không có mục làm lại")
(d / "audio" / "make_audio.py").write_text("# cu\n", encoding="utf-8")  # render lại sau khi sửa shot: phải dặn agent khớp lại tiếng
os.utime(d / "audio" / "make_audio.py", (1, 1))
pipeline.retry("thu")
ok("THIS IS A NEW ROUND" in _bs.read_text(encoding="utf-8") and "NEW ROUND" in (d / "agents" / "progress_SOUND.md").read_text(encoding="utf-8"), "SOUND chạy lại phải biết là vòng mới")
(d / "audio" / "make_audio.py").write_text("# synth\n", encoding="utf-8")
cap = (d / "make_captions.py").read_text(encoding="utf-8")
ok("KEY = set()" in cap, "make_captions.py mẫu không có KEY = set()")
(d / "make_captions.py").write_text(cap.replace("KEY = set()", "KEY = {'kẹo'}"), encoding="utf-8")
finish(LAUNCHED[-1])
s = P()
ok(s["step"] == "audio" and s["status"] == "running" and AUD and AUD[-1].params["step"] == "make", f"SOUND -> audio make: {s}")
ok(s["steps"]["audio"]["job"] == AUD[-1].id, "job audio make chưa ghi")
finish(AUD[-1])
s = P()
ok(s["step"] == "audio" and s["status"] == "running" and AUD[-1].params["step"] == "mix", "make -> mix")
ok(s["steps"]["audio"]["job"] == AUD[-1].id and s["audio_sub"] == "mix", "job mix chưa ghi")

# mix kết thúc khi job còn "finishing": chuyển bước trong thread, reconcile không coi là mất job
mix = AUD[-1]
mix.finishing = True
finish(mix)
s = P()
ok(s["status"] == "running" and s["step"] == "audio", f"handoff bị coi là mất job: {s['status']} {s['message']}")
mix.finishing = False
for _ in range(100):
    if P()["step"] == "captions":
        break
    time.sleep(0.02)
s = P()
ok(s["step"] == "captions" and s["status"] == "running" and AUD[-1].params["step"] == "captions", "mix -> captions")
ok(s["steps"]["audio"]["status"] == "ok" and s["lufs"]["i"] == -19.0 and "LUFS" in s["warnings"][0],
   "LUFS lệch không cảnh báo")
ok(not pipeline._HANDOFF, "_HANDOFF còn job")

# phụ đề lỗi -> bỏ qua -> ghép
finish(AUD[-1], "error", "lỗi phụ đề")
s = P()
ok(s["status"] == "failed" and s["step"] == "captions", "captions lỗi")
pipeline.skip("thu")
s = P()
ok(s["steps"]["captions"]["status"] == "skipped" and s["step"] == "compose" and s["status"] == "running", "skip -> compose")
ok(COMP[-1].params == {"source": "frames", "force": False}, "compose sai tham số")
finish(COMP[-1])
s = P()
ok(s["step"] == "publish" and s["status"] == "running" and LAUNCHED[-1].params["name"] == "PUBLISHER", "compose -> publish")
brief = (d / "agents" / "brief_PUBLISHER.md").read_text(encoding="utf-8")
ok("$" not in brief, "brief PUBLISHER chưa thay biến")
ok(agents.brief_files(brief.splitlines()[0]) == ["publish_draft.json"], "file PUBLISHER sai")
finish(LAUNCHED[-1])  # không ghi publish_draft.json
ok(P()["status"] == "failed", "thiếu bản soạn đăng không lỗi")
pipeline.retry("thu")
(d / "publish_draft.json").write_text(json.dumps({
    "title": "Nếu mưa là kẹo thì sao? 🍬", "alts": ["A", "B", ""], "description": "Mô tả\n#shorts",
    "tags": ["#kẹo", "keo", "", "rain"], "extra": 1}, ensure_ascii=False), encoding="utf-8")
finish(LAUNCHED[-1])
s = P()
ok(s["status"] == "done" and s["steps"]["publish"]["status"] == "ok", f"publish -> done: {s['status']} {s['message']}")
ok("LUFS" in s["message"], "message xong không nhắc cảnh báo")
pd = publish.info("thu")
ok(pd["source"] == "studio" and pd["data"]["title"].startswith("Nếu mưa") and pd["data"]["heading"] == "Ý 2",
   f"publish.json sai: {pd['data']}")
ok(pd["data"]["tags"] == ["kẹo", "keo", "rain"] and pd["data"]["alts"] == ["A", "B"], f"tag/alt sai: {pd['data']}")
ok(not (d / "publish.md").exists(), "không được tự xuất publish.md")
raises(ProjectError, pipeline.retry, "thu")
raises(ProjectError, pipeline.resume, "thu")
raises(ProjectError, pipeline.skip, "thu")
ok(pipeline.parse_draft('{"title": "x"}', "h")["tags"] == [], "draft tối thiểu")
raises(ValueError, pipeline.parse_draft, '{"title": ""}', "h")
raises(ValueError, pipeline.parse_draft, '[1]', "h")

# bình luận ghim + playlist: draft -> studio -> publish.md -> đọc lại
dr = pipeline.parse_draft('{"title": "T", "pinned_comment": " Bạn đứng về phe ai? ", "playlist": "Nhà Tũn"}', "h")
ok(dr["pinned_comment"] == "Bạn đứng về phe ai?" and dr["playlist"] == "Nhà Tũn", f"draft ghim/playlist: {dr}")
ok(pipeline.parse_draft('{"title": "x"}', "h")["pinned_comment"] == "", "draft không ghim -> rỗng")
ok(len(pipeline.parse_draft('{"title": "x", "playlist": "%s"}' % ("p" * 300), "h")["playlist"]) == 100, "cắt playlist 100")
md = publish.render_md(dr | {"tags": ["a"], "description": "D"})
ok("## Bình luận ghim\nBạn đứng về phe ai?" in md and "## Playlist\nNhà Tũn" in md, f"render ghim/playlist: {md}")
back = publish.parse_md(md)
ok(back["pinned_comment"] == "Bạn đứng về phe ai?" and back["playlist"] == "Nhà Tũn" and back["tags"] == ["a"]
   and back["description"] == "D", f"parse lại: {back}")
plain = publish.render_md({"heading": "h", "title": "T", "alts": [], "description": "D", "tags": ["a"]})
ok("Bình luận ghim" not in plain and "Playlist" not in plain, "không có ghim/playlist thì không in mục")
pm = publish.parse_md(plain)
ok(pm["pinned_comment"] == "" and pm["playlist"] == "", "publish.md cũ -> ghim/playlist rỗng")
raises(ProjectError, publish.save, "thu", {**pd["data"], "pinned_comment": "x" * 501})
sv = publish.save("thu", {**pd["data"], "pinned_comment": "Hỏi?", "playlist": "Nhà Tũn"})
ok(sv["data"]["pinned_comment"] == "Hỏi?" and sv["data"]["playlist"] == "Nhà Tũn", f"lưu studio: {sv['data']}")
sv = publish.export_md("thu")
ok(sv["md"]["same"] and "## Playlist" in (d / "publish.md").read_text(encoding="utf-8"), "xuất publish.md có playlist")
(d / "publish.md").unlink()

# project kẹt "full paused" của GĐ6b: Tiếp tục chạy full
s = pipeline._load("thu")
s["step"], s["status"] = "full", "paused"
pipeline._reset_from(s, "full")
pipeline._save("thu", s)
pipeline.resume("thu")
ok(P()["step"] == "full" and P()["status"] == "running", "resume full paused cũ")
pipeline.cancel("thu")
finish(FULLS[-1], "cancelled")

# sửa kịch bản sau khi duyệt -> quay về cổng duyệt kịch bản
time.sleep(0.02)
(d / "script.txt").write_text(GOOD.replace("vui", "lạ"), encoding="utf-8")
s = P()
ok(s["step"] == "approve_script" and s["status"] == "waiting", "sửa sau duyệt không mất duyệt")
ok(s["steps"]["tts"]["status"] == "pending", "tts chưa reset")

# project đã có shot (project cũ) -> không cho bắt đầu quy trình
scaffold.create("cu")
(project_dir("cu") / "shots" / "s01.py").write_text("#\n", encoding="utf-8")
raises(ProjectError, pipeline.start, "cu", "suggest", "", "", 60)
agents.start_agent = real_fake

# chế độ idea, project khác
scaffold.create("thu2")
pipeline.start("thu2", "idea", "Nếu mưa là kẹo thì sao?", "vui", 45)
s = P("thu2")
ok(s["steps"]["ideas"]["status"] == "skipped" and s["step"] == "script", "idea mode bỏ qua ideas/pick")
ok("Nếu mưa là kẹo" in (project_dir("thu2") / "idea.md").read_text(encoding="utf-8"), "idea.md thu2")
ok(pipeline._file("thu2").is_file(), "pipeline.json chưa lưu")

# bật tự động khi đang chờ chọn ý tưởng mà user đã chọn sẵn một thẻ -> dùng đúng ý đó (và text đã sửa)
scaffold.create("thupick")
pipeline.start("thupick", "suggest", "", "", 60)
(project_dir("thupick") / "ideas.json").write_text(json.dumps(IDEAS, ensure_ascii=False), encoding="utf-8")
finish(LAUNCHED[-1])
ok(P("thupick")["step"] == "pick" and P("thupick")["status"] == "waiting", "thu4 phải chờ chọn ý tưởng")
pipeline.set_auto("thupick", True, 3, "Ý tưởng của tôi" + chr(10) + "đã sửa")
s = P("thupick")
ok(s["auto"] is True and s["picked"] == 3 and s["step"] == "script", f"bật auto phải dùng ý user chọn: {s.get('picked')}")
ok((project_dir("thupick") / "idea.md").read_text(encoding="utf-8").startswith("Ý tưởng của tôi"), "idea.md phải là text user sửa")
pipeline.set_auto("thupick", True, 0, "")  # đã qua cổng chọn -> pick bị bỏ qua, không chọn lại
ok(P("thupick")["picked"] == 3, "bật lại auto không được đổi ý đã chọn")

# chạy tự động: tự chọn ý tưởng 1, tự duyệt kịch bản, dừng khi kịch bản lỗi / có shot dựng lỗi
scaffold.create("thu3")
d3 = project_dir("thu3")
pipeline.start("thu3", "suggest", "", "", 60, auto=True)
ok(P("thu3")["auto"] is True, "start auto chưa lưu cờ auto")
(d3 / "ideas.json").write_text(json.dumps(IDEAS, ensure_ascii=False), encoding="utf-8")
finish(LAUNCHED[-1])
s = P("thu3")
ok(s["step"] == "script" and s["status"] == "running" and s["picked"] == 0, f"auto không tự chọn ý tưởng 1: {s['step']}")
(d3 / "script.txt").write_text("Ngắn quá.\n", encoding="utf-8")
(d3 / "vieneu" / "script.txt").write_text("Ngắn quá.\n", encoding="utf-8")
finish(LAUNCHED[-1])
s = P("thu3")
ok(s["step"] == "approve_script" and s["status"] == "waiting" and "Tự động dừng" in s["message"],
   "auto phải dừng khi kịch bản lỗi")
GOOD3 = ("Thế giới ở chiều không gian này, mèo xanh sống dưới đáy biển.\n"  # neu_thi_sao: mở bằng câu đặc trưng
         + "\n".join(f"Dòng {i} nói về chú mèo xanh đi tìm cá dưới đáy biển sâu." for i in range(19)) + "\n")
(d3 / "script.txt").write_text(GOOD3, encoding="utf-8")
(d3 / "vieneu" / "script.txt").write_text(GOOD3, encoding="utf-8")
pipeline.set_auto("thu3", False)
ok(P("thu3")["step"] == "approve_script" and P("thu3")["auto"] is False, "tắt auto không được đi tiếp")
pipeline.set_auto("thu3", True)
s = P("thu3")
ok(s["step"] == "tts" and s["status"] == "running", f"bật auto ở cổng duyệt kịch bản phải đi tiếp: {s['step']}")
s = pipeline._load("thu3")
pipeline._set(s, "approve_shots", "waiting")
s["test_failed"] = ["s02"]
pipeline._save("thu3", s)
pipeline._auto_gate("thu3", s)
s = P("thu3")
ok(s["step"] == "approve_shots" and s["status"] == "waiting" and "s02" in s["message"], "auto không dừng khi có shot lỗi")

# ---------- đa dạng hình thức, ý của bạn, giọng clone, kiểm trùng ----------
st = pipeline.read_story(d)
ok(st.get("form") == IDEAS[2]["form"] and st.get("ending") == IDEAS[2]["ending"],
   f"story.json chưa ghi hình thức ý tưởng chọn: {st}")
ok(st.get("voice") == "Trúc Ly", f"story.json chưa ghi giọng: {st}")
ok(st.get("setting") == IDEAS[2]["setting"], f"story.json chưa ghi bối cảnh: {st}")
ok(TTS_CALLS[0] == ("thu", "Trúc Ly", "trucly"), f"tts mặc định phải dùng giọng Trúc Ly: {TTS_CALLS[0]}")
ok(TTS_CALLS[-1][0] == "thu3" and TTS_CALLS[-1][2] == "trucly", f"tts thu3: {TTS_CALLS[-1]}")

bad = [dict(x) for x in IDEAS]
bad[4]["form"] = bad[2]["form"]
e = raises(ValueError, pipeline.parse_ideas, json.dumps(bad))
ok("khác nhau" in e, f"hình thức thử nghiệm trùng nhau phải bị từ chối: {e}")
bad = [dict(x) for x in IDEAS]
bad[3]["form"] = "so_sanh"
e = raises(ValueError, pipeline.parse_ideas, json.dumps(bad))
ok("neu_thi_sao" in e, f"phải đòi >= {pipeline.STRANGE_MIN} ý neu_thi_sao: {e}")
bad = [dict(x) for x in IDEAS]
bad[0], bad[2] = bad[2], bad[0]
e = raises(ValueError, pipeline.parse_ideas, json.dumps(bad))
ok("đầu tiên" in e, f"ý 1 phải là neu_thi_sao: {e}")
bad = [dict(x) for x in IDEAS]
bad[3]["ending"] = "dao_luat"
e = raises(ValueError, pipeline.parse_ideas, json.dumps(bad))
ok("vong_lap" in e, f"phải đòi >= {pipeline.LOOP_MIN} ý kết vòng lặp: {e}")
bad = [dict(x) for x in IDEAS]
bad[0].pop("form")
raises(ValueError, pipeline.parse_ideas, json.dumps(bad))
bad = [dict(x) for x in IDEAS]
bad[3]["ending"] = "twist"
raises(ValueError, pipeline.parse_ideas, json.dumps(bad))
ok([x["form"] for x in pipeline.parse_ideas(json.dumps(IDEAS))] == IDEA_FORMS, "parse_ideas mất form")
bad = [dict(x) for x in IDEAS]
for x in bad:
    x["ending"] = "ket_mo" if x is bad[0] else "vong_lap"
e = raises(ValueError, pipeline.parse_ideas, json.dumps(bad))
ok("kiểu kết" in e, f"parse_ideas phải đòi >= {pipeline.MIN_ENDINGS} kiểu kết: {e}")
e = raises(ValueError, pipeline.parse_ideas, json.dumps(IDEAS), ["thu_thach"])
ok("thu_thach" in e, f"parse_ideas phải đòi hình thức lâu chưa dùng: {e}")
ok(len(pipeline.parse_ideas(json.dumps(IDEAS), ["nhat_ky"])) == 5, "parse_ideas từ chối ý tưởng đủ hình thức bắt buộc")

# hình thức lâu chưa dùng: tính theo story.json các project khác, chưa dùng lần nào được ưu tiên
age = pipeline.form_ages("zz_khong_co")
used = {f for f, a in age.items() if a is not None}
ok(age and all(a is None or isinstance(a, int) for a in age.values()), f"form_ages sai: {age}")
req = REQUIRED_FORMS("zz_khong_co")
ok(len(req) == len(pipeline.ALWAYS_FORMS) + pipeline.STALE_FORMS and len(set(req)) == len(req), f"required_forms sai: {req}")
ok(req[:len(pipeline.ALWAYS_FORMS)] == list(pipeline.ALWAYS_FORMS) and "neu_thi_sao" in req,
   f"5 ý tưởng phải luôn có kiểu thế giới luật lạ: {req}")
_stale = req[len(pipeline.ALWAYS_FORMS):]
A = {f: 10 ** 9 if a is None else a for f, a in age.items()}
ok(min(A[f] for f in _stale) >= max(A[f] for f in pipeline.FORMS if f not in req),
   f"required_forms không lấy cái lâu nhất: {req} {age}")
ok(pipeline.SIGNATURE in pipeline.FORMS["neu_thi_sao"], "hình thức thế giới lạ phải mở bằng câu đặc trưng của kênh")
for _f in ("writer_ideas.md", "writer_script.md"):
    _t = (pipeline.TEMPLATES / _f).read_text(encoding="utf-8")
    ok(pipeline.SIGNATURE in _t and "retired" not in _t, f"{_f} phải giữ câu mở đặc trưng")
ok(REQUIRED_FORMS("zz_khong_co") == req, "required_forms phải cố định trong một project")

ok(pipeline.similarity(GOOD, GOOD) == 1.0 and pipeline.similarity(GOOD, GOOD3) == 0.0, "similarity sai")
ok(pipeline.auto_choice([{"warn": ["x"]}, {"warn": []}, {}]) == 1, "auto_choice không bỏ ý bị cảnh báo")
ok(pipeline.auto_choice([{"warn": ["x"]}, {"warn": ["y"]}]) == 0, "auto_choice khi tất cả bị cảnh báo")
w = pipeline.idea_warnings("da1", {"title": "x", "premise": "y", "pitch": GOOD3, "form": "so_sanh", "ending": "am_ap"})
ok(any("thu3" in x for x in w), f"idea_warnings không bắt ý giống kịch bản cũ: {w}")

scaffold.create("da1")
dd1 = project_dir("da1")
raises(ProjectError, pipeline.start, "da1", "suggest", "", "", 60, False, "", "Giọng lạ")
raises(ProjectError, pipeline.start, "da1", "suggest", "", "", 60, False, "x" * (pipeline.MAX_NOTE + 1))
(dd1 / "story.json").write_text('{"form": "so_sanh"}', encoding="utf-8")
pipeline.start("da1", "suggest", "", "", 60, note="Hồi nhỏ tôi sợ bóng tối lắm.", voice="Trúc Ly")
ok(not (dd1 / "story.json").exists(), "start phải xoá story.json cũ")
brief = (dd1 / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("Hồi nhỏ tôi sợ bóng tối lắm." in brief and "Creator's own angle" in brief, "brief ý tưởng thiếu ý của bạn")
ok("Recently used forms" in brief and "$" not in brief.replace("$ ", ""), "brief ý tưởng thiếu danh sách hình thức")
forms, _ = pipeline.recent_story("da1")
ok(len(forms) == pipeline.RECENT and all(f in pipeline.FORMS for f in forms), f"recent_story sai: {forms}")
_last = pipeline.last_setting("da1")  # video trước chọn ý 1 (nhà) -> ý 1 lần này phải đổi bối cảnh
ok(_last == IDEAS[0]["setting"] and f"must NOT use setting {_last}" in brief, f"brief phải cấm bối cảnh video trước: {_last}")
_ideas = [dict(x) for x in IDEAS]
_ideas[0]["setting"] = "thien_nhien"
(dd1 / "ideas.json").write_text(json.dumps(_ideas, ensure_ascii=False), encoding="utf-8")
finish(LAUNCHED[-1])
ok(P("da1")["steps"]["ideas"]["status"] == "ok" and all("warn" in x for x in P("da1")["ideas"]),
   f"ý tưởng chưa có cảnh báo trùng: {P('da1')['steps']['ideas']}")
pipeline.pick("da1", 4, "")
brief = (dd1 / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("Hồi nhỏ tôi sợ bóng tối lắm." in brief and IDEAS[4]["form"] in brief, "brief kịch bản thiếu ý / hình thức")
(dd1 / "script.txt").write_text(GOOD3, encoding="utf-8")
(dd1 / "vieneu" / "script.txt").write_text(GOOD3, encoding="utf-8")
finish(LAUNCHED[-1])
v = pipeline.view("da1")
ok(any("thu3" in x for x in v["script_warnings"]), f"không cảnh báo kịch bản chép: {v['script_warnings']}")
ok("thu3" in v["pipeline"]["message"], "thông báo cổng duyệt chưa nêu trùng")
pipeline.approve("da1")  # duyệt tay vẫn được
ok(TTS_CALLS[-1] == ("da1", "Trúc Ly", "trucly"), f"tts không dùng giọng đã chọn: {TTS_CALLS[-1]}")
pipeline.cancel("da1")
finish(LAUNCHED[-1], "cancelled")

# tự động: kịch bản quá giống -> tự viết lại DUP_REWRITES lần, vẫn giống -> vẫn chạy tiếp (không dừng), ghi cảnh báo
scaffold.create("da2")
dd2 = project_dir("da2")
pipeline.start("da2", "idea", "Chú mèo tìm cá.", "vui", 60, auto=True)
brief = (dd2 / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("story.json" in brief and "so_sanh" in brief, "brief idea mode phải cho WRITER chọn hình thức")
for i in range(pipeline.DUP_REWRITES + 1):
    (dd2 / "script.txt").write_text(GOOD3, encoding="utf-8")
    (dd2 / "vieneu" / "script.txt").write_text(GOOD3, encoding="utf-8")
    n_launch = len(LAUNCHED)
    finish(LAUNCHED[-1])
    s = P("da2")
    if i < pipeline.DUP_REWRITES:
        ok(s["step"] == "script" and s["status"] == "running" and len(LAUNCHED) == n_launch + 1,
           f"auto phải tự viết lại khi trùng: {s['step']} {s['status']}")
        brief = (dd2 / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
        ok("too close to earlier videos" in brief, "brief viết lại thiếu phản hồi trùng")
    else:
        ok(s["step"] != "approve_script" and s.get("auto_warnings") and "Tự động dừng" not in s.get("message", ""),
           f"auto hết lượt viết lại phải chạy tiếp và ghi cảnh báo: {s['step']} {s.get('message')}")
pipeline.cancel("da2")
finish(LAUNCHED[-1], "cancelled")

# ---------- thumbnail AI (thumbgen.py qua agy giả) ----------
import base64  # noqa: E402
import http.server  # noqa: E402
import io  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

from PIL import Image  # noqa: E402

# agy giả: ghi lại argv, vẽ ảnh vuông vào brain/<conv>/, in JSON như agy -p --output-format json
FAKE = TMP / "fake_agy.py"
AGY_LOG = TMP / "fake_agy_calls.jsonl"
os.environ["AGY_BRAIN"] = str(TMP / "brain")
FAKE.write_text(f'''import json, sys, os
from pathlib import Path
from PIL import Image
a = sys.argv[1:]
open({str(AGY_LOG)!r}, "a", encoding="utf-8").write(json.dumps({{"argv": a, "cwd": os.getcwd()}}) + "\\n")
conv = "c0ffee12-0000-4000-8000-000000000001"
d = Path(os.environ["AGY_BRAIN"]) / conv
d.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (640, 640), (200, 30, 30)).save(d / "thumb_1.jpg")
print("root agent idle; waiting for 1 background task(s) to finish")
print(json.dumps({{"conversation_id": conv, "status": "SUCCESS", "response": "x",
                  "structured_output": {{"image_path": str(d / "thumb_1.jpg"),
                                        "prompt": 'Prompt vẽ chi tiết, chữ "MƯA LÀ KẸO"'}}}}))
''', encoding="utf-8")
os.environ["AGY_BIN"] = str(FAKE)
scaffold.create("thu4")
d4 = project_dir("thu4")
raises(ProjectError, publish.start_thumb, "thu4", "vẽ đi")  # chưa có ảnh ref
(d4 / "thumb").mkdir(exist_ok=True)
Image.new("RGB", (54, 96), (0, 0, 200)).save(d4 / "thumb" / "ref_1.jpg")
raises(ProjectError, publish.start_thumb, "thu4", "   ")
Image.new("RGB", (90, 160), (0, 200, 0)).save(d4 / "thumb" / "thumbnail.png")
j = publish.start_thumb("thu4", 'Thumbnail chữ "MƯA LÀ KẸO"')
raises(Busy, publish.start_thumb, "thu4", "lần hai")
for _ in range(300):
    if j.status != "running" and not j.finishing:
        break
    time.sleep(0.1)
ok(j.status == "done", f"job thumb lỗi: {j.message} {j.log[-5:]}")
CALLS = [json.loads(line) for line in AGY_LOG.read_text(encoding="utf-8").splitlines()]
ok(len(CALLS) == 1, f"phải gọi agy đúng 1 lần: {len(CALLS)}")
argv = CALLS[0]["argv"]
task = argv[argv.index("-p") + 1]
ok("MƯA LÀ KẸO" in task and str(d4 / "thumb" / "ref_1.jpg") in task, "agy phải nhận prompt user + đường dẫn ảnh ref")
ok("--dangerously-skip-permissions" not in argv and "--sandbox" in argv and "--json-schema" in argv,
   f"cờ agy sai: {argv}")
ok(argv[argv.index("--add-dir") + 1] == str(d4 / "thumb"), "agy chỉ được thêm thư mục thumb/")
ok((state_dir("thu4") / publish.THUMB_GEN).with_suffix(".txt").read_text(encoding="utf-8").strip()
   == 'Prompt vẽ chi tiết, chữ "MƯA LÀ KẸO"', "chưa lưu prompt vẽ agy trả")
with Image.open(d4 / "thumb" / "thumbnail.png") as im:
    ok(im.size == (360, 640) and abs(im.getpixel((10, 10))[0] - 200) <= 6, f"thumbnail chưa cắt 9:16: {im.size}")
ok((state_dir("thu4") / "backup" / "thumb" / "thumbnail.png").is_file(), "chưa sao lưu thumbnail cũ")
# đường dẫn ảnh ngoài brain/<conv>/ không được nhận
import thumbgen  # noqa: E402
raises(RuntimeError, thumbgen.find_image, {"conversation_id": "zz", "structured_output":
                                            {"image_path": str(d4 / "thumb" / "ref_1.jpg")}}, 0)
raises(RuntimeError, thumbgen.find_image, {"conversation_id": "../x"}, 0)

# bộ chuyển tiếp đổi tên model: /m/<model>/... → proxy, chỉ đổi trường model, header đi thẳng
import modelfwd  # noqa: E402
import urllib.request as _ur  # noqa: E402
FWD = []


class FakeProxy(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FWD.append((self.path, body, self.headers.get("x-api-key")))
        err = {"broken": (400, "TOOL_USE_RESULT_MISMATCH: messages.0.content.1: unexpected tool_use_id"),
               "noauth": (503, "auth_unavailable: no auth available (providers=kiro)"),
               "bad": (400, "prompt is too long"), "busy": (503, "upstream busy")}.get(body.get("test_mode"))
        if err:
            out = json.dumps({"error": {"message": err[1]}}).encode()
            self.send_response(err[0])
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
            return
        out = b"data: hi\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(out)


psrv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeProxy)
threading.Thread(target=psrv.serve_forever, daemon=True).start()
modelfwd.PROXY_URL = f"http://127.0.0.1:{psrv.server_address[1]}"
fsrv = modelfwd.start(0)
fport = fsrv.server_address[1]
req = _ur.Request(f"http://127.0.0.1:{fport}/m/gemini-4-neon-xhigh/v1/messages?beta=true", method="POST",
                  data=json.dumps({"model": "claude-opus-5.5", "messages": []}).encode(),
                  headers={"x-api-key": "k-fwd", "Content-Type": "application/json"})
with _ur.urlopen(req, timeout=10) as r:
    ok(r.status == 200 and r.read() == b"data: hi\n\n", "chuyển tiếp phải trả nguyên thân (stream)")
ok(FWD and FWD[-1][0] == "/v1/messages?beta=true" and FWD[-1][1]["model"] == "gemini-4-neon-xhigh"
   and FWD[-1][2] == "k-fwd", f"chuyển tiếp sai: {FWD}")
for bad in ("/m/Bad Model/v1/messages", "/v1/messages", "/m/../v1/messages"):
    try:
        _ur.urlopen(_ur.Request(f"http://127.0.0.1:{fport}{bad.replace(' ', '%20')}", method="POST", data=b"{}"), timeout=10)
        ok(False, f"đường dẫn lạ phải bị từ chối: {bad}")
    except _ur.HTTPError as e:
        ok(e.code == 404, f"đường dẫn lạ phải 404: {bad} {e.code}")
ok(modelfwd.rewrite(b"not json", "x") == b"not json", "body không phải JSON phải giữ nguyên")
_rw = json.loads(modelfwd.rewrite(json.dumps({"model": "claude-opus-5.5", "system": [
    {"type": "text", "text": "x-anthropic-billing-header: cc_version=1;"},
    {"type": "text", "text": "You are a Claude agent, built on Anthropic's Claude Agent SDK.", "cache_control": {}},
    {"type": "text", "text": "Brief riêng của agent."}]}).encode(), "gemini-4-neon-xhigh"))
ok(_rw["model"] == "gemini-4-neon-xhigh" and [b["text"] for b in _rw["system"]] == ["Brief riêng của agent."],
   f"phải bỏ block billing + định danh SDK, giữ phần còn lại: {_rw}")
ok(json.loads(modelfwd.rewrite(b'{"model":"a","system":"You are a Claude agent, built on x"}', "b"))["system"]
   == "You are a Claude agent, built on x", "system dạng chuỗi phải giữ nguyên")
_rs = agents.runner_script()
ok('"$AGY" -p "$FALLBACK_SYSTEM' in _rs and "/m/$FALLBACK" not in _rs and "dangerously" not in _rs,
   "fallback phải chạy Gemini bằng agy (không qua CLIProxy /m/, không skip-permissions)")

_FAKE_CLAUDE = """#!/bin/bash
echo claude >> calls.log
echo '{"result":"API Error: 503 no auth","is_error":true}'
"""
_FAKE_AGY = {
    "ok": """echo 'status line'
echo '{"status":"SUCCESS","response":"done s01","num_turns":7}'
""",
    "fatal": """echo '{"status":"ERROR","error":"PERMISSION_DENIED 403"}'
echo 'AGY_ERROR: {"code":403, "retryable": false}' >&2
exit 3
""",
    "retry": """echo '{"status":"ERROR","error":"503 capacity"}'
"""}


def run_sh(agy_mode, tries=3, start_fb=False, limit=0):
    """run_agent.sh chạy thật bằng Git Bash: claude giả (Kiro báo API Error), agy giả ghi lại tham số."""
    w = TMP / f"rsh_{agy_mode}_{tries}_{int(start_fb)}_{limit}"
    (w / "agents").mkdir(parents=True)
    (w / "agents" / "run_agent.sh").write_text(agents.runner_script(), encoding="utf-8", newline="")
    (w / "bin").mkdir()
    (w / "bin" / "claude").write_text(_FAKE_CLAUDE, encoding="utf-8", newline="")
    (w / "bin" / "agy").write_text(
        "#!/bin/bash\nprintf 'agy' >> calls.log; for a in \"$@\"; do printf ' [%s]' \"$a\" >> calls.log; done\n"
        "echo >> calls.log\n" + _FAKE_AGY[agy_mode], encoding="utf-8", newline="")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AGENT_", "AGY_"))}
    env.update(AGY_BIN=str(w / "bin" / "agy"), AGENT_FWD_PORT="1", PATH=str(w / "bin") + os.pathsep + env["PATH"])
    if start_fb:
        env["AGENT_START_FALLBACK"] = "1"
    if limit:
        env["AGENT_KIRO_LIMIT"] = str(limit)
    r = __import__("subprocess").run([agents.GIT_BASH, "agents/run_agent.sh", "agents/brief_S.md", "S", str(tries)],
                                     cwd=w, env=env, capture_output=True, encoding="utf-8", timeout=120)
    log = (w / "calls.log").read_text(encoding="utf-8") if (w / "calls.log").exists() else ""
    return r, log, w


if Path(agents.GIT_BASH).exists():
    r, log, w = run_sh("ok")
    ok(r.returncode == 0 and r.stdout.splitlines() == ["try 1: api", "model: gemini-4-neon-xhigh", "try 2: ok"],
       f"Kiro lỗi thì lần 2 phải chạy agy và thành công: {r.returncode} {r.stdout} {r.stderr}")
    _calls = log.splitlines()
    ok(_calls[0] == "claude" and _calls[1].startswith("agy [-p] [You are an autonomous")
       and "[--model] [gemini-4-neon-xhigh]" in log and "[--mode] [accept-edits]" in log
       and "Read agents/brief_S.md" in log and "dangerously" not in log, f"lệnh agy sai: {log}")
    _allow = json.loads(re.search(r"\[--settings\] \[(.*?)\] \[--output-format", log).group(1))["permissions"]["allow"]
    ok("command(*)" in _allow and any(a.startswith("write_file(") for a in _allow)
       and not any(a.startswith(("write_file(*", "read_file(*")) for a in _allow),
       f"quyền agy: command(*) (agy 1.5 không khớp luật hẹp cho node <script>), file chỉ trong project: {_allow}")
    ok(any(a.startswith("read_file(") and a.endswith("/.agents/skills)") for a in _allow)
       and not any(a.startswith("write_file(") and "skills" in a for a in _allow),
       f"agy phải được đọc (không ghi) ~/.agents/skills: {_allow}")
    _res = json.loads((w / "agents" / "S.json").read_text(encoding="utf-8"))
    ok(_res["result"] == "done s01" and _res["is_error"] is False and _res["num_turns"] == 7 and _res["via"] == "agy",
       f"kết quả agy phải đổi về dạng của claude -p: {_res}")
    ok(agents._result(w / "agents", "S")["status"] == "ok", "agents._result phải đọc được kết quả agy")
    # Kiro chạy quá giờ: bị dừng, báo "kiro: slow", lần sau làm tiếp bằng agy
    _fc, _FAKE_CLAUDE = _FAKE_CLAUDE, "#!/bin/bash\necho claude >> calls.log\nsleep 30\n"
    _t0 = time.time()
    r, log, w = run_sh("ok", tries=2, limit=2)
    _FAKE_CLAUDE = _fc
    ok(r.returncode == 0 and r.stdout.splitlines() == ["kiro: slow", "try 1: noparse", "model: gemini-4-neon-xhigh", "try 2: ok"]
       and time.time() - _t0 < 25 and "You are resuming an interrupted task" in log, f"Kiro quá giờ phải chuyển sang agy: {r.stdout} {r.stderr}")
    _js = jobs.Job("0" * 10, "x", "agent", {"name": "S"}, total=2)
    for _l in ("kiro: slow", "try 1: noparse", "model: gemini-4-neon-xhigh"):
        agents._agent_line(_js, _l)
    ok("quá giờ" in _js.message and modelfwd.kiro_down(), f"quá giờ thì agent sau chạy thẳng agy: {_js.message}")
    modelfwd._SLOW_AT = 0.0
    # agy hết hạn mức: đọc đúng giờ có lại, agent sau chạy qua cliproxy
    ok(not modelfwd.note_agy("API Error: agy ERROR: 503 capacity") and not modelfwd.agy_out(), "lỗi khác không phải hết hạn mức")
    ok(modelfwd.note_agy("API Error: agy ERROR: Individual quota reached. Please upgrade. Resets in 1h55m8s.") and modelfwd.agy_out()
       and abs(modelfwd._AGY_BACK - time.time() - 6908) < 3, f"đọc sai giờ có lại hạn mức: {modelfwd._AGY_BACK - time.time()}")
    ok(modelfwd.note_agy("quota reached") and modelfwd._AGY_BACK > time.time() + 3000, "không ghi giờ thì nghỉ 1 tiếng")
    modelfwd._AGY_BACK = 0.0
    r, log, w = run_sh("fatal")
    ok(r.returncode == 1 and r.stdout.splitlines() == ["try 1: api", "model: gemini-4-neon-xhigh", "try 2: fatal"]
       and log.count("agy") == 1, f"agy báo không thử lại được thì phải dừng ngay: {r.stdout} {log}")
    _res = json.loads((w / "agents" / "S.json").read_text(encoding="utf-8"))
    ok(_res["is_error"] and "API Error" in _res["result"] and "403" in _res["result"]
       and agents._result(w / "agents", "S")["status"] == "error", f"lỗi agy phải hiện là lỗi: {_res}")
    ok("retryable" in (w / "agents" / "S.err").read_text(encoding="utf-8"), "stderr của agy phải vào S.err")
    r, log, w = run_sh("retry", tries=3, start_fb=True)
    ok(r.stdout.splitlines() == ["model: gemini-4-neon-xhigh", "try 1: api", "try 2: api", "try 3: api"]
       and "claude" not in log and log.count("agy [") == 3 and log.split("agy [-p]")[2].count("You are resuming") == 1,
       f"khởi động thẳng bằng dự phòng thì chỉ chạy agy, lần sau tiếp tục: {r.stdout} {log}")


# /k/<khoá>: Kiro đi qua bộ theo dõi lỗi, body giữ nguyên; hỏng hội thoại / hết tài khoản thì trả 400 ngay
def kpost(key, mode=None):
    body = {"model": "claude-opus-5.5", "messages": [], **({"test_mode": mode} if mode else {})}
    n0 = len(FWD)
    try:
        with _ur.urlopen(_ur.Request(f"http://127.0.0.1:{fport}/k/{key}/v1/messages?beta=true", method="POST",
                                     data=json.dumps(body).encode(), headers={"x-api-key": "k-fwd"}), timeout=10) as r:
            code, text = r.status, r.read().decode()
    except _ur.HTTPError as e:
        code, text = e.code, e.read().decode()
    return code, text, len(FWD) > n0


c, t, hit = kpost("A-1-1")
ok(c == 200 and hit and FWD[-1][1]["model"] == "claude-opus-5.5" and FWD[-1][0] == "/v1/messages?beta=true",
   f"/k/ phải chuyển nguyên request: {c} {FWD[-1]}")
c, t, hit = kpost("A-1-1", "bad")
ok(c == 400 and "prompt is too long" in t and not modelfwd.dead_reason("A-1-1"), f"400 khác phải trả nguyên: {c} {t}")
c, t, hit = kpost("A-1-1", "busy")
ok(c == 503 and "upstream busy" in t, f"503 thường phải trả nguyên để CLI tự thử lại: {c} {t}")
c, t, hit = kpost("A-1-1", "broken")
ok(c == 400 and "Ngừng dùng Kiro" in t and "invalid_request_error" in t, f"hỏng hội thoại phải trả 400 rõ ràng: {c} {t}")
c, t, hit = kpost("A-1-1")
ok(c == 400 and not hit, "khoá đã hỏng thì request sau trả 400 ngay, không gọi proxy")
c, t, hit = kpost("B-1-1")
ok(c == 200, "khoá khác không bị ảnh hưởng")
ok(not modelfwd.kiro_down(), "chưa có 503 hết tài khoản thì Kiro chưa bị coi là sập")
for i in range(modelfwd.NOAUTH_LIMIT - 1):
    c, t, hit = kpost("C-1-1", "noauth")
    ok(c == 503, f"503 hết tài khoản lẻ tẻ vẫn trả nguyên (lần {i + 1}): {c}")
c, t, hit = kpost("C-1-1")
c, t, hit = kpost("C-1-1", "noauth")
ok(c == 503, "200 xen giữa phải đếm lại số 503 liên tiếp")
for _ in range(modelfwd.NOAUTH_LIMIT - 1):
    c, t, hit = kpost("C-1-1", "noauth")
ok(c == 400 and "hết tài khoản Kiro" in t and modelfwd.kiro_down(), f"503 liên tiếp phải chuyển thành 400: {c} {t}")
for bad in ("/k/-x/v1/messages", "/k/a%2Fb/v1/messages", "/k/" + "a" * 81 + "/v1/messages"):
    try:
        _ur.urlopen(_ur.Request(f"http://127.0.0.1:{fport}{bad}", method="POST", data=b"{}"), timeout=10)
        ok(False, f"khoá lạ phải bị từ chối: {bad}")
    except _ur.HTTPError as e:
        ok(e.code == 404, f"khoá lạ phải 404: {bad} {e.code}")
_rs = agents.runner_script()
ok(agents.RUNNER_MARK in _rs and "/k/$NAME-$$-$i" in _rs and 'ON_FALLBACK" = 0 ] && [ "$FWD_UP" = 1' in _rs,
   "run_agent.sh phải cho lần chạy Kiro đi qua /k/ khi bộ chuyển tiếp đang chạy")
_ag_src = (Path(agents.__file__).parent / "agents.py").read_text(encoding="utf-8")
ok('modelfwd.kiro_down()' in _ag_src and '"AGENT_START_FALLBACK"' in _ag_src,
   "Kiro vừa sập thì agent mới phải khởi động thẳng bằng model dự phòng")
modelfwd._DOWN_AT = 0.0


# body Kiro quá lớn: thay ảnh cũ bằng dòng chữ (cũ nhất trước, giữ ảnh tin cuối), cặp tool_use/tool_result giữ nguyên
def _img(n):
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "A" * n}}


def _conv(turns):
    ms = [{"role": "user", "content": "xem ảnh"}]
    for k, n in enumerate(turns):
        ms.append({"role": "assistant", "content": [{"type": "tool_use", "id": f"t{k}", "name": "Read", "input": {}}]})
        ms.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{k}", "content": [_img(n)]}]})
    return {"model": "claude-opus-5.5", "messages": ms}


_small = json.dumps(_conv([100, 100])).encode()
ok(modelfwd.trim_images(_small, 10_000) is _small, "body nhỏ phải giữ nguyên từng byte")
ok(modelfwd.trim_images(b"x" * 20, 10) == b"x" * 20, "body không phải JSON phải giữ nguyên")
_tr = json.loads(modelfwd.trim_images(json.dumps(_conv([5000, 5000, 5000, 5000])).encode(), 12_000))
_kinds = [m["content"][0]["content"][0]["type"] for m in _tr["messages"][2::2]]
ok(_kinds == ["text", "text", "image", "image"], f"phải bỏ ảnh cũ nhất tới khi vừa ngưỡng: {_kinds}")
ok(len(json.dumps(_tr, ensure_ascii=False).encode()) <= 12_000, "sau khi bỏ ảnh body phải vừa ngưỡng")
ok([m["content"][0]["tool_use_id"] for m in _tr["messages"][2::2]] == ["t0", "t1", "t2", "t3"],
   "cặp tool_use/tool_result phải giữ nguyên")
_tr = json.loads(modelfwd.trim_images(json.dumps(_conv([5000, 5000])).encode(), 100))
ok(_tr["messages"][-1]["content"][0]["content"][0]["type"] == "image", "ảnh của tin cuối phải giữ lại")
_two = _conv([5000])
_two["messages"][-1]["content"].append({"type": "tool_result", "tool_use_id": "t9", "content": [_img(5000)]})
_tr = json.loads(modelfwd.trim_images(json.dumps(_two).encode(), 9_000))
_last = [b["content"][0] for b in _tr["messages"][-1]["content"]]
ok([x["type"] for x in _last] == ["text", "image"] and "riêng" in _last[0]["text"],
   f"tin cuối có 2 ảnh mà vẫn vượt ngưỡng: bỏ ảnh đầu, giữ ảnh cuối (Kiro TOOL_USE_RESULT_MISMATCH): {_last}")
_old = modelfwd.KIRO_MAX_BODY
modelfwd.KIRO_MAX_BODY = 8000
_n0 = len(FWD)
_big = _conv([3000, 3000, 3000])
with _ur.urlopen(_ur.Request(f"http://127.0.0.1:{fport}/k/D-1-1/v1/messages", method="POST",
                             data=json.dumps(_big).encode(), headers={"x-api-key": "k-fwd"}), timeout=10) as r:
    ok(r.status == 200, "request Kiro đã bỏ ảnh vẫn phải chuyển tiếp")
_sent = FWD[-1][1] if len(FWD) > _n0 else {}
ok(_sent and _sent["messages"][2]["content"][0]["content"][0]["type"] == "text"
   and _sent["messages"][-1]["content"][0]["content"][0]["type"] == "image", "/k/ phải bỏ ảnh cũ khi body quá lớn")
with _ur.urlopen(_ur.Request(f"http://127.0.0.1:{fport}/m/gemini-4-neon-xhigh/v1/messages", method="POST",
                             data=json.dumps(_big).encode(), headers={"x-api-key": "k-fwd"}), timeout=10) as r:
    ok(FWD[-1][1]["messages"][2]["content"][0]["content"][0]["type"] == "image", "/m/ (gemini) không bỏ ảnh")
modelfwd.KIRO_MAX_BODY = _old
fsrv.shutdown()
psrv.shutdown()

# nhạc nền: chuẩn hoá theo LUFS của bgm.wav trước khi mix
ok(audio.music_gain(audio.BGM_REF) == audio.MUSIC_DB, "bgm đúng mức chuẩn thì chỉ áp MUSIC_DB")
ok(audio.music_gain(-20.0) == round(audio.MUSIC_DB + 2.3, 1), "bgm nhỏ hơn chuẩn 2.3 dB phải được bù 2.3 dB")
ok(audio.music_gain(-60.0) == audio.MUSIC_DB + audio.BGM_MAX_GAIN, "bù tối đa BGM_MAX_GAIN")
ok(audio.music_gain(None) == audio.MUSIC_DB, "không đo được bgm thì giữ MUSIC_DB")
_fc = audio._mix_cmd(10.0, Path("x.m4a"), -5.7)
ok("[1]volume=-5.7dB[m]" in _fc[_fc.index("-filter_complex") + 1], "mix phải dùng mức nhạc đã tính")

# render full chia khung: chunk_render.py chèn frame_start/step, chỉ phần 0 ghi scene2.blend
import subprocess as _sp  # noqa: E402
import time as _time  # noqa: E402
_cb = TMP / "chunk" / "build2.py"
_cb.parent.mkdir()
_cb.write_text(
    "import os, types\nHERE = os.path.dirname(os.path.abspath(__file__))\n"
    "_s = types.SimpleNamespace(frame_start=1, frame_step=1)\n"
    "_r = lambda animation: print('RENDER', _s.frame_start, _s.frame_step)\n"
    "bpy = types.SimpleNamespace(context=types.SimpleNamespace(scene=_s), ops=types.SimpleNamespace("
    "wm=types.SimpleNamespace(save_as_mainfile=lambda filepath: print('SAVE', os.path.basename(filepath))),"
    " render=types.SimpleNamespace(render=_r)))\n"
    "bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'scene2.blend'))\n"
    "if True:\n    bpy.ops.render.render(animation=True)\n", encoding="utf-8")
ok(jobs.chunkable(_cb.parent), "build2.py đúng mẫu phải chia khung được")
for _k, _want in ((0, "SAVE scene2.blend\nRENDER 1 3"), (2, "RENDER 3 3")):
    _o = _sp.run([sys.executable, str(jobs.CHUNK_SCRIPT)], capture_output=True, text=True,
                 env={**os.environ, "ROBO_BUILD2": str(_cb), "ROBO_CHUNK": f"{_k}/3"})
    ok(_o.returncode == 0 and _o.stdout.strip() == _want, f"chunk {_k}/3: {_o.stdout!r} {_o.stderr[-300:]!r}")
_cb.write_text("bpy.ops.render.render(animation=True)\n", encoding="utf-8")
ok(not jobs.chunkable(_cb.parent), "build2.py khác mẫu (không ghi scene2.blend) -> render 1 tiến trình")

# nhiều tiến trình trong một job: đếm khung từ mọi tiến trình, on_end gọi đúng một lần
_ends = []


def _saved(frames, rc=0, sleep=0.0):
    code = "".join(f"print(\"Saved: 'o/{f:04d}.png'\", flush=True)\n" for f in frames)
    return [sys.executable, "-c", f"import time\n{code}time.sleep({sleep})\nraise SystemExit({rc})"], None


def _wait(j):
    for _ in range(300):
        if j.ended and not j.finishing:
            return
        _time.sleep(0.05)
    raise AssertionError("job nhiều tiến trình không kết thúc")


_j = Job("chunkok001", "mau", "full", {}, total=6)
_j.on_end = _ends.append
jobs._start_many(_j, [_saved([1, 4]), _saved([2, 5]), _saved([3, 6])], TMP, jobs._chunk_line)
_wait(_j)
ok(_j.status == "done" and _j.done == 6 and _j.progress == 1.0, f"3 phần xong: {_j.status} {_j.done}")
ok(_ends == [_j], "on_end chỉ gọi một lần, khi mọi phần đã xong")
ok(any(l.startswith("[2] Saved") for l in _j.log), "log phần phụ có tiền tố [k]")
_j = Job("chunkerr01", "mau", "full", {}, total=6)
_t0 = _time.time()
jobs._start_many(_j, [_saved([1]), _saved([2], rc=3), _saved([3], sleep=60)], TMP, jobs._chunk_line)
_wait(_j)
ok(_j.status == "error" and _j.returncode == 3 and _time.time() - _t0 < 30,
   f"một phần lỗi -> dừng phần còn lại, job lỗi: {_j.status} {_j.returncode}")
_j = Job("chunkcan01", "mau", "full", {}, total=6)
jobs._start_many(_j, [_saved([1], sleep=60), _saved([2], sleep=60)], TMP, jobs._chunk_line)
_time.sleep(0.5)
jobs.cancel(_j.id)
_wait(_j)
ok(_j.status == "cancelled" and all(p.poll() is not None for p in _j.procs), "hủy phải dừng mọi phần")
ok(not (jobs.TMP_ROOT / _j.id).exists(), "hủy job cũng xoá thư mục tạm của job")

# TEMP của tiến trình con trỏ vào <ROBO_ROOT>/.tmp/<job id> (không ở ổ C) và bị xoá khi job xong
ok(jobs.TMP_ROOT == (TMP / "videos" / ".tmp").resolve(), f"TMP_ROOT nằm trong ROBO_ROOT: {jobs.TMP_ROOT}")
_stale = jobs.TMP_ROOT / "jobcu00001"
_stale.mkdir(parents=True, exist_ok=True)
(_stale / "x.bin").write_bytes(b"0")
os.utime(_stale, (_time.time() - 2 * jobs.TMP_STALE_SEC,) * 2)
_fresh = jobs.TMP_ROOT / "jobmoi0001"
_fresh.mkdir(exist_ok=True)
_code = ("import os,tempfile,pathlib;t=tempfile.gettempdir();pathlib.Path(t,'rac.bin').write_bytes(b'1');"
         "print('TMPS', os.environ['TEMP'], os.environ['TMP'], os.environ['TMPDIR'], t, flush=True)")
_j = Job("tmpjob0001", "mau", "compose", {})
jobs._start(_j, [sys.executable, "-c", _code], TMP, lambda j, l: None)
_wait(_j)
_line = next((l for l in _j.log if l.startswith("TMPS ")), "")
_want = str(jobs.TMP_ROOT / "tmpjob0001")
ok(_line.split()[1:] == [_want] * 4, f"TEMP/TMP/TMPDIR/tempfile của tiến trình con = thư mục của job: {_line}")
ok(not Path(_want).exists(), "job xong thì thư mục tạm của job bị xoá")
ok(not _stale.exists() and _fresh.exists(), "thư mục tạm mồ côi quá cũ bị dọn, thư mục mới thì giữ")

# ---------- công thức Shorts: độ dài, đuôi video ----------
import tts_worker  # noqa: E402
ok(tts_worker.video_dur(74.24, [[0.15, 3.0], [69.636, 73.057]]) == 73.6, "DUR phải cắt đuôi lặng sau câu cuối")
ok(tts_worker.video_dur(34.2, []) == 35.0, "không có starts thì DUR = giọng làm tròn lên")
ok(tts_worker.video_dur(10.0, [[0.1, 9.9]]) == 10.0, "DUR không dài hơn giọng")
raises(ProjectError, pipeline.start, "zz_dai", "suggest", "", "", 301)
raises(ProjectError, pipeline.start, "zz_dai", "suggest", "", "", 10)
ok(scripttext.SEC_MIN <= 40 and scripttext.SEC_MAX >= 180, "độ dài phải cho nhập tự do, không chặn ở 60 s")
_long = " ".join(["chữ"] * 400) + ".\n"  # ~89 s
ok(not any("Độ dài" in e for e in scripttext.check(_long, _long, 90)), "kịch bản 90 s phải qua khi mục tiêu 90 s")
ok(any("Độ dài" in e for e in scripttext.check(_long, _long, 40)), "kịch bản 89 s phải bị bắt khi mục tiêu 40 s")
ok(not any("Độ dài" in e for e in scripttext.check(_long, _long)), "tts_worker (không mục tiêu) không được chặn 89 s")
tpl = (pipeline.TEMPLATES / "writer_script.md").read_text(encoding="utf-8")
ok("$lines" in tpl and "LOOP" in tpl and "HOOK" in tpl, "brief kịch bản thiếu luật hook/vòng lặp")
ok("thiếu nhi" in (pipeline.TEMPLATES / "publisher.md").read_text(encoding="utf-8"), "brief PUBLISHER thiếu luật không gắn tag trẻ em")

# ---------- chống nội dung lặp khuôn: bối cảnh, câu kết, tiêu đề ----------
bad = [dict(x) for x in IDEAS]
bad[1]["setting"] = bad[0]["setting"]
e = raises(ValueError, pipeline.parse_ideas, json.dumps(bad))
ok("bối cảnh" in e, f"các ý neu_thi_sao cùng bối cảnh phải bị từ chối: {e}")
bad = [dict(x) for x in IDEAS]
bad[2].pop("setting")
e = raises(ValueError, pipeline.parse_ideas, json.dumps(bad))
ok("setting" in e, f"thiếu setting phải bị từ chối: {e}")
e = raises(ValueError, pipeline.parse_ideas, json.dumps(IDEAS), (), IDEAS[0]["setting"])
ok("gần nhất" in e, f"ý 1 trùng bối cảnh video gần nhất phải bị từ chối: {e}")
ok(len(pipeline.parse_ideas(json.dumps(IDEAS), (), "xom")) == 5, "parse_ideas từ chối khi bối cảnh không trùng")
_dz = pipeline.ROBO_ROOT / "zz_moi"
_dz.mkdir(exist_ok=True)
(_dz / "build2.py").write_text("DUR = 40\n", encoding="utf-8")
(_dz / "story.json").write_text('{"form": "neu_thi_sao", "ending": "vong_lap", "setting": "truong"}', encoding="utf-8")
(_dz / "script.txt").write_text("Câu một.\nVà thế là mọi thứ lại bắt đầu.\n", encoding="utf-8")
(_dz / "publish_draft.json").write_text('{"title": "Thị trấn nơi mưa rơi lên trời"}', encoding="utf-8")
import os as _os
_os.utime(_dz / "story.json", (9e9, 9e9))  # mới nhất
ok(pipeline.last_setting("zz_khac") == "truong", f"last_setting sai: {pipeline.last_setting('zz_khac')}")
ok("truong" in pipeline.recent_settings("zz_khac"), "recent_settings thiếu bối cảnh video gần nhất")
ok(pipeline.recent_endlines("zz_khac")[0] == "Và thế là mọi thứ lại bắt đầu.", "recent_endlines sai")
ok("Thị trấn nơi mưa rơi lên trời" in pipeline.recent_titles("zz_khac"), "recent_titles thiếu tiêu đề cũ")
ok(pipeline.recent_openlines("zz_khac")[0] == "Câu một.", "recent_openlines sai")
_S = "Thế giới ở chiều không gian này, "
ok(pipeline.opening_clash(_S + "mưa rơi lên trời.", [_S + "mèo đi học."], "neu_thi_sao") == "",
   "câu đặc trưng giống nhau không được tính là lặp")
ok(pipeline.opening_clash(_S + "bài kiểm tra chấm bằng cân.", [_S + "bài kiểm tra chấm bằng mũi."]),
   "trùng 3 từ đầu sau câu đặc trưng phải bị bắt")
ok(pipeline.opening_clash("Mưa rơi lên trời.", [], "neu_thi_sao"), "thế giới lạ thiếu câu đặc trưng phải bị bắt")
ok(pipeline.opening_clash("Ở xóm này, ai nói dối thì mũi phát sáng.", ["Ở xóm này, mèo đi học."]), "trùng 3 từ đầu phải bị bắt")
ok(pipeline.opening_clash("Mỗi sáng thứ hai, cầu thang tự đổi chiều.", ["Ở xóm này, mèo đi học."]) == "", "câu mở mới bị bắt nhầm")
(_dz / "script.txt").write_text("Mây bằng bông.\nHết.\n", encoding="utf-8")  # zz_moi là neu_thi_sao
ok(any("câu đặc trưng" in w for w in pipeline.script_warnings("zz_moi")), "script_warnings phải bắt thiếu câu đặc trưng")
(_dz / "script.txt").write_text("Câu một.\nVà thế là mọi thứ lại bắt đầu.\n", encoding="utf-8")
ok("Recently used settings" in pipeline._forms_block("zz_khac") and "truong" in pipeline._forms_block("zz_khac"),
   "brief ý tưởng phải liệt kê bối cảnh vừa dùng")
ok(any("bối cảnh" in w for w in pipeline.idea_warnings("zz_khac", dict(IDEAS[0], setting="truong"))),
   "chọn ý cùng bối cảnh video gần nhất phải có cảnh báo")
for _f, _k in (("writer_ideas.md", "$avoid_setting"), ("writer_script.md", "$endlines"), ("writer_script.md", "$openlines"), ("publisher.md", "$previous_titles")):
    ok(_k in (pipeline.TEMPLATES / _f).read_text(encoding="utf-8"), f"{_f} thiếu {_k}")
ok("60 s" not in (pipeline.TEMPLATES / "writer_script.md").read_text(encoding="utf-8"), "brief kịch bản còn chặn 60 s")

# ---------- chế vibe: nguồn cảm hứng không bao giờ được nêu tên ----------
ok(pipeline._fold("Đường Tăng-Ơi!") == "duong tang oi", f"_fold sai: {pipeline._fold('Đường Tăng-Ơi!')}")
ok(pipeline.vibe_leaks("Hôm nay MÌNH chơi minecraft nhé", ["Minecraft"]) == ["Minecraft"], "leak không phân biệt hoa thường")
ok(pipeline.vibe_leaks("Ông sáu nói", ["Ông Sáu"]) == ["Ông Sáu"], "leak phải bỏ qua dấu")
ok(pipeline.vibe_leaks("minecrafty là gì", ["Minecraft"]) == [], "leak phải so nguyên từ")
ok(pipeline.parse_avoid("A, Siêu Mario; Elsa\nSiêu Mario") == ["Siêu Mario", "Elsa"], f"parse_avoid sai: {pipeline.parse_avoid('A, Siêu Mario; Elsa')}")
ok(pipeline.VIBE_FORM not in REQUIRED_FORMS("zz_khong_co"), "che_vibe không được vào vòng xoay hình thức")
ok(f"- {pipeline.VIBE_FORM}:" not in pipeline._forms_block("zz_khong_co"), "brief thường không được liệt kê che_vibe")
VIBE_IDEAS = [dict(x, form=pipeline.VIBE_FORM) for x in IDEAS]
ok(len(pipeline.parse_ideas(json.dumps(VIBE_IDEAS), vibe=True)) == 5, "parse_ideas vibe từ chối 5 ý chế vibe hợp lệ")
e = raises(ValueError, pipeline.parse_ideas, json.dumps(IDEAS), (), "", True)
ok(pipeline.VIBE_FORM in e, f"vibe phải đòi cả 5 ý che_vibe: {e}")
e = raises(ValueError, pipeline.parse_ideas, json.dumps(VIBE_IDEAS))
ok("nguồn cảm hứng" in e, f"không có nguồn cảm hứng thì không được dùng che_vibe: {e}")
_bad = [dict(x, ending="hai_huoc") for x in VIBE_IDEAS]
raises(ValueError, pipeline.parse_ideas, json.dumps(_bad), (), "", True)
for _f, _k in (("director.md", "$vibe_block"), ("publisher.md", "$vibe_block"), ("publisher.md", "$feedback"),
               ("writer_ideas_vibe.md", "$vibe_block")):
    ok(_k in (pipeline.TEMPLATES / _f).read_text(encoding="utf-8"), f"{_f} thiếu {_k}")

scaffold.create("vb1")
dv = project_dir("vb1")
raises(ProjectError, pipeline.start, "vb1", "suggest", "", "", 40, False, "", pipeline.DEFAULT_VOICE, "",
       "x" * (pipeline.MAX_AVOID + 1))
pipeline.start("vb1", "suggest", "", "", 40, vibe='Cảnh "Trùm Rồng" gầm ba lần rồi mới đánh', avoid="Siêu Mario, Elsa")
brief = (dv / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("Vibe parody" in brief and "Trùm Rồng" in brief and pipeline.VIBE_FORM in brief and "$" not in brief.replace("$ ", ""),
   "brief ý tưởng chế vibe sai")
ok(agents.brief_files(brief.splitlines()[0]) == ["ideas.json", "story.json"], "WRITER chế vibe phải được sửa story.json")
ok(pipeline.avoid_terms("vb1") == ["Siêu Mario", "Elsa", "Trùm Rồng"], f"avoid_terms sai: {pipeline.avoid_terms('vb1')}")
_vi = [dict(x) for x in VIBE_IDEAS]
_vi[1]["title"] = "Elsa đi chợ"
(dv / "ideas.json").write_text(json.dumps(_vi, ensure_ascii=False), encoding="utf-8")
finish(LAUNCHED[-1])
s = P("vb1")
ok(s["steps"]["ideas"]["status"] == "ok", f"ý tưởng chế vibe không được nhận: {s['steps']['ideas']}")
ok(any("nguồn cảm hứng" in w for w in s["ideas"][1]["warn"]) and not any("nguồn" in w for w in s["ideas"][0]["warn"]),
   f"ý nhắc tên nguồn phải bị cảnh báo: {s['ideas'][1]['warn']}")
ok(pipeline.auto_choice(s["ideas"]) != 1, "auto không được chọn ý nhắc tên nguồn")
pipeline.pick("vb1", 0, "")
brief = (dv / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("Vibe parody" in brief and "NEVER name the source" in brief and "Elsa" in brief, "brief kịch bản thiếu luật chế vibe")
_st = json.loads((dv / "story.json").read_text(encoding="utf-8"))
ok(_st["form"] == pipeline.VIBE_FORM, f"story.json phải là che_vibe: {_st}")
_st["avoid"] = ["Mèo Xanh"]
_st["look"] = {"kẻ áo đen": "tóc bạc dài tới gót, áo choàng đen, kiếm dài gấp ba người", "x": "", "y": 5}
(dv / "story.json").write_text(json.dumps(_st, ensure_ascii=False), encoding="utf-8")
ok(pipeline.read_story(dv).get("look") == {"kẻ áo đen": _st["look"]["kẻ áo đen"]}, "look phải giữ vai hợp lệ")
_dn = pipeline._vibe_note("vb1", pipeline._load("vb1"), pipeline.DIRECTOR)
ok("caricature" in _dn and "kiếm dài gấp ba người" in _dn and "Never reproduce exact details" in _dn,
   f"DIRECTOR phải nhận nét tạo hình na ná: {_dn}")
ok("caricature" in pipeline._vibe_block(pipeline._load("vb1")), "brief kịch bản phải cho phép nhân vật na ná")
(dv / "script.txt").write_text(GOOD3, encoding="utf-8")
(dv / "vieneu" / "script.txt").write_text(GOOD3, encoding="utf-8")
finish(LAUNCHED[-1])
v = pipeline.view("vb1")
ok(any("nguồn cảm hứng" in w and "Mèo Xanh" in w for w in v["script_warnings"]),
   f"kịch bản nhắc tên nguồn phải bị cảnh báo: {v['script_warnings']}")
ok(any("chế vibe mở bằng" in w for w in v["script_warnings"]), f"chế vibe không được dùng câu đặc trưng: {v['script_warnings']}")
ok(pipeline.opening_clash("Ông bảo vệ cổng trường nói mãi một câu.", [], pipeline.VIBE_FORM) == "",
   "chế vibe mở bằng tình huống bị bắt nhầm")
# bước đăng: lọt tên -> PUBLISHER viết lại 1 lần, vẫn lọt -> xong kèm cảnh báo
s = pipeline._load("vb1")
s["step"], s["status"] = "publish", "running"
pipeline._launch("vb1", s, "publish")
brief = (dv / "agents" / "brief_PUBLISHER.md").read_text(encoding="utf-8")
ok("vibe parody" in brief and "Elsa" in brief and "$" not in brief, "brief PUBLISHER thiếu luật chế vibe")
_dr = {"title": "Trùm cuối ở chợ", "alts": [], "description": "Mô tả\n#shorts", "tags": ["siêu mario", "trùm cuối"]}
(dv / "publish_draft.json").write_text(json.dumps(_dr, ensure_ascii=False), encoding="utf-8")
n_launch = len(LAUNCHED)
finish(LAUNCHED[-1])
s = P("vb1")
ok(s["step"] == "publish" and s["status"] == "running" and len(LAUNCHED) == n_launch + 1,
   f"lọt tên ở bản soạn đăng phải tự viết lại: {s['step']} {s['status']}")
brief = (dv / "agents" / "brief_PUBLISHER.md").read_text(encoding="utf-8")
ok("Feedback on the previous draft" in brief and "Siêu Mario" in brief, "brief viết lại thiếu phản hồi lọt tên")
(dv / "publish_draft.json").write_text(json.dumps(_dr, ensure_ascii=False), encoding="utf-8")
finish(LAUNCHED[-1])
s = pipeline._load("vb1")
ok(s["steps"]["publish"]["status"] == "ok" and any("nguồn cảm hứng" in w for w in s.get("warnings", [])),
   f"hết lượt viết lại phải xong kèm cảnh báo: {s['steps']['publish']} {s.get('warnings')}")
# chế độ idea + vibe: story.json ghi sẵn che_vibe, WRITER chọn kiểu kết
scaffold.create("vb2")
pipeline.start("vb2", "idea", "Ông bảo vệ nói mãi một câu hướng dẫn.", "vui", 40, vibe="NPC lặp lời hướng dẫn")
ok(pipeline.read_story(project_dir("vb2")).get("form") == pipeline.VIBE_FORM, "idea mode vibe phải ghi form che_vibe")
brief = (project_dir("vb2") / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("(fixed; already in story.json)" in brief and "Vibe parody" in brief, "brief idea mode vibe sai")
pipeline.cancel("vb2")
finish(LAUNCHED[-1], "cancelled")
# dọn frames/ sau khi ghép: PNG -> frames_small/*.jpg, tab Đăng vẫn chọn được ảnh ref
import time as _time  # noqa: E402
import frames_gc  # noqa: E402
from PIL import Image as _Im  # noqa: E402
from projects import summary as _summary  # noqa: E402
_g = TMP / "videos" / "gc1"
(_g / "frames").mkdir(parents=True)
(_g / "build2.py").write_text("DUR = 0.1\n", encoding="utf-8")
for _k in (1, 2, 3):
    _Im.new("RGB", (1080, 1920), (_k * 40, 10, 10)).save(_g / "frames" / f"{_k:04d}.png")
ok(frames_gc.shrink("gc1").get("skipped") == "chưa có mp4", "không mp4 thì không dọn")
(_g / "gc1.mp4").write_bytes(b"x")
_old = _time.time() - 100
os.utime(_g / "gc1.mp4", (_old, _old))
ok("cũ hơn" in frames_gc.shrink("gc1").get("skipped", ""), "mp4 cũ hơn khung thì không dọn")
os.utime(_g / "gc1.mp4", None)
_r = frames_gc.shrink("gc1")
ok(_r.get("removed") == 3 and _r["freed"] > 0 and not (_g / "frames").exists(), f"dọn PNG sai: {_r}")
ok(sorted(p.name for p in (_g / "frames_small").iterdir()) == ["0001.jpg", "0002.jpg", "0003.jpg"], "thiếu ảnh nhỏ")
with _Im.open(_g / "frames_small" / "0002.jpg") as _im:
    ok(_im.size == (540, 960), f"cỡ ảnh nhỏ sai: {_im.size}")
_pi = publish.info("gc1")
ok(_pi["frames"] == 3 and _pi["frames_dir"] == "frames_small", f"publish.info sau dọn sai: {_pi['frames']}")
publish.make_refs("gc1", [1, 2, 3])
ok((_g / publish.REFS[0]).is_file(), "make_refs từ ảnh nhỏ không ra file")
raises(ProjectError, publish.make_refs, "gc1", [1, 2, 9])
ok(_summary(_g)["frames"] == 0 and _summary(_g)["frames_small"] == 3, "summary đếm ảnh nhỏ sai")
ok(frames_gc.shrink("gc1").get("skipped"), "dọn lần 2 phải bỏ qua")
os.environ["ROBO_KEEP_FRAMES"] = "1"
ok(not frames_gc.enabled(), "ROBO_KEEP_FRAMES=1 phải tắt dọn")
del os.environ["ROBO_KEEP_FRAMES"]
ok(frames_gc.enabled(), "mặc định phải bật dọn")

# ---------- series (bible Nhà Tũn) ----------
import copy as _copy  # noqa: E402
import series  # noqa: E402
_sl = series.list_series()
ok([x["name"] for x in _sl] == ["nha_tun"] and _sl[0]["episode"] == 1, f"seed series sai: {_sl}")
ok((TMP / "videos" / "refs" / "series" / "nha_tun.json").is_file(), "seed không chép vào ROBO_ROOT/refs/series")
_b = series.load("nha_tun")
ok(len(_b["cast"]) == 6 and all(c["char"].startswith("char(name, loc, rotz") for c in _b["cast"]), "cast seed sai")
ok("Tũn" in series.names(_b) and "nha" in series.place_keys(_b), "names/place_keys sai")
raises(ProjectError, series.load, "khong_co")
raises(ProjectError, series.load, "../x")
for _bad in ({**_b, "cast": []}, {**_b, "episode": 0}, {**_b, "title": ""},
             {**_b, "cast": [{**_b["cast"][0], "char": "import os"}]},
             {**_b, "cast": [_b["cast"][0], _b["cast"][0]]},
             {**_b, "cast": [{**_b["cast"][0], "char": "char(name, loc, rotz)\nimport os"}]},
             {**_b, "places": [{"key": "Bad Key", "name": "x", "desc": "y"}]}, [1]):
    raises(ProjectError, series.save, "nha_tun", _bad)
_b2 = _copy.deepcopy(_b); _b2["gags"].append("Gag mới"); _b2["name"] = "ten_khac"
ok(series.save("nha_tun", _b2)["name"] == "nha_tun", "save phải giữ tên theo file")
ok(series.load("nha_tun")["gags"][-1] == "Gag mới", "save không ghi")
series.bump("nha_tun", 1); series.bump("nha_tun", 1)
ok(series.load("nha_tun")["episode"] == 2, "bump phải đặt tập kế = done + 1 và không nhảy 2 lần")
series.bump("nha_tun", 1)
ok(series.load("nha_tun")["episode"] == 2, "bump tập cũ không được lùi số")
_w = series.block(_b, 3, "WRITER"); _d = series.block(_b, 3, "DIRECTOR"); _p = series.block(_b, 3, "PUBLISHER")
ok("episode 3" in _w and "Tũn" in _w and "nha:" in _w, "block WRITER thiếu cast/places")
ok(_b["cast"][0]["char"] in _d, "block DIRECTOR phải chép nguyên char()")
ok("| Nhà Tũn #3" in _p and "pinned_comment" in _p, "block PUBLISHER sai")
# tập series trong quy trình (bible đang ở tập kế #2)
scaffold.create("sr1")
_ds = project_dir("sr1")
raises(ProjectError, pipeline.start, "sr1", "suggest", "", "", 40, False, "", pipeline.DEFAULT_VOICE, "vibe x", "",
       "nha_tun")
raises(ProjectError, pipeline.start, "sr1", "suggest", "", "", 40, False, "", pipeline.DEFAULT_VOICE, "", "",
       "khong_co")
pipeline.start("sr1", "suggest", "", "", 40, series_name="nha_tun")
_ss = pipeline.read_story(_ds)
ok(_ss.get("series") == "nha_tun" and _ss.get("episode") == 2, f"story.json phải ghi series + tập: {_ss}")
ok(pipeline._load("sr1")["input"]["series"] == "nha_tun", "state phải nhớ series")
brief = (_ds / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("Nhà Tũn" in brief and "episode 2" in brief and "OVERRIDES" in brief and "Ông Bảy" in brief,
   "brief ý tưởng thiếu block series")
ok(pipeline._avoid_setting("sr1") == "", "tập series không xoay vòng bối cảnh")
ok(pipeline.idea_warnings("sr1", {"title": "x", "setting": pipeline.last_setting("sr1") or "nha"}) == []
   or not any("bối cảnh" in w for w in pipeline.idea_warnings("sr1", {"title": "x", "setting": "nha"})),
   "tập series không cảnh báo cùng bối cảnh")
ok(_b["cast"][0]["char"] in pipeline._series_block("sr1", pipeline.DIRECTOR), "DIRECTOR phải nhận char() của bible")
ok("| Nhà Tũn #2" in pipeline._series_block("sr1", pipeline.PUBLISHER), "PUBLISHER phải có số tập")
ok(pipeline.strip_names("Bố và Tũn đi chợ, Tũnn", ["Bố", "Tũn"]).split() == ["và", "đi", "chợ,", "Tũnn"],
   "strip_names phải bỏ đúng tên nguyên chữ")
# trùng tên nhân vật không tính là trùng nội dung
(_ds / "script.txt").write_text("Bố Mẹ Tũn Bi Ông Bảy Cô giáo " * 5 + "\n", encoding="utf-8")
scaffold.create("sr2")
ok(pipeline.next_episode("sr2", "nha_tun") == 3, "tập song song phải lấy số kế sau tập đang làm")
pipeline.start("sr2", "suggest", "", "", 40, series_name="nha_tun")
ok(pipeline.read_story(project_dir("sr2"))["episode"] == 3, "sr2 phải là tập 3")
ok(pipeline.similar_to("sr2", "Bố Mẹ Tũn Bi Ông Bảy Cô giáo " * 5, ("script.txt",), 0.2) == [],
   "chỉ trùng tên nhân vật không được coi là trùng")
# agent lỡ ghi đè story.json mất khoá series: vẫn nhận ra từ state
(_ds / "story.json").write_text(json.dumps({"form": "hanh_trinh", "ending": "am_ap"}), encoding="utf-8")
ok(pipeline.series_of("sr1") and pipeline.series_of("sr1")[1] == 2, "series_of phải lấy lại từ state")
pipeline._finish("sr1", pipeline._load("sr1"))
ok(series.load("nha_tun")["episode"] == 3, "xong bước đăng phải tăng bộ đếm bible")

# ---------- ghép tập (compilation) ----------
import subprocess as _sp  # noqa: E402
import compilation  # noqa: E402

ok(compilation.candidates("nha_tun") == [], "chưa có mp4 final thì không có tập để ghép")
raises(ProjectError, compilation.candidates, "khong_co")


def _clip(project, audio):
    out = project_dir(project) / f"{project}.mp4"
    cmd = [jobs.FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=180x320:r=30:d=1"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=f=440:d=1:sample_rate=44100"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p"] + (["-c:a", "aac", "-shortest"] if audio else []) + [str(out)]
    _sp.run(cmd, check=True, creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0))


_clip("sr1", True)
_clip("sr2", False)
_clip("mau", True)  # không thuộc series: không được liệt kê
(state_dir("sr1") / "publish.json").write_text(json.dumps({"title": "Bố đi chợ | Nhà Tũn #2"}), encoding="utf-8")
_cands = compilation.candidates("nha_tun")
ok([c["project"] for c in _cands] == ["sr1", "sr2"], f"candidates lọc sai: {_cands}")
ok(_cands[0]["title"] == "Bố đi chợ" and _cands[0]["episode"] == 2, f"tiêu đề tập phải bỏ đuôi series: {_cands[0]}")
_dur, _au = compilation.probe(project_dir("sr2") / "sr2.mp4")
ok(0.9 < _dur < 1.2 and not _au, f"probe sai: {_dur} {_au}")
ok(compilation.probe(project_dir("sr1") / "sr1.mp4")[1], "probe phải thấy audio")
raises(ProjectError, compilation.start, "nha_tun", ["sr1"])
raises(ProjectError, compilation.start, "nha_tun", ["sr1", "sr1"])
raises(ProjectError, compilation.start, "nha_tun", ["sr1", "mau"])
raises(ProjectError, compilation.start, "nha_tun", ["sr1", "../x"])
raises(ProjectError, compilation.start, "nha_tun", ["sr1", "sr2; del"])
raises(ProjectError, compilation.info, "../x")
raises(ProjectError, compilation.info, "sr1")
_eps = [{"path": "a.mp4", "card": "card_01.png", "has_audio": True, "duration": 3.0},
        {"path": "b.mp4", "card": "card_02.png", "has_audio": False, "duration": 4.0}]
_cmd = compilation.build_cmd(_eps, "out.mp4")
ok(_cmd[0] == jobs.FFMPEG and _cmd[-1] == "out.mp4" and _cmd.count("-i") == 4, "lệnh ghép phải có 2 thẻ + 2 video")
ok("concat=n=4:v=1:a=1" in _cmd[_cmd.index("-filter_complex") + 1] and "[3:a]" not in _cmd[_cmd.index("-filter_complex") + 1],
   "tập không audio phải dùng silence, không map [3:a]")
_chs = compilation.chapters([{"episode": 2, "title": "A", "duration": 30.0}, {"episode": 3, "title": "B", "duration": 61.5}])
ok([c["ts"] for c in _chs] == ["0:00", "0:32"] and _chs[1]["label"] == "Tập 3 — B", f"chương sai: {_chs}")
ok(compilation._ts(3725) == "1:02:05", "mốc giờ phải có giờ khi >= 1 h")
_r = compilation.start("nha_tun", ["sr2", "sr1"])
ok(_r["id"].startswith("comp_nha_tun_") and [e["project"] for e in _r["episodes"]] == ["sr1", "sr2"],
   f"bản ghép phải xếp theo số tập: {_r['episodes']}")
ok(_r["chapters"][0]["ts"] == "0:00" and "0:00 Tập 2 — Bố đi chợ" in _r["publish"]["description"],
   "mô tả phải có mốc chương")
raises(Busy, compilation.start, "nha_tun", ["sr1", "sr2"])
_jc = jobs.JOBS[_r["job"]]
for _ in range(1200):
    if _jc.ended and not _jc.finishing:
        break
    _time.sleep(0.05)
_info = compilation.info(_r["id"])
_out = Path(os.environ["ROBO_STATE_DIR"]) / _r["id"] / f"{_r['id']}.mp4"
ok(_info["status"] == "done" and _out.is_file(), f"ghép thật phải ra mp4: {_info['status']} {_jc.log[-5:]}")
_od, _oa = compilation.probe(_out)
ok(abs(_od - (2 * compilation.CARD_SEC + 2.0)) < 0.5 and _oa, f"độ dài bản ghép sai: {_od}")
_probe = _sp.run([jobs.FFMPEG, "-hide_banner", "-i", str(_out)], capture_output=True).stderr.decode("utf-8", "replace")
ok("1280x720" in _probe, "bản ghép phải 1280x720")
ok((_out.parent / "card_01.png").is_file(), "phải có thẻ tiêu đề")
ok([c["id"] for c in compilation.list_compiles()] == [_r["id"]], "list_compiles phải thấy bản ghép")

# ---------- tập dài (16:9, chương, n_shots) ----------
scaffold.create("lg1")
_lg = project_dir("lg1")
(_lg / "lib.py").write_text("def render_setup():\n    SC.render.resolution_x = 720; SC.render.resolution_y = 1280\n", encoding="utf-8")
(_lg / "make_captions.py").write_text("H = ['PlayResX: 540', 'PlayResY: 960']\nS = 'Style: Cap,Segoe UI Black,72,&H00'\n"
                                      "P = '\\\\pos(270,640)'\n", encoding="utf-8")
raises(ProjectError, pipeline.start, "lg1", "suggest", "", "", 60, False, "", pipeline.DEFAULT_VOICE, "", "", "", "long")
raises(ProjectError, pipeline.start, "lg1", "suggest", "", "", 240, False, "", pipeline.DEFAULT_VOICE, "", "", "", "dai")
ok("720" in (_lg / "lib.py").read_text(encoding="utf-8").split("resolution_x")[1][:8], "start lỗi không được sửa lib.py")
pipeline.start("lg1", "suggest", "", "", 240, False, "", pipeline.DEFAULT_VOICE, "", "", "", "long")
_lib = (_lg / "lib.py").read_text(encoding="utf-8")
ok("resolution_x = 1280; SC.render.resolution_y = 720" in _lib and "1280\n" not in _lib, f"lib.py chưa sang 16:9: {_lib}")
_cap = (_lg / "make_captions.py").read_text(encoding="utf-8")
ok("'PlayResX: 960', 'PlayResY: 540'" in _cap and "Cap,Segoe UI Black,48," in _cap and "pos(480,450)" in _cap,
   f"make_captions chưa sang 16:9: {_cap}")
ok(pipeline.make_wide("lg1") == [], "make_wide chạy lại phải không đổi gì")
ok(pipeline.is_long("lg1") and pipeline.read_story(_lg).get("length") == "long", "story.json phải ghi length=long")
ok(not pipeline.is_long("thu"), "project thường không phải tập dài")
ok(pipeline.n_shots("lg1", 240) == 69 and pipeline.n_shots("thu", 240) == 109 and pipeline.n_shots("thu", 5) == 4,
   "n_shots tập dài = dur/3.5, Short = dur/2.2")
_bw = (_lg / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("OVERRIDES — LONG EPISODE" in _bw and "3 acts" in _bw and "240 s" in _bw, "brief WRITER tập dài thiếu block")
ok("OVERRIDES" not in (project_dir("thu") / "agents" / "brief_WRITER.md").read_text(encoding="utf-8"),
   "Short không được có block tập dài")
ok("WIDE frame" in pipeline._long_block("lg1", pipeline.DIRECTOR), "block DIRECTOR tập dài")
_bp = pipeline._long_block("lg1", pipeline.PUBLISHER)
ok("no #shorts" in _bp and "0:00" in _bp and "words.json" in _bp, "block PUBLISHER tập dài phải có chương")
ok(pipeline._long_block("thu", pipeline.PUBLISHER) == "", "Short không có block PUBLISHER tập dài")
scaffold.create("lg2")  # lib.py mẫu không có dòng độ phân giải -> từ chối tập dài trước khi chạy agent
raises(ProjectError, pipeline.start, "lg2", "suggest", "", "", 240, False, "", pipeline.DEFAULT_VOICE, "", "", "", "long")
ok(series.hashtag({"title": "Chuyện nhà Bá Thước"}) == "#chuyennhabathuoc", "hashtag series bỏ dấu, viết liền")
# ---------- engine three.js ----------
import series as _series  # noqa: E402
import three_api  # noqa: E402
from projects import engine as _engine, shot_file as _shot_file, shots as _shots  # noqa: E402

scaffold.create("th1")
_d = project_dir("th1")
ok(_engine(_d) == "blender" and _shot_file(_d, "s01") == _d / "shots" / "s01.py", "mặc định engine blender")
raises(ProjectError, pipeline.start, "th1", "suggest", "", "", 40, False, "", pipeline.DEFAULT_VOICE, "", "", "", "short", "unity")
pipeline._write_story("th1", engine="three")
ok(_engine(_d) == "three" and pipeline.read_story(_d).get("engine") == "three", "story.json phải giữ engine three")
ok(_shot_file(_d, "s01") == _d / "three" / "s01.tsx", "shot three là three/sNN.tsx")
(_d / "three").mkdir(exist_ok=True)
for _x in ("s02", "s01"):
    (_d / "three" / f"{_x}.tsx").write_text("export default {}\n", encoding="utf-8")
(_d / "three" / "cast.tsx").write_text("export {}\n", encoding="utf-8")
ok(_shots(_d) == ["s01", "s02"], f"shots() của three chỉ lấy sNN.tsx: {_shots(_d)}")
ok(agents.brief_files("Task A — build shots s01 s02 (create ONLY these three/sNN.tsx files)") == ["three/s01.tsx", "three/s02.tsx"],
   "brief three phải ra three/sNN.tsx")
# kiểm brief agent cảnh theo engine
(_d / "shotlist.md").write_text("| 1 | a |\n| 2 | b |\n", encoding="utf-8")
for _b in _d.glob("agents/brief_*.md"):  # Windows: glob không phân biệt hoa thường
    _b.unlink()
(_d / "agents" / "brief_common.md").write_text("# common\n", encoding="utf-8")
(_d / "agents" / "brief_A.md").write_text("# Task A — build shots s01 s02 (create ONLY these three/sNN.tsx files)\n", encoding="utf-8")
_p, _plan = pipeline.direction_problems("th1")
ok(not _p and _plan == {"A": ["s01", "s02"]}, f"brief three hợp lệ: {_p} {_plan}")
(_d / "agents" / "brief_A.md").write_text("# Task A — build shots s01 s02 (create ONLY these shots/sNN.py files)\n", encoding="utf-8")
ok(any("không phải shot" in x for x in pipeline.direction_problems("th1")[0]), "project three không nhận shots/sNN.py")
(_d / "agents" / "brief_A.md").write_text("# Task A — build shots s01 s02 (create ONLY these three/sNN.tsx files)\n", encoding="utf-8")
(_d / "three" / "cast.tsx").unlink()
ok(any("cast.tsx" in x for x in pipeline.direction_problems("th1")[0]), "thiếu three/cast.tsx phải báo")
# DIRECTOR three: brief riêng, mẫu .tsx, API3D.md, không chép kit Blender
for _f, _t in (("script.txt", "Câu một.\n"), ("words.json", "[]"), ("vieneu/starts.json", "[[0, 1]]")):
    (_d / _f).parent.mkdir(parents=True, exist_ok=True)
    (_d / _f).write_text(_t, encoding="utf-8")
(_d / "agents" / "KITS.md").unlink(missing_ok=True)
_s3 = pipeline._new("idea", "x", "", 40, eng="three")
pipeline._run_direct("th1", _s3)
_br = (_d / "agents" / "brief_DIRECTOR.md").read_text(encoding="utf-8")
ok("three/cast.tsx" in _br and "robo_render" in _br and "720x1280" in _br and "$" not in _br.replace("$workdir", ""),
   "brief DIRECTOR three phải có cast.tsx, lệnh render, khung 720x1280 và thay hết biến")
ok("(edit ONLY shotlist.md three/cast.tsx agents/brief_common.md)" in _br.splitlines()[0], "tiêu đề DIRECTOR three sai")
ok(agents.brief_files(_br.splitlines()[0]) == ["agents/brief_common.md", "shotlist.md", "three/cast.tsx"], "file DIRECTOR three sai")
ok((_d / "agents" / "samples" / "s01.tsx").is_file() and (_d / "agents" / "samples" / "cast.tsx").is_file()
   and not list((_d / "agents" / "samples").glob("shot_*.py")), "mẫu three phải là .tsx, không có shot Blender")
ok((_d / "agents" / "API3D.md").read_text(encoding="utf-8").count("Actor") >= 2 and not (_d / "agents" / "KITS.md").exists(),
   "phải có API3D.md, không có KITS.md")
ok("Actor = (a: ActorProps)" in three_api.catalogue(), "catalogue phải có chữ ký Actor")
# renderer: project three cũ (không có trường) = WebGL; skill note + API3D theo renderer
from projects import renderer as _renderer  # noqa: E402
_sk = (_d / "agents" / "SKILLS.md").read_text(encoding="utf-8")
_api = (_d / "agents" / "API3D.md").read_text(encoding="utf-8")
ok(_renderer(_d) == "webgl" and "WebGL" in _sk and "threejs-camera-direction" in _sk and "SkyDome =" not in _api,
   "project three không có renderer: WebGL, SKILLS.md bản WebGL, API3D không có khối gpu.tsx")
pipeline._write_story("th1", renderer="webgpu")
pipeline._write_story("th1", series="x", episode=2)  # ghi story lần sau (series, form…) không được làm mất renderer
pipeline._run_direct("th1", _s3)
_sk = (_d / "agents" / "SKILLS.md").read_text(encoding="utf-8")
_api = (_d / "agents" / "API3D.md").read_text(encoding="utf-8")
ok(_renderer(_d) == "webgpu" and "WebGPU" in _sk and "SkyDome =" in _api and "three/tsl" in _api,
   "renderer webgpu: SKILLS.md bản WebGPU, API3D có SkyDome/Grass và cho import three/tsl")
_rs = agents.runner_script()
ok("Read,Write,Edit,Glob,Grep,Bash,Skill" in _rs and "--append-system-prompt" in _rs and "agents/SKILLS.md" in _rs,
   "run_agent.sh phải cho tool Skill và đưa agents/SKILLS.md vào system prompt")
# tập dài three: make_wide chỉ sửa make_captions.py, không đòi lib.py
_lib0 = (_d / "lib.py").read_text(encoding="utf-8")
(_d / "make_captions.py").write_text("'PlayResX: 540', 'PlayResY: 960'\nCap,Segoe UI Black,72,\npos(270,640)\n", encoding="utf-8")
ok(pipeline.make_wide("th1") == ["make_captions.py"] and (_d / "lib.py").read_text(encoding="utf-8") == _lib0,
   "make_wide three chỉ sửa make_captions.py")
# series: DIRECTOR three nhận lời gọi <Actor> từ trường three
_bb = {"title": "Nhà X", "premise": "p", "cast": [{"key": "bo", "name": "Bố", "role": "bố", "personality": "vui", "char": "char(name, loc, rotz)",
       "look": "", "three": {"look": {"shirt": "#000000"}, "scale": 0.8, "acc": {"cape": {}}}}], "places": [{"key": "nha", "name": "Nhà", "desc": "d"}], "gags": []}
_blk = _series.block(_bb, 2, "DIRECTOR", "three")
ok('<Actor look={{"shirt": "#000000"}} scale={0.8} acc={{"cape": {}}}' in _blk and "three/cast.tsx" in _blk, f"block three sai: {_blk[:300]}")
ok("char(name, loc, rotz)" in _series.block(_bb, 2, "DIRECTOR"), "block Blender giữ lời gọi char()")
_bad = json.loads(json.dumps(_bb))
_bad["cast"][0]["three"] = {"look": {}, "scale": 9}
raises(ProjectError, _series.validate, _bad, "x")
_bad["cast"][0]["three"] = {"look": {}, "pose": 1}
raises(ProjectError, _series.validate, _bad, "x")
ok(_series.validate(_bb, "x")["cast"][0]["three"]["scale"] == 0.8, "bible giữ trường three hợp lệ")
# ---------- three.js Điện ảnh (renderer cine) ----------
ok('<CineActor style="roblox" look={{"shirt": "#000000"}} scale={0.8}' in _series.block(_bb, 2, "DIRECTOR", "three", "cine"),
   "block series cine phải in <CineActor style=\"roblox\" …>")
ok("CineActor" not in _blk and "<Actor " in _series.block(_bb, 2, "DIRECTOR", "three", "webgpu"), "block three thường không có CineActor")
_cat = {r: three_api.catalogue(renderer=r) for r in ("cine", "webgpu", "webgl")}
ok("CineActor" in _cat["cine"] and "CineLivingRoom" in _cat["cine"] and "## cine/" in _cat["cine"] and "SkyDome =" in _cat["cine"],
   "catalogue cine phải có CineActor, CineLivingRoom và khối gpu.tsx")
ok(all("CineActor" not in _cat[r] and "CineLivingRoom" not in _cat[r] and "## cine/" not in _cat[r] for r in ("webgpu", "webgl")),
   "catalogue webgpu/webgl không được liệt kê lib/cine")
scaffold.create("cn1")
_dc = project_dir("cn1")
_vc = pipeline.start("cn1", "idea", "Chuyện bữa sáng", "", 40, eng="three_cine")
_stc = pipeline.read_story(_dc)
ok(_stc.get("engine") == "three" and _stc.get("renderer") == "cine" and _renderer(_dc) == "cine" and _engine(_dc) == "three",
   f"start three_cine phải ghi story engine three + renderer cine: {_stc}")
ok(_vc["pipeline"]["input"]["engine"] == "three_cine", "input giữ lựa chọn three_cine (badge Điện ảnh)")
scaffold.create("cn0")
pipeline.start("cn0", "idea", "Chuyện bữa sáng", "", 40, eng="three")
ok(pipeline.read_story(project_dir("cn0")).get("renderer") == "webgpu", "start three vẫn là renderer webgpu")
scaffold.create("cn9")
pipeline.start("cn9", "idea", "Chuyện bữa sáng", "", 40)
ok(_engine(project_dir("cn9")) == "blender" and "renderer" not in pipeline.read_story(project_dir("cn9")), "start blender không đổi")
for _f, _t in (("script.txt", "Câu một.\n"), ("words.json", "[]"), ("vieneu/starts.json", "[[0, 1]]")):
    (_dc / _f).parent.mkdir(parents=True, exist_ok=True)
    (_dc / _f).write_text(_t, encoding="utf-8")
pipeline._run_direct("cn1", pipeline._new("idea", "x", "", 40, eng="three_cine"))
_skc = (_dc / "agents" / "SKILLS.md").read_text(encoding="utf-8")
_apic = (_dc / "agents" / "API3D.md").read_text(encoding="utf-8")
_brc = (_dc / "agents" / "brief_DIRECTOR.md").read_text(encoding="utf-8")
ok(_skc == (pipeline.TEMPLATES / "skills_three_cine.md").read_text(encoding="utf-8") and "threejs-camera-direction" not in _skc,
   "SKILLS.md cine là bản skills_three_cine.md, không gọi skill scottstts")
ok("CineActor" in _apic and "CineLivingRoom" in _apic, "API3D.md cine phải có lib/cine")
ok("Cinematic mode" in _brc and "cine_s01.tsx" in _brc and "$" not in _brc.replace("$workdir", ""),
   "brief DIRECTOR cine phải có block Điện ảnh và thay hết biến")
ok((_dc / "agents" / "samples" / "cine_s01.tsx").is_file() and (_dc / "agents" / "samples" / "cine_s02_roblox.tsx").is_file(),
   "mẫu shot cine phải chép vào agents/samples")
ok("frameGroup" in _skc and "frameGroup" in _brc and "safeCam" in _skc,
   "dặn agent cine phải có frameGroup (nhóm không che nhau) và safeCam (camera trong phòng)")
ok("Cinematic mode" not in (_d / "agents" / "brief_DIRECTOR.md").read_text(encoding="utf-8")
   and not list((_d / "agents" / "samples").glob("cine_*")), "project webgpu không có block/mẫu cine")
# ---------- three.js Phim (renderer film: bối cảnh nướng sẵn) ----------
import random  # noqa: E402
import shutil  # noqa: E402

import film_kho  # noqa: E402
import film_sets  # noqa: E402
_fr = TMP / "film"
(_fr / "sets" / "bep_thu").mkdir(parents=True)
(_fr / "sets" / "bep_thu" / "set.json").write_text(json.dumps({
    "title": "Bếp thử", "about": "Bếp để test.", "unit": 3, "bounds": [[-1, -1, 0], [1, 1, 2]],
    "cam": {"x": [-2.5, 2.5], "y": [-2.5, 2.5], "z": [0.5, 5.5], "note": "ở trong phòng"},
    "spots": {"giua": {"at": [0, 0], "rotz": 0, "note": "giữa phòng"}, "ghe": {"at": [1, 1], "rotz": 30, "sit": 0.8, "note": "ngồi"}},
    "solids": [{"name": "Bàn", "min": [0.5, 0.5, 0], "max": [1, 1, 0.8]}]}), encoding="utf-8")
ok(film_sets.missing("bep_thu", _fr) == list(film_sets.FILES) and film_sets.ready(_fr) == {}, "bối cảnh chưa nướng thì chưa dùng được")
ok("none on this machine" in "\n".join(film_sets.catalogue(_fr)), "API3D.md không được chào bối cảnh chưa nướng")
_film_root = film_sets.ready.__defaults__
film_sets.ready.__defaults__ = film_sets.catalogue.__defaults__ = (_fr,)
scaffold.create("fm1")
e = raises(ProjectError, pipeline.start, "fm1", "idea", "Chuyện bữa sáng", "", 40, False, "", pipeline.DEFAULT_VOICE, "", "", "", "short", "three_film")
ok("film_sets build" in e, f"chưa có bối cảnh thì form phải báo lệnh nướng: {e}")
for _f in film_sets.FILES:
    (_fr / "data" / "bep_thu").mkdir(parents=True, exist_ok=True)
    (_fr / "data" / "bep_thu" / _f).write_bytes(b"x")
_fc = "\n".join(film_sets.catalogue(_fr))
ok("### bep_thu" in _fc and "giua: at [0, 0]" in _fc and "sit 0.8" in _fc and "Bàn x 1.5…3.0" in _fc
   and "bounds: [-2.5, 2.5, -2.5, 2.5]" in _fc, f"catalogue bối cảnh phải theo đơn vị robo: {_fc}")
ok("can MOVE" not in _fc and "barberCape" in _fc, "phòng không có đồ cử động thì không chào move; khăn choàng luôn có")
_cj = _fr / "sets" / "bep_thu" / "set.json"
_c0 = _cj.read_text(encoding="utf-8")
_cj.write_text(json.dumps({**json.loads(_c0), "movers": {"ghe": {"name": "ghế xoay", "at": [1, 1, 0], "rotz": 180}}}), encoding="utf-8")
ok(film_sets.missing("bep_thu", _fr) == ["dong_ghe.v.bin", "dong_ghe.i.bin", "dong_ghe_c.png", "dong_ghe_nr.png"], "đồ cử động chưa nướng thì phòng chưa dùng được")
for _f in film_sets.missing("bep_thu", _fr):
    (_fr / "data" / "bep_thu" / _f).write_bytes(b"x")
_fm = "\n".join(film_sets.catalogue(_fr))
(_fr / "data" / "bep_thu" / "dong_ghe.v.bin").write_bytes(__import__("struct").pack("<24f", .5, .8, 0, *[0] * 9, 1.4, 1.2, 1.1, *[0] * 9))
ok("faces rotz 180, as parked it reaches x -1.5…+1.2, y -0.6…+0.6 from the pivot, top z 3.3" in "\n".join(film_sets.catalogue(_fr)), "phải ghi kích thước đồ cử động")
ok("ghe = ghế xoay, pivot at [3.00, 3.00], normally faces rotz 180" in _fm and "move={{ ghe: { rotz: deg } }}" in _fm and "keyAt={…}" in _fm, f"API3D.md phải chỉ cách xoay đồ: {_fm}")
_cj.write_text(json.dumps({**json.loads(_c0), "mirrors": {"guong1": {"name": "gương nhà tắm", "at": [0, 2, 1.5], "n": [0, -1, 0], "w": 1, "h": .8}}}), encoding="utf-8")
ok(film_sets.missing("bep_thu", _fr) == ["guong.v.bin", "guong.i.bin"], "gương chưa nướng thì phòng chưa dùng được")
for _f in film_sets.missing("bep_thu", _fr):
    (_fr / "data" / "bep_thu" / _f).write_bytes(b"x")
_fm = "\n".join(film_sets.catalogue(_fr))
ok("guong1 = gương nhà tắm, centre [0.00, 6.00, 4.50], 3.0 wide × 2.4 high, faces (0, -1)" in _fm and 'filmMirror("bep_thu", [x, y, z])' in _fm
   and 'keep: [face] })`' in _fm, f"API3D.md phải chỉ cách dùng gương: {_fm}")
ok("Mirrors" not in _fc and 'filmCam("bep_thu", people, { from })' in _fc, "phòng không gương thì không chào gương; máy quay mặc định là filmCam")
_cj.write_text(_c0, encoding="utf-8")
raises(SystemExit, film_sets.build, "../x", film_sets.STEPS, _fr)
raises(SystemExit, film_sets.build, "bep_thu", ("la",), _fr)
_df = project_dir("fm1")
pipeline.start("fm1", "idea", "Chuyện bữa sáng", "", 40, eng="three_film")
ok(pipeline.read_story(_df).get("renderer") == "film" and _renderer(_df) == "film" and _engine(_df) == "three",
   "start three_film phải ghi engine three + renderer film")
pipeline._write_story("fm1", voice="Trúc Ly")  # bước giọng ghi lại story.json: không được làm rơi kiểu nhân vật
ok(json.loads((_df / "story.json").read_text(encoding="utf-8")).get("film_nguoi") == "chat_lieu", "video Phim mới phải dùng nhân vật vải/da/tóc thật")
for _i, _e in enumerate(("three", "three_cine")):
    scaffold.create(f"fn{_i}")
    pipeline.start(f"fn{_i}", "idea", "Chuyện khác", "", 40, eng=_e)
    ok("film_nguoi" not in pipeline.read_story(project_dir(f"fn{_i}")), f"{_e} không có kiểu nhân vật Phim")
pipeline._write_story("fn0", engine="three", renderer="film")
ok("film_nguoi" not in pipeline.read_story(project_dir("fn0")), "video Phim cũ giữ nhân vật cũ")
for _i in range(2):  # không để lại cho các bài đếm video gần đây
    shutil.rmtree(project_dir(f"fn{_i}"))
for _f, _t in (("script.txt", "Câu một.\n"), ("words.json", "[]"), ("vieneu/starts.json", "[[0, 1]]")):
    (_df / _f).parent.mkdir(parents=True, exist_ok=True)
    (_df / _f).write_text(_t, encoding="utf-8")
pipeline._run_direct("fm1", pipeline._new("idea", "x", "", 40, eng="three_film"))
_apif = (_df / "agents" / "API3D.md").read_text(encoding="utf-8")
_brf = (_df / "agents" / "brief_DIRECTOR.md").read_text(encoding="utf-8")
ok("### bep_thu" in _apif and "FilmSet = (" in _apif and "FilmArea = (" in _apif and "function frameGroup" in _apif and "Actor = (a: ActorProps)" in _apif
   and "SkyDome =" not in _apif and "CineActor" not in _apif and "CapeMesh" not in _apif and "FilmMove = {" in _apif and "filmCam = (" in _apif and "filmMirror = (" in _apif, "API3D.md film: bối cảnh + FilmSet + camera, không có khối WebGPU/cine")
ok("filmCam(" in _brf and "Film mode" in _brf and "Cinematic mode" not in _brf and "$" not in _brf.replace("$workdir", ""), "brief DIRECTOR film phải có block Phim và thay hết biến")
ok((_df / "agents" / "SKILLS.md").read_text(encoding="utf-8") == (pipeline.TEMPLATES / "skills_three_film.md").read_text(encoding="utf-8"), "SKILLS.md film")
ok((_df / "agents" / "samples" / "film_s01.tsx").is_file() and not list((_df / "agents" / "samples").glob("cine_*")), "mẫu shot film")
# ---------- bước dựng bối cảnh (SETS -> duyệt -> nướng) ----------
_sets_fns = [film_sets.sets, film_sets.missing, film_sets.plan, film_sets.install, film_sets.owner, film_sets.giong_phong]
_sets_def = [f.__defaults__ for f in _sets_fns]
film_sets.sets.__defaults__ = film_sets.missing.__defaults__ = film_sets.owner.__defaults__ = film_sets.install.__defaults__ = (_fr,)
film_sets.plan.__defaults__ = (_fr, "")
film_sets.giong_phong.__defaults__ = ("", _fr)
BAKES = []


def fake_bake(project, names, on_end=None):
    BAKES.append(names)
    return fake_job(project, "bake", None, on_end)


def make_set(d, name, loi=(), ma="x = 1\n", xem=True, do=None):
    q = d / "sets" / name / "xem"
    q.mkdir(parents=True, exist_ok=True)
    (q.parent / "canh.py").write_text(ma, encoding="utf-8")
    c = json.loads((_fr / "sets" / "bep_thu" / "set.json").read_text(encoding="utf-8"))
    (q.parent / "set.json").write_text(json.dumps({**c, "title": "Phòng khách", "solids": [{"name": n, "min": [0, 0, 0], "max": [1, 1, 1]} for n in do or (name + " a", name + " b")]}), encoding="utf-8")
    (q / "toan.png").write_bytes(b"png")
    if xem:
        (q / "xem.json").write_text(json.dumps({"hash": film_sets.source_hash(q.parent), "du_goc": True, "loi": list(loi), "chu_y": ["hơi tối"], "anh": ["toan"]}), encoding="utf-8")


def sets_json(d, places, new):
    (d / "sets.json").write_text(json.dumps({"places": [{"place": p, "sentences": "1-3", "set": n, "why": ""} for p, n in places], "new": new}), encoding="utf-8")


def film_at_tts(name, auto=False):
    """Project film đã duyệt kịch bản, giọng vừa xong -> agent SETS phải được giao."""
    scaffold.create(name)
    d = project_dir(name)
    pipeline._write_story(name, engine="three", renderer="film")
    for f, t in (("script.txt", "Câu một.\n"), ("words.json", "[]"), ("vieneu/starts.json", "[[0, 1]]")):
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_text(t, encoding="utf-8")
    s = pipeline._new("idea", "x", "", 40, eng="three_film")
    s["auto"] = auto
    j = fake_job(name, "tts", None, lambda j: pipeline._tts_end(name, j))
    pipeline._set(s, "tts", "running", job=j.id)
    pipeline._save(name, s)
    finish(j)
    return d


_bake0, jobs.start_bake = jobs.start_bake, fake_bake
try:
    _d1 = film_at_tts("st1")
    s, v = P("st1"), pipeline.view("st1")
    ok(s["step"] == "sets" and s["status"] == "running" and LAUNCHED[-1].params["name"] == "SETS", f"film: sau giọng phải giao agent SETS: {s['step']} {s['status']}")
    ok("sets" in v["steps"] and "approve_sets" in v["gates"] and v["steps"].index("tts") < v["steps"].index("sets") < v["steps"].index("bake") < v["steps"].index("direct"), "thứ tự bước film")
    _bs = (_d1 / "agents" / "brief_SETS.md").read_text(encoding="utf-8")
    ok("`bep_thu`" in _bs and "$" not in _bs and "REVISION" not in _bs and "--ngang" not in _bs and "film_sets.py" in _bs, "brief SETS thay hết biến, có kho bối cảnh")
    _api = (_d1 / "agents" / "SETS_API.md").read_text(encoding="utf-8")
    ok(all(f"`{x}(" in _api for x in ("phong", "cua_so", "xong", "nang", "salon_go", "xe_may", "box", "lathe")) and "`_" not in _api, "SETS_API.md thiếu hàm")
    ok((_d1 / "agents" / "samples" / "canh_mau.py").is_file() and (_d1 / "agents" / "samples" / "bep_cao.jpg").is_file(), "mẫu cho agent SETS")
    # ngoài trời: agent có bộ đồ nghề phố + mẫu ngõ phố, agent cảnh có các động tác hành động
    ok((_d1 / "agents" / "samples" / "canh_mau_ngoai.py").is_file(), "mẫu bối cảnh ngoài trời cho agent SETS")
    _api = film_sets.api_text()
    ok(all(f"`{x}(" in _api for x in ("nha_ong", "quan_pho", "cot_dien", "ngoai_troi")), "SETS_API phải có đồ nghề ngoài trời")
    _acts = __import__("three_api").catalogue()
    ok(all(f'"{x}"' in _acts for x in ("stumble", "dodge", "kick", "fallDown", "leap")), "danh mục động tác phải có các động tác hành động")
    ok(agents.brief_files(agents._title(_d1 / "agents" / "brief_SETS.md")) and "SETS" in pipeline.RESERVED, "SETS không phải agent cảnh")
    # agent xong nhưng chưa có gì: tự giao lại SETS_RELAUNCH lần kèm lỗi, rồi mới báo lỗi
    finish(LAUNCHED[-1])
    s = P("st1")
    ok(s["step"] == "sets" and s["status"] == "running" and "sets.json" in (_d1 / "agents" / "brief_SETS.md").read_text(encoding="utf-8").split("REVISION")[1][:600], "thiếu sets.json -> tự giao lại kèm lỗi")
    for _ in range(pipeline.SETS_RELAUNCH):
        ok(P("st1")["status"] == "running", "còn lượt thì phải tự giao lại")
        finish(LAUNCHED[-1])
    s, v = P("st1"), pipeline.view("st1")
    ok(s["step"] == "sets" and s["status"] == "failed" and "sets" in v["skippable"], f"hết lượt thì báo lỗi: {s['status']}")
    # user bấm chạy lại; lần này đạt -> cổng duyệt
    pipeline.retry("st1")
    make_set(_d1, "phong_khach")
    sets_json(_d1, [("phòng khách", "phong_khach"), ("bếp", "bep_thu"), ("sân", "")], ["phong_khach"])
    finish(LAUNCHED[-1])
    s, v = P("st1"), pipeline.view("st1")
    ok(s["step"] == "approve_sets" and s["status"] == "waiting" and v["sets"]["new"][0]["images"] == ["sets/phong_khach/xem/toan.png"]
       and v["sets"]["new"][0]["title"] == "Phòng khách" and not v["sets"]["problems"], f"cổng duyệt bối cảnh: {s['step']} {v.get('sets')}")
    # góp ý -> agent sửa với lời của user
    raises(ProjectError, pipeline.revise_sets, "st1", "  ")
    pipeline.revise_sets("st1", "thêm xe máy cạnh cửa")
    ok("thêm xe máy cạnh cửa" in (_d1 / "agents" / "brief_SETS.md").read_text(encoding="utf-8") and P("st1")["step"] == "sets", "góp ý phải vào brief")
    # agent chỉ viết kế hoạch rồi dừng, mã y nguyên -> không mở cổng, giao lại kèm lời của user
    finish(LAUNCHED[-1])
    _bs = (_d1 / "agents" / "brief_SETS.md").read_text(encoding="utf-8")
    ok(P("st1")["step"] == "sets" and P("st1")["status"] == "running" and "thêm xe máy cạnh cửa" in _bs and "NOT done" in _bs,
       "góp ý chưa làm thì phải tự giao lại")
    for _ in range(pipeline.SETS_RELAUNCH):
        finish(LAUNCHED[-1])
    ok(P("st1")["status"] == "failed", "không sửa gì mãi thì báo lỗi")
    pipeline.retry("st1")
    ok(P("st1")["status"] == "running" and "thêm xe máy cạnh cửa" in (_d1 / "agents" / "brief_SETS.md").read_text(encoding="utf-8"), "chạy lại vẫn giữ góp ý của user")
    make_set(_d1, "phong_khach", ma="x = 2\n", xem=False)  # sửa mã mà không render lại -> ảnh cũ không được tính
    ok(any("ảnh xem thử" in x for x in film_sets.plan(_d1, project="st1")[1]), "ảnh cũ của bản mã khác phải bị từ chối")
    make_set(_d1, "phong_khach", ma="x = 2\n")
    finish(LAUNCHED[-1])
    ok(P("st1")["step"] == "approve_sets" and not any(P("st1").get(k) for k in ("sets_feedback", "sets_note", "sets_before")), "sửa xong quay lại cổng")
    # phòng gần trùng một phòng trong kho: phải dùng lại hoặc nêu lý do
    _ds = [x["name"] for x in json.loads((_fr / "sets" / "bep_thu" / "set.json").read_text(encoding="utf-8"))["solids"]]
    make_set(_d1, "phong_khach", ma="x = 2\n", do=_ds)
    ok(any("gần trùng phòng bep_thu" in x for x in film_sets.plan(_d1, project="st1")[1]), "phòng gần trùng phải bị chặn")
    _sj = json.loads((_d1 / "sets.json").read_text(encoding="utf-8"))
    (_d1 / "sets.json").write_text(json.dumps({**_sj, "different": {"phong_khach": "cần cửa ra ngõ"}}), encoding="utf-8")
    ok(not film_sets.plan(_d1, project="st1")[1], "nêu lý do thì được dựng riêng")
    make_set(_d1, "phong_khach", ma="x = 2\n")
    # duyệt -> chép vào kho + nướng; nướng thiếu dữ liệu thì không đi tiếp
    pipeline.approve_sets("st1")
    s = P("st1")
    ok(s["step"] == "bake" and BAKES[-1] == ["phong_khach"] and film_sets.owner("phong_khach") == "st1"
       and (_fr / "sets" / "phong_khach" / "canh.py").read_text(encoding="utf-8") == "x = 2\n", f"duyệt -> nướng: {s['step']} {BAKES}")
    finish(LAUNCHED[-1])
    ok(P("st1")["step"] == "bake" and P("st1")["status"] == "failed", "nướng thiếu file phải báo lỗi")
    pipeline.retry("st1")
    (_fr / "data" / "phong_khach").mkdir(parents=True)
    for _f in film_sets.FILES:
        (_fr / "data" / "phong_khach" / _f).write_bytes(b"x")
    finish(LAUNCHED[-1])
    s = P("st1")
    _bd = (_d1 / "agents" / "brief_DIRECTOR.md").read_text(encoding="utf-8")
    ok(s["step"] == "direct" and s["status"] == "running" and '<FilmSet name="phong_khach"' in _bd and "no baked set" in _bd, f"nướng xong -> DIRECTOR biết bối cảnh: {s['step']} {s['status']}")
    ok(film_sets.plan(_d1, project="st1")[0]["todo"] == [], "bối cảnh đã nướng, mã không đổi: không phải duyệt lại")
    # kho không cho project khác ghi đè; mã đổi thì dữ liệu cũ bị bỏ
    make_set(TMP / "khac", "phong_khach")
    raises(ValueError, film_sets.install, TMP / "khac" / "sets" / "phong_khach", "st9")
    make_set(_d1, "phong_khach", ma="x = 3\n")
    film_sets.install(_d1 / "sets" / "phong_khach", "st1")
    ok(film_sets.missing("phong_khach"), "đổi mã bối cảnh phải bỏ dữ liệu nướng cũ")
    # không cần phòng mới -> đi thẳng tới DIRECTOR
    _d2 = film_at_tts("st2")
    sets_json(_d2, [("bếp", "bep_thu")], [])
    finish(LAUNCHED[-1])
    s = P("st2")
    ok(s["step"] == "direct" and s["steps"]["approve_sets"]["status"] == s["steps"]["bake"]["status"] == "skipped", f"không có phòng mới: {s['step']}")
    # tự động: qua cổng khi đạt; quá số phòng / tên lạ / lỗi kiểm thì không
    _d3 = film_at_tts("st3", auto=True)
    make_set(_d3, "quan_pho", loi=["ghế lơ lửng"])
    sets_json(_d3, [("quán", "quan_pho")], ["quan_pho"])
    ok(any("ghế lơ lửng" in x for x in film_sets.plan(_d3, project="st3")[1]), "lỗi kiểm tự động phải chặn")
    sets_json(_d3, [("a", "la"), ("b", "../x")], ["../x", "p1", "p2"])
    _pp = " ".join(film_sets.plan(_d3, project="st3")[1])
    ok("tối đa 2" in _pp and "không hợp lệ" in _pp and "không có trong kho" in _pp, f"sets.json xấu: {_pp}")
    make_set(_d3, "quan_pho")
    sets_json(_d3, [("quán", "quan_pho")], ["quan_pho"])
    finish(LAUNCHED[-1])
    ok(P("st3")["step"] == "bake" and BAKES[-1] == ["quan_pho"], "tự động: tự duyệt và nướng")
    # bỏ qua ở cổng / khi nướng lỗi -> DIRECTOR dùng kho có sẵn
    finish(LAUNCHED[-1], "error", "Lỗi (mã thoát 1)")
    pipeline.skip("st3")
    s = P("st3")
    ok(s["step"] == "direct" and s["steps"]["bake"]["status"] == "skipped" and "already chosen" not in (_d3 / "agents" / "brief_DIRECTOR.md").read_text(encoding="utf-8"), "bỏ qua nướng")
    _d4 = film_at_tts("st4")
    make_set(_d4, "lop_hoc")
    sets_json(_d4, [("lớp", "lop_hoc")], ["lop_hoc"])
    finish(LAUNCHED[-1])
    pipeline.skip("st4")
    ok(P("st4")["step"] == "direct" and P("st4")["steps"]["approve_sets"]["status"] == "skipped" and not (_fr / "sets" / "lop_hoc").exists(), "bỏ qua ở cổng duyệt")
    # pipeline.json cũ chưa có các bước này; engine khác không thấy chúng
    _old = json.loads(pipeline._file("st4").read_text(encoding="utf-8"))
    for _n in pipeline.FILM_STEPS:
        del _old["steps"][_n]
    pipeline._file("st4").write_text(json.dumps(_old), encoding="utf-8")
    ok(pipeline._load("st4")["steps"]["bake"]["status"] == "skipped", "pipeline.json cũ phải đọc được")
    ok(not set(pipeline.FILM_STEPS) & set(pipeline.view("th1")["steps"]) and "approve_sets" not in pipeline.view("th1")["gates"], "engine khác không có bước dựng bối cảnh")
finally:
    jobs.start_bake = _bake0
    for _fn, _dv in zip(_sets_fns, _sets_def):
        _fn.__defaults__ = _dv
# ---------- kho đồ dùng chung (film_kho) ----------
_kr, _ks = TMP / "kho_root", TMP / "kho_phong" / "quan_nuoc"
(_kr / "kho").mkdir(parents=True)
_ks.mkdir(parents=True)
shutil.copytree(film_sets.ROOT / "tools", _kr / "tools", ignore=shutil.ignore_patterns("__pycache__"))
(_ks / "phu.py").write_text("""import math
from bo_do import *
HP = math.pi / 2
def _canh(r): return r * HP
def ve_bien(w=40, h=30):
    \"\"\"Biển giá nước chè.\"\"\"
    return np.zeros((h, w, 3))
def bien_gia(loc, yaw=0):
    \"\"\"Biển giá treo tường.\"\"\"
    with khoi("biển giá", loc, yaw):
        tam("B", _canh(.4), .3, "bien")
""", encoding="utf-8")
(_ks / "canh.py").write_text("""from bo_do import *
from ha_noi import *
from phu import *
def binh_thuy(loc, yaw=0):
    with khoi("bình thuỷ", loc, yaw): box("A", (0, 0, 0), (1, 1, 1), "nhua_do")
def quat_dien(loc, yaw=0):
    with khoi("quạt cây", loc, yaw): box("A", (0, 0, 0), (1, 1, 2), "nhua_do")
def chep(loc, yaw=0):
    \"\"\"Chép y nguyên bình thuỷ.\"\"\"
    with khoi("bình thuỷ", loc, yaw): box("A", (0, 0, 0), (1, 1, 1), "nhua_do")
def vat_lieu_quan():
    for t in "xz": go("go_cu_" + t, (.2, .1, .05), t)
def ghe_cu(loc, yaw=0):
    with khoi("chõng tre", loc, yaw): box("G", (0, 0, 0), (1, 1, 1), "go_cu_z")
def the_bai(loc, so): 
    with khoi("thẻ bài", loc): text("T", so, .1, "giay_do", (0, 0, 0), (0, 0, 0))
def day_dien():
    with khoi("dây điện"): tube("D", [(0, 0, 0), (1, 1, 1)], .01, "sat")
def ke_goc(loc):
    with khoi("kệ góc", loc): box("K", (0, 0, 0), (PHONG["x1"], 1, 1), "go")
def build():
    bat_dau("Q"); vat_lieu(); vat_lieu_quan(); anh_ve("bien", ve_bien())
    binh_thuy((0, 0, 0)); the_bai((1, 0, 0), "SỐ 7")
""", encoding="utf-8")
_mon, _hong = film_kho.tach(_ks, _kr)
_mk = {m["id"]: m for m in _mon}
ok(set(_mk) == {"ve_bien", "bien_gia", "binh_thuy", "quat_dien", "chep", "the_bai", "ghe_cu"} and {h["id"] for h in _hong} == {"day_dien", "ke_goc"}, f"tách món: {set(_mk)} {_hong}")
_ma = _mk["bien_gia"]["ma"]
ok("def _canh" in _ma and "HP = " in _ma and "def ve_bien" in _ma and "VAT_LIEU_RIENG" in _ma and "import *\nfrom phu" not in _ma and "def binh_thuy" not in _ma, "món phải mang theo hàm phụ, hằng, vật liệu riêng")
compile(_ma, "bien_gia", "exec")
ok("'go_cu_z': lambda: go('go_cu_' + 'z'" in _mk["ghe_cu"]["ma"], "vật liệu gom trong hàm riêng, tạo trong vòng lặp, vẫn phải đi theo món")
ok(_mk["the_bai"]["them"] == {"so": "SỐ 7"}, "tham số bắt buộc lấy từ chỗ gọi trong build()")
_doi = []


def fake_do(viec, out, root=None):
    """Số đo giả: món nào cũng có hình riêng, trừ cặp bình thuỷ ~ cây nước (cùng hình, cùng cỡ)."""
    _doi.append(len(viec))
    out.mkdir(parents=True, exist_ok=True)
    ra = {}
    for v in viec:
        k = "cay_nuoc" if v["id"] in ("binh_thuy", "chep") else v["id"]
        (out / f"{v['id']}.jpg").write_bytes((film_sets.ROOT / "mau" / "bep_cao.jpg").read_bytes())
        g = random.Random(k)
        h = [0.0] * 64
        for a, b in ((0, 32), (32, 48), (48, 64)):
            h[g.randrange(a, b)] = 1.0
        ra[v["id"]] = {"kich": [round(g.uniform(.1, 2), 2) for _ in range(3)], "tam_giac": 10, "hinh": h}
    return ra


_do0, film_kho._do = film_kho._do, fake_do
try:
    _kq = {m["id"]: m for m in film_kho.kiem(_ks, _kr)["mon"]}
    ok(_kq["binh_thuy"]["muc"] == "nghi" and _kq["binh_thuy"]["gan"][0]["id"] == "cay_nuoc", f"khác tên nhưng cùng hình phải nghi trùng: {_kq['binh_thuy']['gan']}")
    ok(_kq["quat_dien"]["muc"] == "nghi" and _kq["quat_dien"]["gan"][0]["id"] == "quat_cay", f"cùng tên khác hình phải nghi trùng: {_kq['quat_dien']['gan']}")
    ok(_kq["chep"]["muc"] == "giong_het" and _kq["bien_gia"]["muc"] == "moi", f"chép nguyên mã phải là trùng: {_kq['chep']['muc']} {_kq['bien_gia']['muc']}")
    ok((_ks / "kho" / "so_sanh.jpg").is_file(), "ảnh so sánh")
    _q = {q["id"]: q for q in film_kho.quyet(_ks)}
    ok(not _q["binh_thuy"]["luu"] and _q["bien_gia"]["luu"] and not _q["day_dien"]["luu"], "nghi trùng mà chưa ai xác nhận thì không cất")
    (_ks / "kho_chon.json").write_text(json.dumps({"binh_thuy": {"chon": "moi"}, "quat_dien": {"chon": "moi", "ly_do": "quạt công nghiệp"}, "chep": {"chon": "moi", "ly_do": "x"},
                                                   "the_bai": {"chon": "rieng"}, "ve_bien": "sai kiểu"}), encoding="utf-8")
    _q = {q["id"]: q for q in film_kho.quyet(_ks)}
    ok(not _q["binh_thuy"]["luu"], "nói là mới nhưng không nêu lý do: không cất")
    ok(_q["quat_dien"]["luu"] and not _q["chep"]["luu"] and not _q["the_bai"]["luu"], "agent quyết định món nghi, không cãi được món giống hệt")
    _ct = film_kho.cat(_ks, "kh1", _kr)
    ok(sorted(_ct) == ["bien_gia", "ghe_cu", "quat_dien", "ve_bien"] and (_kr / "kho" / "bien_gia.py").is_file(), f"cất món mới: {_ct}")
    _cu = (_kr / "kho" / "bien_gia.py").read_bytes()
    ok(film_kho.cat(_ks, "kh1", _kr) == [] and (_kr / "kho" / "bien_gia.py").read_bytes() == _cu, "cất lại không thêm, không ghi đè")
    ok("`bien_gia(loc, yaw=0)`" in film_sets.api_text(_kr) and "bien_gia" in film_kho.danh_muc(_kr), "agent sau phải thấy món trong kho")
    # màn hình Kho: món gốc + món đã cất, món nào đang ở phòng nào; ảnh chỉ trả theo tên có thật
    shutil.copytree(_ks, _kr / "sets" / "quan_nuoc", ignore=shutil.ignore_patterns("kho*"))
    (_kr / "sets" / "quan_nuoc" / "set.json").write_text((_fr / "sets" / "bep_thu" / "set.json").read_text(encoding="utf-8"), encoding="utf-8")
    _tq = film_kho.tong_quan(_kr)
    _tm = {m["id"]: m for m in _tq["mon"]}
    ok(_tm["bien_gia"]["project"] == "kh1" and not _tm["bien_gia"]["goc"] and _tm["bien_gia"]["ngay"] and _tm["quat_cay"]["goc"] and _tm["quat_cay"]["anh"], f"màn hình Kho: {_tm['bien_gia']}")
    ok(_tm["ve_bien"]["phong"] == ["quan_nuoc"] and _tm["quat_cay"]["phong"] == [], "món đang dùng ở phòng nào")
    ok([p["id"] for p in _tq["phong"]] == ["quan_nuoc"] and not _tq["phong"][0]["san_sang"] and not _tq["phong"][0]["anh"], f"phòng trong kho: {_tq['phong']}")
    ok(film_kho.anh("mon", "bien_gia", _kr) and not any(film_kho.anh(*x, _kr) for x in (("mon", "../tools/bo_do"), ("phong", "quan_nuoc"), ("la", "bien_gia"))), "ảnh kho theo tên có thật")
    ok(_tq["nhan_vat"] == [] and "Custom characters" not in "\n".join(film_sets.catalogue(_kr)), "kho chưa có nhân vật thì không chào")
    _nv = _kr / "nhan_vat" / "meo_thu"
    _nv.mkdir(parents=True)
    (_nv / "nhan_vat.json").write_text(json.dumps({"ten": "mèo thử", "mo_ta": "m", "api": "test cat.", "kich": [1, 1, 1.3], "tam_giac": 9, "cao": 3.9}), encoding="utf-8")
    ok(film_kho.tong_quan(_kr)["nhan_vat"] == [] and film_kho.anh("nhan_vat", "meo_thu", _kr) is None, "nhân vật thiếu file thì chưa vào kho")
    for _f in ("khung.json", "long.gz", "anh.jpg"):
        (_nv / _f).write_bytes(b"x")
    ok([v["id"] for v in film_kho.tong_quan(_kr)["nhan_vat"]] == ["meo_thu"] and film_kho.anh("nhan_vat", "meo_thu", _kr) == _nv / "anh.jpg", "nhân vật trong màn hình Kho")
    ok("`meo_thu` — mèo thử: test cat. Height for filmCam/frameGroup: h 3.9." in "\n".join(film_sets._vai(_kr)), "API3D.md phải giới thiệu nhân vật trong kho")
    _capi = three_api.catalogue(renderer="film")
    ok("NhanVat = (q: NhanVatProps)" in _capi and "loadNhanVat" not in _capi and "atlasLayers" not in _capi, "agent chỉ thấy NhanVat, không thấy hàm nạp")
    ok(all("NhanVat" not in _cat[r] for r in _cat), "nhân vật dựng riêng chỉ có ở renderer film")
    (_ks / "canh.py").write_text("def build(): pass\n", encoding="utf-8")
    ok(film_kho.quyet(_ks) == [], "mã đổi sau khi kiểm: kết luận cũ hết giá trị")
finally:
    film_kho._do = _do0
_bj = Job(id="bk", project="st1", kind="bake", params={}, total=10)
for _l in ("Blender: x", "BẮT ĐẦU phong_khach canh", "BẮT ĐẦU phong_khach hinh"):
    jobs._bake_line(_bj, _l)
ok(_bj.done == 2 and abs(_bj.progress - .1) < 1e-9 and "phong_khach" in _bj.message, f"tiến độ nướng: {_bj.done} {_bj.progress} {_bj.message}")
ok(all("FilmSet" not in _cat[r] and "Baked film sets" not in _cat[r] for r in _cat), "các renderer khác không thấy khối film")
film_sets.ready.__defaults__ = film_sets.catalogue.__defaults__ = _film_root
# render test / full bằng renderer giả (đúng định dạng dòng log của robo_render.mjs)
_fake_r = TMP / "fake_render.py"
_fake_r.write_text('''import sys, pathlib
args = sys.argv[1:]
out = pathlib.Path(args[args.index("--out") + 1])
out.mkdir(parents=True, exist_ok=True)
proj, mode, res = args[0], args[1], args[2]
(out / "args.txt").write_text(" ".join(args), encoding="utf-8")
if mode == "test":
    for s in args[3].split(","):
        print("built " + s, flush=True)
        if s == "s02":
            print("!!! FAILED s02", flush=True)
            print("  s02.tsx:3:1 error TS1005", flush=True)
        else:
            (out / f"test_{s}.png").write_bytes(b"png")
            print("rendered " + s, flush=True)
else:
    for i in range(1, 5):
        (out / f"{i:04d}.png").write_bytes(b"png")
        print(f"Saved: '{out.as_posix()}/{i:04d}.png'", flush=True)
    print("DONE", flush=True)
''', encoding="utf-8")
_node0, _rend0 = jobs.NODE, jobs.THREE_RENDER
jobs.NODE, jobs.THREE_RENDER = sys.executable, _fake_r
try:
    (_d / "build2.py").write_text("DUR = 0.1\n", encoding="utf-8")
    _tj = REAL_START_TEST("th1", ["s01", "s02"], 40)
    _wait(_tj)
    ok(_tj.status == "done" and _tj.rendered == ["s01"] and "s02" in _tj.failed and "TS1005" in _tj.failed["s02"],
       f"test three: {_tj.status} {_tj.rendered} {_tj.failed}")
    ok((state_dir("th1") / "test" / "test_s01.png").is_file(), "ảnh test three phải ở state/test/test_sNN.png")
    _a = (state_dir("th1") / "test" / "args.txt").read_text(encoding="utf-8")
    ok(_a.endswith("test 40 s01,s02 --out " + str(state_dir("th1") / "test")), f"lệnh test three sai: {_a}")
    _fj = REAL_START_FULL("th1", 100, "frames")
    _wait(_fj)
    ok(_fj.status == "done" and _fj.done == 4 and _fj.params["procs"] == 1, f"full three: {_fj.status} {_fj.done} {_fj.params}")
    ok(sorted(p.name for p in (_d / "frames").glob("*.png")) == ["0001.png", "0002.png", "0003.png", "0004.png"], "khung three phải 0001.png…")
    ok("anim 100 --out" in (_d / "frames" / "args.txt").read_text(encoding="utf-8"), "lệnh full three sai")
finally:
    jobs.NODE, jobs.THREE_RENDER = _node0, _rend0
_b0 = project_dir("thu")  # project Blender vẫn dùng lệnh Blender
ok(jobs._render_cmd(_b0, TMP, "test", 40, ["s01"])[0] == jobs.BLENDER, "project Blender phải render bằng Blender")

# ---------- QC trước render full (engine three): kiểm cả video, auto giao agent sửa một vòng ----------
QCS = []


def fake_qc(project, res=25, every=None, on_end=None):
    j = fake_job(project, "qc", None, on_end)
    QCS.append(j)
    return j


def write_qc(project, shots):
    jobs.qc_dir(project).mkdir(parents=True, exist_ok=True)
    heavy = sum(1 for v in shots.values() for it in v if it["serious"])
    (jobs.qc_dir(project) / "qc.json").write_text(json.dumps(
        {"version": 1, "heavy": heavy, "light": 1, "failed": [], "shots": shots}), encoding="utf-8")


jobs.start_qc = fake_qc
scaffold.create("qc1")
_dq = project_dir("qc1")
pipeline._write_story("qc1", engine="three")
(_dq / "three").mkdir(exist_ok=True)
for _x in ("s01", "s02", "s03"):
    (_dq / "three" / f"{_x}.tsx").write_text("export default {}\n", encoding="utf-8")
(_dq / "agents" / "brief_A.md").write_text("# Task A — build shots s01 s02 (create ONLY these three/sNN.tsx files)\n"
                                           "Read agents/brief_common.md first.\n", encoding="utf-8")
(_dq / "agents" / "brief_B.md").write_text("# Task B — build shots s03 (create ONLY these three/sNN.tsx files)\nX\n",
                                           encoding="utf-8")
_sq = pipeline._new("idea", "x", "", 40, eng="three")
_sq["auto"] = True
_sq["scenes"] = {"order": ["A", "B"], "agents": {n: {"shots": sh, "status": "ok", "job": None, "error": None,
                                                     "started": None, "ended": None, "note": None}
                                                 for n, sh in (("A", ["s01", "s02"]), ("B", ["s03"]))}}
_tq = fake_job("qc1", "test", None, lambda j: pipeline._test_end("qc1", j))
pipeline._set(_sq, "test", "running", job=_tq.id)
pipeline._save("qc1", _sq)
write_qc("qc1", {"s02": [{"kind": "xuyên vật", "serious": True, "t0": 4.5, "t1": 5.5, "n": 3,
                          "msg": "Tí (1.00, 2.00) đứng xuyên vào hàng rào — sâu 0.40"},
                         {"kind": "sát mép", "serious": False, "t0": 5.0, "t1": 5.0, "n": 1, "msg": "Tí nằm sát mép"}]})
finish(_tq)
s = P("qc1")
ok(s["step"] == "test" and s["status"] == "running" and s["steps"]["test"]["job"] == QCS[-1].id,
   f"test three xong phải chạy QC trong cùng bước: {s['step']} {s['status']}")
finish(QCS[-1])
s = P("qc1")
ok(s.get("qc_rounds") == 1 and s["step"] == "scenes" and s["status"] == "running",
   f"auto + lỗi QC nặng phải giao lại agent: {s['step']} {s['status']} {s.get('qc')}")
ok(LAUNCHED[-1].kind == "agent" and LAUNCHED[-1].params["name"] == "A", "chỉ agent có shot lỗi (A) được giao lại")
_bA = (_dq / "agents" / "brief_A.md").read_text(encoding="utf-8")
ok(_bA.splitlines()[0].startswith("# Task A") and pipeline.QC_BEGIN in _bA and "s02: t=4.50–5.50 [xuyên vật]" in _bA
   and "sát mép" not in _bA, f"brief A phải có mục QC FIX ngay sau tiêu đề, chỉ lỗi nặng: {_bA[:400]}")
ok(pipeline.QC_BEGIN not in (_dq / "agents" / "brief_B.md").read_text(encoding="utf-8"), "brief B không có lỗi")
ok(agents.brief_files(_bA.splitlines()[0]) == ["three/s01.tsx", "three/s02.tsx"], "tiêu đề brief vẫn đọc được")
finish(LAUNCHED[-1])  # agent sửa xong -> test lại
s = P("qc1")
ok(s["step"] == "test" and s["status"] == "running", f"sửa QC xong phải render test lại: {s['step']}")
ok(pipeline.QC_BEGIN not in (_dq / "agents" / "brief_A.md").read_text(encoding="utf-8"), "xong vòng sửa phải gỡ mục QC")
write_qc("qc1", {"s02": [{"kind": "cắt đầu", "serious": True, "t0": 5.0, "t1": 5.0, "n": 1, "msg": "đầu Tí bị cắt"}]})
_tq2 = LAUNCHED[-1]
ok(_tq2.kind == "test", "phải có job test mới")
finish(_tq2)
finish(QCS[-1])
s = P("qc1")
ok(s["step"] == "full" and any("QC còn 1 lỗi nặng" in w for w in s.get("warnings", [])),
   f"hết vòng sửa: auto chạy tiếp, ghi cảnh báo: {s['step']} {s.get('warnings')}")
# shot dựng lỗi: auto giao lại agent kèm lỗi biên dịch (thêm một vòng ngoài hạn mức QC), hết lượt mới dừng
studio.approve("qc1", "shots", False)
_sb = pipeline._new("idea", "x", "", 40, eng="three")
_sb.update(auto=True, test_failed=["s03"], qc_rounds=1,
           scenes={"order": ["A", "B"], "agents": {n: {"shots": sh, "status": "ok", "job": None, "error": None, "started": None, "ended": None, "note": None}
                                                   for n, sh in (("A", ["s01", "s02"]), ("B", ["s03"]))}})
pipeline._set(_sb, "approve_shots", "waiting")
pipeline._save("qc1", _sb)
__import__("projects").save_test_status("qc1", {"s03": {"status": "failed", "traceback": "s03.tsx:25:48 error TS2353: 'pose' does not exist"}})
pipeline._auto_gate("qc1", _sb)
s = P("qc1")
ok(s["step"] == "scenes" and s["qc_rounds"] == 2 and LAUNCHED[-1].params["name"] == "B", f"shot dựng lỗi phải giao lại đúng agent: {s['step']} {s['message']}")
ok("DOES NOT BUILD" in (_bb := (_dq / "agents" / "brief_B.md").read_text(encoding="utf-8")) and "TS2353" in _bb, "brief phải có lỗi biên dịch")
finish(LAUNCHED[-1])
_sb = pipeline._load("qc1")
_sb["test_failed"] = ["s03"]
pipeline._set(_sb, "approve_shots", "waiting")
pipeline._save("qc1", _sb)
pipeline._auto_gate("qc1", _sb)
ok(P("qc1")["status"] == "waiting" and "s03" in P("qc1")["message"], f"hết lượt sửa thì dừng chờ user: {P('qc1')['step']} {P('qc1')['status']} {P('qc1').get('qc_rounds')} {P('qc1')['message']}")
# QC hỏng không chặn quy trình; QC sạch thì không giao agent
studio.approve("qc1", "shots", False)
_sq2 = pipeline._new("idea", "x", "", 40, eng="three")
_sq2["auto"] = False
_sq2["scenes"] = _sq["scenes"]
_tq3 = fake_job("qc1", "test", None, lambda j: pipeline._test_end("qc1", j))
pipeline._set(_sq2, "test", "running", job=_tq3.id)
pipeline._save("qc1", _sq2)
finish(_tq3)
finish(QCS[-1], status="error", message="Lỗi (mã thoát 1)")
s = P("qc1")
ok(s["step"] == "approve_shots" and s["status"] == "waiting" and "QC lỗi" in s["message"], f"QC lỗi: {s['message']}")
raises(ProjectError, pipeline.qc_fix, "qc1")  # không có lỗi nặng để giao
ok(pipeline.qc_summary("qc1")["shots"] == {"s02": ["t=5.00 [cắt đầu] đầu Tí bị cắt"]}, "qc_summary sai")
# ghi chú của user ở tab Chấm hình được giao cho đúng agent, rồi xoá dấu chấm để chấm lại hình mới
studio.review("qc1", "s02", False, "cảnh này chỉ có một người,\nthêm người đuổi theo")
studio.review("qc1", "s03", True, "đẹp rồi")
ok(list(pipeline._user_notes("qc1")) == ["s02"], f"chỉ lấy shot chưa ưng: {pipeline._user_notes('qc1')}")
pipeline.qc_fix("qc1")
_bn = next(f for f in sorted((_dq / "agents").glob("brief_?.md")) if "WATCHED" in f.read_text(encoding="utf-8")).read_text(encoding="utf-8")
ok("- s02: THE USER WATCHED" in _bn and "một người, thêm người đuổi theo" in _bn and "s03: THE USER" not in _bn, "brief phải có ghi chú của user")
ok(P("qc1")["step"] == "scenes" and "s02" not in studio.state("qc1")["review"] and studio.state("qc1")["review"]["s03"]["ok"], "giao xong thì chấm lại s02")
finish(LAUNCHED[-1])
# project Blender: không chạy QC
ok(not hasattr(jobs, "_never") and jobs.start_qc is fake_qc, "fake qc")
raises(ProjectError, REAL_START_QC, "thu")

# ---------- thumbnail theo khổ video ----------
import io as _io  # noqa: E402

import thumbgen  # noqa: E402
from PIL import Image as _Im  # noqa: E402
ok(publish.thumb_shape(_dq) == "9:16", "Short: thumbnail dọc")
pipeline._write_story("qc1", length="long")
ok(publish.thumb_shape(_dq) == "16:9" and publish.info("qc1")["thumb_shape"] == "16:9", "tập dài: thumbnail ngang")
_b = _io.BytesIO()
_Im.new("RGB", (1024, 1024), (9, 9, 9)).save(_b, "PNG")
ok(thumbgen.to_png(_b.getvalue(), "16:9")[1] == (1024, 576) and thumbgen.to_png(_b.getvalue())[1] == (576, 1024),
   "to_png phải cắt đúng 16:9 / 9:16")
ok("HORIZONTAL 16:9" in thumbgen.TASK.format(kind="k", frame=thumbgen.SHAPES["16:9"][1], aspect="a", refs="r", request="q"),
   "prompt agy phải theo khổ ngang")

# ---------- xoá hẳn project ----------
import remove  # noqa: E402
from projects import ROBO_ROOT as _RR, STATE_ROOT as _SR  # noqa: E402
scaffold.create("xoa1")
state_dir("xoa1").mkdir(parents=True, exist_ok=True)
(state_dir("xoa1") / "ghi.txt").write_text("x", encoding="utf-8")
_ro = project_dir("xoa1") / "chidoc.txt"
_ro.write_text("x", encoding="utf-8")
os.chmod(_ro, 0o444)  # file chỉ-đọc cũng phải xoá được
_tj = Job(id="xj", project="xoa1", kind="test", params={})
_tj.status = "running"
jobs.JOBS[_tj.id] = _tj
raises(ProjectError, remove.remove, "xoa1")
ok(project_dir("xoa1").is_dir(), "project có job chạy không được xoá")
jobs.JOBS.pop(_tj.id)
pipeline._save("xoa1", {"status": "running", "step": "scenes"})
raises(ProjectError, remove.remove, "xoa1")
pipeline._save("xoa1", {"status": "done", "step": "publish"})
_r = remove.remove("xoa1")
ok(_r.get("deleted") and "warning" not in _r, f"xoá phải sạch: {_r}")
ok("xoa1" not in [x["name"] for x in list_projects()], "project đã xoá vẫn còn trong danh sách")
ok(not (_RR / "xoa1").exists() and not (_SR / "xoa1").exists(), "thư mục project/trạng thái phải mất")
ok(not list(_RR.glob(".xoa_*")) and not list(_SR.glob(".xoa_*")), "không được sót thư mục tạm .xoa_*")
raises(ProjectError, remove.remove, "xoa1")  # đã xoá rồi
raises(ProjectError, remove.remove, "mau")  # project mẫu được bảo vệ
raises(ProjectError, remove.remove, "../x")
raises(ProjectError, remove.remove, ".trash")

# ---------- tập dài đối thoại đa nhân vật + giá trị cuộc sống ----------
import series  # noqa: E402
import tts_worker  # noqa: E402

_DLG_OK = (
    "[KE] Cả nhà đang ăn cơm tối thì Tũn đặt đũa xuống.\n"
    "[TUN] Bố ơi, sao hôm qua bố bảo con không được nói dối?\n"
    "[BO] Ơ thì bố nói đúng mà, nói dối là không tốt!\n"
    "[TUN] Vậy sao hồi chiều bố nhờ con bảo ông Bảy là bố đi vắng?\n"
    "[ME] Cả bàn ăn bỗng im phăng phắc, chỉ nghe tiếng quạt quay.\n"
    "[BO] Khụ, cái đó là bố đang bận thật nên ngại ra cửa thôi!\n"
    "[ME] Nếu bố nói thật là bố đang bận thì ông Bảy đâu có giận.\n"
    "[BO] Ừ nhỉ, để mai bố sang xin lỗi ông Bảy đàng hoàng.\n"
)
ok(scripttext.has_speakers(_DLG_OK), "phải nhận ra kịch bản có nhãn [SPEAKER]")
ok(scripttext.parse_line("[NARRATOR] Xin chào.") == ("ke", "Xin chào."), "narrator chuẩn hoá thành ke")
ok("[BO]" not in scripttext.strip_speakers(_DLG_OK), "strip_speakers phải bỏ nhãn")
ok(scripttext.check(_DLG_OK, _DLG_OK, dialogue=True) == [], f"kịch bản đối thoại hợp lệ: {scripttext.check(_DLG_OK, _DLG_OK, dialogue=True)}")
# thiếu nhãn, ít hơn 2 nhân vật, quá nhiều [KE], lệch nhãn giữa 2 file
ok(scripttext.check("Không nhãn.\n[BO] Có nhãn.\n", "Không nhãn.\n[BO] Có nhãn.\n", dialogue=True), "thiếu nhãn phải báo lỗi")
ok(scripttext.check("[KE] Mở.\n[BO] Một.\n[BO] Hai.\n", "[KE] Mở.\n[BO] Một.\n[BO] Hai.\n", dialogue=True), "chỉ 1 nhân vật phải báo lỗi")
_TOO_MUCH_KE = "[KE] Một.\n[KE] Hai.\n[KE] Ba.\n[BO] Bốn.\n[ME] Năm.\n"
ok(any("[KE]" in e for e in scripttext.check(_TOO_MUCH_KE, _TOO_MUCH_KE, dialogue=True)), "quá 40% [KE] phải báo lỗi")
ok(scripttext.check("[BO] A.\n[ME] B.\n", "[BO] A.\n[TUN] B.\n", dialogue=True), "lệch nhãn giữa 2 file phải báo lỗi")

# series cast: voice / pitch / color hợp lệ và kiểm lỗi
_b_nt = series.load("nha_tun")
ok(_b_nt["cast"][0].get("voice") == "Minh Đức" and _b_nt["cast"][0].get("pitch") == -0.5
   and _b_nt["cast"][0].get("color") == "#74C0FC", "nha_tun có voice + pitch + color")
ok("[BO]" in series.block(_b_nt, 1, "WRITER"), "series block cho WRITER phải hiện nhãn [BO]")
_bad_cast = json.loads(json.dumps(_b_nt))
_bad_cast["cast"][0]["pitch"] = 12.0
raises(ProjectError, series.validate, _bad_cast, "nha_tun")
_bad_cast["cast"][0]["pitch"] = 0.0
_bad_cast["cast"][0]["color"] = "red"
raises(ProjectError, series.validate, _bad_cast, "nha_tun")

# chế độ đối thoại (opt-in): khi dialogue=False thì tập dài vẫn giữ nguyên khuôn cũ; khi dialogue=True thì dùng đối thoại + đạo đức
scaffold.create("dai_dlg")
_dd = project_dir("dai_dlg")
pipeline._save("dai_dlg", {"input": {"length": "long", "seconds": 210, "series": "nha_tun", "episode": 2, "dialogue": False}})
pipeline._write_story("dai_dlg", length="long", series="nha_tun", episode=2)
ok(not pipeline.is_dialogue("dai_dlg") and pipeline._dialogue_block("dai_dlg", pipeline.WRITER) == "",
   "không bật dialogue thì không được chèn _dialogue_block")
_s_plain = pipeline._new("ideas", "", pipeline.DEFAULT_MOOD, 210, series_name="nha_tun", episode=2, length="long", dialogue=False)
pipeline._save("dai_dlg", _s_plain)
pipeline._run_ideas("dai_dlg", _s_plain)
_bp_plain = (_dd / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("Thế giới ở chiều không gian này" in _bp_plain and "neu_thi_sao" in _bp_plain,
   "tắt dialogue thì autogen ý tưởng vẫn phải giữ khuôn cũ (neu_thi_sao)")

pipeline._save("dai_dlg", {"input": {"length": "long", "seconds": 210, "series": "nha_tun", "episode": 2, "dialogue": True}})
pipeline._write_story("dai_dlg", length="long", series="nha_tun", episode=2, dialogue=True)
ok(pipeline.is_dialogue("dai_dlg"), "is_dialogue phải True khi bật dialogue")
_bw = pipeline._dialogue_block("dai_dlg", pipeline.WRITER)
_bd = pipeline._dialogue_block("dai_dlg", pipeline.DIRECTOR)
ok("--dialogue" in _bw and "SHOW, NEVER PREACH" in _bw and "[BO]" in _bw, "WRITER đối thoại phải có quy tắc đối thoại + đạo đức")
ok("starts.json" in _bd and "do: \"talk\"" in _bd and "reverse-shot" in _bd, "DIRECTOR đối thoại phải có lip-sync + reverse-shot")
(_dd / "script.txt").write_text(_DLG_OK + "[CHU_QUAN] Mời cả nhà uống trà nhé!\n", encoding="utf-8")
_vdata = pipeline.write_voices("dai_dlg", pipeline.DEFAULT_VOICE)
ok((_dd / "voices.json").is_file() and "bo" in _vdata["speakers"] and "chu_quan" in _vdata["speakers"],
   f"write_voices thiếu nhân vật: {_vdata}")
ok(_vdata["speakers"]["tun"]["pitch"] == 2.5 and _vdata["speakers"]["ke"]["pitch"] == 0.0, "pitch từ series sai")

# tts_worker: tự phân biệt giọng/pitch cho nhân vật chưa khai báo
_vmap = {"ke": ("Trúc Ly", 0.0), "bo": ("Trúc Ly", -2.0)}
_v1, _p1 = tts_worker._resolve_speaker("bo", _vmap, "Trúc Ly", ["Trúc Ly"])
_v2, _p2 = tts_worker._resolve_speaker("chu_quan", _vmap, "Trúc Ly", ["Trúc Ly"])
ok((_v1, _p1) == ("Trúc Ly", -2.0) and _p2 != 0.0, f"resolve_speaker sai: {(_v1, _p1)} {(_v2, _p2)}")

# audio.colorize_captions: tô màu dòng nhân vật, giữ nguyên dòng [KE]
(_dd / "vieneu" / "starts.json").write_text(json.dumps({
    "total": 6.0,
    "starts": [[0.0, 2.0], [2.2, 4.0], [4.2, 5.8]],
    "speakers": ["ke", "tun", "bo"],
}), encoding="utf-8")
(_dd / "captions.ass").write_text(
    "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    "Dialogue: 0,0:00:00.20,0:00:01.80,Cap,,0,0,0,,{\\pos(480,450)}Mở đầu.\n"
    "Dialogue: 0,0:00:02.30,0:00:03.90,Cap,,0,0,0,,{\\pos(480,450)}Bố ơi!\n"
    "Dialogue: 0,0:00:04.30,0:00:05.70,Cap,,0,0,0,,{\\pos(480,450)}Ừ {\\c&H0000FF&}bố{\\c&HFFFFFF&} đây!\n",
    encoding="utf-8",
)
_n_col = audio.colorize_captions(_dd)
_ass_after = (_dd / "captions.ass").read_text(encoding="utf-8")
ok(_n_col == 2, f"phải tô màu đúng 2 dòng nhân vật, được {_n_col}")
ok("{\\c&H66E0FF&}Bố ơi!" in _ass_after and "{\\c&HFCC074&}Ừ " in _ass_after and "{\\c&HFCC074&} đây!" in _ass_after,
   f"màu phụ đề ASS sai:\n{_ass_after}")
ok("Cap,,0,0,0,,{\\pos(480,450)}Mở đầu." in _ass_after, "dòng [KE] không được đổi màu")

# autogen ý tưởng khi bật dialogue=True: dùng writer_ideas_long.md, bỏ luật neu_thi_sao / vòng lặp Shorts
_LONG_IDEAS = [
    {"title": f"Chuyện {i}", "premise": f"Mâu thuẫn {i}", "pitch": f"Đối thoại hài và bài học {i}.",
     "form": ["tinh_huong", "tinh_huong", "hanh_trinh", "thu_thach", "so_sanh"][i],
     "ending": ["am_ap", "hai_huoc", "dao_luat", "am_ap", "hai_huoc"][i],
     "setting": ["nha", "truong", "xom", "cho", "cong_vien"][i]}
    for i in range(5)
]
ok(len(pipeline.parse_ideas(json.dumps(_LONG_IDEAS), dialogue=True)) == 5, "parse_ideas đối thoại phải nhận 5 ý đời thường")
_bad_long = json.loads(json.dumps(_LONG_IDEAS))
_bad_long[0]["form"] = "neu_thi_sao"
e = raises(ValueError, pipeline.parse_ideas, json.dumps(_bad_long), (), "", False, True)
ok("neu_thi_sao" in e, f"chế độ đối thoại phải từ chối neu_thi_sao: {e}")
_s_long = pipeline._new("ideas", "", pipeline.DEFAULT_MOOD, 210, series_name="nha_tun", episode=2, length="long", dialogue=True)
pipeline._save("dai_dlg", _s_long)
pipeline._run_ideas("dai_dlg", _s_long)
_bl = (_dd / "agents" / "brief_WRITER.md").read_text(encoding="utf-8")
ok("SHOW, NEVER PREACH" in _bl and "tinh_huong" in _bl and "- neu_thi_sao:" not in _bl,
   "brief ý tưởng khi bật dialogue phải dùng writer_ideas_long.md và không ép neu_thi_sao")

print(f"OK {N} kiểm tra ({TMP})")
