#!/usr/bin/env python3
"""Build the course website (and installable app) from content/.

Usage:
    python build.py            # build into ./site
    python build.py --check    # validate content only, build nothing
    python build.py --out DIR  # build into DIR

Needs: markdown, pymdown-extensions, pygments, pyyaml (see requirements.txt).

Content layout
--------------
content/curriculum.yaml                    levels, tracks, modules, lesson titles
content/lessons/<module>/NN-<slug>.md      lesson NN of <module> (NN = 01, 02, ...)
content/quizzes/<module>.yaml              the module's question bank (100+ questions)

See AUTHORING.md for the lesson and quiz formats.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

import markdown
import yaml

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
ASSETS = ROOT / "assets"

LEVEL_NAMES = {}
ERRORS: list[str] = []
WARNINGS: list[str] = []


COURSE_URL = "https://gokaran-shukla.github.io/cs-course/"


def err(msg: str) -> None:
    ERRORS.append(msg)


def warn(msg: str) -> None:
    WARNINGS.append(msg)


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "x"


# --------------------------------------------------------------------------
# Markdown rendering
# --------------------------------------------------------------------------

MD_EXTENSIONS = [
    "tables",
    "attr_list",
    "md_in_html",
    "sane_lists",
    "pymdownx.superfences",
    "pymdownx.highlight",
    "pymdownx.inlinehilite",
    "pymdownx.arithmatex",
    "pymdownx.betterem",
    "pymdownx.tilde",
    "pymdownx.caret",
    "pymdownx.mark",
    "pymdownx.smartsymbols",
    "pymdownx.tasklist",
    "pymdownx.keys",
]
MD_CONFIG = {
    "pymdownx.arithmatex": {"generic": True},
    "pymdownx.highlight": {"use_pygments": True, "guess_lang": False,
                           "css_class": "hl"},
}


def md(text: str) -> str:
    return markdown.markdown(text, extensions=MD_EXTENSIONS,
                             extension_configs=MD_CONFIG)


def md_inline(text: str) -> str:
    out = md(str(text)).strip()
    m = re.fullmatch(r"<p>(.*)</p>", out, flags=re.S)
    return m.group(1) if m and "<p>" not in m.group(1) else out


# --------------------------------------------------------------------------
# Lesson parsing: front matter, ::: blocks and special code fences
# --------------------------------------------------------------------------

BLOCK_OPEN = re.compile(r"^:::\s*([a-zA-Z]+)\s*(.*?)\s*$")
BLOCK_CLOSE = re.compile(r"^:::\s*$")
FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([^\s`]*)\s*(.*?)\s*$")
SPECIAL_FENCE_WORDS = {"run", "starter", "tests", "solution"}
RUNNABLE_LANGS = {"python", "py", "javascript", "js", "sql"}
BLOCK_TYPES = {"note", "tip", "warning", "important", "example", "exercise",
               "solution", "hint", "quiz", "aside", "definition", "theorem",
               "proof", "summary", "challenge"}


def split_front_matter(text: str, where: str):
    if text.startswith("---"):
        parts = text.split("\n---", 1)
        if len(parts) == 2:
            head = parts[0][3:]
            body = parts[1].split("\n", 1)[1] if "\n" in parts[1] else ""
            try:
                meta = yaml.safe_load(head) or {}
            except yaml.YAMLError as e:
                err(f"{where}: bad front matter: {e}")
                meta = {}
            return meta, body
    return {}, text


def parse_blocks(lines: list[str], where: str):
    """Return a tree: list of nodes. Node = ('md', text) |
    ('code', lang, words, attrs, code) | ('block', kind, title, children)."""
    root: list = []
    stack: list = [("root", None, None, root)]
    buf: list[str] = []

    def flush():
        if buf:
            text = "\n".join(buf)
            if text.strip():
                stack[-1][3].append(("md", text))
            buf.clear()

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        fm = FENCE.match(line)
        if fm:
            indent, ticks, lang, rest = fm.groups()
            words = set(rest.split())
            # collect the fence body
            body = []
            j = i + 1
            while j < n and not re.match(rf"^\s*{re.escape(ticks[0])}{{{len(ticks)},}}\s*$", lines[j]):
                body.append(lines[j])
                j += 1
            if j >= n:
                err(f"{where}: unclosed code fence starting at line {i+1}")
            lang_l = lang.lower()
            if words & SPECIAL_FENCE_WORDS:
                flush()
                attrs = dict(re.findall(r"(\w+)=\"([^\"]*)\"", rest))
                code = "\n".join(l[len(indent):] if l.startswith(indent) else l
                                 for l in body)
                stack[-1][3].append(("code", lang_l, words, attrs, code))
            else:
                buf.extend(lines[i:j + 1])
            i = j + 1
            continue
        mo = BLOCK_OPEN.match(line)
        if mo and mo.group(1).lower() in BLOCK_TYPES:
            flush()
            kind = mo.group(1).lower()
            node_children: list = []
            node = ("block", kind, mo.group(2), node_children)
            stack[-1][3].append(node)
            stack.append((kind, mo.group(2), i + 1, node_children))
            i += 1
            continue
        if BLOCK_CLOSE.match(line):
            flush()
            if len(stack) == 1:
                err(f"{where}: ':::' at line {i+1} closes nothing")
            else:
                stack.pop()
            i += 1
            continue
        buf.append(line)
        i += 1
    flush()
    if len(stack) > 1:
        err(f"{where}: unclosed ':::{stack[-1][0]}' opened at line {stack[-1][2]}")
    return root


class LessonRenderer:
    def __init__(self, where: str, page_id: str):
        self.where = where
        self.page_id = page_id
        self.counter = 0
        self.exercise_no = 0
        self.example_no = 0
        self.uses_python = False
        self.uses_sql = False
        self.uses_js = False

    def uid(self, prefix: str) -> str:
        self.counter += 1
        return f"{prefix}-{self.counter}"

    def render(self, nodes) -> str:
        return "\n".join(self.render_node(n) for n in nodes)

    def runtime(self, lang: str) -> str:
        if lang in ("python", "py"):
            self.uses_python = True
            return "python"
        if lang in ("javascript", "js"):
            self.uses_js = True
            return "javascript"
        if lang == "sql":
            self.uses_sql = True
            return "sql"
        return ""

    def editor(self, lang, code, mode, tests="", label=None):
        rt = self.runtime(lang)
        if not rt:
            err(f"{self.where}: language '{lang}' cannot run in the browser")
            return f"<pre><code>{esc(code)}</code></pre>"
        eid = self.uid("ed")
        lines = max(3, min(30, code.count("\n") + 2))
        btn = "Run tests" if mode == "test" else "Run"
        tests_html = ""
        if tests:
            tests_html = (f'<details class="tests"><summary>Show the tests</summary>'
                          f'<pre><code>{esc(tests)}</code></pre></details>'
                          f'<script type="text/plain" class="test-src">{esc(tests)}</script>')
        lab = label or {"python": "Python", "javascript": "JavaScript",
                        "sql": "SQL"}[rt]
        return (
            f'<div class="runner" data-lang="{rt}" data-mode="{mode}" id="{eid}">'
            f'<div class="runner-bar"><span class="runner-lang">{esc(lab)}</span>'
            f'<span class="runner-hint">editable · Ctrl+Enter to run</span>'
            f'<button class="btn-reset" type="button" title="Restore the original code">Reset</button>'
            f'<button class="btn-run" type="button">▶ {btn}</button></div>'
            f'<textarea class="code-input" spellcheck="false" rows="{lines}" '
            f'aria-label="Code editor">{esc(code)}</textarea>'
            f'<script type="text/plain" class="orig-src">{esc(code)}</script>'
            f'{tests_html}'
            f'<pre class="runner-out" aria-live="polite" hidden></pre></div>'
        )

    def render_node(self, node) -> str:
        t = node[0]
        if t == "md":
            return md(node[1])
        if t == "code":
            _, lang, words, attrs, code = node
            if "run" in words:
                return self.editor(lang, code, "run")
            if "starter" in words:
                # standalone starter with no tests: plain runnable
                return self.editor(lang, code, "run")
            if "solution" in words:
                return md(f"```{lang}\n{code}\n```")
            if "tests" in words:
                err(f"{self.where}: a 'tests' fence must sit inside an :::exercise after a 'starter' fence")
                return ""
        if t == "block":
            _, kind, title, children = node
            return self.render_block(kind, title, children)
        return ""

    def render_block(self, kind, title, children) -> str:
        if kind == "exercise":
            self.exercise_no += 1
            # pair starter + tests fences
            parts = []
            k = 0
            while k < len(children):
                c = children[k]
                if c[0] == "code" and "starter" in c[2]:
                    tests = ""
                    if k + 1 < len(children) and children[k + 1][0] == "code" and "tests" in children[k + 1][2]:
                        tests = children[k + 1][4]
                        k += 1
                    parts.append(self.editor(c[1], c[4], "test" if tests else "run", tests))
                elif c[0] == "code" and "tests" in c[2]:
                    err(f"{self.where}: 'tests' fence without a 'starter' fence before it")
                else:
                    parts.append(self.render_node(c))
                k += 1
            diff = ""
            m = re.match(r"^\[(\w+)\]\s*(.*)$", title or "")
            if m:
                diff, title = m.group(1).lower(), m.group(2)
            badge = f'<span class="diff diff-{esc(diff)}">{esc(diff)}</span>' if diff else ""
            ttl = f": {md_inline(title)}" if title else ""
            xid = f"ex-{self.exercise_no}"
            return (f'<section class="box exercise" id="{xid}"><h4 class="box-title">'
                    f'<span>Exercise {self.exercise_no}{ttl}</span>{badge}</h4>'
                    + "\n".join(parts) + "</section>")
        if kind in ("solution", "hint"):
            label = "Show solution" if kind == "solution" else "Show a hint"
            if title:
                label = md_inline(title)
            return (f'<details class="{kind}"><summary>{label}</summary>'
                    f'<div class="details-body">{self.render(children)}</div></details>')
        if kind == "example":
            self.example_no += 1
            ttl = f": {md_inline(title)}" if title else ""
            return (f'<section class="box example"><h4 class="box-title">Worked example '
                    f'{self.example_no}{ttl}</h4>{self.render(children)}</section>')
        if kind == "quiz":
            raw = "\n".join(c[1] for c in children if c[0] == "md")
            try:
                qs = yaml.safe_load(raw) or []
            except yaml.YAMLError as e:
                err(f"{self.where}: bad inline quiz YAML: {e}")
                return ""
            if isinstance(qs, dict):
                qs = qs.get("questions", [])
            cards = []
            for n_, q in enumerate(qs, 1):
                q.setdefault("id", f"inline-{self.counter}-{n_}")
                q.setdefault("level", "basic")
                ok = validate_question(q, f"{self.where} inline quiz")
                if ok:
                    cards.append(render_question(q, n_, f"{self.page_id}-{self.uid('iq')}"))
            ttl = md_inline(title) if title else "Check your understanding"
            return (f'<section class="box quiz-inline"><h4 class="box-title">{ttl}</h4>'
                    + "\n".join(cards) + "</section>")
        names = {"note": "Note", "tip": "Tip", "warning": "Watch out",
                 "important": "Important", "aside": "Going deeper",
                 "definition": "Definition", "theorem": "Theorem",
                 "proof": "Proof", "summary": "Summary", "challenge": "Challenge"}
        label = names.get(kind, kind.title())
        ttl = f"{label}: {md_inline(title)}" if title else label
        return (f'<section class="box {kind}"><h4 class="box-title">{ttl}</h4>'
                f'{self.render(children)}</section>')


def add_heading_ids(body: str):
    """Give h2/h3 unique ids and return (html, toc list)."""
    seen = set()
    toc = []

    def repl(m):
        level, attrs, inner = m.group(1), m.group(2), m.group(3)
        if "id=" in attrs:
            hid = re.search(r'id="([^"]+)"', attrs).group(1)
        else:
            base = slugify(re.sub(r"<[^>]+>", "", inner))[:60]
            hid = base
            k = 2
            while hid in seen:
                hid = f"{base}-{k}"
                k += 1
            attrs = f'{attrs} id="{hid}"'
        seen.add(hid)
        if level == "2":
            toc.append((hid, re.sub(r"<[^>]+>", "", inner)))
        return (f'<h{level}{attrs}>{inner}<a class="anchor" href="#{hid}" '
                f'aria-label="Link to this section">#</a></h{level}>')

    body = re.sub(r"<h([23])([^>]*)>(.*?)</h\1>", repl, body, flags=re.S)
    return body, toc


# --------------------------------------------------------------------------
# Questions (module quiz banks and inline quizzes)
# --------------------------------------------------------------------------

LEVELS_Q = ("basic", "intermediate", "advanced")
LETTERS = "ABCDEFGHIJ"


def norm_answer(q):
    a = q.get("answer")
    if isinstance(a, (str, int)):
        a = [a]
    out = []
    for x in a or []:
        if isinstance(x, int):
            out.append(x)
        else:
            x = str(x).strip().upper()
            if len(x) == 1 and x in LETTERS:
                out.append(LETTERS.index(x))
            else:
                out.append(-1)
    return out


def validate_question(q, where) -> bool:
    ok = True
    qid = q.get("id", "?")
    if not q.get("q"):
        err(f"{where} {qid}: missing question text 'q'"); ok = False
    opts = q.get("options") or []
    if len(opts) < 2:
        err(f"{where} {qid}: needs at least 2 options"); ok = False
    ans = norm_answer(q)
    if not ans or any(a < 0 or a >= len(opts) for a in ans):
        err(f"{where} {qid}: answer {q.get('answer')} does not match the options"); ok = False
    typ = q.get("type", "single")
    if typ not in ("single", "multi"):
        err(f"{where} {qid}: type must be single or multi"); ok = False
    if typ == "single" and len(ans) != 1:
        err(f"{where} {qid}: single-answer question has {len(ans)} answers"); ok = False
    if q.get("level") not in LEVELS_Q:
        err(f"{where} {qid}: level must be one of {LEVELS_Q}"); ok = False
    if not q.get("solution"):
        err(f"{where} {qid}: missing step-by-step 'solution'"); ok = False
    if len(set(map(str, opts))) != len(opts):
        warn(f"{where} {qid}: duplicate options")
    return ok


def render_question(q, number: int, uid: str) -> str:
    typ = q.get("type", "single")
    ans = sorted(set(norm_answer(q)))
    level = q.get("level", "basic")
    qhtml = md(str(q["q"]))
    if q.get("code"):
        lang = q.get("lang", "python")
        qhtml += md(f"```{lang}\n{q['code'].rstrip()}\n```")
    itype = "radio" if typ == "single" else "checkbox"
    opts = []
    for k, o in enumerate(q["options"]):
        opts.append(
            f'<li><label class="opt"><input type="{itype}" name="{esc(uid)}" value="{k}">'
            f'<span class="opt-letter">{LETTERS[k]}</span>'
            f'<span class="opt-text">{md_inline(o)}</span></label></li>')
    correct_letters = ", ".join(LETTERS[a] for a in ans)
    kind_badge = ("Single answer" if typ == "single"
                  else "Multiple answers: select all that apply")
    lesson = q.get("lesson")
    lesson_attr = f' data-lesson="{int(lesson)}"' if lesson else ""
    return (
        f'<article class="q card" id="{esc(uid)}" data-qid="{esc(q.get("id"))}" '
        f'data-level="{esc(level)}" data-type="{esc(typ)}" '
        f'data-answer="{",".join(map(str, ans))}"{lesson_attr}>'
        f'<header class="q-head"><span class="q-num">Q{number}</span>'
        f'<span class="lvl lvl-{esc(level)}">{esc(level)}</span>'
        f'<span class="q-kind">{kind_badge}</span></header>'
        f'<div class="q-text">{qhtml}</div>'
        f'<ol class="opts">{"".join(opts)}</ol>'
        f'<div class="q-actions"><button type="button" class="btn-check">Check answer</button>'
        f'<span class="q-result" aria-live="polite"></span></div>'
        f'<details class="q-solution"><summary>Full solution (answer: {correct_letters})</summary>'
        f'<div class="details-body"><p class="ans-line"><strong>Answer: {correct_letters}</strong></p>'
        f'{md(str(q["solution"]))}</div></details>'
        f'</article>')


# --------------------------------------------------------------------------
# Page templates
# --------------------------------------------------------------------------

def page(title: str, body: str, root: str, site: dict, *, desc: str = "",
         extra_head: str = "", nav_active: str = "", crumbs=None,
         needs: set | None = None, page_class: str = "") -> str:
    needs = needs or set()
    crumbs_html = ""
    if crumbs:
        items = []
        for label, href in crumbs:
            items.append(f'<a href="{href}">{esc(label)}</a>' if href else
                         f'<span aria-current="page">{esc(label)}</span>')
        crumbs_html = f'<nav class="crumbs" aria-label="Breadcrumb">{" › ".join(items)}</nav>'
    flags = json.dumps(sorted(needs))
    def nav(name, href, key):
        cur = ' aria-current="page"' if key == nav_active else ""
        return f'<a href="{root}{href}"{cur}>{name}</a>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)} · {esc(site['short_title'])}</title>
<meta name="description" content="{esc(desc or site['tagline'])}">
<meta name="theme-color" content="#1f3a8a" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0b1220" media="(prefers-color-scheme: dark)">
<link rel="manifest" href="{root}manifest.webmanifest">
<link rel="icon" href="{root}assets/icons/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{root}assets/icons/apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="{esc(site['short_title'])}">
<link rel="stylesheet" href="{root}assets/css/style.css?v={site['version']}">
<link rel="stylesheet" href="{root}assets/css/pygments.css?v={site['version']}">
<link rel="stylesheet" href="{root}assets/vendor/katex/katex.min.css">
{extra_head}
<script>document.documentElement.dataset.theme=localStorage.getItem('cs-theme')||'';</script>
</head>
<body class="{page_class}" data-root="{root}" data-needs='{flags}'>
<a class="skip" href="#main">Skip to content</a>
<header class="topbar">
  <a class="brand" href="{root}index.html"><img src="{root}assets/icons/icon.svg" alt="" width="28" height="28"><span>{esc(site['short_title'])}</span></a>
  <nav class="mainnav" aria-label="Main">
    {nav("Course map", "curriculum.html", "map")}
    {nav("Tracks", "tracks.html", "tracks")}
    {nav("Quizzes", "quizzes.html", "quizzes")}
    {nav("Projects", "projects.html", "projects")}
    {nav("Progress", "progress.html", "progress")}
  </nav>
  <div class="tools">
    <button class="icon-btn" id="search-open" type="button" aria-label="Search">⌕</button>
    <button class="icon-btn" id="theme-toggle" type="button" aria-label="Switch light or dark theme">◐</button>
    <button class="icon-btn install-btn" id="install-btn" type="button" hidden>Install app</button>
  </div>
</header>
<div class="search-panel" id="search-panel" hidden>
  <input type="search" id="search-input" placeholder="Search lessons, modules and topics…" autocomplete="off" aria-label="Search the course">
  <ul id="search-results" class="search-results"></ul>
</div>
<main id="main" class="main">
{crumbs_html}
{body}
</main>
<footer class="footer">
  <p>{esc(site['title'])}. Free to learn from. Built as a website that also installs as an app on your phone or computer.</p>
  <p class="muted">Version {site['version']} · <a href="{root}about.html">About this course</a></p>
</footer>
<script src="{root}assets/js/app.js?v={site['version']}" defer></script>
</body>
</html>
"""


