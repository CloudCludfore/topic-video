// Màn hình Robo Videos (#/robo, #/robo/<project>): chấm hình, render full, ghép video cho robo-videos.
// Mọi lệnh đi qua /api/robo -> runner trên Windows host.
(() => {
  const API = "/api/robo";
  const TABS = [["flow", "Quy trình"], ["script", "Kịch bản"], ["shots", "Chấm hình"], ["agents", "Agent"], ["full", "Render full"], ["audio", "Âm thanh"], ["compose", "Ghép"], ["publish", "Đăng"]];
  const KIND = { tts: "Tạo giọng", test: "Render test", qc: "Kiểm chất lượng (QC)", full: "Render full", compose: "Ghép video", agent: "Agent", audio: "Âm thanh", bake: "Nướng bối cảnh" };
  const LOG_ICON = { use: "▸", err: "✗", text: "»", api: "⚠", session: "" };
  const st = { project: "", info: null, tab: "shots", job: null, logNext: 0, pollTimer: 0, healthTimer: 0,
               detailAt: 0, selected: new Set(), active: false,
               agents: null, agentSel: "", alog: null, agentTimer: 0, agentListAt: 0, tries: {},
               files: {}, briefEdit: "", audio: null, pub: null, flow: null, flowTimer: 0,
               projects: [], pQuery: "", inspMode: "auto",
               sideCollapsed: (() => { try { return localStorage.getItem("robo_side_collapsed") === "1"; } catch { return false; } })() };
  const newFlow = () => ({ view: null, sig: "", draft: { mode: "suggest", text: "", mood: "", seconds: 40, note: "", vibe: "", avoid: "", series: "", length: "short", engine: "blender", voice: "Trúc Ly", dialogue: false }, pickIdx: null, pickText: "" });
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
    const res = await fetch(API + path, opts.body ? { method: opts.method || "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(opts.body) } : opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(data.detail ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : res.statusText);
      err.status = res.status;
      throw err;
    }
    return data;
  }
  const post = (path, body = {}) => api(path, { body });

  // Hộp xác nhận vẽ trong trang thay cho window.confirm/alert: trình duyệt tích hợp của app không có confirm(),
  // gọi nó ném lỗi ngầm nên nút bấm "không chạy gì". ok=false -> chỉ có nút OK (thay alert).
  function ask(msg, ok = true) {
    return new Promise((resolve) => {
      const dlg = el("dialog", { class: "robo-ask" },
        el("p", { style: "white-space: pre-wrap; max-width: 34rem" }, msg),
        el("div", { class: "actions" },
          el("button", { type: "button", on: { click: () => dlg.close("ok") } }, "OK"),
          ok ? el("button", { type: "button", class: "secondary", on: { click: () => dlg.close("") } }, "Hủy") : null));
      dlg.addEventListener("close", () => { dlg.remove(); resolve(dlg.returnValue === "ok"); });
      document.body.append(dlg);
      dlg.showModal();
      dlg.querySelector("button").focus();
    });
  }

  function say(msg, isErr = false) {
    const m = q("#robo-msg");
    if (!m) return;
    m.textContent = msg;
    m.classList.toggle("err", isErr);
  }

  // ---------- khung chính (NLE 3-Pane) ----------
  function toggleSidebar(force) {
    st.sideCollapsed = typeof force === "boolean" ? force : !st.sideCollapsed;
    try { localStorage.setItem("robo_side_collapsed", st.sideCollapsed ? "1" : "0"); } catch { /* ignore */ }
    const lay = q(".robo-layout");
    if (lay) lay.classList.toggle("side-collapsed", st.sideCollapsed);
    const btn = q("#robo-side-toggle");
    if (btn) {
      btn.textContent = st.sideCollapsed ? "▶ Project" : "◀";
      btn.title = st.sideCollapsed ? "Mở danh sách project" : "Thu gọn danh sách project";
      btn.setAttribute("aria-expanded", String(!st.sideCollapsed));
    }
  }

  function hideInspector() {
    const insp = q("#robo-inspector");
    if (insp) { insp.hidden = true; insp.replaceChildren(); }
    q(".robo-layout")?.classList.remove("has-inspector");
  }

  function skeleton() {
    root.replaceChildren(
      el("div", { class: "robo-head" },
        el("div", { class: "robo-head-left" },
          el("button", { type: "button", id: "robo-side-toggle", class: "small secondary robo-side-btn",
            title: st.sideCollapsed ? "Mở danh sách project" : "Thu gọn danh sách project",
            "aria-expanded": String(!st.sideCollapsed),
            on: { click: () => toggleSidebar() } }, st.sideCollapsed ? "▶ Project" : "◀"),
          el("h2", { id: "robo-heading" }, "Robo Videos")),
        el("p", { class: "robo-health", id: "robo-health", role: "status" }, "Đang kiểm tra runner...")),
      el("div", { class: `robo-layout${st.sideCollapsed ? " side-collapsed" : ""}` },
        el("nav", { class: "robo-projects", "aria-label": "Project" },
          el("div", { class: "robo-proj-head" },
            el("h3", {}, "Project"),
            el("button", { type: "button", class: "small secondary robo-proj-hide", title: "Thu gọn",
              on: { click: () => toggleSidebar(true) } }, "◀")),
          el("div", { class: "robo-proj-actions" },
            el("button", { type: "button", class: "small", on: { click: newProject } }, "+ Video mới"),
            el("button", { type: "button", class: "small secondary", on: { click: openSeries } }, "Series"),
            el("button", { type: "button", class: "small secondary", on: { click: openKho } }, "Kho")),
          el("input", { type: "search", id: "robo-psearch", class: "robo-psearch", placeholder: "Tìm project...",
            value: st.pQuery, "aria-label": "Tìm project",
            on: { input: (e) => { st.pQuery = e.target.value; renderProjectList(); } } }),
          el("ul", { id: "robo-plist" })),
        el("div", { class: "robo-main", id: "robo-main" },
          el("p", { class: "hint" }, "Chọn một project bên trái.")),
        el("aside", { class: "robo-inspector", id: "robo-inspector", hidden: true, "aria-label": "Live Inspector" })));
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
      box.replaceChildren(el("span", { class: "dot bad" }), " ", e.message,
        el("br"), "Chạy runner trên Windows (PowerShell): ",
        el("code", {}, "powershell -NoProfile -ExecutionPolicy Bypass -File E:\\Projects\\topic-video\\robo_runner\\start.ps1"),
        " — để cửa sổ mở; trang tự nhận khi runner bật.");
    }
  }

  async function reloadAll() {
    await loadProjects();
    if (!st.project) return;
    await loadDetail();
    if (!st.job) attachRunningJob();
  }

  function projThumb(p) {
    const cands = p.thumb
      ? [`${API}/file/${p.thumb.root}/${p.name}/${p.thumb.path}?t=${p.thumb.mtime || ""}`]
      : [
          `${API}/file/robo/${p.name}/thumb/thumbnail.png`,
          `${API}/file/robo/${p.name}/thumb/ref_1.jpg`,
          `${API}/file/state/${p.name}/test/test_s01.png`,
          `${API}/file/robo/${p.name}/review/test_s01.png`,
          `${API}/file/state/${p.name}/sheet.jpg`,
        ];
    const wrap = el("div", { class: "proj-thumb" },
      el("span", { class: `p-dot ${p.has_mp4 ? "ok" : p.shots ? "warn" : ""}`, title: p.has_mp4 ? "Đã có MP4" : p.shots ? "Đang dựng" : "Mới tạo" }));
    let idx = 0;
    const img = el("img", { src: cands[0], alt: "", loading: "lazy" });
    img.addEventListener("error", () => {
      idx += 1;
      if (idx < cands.length) img.src = cands[idx];
      else { img.remove(); wrap.classList.add("empty"); wrap.append(el("span", { class: "proj-thumb-ph" }, "▶")); }
    });
    wrap.prepend(img);
    return wrap;
  }

  function renderProjectList() {
    const ul = q("#robo-plist");
    if (!ul) return;
    const kw = (st.pQuery || "").trim().toLowerCase();
    const items = kw ? st.projects.filter((p) => (p.title || "").toLowerCase().includes(kw) || p.name.toLowerCase().includes(kw)) : st.projects;
    if (!items.length) {
      ul.replaceChildren(el("li", { class: "hint" }, st.projects.length ? "Không tìm thấy project phù hợp." : "Không có project nào có build2.py"));
      return;
    }
    ul.replaceChildren(...items.map((p) => el("li", {},
      el("a", { href: `#/robo/${p.name}`, "aria-current": p.name === st.project ? "page" : false },
        projThumb(p),
        el("div", { class: "proj-meta" },
          el("strong", {}, p.title || p.name),
          el("small", {}, `${p.shots} shot · ${p.duration ?? "?"}s${p.has_mp4 ? " · MP4" : ""}`))),
      el("button", { type: "button", class: "robo-del", title: `Xoá ${p.name}`, "aria-label": `Xoá ${p.title || p.name}`,
        on: { click: () => deleteProject(p) } }, "🗑"))));
  }

  async function loadProjects() {
    const ul = q("#robo-plist");
    try {
      st.projects = await api("/projects");
      renderProjectList();
    } catch (e) {
      st.down = true;
      ul.replaceChildren(el("li", { class: "err" }, e.message));
    }
  }

  async function deleteProject(p) {
    if (!await ask(`XOÁ HẲN video "${p.title || p.name}" (${p.name})?\n\n`
      + "Cả thư mục project (kịch bản, khung hình, âm thanh, mp4) bị xoá vĩnh viễn, KHÔNG lấy lại được.")) return;
    try {
      const r = await api(`/projects/${encodeURIComponent(p.name)}`, { method: "DELETE" });
      if (r.warning) await ask(`Đã xoá ${p.name}, nhưng: ${r.warning}`, false);
      if (st.project === p.name) { location.hash = "#/robo"; return; }  // open("") sẽ nạp lại danh sách
      await loadProjects();
    } catch (e) {
      await ask(e.message, false);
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

  function renderInspector() {
    const insp = q("#robo-inspector"), i = st.info;
    if (!insp || !i) return;
    insp.hidden = false;
    q(".robo-layout")?.classList.add("has-inspector");

    const sources = [];
    if (i.mp4) sources.push({ id: "mp4", label: "MP4", kind: "video", src: `${API}/file/robo/${st.project}/${i.name}.mp4?t=${i.mp4}` });
    if (i.preview_mp4) sources.push({ id: "preview", label: "Preview", kind: "video", src: `${API}/file/state/${st.project}/preview.mp4?t=${i.preview_mp4}` });
    const firstShot = (i.shot_list || []).find((s) => s.image);
    if (i.latest_preview_frame) sources.push({ id: "frame", label: "Frame", kind: "img", src: fileUrl("state", `frames_preview/${i.latest_preview_frame}`, st.detailAt) });
    else if (i.latest_frame) sources.push({ id: "frame", label: "Frame", kind: "img", src: fileUrl("robo", `frames/${i.latest_frame}`, st.detailAt) });
    else if (firstShot) sources.push({ id: "shot", label: firstShot.shot, kind: "img", src: fileUrl(firstShot.image.root, firstShot.image.path, firstShot.image.mtime) });
    if (i.sheet) sources.push({ id: "sheet", label: "Sheet", kind: "sheet", src: `${API}/file/state/${st.project}/sheet.jpg?t=${i.sheet}` });

    const cur = sources.find((s) => s.id === st.inspMode) || sources[0] || null;
    const rv = i.studio?.review || {};
    const nOk = (i.shot_list || []).filter((s) => rv[s.shot]?.ok === true).length;
    const hasFrames = i.frames || i.preview_frames;

    const stage = cur
      ? cur.kind === "video"
        ? el("video", { class: "insp-media", src: cur.src, controls: true, preload: "metadata" })
        : el("a", { href: cur.src, target: "_blank", class: "insp-media-link", title: "Mở ảnh kích thước đầy đủ" },
            el("img", { class: `insp-media${cur.kind === "sheet" ? " is-sheet" : ""}`, src: cur.src, alt: `Preview ${i.name}` }))
      : el("div", { class: "insp-empty" }, el("span", {}, "NO SIGNAL"), el("small", {}, "Chưa có video hoặc khung hình"));

    insp.replaceChildren(
      el("div", { class: "insp-head" },
        el("span", { class: "insp-kicker" }, "LIVE INSPECTOR"),
        sources.length > 1
          ? el("div", { class: "insp-modes" }, sources.map((s) =>
              el("button", { type: "button", class: `insp-mode${cur?.id === s.id ? " on" : ""}`,
                on: { click: () => { st.inspMode = s.id; renderInspector(); renderJob(); } } }, s.label)))
          : cur?.kind === "video"
            ? el("a", { class: "insp-dl", href: cur.src, download: "" }, "Tải MP4")
            : null),
      el("div", { class: "insp-stage" }, stage),
      el("div", { class: "insp-kpis" },
        el("div", { class: `insp-kpi${i.shots && nOk === i.shots ? " kpi-ok" : ""}` },
          el("strong", {}, String(i.shots ?? 0)),
          el("span", {}, "SHOTS"),
          el("small", {}, nOk ? `${nOk}/${i.shots} OK` : `${i.total_frames ?? "?"} fr`)),
        el("div", { class: "insp-kpi kpi-info" },
          el("strong", {}, i.duration != null ? `${i.duration}s` : "–"),
          el("span", {}, "THỜI LƯỢNG"),
          el("small", {}, hasFrames ? `${hasFrames}/${i.total_frames ?? "?"} fr` : (i.frames_small ? "đã dọn PNG" : "chưa render"))),
        el("div", { class: `insp-kpi${i.audio ? " kpi-ok" : ""}` },
          el("strong", {}, i.audio ? "MIX ✓" : "CHƯA"),
          el("span", {}, "ÂM THANH"),
          el("small", {}, `Phụ đề: ${i.captions ? "có" : "chưa"}`)),
        el("div", { class: `insp-kpi${i.mp4 ? " kpi-ok" : i.preview_mp4 ? " kpi-warn" : ""}` },
          el("strong", {}, i.mp4 ? "MP4 ✓" : i.preview_mp4 ? "PREVIEW" : "CHƯA"),
          el("span", {}, "ĐẦU RA"),
          el("small", {}, i.mp4 ? "sẵn sàng đăng" : "chưa ghép"))),
      jobBox(),
      el("div", { class: "insp-idle", id: "insp-idle" },
        el("span", { class: "dot ok" }), " Sẵn sàng · Không có job đang chạy"));
  }

  function renderProject() {
    const i = st.info;
    const main = q("#robo-main");
    const tabs = el("div", { class: "robo-tabs", role: "tablist" }, TABS.map(([id, label], idx) =>
      el("button", { type: "button", role: "tab", class: "secondary", "aria-selected": String(st.tab === id),
        on: { click: () => { st.tab = id; renderProject(); } } },
        el("span", { class: "tab-num" }, String(idx + 1).padStart(2, "0")),
        el("span", { class: "tab-lbl" }, label))));
    main.replaceChildren(
      tabs,
      el("div", { class: "robo-proj-bar" },
        el("h3", { class: "robo-title" }, i.title || i.name, i.title ? el("small", { class: "hint" }, ` · ${i.name}`) : null),
        apprLine()),
      el("p", { id: "robo-msg", class: "hint", role: "status" }),
      el("div", { role: "tabpanel", class: "robo-panel" },
        st.tab === "flow" ? flowTab() : st.tab === "script" ? scriptTab() : st.tab === "shots" ? shotsTab() : st.tab === "agents" ? agentsTab() : st.tab === "full" ? fullTab() : st.tab === "audio" ? audioTab() : st.tab === "publish" ? publishTab() : composeTab()));
    renderInspector();
    renderJob();
    if (st.tab === "agents") scheduleAgents(0); else clearTimeout(st.agentTimer);
    if (st.tab === "flow") scheduleFlow(0); else clearTimeout(st.flowTimer);
  }

  const resInput = (id, val, label) => el("label", { class: "inline" }, label,
    el("input", { type: "number", id, min: 10, max: 100, step: 5, value: val }));
  const num = (id) => Number(q(`#${id}`).value);

  function shotCard(s) {
    const img = s.image, rv = st.info.studio?.review?.[s.shot];
    const cb = el("input", { type: "checkbox", "aria-label": `Chọn ${s.shot}`, checked: st.selected.has(s.shot),
      on: { change: (e) => { e.target.checked ? st.selected.add(s.shot) : st.selected.delete(s.shot); } } });
    return el("li", { id: `shot-${s.shot}`, class: `shot ${s.status === "failed" ? "failed" : ""} ${rv?.ok === true ? "rv-ok" : rv?.ok === false ? "rv-bad" : ""}` },
      img ? el("a", { href: fileUrl(img.root, img.path, img.mtime), target: "_blank" },
        el("img", { src: fileUrl(img.root, img.path, img.mtime), alt: `Ảnh test ${s.shot}`, loading: "lazy" }))
        : el("div", { class: "noimg" }, "Chưa có ảnh"),
      el("div", { class: "shot-bar" },
        el("label", {}, cb, ` ${s.shot}`),
        s.status === "failed" ? el("span", { class: "badge bad" }, "FAILED") : s.status === "ok" ? el("span", { class: "badge ok" }, "OK") : null,
        el("button", { type: "button", class: "small secondary", on: { click: () => runTest([s.shot]) } }, "Render lại")),
      img ? el("small", { class: "hint" }, `${img.root === "state" ? "studio" : img.path.split("/")[0]} · ${new Date(img.mtime * 1000).toLocaleString("vi-VN")}`) : null,
      s.status === "failed" ? el("details", {}, el("summary", {}, "Traceback"), el("pre", {}, s.traceback || "(không có)")) : null,
      reviewBox(s));
  }

  function shotsTab() {
    const i = st.info, rv = i.studio?.review || {};
    const failed = i.shot_list.filter((s) => s.status === "failed").length;
    const nOk = i.shot_list.filter((s) => rv[s.shot]?.ok === true).length;
    const nBad = i.shot_list.filter((s) => rv[s.shot]?.ok === false).length;
    return [
      shotsApprBar(),
      el("div", { class: "actions" },
        resInput("robo-test-res", 40, "Độ phân giải %"),
        el("button", { type: "button", on: { click: () => runTest([]) } }, "Test tất cả"),
        el("button", { type: "button", class: "secondary", on: { click: () => {
          if (!st.selected.size) return say("Chưa chọn shot nào", true);
          runTest([...st.selected].sort());
        } } }, "Test shot đã chọn"),
        el("button", { type: "button", class: "secondary", on: { click: makeSheet } }, "Tạo contact sheet")),
      el("p", { class: "hint" }, failed ? `${failed} shot lỗi ở lần test gần nhất.` : "",
        ` Đã chấm: ${nOk} OK, ${nBad} Lỗi, ${i.shot_list.length - nOk - nBad} chưa chấm.`,
        " Ảnh lấy bản mới nhất trong: test của studio, review/, agents/out_*/."),
      el("details", { class: "checklist" }, el("summary", {}, "Checklist chấm hình (WORKFLOW mục 7)"),
        el("ul", {}, CHECKLIST.map((c) => el("li", {}, c)))),
      i.sheet ? el("details", { class: "sheet" }, el("summary", {}, "Contact sheet"),
        el("img", { src: `${API}/file/state/${st.project}/sheet.jpg?t=${i.sheet}`, alt: "Contact sheet các shot" })) : null,
      el("ul", { class: "shot-grid" }, i.shot_list.map(shotCard))];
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
      el("p", { class: "appr" }, apprChip("shots", "Hình"),
        st.info.studio?.approvals?.shots?.valid ? "" : " — render vào frames/ cần duyệt hình ở tab Chấm hình (bản xem thử thì không cần)."),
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
    let force = false;
    if (source === "frames") {
      const a = st.info.studio?.approvals?.shots;
      if (!a?.valid) {
        const why = !a ? "Hình chưa được duyệt" : `Đã mất duyệt hình (${a.n_changed} file đổi: ${a.changed.slice(0, 5).join(", ")})`;
        if (!await ask(`${why}. Vẫn render vào frames/ của ${st.project}? Khung cũ cùng số sẽ bị ghi đè.`)) return;
        force = true;
      } else if (!await ask(`Render vào frames/ của ${st.project}? Khung cũ cùng số sẽ bị ghi đè.`)) return;
    }
    try {
      startJob(await post(`/projects/${st.project}/render/full`, { source, res: num("robo-full-res"), force }));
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
    if (source === "frames" && st.info.mp4 && !await ask(`Ghi đè ${st.info.name}.mp4?`)) return;
    try {
      startJob(await post(`/projects/${st.project}/compose`, { source, force: q("#robo-comp-force").checked }));
      say("Đang ghép video");
    } catch (e) { say(e.message, true); }
  }

  // ---------- agent ----------
  const ago = (sec) => fmtTime(Math.max(sec, 0));

  function agentsTab() {
    return [
      el("p", { class: "hint" }, "Chạy agents/run_agent.sh (Claude headless qua proxy 8317). Tối đa 4 agent cùng lúc; ",
        "agent sửa trùng file với agent đang chạy sẽ bị từ chối. Thử lại = chạy lại script, agent đọc progress_X.md để làm tiếp."),
      briefToolbar(),
      el("div", { id: "agent-editor" }, briefEditorView()),
      el("div", { id: "agent-list" }, agentListView()),
      el("div", { id: "agent-detail" }, agentDetailView())];
  }

  function agentStatus(a, now) {
    const j = a.job;
    if (j && j.status === "running") {
      const sec = now - j.started;
      const cur = Math.min(j.done + 1, j.total);
      return { cls: "run", text: `Đang chạy · lần ${cur}/${j.total} · ${ago(sec)}`, warn: sec > (st.agents.warn_after || 600) };
    }
    if (j && j.status === "cancelled") return { cls: "bad", text: "Đã hủy" };
    const r = a.result;
    if (!r) return { cls: "", text: "Chưa chạy" };
    if (r.status === "ok") return { cls: "ok", text: `OK${r.turns ? ` · ${r.turns} lượt` : ""}` };
    return { cls: "bad", text: r.problem ? r.problem.label : r.status === "noparse" ? "Không đọc được kết quả" : "Lỗi" };
  }

  function agentListView() {
    const d = st.agents;
    if (!d) return el("p", { class: "hint" }, "Đang tải danh sách agent...");
    if (!d.agents.length) return el("p", { class: "hint" }, "Project chưa có agents/brief_*.md");
    const now = d.now + (Date.now() - st.agentListAt) / 1000;
    return el("ul", { class: "agent-list" }, d.agents.map((a) => {
      const s = agentStatus(a, now);
      const running = a.job?.status === "running";
      const tries = el("select", { "aria-label": `Số lần thử cho ${a.name}`,
        on: { change: (e) => { st.tries[a.name] = Number(e.target.value); } } },
        [1, 2, 3].map((n) => el("option", { value: n, selected: (st.tries[a.name] || 3) === n }, `${n} lần`)));
      return el("li", { class: `agent ${a.name === st.agentSel ? "sel" : ""}` },
        el("div", { class: "agent-row" },
          el("button", { type: "button", class: "agent-name", "aria-pressed": String(a.name === st.agentSel),
            on: { click: () => selectAgent(a.name) } }, a.name),
          el("div", { class: "agent-info" },
            el("div", {}, a.title.replace(/^Task \w+ — /, "")),
            el("small", { class: "hint" }, a.files ? a.files.join(" · ") : "không rõ file được sửa (thiếu \"(edit ONLY …)\" ở tiêu đề)")),
          el("span", { class: `badge ${s.cls}` }, s.text),
          s.warn ? el("span", { class: "badge warn", title: "Chạy quá 10 phút" }, "> 10 phút") : null,
          running ? el("button", { type: "button", class: "small secondary", on: { click: () => cancelAgent(a) } }, "Hủy")
            : [tries, el("button", { type: "button", class: "small", disabled: !d.has_runner,
                on: { click: () => runAgent(a) } }, a.result && a.result.status !== "ok" ? "Thử lại" : "Chạy")]),
        a.images.length ? el("div", { class: "agent-thumbs" }, a.images.map((im) =>
          el("img", { src: fileUrl("robo", im.path, im.mtime), alt: im.path.split("/").pop(), loading: "lazy" }))) : null);
    }));
  }

  function agentDetailView() {
    const n = st.agentSel, L = st.alog;
    if (!n) return el("p", { class: "hint" }, "Bấm tên agent để xem log trực tiếp, progress và ảnh.");
    if (!L || L.name !== n || !L.data) return el("p", { class: "hint" }, `Đang tải log ${n}...`);
    const d = L.data;
    const pre = el("pre", { class: "log agent-log", id: "agent-log" },
      L.entries.map((e) => el("span", { class: `le ${e.kind}` },
        `${e.t ? new Date(e.t).toLocaleTimeString("vi-VN") + " " : ""}${LOG_ICON[e.kind] || ""} ${e.text}\n`)));
    return el("section", { class: "agent-detail" },
      el("h4", {}, `Agent ${n}`, d.sessions.length ? el("small", { class: "hint" }, ` · ${d.sessions.length} phiên`) : null),
      d.problem ? el("p", { class: "err", role: "alert" }, "⚠ ", d.problem.label) : null,
      el("details", { id: "agent-brief-box", on: { toggle: (e) => { if (e.target.open) loadBrief(n); } } },
        el("summary", {}, `brief_${n}.md`),
        el("button", { type: "button", class: "small secondary", on: { click: () => editBrief(`brief_${n}`) } }, "Sửa brief"),
        el("pre", { class: "log", id: "agent-brief" }, L.brief || "Đang tải...")),
      el("h5", {}, "Log trực tiếp (tool call từ transcript)"),
      L.entries.length ? pre : el("p", { class: "hint" }, "Chưa có transcript cho lần chạy này."),
      el("h5", {}, `progress_${n}.md`),
      d.progress ? el("pre", { class: "log" }, d.progress) : el("p", { class: "hint" }, "Chưa có."),
      d.result?.summary ? el("details", {}, el("summary", {}, `Kết quả ${n}.json`), el("pre", { class: "log" }, d.result.summary)) : null,
      d.err && d.err.trim() ? el("details", { open: true }, el("summary", {}, `${n}.err (đuôi)`), el("pre", { class: "log" }, d.err)) : null,
      d.images.length ? [el("h5", {}, `agents/out_${n}/`), el("div", { class: "agent-imgs" }, d.images.map((im) =>
        el("a", { href: fileUrl("robo", im.path, im.mtime), target: "_blank", rel: "noopener" },
          el("figure", {}, el("img", { src: fileUrl("robo", im.path, im.mtime), alt: im.path.split("/").pop(), loading: "lazy" }),
            el("figcaption", {}, im.path.split("/").pop())))))] : null);
  }

  function paintAgents() {
    const list = q("#agent-list"), det = q("#agent-detail");
    if (list) list.replaceChildren(agentListView());
    if (!det) return;
    const old = q("#agent-log");
    const atEnd = !old || old.scrollTop + old.clientHeight >= old.scrollHeight - 20;
    const top = old ? old.scrollTop : 0;
    const openBrief = q("#agent-brief-box")?.open;
    det.replaceChildren(agentDetailView());
    const pre = q("#agent-log");
    if (pre) pre.scrollTop = atEnd ? pre.scrollHeight : top;
    if (openBrief && q("#agent-brief-box")) q("#agent-brief-box").open = true;
  }

  async function loadBrief(n) {
    if (st.alog?.brief) return;
    try {
      const b = await api(`/projects/${st.project}/agents/${n}/brief`);
      if (st.alog?.name === n) { st.alog.brief = b.text; const p = q("#agent-brief"); if (p) p.textContent = b.text; }
    } catch (e) { say(e.message, true); }
  }

  function selectAgent(n) {
    st.agentSel = n; st.alog = null;
    paintAgents();
    scheduleAgents(0);
  }

  function scheduleAgents(ms) {
    clearTimeout(st.agentTimer);
    st.agentTimer = setTimeout(pollAgents, ms);
  }

  async function pollAgents() {
    if (!st.active || st.tab !== "agents" || !st.project) return;
    const p = st.project;
    try {
      const list = await api(`/projects/${p}/agents`);
      if (st.project !== p) return;
      st.agents = list; st.agentListAt = Date.now();
      const n = st.agentSel;
      if (n) {
        const since = st.alog?.name === n ? st.alog.next : 0;
        const L = await api(`/projects/${p}/agents/${n}/log?since=${since}`);
        if (st.agentSel === n && st.project === p) {
          if (L.next < since) { st.alog = null; scheduleAgents(0); return; }  // transcript mới / lần thử mới
          if (st.alog?.name !== n) st.alog = { name: n, entries: [], next: 0, brief: "" };
          st.alog.entries = st.alog.entries.concat(L.entries).slice(-1500);
          st.alog.next = L.next; st.alog.data = L;
        }
      }
      paintAgents();
    } catch (e) { say(e.message, true); }
    const busy = st.agents?.agents.some((a) => a.job?.status === "running");
    scheduleAgents(busy ? 2500 : 10000);
  }

  async function runAgent(a) {
    const tries = st.tries[a.name] || 3;
    try {
      await post(`/projects/${st.project}/agents`, { name: a.name, tries });
      say(`Đã chạy agent ${a.name} (${tries} lần thử)`);
      st.agentSel = a.name; st.alog = null;
      scheduleAgents(300);
    } catch (e) { say(e.message, true); }
  }

  async function cancelAgent(a) {
    if (!await ask(`Hủy agent ${a.name}? File đang sửa dở giữ nguyên.`)) return;
    try { await post(`/jobs/${a.job.id}/cancel`); say(`Đã hủy agent ${a.name}`); scheduleAgents(300); }
    catch (e) { say(e.message, true); }
  }

  // ---------- GĐ3: file sửa được (shotlist / script / brief) ----------
  const CHECKLIST = [
    "Chủ thể nằm giữa theo chiều ngang (1/3 giữa); mặt không rơi vào vùng phụ đề (60–72% chiều cao).",
    "Không nhân vật nào bị cắt nửa ở mép; không vật gì che chủ thể.",
    "Dolly/orbit dài: xem cả khung đầu và khung cuối.",
    "Trời xanh đậm, cỏ nhiều tông, nền không trống.",
    "So với refs/sheets/.",
  ];
  const fmtAt = (t) => t ? new Date(t * 1000).toLocaleString("vi-VN") : "";
  const anyDirty = () => Object.values(st.files).some((f) => f.dirty) || !!st.pub?.dirty;

  // markdown tối giản (tiêu đề, bảng, danh sách, đoạn; **đậm**, `code`) dựng bằng DOM, không dùng innerHTML
  function mdInline(s) {
    return s.split(/(`[^`]+`|\*\*[^*]+\*\*)/).filter(Boolean).map((t) =>
      t.startsWith("`") && t.endsWith("`") && t.length > 1 ? el("code", {}, t.slice(1, -1))
        : t.startsWith("**") && t.endsWith("**") && t.length > 3 ? el("strong", {}, t.slice(2, -2)) : t);
  }
  function md(text) {
    const out = [], lines = text.split("\n");
    const cells = (l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
    for (let i = 0; i < lines.length;) {
      const l = lines[i];
      if (!l.trim()) { i++; continue; }
      const h = l.match(/^(#{1,6})\s+(.*)/);
      if (h) { out.push(el(`h${Math.min(h[1].length + 3, 6)}`, {}, mdInline(h[2]))); i++; continue; }
      if (l.trim().startsWith("|")) {
        const rows = [];
        while (i < lines.length && lines[i].trim().startsWith("|")) rows.push(lines[i++]);
        const head = cells(rows[0]);
        const body = rows.slice(/^[\s|:-]+$/.test(rows[1] || "") ? 2 : 1);
        out.push(el("div", { class: "md-table" }, el("table", {},
          el("thead", {}, el("tr", {}, head.map((c) => el("th", {}, mdInline(c))))),
          el("tbody", {}, body.map((r) => el("tr", {}, cells(r).map((c) => el("td", {}, mdInline(c)))))))));
        continue;
      }
      if (/^\s*[-*]\s/.test(l)) {
        const items = [];
        while (i < lines.length && /^\s*[-*]\s/.test(lines[i])) items.push(lines[i++].replace(/^\s*[-*]\s/, ""));
        out.push(el("ul", {}, items.map((t) => el("li", {}, mdInline(t)))));
        continue;
      }
      const para = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,6}\s|\s*\||\s*[-*]\s)/.test(lines[i])) para.push(lines[i++]);
      if (!para.length) para.push(lines[i++]);
      out.push(el("p", {}, mdInline(para.join(" "))));
    }
    return out;
  }

  async function loadFile(key) {
    const r = await api(`/projects/${st.project}/files/${key}`);
    st.files[key] = { ...r, dirty: false, conflict: false };
    return st.files[key];
  }

  const edStatus = (f) => f.conflict ? "File đã bị sửa bên ngoài — bấm Tải lại (sẽ mất phần chưa lưu) hoặc chép phần sửa ra trước"
    : f.dirty ? "Chưa lưu" : f.exists ? "Đã lưu" : "File chưa có (mẫu WORKFLOW mục 3) — sửa rồi bấm Tạo file";

  function fileEditor(key, opts = {}) {
    const box = el("section", { class: "file-ed", "data-key": key });
    const paint = () => {
      const f = st.files[key];
      if (!f) { box.replaceChildren(el("p", { class: "hint" }, `Đang tải ${key}...`)); return; }
      const status = el("span", { class: `ed-status ${f.conflict ? "err" : f.dirty ? "dirty" : "hint"}`, role: "status" }, edStatus(f));
      let pv = null, timer = 0;
      const ta = el("textarea", { rows: opts.rows || 16, spellcheck: "false", "aria-label": `Nội dung ${f.path}`,
        on: { input: (e) => {
          f.text = e.target.value;
          if (!f.dirty) { f.dirty = true; status.className = "ed-status dirty"; status.textContent = edStatus(f); }
          if (pv) { clearTimeout(timer); timer = setTimeout(() => pv.replaceChildren(...md(f.text)), 300); }
        } } });
      ta.value = f.text;
      if (opts.preview) pv = el("div", { class: "md-preview", "aria-label": `Xem trước ${f.path}` }, md(f.text));
      box.replaceChildren(
        el("div", { class: "ed-head" },
          el("strong", {}, f.path), status,
          el("button", { type: "button", class: "small", on: { click: () => saveFile(key, paint, opts.onSaved) } },
            f.exists ? "Lưu" : "Tạo file"),
          el("button", { type: "button", class: "small secondary", on: { click: async () => {
            if (f.dirty && !f.conflict && !await ask(`Bỏ phần chưa lưu của ${f.path}?`)) return;
            try { await loadFile(key); paint(); } catch (e) { say(e.message, true); }
          } } }, "Tải lại"),
          opts.extra || null),
        ...(opts.note ? [el("p", { class: "hint" }, opts.note)] : []),
        el("div", { class: pv ? "ed-split" : "ed-one" }, ta, pv));
    };
    if (st.files[key]) paint();
    else { paint(); loadFile(key).then(paint, (e) => box.replaceChildren(el("p", { class: "err" }, e.message))); }
    return box;
  }

  async function saveFile(key, paint, onSaved) {
    const f = st.files[key];
    const wasCreate = !f.exists;
    const before = st.info.studio?.approvals || {};
    try {
      const r = await api(`/projects/${st.project}/files/${key}`, { method: "PUT",
        body: { text: f.text, base_mtime_ns: f.mtime_ns } });
      st.files[key] = { ...r, dirty: false, conflict: false };
      await refreshStudio();
      const lost = ["script", "shots"].filter((s) => before[s]?.valid && !st.info.studio.approvals[s]?.valid)
        .map((s) => s === "script" ? "kịch bản" : "hình");
      say(`Đã ${wasCreate ? "tạo" : "lưu"} ${r.path}` + (lost.length ? ` — đã MẤT duyệt ${lost.join(" và ")}, cần duyệt lại` : ""), lost.length > 0);
      paint();
      if (onSaved) onSaved(r, wasCreate);
    } catch (e) {
      if (e.status === 409 && /bên ngoài|có sẵn/.test(e.message)) { f.conflict = true; paint(); }
      say(e.message, true);
    }
  }

  // ---------- duyệt ----------
  async function refreshStudio() {
    st.info.studio = await api(`/projects/${st.project}/state`);
    paintAppr();
  }

  function apprChip(step, label) {
    const a = st.info.studio?.approvals?.[step];
    if (!a) return el("span", { class: "badge" }, `${label}: chưa duyệt`);
    if (a.valid) return el("span", { class: "badge ok", title: `Duyệt lúc ${fmtAt(a.at)}` }, `${label}: đã duyệt`);
    return el("span", { class: "badge warn", title: `Đổi sau lúc duyệt: ${a.changed.join(", ")}` },
      `${label}: mất duyệt (${a.n_changed} file đổi)`);
  }
  const apprLine = () => el("p", { class: "appr", id: "robo-appr" }, apprChip("script", "Kịch bản"), " ", apprChip("shots", "Hình"));
  function paintAppr() {
    q("#robo-appr")?.replaceWith(apprLine());
    q("#shots-appr")?.replaceWith(shotsApprBar());
    q("#script-appr")?.replaceWith(scriptApprBar());
  }

  async function setApproval(step, on) {
    try {
      st.info.studio = await post(`/projects/${st.project}/approve`, { step, approve: on });
      paintAppr();
      say(on ? `Đã duyệt ${step === "script" ? "kịch bản" : "hình"}` : `Đã bỏ duyệt ${step === "script" ? "kịch bản" : "hình"}`);
    } catch (e) { say(e.message, true); }
  }

  function staleNote(a) {
    return a && !a.valid ? el("p", { class: "warn-text" }, `Đã duyệt lúc ${fmtAt(a.at)} nhưng sau đó đã đổi: `,
      a.changed.join(", "), a.n_changed > a.changed.length ? ` … (+${a.n_changed - a.changed.length})` : "", ". Cần duyệt lại.") : null;
  }

  // ---------- tab Quy trình (GĐ6): ý tưởng -> WRITER -> duyệt kịch bản -> giọng ----------
  const STEP_LABEL = { ideas: "AI gợi ý 5 ý tưởng", pick: "Chọn ý tưởng", script: "AI viết kịch bản", approve_script: "Duyệt kịch bản",
    tts: "Tạo giọng VieNeu", sets: "Chọn / dựng bối cảnh (SETS)", approve_sets: "Duyệt bối cảnh mới", bake: "Nướng bối cảnh", direct: "Shotlist + brief (DIRECTOR)", scenes: "Agent dựng cảnh", test: "Render test",
    sheet: "Contact sheet", approve_shots: "Duyệt hình", full: "Render full", sound: "Âm thanh (SOUND)", audio: "Trộn âm",
    captions: "Phụ đề", compose: "Ghép mp4", publish: "Soạn đăng" };
  const STEP_STATUS = { pending: ["", "chờ"], running: ["run", "đang chạy"], ok: ["ok", "xong"], waiting: ["warn", "chờ bạn"],
    failed: ["bad", "lỗi"], cancelled: ["bad", "đã hủy"], skipped: ["", "bỏ qua"], paused: ["warn", "tạm dừng"], done: ["ok", "hoàn tất"] };

  function flowTab() {
    if (!st.flow) st.flow = newFlow();
    return el("div", { id: "flow-panel" }, st.flow.view ? flowView() : el("p", { class: "hint" }, "Đang tải quy trình..."));
  }
  function paintFlow() { q("#flow-panel")?.replaceChildren(...[flowView()].flat().filter(Boolean)); }

  function scheduleFlow(ms) {
    clearTimeout(st.flowTimer);
    st.flowTimer = setTimeout(pollFlow, ms);
  }
  async function pollFlow() {
    if (!st.active || st.tab !== "flow" || !st.project) return;
    const project = st.project;
    await loadFlow();
    if (project !== st.project || st.tab !== "flow") return;
    scheduleFlow(st.flow?.view?.pipeline?.status === "running" ? 3000 : 15000);
  }

  async function loadFlow() {
    const project = st.project;
    let v;
    try { v = await api(`/projects/${project}/pipeline`); } catch (e) { say(e.message, true); return; }
    if (project !== st.project || !st.flow) return;
    // Job do quy trình tự chạy (Chạy lại, auto test -> full...): gắn vào khung tiến trình như job bấm tay
    const vj = v.job;
    if (vj && vj.kind !== "agent" && vj.status === "running" && st.job?.id !== vj.id) startJob(vj);
    const f = st.flow, p = v.pipeline, old = f.view?.pipeline;
    const sig = JSON.stringify([p?.step, p?.status, p?.message, p?.updated, p?.pause, p?.audio_sub, v.job?.status, v.job?.message, v.script_problems, v.script_warnings,
      v.scenes?.map((a) => [a.status, a.error, a.note, a.job?.status, a.activity?.t, a.activity?.text]), v.direction_problems,
      v.sets?.problems, v.sets?.new?.map((x) => [x.name, x.mtime]), v.activity?.t, v.activity?.text,
      // có agent đang chạy: vẽ lại mỗi ~15 s để "… trước" không đứng yên
      v.activity || v.scenes?.some((a) => a.activity) ? Math.floor(Date.now() / 15000) : 0]);
    if (f.view && sig === f.sig) { f.view = v; return; }
    if (old && (old.step !== p?.step || old.status !== p?.status)) {
      // WRITER vừa ghi file: bỏ bản cache chưa sửa để editor đọc lại bản mới
      for (const k of ["script", "vieneu", "idea"]) if (st.files[k] && !st.files[k].dirty) delete st.files[k];
    }
    if (!(p?.step === "pick" && p.status === "waiting")) { f.pickIdx = null; f.pickText = ""; }
    const wasRunning = old?.status === "running";
    f.view = v; f.sig = sig;
    paintFlow();
    if (wasRunning && p?.status !== "running") { loadProjects(); loadHealth(); }
  }

  function gotoTab(id, label, agent = "WRITER") {
    return el("button", { type: "button", class: "small secondary", on: { click: () => {
      if (id === "agents") st.agentSel = agent;
      st.tab = id; renderProject();
    } } }, label);
  }

  function flowView() {
    const v = st.flow.view, p = v.pipeline;
    if (!p) return [
      el("p", { class: "hint" }, "Project chưa có quy trình. Nhập ý tưởng, hoặc để AI gợi ý 5 ý tưởng (từ khoá không bắt buộc)."),
      startForm()];
    const idx = (n) => v.steps.indexOf(n);
    const canRestart = p.status !== "running" && idx(p.step) <= idx("approve_script") && p.steps.approve_script?.status !== "ok";
    const [cls, label] = STEP_STATUS[p.status] || ["", p.status];
    const j = v.job;
    return [
      el("div", { class: "actions" },
        el("strong", {}, STEP_LABEL[p.step] || p.step), el("span", { class: `badge ${cls}` }, label),
        p.auto ? el("span", { class: "badge ok", title: "Tự qua các bước duyệt" }, "Tự động") : null,
        p.input?.engine === "three" ? el("span", { class: "badge", title: "Dựng hình bằng three.js (shot three/sNN.tsx); project mới render bằng WebGPU, project cũ bằng WebGL" }, "three.js") : null,
        p.input?.engine === "three_cine" ? el("span", { class: "badge", title: "three.js Điện ảnh: WebGPU + hậu kỳ điện ảnh, bối cảnh/nhân vật Roblox cine (thư viện lib/cine)" }, "Điện ảnh") : null,
        p.input?.engine === "three_film" ? el("span", { class: "badge", title: "three.js Phim: bối cảnh nướng sẵn ánh sáng bằng Blender, bóng mềm, xoá phông và nhoè chuyển động thật" }, "Phim") : null,
        p.input?.length === "long" ? el("span", { class: "badge", title: "Tập dài khung ngang 1280×720" }, "16:9") : null,
        p.input?.dialogue ? el("span", { class: "badge", title: "Kịch bản tình huống đối thoại đa nhân vật" }, "Đối thoại") : null,
        p.status !== "done" ? el("button", { type: "button", class: "small secondary", on: { click: () => setAuto(!p.auto, p) } },
          p.auto ? "Tắt tự động" : "Chạy tự động tới cuối") : null,
        p.status === "running" && idx(p.step) > idx("approve_shots") ? (p.pause
          ? el("button", { type: "button", class: "small secondary", on: { click: () => flowAction("resume") } }, "Bỏ tạm dừng")
          : el("button", { type: "button", class: "small secondary", on: { click: () => flowAction("pause") } }, "Tạm dừng")) : null,
        p.status === "running" ? el("button", { type: "button", class: "small secondary", on: { click: () =>
          flowAction("cancel", "Hủy bước đang chạy?") } }, "Hủy") : null,
        p.status === "paused" ? el("button", { type: "button", class: "small", on: { click: () =>
          flowAction("resume", `Tiếp tục chạy từ bước "${STEP_LABEL[p.step] || p.step}"?`) } }, "Tiếp tục") : null,
        ["failed", "cancelled"].includes(p.status) ? el("button", { type: "button", class: "small", on: { click: () =>
          flowAction("retry", `Chạy lại bước "${STEP_LABEL[p.step] || p.step}"?`) } }, "Chạy lại bước này") : null,
        ["failed", "cancelled"].includes(p.status) && v.skippable?.includes(p.step) ? el("button", { type: "button",
          class: "small secondary", on: { click: () => flowAction("skip",
            `Bỏ qua bước "${STEP_LABEL[p.step] || p.step}" và chạy tiếp?`) } }, "Bỏ qua") : null,
        j && j.kind === "agent" ? gotoTab("agents", `Xem log ${j.params?.name || "agent"}`, j.params?.name || "WRITER") : null),
      p.message ? el("p", { class: ["failed", "cancelled"].includes(p.status) ? "err" : "hint" }, p.message) : null,
      j && j.status === "running" ? el("p", { class: "hint" }, `${KIND[j.kind] || j.kind}: ${j.message}`,
        j.started ? ` · đã chạy ${fmtTime(Date.now() / 1000 - j.started)}` : "") : null,
      j && j.status === "running" && v.activity ? activityLine(v.activity) : null,
      p.step === "pick" && p.status === "waiting" ? pickView(p) : null,
      p.step === "approve_script" && p.status === "waiting" ? approveScriptView(v) : null,
      v.direction_problems?.length ? el("section", { class: "flow-gate" },
        el("h4", {}, "Shotlist / brief chưa hợp lệ"),
        el("ul", { class: "err" }, v.direction_problems.map((x) => el("li", {}, x))),
        el("p", { class: "hint" }, "Sửa shotlist.md / agents/brief_*.md rồi bấm \"Chạy lại bước này\" (runner kiểm lại, không chạy DIRECTOR lần nữa nếu đã có shotlist)."),
        el("div", { class: "actions" }, gotoTab("script", "Tab Kịch bản"), gotoTab("agents", "Tab Agent", "DIRECTOR"))) : null,
      p.step === "approve_sets" && p.status === "waiting" && v.sets ? approveSetsView(v.sets) : null,
      v.scenes ? scenesView(v.scenes) : null,
      p.step === "approve_shots" && p.status === "waiting" ? approveShotsView(p) : null,
      p.lufs || p.warnings?.length ? el("section", { class: "flow-gate" },
        p.lufs ? el("p", { class: "hint" }, `Độ to bản trộn: ${p.lufs.i} LUFS · LRA ${p.lufs.lra} · đỉnh ${p.lufs.tp} dBTP`) : null,
        p.warnings?.length ? el("ul", { class: "err" }, p.warnings.map((x) => el("li", {}, x))) : null) : null,
      p.status === "done" ? el("section", { class: "flow-gate" },
        el("p", { class: "hint" }, "Video đã ghép xong và có bản soạn tiêu đề/mô tả/tag. Xem lại ở tab Ghép, sửa và xuất publish.md ở tab Đăng."),
        el("div", { class: "actions" }, gotoTab("compose", "Tab Ghép"), gotoTab("publish", "Tab Đăng"), gotoTab("audio", "Tab Âm thanh"))) : null,
      timeline(v),
      canRestart ? el("details", { class: "flow-restart", open: !["pick", "approve_script"].includes(p.step) },
        el("summary", {}, "Làm lại từ đầu với ý tưởng khác"), startForm()) : null];
  }

  function timeline(v) {
    const p = v.pipeline, now = Date.now() / 1000;
    return el("ol", { class: "flow-steps" }, v.steps.map((n) => {
      const s = p.steps[n] || { status: "pending" };
      const status = n === p.step && p.status === "paused" ? "paused" : s.status;
      const [cls, label] = STEP_STATUS[status] || ["", status];
      const sub = n === "audio" && n === p.step && p.status === "running" && p.audio_sub ? ` (${p.audio_sub})` : "";
      return el("li", { class: n === p.step ? "cur" : "", "aria-current": n === p.step ? "step" : false },
        el("span", { class: `badge ${cls}` }, label), " ", (STEP_LABEL[n] || n) + sub,
        v.gates.includes(n) ? el("small", { class: "hint" }, " · bạn duyệt") : null,
        s.started ? el("small", { class: "hint" }, ` · ${fmtTime((s.ended || now) - s.started)}`) : null,
        s.error ? el("div", { class: "err" }, s.error) : null);
    }));
  }

  const VOICES = [["Trúc Ly", "Trúc Ly (VieNeu)"], ["giong-cua-toi", "Giọng của tôi (clone)"]];
  const FORM_LABEL = { tinh_huong: "Tình huống đời thường", neu_thi_sao: "Thế giới luật lạ", hanh_trinh: "Hành trình", nhat_ky: "Nhật ký", phong_van: "Phóng sự",
    giai_thich: "Giải thích", dem_nguoc: "Đếm ngược", so_sanh: "So sánh", thu_thach: "Thử thách", che_vibe: "Chế vibe" };
  const ENDING_LABEL = { dao_luat: "kết lật ngược", lo_nguoi_ke: "lộ người kể", am_ap: "kết ấm áp", vong_lap: "kết vòng lặp",
    ket_mo: "kết mở", hai_huoc: "kết hài" };
  const SETTING_LABEL = { nha: "ở nhà", truong: "trường học", xom: "xóm", cho: "chợ / cửa hàng", cong_vien: "công viên",
    giao_thong: "đường phố / xe cộ", thi_tran: "cả thị trấn", thien_nhien: "thiên nhiên", khac: "nơi lạ" };
  const startBody = (d, text, seconds, auto) =>
    ({ mode: d.mode, text, mood: d.mood.trim(), seconds, auto, note: (d.note || "").trim(),
      vibe: d.series ? "" : (d.vibe || "").trim(), avoid: d.series ? "" : (d.avoid || "").trim(),
      series: d.series || "", length: d.length === "long" ? "long" : "short", engine: ["three", "three_cine", "three_film"].includes(d.engine) ? d.engine : "blender",
      voice: d.voice || VOICES[0][0], dialogue: !!d.dialogue });
  const LONG_SEC = [180, 300];
  // trả về thông báo lỗi độ dài, hoặc "" nếu hợp lệ
  const secError = (d, seconds) => d.length === "long"
    ? (seconds >= LONG_SEC[0] && seconds <= LONG_SEC[1] ? "" : `Tập dài phải ${LONG_SEC[0]}–${LONG_SEC[1]} giây`)
    : (seconds >= 15 && seconds <= 300 ? "" : "Độ dài phải trong 15–300 giây");

  function startForm(onStart = startFlow, repaint = paintFlow) {
    const d = st.flow.draft;
    const radio = (val, label) => el("label", { class: "inline" },
      el("input", { type: "radio", name: "flow-mode", value: val, checked: d.mode === val,
        on: { change: () => { d.mode = val; repaint(); } } }), " ", label);
    const text = el("textarea", { rows: d.mode === "idea" ? 5 : 2, maxlength: 2000, id: "flow-text",
      placeholder: d.mode === "idea" ? "Ý tưởng câu chuyện: chuyện gì xảy ra, vài tình huống, cái kết." : "để trống để AI tự nghĩ",
      on: { input: (e) => { d.text = e.target.value; } } });
    text.value = d.text;
    const mood = el("input", { type: "text", maxlength: 200, id: "flow-mood", placeholder: "mặc định: hài hước, nhẹ nhàng, có cú bất ngờ ở cuối",
      value: d.mood, on: { input: (e) => { d.mood = e.target.value; } } });
    const isLong = d.length === "long";
    const lenRadio = (val, label) => el("label", { class: "inline" },
      el("input", { type: "radio", name: "flow-length", value: val, checked: (d.length || "short") === val,
        on: { change: () => {
          d.length = val;
          const n = Number(d.seconds);
          if (val === "long" && !(n >= LONG_SEC[0] && n <= LONG_SEC[1])) d.seconds = 240;
          if (val === "short" && n > 180) d.seconds = 40;
          repaint();
        } } }), " ", label);
    const isCine = d.engine === "three_cine";
    const isFilm = d.engine === "three_film";
    const isThree = d.engine === "three" || isCine || isFilm;
    const engRadio = (val, label) => el("label", { class: "inline" },
      el("input", { type: "radio", name: "flow-engine", value: val, checked: (d.engine || "blender") === val,
        on: { change: () => { d.engine = val; repaint(); } } }), " ", label);
    const sec = el("input", { type: "number", min: isLong ? LONG_SEC[0] : 15, max: isLong ? LONG_SEC[1] : 300, step: 1, id: "flow-sec", value: d.seconds,
      on: { input: (e) => { d.seconds = e.target.value; } } });
    const note = el("textarea", { rows: 2, maxlength: 600, id: "flow-note",
      placeholder: "góc nhìn, trải nghiệm, bài học hay chi tiết riêng bạn muốn có trong video — để trống cũng được",
      on: { input: (e) => { d.note = e.target.value; } } });
    note.value = d.note || "";
    const vibe = el("textarea", { rows: 2, maxlength: 600, id: "flow-vibe",
      placeholder: "sự kiện đang viral, hoặc nhân vật / cảnh game, phim nổi tiếng — AI chỉ mượn vibe để người xem liên tưởng, không bao giờ nêu tên",
      on: { input: (e) => { d.vibe = e.target.value; } } });
    vibe.value = d.vibe || "";
    const avoid = el("input", { type: "text", maxlength: 300, id: "flow-avoid",
      placeholder: "tên game, phim, nhân vật, người thật… không được xuất hiện",
      value: d.avoid || "", on: { input: (e) => { d.avoid = e.target.value; } } });
    const seriesOpt = (x) => el("option", { value: x.name, selected: d.series === x.name }, `${x.title} — tập #${x.episode}`);
    const series = el("select", { id: "flow-series", on: { change: (e) => { d.series = e.target.value; repaint(); } } },
      el("option", { value: "" }, "(không — video lẻ)"), (st.seriesList || []).map(seriesOpt));
    if (!st.seriesList) {  // tải danh sách series một lần rồi điền vào ô chọn
      st.seriesList = [];
      api("/series").then((list) => { st.seriesList = list; list.forEach((x) => series.append(seriesOpt(x))); })
        .catch(() => { st.seriesList = null; });
    }
    const voice = el("select", { id: "flow-voice", on: { change: (e) => { d.voice = e.target.value; } } },
      VOICES.map(([v, label]) => el("option", { value: v, selected: (d.voice || VOICES[0][0]) === v }, label)));
    return el("form", { class: "flow-start", on: { submit: (e) => { e.preventDefault(); onStart(false); } } },
      el("div", { class: "actions", role: "radiogroup", "aria-label": "Cách lên ý tưởng" },
        radio("suggest", "AI gợi ý 5 ý tưởng"), radio("idea", "Ý tưởng của tôi")),
      el("div", { class: "actions", role: "radiogroup", "aria-label": "Dạng video" },
        lenRadio("short", "Shorts (dọc 9:16)"), lenRadio("long", "Tập dài 3–5 phút (ngang 16:9)")),
      el("div", { class: "actions" },
        el("label", { class: "inline" },
          el("input", { type: "checkbox", id: "flow-dialogue", checked: !!d.dialogue,
            on: { change: (e) => { d.dialogue = e.target.checked; repaint(); } } }),
          " Kịch bản tình huống đối thoại (nhiều giọng, hài hước + giá trị cuộc sống)")),
      el("div", { class: "actions", role: "radiogroup", "aria-label": "Engine dựng hình" },
        engRadio("blender", "Blender"), engRadio("three", "three.js WebGPU (nhanh, thử nghiệm)"),
        engRadio("three_cine", "three.js Điện ảnh (Roblox cine)"), engRadio("three_film", "three.js Phim (ánh sáng nướng sẵn)")),
      isLong ? el("p", { class: "hint" }, "Tập dài: khung 1280×720, kịch bản 3 hồi chia chương, shot ~3,5 s, mô tả có mốc chương."
        + (isThree ? (isFilm ? " Render Phim full khoảng 1 giờ cho 4 phút." : " Render three.js full khoảng 7–10 phút cho 4 phút.") : " Render Blender full mất khoảng 2–3 giờ cho 4 phút (Short 40 s ~25 phút).")) : null,
      isThree && !isFilm ? el("p", { class: "hint" }, "three.js: agent viết shot TSX (three/sNN.tsx) bằng thư viện @robo3d, render bằng GPU qua Remotion"
        + " — Short 40–50 s render khoảng 1,5 phút. Ánh sáng/diễn xuất đơn giản hơn Blender.") : null,
      isFilm ? el("p", { class: "hint" }, "Phim: hình gần bằng Blender nhưng render bằng three.js. Cảnh trong bối cảnh nướng sẵn (hiện có: bếp Việt Nam) đẹp nhất;"
        + " nơi khác dựng bằng khối thường nên đơn giản hơn. Hợp với chuyện xảy ra trong bếp. Short 40 s render khoảng 10 phút.") : null,
      isCine ? el("p", { class: "hint" }, "Điện ảnh: như three.js WebGPU nhưng thêm hậu kỳ điện ảnh (AgX, bloom mềm, chỉnh màu), bối cảnh dựng sẵn"
        + " (phòng khách cine), nhân vật Roblox cine, hiệu ứng rèm/tia nắng/bụi/hơi nước và camera điện ảnh. Render chậm hơn một chút.") : null,
      el("label", { for: "flow-text" }, d.mode === "idea" ? "Ý tưởng" : "Từ khoá (không bắt buộc)"), text,
      el("label", { for: "flow-note" }, "Ý của bạn (không bắt buộc)"), note,
      el("label", { for: "flow-series" }, "Series (nhân vật, bối cảnh, gag cố định giữa các tập)"), series,
      d.series ? el("p", { class: "hint" }, "Tập series: WRITER chỉ dùng cast và bối cảnh trong bible, DIRECTOR chép đúng tạo hình nhân vật, tiêu đề có số tập. Sửa bible ở nút \"Series\".") : null,
      ...(d.series ? [] : [el("label", { for: "flow-vibe" }, "Nguồn cảm hứng chế vibe (không bắt buộc)"), vibe,
        el("label", { for: "flow-avoid" }, "Tên cần giấu (phân cách bằng dấu phẩy)"), avoid]),
      el("div", { class: "actions" },
        el("label", { class: "inline grow" }, "Giọng điệu ", mood),
        el("label", { class: "inline" }, "Giọng đọc ", voice),
        el("label", { class: "inline", title: isLong ? "Tập dài 180–300 s, mặc định 240 s" : "Mặc định 40 s; Shorts tối đa 180 s" }, "Độ dài (giây) ", sec),
        el("button", { type: "submit", class: "secondary" }, d.mode === "idea" ? "Giao WRITER viết kịch bản" : "AutoGen: AI nghĩ 5 ý tưởng"),
        el("button", { type: "button", on: { click: () => onStart(true) },
          title: "Tự chọn ý tưởng 1, tự duyệt kịch bản và duyệt hình, chạy tới mp4 + bản soạn đăng" }, "Chạy tự động từ đầu đến cuối")));
  }

  async function startFlow(auto = false) {
    const d = st.flow.draft, text = d.text.trim(), seconds = Number(d.seconds);
    if (d.mode === "idea" && !text) return say("Nhập ý tưởng", true);
    if (secError(d, seconds)) return say(secError(d, seconds), true);
    const again = st.flow.view?.pipeline ? "Làm lại quy trình từ đầu. " : "";
    const what = d.mode === "idea" ? `AI WRITER sẽ viết script.txt và vieneu/script.txt cho project ${st.project}.`
      : `AI WRITER sẽ đề xuất 5 ý tưởng${text ? " theo từ khoá" : " (tự chọn chủ đề)"} cho project ${st.project}.`;
    const autoNote = auto ? " Chạy tự động: tự chọn ý tưởng (ý đầu không bị cảnh báo trùng), tự duyệt kịch bản, bối cảnh mới và duyệt hình (không chờ bạn chấm), chạy tới mp4 + bản soạn đăng."
      + " Chỉ dừng khi có bước lỗi, kịch bản sai luật hoặc có shot dựng lỗi." : "";
    if (!await ask(`${again}${what}${autoNote} Tiếp tục?`)) return;
    try {
      await post(`/projects/${st.project}/pipeline/start`, startBody(d, text, seconds, auto));
      say("Đã giao cho WRITER");
      await loadFlow(); scheduleFlow(3000);
    } catch (e) { say(e.message, true); }
  }

  function pickView(p) {
    const f = st.flow;
    const choose = (i) => { const x = p.ideas[i]; f.pickIdx = i; f.pickText = `${x.title}\n${x.premise}\n${x.pitch}`; paintFlow(); };
    const ta = el("textarea", { rows: 6, maxlength: 2000, id: "flow-pick", on: { input: (e) => { f.pickText = e.target.value; } } });
    ta.value = f.pickText;
    return el("section", { class: "flow-gate" },
      el("h4", {}, "Chọn một ý tưởng"),
      el("ol", { class: "idea-list" }, p.ideas.map((x, i) => el("li", { class: f.pickIdx === i ? "sel" : "" },
        el("strong", {}, x.title), " ",
        x.form ? el("div", { class: "idea-tags" },
          [FORM_LABEL[x.form] || x.form, ENDING_LABEL[x.ending] || x.ending, x.setting && (SETTING_LABEL[x.setting] || x.setting)]
            .filter(Boolean).map((t) => el("small", { class: "badge" }, t))) : null,
        el("p", {}, el("em", {}, x.premise)), el("p", {}, x.pitch),
        (x.warn || []).length ? el("ul", { class: "err" }, x.warn.map((w) => el("li", {}, w))) : null,
        el("button", { type: "button", class: `small ${f.pickIdx === i ? "" : "secondary"}`, "aria-pressed": String(f.pickIdx === i),
          on: { click: () => choose(i) } }, f.pickIdx === i ? "Đã chọn" : "Chọn")))),
      f.pickIdx == null ? el("p", { class: "hint" }, "Bấm Chọn ở một thẻ; sửa được nội dung trước khi giao viết.") : [
        el("label", { for: "flow-pick" }, "Ý tưởng giao cho WRITER (sửa được, lưu vào idea.md)"), ta,
        el("div", { class: "actions" }, el("button", { type: "button", on: { click: pickIdea } }, "Viết kịch bản"))]);
  }

  async function pickIdea() {
    const f = st.flow, text = f.pickText.trim();
    if (!text) return say("Ý tưởng đang trống", true);
    if (!await ask("Ghi idea.md và giao WRITER viết kịch bản?")) return;
    try {
      await post(`/projects/${st.project}/pipeline/pick`, { index: f.pickIdx, text });
      say("WRITER đang viết kịch bản");
      await loadFlow(); scheduleFlow(3000);
    } catch (e) { say(e.message, true); }
  }

  function approveScriptView(v) {
    const probs = v.script_problems || [], warn = v.script_warnings || [];
    const refresh = () => loadFlow();
    return el("section", { class: "flow-gate" },
      el("h4", {}, "Duyệt kịch bản"),
      el("p", { class: "hint" }, "script.txt là lời hiện trên phụ đề; vieneu/script.txt là lời VieNeu đọc — cùng số câu, ",
        "chỉ khác chỗ cần viết lại cho dễ đọc. Mỗi dòng một câu."),
      probs.length ? el("ul", { class: "err" }, probs.map((x) => el("li", {}, x))) : el("p", { class: "hint" }, "Kiểm tra kịch bản: OK"),
      warn.length ? el("div", { class: "err" }, "Cảnh báo trùng lặp (vẫn duyệt được, nhưng nên viết lại cho khác):",
        el("ul", {}, warn.map((x) => el("li", {}, x)))) : null,
      fileEditor("script", { rows: 14, onSaved: refresh }),
      fileEditor("vieneu", { rows: 14, onSaved: refresh }),
      el("div", { class: "actions" },
        el("button", { type: "button", disabled: probs.length > 0, on: { click: approveFlow } }, "Duyệt kịch bản → tạo giọng"),
        el("button", { type: "button", class: "secondary", on: { click: () =>
          flowAction("rewrite", "Giao WRITER viết lại kịch bản từ ý tưởng hiện tại? Bản đang có sẽ bị ghi đè.") } }, "Viết lại")));
  }

  async function approveFlow() {
    if (["script", "vieneu"].some((k) => st.files[k]?.dirty)) return say("Lưu script.txt / vieneu/script.txt trước khi duyệt", true);
    if (!await ask("Duyệt kịch bản và tạo giọng VieNeu? Bước này ghi vieneu/<giọng>/, voice.m4a, words.json và đặt DUR trong build2.py.")) return;
    try {
      await post(`/projects/${st.project}/pipeline/approve`);
      await refreshStudio();
      say("Đã duyệt kịch bản, đang tạo giọng");
      await loadFlow(); scheduleFlow(3000);
    } catch (e) { say(e.message, true); }
  }

  function scenesView(list) {
    const now = Date.now() / 1000;
    return el("section", { class: "flow-scenes" },
      el("h4", {}, "Agent dựng cảnh (tối đa 4 cùng lúc)"),
      el("ul", { class: "scene-agents" }, list.map((a) => {
        const [cls, label] = STEP_STATUS[a.status] || ["", a.status];
        return el("li", {},
          el("span", { class: `badge ${cls}` }, label), " ", el("strong", {}, a.name), " ",
          el("small", { class: "hint" }, a.shots.join(" ")),
          a.started ? el("small", { class: "hint" }, ` · ${fmtTime((a.ended || now) - a.started)}`) : null,
          a.job || a.status !== "pending" ? gotoTab("agents", "Log", a.name) : null,
          a.activity ? activityLine(a.activity) : null,
          a.note && !a.error ? el("div", { class: "hint" }, a.note) : null,
          a.error ? el("div", { class: "err" }, a.error) : null);
      })));
  }

  // dòng cuối transcript của agent đang chạy: cho thấy agent vẫn đang làm việc (đọc file, chạy lệnh…)
  function activityLine(a) {
    const age = a.t ? Date.now() / 1000 - a.t : null;
    const stale = age != null && age > 600;
    return el("div", { class: a.kind === "api" || a.kind === "err" || stale ? "err activity" : "hint activity" },
      el("small", {}, `Agent đang: ${a.text}`,
        age != null ? ` · ${ago(age)} trước` : "",
        a.n > 1 ? ` · phiên ${a.n}` : "",
        stale ? " (lâu không có hoạt động mới; có thể đang suy nghĩ dài hoặc bị kẹt)" : ""));
  }

  // Bối cảnh agent SETS vừa dựng: xem ảnh nháp, duyệt để nướng hoặc ghi chỗ cần sửa
  function approveSetsView(x) {
    const f = st.flow, n = x.new.length;
    const src = (m, i) => `${API}/file/robo/${st.project}/${i}?t=${m.mtime}`;
    return el("section", { class: "flow-gate" },
      el("h4", {}, "Duyệt bối cảnh mới"),
      el("p", { class: "hint" }, "Ảnh nháp render bằng Blender; hình khối là người mẫu đúng cỡ nhân vật, không có trong phim. ",
        "Duyệt xong runner nướng (~6 phút mỗi bối cảnh) rồi cất vào kho để các video sau dùng lại."),
      x.places.length ? el("ul", { class: "hint" }, x.places.map((a) => el("li", {}, el("b", {}, a.place),
        a.sentences ? ` (câu ${a.sentences})` : "", " → ",
        a.set ? `${a.set}${x.new.some((m) => m.name === a.set) ? " (mới)" : " (có sẵn)"}` : "dựng bằng khối đơn giản"))) : null,
      x.new.map((m) => el("div", {},
        el("h5", {}, `${m.title} · ${m.name}`), el("p", { class: "hint" }, m.about),
        el("div", { class: "flow-set-shots" }, m.images.map((i) => el("a", { href: src(m, i), target: "_blank", rel: "noopener" },
          el("img", { src: src(m, i), loading: "lazy", alt: `${m.title}: góc ${i.split("/").pop().replace(".png", "")}` })))),
        m.notes.length ? el("ul", { class: "hint" }, m.notes.map((t) => el("li", {}, t))) : null,
        m.near ? el("p", { class: "hint" }, `Phòng giống nhất trong kho: ${m.near}`) : null,
        m.props?.length ? propsView(m, src) : null)),
      x.problems.length ? el("ul", { class: "err" }, x.problems.map((t) => el("li", {}, t))) : null,
      el("label", {}, "Chỗ cần sửa (nếu có)",
        el("textarea", { rows: 3, maxlength: 600, placeholder: "vd. phòng tối quá; tủ thờ cao hơn; thêm xe máy cạnh cửa",
          on: { input: (e) => { f.setsNote = e.target.value; } } }, f.setsNote || "")),
      el("div", { class: "actions" },
        el("button", { type: "button", disabled: x.problems.length > 0, on: { click: () => flowAction("approve_sets",
          `Duyệt và nướng ${n} bối cảnh mới? Máy sẽ dùng GPU khoảng ${n * 6} phút.`) } }, "Duyệt → nướng bối cảnh"),
        el("button", { type: "button", class: "secondary", on: { click: reviseSets } }, "Giao agent sửa"),
        el("button", { type: "button", class: "secondary", on: { click: () => flowAction("skip",
          "Không dùng bối cảnh mới? DIRECTOR sẽ dùng bối cảnh có sẵn và khối đơn giản.") } }, "Bỏ, dùng bối cảnh có sẵn")));
  }

  // đồ agent tự dựng trong phòng mới: món nào sẽ cất vào kho, món nào không (trùng / riêng của truyện này)
  function propsView(m, src) {
    const keep = m.props.filter((q) => q.luu), drop = m.props.filter((q) => !q.luu);
    return el("div", {},
      el("p", {}, el("b", {}, keep.length ? `Duyệt xong sẽ cất ${keep.length} món mới vào kho` : "Không có món mới nào để cất vào kho")),
      keep.length ? el("div", { class: "flow-set-shots flow-props" }, keep.map((q) => el("figure", {},
        el("img", { src: src(m, `sets/${m.name}/${q.anh}`), loading: "lazy", alt: q.ten }), el("figcaption", {}, q.ten)))) : null,
      drop.length ? el("details", {}, el("summary", {}, `${drop.length} món không cất`),
        el("ul", { class: "hint" }, drop.map((q) => el("li", {}, el("b", {}, q.ten), `: ${q.ly_do}`)))) : null,
      m.compare ? el("a", { href: src(m, m.compare), target: "_blank", rel: "noopener" }, "Xem ảnh so với đồ có sẵn") : null);
  }

  async function reviseSets() {
    const note = (st.flow.setsNote || "").trim();
    if (!note) return say("Ghi chỗ cần sửa trước", true);
    if (!await ask("Giao agent sửa bối cảnh theo góp ý này? Agent sẽ dựng và render thử lại.")) return;
    try {
      await post(`/projects/${st.project}/pipeline/revise_sets`, { note });
      st.flow.setsNote = "";
      await loadFlow(); scheduleFlow(3000);
    } catch (e) { say(e.message, true); }
  }

  function approveShotsView(p) {
    const sh = p.sheet;
    const noted = Object.entries(st.info.studio?.review || {}).filter(([, v]) => v.ok === false || (v.ok == null && v.note)).map(([k]) => k).sort();
    const heavy = Object.keys(p.qc?.shots || {});
    return el("section", { class: "flow-gate" },
      el("h4", {}, "Duyệt hình"),
      el("p", { class: "hint" }, "Xem contact sheet, chấm từng shot ở tab Chấm hình. Shot chưa ưng: ghi rõ muốn sửa gì ở đó rồi bấm Giao agent sửa. ",
        "Shot còn chấm \"Lỗi\" thì không duyệt được."),
      sh ? el("img", { class: "flow-sheet", src: `${API}/file/state/${st.project}/sheet.jpg?t=${sh.mtime}`,
        alt: `Contact sheet ${sh.count} shot` }) : null,
      qcView(p.qc),
      el("div", { class: "actions" },
        gotoTab("shots", "Đến tab Chấm hình"),
        noted.length || heavy.length ? el("button", { type: "button", class: "secondary", on: { click: () => flowAction("qc_fix",
          `Giao lại agent cảnh để sửa${noted.length ? ` theo ghi chú của bạn ở ${noted.join(", ")}` : ""}${heavy.length ? `${noted.length ? " và" : ""} lỗi QC nặng ở ${heavy.sort().join(", ")}` : ""}? Sau đó runner render test và QC lại.`) } },
          noted.length ? `Giao agent sửa theo ghi chú (${noted.length} shot)` : "Giao agent sửa lỗi QC") : null,
        el("button", { type: "button", on: { click: () => flowAction("approve_shots",
          "Duyệt hình cho toàn bộ shot hiện tại? Sửa shot/shotlist/lib.py/build2.py sau đó sẽ mất duyệt.") } }, "Duyệt hình")));
  }

  // Báo cáo QC (kiểm cả video mỗi 0,5 s trước render full): lỗi nặng theo shot
  function qcView(qc) {
    if (!qc) return null;
    if (qc.error) return el("p", { class: "hint err" }, qc.error);
    const shots = Object.entries(qc.shots || {});
    if (!shots.length) return el("p", { class: "hint" }, `QC: không có lỗi nặng (${qc.light || 0} lỗi nhẹ).`);
    return el("details", { class: "flow-qc", open: true },
      el("summary", {}, `QC: ${qc.heavy} lỗi nặng ở ${shots.length} shot (${qc.light || 0} lỗi nhẹ)`),
      el("ul", { class: "err" }, shots.map(([id, items]) => el("li", {}, el("b", {}, id), el("ul", {}, items.map((x) => el("li", {}, x)))))));
  }

  async function setAuto(on, p) {
    // đang chờ chọn ý tưởng và user đã bấm Chọn một thẻ -> gửi kèm ý đó (cả nội dung đã sửa), runner không tự chọn lại
    const f = st.flow, mine = on && p?.step === "pick" && p.status === "waiting" && f.pickIdx != null;
    const pickMsg = mine ? `dùng ý tưởng bạn đã chọn (${f.pickIdx + 1}. ${p.ideas[f.pickIdx]?.title || ""})`
      : "tự chọn ý tưởng (ý đầu không bị cảnh báo trùng)";
    if (mine && !f.pickText.trim()) return say("Ý tưởng đang trống", true);
    if (!await ask(on ? `Bật chạy tự động: ${pickMsg}, tự duyệt kịch bản, bối cảnh mới và duyệt hình (không chờ bạn chấm), chạy tới mp4 + bản soạn đăng. Nếu đang chờ duyệt thì đi tiếp luôn. Tiếp tục?`
      : "Tắt chạy tự động? Quy trình sẽ dừng chờ bạn ở các bước duyệt.")) return;
    try {
      await post(`/projects/${st.project}/pipeline/auto`, mine ? { on, pick: f.pickIdx, text: f.pickText.trim() } : { on });
      await loadFlow(); scheduleFlow(3000);
    } catch (e) { say(e.message, true); }
  }

  async function flowAction(action, question) {
    if (question && !await ask(question)) return;
    try {
      await post(`/projects/${st.project}/pipeline/${action}`);
      await loadFlow(); scheduleFlow(3000);
    } catch (e) { say(e.message, true); }
  }

  // Màn "Video mới": chưa tạo gì cho tới khi bấm AutoGen / Chạy tự động; tiêu đề lấy từ ý tưởng được chọn.
  async function newProject() {
    if (anyDirty() && !await ask("Có phần chưa lưu ở project đang mở, vẫn chuyển?")) return;
    st.flow = newFlow();
    if (st.project) { st.pendingNew = true; location.hash = "#/robo"; return; }  // open() sẽ vẽ màn tạo
    paintCreate();
  }

  // ---------- Series (bible nhân vật / bối cảnh / gag dùng chung giữa các tập) ----------
  async function openSeries() {
    if (anyDirty() && !await ask("Có phần chưa lưu ở project đang mở, vẫn chuyển?")) return;
    if (st.project) { st.pendingSeries = true; location.hash = "#/robo"; return; }
    paintSeries();
  }

  async function paintSeries(name) {
    hideInspector();
    const main = q("#robo-main");
    if (!main) return;
    let list;
    try { list = await api("/series"); } catch (e) { main.replaceChildren(el("p", { class: "err" }, e.message)); return; }
    if (!list.length) { main.replaceChildren(el("h3", { class: "robo-title" }, "Series"), el("p", { class: "hint" }, "Chưa có series nào.")); return; }
    name = name || list[0].name;
    let bible;
    try { bible = await api(`/series/${name}`); } catch (e) { main.replaceChildren(el("p", { class: "err" }, e.message)); return; }
    const ta = el("textarea", { rows: 28, spellcheck: "false", style: "width: 100%; font-family: monospace; font-size: 0.85rem" });
    ta.value = JSON.stringify(bible, null, 1);
    const msg = el("p", { id: "robo-msg", role: "status" });
    const save = async () => {
      let data;
      try { data = JSON.parse(ta.value); } catch (e) { msg.textContent = `JSON lỗi: ${e.message}`; msg.classList.add("err"); return; }
      try {
        const b = await api(`/series/${name}`, { method: "PUT", body: data });
        ta.value = JSON.stringify(b, null, 1);
        msg.textContent = `Đã lưu. Tập kế tiếp: #${b.episode}`; msg.classList.remove("err");
      } catch (e) { msg.textContent = e.message; msg.classList.add("err"); }
    };
    main.replaceChildren(
      el("h3", { class: "robo-title" }, "Series"),
      el("p", { class: "hint" }, "Bible dùng chung cho mọi tập: nhân vật (lời gọi char() cố định để giữ đúng tạo hình), bối cảnh, gag lặp lại. ",
        "Chọn series ở màn \"Video mới\". \"episode\" là số của tập kế tiếp, tự tăng khi một tập xong bước đăng."),
      list.length > 1 ? el("p", {}, ...list.map((x) => el("button", { type: "button", class: x.name === name ? "small" : "small secondary",
        on: { click: () => paintSeries(x.name) } }, `${x.title} (#${x.episode})`))) : el("p", {}, el("strong", {}, `${bible.title}`), ` — tập kế tiếp #${bible.episode}`),
      ta,
      el("div", { class: "actions" }, el("button", { type: "button", on: { click: save } }, "Lưu bible")),
      msg, compileBox(name, bible));
  }

  // ---------- Kho đồ và bối cảnh của chế độ Phim (chỉ xem) ----------
  async function openKho() {
    if (anyDirty() && !await ask("Có phần chưa lưu ở project đang mở, vẫn chuyển?")) return;
    if (st.project) { st.pendingKho = true; location.hash = "#/robo"; return; }
    paintKho();
  }

  const KHO_LOC = [["tat_ca", "Tất cả", () => true], ["them", "Video đã thêm", (m) => !m.goc], ["goc", "Bộ đồ gốc", (m) => m.goc],
    ["anh", "Tranh, ảnh", (m) => m.loai === "anh"], ["chua", "Chưa phòng nào dùng", (m) => !m.phong.length]];
  const khongDau = (s) => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
  const met = (v) => (v < 1 ? `${Math.max(1, Math.round(v * 100))} cm` : `${v.toFixed(1).replace(".", ",")} m`);
  const hoaDau = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  async function paintKho() {
    hideInspector();
    const main = q("#robo-main");
    if (!main) return;
    main.replaceChildren(el("p", { class: "hint" }, "Đang tải kho..."));
    let kho;
    try { kho = await api("/kho"); } catch (e) {
      main.replaceChildren(el("h3", { class: "robo-title" }, "Kho"),
        el("p", { class: "err" }, e.status === 404 ? "Runner đang chạy bản cũ, chưa có màn hình Kho: tắt rồi chạy lại robo_runner/start.ps1." : e.message));
      return;
    }
    const tenPhong = Object.fromEntries(kho.phong.map((p) => [p.id, p.ten]));
    const t = Date.now(), src = (loai, x) => `${API}/kho/${loai}/${x.id}.jpg?t=${t}`;
    const hinh = (loai, x, tre = true) => x.anh ? el("img", { src: src(loai, x), loading: tre && "lazy", alt: x.ten }) : el("div", { class: "kho-noimg" }, "Chưa có ảnh");
    let loc = "tat_ca", tim = "";
    const luoi = el("div", { class: "kho-grid" }), dem = el("p", { class: "hint", role: "status" });
    const nut = KHO_LOC.map(([id, nhan, f]) => el("button", { type: "button", class: "small secondary", "aria-pressed": String(id === loc),
      on: { click: () => { loc = id; ve(); } } }, `${nhan} (${kho.mon.filter(f).length})`));
    const the = (loai, x, phu) => el("button", { type: "button", class: `kho-card ${loai}`, on: { click: () => chiTiet(loai, x) } },
      hinh(loai, x), el("strong", {}, hoaDau(x.ten)), el("small", {}, phu));
    const vai = kho.nhan_vat || []; // runner bản cũ chưa có mục này
    function ve() {
      nut.forEach((b, i) => b.setAttribute("aria-pressed", String(KHO_LOC[i][0] === loc)));
      const f = KHO_LOC.find((x) => x[0] === loc)[2], tu = khongDau(tim).split(/\s+/).filter(Boolean);
      const ds = kho.mon.filter((m) => f(m) && tu.every((w) => khongDau(`${m.ten} ${m.mo_ta} ${m.id}`).includes(w)));
      dem.textContent = ds.length ? `${ds.length} món` : "Không có món nào khớp.";
      luoi.replaceChildren(...ds.map((m) => the("mon", m, m.goc ? "Bộ đồ gốc" : `Thêm ${m.ngay ? m.ngay.split("-").reverse().join("/") : "từ video"}`)));
    }
    function chiTiet(loai, x) {
      const dong = (nhan, ...v) => [el("dt", {}, nhan), el("dd", {}, ...v)];
      const dlg = el("dialog", { class: "kho-dlg", "aria-label": x.ten },
        hinh(loai, x, false),
        el("div", {}, el("h3", { class: "robo-title" }, hoaDau(x.ten)), x.mo_ta ? el("p", {}, x.mo_ta) : null,
          el("dl", {}, (loai === "phong" ? [
            dong("Cỡ phòng", `${x.kich.map((v) => v.toFixed(1).replace(".", ",")).join(" × ")} m (rộng × sâu × cao)`),
            dong("Trạng thái", x.san_sang ? "Đã nướng, dùng được ngay" : "Chưa nướng trên máy này"),
            dong("Chỗ đứng, ngồi", `${x.cho} chỗ`), dong("Đồ đạc", x.do.join(", "))] : loai === "nhan_vat" ? [
            dong("Chiều cao", met(x.kich[2])),
            dong("Chi tiết", `${x.tam_giac.toLocaleString("vi-VN")} tam giác${x.soi_long ? `, ${x.soi_long.toLocaleString("vi-VN")} sợi lông` : ""}`),
            dong("Cử động", "Đi, chạy, ngồi, nói, vẫy tay... như nhân vật thường")] : [
            x.loai === "do" ? dong("Cỡ", `${x.kich.map(met).join(" × ")} (ngang × sâu × cao)`) : null,
            dong("Đang dùng ở", x.phong.length ? x.phong.map((p) => tenPhong[p] || p).join(", ") : "chưa phòng nào"),
            x.goc ? null : dong("Dựng lần đầu cho", tenPhong[x.nguon] || x.nguon)]).flat(),
            x.project ? dong("Video", el("a", { href: `#/robo/${x.project}`, on: { click: () => dlg.close() } }, x.project)) : dong("Nguồn", x.nguon && loai === "nhan_vat" ? hoaDau(x.nguon) : "Có sẵn từ đầu"),
            dong("Tên trong mã", el("code", {}, loai === "phong" ? x.id : x.goi))),
          el("div", { class: "actions" }, el("button", { type: "button", on: { click: () => dlg.close() } }, "Đóng"))));
      dlg.addEventListener("close", () => dlg.remove());
      dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
      document.body.append(dlg);
      dlg.showModal();
    }
    const them = kho.mon.filter((m) => !m.goc).length;
    main.replaceChildren(
      el("h3", { class: "robo-title" }, "Kho nhân vật, đồ và bối cảnh"),
      el("p", { class: "hint" }, `Dùng cho chế độ three.js Phim: ${vai.length ? `${vai.length} nhân vật dựng riêng, ` : ""}${kho.phong.length} phòng, ${kho.mon.length} món đồ, trong đó ${them} món do các video đã thêm. `,
        "Duyệt một bối cảnh mới thì phòng và đồ mới của nó tự vào đây."),
      ...(vai.length ? [el("h4", {}, "Nhân vật"),
        el("div", { class: "kho-grid kho-rooms" }, vai.map((v) => the("nhan_vat", v, "Dùng được ngay")))] : []),
      el("h4", {}, "Phòng"),
      kho.phong.length ? el("div", { class: "kho-grid kho-rooms" }, kho.phong.map((p) => the("phong", p, p.san_sang ? "Dùng được ngay" : "Chưa nướng")))
        : el("p", { class: "hint" }, "Chưa có phòng nào."),
      el("h4", {}, "Món đồ"),
      el("div", { class: "kho-tools" },
        el("input", { type: "search", placeholder: "Tìm món đồ, vd. quạt, bàn thờ...", "aria-label": "Tìm món đồ", on: { input: (e) => { tim = e.target.value; ve(); } } }),
        nut),
      dem, luoi);
    ve();
  }

  // Ghép 6–10 tập Shorts đã xong thành một video 16:9 (thẻ "Tập N" + mốc chương), chạy ffmpeg nền trên runner.
  function compileBox(name, bible) {
    const box = el("section", { class: "robo-compile" }, el("h3", { class: "robo-title" }, "Ghép tập thành video dài"),
      el("p", { class: "hint" }, "Đang tải các tập đã có video..."));
    const picked = new Set();
    const msg = el("p", { role: "status" });
    const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
    const link = (id) => el("a", { href: `${API}/file/state/${id}/${id}.mp4`, target: "_blank", rel: "noopener" }, "Xem video");
    const row = (c) => {
      const cb = el("input", { type: "checkbox", id: `cmp-${c.project}`,
        on: { change: (e) => { e.target.checked ? picked.add(c.project) : picked.delete(c.project); count(); } } });
      return el("li", {}, cb, el("label", { for: `cmp-${c.project}` }, ` Tập ${c.episode} — ${c.title} `, el("small", { class: "hint" }, c.project)));
    };
    const btn = el("button", { type: "button", disabled: true, on: { click: async () => {
      btn.disabled = true;
      try {
        const r = await post("/compile", { series: name, projects: [...picked] });
        msg.textContent = `Đang ghép ${r.episodes.length} tập (≈${fmt(r.duration)})...`; msg.classList.remove("err");
        watch(r.id, r.job);
      } catch (e) { msg.textContent = e.message; msg.classList.add("err"); count(); }
    } } }, "Ghép tập");
    const count = () => {
      const n = picked.size;
      btn.disabled = n < 2 || n > 10;
      btn.textContent = n ? `Ghép ${n} tập` : "Ghép tập";
      if (n && n < 6) msg.textContent = "Nên chọn 6–10 tập cho bản tổng hợp (ít hơn vẫn ghép được để thử).";
      else if (n > 10) msg.textContent = "Tối đa 10 tập một lần.";
      else msg.textContent = "";
      msg.classList.remove("err");
    };
    const watch = async (id, jobId) => {
      if (!box.isConnected) return;
      try {
        const j = jobId ? await api(`/jobs/${jobId}`) : null;
        if (j && j.status === "running") {
          msg.textContent = `${j.message} (${Math.round(j.progress * 100)}%)`;
          setTimeout(() => watch(id, jobId), 2000);
          return;
        }
        const x = await api(`/compile/${id}`);
        if (x.status === "done") { msg.replaceChildren("Xong: ", link(id)); loadList(); }
        else { msg.textContent = `Ghép lỗi (${x.status}); xem log job ${jobId || ""}`; msg.classList.add("err"); }
      } catch (e) { msg.textContent = e.message; msg.classList.add("err"); }
      count();
    };
    const listBox = el("div");
    const loadList = async () => {
      let comps = [];
      try { comps = (await api("/compile")).filter((c) => c.series === name); } catch { return; }
      listBox.replaceChildren(...(comps.length ? [el("h4", {}, "Bản đã ghép"), el("ul", {}, comps.map((c) => el("li", {},
        `Tập ${c.episodes.join(", ")} — ${fmt(c.duration || 0)} — ${c.status} `, c.status === "done" ? link(c.id) : null,
        c.status === "done" ? " · " : null, c.status === "done" ? el("a", { href: "#", on: { click: (e) => { e.preventDefault(); showDraft(c.id); } } }, "Mô tả + chương") : null)))] : []));
    };
    const draftBox = el("div");
    const showDraft = async (id) => {
      try {
        const x = await api(`/compile/${id}`);
        const ta = el("textarea", { rows: 12, readonly: true, style: "width: 100%" });
        ta.value = `${x.publish.title}\n\n${x.publish.description}`;
        draftBox.replaceChildren(el("h4", {}, "Gợi ý tiêu đề / mô tả (có mốc chương)"), ta,
          el("div", { class: "actions" }, el("button", { type: "button", class: "small secondary",
            on: { click: () => navigator.clipboard?.writeText(ta.value).then(() => say("Đã copy")) } }, "Copy")));
      } catch (e) { say(e.message, true); }
    };
    api(`/compile/candidates?series=${encodeURIComponent(name)}`).then((cands) => {
      box.replaceChildren(box.firstChild,
        el("p", { class: "hint" }, `Mỗi Short 9:16 đặt giữa khung 1280×720 trên nền mờ, trước mỗi tập có thẻ 2 s "Tập N", âm lượng chuẩn hoá. `,
          "Kèm mốc chương cho mô tả YouTube. Chỉ liệt kê tập ", el("strong", {}, bible.title), " đã có video final."),
        cands.length ? el("ul", { class: "robo-compile-list" }, cands.map(row)) : el("p", { class: "hint" }, "Chưa có tập nào có video final."),
        el("div", { class: "actions" }, btn), msg, listBox, draftBox);
      loadList();
    }).catch((e) => { box.replaceChildren(box.firstChild, el("p", { class: "err" }, e.message)); });
    return box;
  }

  function paintCreate() {
    hideInspector();
    q("#robo-main")?.replaceChildren(
      el("h3", { class: "robo-title" }, "Video mới"),
      el("p", { class: "hint" }, "Để trống ô từ khoá rồi bấm AutoGen: AI tự nghĩ 5 ý tưởng, mỗi ý một hình thức kể khác nhau ",
        "(thế giới luật lạ, hành trình, nhật ký, phóng sự, giải thích, đếm ngược, so sánh, thử thách) và tránh hình thức, ",
        "kiểu kết đã dùng ở các video gần đây. Ô \"Ý của bạn\" không bắt buộc; điền thì AI xây câu chuyện quanh ý đó. ",
        "Điền ô \"Nguồn cảm hứng chế vibe\" thì cả 5 ý là kiểu chế vibe / parody: mượn không khí quen thuộc, nhân vật tự sáng tác, ",
        "tên nguồn bị kiểm tra và tự viết lại nếu lọt vào kịch bản hay bản soạn đăng. ",
        "Project được tạo khi bấm nút, tên thư mục tạm theo giờ; tiêu đề lấy từ ý tưởng được chọn."),
      el("p", { id: "robo-msg", class: "hint", role: "status" }),
      startForm(createAndStart, paintCreate));
  }

  async function createAndStart(auto = false) {
    const d = st.flow.draft, text = d.text.trim(), seconds = Number(d.seconds);
    if (d.mode === "idea" && !text) return say("Nhập ý tưởng", true);
    if (secError(d, seconds)) return say(secError(d, seconds), true);
    const what = d.mode === "idea" ? "AI WRITER viết kịch bản từ ý tưởng của bạn."
      : `AI WRITER đề xuất 5 ý tưởng${text ? " theo từ khoá" : " theo format kênh"}${auto ? "" : ", bạn chọn một"}.`;
    const autoNote = auto ? " Chạy tự động: tự chọn ý tưởng (ý đầu không bị cảnh báo trùng), tự duyệt kịch bản và duyệt hình, chạy tới mp4 + bản soạn đăng;"
      + " chỉ dừng khi có bước lỗi." : "";
    if (!await ask(`Tạo project mới trong robo-videos (chép khung từ khong_trong_luc, chưa có shot nào). ${what}${autoNote} Tiếp tục?`)) return;
    let r;
    try { r = await post("/projects", {}); } catch (e) { return say(e.message, true); }
    try {
      await post(`/projects/${r.name}/pipeline/start`, startBody(d, text, seconds, auto));
    } catch (e) { await ask(`Đã tạo ${r.name} nhưng chưa giao được cho WRITER: ${e.message}`, false); }
    st.tab = "flow";
    location.hash = `#/robo/${r.name}`;
  }

  // ---------- tab Kịch bản ----------
  function scriptApprBar() {
    const a = st.info.studio?.approvals?.script;
    return el("div", { id: "script-appr" },
      el("div", { class: "actions" },
        apprChip("script", "Kịch bản"),
        a?.valid ? el("button", { type: "button", class: "secondary", on: { click: () => setApproval("script", false) } }, "Bỏ duyệt")
          : el("button", { type: "button", on: { click: () => {
            if (["shotlist", "script"].some((k) => st.files[k]?.dirty)) return say("Lưu shotlist.md / script.txt trước khi duyệt", true);
            setApproval("script", true);
          } } }, a ? "Duyệt lại kịch bản" : "Duyệt kịch bản")),
      staleNote(a));
  }

  function scriptTab() {
    return [
      scriptApprBar(),
      el("p", { class: "hint" }, "Sửa shotlist.md hoặc script.txt sau khi duyệt thì mất duyệt. ",
        "Lưu bị từ chối nếu file đã bị sửa ở nơi khác (agent, editor) từ lúc mở, hoặc khi project đang render full / ghép."),
      el("h4", {}, "Shotlist"),
      fileEditor("shotlist", { preview: true, rows: 26 }),
      el("h4", {}, "Lời thoại"),
      fileEditor("script", { rows: 10 })];
  }

  // ---------- chấm từng shot ----------
  function shotsApprBar() {
    const a = st.info.studio?.approvals?.shots;
    return el("div", { id: "shots-appr" },
      el("div", { class: "actions" },
        apprChip("shots", "Hình"),
        a?.valid ? el("button", { type: "button", class: "secondary", on: { click: () => setApproval("shots", false) } }, "Bỏ duyệt hình")
          : el("button", { type: "button", on: { click: approveShots } }, a ? "Duyệt lại hình" : "Duyệt hình")),
      staleNote(a));
  }

  async function approveShots() {
    const list = st.info.shot_list, rv = st.info.studio?.review || {};
    const failed = list.filter((s) => s.status === "failed").map((s) => s.shot);
    if (failed.length) return say(`Còn shot FAILED: ${failed.join(", ")} — render test lại cho qua trước`, true);
    const bad = list.filter((s) => rv[s.shot]?.ok === false).map((s) => s.shot);
    if (bad.length) return say(`Còn shot chấm Lỗi: ${bad.join(", ")}`, true);
    const un = list.filter((s) => rv[s.shot]?.ok !== true).map((s) => s.shot);
    if (un.length && !await ask(`${un.length} shot chưa chấm OK (${un.join(", ")}). Vẫn duyệt hình?`)) return;
    await setApproval("shots", true);
  }

  async function setReview(shot, ok, note) {
    const cur = st.info.studio?.review?.[shot];
    try {
      st.info.studio = await api(`/projects/${st.project}/review/${shot}`, { method: "PUT",
        body: { ok, note: note ?? cur?.note ?? "" } });
      const s = st.info.shot_list.find((x) => x.shot === shot);
      q(`#shot-${shot}`)?.replaceWith(shotCard(s));
      paintAppr();
    } catch (e) { say(e.message, true); }
  }

  function reviewBox(s) {
    const rv = st.info.studio?.review?.[s.shot], img = s.image;
    const stale = rv && img && rv.img_mtime !== img.mtime;
    return el("div", { class: "review" },
      el("div", { class: "review-bar", role: "group", "aria-label": `Chấm ${s.shot}` },
        el("button", { type: "button", class: `small ${rv?.ok === true ? "pick-ok" : "secondary"}`, "aria-pressed": String(rv?.ok === true),
          on: { click: () => setReview(s.shot, rv?.ok === true ? null : true) } }, "OK"),
        el("button", { type: "button", class: `small ${rv?.ok === false ? "pick-bad" : "secondary"}`, "aria-pressed": String(rv?.ok === false),
          on: { click: () => setReview(s.shot, rv?.ok === false ? null : false) } }, "Lỗi"),
        stale ? el("span", { class: "badge warn", title: `Chấm lúc ${fmtAt(rv.at)}; ảnh mới hơn` }, "ảnh đã đổi sau khi chấm") : null),
      el("input", { type: "text", class: "review-note", maxlength: 2000, value: rv?.note || "",
        placeholder: "Ghi chú (vd: mặt vào vùng phụ đề)", "aria-label": `Ghi chú ${s.shot}`,
        on: { change: (e) => setReview(s.shot, rv?.ok ?? null, e.target.value) } }));
  }

  // ---------- brief (tab Agent) ----------
  const BRIEF_NOTE = "Tiêu đề phải có \"(edit ONLY shots/sNN.py, …)\" (engine three.js: three/sNN.tsx) để studio biết agent sửa file nào (khoá trùng file). " +
    "Không sửa được brief khi agent đó đang chạy.";

  function briefEditorView() {
    const key = st.briefEdit;
    if (!key) return null;
    const name = key.slice(6);
    return el("section", { class: "brief-ed" },
      el("h4", {}, key === "brief_common" ? "brief_common.md (quy tắc chung)" : `Brief ${name}`),
      fileEditor(key, { rows: 20, note: key === "brief_common" ? null : BRIEF_NOTE,
        extra: el("button", { type: "button", class: "small secondary", on: { click: async () => {
          if (st.files[key]?.dirty && !await ask("Đóng và bỏ phần chưa lưu?")) return;
          delete st.files[key]; st.briefEdit = ""; paintBriefEditor();
        } } }, "Đóng"),
        onSaved: (r, created) => {
          if (st.alog) st.alog.brief = "";
          if (created && key !== "brief_common") { st.agentSel = name; st.alog = null; }
          scheduleAgents(0);
        } }));
  }
  function paintBriefEditor() {
    const box = q("#agent-editor");
    if (box) box.replaceChildren(...[briefEditorView()].filter(Boolean));
  }
  async function editBrief(key) {
    if (st.briefEdit && st.briefEdit !== key && st.files[st.briefEdit]?.dirty
        && !await ask(`Bỏ phần chưa lưu của ${st.briefEdit}.md?`)) return;
    if (st.briefEdit && st.briefEdit !== key) delete st.files[st.briefEdit];
    st.briefEdit = key;
    paintBriefEditor();
    q("#agent-editor")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function briefToolbar() {
    const inp = el("input", { type: "text", id: "new-brief", maxlength: 16, placeholder: "vd H", "aria-label": "Tên agent mới",
      on: { input: (e) => { e.target.value = e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""); } } });
    return el("div", { class: "actions" },
      el("label", { class: "inline" }, "Tên agent mới (chữ hoa, số)", inp),
      el("button", { type: "button", class: "secondary", on: { click: () => {
        const n = inp.value;
        if (!/^[A-Z][A-Z0-9]{0,15}$/.test(n)) return say("Tên agent: bắt đầu bằng chữ hoa, chỉ chữ hoa và số", true);
        editBrief(`brief_${n}`);
      } } }, "Tạo / sửa brief"),
      el("button", { type: "button", class: "secondary", on: { click: () => editBrief("brief_common") } }, "Sửa brief_common.md"));
  }

  // ---------- âm thanh (WORKFLOW mục 8) ----------
  const AUDIO_STEP = { make: "tạo nhạc/SFX", mix: "mix", captions: "phụ đề" };
  const fmtDate = (t) => new Date(t * 1000).toLocaleString("vi-VN");

  function audioTab() {
    loadAudio();
    return [el("div", { id: "audio-panel" }, st.audio?.project === st.project ? audioView() : el("p", { class: "hint" }, "Đang tải..."))];
  }

  async function loadAudio() {
    const p = st.project;
    try {
      const a = await api(`/projects/${p}/audio`);
      if (p !== st.project) return;
      st.audio = { ...a, project: p };
    } catch (e) {
      st.audio = { error: e.message, project: p };
    }
    const box = q("#audio-panel");
    if (box) box.replaceChildren(audioView());
  }

  function fileRow(key, label) {
    const f = st.audio.files[key];
    return el("li", {}, el("code", {}, f.path), label ? ` — ${label}: ` : ": ",
      f.missing ? el("span", { class: "badge bad" }, "chưa có")
        : [fmtDate(f.mtime), ` · ${f.size < 1048576 ? `${Math.max(1, Math.round(f.size / 1024))} KB` : `${(f.size / 1048576).toFixed(1)} MB`}`,
          f.stale ? el("span", { class: "badge warn", title: `Cũ hơn: ${f.stale.join(", ")}` }, ` cũ hơn ${f.stale.join(", ")}`) : null]);
  }

  function player(key, label) {
    const f = st.audio.files[key];
    if (f.missing) return null;
    const src = fileUrl("robo", f.path, f.mtime);
    return el("figure", { class: "player" }, el("figcaption", {}, label, " ", el("a", { href: src, download: "" }, "Tải")),
      el("audio", { src, controls: true, preload: "none" }));
  }

  function lufsView(m, label) {
    if (!m) return el("p", { class: "hint" }, `${label}: chưa đo.`);
    const a = st.audio, off = m.i - a.target, bad = Math.abs(off) > a.tol;
    return el("div", { class: "lufs" },
      el("span", { class: `lufs-num ${bad ? "warn" : "ok"}` }, `${m.i} LUFS`),
      el("span", { class: `badge ${bad ? "warn" : "ok"}` }, bad ? `lệch ${off > 0 ? "+" : ""}${off.toFixed(1)} so với ${a.target}` : `≈ ${a.target}`),
      ` ${label} · LRA ${m.lra} LU · True peak `,
      el("span", { class: m.tp > -1 ? "err" : "" }, `${m.tp} dBFS`),
      ` · đo lúc ${fmtDate(m.at)}`,
      m.current ? null : el("span", { class: "badge warn" }, " file đã đổi sau lần đo"));
  }

  function audioView() {
    const a = st.audio;
    if (a.error) return el("p", { class: "err" }, a.error);
    const F = a.files, busy = st.job?.status === "running" && st.job.project === st.project && ["audio", "compose"].includes(st.job.kind);
    const btn = (label, fn, cls = "") => el("button", { type: "button", class: cls, disabled: busy, on: { click: fn } }, label);
    const bk = Object.entries(a.backups || {});
    return el("div", { class: "audio" },
      el("section", {},
        el("h4", {}, "1. Nhạc nền + SFX"),
        el("ul", { class: "files" }, fileRow("make_audio", "script"), fileRow("bgm", "nhạc nền"), fileRow("sfx", "ambience + SFX")),
        el("div", { class: "actions" }, btn("Chạy make_audio.py", () => runAudio("make"), F.make_audio.missing ? "secondary" : ""),
          el("small", { class: "hint" }, ` Python: ${a.python}`)),
        F.make_audio.missing ? el("p", { class: "hint" }, "Project chưa có audio/make_audio.py. File này do agent SOUND viết ở bước \"Âm thanh (SOUND)\" của tab Quy trình, chạy tự động sau khi duyệt hình + render full. Không dùng quy trình thì chép từ project khác (vd. khong_trong_luc) rồi sửa EV/MUS theo cảnh.") : null,
        el("div", { class: "players" }, player("bgm", "bgm.wav"), player("sfx", "sfx.wav"))),
      el("section", {},
        el("h4", {}, "2. Mix (giọng làm sidechain)"),
        el("ul", { class: "files" }, fileRow("voice", "giọng"), fileRow("mix", "bản mix")),
        el("div", { class: "actions" },
          btn("Mix", () => runAudio("mix")),
          btn("Đo lại LUFS", () => measure("mix"), "secondary"),
          btn("Đo giọng (voice.m4a)", () => measure("voice"), "secondary"),
          btn("Vẽ spectrogram", spectrum, "secondary")),
        el("p", { class: "hint" }, `Độ dài lấy từ DUR = ${a.duration ?? "?"} s trong build2.py. Mục tiêu ~${a.target} LUFS; lệch quá ±${a.tol} thì đánh dấu. Mix xong tự đo LUFS + vẽ spectrogram.`),
        lufsView(a.lufs.mix, "mix.m4a"),
        a.lufs.voice ? lufsView(a.lufs.voice, "voice.m4a") : null,
        el("div", { class: "players" }, player("mix", "mix.m4a"), player("voice", "voice.m4a")),
        a.spec ? el("figure", { class: "spec" },
          el("figcaption", {}, "Spectrogram mix.m4a ", a.spec.current ? "" : el("span", { class: "badge warn" }, "của bản mix cũ")),
          el("img", { src: fileUrl("state", "mix_spec.png", a.spec.mtime), alt: "Spectrogram của mix.m4a" })) : null,
        el("details", {}, el("summary", {}, "Lệnh mix"), el("pre", { class: "log" },
          `ffmpeg -i voice.m4a -i audio/bgm.wav -i audio/sfx.wav -filter_complex\n "[0]aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur=${a.duration},asplit=2[v][key];[1]volume=-10dB[m];\n  [m][key]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=350:makeup=1[md];[2]volume=-7dB[fx];\n  [v][md][fx]amix=inputs=3:normalize=0,alimiter=limit=0.89[o]"\n -map "[o]" -c:a aac -b:a 192k -t ${a.duration} audio/mix.m4a`))),
      el("section", {},
        el("h4", {}, "3. Phụ đề"),
        el("ul", { class: "files" }, fileRow("words", "mốc từ"), fileRow("script", "lời"), fileRow("make_captions", "script"), fileRow("captions", "phụ đề")),
        el("div", { class: "actions" }, btn("Chạy make_captions.py", () => runAudio("captions"))),
        el("p", { class: "hint" }, "Phụ đề được đốt vào video ở bước Ghép (tab Ghép).")),
      bk.length ? el("p", { class: "hint" }, "Bản sao lưu trước lần ghi đè gần nhất (output/robo/", st.project, "/backup/): ",
        bk.map(([k, t]) => `${F[k].path} (${fmtDate(t)})`).join(", ")) : null);
  }

  async function runAudio(step) {
    const F = st.audio.files;
    const over = { make: [F.bgm, F.sfx], mix: [F.mix], captions: [F.captions] }[step].filter((f) => !f.missing).map((f) => f.path);
    if (over.length && !await ask(`Ghi đè ${over.join(", ")} trong robo-videos/${st.project}? Bản cũ được chép vào output/robo/${st.project}/backup/.`)) return;
    try {
      startJob(await post(`/projects/${st.project}/audio/${step}`));
      say(`Đang chạy ${AUDIO_STEP[step]}`);
      q("#audio-panel")?.replaceChildren(audioView());
    } catch (e) { say(e.message, true); }
  }

  async function measure(target) {
    say(`Đang đo LUFS ${target}...`);
    try {
      const m = await post(`/projects/${st.project}/audio/lufs`, { target });
      say(`${target}: ${m.i} LUFS`);
      loadAudio();
    } catch (e) { say(e.message, true); }
  }

  async function spectrum() {
    say("Đang vẽ spectrogram...");
    try { await post(`/projects/${st.project}/audio/spectrum`); say("Đã vẽ spectrogram"); loadAudio(); } catch (e) { say(e.message, true); }
  }

  // ---------- đăng (WORKFLOW mục 10–11) ----------
  const REF_LABEL = ["mở đầu", "cao trào", "kết"];
  const EMOJI_RE = /\p{Extended_Pictographic}/gu;
  const chars = (s) => Array.from(s).length;

  function publishTab() {
    if (!(st.pub?.project === st.project && st.pub.dirty)) loadPublish();
    loadYt();
    return [el("div", { id: "pub-panel" }, st.pub?.project === st.project && st.pub.info ? pubView() : el("p", { class: "hint" }, "Đang tải..."))];
  }

  async function loadPublish() {
    const p = st.project;
    try {
      const info = await api(`/projects/${p}/publish`);
      if (p !== st.project || (st.pub?.project === p && st.pub.dirty)) return;
      setPub(p, info);
    } catch (e) {
      st.pub = { project: p, error: e.message };
    }
    q("#pub-panel")?.replaceChildren(pubView());
  }

  function setPub(p, info) {
    const old = st.pub?.project === p ? st.pub : null;
    const f = info.frames || 0;
    st.pub = { project: p, info, draft: structuredClone(info.data), dirty: false,
               refs: old?.refs || info.refs_meta?.frames?.slice() || (f ? [1, Math.round(f / 2), f] : [null, null, null]),
               cur: old?.cur || (f ? Math.round(f / 2) : 1) };
  }

  // thumbnail theo khổ video: Shorts dọc 9:16, tập dài ngang 16:9 (runner trả info.thumb_shape)
  const thumbShape = () => st.pub?.info?.thumb_shape === "16:9" ? "16:9" : "9:16";
  function defaultPrompt(d) {
    const wide = thumbShape() === "16:9";
    return `Dùng 3 ảnh tham chiếu đính kèm (cảnh trong video). Vẽ ảnh thumbnail ${wide ? "NGANG tỉ lệ 16:9 cho video YouTube" : "DỌC tỉ lệ 9:16 cho YouTube Shorts"}, ` +
      `phong cách đồ hoạ Roblox giống hệt ảnh tham chiếu (nhân vật, màu sắc, bối cảnh). Chủ thể chính ở giữa, khoảnh khắc cao trào, ` +
      `biểu cảm rõ. Chữ tiêu đề tiếng Việt lớn, đậm, dễ đọc, đúng dấu từng chữ: "${(d.title || "").replace(/#\S+/g, "").replace(EMOJI_RE, "").trim()}". ` +
      (wide ? `Để trống góc dưới bên phải (YouTube che bằng thời lượng video).` : `Để trống 20% phía dưới ảnh (không chữ, không chi tiết quan trọng).`);
  }

  function pubText(d) {
    return `${d.title}\n\n${d.description.trim()}\n\n${d.tags.join(", ")}`;
  }

  function pubChecks() {
    const d = st.pub.draft, tmax = st.pub.info.title_max;
    const n = chars(d.title), em = (d.title.match(EMOJI_RE) || []).length;
    const tagLen = d.tags.join(",").length;
    const item = (ok, text, warn) => el("li", { class: ok ? "ok" : warn ? "warn" : "err" }, ok ? "✓ " : "✗ ", text);
    return el("ul", { class: "checks" },
      item(n > 0 && n <= tmax, `Tiêu đề ${n}/${tmax} ký tự`),
      item(/#shorts\b/i.test(d.title), "Tiêu đề có #shorts"),
      item(em >= 1 && em <= 2, `1–2 emoji (đang có ${em})`, true),
      item(d.tags.length >= 10 && d.tags.length <= 20, `${d.tags.length} tag (cần 10–20)`),
      item(tagLen <= 500, `Tổng độ dài tag ${tagLen}/500`),
      item(/(^|\s)#\S/.test(d.description), "Mô tả có dòng hashtag", true),
      item(d.description.trim().length > 0 && d.description.trim().length <= 5000, `Mô tả ${d.description.trim().length} ký tự`));
  }

  function pubDirty() {
    st.pub.dirty = true;
    q("#pub-checks")?.replaceChildren(pubChecks());
    const s = q("#pub-state");
    if (s) s.replaceChildren(el("span", { class: "badge warn" }, "chưa lưu"));
  }

  async function copy(text, what) {
    try { await navigator.clipboard.writeText(text); say(`Đã copy ${what}`); } catch { say("Trình duyệt không cho copy", true); }
  }

  function pubView() {
    const P = st.pub;
    if (P.error) return el("p", { class: "err" }, P.error);
    const I = P.info, d = P.draft, F = I.files;
    const field = (key, label, attrs = {}, multi = false) => {
      const input = el(multi ? "textarea" : "input", { ...attrs, on: { input: (e) => {
        const v = e.target.value;
        d[key] = key === "alts" ? v.split("\n") : key === "tags" ? v.split(/[,\n]/).map((t) => t.trim()).filter(Boolean) : v;
        pubDirty();
      } } });
      input.value = key === "alts" ? d.alts.join("\n") : key === "tags" ? d.tags.join(", ") : d[key] ?? "";
      return el("label", { class: "field" }, el("span", {}, label), input);
    };
    const mdState = !I.md.exists ? el("span", { class: "badge" }, "chưa có publish.md")
      : I.md.same ? el("span", { class: "badge ok" }, "publish.md khớp bản soạn") : el("span", { class: "badge warn" }, "publish.md khác bản soạn");
    const src = { studio: `bản lưu studio ${I.saved_at ? fmtDate(I.saved_at) : ""}`, "publish.md": "đọc từ publish.md (chưa lưu trong studio)", new: "bản mới" }[I.source];
    return el("div", { class: "pub" },
      el("section", {},
        el("h4", {}, "1. Tiêu đề · mô tả · tag"),
        el("p", { class: "hint" }, "Nguồn: ", src, " · ", mdState, " ", el("span", { id: "pub-state" }, P.dirty ? el("span", { class: "badge warn" }, "chưa lưu") : null)),
        el("div", { class: "pub-form" },
          el("div", {},
            field("heading", "Tên video (dòng # của publish.md)", { maxlength: 200 }),
            field("title", "Tiêu đề (≤ 60 ký tự, tiếng Việt có dấu, 1–2 emoji, có #shorts)", { maxlength: 300 }),
            field("alts", "Phương án khác (mỗi dòng một tiêu đề)", { rows: 3 }, true),
            field("description", "Mô tả (2–3 câu, không lộ kết; dòng cuối là hashtag)", { rows: 6 }, true),
            field("tags", "Tag (phân cách bằng dấu phẩy; trộn Việt + Anh)", { rows: 3 }, true),
            field("pinned_comment", "Bình luận ghim (câu hỏi kéo bình luận; dán và ghim sau khi đăng)", { rows: 2, maxlength: 500 }, true),
            field("playlist", "Playlist (thêm video vào playlist này khi đăng)", { maxlength: 100 })),
          el("div", { id: "pub-checks" }, pubChecks())),
        el("div", { class: "actions" },
          el("button", { type: "button", on: { click: savePub } }, "Lưu"),
          el("button", { type: "button", class: "secondary", on: { click: exportPub } }, "Xuất publish.md"),
          el("button", { type: "button", class: "secondary", on: { click: () => copy(pubText(d), "tiêu đề + mô tả + tag") } }, "Copy tất cả"),
          el("button", { type: "button", class: "secondary", on: { click: () => copy(d.title, "tiêu đề") } }, "Copy tiêu đề"),
          el("button", { type: "button", class: "secondary", on: { click: () => copy(d.description.trim(), "mô tả") } }, "Copy mô tả"),
          el("button", { type: "button", class: "secondary", on: { click: () => copy(d.tags.join(", "), "tag") } }, "Copy tag"),
          (d.pinned_comment || "").trim() ? el("button", { type: "button", class: "secondary", on: { click: () => copy(d.pinned_comment.trim(), "bình luận ghim") } }, "Copy bình luận ghim") : null),
        el("p", { class: "hint" }, "Bản soạn lưu ở output/robo/", st.project, "/publish.json. \"Xuất publish.md\" ghi đè robo-videos/", st.project,
          "/publish.md (bản cũ chép vào output/robo/", st.project, "/backup/).")),
      refsSection(),
      thumbSection(),
      ytSection(),
      Object.keys(I.backups || {}).length ? el("p", { class: "hint" }, "Bản sao lưu gần nhất: ",
        Object.entries(I.backups).map(([k, t]) => `${k} (${fmtDate(t)})`).join(", ")) : null);
  }

  function refsSection() {
    const P = st.pub, I = P.info, n = I.frames;
    if (!n) return el("section", {}, el("h4", {}, "2. Ảnh tham chiếu"), el("p", { class: "hint" }, "Chưa có frames/ (render full trước)."));
    const frameSrc = (k) => fileUrl("robo", I.frames_dir === "frames_small"
      ? `frames_small/${String(k).padStart(4, "0")}.jpg` : `frames/${String(k).padStart(4, "0")}.png`, 1);
    const img = el("img", { class: "pub-frame", src: frameSrc(P.cur), alt: "Khung đang chọn" });
    const lab = el("span", {}, "");
    const setLab = () => lab.replaceChildren(`Khung ${P.cur}/${n} · ${((P.cur - 1) / 30).toFixed(2)} s`);
    setLab();
    let t = 0;
    const slider = el("input", { type: "range", min: 1, max: n, value: P.cur, on: { input: (e) => {
      P.cur = +e.target.value; setLab();
      clearTimeout(t); t = setTimeout(() => { img.src = frameSrc(P.cur); }, 150);
    } } });
    const slots = el("div", { class: "pub-slots" }, P.refs.map((k, i) => el("figure", {},
      k ? el("img", { src: frameSrc(k), alt: `Khung ref ${i + 1}`, on: { click: () => { P.cur = k; rerenderPub(); } } }) : el("div", { class: "empty" }, "trống"),
      el("figcaption", {}, `${i + 1}. ${REF_LABEL[i]}`, k ? ` · khung ${k}` : ""),
      el("button", { type: "button", class: "secondary", on: { click: () => { P.refs[i] = P.cur; rerenderPub(); } } }, "Lấy khung đang xem"))));
    const cur = [1, 2, 3].map((i) => F(`thumb/ref_${i}.jpg`)).filter(Boolean);
    return el("section", {},
      el("h4", {}, "2. Ảnh tham chiếu (3 khung: mở đầu / cao trào / kết)"),
      el("div", { class: "pub-picker" },
        el("div", {}, img, el("div", { class: "pub-slider" }, slider, lab),
          el("div", { class: "actions" },
            el("button", { type: "button", class: "secondary", on: { click: () => step(-30) } }, "−1 s"),
            el("button", { type: "button", class: "secondary", on: { click: () => step(-1) } }, "−1"),
            el("button", { type: "button", class: "secondary", on: { click: () => step(1) } }, "+1"),
            el("button", { type: "button", class: "secondary", on: { click: () => step(30) } }, "+1 s"))),
        el("div", {}, slots,
          el("div", { class: "actions" },
            el("button", { type: "button", disabled: P.refs.some((k) => !k), on: { click: exportRefs } }, "Xuất thumb/ref_1..3.jpg"),
            el("small", { class: "hint" }, " rộng 540 px + thumb/_refs3.jpg ghép ngang")),
          I.refs_meta ? el("p", { class: "hint" }, `Lần xuất gần nhất: khung ${I.refs_meta.frames.join(", ")} (${fmtDate(I.refs_meta.at)})`) : null,
          cur.length ? el("div", { class: "pub-cur" }, el("small", { class: "hint" }, "Đang có trong thumb/:"),
            el("div", {}, cur.map((f) => el("img", { src: fileUrl("robo", f.path, f.mtime), alt: f.path, title: `${f.path} · ${fmtDate(f.mtime)}` })))) : null)));
    function step(k) { P.cur = Math.min(n, Math.max(1, P.cur + k)); rerenderPub(); }
  }

  // thông tin file trong thumb/ kèm đường dẫn
  function F(path) {
    const f = st.pub.info.files[path];
    return f ? { ...f, path } : null;
  }

  function thumbSection() {
    const P = st.pub, d = P.draft, th = F("thumb/thumbnail.png");
    const prompt = el("textarea", { rows: 5, on: { input: (e) => { d.thumb_prompt = e.target.value; pubDirty(); } } });
    prompt.value = d.thumb_prompt || defaultPrompt(d);
    const shape = thumbShape(), want = shape === "16:9" ? 16 / 9 : 9 / 16;
    const ratio = th?.w ? th.w / th.h : null, ok = ratio && Math.abs(ratio - want) < 0.02;
    const file = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", on: { change: (e) => uploadThumb(e.target) } });
    const hasRefs = [1, 2, 3].some((i) => F(`thumb/ref_${i}.jpg`));
    const tj = st.job?.kind === "thumb" && st.job.project === P.project ? st.job : null;
    const tmsg = !hasRefs ? ["Chưa có thumb/ref_*.jpg: chọn 3 khung ở mục 2 rồi bấm Xuất ảnh tham chiếu trước khi tạo bằng AI.", false]
      : tj ? [`AI: ${tj.message}`, tj.status === "error"] : ["", false];
    return el("section", {},
      el("h4", {}, "3. Thumbnail"),
      el("p", { class: "hint" }, "Bấm \"Tạo bằng AI\": Gemini Neon xem thumb/ref_1..3.jpg + prompt dưới, viết prompt vẽ chi tiết; Gemini Flash Image vẽ ảnh đúng khổ video (Shorts 9:16, tập dài 16:9) và lưu thẳng vào thumb/thumbnail.png. Hoặc làm bằng ChatGPT trên Chrome: đính kèm ảnh ref, dán prompt, tải ảnh về rồi chọn file ở đây."),
      el("label", { class: "field" }, el("span", {}, "Prompt thumbnail (sửa được; lưu cùng bản soạn)"), prompt),
      el("div", { class: "actions" },
        el("button", { type: "button", disabled: !hasRefs || tj?.status === "running",
          title: "Neon (gemini-4-neon-xhigh) viết prompt vẽ, Flash (gemini-3.1-flash-image) vẽ; cần ảnh ref", on: { click: () => genThumb(prompt.value) } }, "Tạo thumbnail bằng AI"),
        el("button", { type: "button", class: "secondary", on: { click: () => copy(prompt.value, "prompt") } }, "Copy prompt"),
        el("button", { type: "button", class: "secondary", on: { click: () => { prompt.value = defaultPrompt(d); d.thumb_prompt = ""; pubDirty(); } } }, "Prompt mặc định theo tiêu đề")),
      el("p", { id: "thumb-status", class: `hint${tmsg[1] ? " err" : ""}`, role: "status" }, tmsg[0]),
      el("div", { class: "pub-thumb" },
        th ? el("figure", {}, el("img", { src: fileUrl("robo", th.path, th.mtime), alt: "thumbnail.png" }),
          el("figcaption", {}, `thumb/thumbnail.png · ${th.w}×${th.h} · ${(th.size / 1024 / 1024).toFixed(1)} MB · ${fmtDate(th.mtime)} `,
            el("span", { class: `badge ${ok ? "ok" : "warn"}` }, ok ? shape : `tỉ lệ ${ratio?.toFixed(3) ?? "?"} (≠ ${shape}, video này cần ${shape})`)))
          : el("p", { class: "hint" }, "Chưa có thumb/thumbnail.png."),
        el("label", { class: "field" }, el("span", {}, "Tải lên thumbnail (PNG/JPEG/WebP ≤ 20 MB, lưu thành PNG)"), file)));
  }

  // ---------- đăng lên YouTube ----------
  const YT_ACTIVE = ["uploading", "processing", "thumbnail"];
  const YT_PRIVACY = { private: "Riêng tư", unlisted: "Không công khai (ai có link mới xem được)", public: "Công khai ngay" };

  function ytState() {
    if (st.yt?.project !== st.project) {
      clearTimeout(st.yt?.timer);
      st.yt = { project: st.project, conf: null, info: null, error: "", msg: "", busy: false, timer: 0,
                form: { mode: "private", at: "", kids: "" } };
    }
    return st.yt;
  }

  async function loadYt() {
    const Y = ytState();
    clearTimeout(Y.timer);
    try {
      const [conf, info] = await Promise.all([api("/youtube"), api(`/projects/${Y.project}/youtube`)]);
      Y.conf = conf; Y.info = info; Y.error = "";
    } catch (e) { Y.error = e.message; }
    renderYt(Y);
  }

  function renderYt(Y) {
    if (Y !== st.yt || Y.project !== st.project) return;
    q("#yt-box")?.replaceChildren(...ytBody());
    clearTimeout(Y.timer);
    if (st.active && st.tab === "publish" && YT_ACTIVE.includes(Y.info?.upload?.status)) Y.timer = setTimeout(loadYt, 3000);
  }

  function ytSection() {
    ytState();
    return el("section", {}, el("h4", {}, "4. Đăng lên YouTube"), el("div", { id: "yt-box" }, ytBody()));
  }

  function ytBody() {
    const Y = ytState(), C = Y.conf, U = Y.info?.upload;
    if (Y.error) return [el("p", { class: "hint err" }, Y.error), el("button", { type: "button", class: "secondary", on: { click: loadYt } }, "Thử lại")];
    if (!C) return [el("p", { class: "hint" }, "Đang tải...")];
    if (!C.configured) return [el("p", { class: "hint" }, "Server chưa có YOUTUBE_CLIENT_ID và YOUTUBE_CLIENT_SECRET. Tạo OAuth client trong Google Cloud theo docs/youtube-upload.md, điền vào .env rồi chạy docker compose up -d app."),
      el("p", { class: "hint" }, "Redirect URI cần khai báo: ", el("code", {}, C.redirect_uri))];
    const link = (text, cls = "") => el("a", { class: `yt-connect ${cls}`, href: C.connect_url, target: "_blank", rel: "noopener" }, text);
    if (!C.connected) return [el("p", { class: "hint" }, C.expired ? "Kết nối với kênh đã hết hạn hoặc bị thu hồi." : "Chưa kết nối kênh. Chỉ cần làm một lần; Google sẽ hỏi bạn chọn tài khoản và kênh."),
      el("div", { class: "actions" }, link(C.expired ? "Kết nối lại YouTube" : "Kết nối YouTube"),
        el("button", { type: "button", class: "secondary", on: { click: loadYt } }, "Kiểm tra lại")), ytStatus(U)];
    const active = YT_ACTIVE.includes(U?.status);
    return [el("p", { class: "hint" }, "Kênh: ", el("strong", {}, C.channel?.title || "?"), " · ",
        link("Đổi kênh", "plain"), " · ", el("button", { type: "button", class: "small secondary", disabled: active, on: { click: ytDisconnect } }, "Ngắt kết nối")),
      ytStatus(U), active ? null : ytForm()].filter(Boolean);
  }

  function ytStatus(U) {
    if (!U) return null;
    const active = YT_ACTIVE.includes(U.status), pct = U.size ? Math.round(100 * (U.sent || 0) / U.size) : 0;
    const at = U.body?.status?.publishAt;
    const cls = U.status === "done" && !U.thumb_error ? "ok" : U.status === "error" ? "bad" : active ? "run" : "warn";
    return el("div", { class: "yt-status", role: "status" },
      el("p", {}, el("span", { class: `badge ${cls}` }, U.message), U.status === "uploading" ? ` ${pct}%` : ""),
      U.status === "uploading" ? el("progress", { max: 100, value: pct, "aria-label": "Tiến độ tải lên" }) : null,
      U.thumb_error ? el("p", { class: "hint err" }, "Thumbnail: ", U.thumb_error) : null,
      U.video_id ? el("p", { class: "hint" },
        el("a", { href: `https://www.youtube.com/watch?v=${encodeURIComponent(U.video_id)}`, target: "_blank", rel: "noopener" }, "Xem video"), " · ",
        el("a", { href: `https://studio.youtube.com/video/${encodeURIComponent(U.video_id)}/edit`, target: "_blank", rel: "noopener" }, "Mở trong YouTube Studio"),
        ` · ${U.channel?.title || ""} · `, at ? `hẹn công khai lúc ${fmtDate(Date.parse(at) / 1000)}` : YT_PRIVACY[U.body?.status?.privacyStatus] || "") : null,
      el("div", { class: "actions" },
        U.status === "uploading" ? el("button", { type: "button", class: "secondary", on: { click: () => ytPost("/cancel") } }, "Hủy tải lên") : null,
        U.can_retry ? el("button", { type: "button", on: { click: () => ytPost("/retry") } }, U.video_id ? "Thử đặt lại thumbnail" : "Chạy tiếp") : null));
  }

  function ytForm() {
    const Y = ytState(), F0 = Y.form, M = Y.info.mp4, th = F("thumb/thumbnail.png");
    const when = el("input", { type: "datetime-local", on: { input: (e) => { F0.at = e.target.value; } } });
    when.value = F0.at;
    const whenBox = el("label", { class: "field", hidden: F0.mode !== "schedule" }, el("span", {}, "Giờ công khai (theo giờ máy này, cách hiện tại ít nhất 15 phút)"), when);
    const pick = (label, key, opts) => {
      const s = el("select", { on: { change: (e) => { F0[key] = e.target.value; whenBox.hidden = F0.mode !== "schedule"; } } },
        opts.map(([v, t]) => el("option", { value: v }, t)));
      s.value = F0[key];
      return el("label", { class: "field" }, el("span", {}, label), s);
    };
    return el("div", {},
      M ? el("p", { class: "hint" }, `Gửi ${Y.project}.mp4 (${(M.size / 1048576).toFixed(1)} MB, ghép ${fmtDate(M.mtime)}) với tiêu đề, mô tả, tag ở mục 1`, th ? " và thumbnail ở mục 3." : ".")
        : el("p", { class: "hint err" }, `Chưa có ${Y.project}.mp4: ghép video ở tab Ghép trước.`),
      M && !th ? el("p", { class: "hint err" }, "Chưa có thumbnail: video sẽ dùng ảnh YouTube tự chọn.") : null,
      el("div", { class: "yt-form" },
        pick("Chế độ hiển thị", "mode", [["private", YT_PRIVACY.private], ["schedule", "Hẹn giờ công khai"], ["unlisted", YT_PRIVACY.unlisted], ["public", YT_PRIVACY.public]]),
        whenBox,
        pick("Nội dung dành cho trẻ em? (YouTube bắt buộc khai)", "kids", [["", "Chọn..."], ["no", "Không, không dành cho trẻ em"], ["yes", "Có, dành cho trẻ em"]])),
      el("div", { class: "actions" }, el("button", { type: "button", disabled: !M || Y.busy, on: { click: ytUpload } }, "Đăng lên YouTube")),
      el("p", { id: "yt-msg", class: "hint err", role: "alert" }, Y.msg));
  }

  function ytSay(Y, msg) { Y.msg = msg; const m = q("#yt-msg"); if (m) m.textContent = msg; if (msg) say(msg, true); }

  async function ytUpload() {
    const Y = ytState(), f = Y.form, sched = f.mode === "schedule", at = sched ? new Date(f.at) : null;
    ytSay(Y, "");
    if (!f.kids) return ytSay(Y, "Chọn video có dành cho trẻ em hay không");
    if (sched && (!f.at || isNaN(at))) return ytSay(Y, "Chọn giờ công khai");
    if (sched && at < Date.now() + 15 * 60e3) return ytSay(Y, "Giờ hẹn phải cách hiện tại ít nhất 15 phút");
    if (Y.busy) return;
    Y.busy = true;
    try {
      if (st.pub.dirty && !(await savePub())) return ytSay(Y, "Chưa lưu được bản soạn nên chưa đăng");
      const old = Y.info.upload;
      const again = !!old && (!!old.video_id || (old.status === "error" && old.can_retry));
      const show = sched ? `Riêng tư, tự công khai lúc ${at.toLocaleString("vi-VN")}` : YT_PRIVACY[f.mode];
      if (!await ask(`${again ? "Project này ĐÃ đăng (hoặc đang đăng dở) lên YouTube. Đăng thêm một video nữa?\n\n" : ""}Đăng lên kênh "${Y.conf.channel?.title}"?\n\n` +
        `Tiêu đề: ${st.pub.draft.title}\nChế độ: ${show}\nDành cho trẻ em: ${f.kids === "yes" ? "Có" : "Không"}\nThumbnail: ${F("thumb/thumbnail.png") ? "có" : "không có"}`)) return;
      Y.info = await post(`/projects/${Y.project}/youtube`, { privacy: sched ? "private" : f.mode, publish_at: sched ? at.toISOString() : null,
        made_for_kids: f.kids === "yes", again });
      say("Đang tải video lên YouTube");
    } catch (e) { ytSay(Y, e.message); } finally { Y.busy = false; renderYt(Y); }
  }

  async function ytPost(path) {
    const Y = ytState();
    try { Y.info = await post(`/projects/${Y.project}/youtube${path}`); } catch (e) { say(e.message, true); }
    loadYt();
  }

  async function ytDisconnect() {
    if (!await ask("Ngắt kết nối kênh YouTube? Video đã đăng không bị ảnh hưởng; muốn đăng tiếp thì phải kết nối lại.")) return;
    try { await post("/youtube/disconnect"); } catch (e) { say(e.message, true); }
    loadYt();
  }

  // kết nối xong ở tab khác rồi quay lại: cập nhật trạng thái kênh
  window.addEventListener("focus", () => { if (st.active && st.tab === "publish" && q("#yt-box") && !st.yt?.conf?.connected) loadYt(); });

  function rerenderPub() { q("#pub-panel")?.replaceChildren(pubView()); }

  async function savePub() {
    const P = st.pub, d = P.draft;
    const body = { ...d, alts: d.alts.map((a) => a.trim()).filter(Boolean), thumb_prompt: d.thumb_prompt || "" };
    try {
      const info = await api(`/projects/${P.project}/publish`, { method: "PUT", body });
      setPub(P.project, info);
      say("Đã lưu bản soạn đăng");
      rerenderPub();
      return true;
    } catch (e) { say(e.message, true); return false; }
  }

  async function exportPub() {
    const P = st.pub;
    if (P.dirty && !(await savePub())) return;
    const I = st.pub.info;
    if (I.md.same) { say("publish.md đã khớp bản soạn, không cần ghi"); return; }
    if (I.md.exists && !await ask(`Ghi đè robo-videos/${P.project}/publish.md? Bản cũ chép vào output/robo/${P.project}/backup/.`)) return;
    try {
      setPub(P.project, await post(`/projects/${P.project}/publish/export`));
      say("Đã xuất publish.md");
      rerenderPub();
    } catch (e) { say(e.message, true); }
  }

  async function exportRefs() {
    const P = st.pub, have = [1, 2, 3].map((i) => F(`thumb/ref_${i}.jpg`)).concat(F("thumb/_refs3.jpg")).filter(Boolean);
    if (have.length && !await ask(`Ghi đè ${have.map((f) => f.path).join(", ")} bằng khung ${P.refs.join(", ")}? Bản cũ chép vào output/robo/${P.project}/backup/.`)) return;
    try {
      const info = await post(`/projects/${P.project}/publish/refs`, { frames: P.refs });
      const draft = P.dirty ? P.draft : null;
      setPub(P.project, info);
      if (draft) { st.pub.draft = draft; st.pub.dirty = true; }
      say("Đã xuất ảnh ref");
      rerenderPub();
    } catch (e) { say(e.message, true); }
  }

  function thumbSay(msg, isErr = false) {  // báo ngay dưới nút (dòng say() ở đầu trang dễ bị khuất)
    say(msg, isErr);
    const m = q("#thumb-status");
    if (m) { m.textContent = msg; m.classList.toggle("err", isErr); }
  }

  async function genThumb(text) {
    const P = st.pub;
    if (!text.trim()) { thumbSay("Prompt thumbnail trống", true); return; }
    if (![1, 2, 3].some((i) => F(`thumb/ref_${i}.jpg`))) { thumbSay("Chưa có thumb/ref_*.jpg: bấm Xuất ảnh tham chiếu trước", true); return; }
    const th = F("thumb/thumbnail.png");
    if (!await ask(`Tạo thumbnail bằng AI (Neon viết prompt + Flash vẽ, khoảng 1–3 phút)?` +
      (th ? `
Ảnh xong sẽ ghi đè robo-videos/${P.project}/thumb/thumbnail.png; bản cũ chép vào output/robo/${P.project}/backup/.` : ""))) return;
    if (P.dirty && !(await savePub())) return;
    try {
      thumbSay("Đang gửi yêu cầu...");
      startJob(await post(`/projects/${P.project}/publish/thumb_gen`, { prompt: text }));
      rerenderPub();
      thumbSay("AI: đang tạo thumbnail (khoảng 1–3 phút), log ở khung job đầu trang");
    } catch (e) { thumbSay(e.message, true); }
  }

  async function refreshPub(p) {  // tải lại thông tin file đăng, giữ bản soạn đang sửa dở
    try {
      const info = await api(`/projects/${p}/publish`);
      if (st.pub?.project !== p) return;
      const draft = st.pub.dirty ? st.pub.draft : null;
      setPub(p, info);
      if (draft) { st.pub.draft = draft; st.pub.dirty = true; }
      rerenderPub();
    } catch { /* lỗi đã hiện ở job */ }
  }

  async function uploadThumb(input) {
    const P = st.pub, f = input.files[0];
    if (!f) return;
    if (f.size > 20 * 1024 * 1024) { say("Ảnh quá 20 MB", true); input.value = ""; return; }
    if (F("thumb/thumbnail.png") && !await ask(`Ghi đè robo-videos/${P.project}/thumb/thumbnail.png bằng ${f.name}? Bản cũ chép vào output/robo/${P.project}/backup/.`)) { input.value = ""; return; }
    say("Đang tải thumbnail lên...");
    try {
      const res = await fetch(`${API}/projects/${P.project}/publish/thumbnail`, { method: "PUT", headers: { "Content-Type": "application/octet-stream" }, body: f });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : res.statusText);
      const draft = P.dirty ? P.draft : null;
      setPub(P.project, data);
      if (draft) { st.pub.draft = draft; st.pub.dirty = true; }
      say("Đã lưu thumbnail.png");
      rerenderPub();
    } catch (e) { say(e.message, true); input.value = ""; }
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
    const j = st.job, box = q("#robo-job"), idle = q("#insp-idle");
    if (idle) idle.hidden = !!j;
    if (!box) return;
    box.hidden = !j;
    if (!j) return;
    q("#job-title").textContent = `${KIND[j.kind]}${j.kind === "audio" ? ` (${AUDIO_STEP[j.params.step] || j.params.step})` : ""} · `;
    q("#job-msg").textContent = j.message;
    q("#job-msg").classList.toggle("err", j.status === "error");
    q("#job-cancel").hidden = j.status !== "running";
    q("#job-bar").style.width = `${Math.round(j.progress * 100)}%`;
    const unit = j.kind === "test" ? "shot" : j.kind === "agent" ? "lần thử" : "khung";
    const parts = j.total ? [`${j.done}/${j.total} ${unit} (${Math.round(j.progress * 100)}%)`] : [];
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
      if (j.kind === "thumb" && j.project === st.pub?.project) thumbSay(`AI: ${j.message}`, j.status === "error");
      if (j.status !== "running") {
        if (j.kind === "thumb") refreshPub(j.project);
        loadDetail(); loadProjects(); loadHealth(); return;
      }
      // ảnh khung mới nhất / ảnh shot vừa render: tải lại chi tiết mỗi 5 giây
      if (Date.now() - st.detailAt > 5000 && j.project === st.project && !["flow", "script", "audio", "publish"].includes(st.tab)) {
        const log = q("#job-log")?.textContent, open = q("#robo-job details")?.open;
        await loadDetail();
        q("#job-log").textContent = log || "";
        if (open) q("#robo-job details").open = true;
      }
    } catch (e) { say(e.message, true); }
    schedulePoll(1500);
  }

  async function cancelJob() {
    if (!st.job || !await ask("Hủy job đang chạy?")) return;
    try { st.job = await post(`/jobs/${st.job.id}/cancel`); renderJob(); } catch (e) { say(e.message, true); }
  }

  async function attachRunningJob() {
    try {
      const list = await api(`/jobs?project=${st.project}`);
      const mine = list.filter((x) => x.kind !== "agent");  // agent có khung riêng ở tab Agent
      const j = mine.find((x) => x.status === "running") || mine[0];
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
    if (!project) {
      hideInspector();
      if (st.pendingNew) { st.pendingNew = false; paintCreate(); }
      else if (st.pendingSeries) { st.pendingSeries = false; paintSeries(); }
      else if (st.pendingKho) { st.pendingKho = false; paintKho(); }
      else q("#robo-main").replaceChildren(el("p", { class: "hint" }, "Chọn một project bên trái."));
      return;
    }
    if (changed) { st.job = null; st.inspMode = "auto"; st.selected.clear(); clearTimeout(st.pollTimer); st.agents = null; st.agentSel = ""; st.alog = null;
      st.files = {}; st.briefEdit = ""; st.flow = newFlow(); clearTimeout(st.flowTimer); }
    await loadDetail();
    if (changed) attachRunningJob();
  }

  function close() {
    if (!st.active) return;
    st.active = false;
    clearInterval(st.healthTimer);
    clearTimeout(st.pollTimer);
    clearTimeout(st.agentTimer);
    clearTimeout(st.flowTimer);
  }

  window.addEventListener("beforeunload", (e) => { if (st.active && anyDirty()) { e.preventDefault(); e.returnValue = ""; } });

  window.roboStudio = { open, close };
})();
