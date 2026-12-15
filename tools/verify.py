#!/usr/bin/env python3
"""Run the code in lessons to catch mistakes before readers do.

    python tools/verify.py                      # every lesson
    python tools/verify.py content/lessons/prog-110   # one module
    python tools/verify.py path/to/lesson.md    # one lesson

Checks, for Python:
  * every ```python run``` block runs without error (blocks that call input()
    get "5" for each input; blocks marked `expect-error` must raise),
  * for every exercise, the official solution's Python code passes the tests.
Prints a report and exits non-zero if anything fails.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402


def run(code: str, timeout=60):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write("import matplotlib\nmatplotlib.use('Agg')\n" if "matplotlib" in code else "")
        f.write(code)
        name = f.name
    try:
        # Run each block in its own scratch folder so files it writes don't litter the course.
        p = subprocess.run([sys.executable, name], input="5\n" * 50, capture_output=True,
                           text=True, timeout=timeout, cwd=tempfile.mkdtemp())
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 1, "", "TIMEOUT"
    finally:
        Path(name).unlink(missing_ok=True)


def code_in(nodes, lang=("python", "py")):
    """All plain python fences inside md nodes (used for solutions)."""
    out = []
    for n in nodes:
        if n[0] == "md":
            import re
            for m in re.finditer(r"```(?:python|py)\s*\n(.*?)```", n[1], flags=re.S):
                out.append(m.group(1))
        elif n[0] == "code" and n[1] in lang and "solution" in n[2]:
            out.append(n[4])
        elif n[0] == "block":
            out.extend(code_in(n[3], lang))
    return out


def walk(nodes, report, where):
    for n in nodes:
        if n[0] == "code" and n[1] in ("python", "py") and "run" in n[2]:
            expect_err = "expect-error" in n[2]
            rc, out, errtxt = run(n[4])
            if expect_err and rc == 0:
                report.append((where, "block marked expect-error ran without error", n[4][:200]))
            elif not expect_err and rc != 0:
                report.append((where, "run block failed:\n" + errtxt.strip()[-800:], n[4][:300]))
        elif n[0] == "block" and n[1] == "exercise":
            children = n[3]
            starters = [c for c in children if c[0] == "code" and "starter" in c[2] and c[1] in ("python", "py")]
            tests = [c for c in children if c[0] == "code" and "tests" in c[2] and c[1] in ("python", "py")]
            sols = [c for c in children if c[0] == "block" and c[1] == "solution"]
            if tests:
                sol_code = []
                for s in sols:
                    sol_code += code_in(s[3])
                if not sol_code:
                    report.append((where, f"exercise '{n[2]}' has tests but no Python code in its solution", ""))
                else:
                    code = "\n\n".join(sol_code) + "\n\n" + tests[0][4]
                    rc, out, errtxt = run(code)
                    if rc != 0:
                        report.append((where, f"exercise '{n[2]}': solution fails its tests:\n" + errtxt.strip()[-800:], ""))
            walk(children, report, where)
        elif n[0] == "block":
            walk(n[3], report, where)


def main():
    targets = [Path(a).resolve() for a in sys.argv[1:]] or [ROOT / "content" / "lessons"]
    files = []
    for t in targets:
        files += sorted(t.rglob("*.md")) if t.is_dir() else [t]
    report = []
    for f in files:
        meta, body = build.split_front_matter(f.read_text(encoding="utf-8"), str(f))
        tree = build.parse_blocks(body.split("\n"), str(f))
        walk(tree, report, str(f.relative_to(ROOT)) if f.is_absolute() else str(f))
    for e in build.ERRORS:
        print("PARSE ERROR:", e)
    for where, msg, code in report:
        print(f"FAIL {where}: {msg}")
        if code:
            print("  code: " + code.replace("\n", "\n        "))
    print(f"Checked {len(files)} lesson file(s): {len(report)} problem(s).")
    sys.exit(1 if report or build.ERRORS else 0)


if __name__ == "__main__":
    main()