def level_badge(level: int) -> str:
    return f'<span class="lvlpill lv{level}">L{level} · {esc(LEVEL_NAMES[level])}</span>'


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------

def load_curriculum():
    cur = yaml.safe_load((CONTENT / "curriculum.yaml").read_text(encoding="utf-8"))
    for lv in cur["levels"]:
        LEVEL_NAMES[lv["id"]] = lv["name"]
    track_ids = {t["id"] for t in cur["tracks"]}
    ids = set()
    for m in cur["modules"]:
        if m["id"] in ids:
            err(f"curriculum: duplicate module id {m['id']}")
        ids.add(m["id"])
        if m["track"] not in track_ids:
            err(f"curriculum: module {m['id']} has unknown track {m['track']}")
        if m["level"] not in LEVEL_NAMES:
            err(f"curriculum: module {m['id']} has unknown level {m['level']}")
    for m in cur["modules"]:
        for p in m.get("prereqs", []):
            if p not in ids:
                err(f"curriculum: module {m['id']} has unknown prerequisite {p}")
    return cur


def find_lesson_files(module_id: str, count: int, where: str):
    d = CONTENT / "lessons" / module_id
    found = {}
    if d.is_dir():
        for f in sorted(d.glob("*.md")):
            m = re.match(r"^(\d+)-", f.name)
            if not m:
                warn(f"{f}: file name should start with its lesson number, e.g. 01-")
                continue
            k = int(m.group(1))
            if k < 1 or k > count:
                err(f"{f}: lesson number {k} is not in the module's lesson list (1..{count})")
                continue
            found[k] = f
    return found


