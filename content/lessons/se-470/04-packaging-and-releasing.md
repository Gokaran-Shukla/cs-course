---
title: "Packaging and releasing"
minutes: 85
objectives:
  - "Lay out a research code as an installable package (src layout, tests outside, data as package resources) and say why each choice matters"
  - "Write a `pyproject.toml` with correct metadata, dependency ranges and entry points, and know the build backends for pure and compiled code"
  - "Read wheel tags and version numbers, order versions correctly, and choose the next version of a release"
  - "Run a release: changelog, deprecations, building, testing the built artefacts, publishing and archiving"
---

A colleague wants to use your fitting code. You send them the repository; they run
`pip install .` and then `python -c "import fitkit"`, which fails with `ModuleNotFoundError:
No module named 'helpers'`. Your scripts import `helpers` from the folder next to them, which works
whenever you run them from that folder and nowhere else. They fix that, and now the import works but
the first fit fails: `FileNotFoundError: data/constants.csv`. The file is in your repository but was
never installed, and the code found it through the current directory. All your tests pass, because
they also run from the repository folder. Everything in this story is about the difference between
*a folder of scripts that works on your machine* and *a package that works wherever it is installed*.
This lesson turns the first into the second, and then shows how to release it so others can depend on
it.

## From scripts to a package

A **module** is one `.py` file; a **package** is a directory of modules with an `__init__.py`,
imported by name. A **distribution** (what `pip` installs) is an archive containing one or more
packages plus **metadata**: the name, version, dependencies, authors and licence. Making research code
installable means giving it this structure, and the structure that causes the fewest surprises is the
**src layout**:

```text
fitkit/                          <- the repository
├── pyproject.toml               <- metadata and build configuration
├── README.md
├── LICENSE
├── CITATION.cff                 <- lesson 6
├── CHANGELOG.md
├── src/
│   └── fitkit/                  <- the importable package
│       ├── __init__.py          <- defines the public API and __version__
│       ├── models.py
│       ├── fitting.py
│       ├── cli.py               <- the command-line entry point
│       └── data/
│           └── constants.csv    <- package data, installed with the code
├── tests/
│   ├── test_models.py
│   └── test_fitting.py
└── docs/
```

Why `src/`? In the **flat layout**, where `fitkit/` sits directly in the repository, running tests from
the repository puts the repository on Python's import path, so `import fitkit` finds the *source
folder*, not the installed package. Tests then pass even when the installed package is broken: a
module left out of the build, a data file not included, a dependency not declared. The src layout
makes the source folder unimportable unless it is installed, so tests exercise what users get. During
development you install it in **editable** mode, `pip install -e .`, which links the installed package
to your source so edits take effect immediately.

Three more rules from the story above:

* **No `sys.path` hacks.** Inside a package, import siblings with package-relative or absolute
  imports: `from .models import Gaussian` or `from fitkit.models import Gaussian`.
* **Data files live inside the package** and are read with `importlib.resources`, never through the
  current directory or a path built from `__file__` by hand.
* **Scripts become entry points.** A function `main()` in `fitkit/cli.py`, declared in the metadata, is
  installed as a command `fitkit` on the user's path.

Here is `importlib.resources` at work on a package created on the fly in a temporary folder:

```python run
import importlib
import sys
import tempfile
from importlib.resources import files
from pathlib import Path

root = Path(tempfile.mkdtemp())
pkg = root / "demo_fitkit"
(pkg / "data").mkdir(parents=True)
(pkg / "__init__.py").write_text('__version__ = "0.1.0"\n')
(pkg / "data" / "constants.csv").write_text("name,value\nk_B,1.380649e-23\nh,6.62607015e-34\n")

sys.path.insert(0, str(root))           # stands in for "pip install"
demo = importlib.import_module("demo_fitkit")

table = files("demo_fitkit").joinpath("data/constants.csv").read_text()
print("version", demo.__version__)
print(table)
```

`files(...)` finds the resource wherever the package was installed: in a virtual environment, in a
zip file, in a container. It does not care what the current directory is.

:::example Auditing a repository's layout
**Problem.** A repository has these files. Find the packaging problems before a colleague does.

**Plan.** Write a small checker over the list of paths, with one rule per problem from the story.

**Solution.**

```python run
paths = [
    "setup.py", "README.md",
    "fitkit/__init__.py", "fitkit/models.py", "fitkit/data/constants.csv",
    "fitkit/tests/test_models.py",
    "helpers.py", "run_fit.py", "fitkit.py",
]

def audit(paths, package):
    problems = []
    if "pyproject.toml" not in paths:
        problems.append("no pyproject.toml: metadata belongs there (setup.py alone is legacy)")
    if f"{package}/__init__.py" in paths:
        problems.append("flat layout: tests can import the source folder instead of the installed package")
    if any(p.startswith(f"{package}/tests/") or p.startswith(f"src/{package}/tests/") for p in paths):
        problems.append("tests inside the package: they get installed for every user")
    if f"{package}.py" in paths:
        problems.append(f"top-level {package}.py can shadow the installed package when run from here")
    loose = [p for p in paths if "/" not in p and p.endswith(".py") and p not in ("setup.py", f"{package}.py")]
    if loose:
        problems.append(f"loose scripts {loose}: move into the package (helpers) or make entry points (run_fit)")
    if not any(p.startswith("LICENSE") for p in paths):
        problems.append("no LICENSE: nobody may legally reuse the code (lesson 6)")
    return problems

for i, problem in enumerate(audit(paths, "fitkit"), 1):
    print(f"{i}. {problem}")
```

