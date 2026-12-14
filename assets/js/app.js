/* CS Course app: theme, search, progress, code runners, quizzes, offline app. No build step, no dependencies. */
(function () {
  "use strict";
  const ROOT = document.body.dataset.root || "";
  const NEEDS = JSON.parse(document.body.dataset.needs || "[]");
  const PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.27.2/full/";
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));

  // ------------------------------------------------------------ storage
  const KEY = "cs-progress-v1";
  function load() {
    try { return Object.assign({ lessons: {}, quizzes: {}, last: null }, JSON.parse(localStorage.getItem(KEY) || "{}")); }
    catch (e) { return { lessons: {}, quizzes: {}, last: null }; }
  }
  function save(p) { try { localStorage.setItem(KEY, JSON.stringify(p)); } catch (e) { /* storage full or blocked */ } }
  let P = load();

  // ------------------------------------------------------------ theme
  const themeBtn = $("#theme-toggle");
  if (themeBtn) themeBtn.addEventListener("click", () => {
    const cur = document.documentElement.dataset.theme ||
      (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const next = cur === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("cs-theme", next);
  });

  // ------------------------------------------------------------ app install + offline
  if ("serviceWorker" in navigator && location.protocol !== "file:") {
    navigator.serviceWorker.register(ROOT + "sw.js").catch(() => {});
  }
  let deferredPrompt = null;
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault(); deferredPrompt = e;
    const b = $("#install-btn"); if (b) b.hidden = false;
  });
  const installBtn = $("#install-btn");
  if (installBtn) installBtn.addEventListener("click", async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt(); await deferredPrompt.userChoice; deferredPrompt = null; installBtn.hidden = true;
  });

  // ------------------------------------------------------------ maths
  function loadScript(src) {
    return new Promise((res, rej) => {
      const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = () => rej(new Error("Could not load " + src));
      document.head.appendChild(s);
    });
  }
  async function renderMath(el) {
    if (!$(".arithmatex", el || document)) return;
    if (!window.renderMathInElement) {
      await loadScript(ROOT + "assets/vendor/katex/katex.min.js");
      await loadScript(ROOT + "assets/vendor/katex/contrib/auto-render.min.js");
    }
    $$(".arithmatex", el || document).forEach((n) => window.renderMathInElement(n, {
      delimiters: [{ left: "\\[", right: "\\]", display: true }, { left: "\\(", right: "\\)", display: false }],
      throwOnError: false,
    }));
  }
  renderMath().catch(() => {});

  // ------------------------------------------------------------ search
  const sPanel = $("#search-panel"), sInput = $("#search-input"), sResults = $("#search-results");
  let sIndex = null;
  async function openSearch() {
    sPanel.hidden = false; sInput.focus();
    if (!sIndex) {
      try { sIndex = await (await fetch(ROOT + "search-index.json")).json(); } catch (e) { sIndex = { lessons: [], modules: [] }; }
    }
  }
  const sOpen = $("#search-open");
  if (sOpen) sOpen.addEventListener("click", () => (sPanel.hidden ? openSearch() : (sPanel.hidden = true)));
  document.addEventListener("keydown", (e) => {
    if ((e.key === "/" || (e.key === "k" && (e.ctrlKey || e.metaKey))) && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
      e.preventDefault(); openSearch();
    } else if (e.key === "Escape" && sPanel && !sPanel.hidden) { sPanel.hidden = true; }
  });
  function score(item, terms) {
    let s = 0;
    const t = (item.t || "").toLowerCase(), h = (item.h || []).join(" ").toLowerCase(),
      x = (item.x || item.s || "").toLowerCase(), m = (item.m || "").toLowerCase(), ls = (item.ls || []).join(" ").toLowerCase();
    for (const w of terms) {
      let hit = false;
      if (t.includes(w)) { s += 10; hit = true; }
      if (h.includes(w) || ls.includes(w)) { s += 4; hit = true; }
      if (m.includes(w)) { s += 2; hit = true; }
      if (x.includes(w)) { s += 1; hit = true; }
      if (!hit) return 0;
    }
    return s;
  }
  if (sInput) sInput.addEventListener("input", () => {
    const q = sInput.value.trim().toLowerCase();
    sResults.innerHTML = "";
    if (!q || !sIndex) return;
    const terms = q.split(/\s+/);
    const all = [...sIndex.modules.map((m) => ({ ...m, kind: "Module" })), ...sIndex.lessons.map((l) => ({ ...l, kind: "Lesson" }))];
    const hits = all.map((it) => [score(it, terms), it]).filter((p) => p[0] > 0).sort((a, b) => b[0] - a[0]).slice(0, 25);
    if (!hits.length) { sResults.innerHTML = '<li class="muted">Nothing found. Try fewer or different words.</li>'; return; }
    for (const [, it] of hits) {
      const li = document.createElement("li");
      const a = document.createElement("a"); a.href = ROOT + it.u;
      a.textContent = it.t;
      const sub = document.createElement("span"); sub.className = "sr-sub";
      sub.textContent = `${it.kind} · ${it.kind === "Lesson" ? it.m + " · " : ""}${it.tr} · Level ${it.l}`;
      a.appendChild(sub); li.appendChild(a); sResults.appendChild(li);
    }
  });

  // ------------------------------------------------------------ lesson progress
  const lessonEl = $(".lesson[data-lesson-id]");
  if (lessonEl) {
    P.last = { url: location.pathname.split("/").slice(-3).join("/"), title: $("h1").textContent, at: Date.now() };
    save(P);
  }
  $$(".btn-complete").forEach((b) => {
    const id = b.dataset.lessonId;
    const paint = () => {
      const done = !!P.lessons[id];
      b.classList.toggle("done", done);
      b.textContent = done ? "✓ Completed (tap to undo)" : "Mark lesson as complete";
    };
    paint();
    b.addEventListener("click", () => {
      if (P.lessons[id]) delete P.lessons[id]; else P.lessons[id] = Date.now();
      save(P); paint();
    });
  });
  $$(".lesson-item[data-lesson-id]").forEach((li) => li.classList.toggle("done", !!P.lessons[li.dataset.lessonId]));
  $$("[data-module-progress]").forEach((bar) => {
    const mid = bar.dataset.moduleProgress, tot = +bar.dataset.total;
    const done = Object.keys(P.lessons).filter((k) => k.startsWith(mid + "/")).length;
    const fill = bar.firstElementChild; if (fill) fill.style.width = (tot ? (100 * done) / tot : 0) + "%";
    bar.title = `${done} of ${tot} lessons completed`;
  });
  $$(".quiz-best[data-quiz-id]").forEach((el) => {
    const q = P.quizzes[el.dataset.quizId];
    if (q) {
      const vals = Object.values(q.answers || {});
      const right = vals.filter(Boolean).length;
      if (vals.length) el.textContent = `You: ${right} right of ${vals.length} answered`;
    }
  });
  const cont = $("#continue-link");
  if (cont && P.last && P.last.url) { cont.href = ROOT + P.last.url; cont.textContent = "Continue: " + P.last.title; cont.hidden = false; }

  // ------------------------------------------------------------ progress page
  const proot = $("#progress-root");
  if (proot) {
    fetch(ROOT + "course.json").then((r) => r.json()).then((C) => {
      const doneLessons = Object.keys(P.lessons).length;
      const totalReady = C.modules.reduce((a, m) => a + m.ready.length, 0);
      let html = `<p><strong>${doneLessons}</strong> lessons completed of ${totalReady} ready so far.</p>`;
      const started = C.modules.filter((m) => Object.keys(P.lessons).some((k) => k.startsWith(m.id + "/")) || P.quizzes[m.id]);
      if (!started.length) html += `<p class="muted">You haven't started yet. <a href="${ROOT}curriculum.html">Pick a module from the course map.</a></p>`;
      else {
        html += "<ul>";
        for (const m of started) {
          const d = Object.keys(P.lessons).filter((k) => k.startsWith(m.id + "/")).length;
          const q = P.quizzes[m.id]; const vals = q ? Object.values(q.answers || {}) : [];
          html += `<li><a href="${ROOT}modules/${m.id}.html">${m.t}</a>: ${d}/${m.n} lessons` +
            (vals.length ? `, quiz ${vals.filter(Boolean).length} right of ${vals.length} answered (of ${m.q})` : "") + "</li>";
        }
        html += "</ul>";
      }
      if (P.last) html += `<p>Last opened: <a href="${ROOT}${P.last.url}">${P.last.title}</a></p>`;
      proot.innerHTML = html;
    }).catch(() => { proot.innerHTML = "<p>Open this page online once to load the course list.</p>"; });
    $("#export-progress").addEventListener("click", () => {
      const blob = new Blob([JSON.stringify(P, null, 1)], { type: "application/json" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "cs-course-progress.json"; a.click();
    });
    $("#import-progress").addEventListener("change", async (e) => {
      const f = e.target.files[0]; if (!f) return;
      try { const data = JSON.parse(await f.text()); P = Object.assign({ lessons: {}, quizzes: {} }, data); save(P); location.reload(); }
      catch (err) { alert("That file is not a progress file from this course."); }
    });
    $("#clear-progress").addEventListener("click", () => {
      if (confirm("Clear all your progress on this device? This can't be undone.")) { localStorage.removeItem(KEY); location.reload(); }
    });
  }

  // ------------------------------------------------------------ questions
  const quizPage = $(".quizpage[data-quiz-id]");
  const quizId = quizPage ? quizPage.dataset.quizId : null;
  function checkQuestion(card, record = true) {
    const ans = card.dataset.answer.split(",").filter((x) => x !== "").map(Number).sort();
    const inputs = $$("input", card);
    const chosen = inputs.filter((i) => i.checked).map((i) => +i.value).sort();
    const res = $(".q-result", card);
    if (!chosen.length) { res.textContent = "Pick an answer first."; res.className = "q-result"; return null; }
    const ok = chosen.length === ans.length && chosen.every((v, i) => v === ans[i]);
    inputs.forEach((inp) => {
      const opt = inp.closest(".opt"); const v = +inp.value;
      opt.classList.remove("correct", "wrong", "missed");
      if (ans.includes(v) && inp.checked) opt.classList.add("correct");
      else if (!ans.includes(v) && inp.checked) opt.classList.add("wrong");
      else if (ans.includes(v)) opt.classList.add("missed");
    });
    if (ok) { res.textContent = "✓ Correct"; res.className = "q-result right"; }
    else {
      const n = ans.length;
      res.textContent = card.dataset.type === "multi" ? `✗ Not quite: there ${n === 1 ? "is 1 correct option" : "are " + n + " correct options"}` : "✗ Not quite";
      res.className = "q-result wrong";
    }
    const sol = $(".q-solution", card); if (sol && !ok) sol.open = true;
    card.dataset.state = ok ? "right" : "wrong";
    if (record && quizId && card.dataset.qid) {
      P.quizzes[quizId] = P.quizzes[quizId] || { answers: {} };
      P.quizzes[quizId].answers[card.dataset.qid] = ok; save(P);
      updateScore();
    }
    return ok;
  }
  $$(".q").forEach((card) => {
    const btn = $(".btn-check", card);
    if (btn) btn.addEventListener("click", () => checkQuestion(card));
    $$("input", card).forEach((i) => i.addEventListener("change", () => { $(".q-result", card).textContent = ""; $$(".opt", card).forEach((o) => o.classList.remove("correct", "wrong", "missed")); }));
  });
  function updateScore() {
    const el = $("#qf-score"); if (!el || !quizId) return;
    const all = $$(".qlist .q").length;
    const a = (P.quizzes[quizId] || { answers: {} }).answers;
    const vals = Object.values(a); const right = vals.filter(Boolean).length;
    el.textContent = `Score: ${right} right · ${vals.length - right} wrong · ${all - vals.length} not answered`;
  }
  if (quizPage) {
    const a = (P.quizzes[quizId] || { answers: {} }).answers;
    $$(".qlist .q").forEach((c) => { if (c.dataset.qid in a) c.dataset.state = a[c.dataset.qid] ? "right" : "wrong"; });
    updateScore();
    const applyFilters = () => {
      const lv = $("#qf-level").value, ty = $("#qf-type").value, st = $("#qf-state").value;
      $$(".qlist .q").forEach((c) => {
        let show = (!lv || c.dataset.level === lv) && (!ty || c.dataset.type === ty);
        if (st === "unanswered") show = show && !c.dataset.state;
        if (st === "wrong") show = show && c.dataset.state === "wrong";
        c.hidden = !show;
      });
    };
    ["#qf-level", "#qf-type", "#qf-state"].forEach((s) => $(s).addEventListener("change", applyFilters));
    $("#qf-shuffle").addEventListener("click", () => {
      const list = $(".qlist"); const cards = $$(".q", list);
      for (let i = cards.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [cards[i], cards[j]] = [cards[j], cards[i]]; }
      cards.forEach((c, i) => { list.appendChild(c); $(".q-num", c).textContent = "Q" + (i + 1); });
    });
    $("#qf-check-all").addEventListener("click", () => {
      $$(".qlist .q").forEach((c) => { if (!c.hidden && $$("input", c).some((i) => i.checked)) checkQuestion(c); });
    });
    $("#qf-reset").addEventListener("click", () => {
      if (!confirm("Clear your answers for this quiz and start again?")) return;
      delete P.quizzes[quizId]; save(P);
      $$(".qlist .q").forEach((c) => {
        delete c.dataset.state; $$("input", c).forEach((i) => (i.checked = false));
        $$(".opt", c).forEach((o) => o.classList.remove("correct", "wrong", "missed"));
        $(".q-result", c).textContent = ""; $(".q-solution", c).open = false;
      });
      updateScore();
    });
  }

  // ------------------------------------------------------------ code runners
  function outEl(runner) { const o = $(".runner-out", runner); o.hidden = false; return o; }
  function write(o, text, cls) {
    const span = document.createElement("span"); if (cls) span.className = cls; span.textContent = text; o.appendChild(span);
  }

  let pyPromise = null;
  function getPython(o) {
    if (!pyPromise) {
      write(o, "Loading Python (first run only, about 10 MB)…\n", "info");
      pyPromise = (async () => {
        if (!window.loadPyodide) await loadScript(PYODIDE_URL + "pyodide.js");
        const py = await window.loadPyodide({ indexURL: PYODIDE_URL });
        py.runPython(`
import sys, io, os
os.environ["MPLBACKEND"] = "AGG"
def __cs_figs():
    if "matplotlib.pyplot" not in sys.modules:
        return []
    import matplotlib.pyplot as plt, base64
    out = []
    for n in plt.get_fignums():
        buf = io.BytesIO(); plt.figure(n).savefig(buf, format="png", dpi=110, bbox_inches="tight")
        out.append(base64.b64encode(buf.getvalue()).decode())
    plt.close("all")
    return out
`);
        return py;
      })();
      pyPromise.catch(() => { pyPromise = null; });
    }
    return pyPromise;
  }
  async function runPython(code, tests, o) {
    const py = await getPython(o);
    const full = tests ? code + "\n\n# ---- tests ----\n" + tests : code;
    py.setStdout({ batched: (s) => write(o, s + "\n") });
    py.setStderr({ batched: (s) => write(o, s + "\n", "err") });
    py.setStdin({ stdin: () => { const v = prompt("Your program is asking for input:"); return v === null ? "" : v; } });
    try { await py.loadPackagesFromImports(full, { messageCallback: (m) => write(o, m + "\n", "info"), errorCallback: (m) => write(o, m + "\n", "err") }); } catch (e) { /* offline: try anyway */ }
    const globals = py.globals.get("dict")();
    globals.set("__name__", "__main__");
    try {
      await py.runPythonAsync(full, { globals });
      if (tests) write(o, "\n✓ All tests passed. Well done!\n", "ok");
    } catch (e) {
      let msg = String(e.message || e);
      const lines = msg.split("\n");
      const idx = lines.findIndex((l) => l.includes('File "<exec>"'));
      msg = idx >= 0 ? "Traceback (most recent call last):\n" + lines.slice(idx).join("\n") : msg;
      if (tests && /AssertionError/.test(msg)) write(o, "\n✗ A test failed. Read the message below, fix your code and run again.\n", "err");
      write(o, msg.trim() + "\n", "err");
    } finally {
      try {
        const figs = py.globals.get("__cs_figs")().toJs();
        for (const b64 of figs) { const img = document.createElement("img"); img.src = "data:image/png;base64," + b64; img.alt = "Plot made by the code above"; o.appendChild(img); }
      } catch (e) { /* no plots */ }
      globals.destroy && globals.destroy();
    }
  }

  async function runJS(code, tests, o) {
    const fmt = (a) => a.map((x) => typeof x === "string" ? x : (() => { try { return JSON.stringify(x); } catch (e) { return String(x); } })()).join(" ");
    const fakeConsole = { log: (...a) => write(o, fmt(a) + "\n"), info: (...a) => write(o, fmt(a) + "\n"), warn: (...a) => write(o, fmt(a) + "\n", "info"), error: (...a) => write(o, fmt(a) + "\n", "err"), table: (...a) => write(o, fmt(a) + "\n") };
    const assert = (cond, msg) => { if (!cond) throw new Error("Assertion failed" + (msg ? ": " + msg : "")); };
    try {
      const fn = new Function("console", "assert", `"use strict"; return (async () => {\n${code}\n${tests ? "\n// tests\n" + tests : ""}\n})();`);
      await fn(fakeConsole, assert);
      if (tests) write(o, "\n✓ All tests passed. Well done!\n", "ok");
    } catch (e) { write(o, (e && e.stack ? e.name + ": " + e.message : String(e)) + "\n", "err"); }
  }

  let sqlDbPromise = null;
  function getDb() {
    if (!sqlDbPromise) {
      sqlDbPromise = (async () => {
        if (!window.initSqlJs) await loadScript(ROOT + "assets/vendor/sqljs/sql-wasm.js");
        const SQL = await window.initSqlJs({ locateFile: (f) => ROOT + "assets/vendor/sqljs/" + f });
        return new SQL.Database();
      })();
    }
    return sqlDbPromise;
  }
  async function runSQL(code, tests, o) {
    const db = await getDb();
    try {
      const results = db.exec(code + (tests ? "\n" + tests : ""));
      if (!results.length) write(o, "Done. (No rows to show.)\n", "info");
      for (const r of results) {
        const t = document.createElement("table");
        const hr = document.createElement("tr");
        r.columns.forEach((c) => { const th = document.createElement("th"); th.textContent = c; hr.appendChild(th); });
        t.appendChild(hr);
        r.values.slice(0, 200).forEach((row) => {
          const tr = document.createElement("tr");
          row.forEach((v) => { const td = document.createElement("td"); td.textContent = v === null ? "NULL" : v; tr.appendChild(td); });
          t.appendChild(tr);
        });
        o.appendChild(t);
        write(o, `${r.values.length} row${r.values.length === 1 ? "" : "s"}\n`, "info");
      }
      if (tests) write(o, "\n✓ All tests passed. Well done!\n", "ok");
    } catch (e) { write(o, "Error: " + e.message + "\n", "err"); }
  }

  $$(".runner").forEach((r) => {
    const ta = $(".code-input", r), btn = $(".btn-run", r), reset = $(".btn-reset", r);
    const orig = $(".orig-src", r).textContent;
    const testEl = $(".test-src", r); const tests = testEl ? testEl.textContent : "";
    const fit = () => { ta.style.height = "auto"; ta.style.height = Math.min(ta.scrollHeight + 4, 700) + "px"; };
    requestAnimationFrame(fit);
    ta.addEventListener("input", fit);
    ta.addEventListener("keydown", (e) => {
      if (e.key === "Tab" && !e.shiftKey) {
        e.preventDefault(); const s = ta.selectionStart, en = ta.selectionEnd;
        ta.value = ta.value.slice(0, s) + "    " + ta.value.slice(en); ta.selectionStart = ta.selectionEnd = s + 4;
      } else if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); btn.click(); }
    });
    reset.addEventListener("click", () => { ta.value = orig; fit(); const o = $(".runner-out", r); o.hidden = true; o.innerHTML = ""; });
    btn.addEventListener("click", async () => {
      const o = outEl(r); o.innerHTML = ""; btn.disabled = true;
      const lang = r.dataset.lang;
      try {
        if (lang === "python") await runPython(ta.value, r.dataset.mode === "test" ? tests : "", o);
        else if (lang === "javascript") await runJS(ta.value, r.dataset.mode === "test" ? tests : "", o);
        else if (lang === "sql") await runSQL(ta.value, r.dataset.mode === "test" ? tests : "", o);
        if (!o.textContent.trim() && !$("img,table", o)) write(o, "(The program ran and printed nothing.)\n", "info");
      } catch (e) {
        write(o, "Could not start the code runner: " + e.message + "\nThe runner needs an internet connection the first time.\n", "err");
      } finally { btn.disabled = false; }
    });
  });
  // warm up Python in the background on lessons that use it, once the page is idle
  if (NEEDS.includes("python") && "requestIdleCallback" in window && navigator.connection && !navigator.connection.saveData) {
    requestIdleCallback(() => { /* left lazy on purpose: Python loads on first Run to save mobile data */ });
  }
})();