def build(out: Path, check_only: bool = False):
    cur = load_curriculum()
    site = {k: cur[k] for k in ("title", "short_title", "tagline")}
    modules = cur["modules"]
    tracks = {t["id"]: t for t in cur["tracks"]}
    mod_by_id = {m["id"]: m for m in modules}

    # ---------------- gather lessons and quizzes
    lessons_index = []   # for search and progress
    pages: dict[str, str] = {}
    quiz_counts = {}
    for m in modules:
        m["_lesson_files"] = find_lesson_files(m["id"], len(m["lessons"]), m["id"])
        qf = CONTENT / "quizzes" / f"{m['id']}.yaml"
        m["_quiz"] = None
        if qf.exists():
            try:
                data = yaml.safe_load(qf.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError as e:
                err(f"{qf.name}: YAML error: {e}")
                data = {}
            qs = data.get("questions", []) if isinstance(data, dict) else data
            good = []
            idset = set()
            for i, q in enumerate(qs or [], 1):
                if not isinstance(q, dict):
                    err(f"{qf.name}: question {i} is not a mapping"); continue
                q.setdefault("id", f"q{i:03d}")
                if q["id"] in idset:
                    err(f"{qf.name}: duplicate question id {q['id']}")
                idset.add(q["id"])
                if validate_question(q, qf.name):
                    good.append(q)
            m["_quiz"] = good
            quiz_counts[m["id"]] = len(good)
            if len(good) < 100:
                warn(f"{qf.name}: has {len(good)} questions; the target is at least 100")
            kinds = {q.get('type', 'single') for q in good}
            lv = {q.get('level') for q in good}
            if good and kinds != {"single", "multi"}:
                warn(f"{qf.name}: should mix single- and multiple-answer questions")
            if good and set(LEVELS_Q) - lv:
                warn(f"{qf.name}: missing levels {sorted(set(LEVELS_Q) - lv)}")

    version = hashlib.sha1(
        b"".join(p.read_bytes() for p in sorted(CONTENT.rglob("*")) if p.is_file())
        + b"".join(p.read_bytes() for p in sorted(ASSETS.rglob("*")) if p.is_file() and p.suffix in (".css", ".js"))
    ).hexdigest()[:10]
    site["version"] = version

    # ---------------- lesson pages
    for m in modules:
        files = m["_lesson_files"]
        n_l = len(m["lessons"])
        for k in range(1, n_l + 1):
            f = files.get(k)
            if not f:
                continue
            where = f"lessons/{m['id']}/{f.name}"
            meta, body_md = split_front_matter(f.read_text(encoding="utf-8"), where)
            title = meta.get("title") or m["lessons"][k - 1]
            if title != m["lessons"][k - 1]:
                warn(f"{where}: title '{title}' differs from curriculum '{m['lessons'][k-1]}'")
            r = LessonRenderer(where, f"{m['id']}-{k:02d}")
            tree = parse_blocks(body_md.split("\n"), where)
            body = r.render(tree)
            body, toc = add_heading_ids(body)
            root = "../../"
            lid = f"{m['id']}/{k:02d}"
            needs = set()
            if r.uses_python: needs.add("python")
            if r.uses_sql: needs.add("sql")
            if r.uses_js: needs.add("javascript")
            objectives = meta.get("objectives") or []
            obj_html = ""
            if objectives:
                obj_html = ('<section class="objectives"><h2 class="sr-only">Objectives</h2>'
                            '<p class="eyebrow">By the end of this lesson you will be able to</p><ul>'
                            + "".join(f"<li>{md_inline(o)}</li>" for o in objectives)
                            + "</ul></section>")
            toc_html = ""
            if len(toc) >= 3:
                toc_html = ('<details class="toc" open><summary>In this lesson</summary><ol>'
                            + "".join(f'<li><a href="#{h}">{esc(t)}</a></li>' for h, t in toc)
                            + "</ol></details>")
            prev_link = next_link = ""
            prev_k = max([j for j in files if j < k], default=None)
            next_k = min([j for j in files if j > k], default=None)
            if prev_k:
                prev_link = (f'<a class="pn prev" href="{root}lessons/{m["id"]}/{prev_k:02d}.html">'
                             f'<span>← Previous</span><strong>{esc(m["lessons"][prev_k-1])}</strong></a>')
            if next_k:
                next_link = (f'<a class="pn next" href="{root}lessons/{m["id"]}/{next_k:02d}.html">'
                             f'<span>Next →</span><strong>{esc(m["lessons"][next_k-1])}</strong></a>')
            elif m["_quiz"]:
                next_link = (f'<a class="pn next" href="{root}quizzes/{m["id"]}.html">'
                             f'<span>Next →</span><strong>Module quiz ({len(m["_quiz"])} questions)</strong></a>')
            minutes = meta.get("minutes")
            meta_line = f'<span>Lesson {k} of {n_l}</span>'
            if minutes:
                meta_line += f'<span>About {int(minutes)} min</span>'
            meta_line += level_badge(m["level"])
            html_body = f"""
<article class="lesson" data-lesson-id="{lid}">
<header class="lesson-head">
<p class="eyebrow"><a href="{root}modules/{m['id']}.html">{esc(tracks[m['track']]['name'])} · {esc(m['title'])}</a></p>
<h1>{esc(title)}</h1>
<p class="meta">{meta_line}</p>
</header>
{obj_html}
{toc_html}
<div class="prose">
{body}
</div>
<div class="complete-row"><button class="btn-complete" type="button" data-lesson-id="{lid}">Mark lesson as complete</button></div>
<nav class="prevnext">{prev_link}{next_link}</nav>
</article>"""
            pages[f"lessons/{m['id']}/{k:02d}.html"] = page(
                title, html_body, root, site, desc=f"{m['title']}: {title}",
                crumbs=[("Home", f"{root}index.html"),
                        (tracks[m['track']]['name'], f"{root}tracks/{m['track']}.html"),
                        (m['title'], f"{root}modules/{m['id']}.html"),
                        (title, None)],
                needs=needs, page_class="page-lesson")
            text = re.sub(r"<[^>]+>", " ", body)
            text = re.sub(r"\s+", " ", html.unescape(text))
            lessons_index.append({
                "t": title, "u": f"lessons/{m['id']}/{k:02d}.html",
                "m": m["title"], "tr": tracks[m["track"]]["name"], "l": m["level"],
                "h": [t for _, t in toc], "x": text[:600], "id": lid})

    # ---------------- quiz pages
    for m in modules:
        qs = m["_quiz"]
        if not qs:
            continue
        root = "../"
        order = {"basic": 0, "intermediate": 1, "advanced": 2}
        qs_sorted = sorted(enumerate(qs), key=lambda p: (order[p[1]["level"]], p[0]))
        cards = []
        for num, (_, q) in enumerate(qs_sorted, 1):
            cards.append(render_question(q, num, f"{m['id']}-{q['id']}"))
        counts = {lv: sum(1 for q in qs if q["level"] == lv) for lv in LEVELS_Q}
        multi = sum(1 for q in qs if q.get("type") == "multi")
        body = f"""
<article class="quizpage" data-quiz-id="{m['id']}">
<header class="lesson-head">
<p class="eyebrow"><a href="{root}modules/{m['id']}.html">{esc(m['title'])}</a></p>
<h1>Module quiz: {esc(m['title'])}</h1>
<p class="meta"><span>{len(qs)} questions</span><span>{counts['basic']} basic · {counts['intermediate']} intermediate · {counts['advanced']} advanced</span><span>{len(qs)-multi} single-answer · {multi} multiple-answer</span></p>
</header>
<section class="quiz-controls card">
  <div class="qc-row">
    <label>Level <select id="qf-level"><option value="">All levels</option><option value="basic">Basic</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option></select></label>
    <label>Type <select id="qf-type"><option value="">Both types</option><option value="single">Single answer</option><option value="multi">Multiple answer</option></select></label>
    <label>Show <select id="qf-state"><option value="">All questions</option><option value="unanswered">Not yet answered</option><option value="wrong">Ones I got wrong</option></select></label>
  </div>
  <div class="qc-row">
    <button type="button" id="qf-shuffle">Shuffle</button>
    <button type="button" id="qf-check-all">Check all answered</button>
    <button type="button" id="qf-reset">Start again</button>
    <span class="qc-score" id="qf-score" aria-live="polite"></span>
  </div>
  <p class="muted small">Single-answer questions have one correct option. Multiple-answer questions can have several, and you only get the mark if you pick exactly the right set. Every question has a full step-by-step solution.</p>
</section>
<div class="qlist">
{''.join(cards)}
</div>
</article>"""
        pages[f"quizzes/{m['id']}.html"] = page(
            f"Quiz: {m['title']}", body, root, site, nav_active="quizzes",
            crumbs=[("Home", f"{root}index.html"),
                    (m['title'], f"{root}modules/{m['id']}.html"), ("Quiz", None)],
            page_class="page-quiz")

    # ---------------- project pages: one per level ("build your own") and optional module guides
    proj_dir = CONTENT / "projects"
    level_proj = {}
    module_proj = {}
    def render_md_page(path, page_id):
        where = f"projects/{path.name}"
        meta, body_md = split_front_matter(path.read_text(encoding="utf-8"), where)
        r = LessonRenderer(where, page_id)
        body = r.render(parse_blocks(body_md.split("\n"), where))
        body, toc = add_heading_ids(body)
        needs = {x for x, u in (("python", r.uses_python), ("sql", r.uses_sql), ("javascript", r.uses_js)) if u}
        return meta, body, toc, needs
    if proj_dir.is_dir():
        for f in sorted(proj_dir.glob("*.md")):
            stem = f.stem
            if stem.startswith("level-"):
                try:
                    lv = int(stem.split("-")[1])
                except ValueError:
                    err(f"projects/{f.name}: name must be level-N.md"); continue
                if lv not in LEVEL_NAMES:
                    err(f"projects/{f.name}: unknown level {lv}"); continue
                meta, body, toc, needs = render_md_page(f, stem)
                title = meta.get("title") or f"Build your own: Level {lv} projects"
                level_proj[lv] = title
                root = "../"
                toc_html = ('<details class="toc" open><summary>On this page</summary><ol>'
                            + "".join(f'<li><a href="#{h}">{esc(t)}</a></li>' for h, t in toc) + "</ol></details>") if len(toc) >= 3 else ""
                html_body = (f'<article class="lesson projectpage"><header class="lesson-head"><p class="eyebrow">{level_badge(lv)} · Build your own</p>'
                             f'<h1>{esc(title)}</h1>{("<p class=lead>" + md_inline(meta["lead"]) + "</p>") if meta.get("lead") else ""}</header>'
                             f'{toc_html}<div class="prose">{body}</div></article>')
                pages[f"projects/{stem}.html"] = page(title, html_body, root, site, nav_active="projects",
                    crumbs=[("Home", f"{root}index.html"), ("Projects", f"{root}projects.html"), (title, None)], needs=needs)
            elif stem in mod_by_id:
                m = mod_by_id[stem]
                meta, body, toc, needs = render_md_page(f, stem + "-project")
                title = meta.get("title") or f"Project: {m['title']}"
                module_proj[stem] = title
                root = "../"
                html_body = (f'<article class="lesson projectpage"><header class="lesson-head"><p class="eyebrow"><a href="{root}modules/{m["id"]}.html">{esc(m["title"])}</a> · Module project</p>'
                             f'<h1>{esc(title)}</h1></header><div class="prose">{body}</div></article>')
                pages[f"projects/{stem}.html"] = page(title, html_body, root, site, nav_active="projects",
                    crumbs=[("Home", f"{root}index.html"), (m["title"], f"{root}modules/{m['id']}.html"), ("Project", None)], needs=needs)
            else:
                err(f"projects/{f.name}: name must be level-N.md or <module-id>.md")
    for m in modules:
        m["_proj"] = module_proj.get(m["id"])

    # ---------------- module pages
    for m in modules:
        root = "../"
        files = m["_lesson_files"]
        items = []
        for k, lt in enumerate(m["lessons"], 1):
            lid = f"{m['id']}/{k:02d}"
            if k in files:
                items.append(f'<li class="lesson-item ready" data-lesson-id="{lid}"><a href="{root}lessons/{m["id"]}/{k:02d}.html">'
                             f'<span class="ln">{k}</span><span class="lt">{esc(lt)}</span><span class="done-mark" aria-hidden="true">✓</span></a></li>')
            else:
                items.append(f'<li class="lesson-item soon"><span class="ln">{k}</span><span class="lt">{esc(lt)}</span>'
                             f'<span class="soon-tag">being written</span></li>')
        prereq_html = ""
        if m.get("prereqs"):
            prereq_html = ("<p><strong>Before this module:</strong> " + ", ".join(
                f'<a href="{root}modules/{p}.html">{esc(mod_by_id[p]["title"])}</a>' for p in m["prereqs"]) + "</p>")
        quiz_html = ""
        if m["_quiz"]:
            quiz_html = (f'<a class="cta" href="{root}quizzes/{m["id"]}.html">Take the module quiz · {len(m["_quiz"])} questions</a>'
                         f'<span class="quiz-best" data-quiz-id="{m["id"]}"></span>')
        else:
            quiz_html = '<p class="muted">The module quiz (100+ questions with full solutions) is being written.</p>'
        first = min(files) if files else None
        start = (f'<a class="cta primary" href="{root}lessons/{m["id"]}/{first:02d}.html">Start the module</a>' if first else "")
        readings = "".join(f"<li>{md_inline(r)}</li>" for r in m.get("readings", []))
        body = f"""
<article class="module" data-module-id="{m['id']}">
<header class="lesson-head">
<p class="eyebrow"><a href="{root}tracks/{m['track']}.html">{tracks[m['track']]['icon']} {esc(tracks[m['track']]['name'])}</a> · {level_badge(m['level'])}</p>
<h1>{esc(m['title'])}</h1>
<p class="lead">{md_inline(m['summary'])}</p>
<p class="course-site small">Course website: <a href="{COURSE_URL}">{COURSE_URL}</a></p>
<div class="cta-row">{start}{quiz_html}</div>
<div class="progressbar" data-module-progress="{m['id']}" data-total="{len(m['lessons'])}"><div></div></div>
</header>
<div class="grid2">
<section class="card"><h2>What you'll learn</h2><ul>{''.join(f"<li>{md_inline(o)}</li>" for o in m.get('outcomes', []))}</ul>{prereq_html}</section>
<section class="card"><h2>Lessons</h2><ol class="lesson-list">{''.join(items)}</ol></section>
</div>
<div class="grid2">
<section class="card"><h2>Module project</h2><p>{md_inline(m.get('project', ''))}</p>{('<p><a class="cta" href="' + root + 'projects/' + m['id'] + '.html">Project guide with leads →</a></p>') if m.get('_proj') else ''}{('<p class="muted small">When you finish Level ' + str(m['level']) + ', <a href="' + root + 'projects/level-' + str(m['level']) + '.html">build your own project</a>.</p>') if m['level'] in level_proj else ''}</section>
<section class="card"><h2>Further reading</h2><ul>{readings}</ul></section>
</div>
</article>"""
        pages[f"modules/{m['id']}.html"] = page(
            m["title"], body, root, site, desc=m["summary"], nav_active="tracks",
            crumbs=[("Home", f"{root}index.html"),
                    (tracks[m['track']]['name'], f"{root}tracks/{m['track']}.html"),
                    (m['title'], None)], page_class="page-module")

    def module_card(m, root):
        n_ready = len(m["_lesson_files"])
        status = (f'{n_ready}/{len(m["lessons"])} lessons ready' if n_ready else
                  f'{len(m["lessons"])} lessons planned')
        qn = f' · quiz {len(m["_quiz"])} Qs' if m["_quiz"] else ""
        cls = "ready" if n_ready else "planned"
        return (f'<a class="mcard {cls}" href="{root}modules/{m["id"]}.html">'
                f'<span class="mcard-top">{tracks[m["track"]]["icon"]} {esc(tracks[m["track"]]["name"])}</span>'
                f'<strong>{esc(m["title"])}</strong>'
                f'<span class="mcard-sum">{md_inline(m["summary"])}</span>'
                f'<span class="mcard-foot">{status}{qn}</span>'
                f'<span class="progressbar thin" data-module-progress="{m["id"]}" data-total="{len(m["lessons"])}"><span></span></span></a>')

    # ---------------- track pages
    track_cards = []
    for t in cur["tracks"]:
        root = "../"
        mods = sorted([m for m in modules if m["track"] == t["id"]], key=lambda m: (m["level"], m["id"]))
        if not mods:
            continue
        rows = []
        for lv in sorted({m["level"] for m in mods}):
            rows.append(f'<h2>{level_badge(lv)}</h2><div class="mgrid">'
                        + "".join(module_card(m, root) for m in mods if m["level"] == lv) + "</div>")
        body = (f'<header class="lesson-head"><p class="eyebrow">Track</p><h1>{t["icon"]} {esc(t["name"])}</h1>'
                f'<p class="lead">{esc(t["blurb"])}</p></header>' + "".join(rows))
        pages[f"tracks/{t['id']}.html"] = page(t["name"], body, root, site, nav_active="tracks",
                                               crumbs=[("Home", f"{root}index.html"), ("Tracks", f"{root}tracks.html"), (t["name"], None)])
        n_less = sum(len(m["lessons"]) for m in mods)
        track_cards.append(f'<a class="tcard" href="tracks/{t["id"]}.html"><span class="ticon">{t["icon"]}</span>'
                           f'<strong>{esc(t["name"])}</strong><span>{esc(t["blurb"])}</span>'
                           f'<span class="muted small">{len(mods)} modules · {n_less} lessons</span></a>')
    pages["tracks.html"] = page("Tracks", '<header class="lesson-head"><h1>Tracks</h1><p class="lead">Each track follows one subject from the start to the research frontier. Mix tracks freely, or follow the course map level by level.</p></header>'
                                f'<div class="tgrid">{"".join(track_cards)}</div>', "", site, nav_active="tracks")

    # ---------------- curriculum map
    lv_sections = []
    for lv in cur["levels"]:
        mods = [m for m in modules if m["level"] == lv["id"]]
        lv_sections.append(
            f'<section class="levelsec" id="level-{lv["id"]}"><h2>{level_badge(lv["id"])}</h2>'
            f'<p class="muted">{esc(lv["audience"])}</p><div class="mgrid">'
            + "".join(module_card(m, "") for m in sorted(mods, key=lambda m: (list(tracks).index(m["track"]), m["id"])))
            + "</div>"
            + (f'<a class="buildbanner" href="projects/level-{lv["id"]}.html"><strong>Finished Level {lv["id"]}? Build your own project.</strong>'
               f'<span>Project ideas with leads to get you started, plus the frontier directions this level opens up.</span></a>' if lv["id"] in level_proj else "")
            + "</section>")
    total_lessons = sum(len(m["lessons"]) for m in modules)
    ready_lessons = sum(len(m["_lesson_files"]) for m in modules)
    total_q = sum(quiz_counts.values())
    pages["curriculum.html"] = page(
        "Course map",
        f'<header class="lesson-head"><h1>Course map</h1><p class="lead">{len(modules)} modules and {total_lessons} lessons in six levels, '
        f'from your very first program to research. {ready_lessons} lessons and {total_q} quiz questions are ready now; the rest are being written.</p>'
        '<nav class="levelnav">' + "".join(f'<a href="#level-{lv["id"]}">{level_badge(lv["id"])}</a>' for lv in cur["levels"]) + "</nav></header>"
        + "".join(lv_sections), "", site, nav_active="map")

    # ---------------- quizzes index
    qrows = []
    for m in modules:
        if m["_quiz"]:
            qrows.append(f'<li><a href="quizzes/{m["id"]}.html"><strong>{esc(m["title"])}</strong></a> '
                         f'{level_badge(m["level"])} <span class="muted">{len(m["_quiz"])} questions</span> '
                         f'<span class="quiz-best" data-quiz-id="{m["id"]}"></span></li>')
    pages["quizzes.html"] = page(
        "Quizzes",
        '<header class="lesson-head"><h1>Module quizzes</h1><p class="lead">Every module ends with a bank of at least 100 questions, from basic to advanced, '
        'mixing single-answer and multiple-answer questions. Each one has a complete step-by-step solution.</p></header>'
        + (f'<ul class="quizlist card">{"".join(qrows)}</ul>' if qrows else '<p>The first quizzes are being written.</p>'),
        "", site, nav_active="quizzes")

    # ---------------- projects index
    prow = []
    for lv in cur["levels"]:
        if lv["id"] in level_proj:
            prow.append(f'<a class="lvcard lv{lv["id"]}" href="projects/level-{lv["id"]}.html"><span class="lvnum">L{lv["id"]}</span>'
                        f'<strong>{esc(level_proj[lv["id"]])}</strong><span>{esc(lv["audience"])}</span></a>')
    mrow = "".join(f'<li><a href="projects/{m["id"]}.html">{esc(m["_proj"])}</a> {level_badge(m["level"])}</li>' for m in modules if m.get("_proj"))
    pages["projects.html"] = page("Projects",
        '<header class="lesson-head"><h1>Build your own</h1><p class="lead">You learn computer science for real by building things nobody asked you to build. '
        'After each level there is a page of project ideas, each with leads to get you going: a first step, milestones, hints, tools and the key papers or resources. '
        'Each page ends with frontier directions: open problems where a determined student can do something new.</p></header>'
        + (f'<div class="lvgrid">{"".join(prow)}</div>' if prow else '<p>The project pages are being written.</p>')
        + (f'<section class="card"><h2>Module project guides</h2><ul>{mrow}</ul></section>' if mrow else ""),
        "", site, nav_active="projects")

    # ---------------- progress page
    pages["progress.html"] = page(
        "Your progress",
        '<header class="lesson-head"><h1>Your progress</h1><p class="lead">Your progress is saved on this device only. Nothing is sent anywhere.</p></header>'
        '<div id="progress-root" class="card"><p class="muted">Loading…</p></div>'
        '<section class="card"><h2>Back up or move your progress</h2><p>Copy your progress to another device or browser.</p>'
        '<div class="qc-row"><button type="button" id="export-progress">Download progress file</button>'
        '<label class="filebtn">Load progress file<input type="file" id="import-progress" accept="application/json" hidden></label>'
        '<button type="button" id="clear-progress" class="danger">Clear all progress</button></div></section>',
        "", site, nav_active="progress")

    # ---------------- about page
    about_md = (ROOT / "ABOUT.md").read_text(encoding="utf-8") if (ROOT / "ABOUT.md").exists() else "# About"
    pages["about.html"] = page("About", f'<article class="prose narrow">{md(about_md)}</article>', "", site)

    # ---------------- home page
    lv_cards = "".join(
        f'<a class="lvcard lv{lv["id"]}" href="curriculum.html#level-{lv["id"]}"><span class="lvnum">L{lv["id"]}</span>'
        f'<strong>{esc(lv["name"])}</strong><span>{esc(lv["audience"])}</span>'
        f'<span class="muted small">{sum(1 for m in modules if m["level"]==lv["id"])} modules</span></a>'
        for lv in cur["levels"])
    first_lesson = "lessons/found-101/01.html" if (CONTENT / "lessons" / "found-101").is_dir() else "curriculum.html"
    home = f"""
<section class="hero">
  <h1>{esc(site['title'])}</h1>
  <p class="lead">{esc(site['tagline'])} Tutorials, worked examples, code you can run right on the page, exercises with full solutions, and a 100-question quiz for every module.</p>
  <div class="cta-row"><a class="cta primary" href="{first_lesson}">Start from zero</a><a class="cta" href="curriculum.html">See the whole course</a><a class="cta" id="continue-link" href="progress.html" hidden>Continue where you left off</a></div>
  <ul class="stats"><li><strong>{len(modules)}</strong> modules</li><li><strong>{total_lessons}</strong> lessons</li><li><strong>{len(cur['tracks'])}</strong> tracks</li><li><strong>6</strong> levels</li><li><strong>{ready_lessons}</strong> lessons ready</li><li><strong>{total_q}</strong> quiz questions ready</li></ul>
</section>
<section><h2>Six levels, one path</h2><div class="lvgrid">{lv_cards}</div></section>
<section><h2>Seventeen tracks</h2><div class="tgrid">{''.join(c.replace('href="tracks/', 'href="tracks/') for c in track_cards)}</div></section>
<section class="card how"><h2>How each module works</h2><ol>
<li><strong>Tutorials</strong> explain one idea at a time, with diagrams and maths where they help.</li>
<li><strong>Worked examples</strong> show every step of solving a real problem.</li>
<li><strong>Runnable code</strong>: Python, JavaScript and SQL run right in the page, on your phone too. Edit anything and press Run.</li>
<li><strong>Exercises</strong> come with automatic tests, hints and full solutions.</li>
<li><strong>A quiz bank of 100+ questions</strong> per module, from basic to advanced, with step-by-step solutions.</li>
<li><strong>A project</strong> that pulls the module together.</li>
</ol><p class="muted">Install it as an app: on a phone, open the browser menu and choose "Add to Home Screen" or "Install app". It then works offline for every page you have opened.</p></section>
"""
    pages["index.html"] = page("Home", home, "", site, page_class="page-home")

    # ---------------- 404
    pages["404.html"] = page("Page not found", '<article class="prose narrow"><h1>Page not found</h1><p>That page does not exist yet. <a href="index.html">Go to the home page</a> or <a href="curriculum.html">the course map</a>.</p></article>', "", site)

    if ERRORS:
        return pages, lessons_index, site, cur, False
    if check_only:
        return pages, lessons_index, site, cur, True

    # ---------------- write everything
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for rel, content in pages.items():
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    shutil.copytree(ASSETS, out / "assets")
    (out / "assets" / "css" / "pygments.css").write_text(pygments_css(), encoding="utf-8")
    search = {"lessons": lessons_index,
              "modules": [{"t": m["title"], "u": f"modules/{m['id']}.html", "tr": tracks[m["track"]]["name"],
                           "l": m["level"], "s": m["summary"],
                           "ls": m["lessons"]} for m in modules]}
    (out / "search-index.json").write_text(json.dumps(search, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    course = {"version": version,
              "modules": [{"id": m["id"], "t": m["title"], "tr": m["track"], "l": m["level"],
                           "n": len(m["lessons"]), "ready": sorted(m["_lesson_files"]),
                           "ls": m["lessons"], "q": len(m["_quiz"] or [])} for m in modules],
              "tracks": [{"id": t["id"], "t": t["name"], "i": t["icon"]} for t in cur["tracks"]],
              "levels": {lv["id"]: lv["name"] for lv in cur["levels"]}}
    (out / "course.json").write_text(json.dumps(course, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    manifest = {
        "name": site["title"], "short_name": site["short_title"],
        "description": site["tagline"], "start_url": "./index.html", "scope": "./",
        "display": "standalone", "background_color": "#0b1220", "theme_color": "#1f3a8a",
        "orientation": "any", "categories": ["education"],
        "icons": [
            {"src": "assets/icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "assets/icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "assets/icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
            {"src": "assets/icons/icon.svg", "sizes": "any", "type": "image/svg+xml"}],
        "shortcuts": [{"name": "Course map", "url": "./curriculum.html"},
                      {"name": "My progress", "url": "./progress.html"}]}
    (out / "manifest.webmanifest").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    # service worker: precache the shell, cache everything else on first visit
    shell = ["./", "index.html", "curriculum.html", "tracks.html", "quizzes.html", "projects.html", "progress.html",
             "about.html", "404.html", "search-index.json", "course.json", "manifest.webmanifest",
             "assets/css/style.css", "assets/css/pygments.css", "assets/js/app.js",
             "assets/icons/icon.svg", "assets/icons/icon-192.png",
             "assets/vendor/katex/katex.min.css", "assets/vendor/katex/katex.min.js",
             "assets/vendor/katex/contrib/auto-render.min.js"]
    all_pages = sorted(rel for rel in pages if rel not in shell)
    sw = (ASSETS / "js" / "sw.template.js").read_text(encoding="utf-8")
    sw = sw.replace("__VERSION__", version).replace("__SHELL__", json.dumps(shell)).replace("__PAGES__", json.dumps(all_pages))
    (out / "sw.js").write_text(sw, encoding="utf-8")
    (out / "assets" / "js" / "sw.template.js").unlink()
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return pages, lessons_index, site, cur, True


def pygments_css() -> str:
    from pygments.formatters import HtmlFormatter
    light = HtmlFormatter(style="friendly").get_style_defs(".hl")
    dark = HtmlFormatter(style="github-dark").get_style_defs(":root[data-theme=dark] .hl")
    dark_auto = HtmlFormatter(style="github-dark").get_style_defs(":root:not([data-theme=light]) .hl")
    return (light + "\n" + dark + "\n@media (prefers-color-scheme: dark){\n" + dark_auto + "\n}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "site"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    pages, lessons, site, cur, ok = build(Path(a.out), check_only=a.check)
    for w in WARNINGS:
        print("warning:", w)
    for e in ERRORS:
        print("ERROR:", e)
    n_mod = len(cur["modules"])
    print(f"{len(pages)} pages, {len(lessons)} lessons written, {n_mod} modules, version {site.get('version')}")
    if not ok:
        print(f"{len(ERRORS)} error(s); nothing written.")
        sys.exit(1)
    if not a.check:
        print(f"Built into {a.out}")


if __name__ == "__main__":
    main()