1. Move `fitkit/` to `src/fitkit/` and the tests to `tests/` at the top.
2. Fold `helpers.py` into `src/fitkit/` and replace `import helpers` by `from . import helpers`.
3. Turn `run_fit.py` into `src/fitkit/cli.py` with a `main()` function and declare it as an entry
   point.
4. Delete `fitkit.py`, an old copy. Once the package moves to `src/`, anything run from the
   repository folder would import this file instead of the installed package.
5. Write `pyproject.toml`, add a licence, and read `constants.csv` with `importlib.resources`.

**Check.** After the changes, `pip install .` into a fresh environment followed by `pytest` from
*outside* the repository folder must pass. That single check catches nearly every layout mistake.
:::

## `pyproject.toml`

Since the packaging standards PEP 517, 518 and 621, a project is described by one file,
`pyproject.toml`, in the TOML format. It has two jobs: say *how to build* the package
(`[build-system]`) and say *what it is* (`[project]`).

```toml
[build-system]
requires = ["hatchling>=1.24"]               # what pip must install to build it
build-backend = "hatchling.build"            # which tool turns the source into a wheel

[project]
name = "fitkit"
version = "0.4.0"                            # or: dynamic = ["version"], taken from a git tag
description = "Robust fitting of spectral line shapes"
readme = "README.md"
license = "BSD-3-Clause"                     # an SPDX identifier (lesson 6)
license-files = ["LICENSE"]
authors = [{ name = "Ada Researcher", email = "ada@example.org" }]
requires-python = ">=3.10"
dependencies = [                             # a LIBRARY: ranges, not pins (lesson 2)
    "numpy>=1.24",
    "scipy>=1.10",
]
classifiers = ["Programming Language :: Python :: 3", "Topic :: Scientific/Engineering :: Physics"]

[project.optional-dependencies]
plot = ["matplotlib>=3.7"]                   # pip install "fitkit[plot]"
test = ["pytest>=8", "hypothesis>=6"]

[project.scripts]
fitkit = "fitkit.cli:main"                   # installs a command called fitkit

[tool.pytest.ini_options]
testpaths = ["tests"]
```

The **build backend** is the tool that actually makes the distribution. For pure Python, hatchling,
setuptools, flit-core and pdm-backend all work; pick one and move on. For **compiled extensions**,
which research code often has, the choice matters:

| Code to compile | Backend |
|---|---|
| C or C++ with CMake | scikit-build-core |
| C, C++, Fortran, Cython with Meson (as NumPy and SciPy do) | meson-python |
| Rust | maturin |
| Small C extensions | setuptools |

A compiled package must be built separately for each operating system, processor and Python version,
which is what the next section's tags describe. The tool **cibuildwheel** runs that build matrix in
continuous integration, and the **manylinux** containers provide an old enough Linux base that one
wheel runs on almost every Linux distribution.

`pyproject.toml` is plain data, so you can check it with a script. Python's standard library parses
TOML with `tomllib`:

```python run
import re
import tomllib

text = '''
[build-system]
requires = ["hatchling>=1.24"]
build-backend = "hatchling.build"

[project]
name = "fitkit"
version = "0.4.0"
requires-python = ">=3.10"
dependencies = ["numpy>=1.24", "scipy==1.13.1"]

[project.scripts]
fitkit = "fitkit.cli:main"
'''
meta = tomllib.loads(text)
project = meta["project"]
print("name:", project["name"], " version:", project["version"])
for dep in project["dependencies"]:
    name = re.split(r"[<>=!~;\[ ]", dep, maxsplit=1)[0]
    pinned = "==" in dep
    print(f"  {name:6} {dep:15} {'<- exact pin: too strict for a library' if pinned else 'ok'}")
for command, target in project["scripts"].items():
    module, func = target.split(":")
    print(f"  command {command!r} runs {func}() from module {module}")
```

## Distributions, wheels and versions

`python -m build` makes two files in `dist/`:

* a **source distribution** (sdist), `fitkit-0.4.0.tar.gz`: the source plus metadata, from which
  anyone can build the package;
* a **wheel**, `fitkit-0.4.0-py3-none-any.whl`: a ready-built archive that `pip` installs by
  unpacking, with no build step.

A wheel's file name carries **tags** that say where it runs:
`{name}-{version}(-{build})?-{python}-{abi}-{platform}.whl`.

| Wheel | Python | ABI | Platform | Meaning |
|---|---|---|---|---|
| `fitkit-0.4.0-py3-none-any.whl` | any Python 3 | none | any | pure Python |
| `numpy-1.26.4-cp312-cp312-manylinux_2_17_x86_64.whl` | CPython 3.12 | CPython 3.12's | Linux, glibc ≥ 2.17, x86-64 | compiled |
| `numpy-1.26.4-cp312-cp312-macosx_11_0_arm64.whl` | CPython 3.12 | CPython 3.12's | macOS ≥ 11, Apple silicon | compiled |
| `fastthing-2.0-cp39-abi3-win_amd64.whl` | CPython ≥ 3.9 | the stable ABI | Windows 64-bit | one build for many Pythons |

