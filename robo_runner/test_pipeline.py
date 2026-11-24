"""Test offline GĐ6a+b: scaffold, scripttext, máy trạng thái pipeline (job giả, không gọi agent/VieNeu thật).

Chạy: python robo_runner/test_pipeline.py — mọi thứ ghi vào thư mục tạm (ROBO_ROOT / ROBO_STATE_DIR riêng).
"""

import json
import os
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
    "lib.py": "# lib\n", "build2.py": "import lib\nDUR = 62.9  # old\nFPS = 30\n",
    "make_captions.py": "KEY = {'abc', 'xyz'}\nprint(KEY)\n", "shots/__init__.py": "",
    "shots/kit_b.py": "# kit\n", "shots/s01.py": "# shot riêng, không được chép\n",
    "agents/run_agent.sh": "#!/bin/sh\n", "agents/API.md": "# api\n", "agents/brief_A.md": "# brief cũ\n",
    "agents/brief_common.md": "# common cũ\n", "shotlist.md": "| 1 | cũ |\n", "shots/s02.py": "#\n", "shots/s03.py": "#\n",
    "vieneu/fit.py": "# fit\n", "fonts/a.ttf": "f", "script.txt": "Kịch bản cũ.\n",
}.items():
    (MAU / rel).parent.mkdir(parents=True, exist_ok=True)
    (MAU / rel).write_text(text, encoding="utf-8")
(TMP / "state").mkdir()

import agents  # noqa: E402
import jobs  # noqa: E402
import pipeline  # noqa: E402
import scaffold  # noqa: E402
import scripttext  # noqa: E402
import tts  # noqa: E402
from jobs import Busy, Job  # noqa: E402
from projects import ProjectError, project_dir  # noqa: E402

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
ok((d / "vieneu" / "trucly").is_dir(), "thiếu vieneu/trucly")
raises(ProjectError, scaffold.create, "thu")
raises(ProjectError, scaffold.create, "Bad-Name")
raises(ProjectError, scaffold.create, "../x")
ok(not list((TMP / "videos").glob(".*scaffold.tmp")), "còn thư mục tạm")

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


agents.start_agent = lambda project, name, tries, after=None: fake_job(project, "agent", name, after)
tts.start = lambda project, on_end=None: fake_job(project, "tts", None, on_end)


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
raises(ProjectError, pipeline.start, "thu", "suggest", "", "", 20)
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
IDEAS = [{"title": f"Ý {i}", "premise": f"Nếu {i} thì sao?", "pitch": "Luật lạ. Hài. Twist."} for i in range(5)]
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

# chọn ý tưởng
raises(ProjectError, pipeline.pick, "thu", 7, "")
pipeline.pick("thu", 2, "")
s = P()
ok(s["step"] == "script" and s["status"] == "running" and "Nếu 2 thì sao?" in s["idea"], "pick -> script")
ok("Nếu 2 thì sao?" in (d / "idea.md").read_text(encoding="utf-8"), "idea.md chưa ghi")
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
ok(brief.startswith("# Task DIRECTOR") and "shots/kit_b.py" in brief, "brief DIRECTOR sai tiêu đề/kit")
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


def limited(project, name, tries, after=None):
    live = [j for j in RUNNING if j.status == "running"]
    if len(live) >= 2:
        raise Busy("Đã có 2 agent đang chạy")
    j = real_fake(project, name, tries, after)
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
ok(studio.state("thu")["approvals"]["script"]["valid"], "duyệt kịch bản mất sau khi DIRECTOR ghi shotlist")

ja, jb = RUNNING[0], RUNNING[1]
for x in ("s01", "s02"):
    (d / "shots" / f"{x}.py").write_text("#\n", encoding="utf-8")
finish(ja)
st = {x["name"]: x["status"] for x in pipeline.view("thu")["scenes"]}
ok(st == {"A": "ok", "B": "running", "C": "running"}, f"A xong không chạy C: {st}")
jc = RUNNING[2]
finish(jb)  # B xong nhưng không ghi s03/s04 -> failed
st = {x["name"]: x["status"] for x in pipeline.view("thu")["scenes"]}
ok(st["B"] == "failed", "agent thiếu file shot không bị lỗi")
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
pipeline.retry("thu")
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
pipeline.approve_shots("thu")
s = P()
ok(s["steps"]["approve_shots"]["status"] == "ok" and s["step"] == "full" and s["status"] == "paused",
   "duyệt hình -> paused ở full")
raises(ProjectError, pipeline.approve_shots, "thu")
time.sleep(0.02)
(d / "shots" / "s03.py").write_text("# sửa\n", encoding="utf-8")
s = P()
ok(s["step"] == "approve_shots" and s["status"] == "waiting", "sửa shot sau duyệt không mất duyệt hình")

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

print(f"OK {N} kiểm tra ({TMP})")
