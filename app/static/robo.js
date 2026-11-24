// Màn hình Roblox Studio (#/robo, #/robo/<project>): chấm hình, render full, ghép video cho robo-videos.
// Mọi lệnh đi qua /api/robo -> runner trên Windows host.
(() => {
  const API = "/api/robo";
  const TABS = [["shots", "Chấm hình"], ["full", "Render full"], ["compose", "Ghép"]];
  const KIND = { test: "Render test", full: "Render full", compose: "Ghép video" };
  const st = { project: "", info: null, tab: "shots", job: null, logNext: 0, pollTimer: 0, healthTimer: 0,
               detailAt: 0, selected: new Set(), active: false };
  let root;

  const el = (tag, attrs = {}, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "on") for (const [ev, fn] of Object.entries(v)) e.addEventListener(ev, fn);
      else if (k === "class") e.className = v;
      else if (v === true) e.setAttribute(k, "");
      else if (v !== false && v != null) e.setAttribute(k, v);
    }
    e.append(...kids.flat().filter((k) => k != null && k !== false));
    return e;
  };
  const q = (sel) => root.querySelector(sel);
  const fmtTime = (s) => s == null ? "–" : s < 60 ? `${Math.round(s)} giây` : `${Math.floor(s / 60)} phút ${Math.round(s % 60)} giây`;
  const fileUrl = (rootName, path, t) => `${API}/file/${rootName}/${st.project}/${path}?t=${t || Date.now()}`;

  async function api(path, opts = {}) {
    const res = await fetch(API + path, opts.body ? { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(opts.body) } : opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : res.statusText);
    return data;
  }
  const post = (path, body = {}) => api(path, { body });

  function say(msg, isErr = false) {
    const m = q("#robo-msg");
    if (!m) return;
    m.textContent = msg;
    m.classList.toggle("err", isErr);
  }

  // ---------- khung chính ----------
  function skeleton() {
    root.replaceChildren(
      el("div", { class: "robo-head" },
        el("h2", { id: "robo-heading" }, "Roblox Studio"),
        el("p", { class: "robo-health", id: "robo-health", role: "status" }, "Đang kiểm tra runner...")),
      el("div", { class: "robo-layout" },
        el("nav", { class: "robo-projects", "aria-label": "Project" },
          el("h3", {}, "Project"), el("ul", { id: "robo-plist" })),
        el("div", { class: "robo-main", id: "robo-main" },
          el("p", { class: "hint" }, "Chọn một project bên trái."))));
  }

  async function loadHealth() {
    const box = q("#robo-health");
    if (!box) return;
    try {
      const h = await api("/health");
      if (st.down) { st.down = false; reloadAll(); }  // runner vừa bật lại: nạp lại danh sách + project
      const proxyOk = h.proxy_status === 200;
      box.replaceChildren(
        el("span", { class: "dot ok" }), " Runner đang chạy ",
        el("span", { class: `dot ${proxyOk ? "ok" : "bad"}` }),
        ` Proxy 8317: ${proxyOk ? "ok" : h.proxy_status ? `lỗi ${h.proxy_status}` : "không kết nối"}`,
        h.has_proxy_key ? "" : " (runner không có CLIPROXY_API_KEY)",
        h.blender ? "" : el("span", { class: "err" }, " · Không thấy blender.exe"),
        h.running.length ? ` · Đang chạy: ${h.running.map((j) => `${KIND[j.kind]} ${j.project}`).join(", ")}` : "");
    } catch (e) {
      st.down = true;
      box.replaceChildren(el("span", { class: "dot bad" }), " ", e.message);
    }
  }

  async function reloadAll() {
    await loadProjects();
    if (!st.project) return;
    await loadDetail();
    if (!st.job) attachRunningJob();
  }

  async function loadProjects() {
    const ul = q("#robo-plist");
    try {
      const items = await api("/projects");
      ul.replaceChildren(...items.map((p) => el("li", {},
        el("a", { href: `#/robo/${p.name}`, "aria-current": p.name === st.project ? "page" : false },
          el("strong", {}, p.name),
          el("small", {}, `${p.shots} shot · ${p.duration ?? "?"} s · ${p.frames}/${p.total_frames ?? "?"} khung${p.has_mp4 ? " · có mp4" : ""}`)))));
      if (!items.length) ul.replaceChildren(el("li", { class: "hint" }, "Không có project nào có build2.py"));
    } catch (e) {
      st.down = true;
      ul.replaceChildren(el("li", { class: "err" }, e.message));
    }
  }

  // ---------- project ----------
  async function loadDetail() {
    if (!st.project) return;
    st.detailAt = Date.now();
    try {
      st.info = await api(`/projects/${st.project}`);
      renderProject();
    } catch (e) {
      q("#robo-main").replaceChildren(el("p", { class: "err" }, e.message));
    }
  }

  function renderProject() {
    const i = st.info;
    const main = q("#robo-main");
    const tabs = el("div", { class: "robo-tabs", role: "tablist" }, TABS.map(([id, label]) =>
      el("button", { type: "button", role: "tab", class: "secondary", "aria-selected": String(st.tab === id),
        on: { click: () => { st.tab = id; renderProject(); } } }, label)));
    main.replaceChildren(
      el("h3", { class: "robo-title" }, i.name),
      el("p", { class: "hint" }, `${i.shots} shot · ${i.duration ?? "?"} s · khung thật (frames/) ${i.frames}/${i.total_frames ?? "?"}`,
        ` · bản xem thử ${i.preview_frames}/${i.total_frames ?? "?"} · âm thanh: ${i.audio ?? "chưa có"}`,
        ` · phụ đề: ${i.captions ? "có" : "chưa có"}`),
      jobBox(),
      el("p", { id: "robo-msg", class: "hint", role: "status" }),
      tabs,
      el("div", { role: "tabpanel", class: "robo-panel" },
        st.tab === "shots" ? shotsTab() : st.tab === "full" ? fullTab() : composeTab()));
    renderJob();
  }

  const resInput = (id, val, label) => el("label", { class: "inline" }, label,
    el("input", { type: "number", id, min: 10, max: 100, step: 5, value: val }));
  const num = (id) => Number(q(`#${id}`).value);

  function shotsTab() {
    const i = st.info;
    const failed = i.shot_list.filter((s) => s.status === "failed").length;
    const grid = el("ul", { class: "shot-grid" }, i.shot_list.map((s) => {
      const img = s.image;
      const cb = el("input", { type: "checkbox", "aria-label": `Chọn ${s.shot}`, checked: st.selected.has(s.shot),
        on: { change: (e) => { e.target.checked ? st.selected.add(s.shot) : st.selected.delete(s.shot); } } });
      return el("li", { class: `shot ${s.status === "failed" ? "failed" : ""}` },
        img ? el("a", { href: fileUrl(img.root, img.path, img.mtime), target: "_blank" },
          el("img", { src: fileUrl(img.root, img.path, img.mtime), alt: `Ảnh test ${s.shot}`, loading: "lazy" }))
          : el("div", { class: "noimg" }, "Chưa có ảnh"),
        el("div", { class: "shot-bar" },
          el("label", {}, cb, ` ${s.shot}`),
          s.status === "failed" ? el("span", { class: "badge bad" }, "FAILED") : s.status === "ok" ? el("span", { class: "badge ok" }, "OK") : null,
          el("button", { type: "button", class: "small secondary", on: { click: () => runTest([s.shot]) } }, "Render lại")),
        img ? el("small", { class: "hint" }, `${img.root === "state" ? "studio" : img.path.split("/")[0]} · ${new Date(img.mtime * 1000).toLocaleString("vi-VN")}`) : null,
        s.status === "failed" ? el("details", {}, el("summary", {}, "Traceback"), el("pre", {}, s.traceback || "(không có)")) : null);
    }));
    return [
      el("div", { class: "actions" },
        resInput("robo-test-res", 40, "Độ phân giải %"),
        el("button", { type: "button", on: { click: () => runTest([]) } }, "Test tất cả"),
        el("button", { type: "button", class: "secondary", on: { click: () => {
          if (!st.selected.size) return say("Chưa chọn shot nào", true);
          runTest([...st.selected].sort());
        } } }, "Test shot đã chọn"),
        el("button", { type: "button", class: "secondary", on: { click: makeSheet } }, "Tạo contact sheet")),
      el("p", { class: "hint" }, failed ? `${failed} shot lỗi ở lần test gần nhất.` : "",
        " Ảnh lấy bản mới nhất trong: test của studio, review/, agents/out_*/."),
      i.sheet ? el("details", { class: "sheet" }, el("summary", {}, "Contact sheet"),
        el("img", { src: `${API}/file/state/${st.project}/sheet.jpg?t=${i.sheet}`, alt: "Contact sheet các shot" })) : null,
      grid];
  }

  async function runTest(shots) {
    try {
      startJob(await post(`/projects/${st.project}/render/test`, { shots, res: num("robo-test-res") }));
      say(shots.length ? `Đang render test ${shots.join(", ")}` : "Đang render test tất cả shot");
    } catch (e) { say(e.message, true); }
  }

  async function makeSheet() {
    say("Đang ghép contact sheet...");
    try {
      const r = await post(`/projects/${st.project}/sheet`);
      say(`Đã tạo contact sheet ${r.count} shot`);
      await loadDetail();
      const d = q(".sheet");
      if (d) d.open = true;
    } catch (e) { say(e.message, true); }
  }

  function fullTab() {
    const i = st.info;
    const latest = i.latest_preview_frame || i.latest_frame;
    return [
      el("div", { class: "actions" },
        el("label", { class: "inline" }, "Ghi khung vào",
          el("select", { id: "robo-full-src" },
            el("option", { value: "preview" }, "Bản xem thử (output/robo, không đụng frames/)"),
            el("option", { value: "frames" }, "frames/ của project (bản thật)"))),
        resInput("robo-full-res", 100, "Độ phân giải %"),
        el("button", { type: "button", on: { click: runFull } }, "Render full")),
      el("p", { class: "hint" }, "Render chạy Blender nền (-b --factory-startup), không đụng Blender đang mở. Mỗi lúc chỉ một lần render."),
      el("div", { class: "frames-row" },
        i.latest_frame ? el("figure", {}, el("figcaption", {}, `frames/ khung mới nhất: ${i.latest_frame}`),
          el("img", { class: "frame", src: fileUrl("robo", `frames/${i.latest_frame}`, st.detailAt), alt: "Khung mới nhất trong frames/" })) : null,
        i.latest_preview_frame ? el("figure", {}, el("figcaption", {}, `Bản xem thử khung mới nhất: ${i.latest_preview_frame}`),
          el("img", { class: "frame", src: fileUrl("state", `frames_preview/${i.latest_preview_frame}`, st.detailAt), alt: "Khung mới nhất của bản xem thử" })) : null,
        latest ? null : el("p", { class: "hint" }, "Chưa có khung nào."))];
  }

  async function runFull() {
    const source = q("#robo-full-src").value;
    if (source === "frames" && !confirm(`Render vào frames/ của ${st.project}? Khung cũ cùng số sẽ bị ghi đè.`)) return;
    try {
      startJob(await post(`/projects/${st.project}/render/full`, { source, res: num("robo-full-res") }));
      say("Đã bắt đầu render full");
    } catch (e) { say(e.message, true); }
  }

  function composeTab() {
    const i = st.info;
    const videos = [];
    if (i.preview_mp4) videos.push(["Bản xem thử (preview.mp4)", `${API}/file/state/${st.project}/preview.mp4?t=${i.preview_mp4}`]);
    if (i.mp4) videos.push([`${i.name}.mp4`, `${API}/file/robo/${st.project}/${i.name}.mp4?t=${i.mp4}`]);
    return [
      el("div", { class: "actions" },
        el("label", { class: "inline" }, "Nguồn khung",
          el("select", { id: "robo-comp-src" },
            el("option", { value: "frames" }, `frames/ (${i.frames}/${i.total_frames ?? "?"}) → ${i.name}.mp4`),
            el("option", { value: "preview", selected: !i.frames }, `bản xem thử (${i.preview_frames}/${i.total_frames ?? "?"}) → preview.mp4`))),
        el("label", { class: "inline check" }, el("input", { type: "checkbox", id: "robo-comp-force" }), "Ghép cả khi thiếu khung"),
        el("button", { type: "button", on: { click: runCompose } }, "Ghép video")),
      el("p", { class: "hint" }, `Âm thanh: ${i.audio ?? "không có (video câm)"} · phụ đề captions.ass: ${i.captions ? "có" : "không"}`),
      videos.length ? el("div", { class: "videos" }, videos.map(([label, src]) =>
        el("figure", {}, el("figcaption", {}, label, " ", el("a", { href: src, download: "" }, "Tải")),
          el("video", { src, controls: true, preload: "metadata" }))))
        : el("p", { class: "hint" }, "Chưa có video ghép.")];
  }

  async function runCompose() {
    const source = q("#robo-comp-src").value;
    if (source === "frames" && st.info.mp4 && !confirm(`Ghi đè ${st.info.name}.mp4?`)) return;
    try {
      startJob(await post(`/projects/${st.project}/compose`, { source, force: q("#robo-comp-force").checked }));
      say("Đang ghép video");
    } catch (e) { say(e.message, true); }
  }

  // ---------- job ----------
  function jobBox() {
    return el("section", { class: "robo-job", id: "robo-job", hidden: true, "aria-live": "polite" },
      el("div", { class: "job-head" }, el("strong", { id: "job-title" }), el("span", { id: "job-msg" }),
        el("button", { type: "button", class: "small secondary", id: "job-cancel", on: { click: cancelJob } }, "Hủy")),
      el("div", { class: "bar" }, el("div", { id: "job-bar" })),
      el("p", { class: "hint", id: "job-stats" }),
      el("details", {}, el("summary", {}, "Log"), el("pre", { id: "job-log", class: "log" })));
  }

  function renderJob() {
    const j = st.job, box = q("#robo-job");
    if (!box) return;
    box.hidden = !j;
    if (!j) return;
    q("#job-title").textContent = `${KIND[j.kind]} · `;
    q("#job-msg").textContent = j.message;
    q("#job-msg").classList.toggle("err", j.status === "error");
    q("#job-cancel").hidden = j.status !== "running";
    q("#job-bar").style.width = `${Math.round(j.progress * 100)}%`;
    const unit = j.kind === "test" ? "shot" : "khung";
    const parts = [`${j.done}/${j.total} ${unit} (${Math.round(j.progress * 100)}%)`];
    if (j.fps) parts.push(j.kind === "test" ? `${(1 / j.fps).toFixed(0)} giây/shot` : `${j.fps.toFixed(2)} ${unit}/giây`);
    if (j.status === "running") parts.push(`còn khoảng ${fmtTime(j.eta)}`);
    parts.push(`đã chạy ${fmtTime((j.ended || Date.now() / 1000) - j.started)}`);
    if (Object.keys(j.failed || {}).length) parts.push(`lỗi: ${Object.keys(j.failed).join(", ")}`);
    q("#job-stats").textContent = parts.join(" · ");
  }

  function appendLog(lines) {
    const pre = q("#job-log");
    if (!pre || !lines.length) return;
    const atEnd = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 20;
    pre.textContent = (pre.textContent + lines.join("\n") + "\n").split("\n").slice(-400).join("\n");
    if (atEnd) pre.scrollTop = pre.scrollHeight;
  }

  function startJob(job) {
    st.job = job; st.logNext = 0;
    const pre = q("#job-log");
    if (pre) pre.textContent = "";
    renderJob();
    schedulePoll(300);
  }

  function schedulePoll(ms) {
    clearTimeout(st.pollTimer);
    st.pollTimer = setTimeout(pollJob, ms);
  }

  async function pollJob() {
    if (!st.active || !st.job) return;
    const id = st.job.id;
    try {
      const j = await api(`/jobs/${id}?since=${st.logNext}`);
      if (!st.job || st.job.id !== id) return;
      st.job = j; st.logNext = j.log_next;
      appendLog(j.log);
      renderJob();
      if (j.status !== "running") { loadDetail(); loadProjects(); loadHealth(); return; }
      // ảnh khung mới nhất / ảnh shot vừa render: tải lại chi tiết mỗi 5 giây
      if (Date.now() - st.detailAt > 5000 && j.project === st.project) {
        const log = q("#job-log")?.textContent, open = q("#robo-job details")?.open;
        await loadDetail();
        q("#job-log").textContent = log || "";
        if (open) q("#robo-job details").open = true;
      }
    } catch (e) { say(e.message, true); }
    schedulePoll(1500);
  }

  async function cancelJob() {
    if (!st.job || !confirm("Hủy job đang chạy?")) return;
    try { st.job = await post(`/jobs/${st.job.id}/cancel`); renderJob(); } catch (e) { say(e.message, true); }
  }

  async function attachRunningJob() {
    try {
      const list = await api(`/jobs?project=${st.project}`);
      const j = list.find((x) => x.status === "running") || list[0];
      if (j) startJob(j);
    } catch { /* runner chưa bật: đã báo ở dòng health */ }
  }

  // ---------- vào/ra màn hình ----------
  async function open(project) {
    root = document.getElementById("robo-view");
    if (!st.active || !root.firstChild) skeleton();
    if (!st.active) {
      st.active = true;
      loadHealth();
      st.healthTimer = setInterval(loadHealth, 15000);
    }
    const changed = project !== st.project;
    st.project = project;
    await loadProjects();
    if (!project) { q("#robo-main").replaceChildren(el("p", { class: "hint" }, "Chọn một project bên trái.")); return; }
    if (changed) { st.job = null; st.selected.clear(); clearTimeout(st.pollTimer); }
    await loadDetail();
    if (changed) attachRunningJob();
  }

  function close() {
    if (!st.active) return;
    st.active = false;
    clearInterval(st.healthTimer);
    clearTimeout(st.pollTimer);
  }

  window.roboStudio = { open, close };
})();