Each tag may be a dot-separated set (`manylinux_2_17_x86_64.manylinux2014_x86_64` means "either").
`pip` knows the ordered list of tag combinations the running interpreter supports and installs the
first wheel that matches; if none does, it falls back to building the sdist, which needs compilers and
is where most "it won't install" reports come from.

```python run
def parse(filename):
    parts = filename[:-len(".whl")].split("-")
    if len(parts) == 6:
        name, version, build, py, abi, plat = parts
    else:
        name, version, py, abi, plat = parts
    return name, version, {(p, a, s) for p in py.split(".") for a in abi.split(".") for s in plat.split(".")}

supported = [                                    # a CPython 3.12 on 64-bit Linux, best first
    ("cp312", "cp312", "manylinux_2_28_x86_64"), ("cp312", "cp312", "manylinux_2_17_x86_64"),
    ("cp312", "abi3", "manylinux_2_17_x86_64"), ("cp311", "abi3", "manylinux_2_17_x86_64"),
    ("py3", "none", "manylinux_2_17_x86_64"), ("py3", "none", "any"),
]
candidates = [
    "fitkit-0.4.0-py3-none-any.whl",
    "numpy-1.26.4-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
    "numpy-1.26.4-cp312-cp312-macosx_11_0_arm64.whl",
    "numpy-1.26.4-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
]
for wheel in candidates:
    name, version, tags = parse(wheel)
    ranks = [i for i, t in enumerate(supported) if t in tags]
    print(f"{wheel:72} {'installable, rank ' + str(min(ranks)) if ranks else 'not for this machine'}")
```

**Version numbers** tell users what changed. Most libraries follow **semantic versioning**:
`MAJOR.MINOR.PATCH`, where a **patch** release fixes bugs without changing the interface, a **minor**
release adds features in a backwards-compatible way, and a **major** release may break existing code.
Before 1.0, the convention is that anything may change, and many projects bump the minor number for
breaking changes. Some projects use **calendar versioning** instead (`2024.6.1`), which says when, not
what.

Python's version standard (PEP 440) adds **pre-releases** (`1.0a1` alpha, `1.0b2` beta, `1.0rc1`
release candidate), **post-releases** (`1.0.post1`, a fix to packaging only) and **development
releases** (`1.0.dev3`). Their order is not alphabetical:

```text
0.9.9 < 1.0.dev3 < 1.0a1.dev1 < 1.0a1 < 1.0a2 < 1.0b2 < 1.0b10 < 1.0rc1 < 1.0 < 1.0.post1 < 1.0.1
```

Note `1.0b2 < 1.0b10` (numbers, not text) and `1.0 == 1.0.0`. `pip` ignores pre-releases unless you
ask for them, so a release candidate can be published for testing without reaching ordinary users.

For research code, the version is also part of the science: a paper should state "fitkit 0.4.0", and
the provenance records of lesson 1 should contain it. Tools such as setuptools-scm and hatch-vcs derive
the version from the latest git tag (`0.4.0`, or `0.4.1.dev3+g1a2b3c4` for the third commit after it),
so a result computed with an unreleased version says exactly which commit it came from.

## Changing an interface without breaking your users

Research code changes as the science does, and a released package has users who will not read your
commit log. The standard courtesy is a **deprecation**: keep the old behaviour for at least one
release, make it emit a `DeprecationWarning` that says what to use instead and when the old way will
be removed, then remove it in the next major (or, before 1.0, minor) release.

```python run
import functools
import warnings

def deprecated(since, removed_in, use_instead):
    def decorate(func):
        message = (f"{func.__name__} is deprecated since {since} and will be removed in "
                   f"{removed_in}; use {use_instead} instead")
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            warnings.warn(message, DeprecationWarning, stacklevel=2)
            return func(*args, **kwargs)
        return wrapper
    return decorate

def fit_lineshape(x, y, model="voigt"):
    return f"fitted {model} to {len(x)} points"

@deprecated(since="0.4.0", removed_in="0.6.0", use_instead="fit_lineshape(x, y, model='lorentz')")
def fit_lorentzian(x, y):
    return fit_lineshape(x, y, model="lorentz")

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    print(fit_lorentzian([1, 2, 3], [0.1, 0.5, 0.2]))
print("warning:", caught[0].category.__name__, "-", caught[0].message)
print("name and docs preserved by functools.wraps:", fit_lorentzian.__name__)
```

`stacklevel=2` makes the warning point at the *caller's* line, which is the line the user must change.
Python hides `DeprecationWarning` by default except in code run directly as `__main__` and in test
runners, so pytest shows them to the people who can act on them. Run your own test suite with
warnings turned into errors (`pytest -W error::DeprecationWarning`) to catch your own use of other
libraries' deprecated functions before they disappear.

:::example Choosing the next version
**Problem.** fitkit is at 0.4.0. Since then: a bug fix in the Voigt profile; a new
`fit_lineshape(..., bounds=...)` argument; and the long-deprecated `fit_lorentzian` (deprecated in
0.4.0, "removed in 0.6.0") has been deleted. What should the next release be called?

**Plan.** Classify each change, take the largest, and apply the 0.x convention.

**Solution.**

1. The Voigt fix is a patch-level change; on its own it would give 0.4.1.
2. A new optional argument is a backwards-compatible feature: minor.
3. Deleting a public function breaks code that still calls it: a breaking change.
4. Before 1.0, breaking changes bump the minor number, so the next version is **0.5.0**.
5. But the deprecation promised removal *in 0.6.0*, not 0.5.0. Keep `fit_lorentzian` (with its
   warning) for this release, so the next version is 0.5.0 with the bug fix and the new feature, and
   the removal waits for 0.6.0.

**Check.** A user who pinned `fitkit~=0.4.0` gets 0.4.x only; one who wrote `fitkit>=0.4` gets
0.5.0 and sees no breakage, because nothing was removed. The changelog entry for 0.5.0 lists
"Fixed", "Added", and a reminder under "Deprecated" that `fit_lorentzian` goes in 0.6.0.
:::

## The release process

A release is a small, repeatable procedure. Write it down once (in `RELEASING.md`) and automate as much
as you can:

1. **Update the changelog.** One section per version with **Added**, **Changed**, **Deprecated**,
   **Removed** and **Fixed** entries (the *Keep a Changelog* convention), written for users, not as a
   copy of commit messages.
2. **Run the full test suite**, including the slow convergence and statistical tests from lesson 3,
   on every supported Python version and platform.
3. **Tag the release** in version control: `git tag -a v0.5.0 -m "fitkit 0.5.0"`.
4. **Build** the sdist and wheels from the tag, in a clean environment: `python -m build`, or
   cibuildwheel for compiled code.
5. **Test the built artefacts, not the source**: install the wheel into a fresh environment and run
   the tests against it. `twine check dist/*` validates the metadata.
6. **Publish** to the Python Package Index (PyPI), ideally from continuous integration with
   *trusted publishing*, which needs no stored password. Many scientific users install with conda,
   so add a recipe to the conda-forge community channel; its bots then pick up new versions
   automatically.
7. **Archive** the release in a long-term repository that issues a DOI, so a paper can cite the
   exact version (lesson 6).

A continuous-integration workflow that does steps 2 to 6 when a tag is pushed:

```yaml
# .github/workflows/release.yml
name: release
on:
  push:
    tags: ["v*"]
jobs:
  test:
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest, windows-latest]
        python: ["3.10", "3.11", "3.12", "3.13"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "${{ matrix.python }}" }
      - run: python -m pip install ".[test]"
      - run: python -m pytest -W error::DeprecationWarning
  build-and-publish:
    needs: test
    runs-on: ubuntu-latest
    environment: pypi
    permissions: { id-token: write }          # trusted publishing: no stored secret
    steps:
      - uses: actions/checkout@v4
      - run: pipx run build                   # sdist + wheel into dist/
      - run: pipx run twine check dist/*
      - run: |                                 # test the built wheel, not the source tree
          python -m venv /tmp/venv
          /tmp/venv/bin/pip install dist/*.whl pytest
          cd /tmp && /tmp/venv/bin/python -m pytest "$GITHUB_WORKSPACE/tests"
      - uses: pypa/gh-action-pypi-publish@release/v1
```

Note the test of the built wheel runs from `/tmp`, *outside* the repository, so the source tree cannot
be imported by accident. That is the src-layout argument again, enforced by the pipeline.

:::warning Common mistakes
1. **Testing the source tree instead of the installed package.** With a flat layout and tests run from
   the repository, missing modules and data files go unnoticed. Use the src layout and test an
   installed wheel.
2. **Reading data files through the current directory or hand-built paths.** Use
   `importlib.resources.files(package)`; make sure the build includes the files.
3. **Exact pins in a library's dependencies.** `numpy==1.26.4` makes the package impossible to install
   alongside most others. Pins belong in lock files of studies (lesson 2).
4. **Sorting versions as strings.** `"1.0b10" < "1.0b2"` and `"0.10" < "0.9"` as text. Use a version
   parser.
5. **Removing or changing a public function without a deprecation period.** Users find out when their
   analysis crashes. Warn for at least one release, say what to use instead, and keep your promise
   about when it goes.
6. **Releasing from a laptop by hand.** Builds pick up stray files and local state. Build from a clean
   checkout of the tag, in CI.
:::

:::quiz Quick check
- q: "Why does the src layout catch packaging mistakes that the flat layout misses?"
  options: ["It makes imports faster", "With the code under `src/`, running tests from the repository cannot import the source folder by accident, so the tests use the installed package", "It is required by `pip`", "It stops users from reading the source"]
  answer: B
  solution: |
    1. Python puts the current directory (or the test root) on the import path.
    2. In a flat layout, `import fitkit` then finds the source folder, so missing files in the *installed* package go unnoticed.
    3. Under `src/`, the source is not importable until installed, so the tests exercise what users get: **B**.
    4. A, C and D are false: pip accepts both layouts, speed is unaffected, and the source is still readable.
- q: "Which of these versions is the newest under Python's version rules: `2.0rc1`, `2.0b10`, `2.0.dev5`, `1.9.post2`?"
  options: ["`2.0rc1`", "`2.0b10`", "`2.0.dev5`", "`1.9.post2`"]
  answer: A
  solution: |
    1. Anything 2.0-something beats 1.9-something, so D is the oldest.
    2. Among releases of 2.0: development releases come before alphas and betas, which come before release candidates.
    3. So `2.0.dev5 < 2.0b10 < 2.0rc1`: the newest is **A**.
- q: "Which wheel can a CPython 3.12 interpreter on 64-bit Linux install? Select all that apply."
  type: multi
  options: ["`pkg-1.0-py3-none-any.whl`", "`pkg-1.0-cp312-cp312-manylinux_2_17_x86_64.whl`", "`pkg-1.0-cp312-cp312-macosx_11_0_arm64.whl`", "`pkg-1.0-cp311-cp311-manylinux_2_17_x86_64.whl`"]
  answer: [A, B]
  solution: |
    1. A is pure Python for any Python 3 on any platform: yes.
    2. B is compiled for CPython 3.12's ABI on manylinux x86-64: yes.
    3. C is for macOS on ARM: wrong platform.
    4. D is built against CPython 3.11's ABI, which 3.12 does not provide (only `abi3` wheels work across versions).
    5. So **A and B**.
- q: "You must rename a public function in a package at version 1.3.0. What is the most considerate plan?"
  options: ["Rename it and release 1.3.1", "Add the new name, keep the old one as a wrapper that emits a `DeprecationWarning` naming the replacement, release 1.4.0, and remove the old name in 2.0.0", "Rename it and release 2.0.0 immediately", "Keep both names forever without any warning"]
  answer: B
  solution: |
    1. Removing a public name breaks callers, so it needs a major release, and users need warning first.
    2. Adding the new name is a backwards-compatible feature (a minor release); the old name warns and says what to use: **B**.
    3. A breaks users in a patch release. C breaks them with no warning. D never lets the interface move on and leaves users unaware.
:::

## Exercises

:::exercise [easy] Parse a wheel file name
Write `parse_wheel_name(filename)` returning a dictionary with keys `"name"`, `"version"`, `"build"`
(the optional build tag, or `None`), and `"python"`, `"abi"`, `"platform"` as **sets** (each tag may be
dot-separated). Raise `ValueError` if the name does not end in `.whl` or has the wrong number of parts.

```python starter
def parse_wheel_name(filename):
    # your code here
    pass
```

```python tests
w = parse_wheel_name("numpy-1.26.4-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl")
assert w == {"name": "numpy", "version": "1.26.4", "build": None, "python": {"cp312"},
             "abi": {"cp312"}, "platform": {"manylinux_2_17_x86_64", "manylinux2014_x86_64"}}, w
w = parse_wheel_name("fitkit-0.4.0-1-py2.py3-none-any.whl")
assert w["build"] == "1" and w["python"] == {"py2", "py3"} and w["platform"] == {"any"}
for bad in ["fitkit-0.4.0.tar.gz", "fitkit-0.4.0-any.whl"]:
    try:
        parse_wheel_name(bad)
        assert False, f"{bad} should raise ValueError"
    except ValueError:
        pass
```

:::solution
```python
def parse_wheel_name(filename):
    if not filename.endswith(".whl"):
        raise ValueError("not a wheel")
    parts = filename[:-4].split("-")
    if len(parts) == 5:
        name, version, py, abi, plat = parts
        build = None
    elif len(parts) == 6:
        name, version, build, py, abi, plat = parts
    else:
        raise ValueError(f"expected 5 or 6 dash-separated parts, got {len(parts)}")
    return {"name": name, "version": version, "build": build,
            "python": set(py.split(".")), "abi": set(abi.split(".")),
            "platform": set(plat.split("."))}
```
Wheel names can be split on `-` because the standard requires dashes inside the project name and
version to be replaced by underscores. The dotted sets let one file declare several compatible tags,
which is how a single manylinux wheel serves both the old and the new naming scheme.
:::
:::

:::exercise [easy] The next semantic version
Write `next_version(current, changes)`. `current` is `"MAJOR.MINOR.PATCH"`; `changes` is a list of
`"breaking"`, `"feature"` and `"fix"`. Return the next version under semantic versioning, with the 0.x
convention that a breaking change before 1.0 bumps the minor number. With no changes, return `current`.

```python starter
def next_version(current, changes):
    # your code here
    pass
```

```python tests
assert next_version("1.4.2", ["fix"]) == "1.4.3"
assert next_version("1.4.2", ["fix", "feature"]) == "1.5.0"
assert next_version("1.4.2", ["feature", "breaking", "fix"]) == "2.0.0"
assert next_version("0.4.0", ["breaking"]) == "0.5.0", "0.x: breaking bumps the minor"
assert next_version("0.4.0", ["feature"]) == "0.5.0"
assert next_version("0.4.0", ["fix"]) == "0.4.1"
assert next_version("2.0.0", []) == "2.0.0"
```

:::solution
```python
def next_version(current, changes):
    major, minor, patch = (int(x) for x in current.split("."))
    if "breaking" in changes:
        if major == 0:
            return f"0.{minor + 1}.0"
        return f"{major + 1}.0.0"
    if "feature" in changes:
        return f"{major}.{minor + 1}.0"
    if "fix" in changes:
        return f"{major}.{minor}.{patch + 1}"
    return current
```
The largest change decides, and every number to its right resets to zero. Before 1.0 the major
number stays at 0, so breaking changes and features both bump the minor number; that is why many
research packages stay at 0.x for years, and why users of a 0.x package should pin with `~=0.4.0`
rather than `>=0.4`.
:::
:::

:::exercise [medium] A layout linter
Write `layout_problems(paths, package)` that returns the **sorted** list of problem codes for a
repository given as a list of file paths:

* `"no-pyproject"`: no `pyproject.toml` at the top;
* `"flat-layout"`: `{package}/__init__.py` exists at the top level;
* `"no-package"`: neither `src/{package}/__init__.py` nor `{package}/__init__.py` exists;
* `"tests-in-package"`: some path starts with `src/{package}/tests/` or `{package}/tests/`;
* `"shadowing-module"`: a top-level `{package}.py` exists;
* `"missing-init"`: some directory under `src/{package}/` contains `.py` files but no `__init__.py`;
* `"no-license"`: no top-level file whose name starts with `LICENSE` or `LICENCE`.

```python starter
def layout_problems(paths, package):
    # your code here
    pass
```

```python tests
good = ["pyproject.toml", "LICENSE", "README.md", "src/fitkit/__init__.py", "src/fitkit/models.py",
        "src/fitkit/io/__init__.py", "src/fitkit/io/readers.py", "src/fitkit/data/constants.csv",
        "tests/test_models.py"]
assert layout_problems(good, "fitkit") == [], layout_problems(good, "fitkit")
bad = ["setup.py", "fitkit/__init__.py", "fitkit/tests/test_a.py", "fitkit.py"]
assert layout_problems(bad, "fitkit") == ["flat-layout", "no-license", "no-pyproject",
                                         "shadowing-module", "tests-in-package"], layout_problems(bad, "fitkit")
sub = ["pyproject.toml", "LICENCE.txt", "src/fitkit/__init__.py", "src/fitkit/solvers/fd.py",
       "src/fitkit/data/table.csv"]
assert layout_problems(sub, "fitkit") == ["missing-init"], "solvers/ has .py files but no __init__.py; data/ is fine"
assert layout_problems(["pyproject.toml", "LICENSE"], "fitkit") == ["no-package"]
```

:::hint
For `"missing-init"`, collect the directory of every `.py` file under `src/{package}/` (everything
before the last `/`) and check that each of those directories has an `__init__.py`. Directories that
contain only data never appear in that collection.
:::

:::solution
```python
def layout_problems(paths, package):
    paths = set(paths)
    top = {p for p in paths if "/" not in p}
    problems = set()
    if "pyproject.toml" not in paths:
        problems.add("no-pyproject")
    if f"{package}/__init__.py" in paths:
        problems.add("flat-layout")
    if f"src/{package}/__init__.py" not in paths and f"{package}/__init__.py" not in paths:
        problems.add("no-package")
    if any(p.startswith((f"src/{package}/tests/", f"{package}/tests/")) for p in paths):
        problems.add("tests-in-package")
    if f"{package}.py" in top:
        problems.add("shadowing-module")
    py_dirs = {p.rsplit("/", 1)[0] for p in paths
               if p.startswith(f"src/{package}/") and p.endswith(".py")}
    if any(f"{d}/__init__.py" not in paths for d in py_dirs):
        problems.add("missing-init")
    if not any(p.startswith(("LICENSE", "LICENCE")) for p in top):
        problems.add("no-license")
    return sorted(problems)
```
A directory without `__init__.py` is imported as an implicit *namespace package*, and some build
backends silently leave it out of the wheel, so its modules exist in the repository but not for users.
Checks like these are cheap to run in CI; tools such as the Scientific Python project's
repo-review apply a much longer list of the same kind of rules.
:::
:::

:::exercise [medium] Order versions correctly
Write `version_key(v)` so that `sorted(versions, key=version_key)` orders versions of the form
`N(.N)*[{a|b|rc}N][.postN][.devN]` by Python's rules: trailing zeros in the release do not matter
(`1.0 == 1.0.0`); a development release comes before everything else with the same release and
pre-release part; then alpha < beta < release candidate < final < post-releases. Raise `ValueError` for
anything else.

```python starter
import re

def version_key(v):
    # your code here
    pass
```

```python tests
vs = ["1.0.post1", "1.0", "1.0rc1", "1.0.dev3", "1.0a1", "1.0b2", "1.0a1.dev1",
      "1.0.0.post1.dev2", "0.9.9", "1.0.1", "1.0a2", "1.0b10", "0.10"]
expected = ["0.9.9", "0.10", "1.0.dev3", "1.0a1.dev1", "1.0a1", "1.0a2", "1.0b2", "1.0b10",
            "1.0rc1", "1.0", "1.0.0.post1.dev2", "1.0.post1", "1.0.1"]
assert sorted(vs, key=version_key) == expected, sorted(vs, key=version_key)
assert version_key("1.0") == version_key("1.0.0.0"), "trailing zeros do not matter"
for bad in ["1.0-beta", "v1.0", "1.0c1"]:
    try:
        version_key(bad)
        assert False, f"{bad} should raise ValueError"
    except ValueError:
        pass
```

:::hint
Use one regular expression with optional groups. Build a tuple
`(release, pre, post, dev)` where each part sorts correctly on its own: strip trailing zeros from the
release; map `a`, `b`, `rc` to 0, 1, 2 and a final release to 3; give a dev-only release a pre value
below every alpha; give "no post" the value -1 and "no dev" the value infinity.
:::

:::solution
```python
import re

_VERSION = re.compile(r"^(\d+(?:\.\d+)*)(?:(a|b|rc)(\d+))?(?:\.post(\d+))?(?:\.dev(\d+))?$")

def version_key(v):
    m = _VERSION.match(v)
    if not m:
        raise ValueError(f"not a valid version: {v!r}")
    release = [int(x) for x in m.group(1).split(".")]
    while len(release) > 1 and release[-1] == 0:
        release.pop()
    pre_label, pre_num, post, dev = m.group(2), m.group(3), m.group(4), m.group(5)
    if pre_label:
        pre = ({"a": 0, "b": 1, "rc": 2}[pre_label], int(pre_num))
    elif dev is not None and post is None:
        pre = (-1, 0)                    # 1.0.dev3 sorts before 1.0a1
    else:
        pre = (3, 0)                     # a final release
    post_key = -1 if post is None else int(post)
    dev_key = float("inf") if dev is None else int(dev)
    return (tuple(release), pre, post_key, dev_key)
```
Each field of the tuple is designed so that Python's ordinary tuple comparison does the right thing:
a missing post-release (-1) sorts before `.post0`, and a missing dev-release (infinity) sorts after
every `.devN` of the same version. The result agrees with the `packaging` library's `Version` on all
these cases; that library also handles epochs (`1!2.0`) and local versions (`+g1a2b3c4`), and is what
you should use in real code.
:::
:::

:::exercise [hard] Validate `pyproject.toml`
Write `validate_pyproject(text, modules)` that parses the TOML string and returns the **sorted** list
of problems from this set:

* `"no-build-system"`: no `[build-system]` table, or it lacks `build-backend`;
* `"no-name"`: `project.name` missing; `"bad-name"`: present but not matching
  `^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$`;
* `"no-version"`: `project.version` missing and `"version"` not listed in `project.dynamic`;
* `"no-requires-python"`: `project.requires-python` missing;
* `"pinned:<name>"`: a dependency in `project.dependencies` uses `==` (name as written, before any
  version or extras);
* `"bad-entry-point:<command>"`: a `project.scripts` target not of the form `module:function`, or
  whose module is not in the set `modules`.

Raise `ValueError` if the text is not valid TOML or has no `[project]` table.

```python starter
import re
import tomllib

def validate_pyproject(text, modules):
    # your code here
    pass
```

```python tests
good = '''
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
[project]
name = "fitkit"
dynamic = ["version"]
requires-python = ">=3.10"
dependencies = ["numpy>=1.24", "scipy[sparse]>=1.10"]
[project.scripts]
fitkit = "fitkit.cli:main"
'''
assert validate_pyproject(good, {"fitkit", "fitkit.cli"}) == []
bad = '''
[build-system]
requires = ["setuptools"]
[project]
name = "-fitkit"
dependencies = ["numpy==1.26.4", "scipy[sparse]==1.13.1", "pandas>=2"]
[project.scripts]
fitkit = "fitkit.cli:main"
fk-plot = "fitkit.plotting"
'''
got = validate_pyproject(bad, {"fitkit", "fitkit.plotting"})
assert got == ["bad-entry-point:fitkit", "bad-entry-point:fk-plot", "bad-name", "no-build-system",
               "no-requires-python", "no-version", "pinned:numpy", "pinned:scipy"], got
assert "no-name" in validate_pyproject('[project]\nversion = "1.0"\n', set())
for broken in ["[project\nname = 1", "[tool.x]\na = 1\n"]:
    try:
        validate_pyproject(broken, set())
        assert False, "should raise ValueError"
    except ValueError:
        pass
```

:::hint
`tomllib.loads` raises `tomllib.TOMLDecodeError`, which is a subclass of `ValueError`. For a
dependency's name, split at the first character that can start a version specifier, extras or a
marker: one of `<>=!~[;` or a space.
:::

:::solution
```python
import re
import tomllib

_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")

def validate_pyproject(text, modules):
    data = tomllib.loads(text)              # TOMLDecodeError is a ValueError
    if "project" not in data:
        raise ValueError("no [project] table")
    project = data["project"]
    problems = []
    if "build-backend" not in data.get("build-system", {}):
        problems.append("no-build-system")
    if "name" not in project:
        problems.append("no-name")
    elif not _NAME.match(project["name"]):
        problems.append("bad-name")
    if "version" not in project and "version" not in project.get("dynamic", []):
        problems.append("no-version")
    if "requires-python" not in project:
        problems.append("no-requires-python")
    for dep in project.get("dependencies", []):
        if "==" in dep:
            name = re.split(r"[<>=!~\[; ]", dep, maxsplit=1)[0]
            problems.append(f"pinned:{name}")
    for command, target in project.get("scripts", {}).items():
        module, sep, func = target.partition(":")
        if not sep or not func or module not in modules:
            problems.append(f"bad-entry-point:{command}")
    return sorted(problems)
```
Each rule prevents a real failure: without a build backend, `pip` guesses (and modern versions
refuse); an invalid name cannot be uploaded; a missing `requires-python` lets users on an old Python
install a version that crashes on import; exact pins make the package uninstallable next to others;
and an entry point naming a missing module installs a command that fails with an import error the
first time anyone runs it. The validators in the packaging ecosystem (such as `validate-pyproject`)
check the full schema the same way.
:::
:::

:::exercise [hard] Deprecations with a deadline
Write a decorator factory `deprecated(since, removed_in, use_instead)` that wraps a function so each
call emits a `DeprecationWarning` (with `stacklevel=2`) whose message contains the function's name,
`removed_in` and `use_instead`; the wrapper keeps the original's `__name__` and `__doc__`, and is
recorded in a module-level dictionary `REGISTRY` from the function name to `removed_in`. Then write
`overdue(current_version)` that returns the sorted names in `REGISTRY` whose `removed_in` version is
less than or equal to `current_version` (compare numeric versions as tuples, padding with zeros):
those are promises you are about to break, and a test should fail on them before a release.

```python starter
import functools
import warnings

REGISTRY = {}

def deprecated(since, removed_in, use_instead):
    # your code here
    pass

def overdue(current_version):
    # your code here
    pass
```

```python tests
import warnings

@deprecated("0.4.0", "0.6.0", "fit_lineshape(model='lorentz')")
def fit_lorentzian(x):
    "Fit a Lorentzian."
    return 2 * x

@deprecated("0.5.0", "1.0", "load_spectrum")
def read_data(path):
    return path

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    assert fit_lorentzian(3) == 6, "the wrapped function must still work"
assert len(caught) == 1 and caught[0].category is DeprecationWarning
msg = str(caught[0].message)
assert "fit_lorentzian" in msg and "0.6.0" in msg and "fit_lineshape(model='lorentz')" in msg, msg
assert fit_lorentzian.__name__ == "fit_lorentzian" and fit_lorentzian.__doc__ == "Fit a Lorentzian."
assert overdue("0.5.3") == []
assert overdue("0.6") == ["fit_lorentzian"], "0.6 == 0.6.0, so removal is due"
assert overdue("1.0.0") == ["fit_lorentzian", "read_data"]
```

:::hint
Inside `decorate(func)`, record `REGISTRY[func.__name__] = removed_in` once, build the message, and
return a `functools.wraps(func)` wrapper. For `overdue`, a helper that turns `"0.6"` into a tuple padded
to a fixed length makes the comparison one line.
:::

:::solution
```python
import functools
import warnings

REGISTRY = {}

def deprecated(since, removed_in, use_instead):
    def decorate(func):
        REGISTRY[func.__name__] = removed_in
        message = (f"{func.__name__} is deprecated since {since} and will be removed in "
                   f"{removed_in}; use {use_instead} instead")

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            warnings.warn(message, DeprecationWarning, stacklevel=2)
            return func(*args, **kwargs)
        return wrapper
    return decorate

def overdue(current_version):
    def key(v):
        parts = [int(x) for x in v.split(".")]
        return tuple(parts + [0] * (6 - len(parts)))
    now = key(current_version)
    return sorted(name for name, removed in REGISTRY.items() if key(removed) <= now)
```
The registry turns a promise in a docstring into something a test can check: a release test that
asserts `overdue(__version__) == []` fails until the overdue functions are actually removed (or the
promise is changed on purpose). `functools.wraps` copies the name, docstring and signature metadata so
that documentation tools and `help()` still describe the real function. Python 3.13 added a standard
`warnings.deprecated` decorator for the same job, which also lets static type checkers flag uses of
deprecated functions.
:::
:::

:::summary
- A **package** is importable by name wherever it is installed; a folder of scripts works only where
  it is. Use the **src layout**, tests outside the package, `importlib.resources` for data, entry
  points for commands, and no `sys.path` hacks.
- `pyproject.toml` holds the build system and the metadata: name, version, `requires-python`,
  dependency **ranges**, optional extras and scripts. Pick a build backend; for compiled code use
  scikit-build-core, meson-python or maturin, and cibuildwheel for the platform matrix.
- An **sdist** is source; a **wheel** is built, and its tags (Python, ABI, platform) say where it
  installs.
- **Semantic versioning** says what changed (major breaks, minor adds, patch fixes; 0.x may break in
  minor releases). Python's rules order dev < alpha < beta < rc < final < post, numerically.
- Change interfaces with **deprecations**: warn for at least one release, name the replacement, and
  keep the promised removal date.
- A release is a procedure: changelog, full tests, tag, clean build, **test the built artefacts**,
  publish (PyPI, conda-forge), archive with a DOI. Automate it in CI.
:::
