---
title: "Reproducible environments"
minutes: 80
objectives:
  - "Describe the layers of a computational environment and why transitive dependencies decide reproducibility"
  - "Write version ranges for a library and exact, hashed lock files for a study, and check a version against a specifier"
  - "Choose between virtual environments, conda, Spack and modules, containers and functional package managers for a given job"
  - "Explain content-addressed builds, and record an environment so that differences between machines can be diagnosed"
---

Your analysis gives a diffusion coefficient of $2.4137 \times 10^{-9}\ \mathrm{m^2/s}$ on your
laptop. On the cluster, the same script and the same data give $2.4152 \times 10^{-9}$. Which is
right? Perhaps both: the cluster may use a different linear-algebra library that rounds
differently, and your fitting routine may be sensitive. Perhaps neither: a new major version of
NumPy changed a default, or the cluster's SciPy has a bug fix your laptop lacks. You cannot even
start to answer until you know *exactly* what software each machine ran. This lesson is about
controlling that: describing an environment precisely, rebuilding it anywhere, and recording it
next to every result.

## What an environment is

The **environment** of a computation is everything outside your own code that can affect it.
It comes in layers:

```text
  your scripts and package             <- you control this (version control)
  Python packages: numpy, scipy, ...   <- pip / conda / uv
  the Python interpreter               <- 3.11 or 3.12? built how?
  compiled libraries: BLAS, LAPACK,    <- often chosen for you by the package
     FFTW, HDF5, MPI, CUDA
  the C library and compilers          <- the operating system
  the operating system kernel and drivers
  the hardware: CPU instruction set,   <- AVX-512? FMA? which GPU?
     GPU, interconnect
```

Every layer can change a number. The ones that bite most often are the middle three, because
they change silently when someone runs `pip install --upgrade` or when the cluster's
administrators update a module.

Your code names a handful of packages directly: these are its **direct dependencies**. Each of
them depends on others, and so on; the full set is the **transitive dependencies**. A
script that imports `pandas`, `scipy` and `matplotlib` typically pulls in twenty or more packages,
and the compiled libraries underneath them. You never chose most of them, yet any of them can
change your result. Reproducibility therefore means pinning the *whole* tree, not just the
names you typed.

Two packages that both depend on a third may need incompatible versions of it: the **diamond
dependency** problem. A package manager's **resolver** searches for one version of every
package that satisfies all the constraints at once (you wrote a backtracking resolver in se-370).
When it cannot, you are in **dependency hell**, and the fix is either to relax a constraint or to
isolate the two tools in separate environments.

You can list what is installed from inside Python. This snapshot is the minimum you should be able
to produce for any result:

```python run
import importlib.metadata as md
import platform
import sys

dists = sorted({(str(d.metadata["Name"]), d.version) for d in md.distributions()},
               key=lambda nv: nv[0].lower())
print(f"Python {platform.python_version()} on {sys.platform} ({platform.machine()})")
print(f"{len(dists)} distributions installed; the first few:")
for name, version in dists[:8]:
    print(f"  {name}=={version}")
```

## Saying which versions you mean

Python packaging writes version constraints as **specifiers** (defined in the packaging standard
known as PEP 440): `numpy>=1.24`, `scipy>=1.11,<2`, `pandas==2.2.2`, `matplotlib~=3.8.0`. The
operators are what you would guess, plus two special ones:

| Specifier | Means |
|---|---|
| `==2.2.2` | exactly this version |
| `==2.2.*` | any version starting 2.2 |
| `!=1.13.0` | anything except this (a known-bad release) |
| `>=1.24,<2` | a range; the comma means *and* |
| `~=3.8.1` | **compatible release**: `>=3.8.1` and `==3.8.*` |
| `~=3.8` | `>=3.8` and `==3.*` |

Which style you use depends on what you are writing. This distinction, between **abstract**
and **concrete** requirements, is the most important idea in this section:

* A **library**, meant to be installed alongside other code, declares the *widest* ranges it
  genuinely works with: `numpy>=1.24`. If every library pinned exact versions, no two could be
  installed together.
* A **study** (an application, an analysis, the code behind one paper) records the *exact* versions
  of the whole tree that produced the results. This is a **lock file**.

Most modern tools keep both: a short, hand-written file of abstract requirements, and a generated
lock file of concrete ones. With pip-tools it looks like this:

```text
# requirements.in  (hand-written: what the study needs)
numpy>=1.24
scipy>=1.11
pandas>=2.0
```

```text
$ pip-compile --generate-hashes requirements.in
# requirements.txt  (generated: every package in the tree, exact, with hashes)
numpy==1.26.4 \
    --hash=sha256:2e7b...a41f \
    --hash=sha256:9c1d...07be
pandas==2.2.2 \
    --hash=sha256:5d0a...c3e2
python-dateutil==2.9.0.post0 \
    --hash=sha256:a8b2...93b3
    # via pandas
pytz==2024.1 \
    --hash=sha256:328c...a319
    # via pandas
scipy==1.13.1 \
    --hash=sha256:7e91...1d0c
six==1.16.0 \
    --hash=sha256:8abb...9254
    # via python-dateutil
tzdata==2024.1 \
    --hash=sha256:2674...9252
    # via pandas
```

The **hashes** matter as much as the versions. A version number is a promise by whoever uploaded
the package; a hash is a fingerprint of the exact file. Installing with
`pip install --require-hashes -r requirements.txt` refuses any file whose SHA-256 is not in the
lock, which protects you both from a re-uploaded file and from a tampered one. Other tools do the
same with their own lock formats: `uv lock`, Poetry's `poetry.lock`, PDM, `conda-lock` for conda
environments, and pixi.

A lock file is specific to a platform: a wheel for Linux on x86-64 has a different hash from the
one for macOS on ARM. Good lock tools record all the platforms you ask for.

Here is the core of a specifier check for plain numeric versions. (Real versions can also have
pre-release and post-release parts; lesson 4 deals with them, and the `packaging` library
implements the full standard.)

```python run
def parse(v):
    return tuple(int(part) for part in v.split("."))

def padded(a, b):
    """Pad two version tuples with zeros to the same length: 1.2 == 1.2.0."""
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)), b + (0,) * (n - len(b))

def check(version, op, target):
    a, b = padded(parse(version), parse(target))
    return {"==": a == b, ">=": a >= b, "<=": a <= b, ">": a > b, "<": a < b}[op]

for v in ["1.23.5", "1.24.0", "1.26.4", "2.0.0", "2.1.1"]:
    ok = check(v, ">=", "1.24") and check(v, "<", "2")
    print(f"numpy {v:7} satisfies >=1.24,<2 ? {ok}")
```

Tuples compare element by element, so `(1, 26, 4) > (1, 24, 0)`; comparing the *strings* would
claim `"1.9" > "1.24"`, a classic bug.

## Isolation: virtual environments, conda, Spack and modules

Pinning says *what* to install; you also need somewhere to install it without disturbing other
projects. Four families of tool do this, and research computing uses all of them.

**Virtual environments** (`python -m venv`, or `uv venv`) give a project its own set of Python
packages on top of an existing interpreter. They are light and fast, but only manage Python
packages: the interpreter and the compiled libraries below it come from the system.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --require-hashes -r requirements.txt
python -m analysis run config.toml
```

**Conda** (and its fast reimplementations mamba and micromamba, and the project tool pixi) manages
*any* binary package, not just Python ones: the interpreter itself, BLAS, HDF5, MPI, compilers. The
community channel conda-forge builds tens of thousands of packages consistently. This is why conda
is popular in science: one file can pin Python, NumPy *and* the BLAS underneath.

```yaml
# environment.yml
name: diffusion-study
channels:
  - conda-forge
dependencies:
  - python=3.12
  - numpy=1.26
  - scipy=1.13
  - libblas=*=*openblas      # choose the BLAS implementation explicitly
  - h5py=3.11
  - pip
  - pip:
      - diffusion-tools==0.3.1
```

**Spack** and **EasyBuild** are built for supercomputers. They compile software from source for
the exact machine, with a chosen compiler, MPI and CPU target, and can keep many variants side by
side. Spack's syntax says precisely which build you want:

```bash
spack install py-scipy ^openblas@0.3.27 %gcc@13.2.0 target=zen4
spack env create study && spack -e study add py-numpy py-scipy hdf5+mpi ^openmpi@5
spack -e study concretize      # resolve the whole tree, then write spack.lock
```

Clusters usually expose such builds through **environment modules** (Lmod): `module load
gcc/13.2 openmpi/5.0 python/3.12` changes your paths to point at one build. Modules are convenient
and fast on the cluster's own hardware, but they are not portable and administrators replace them;
always record `module list` in your job's output.

| Tool | Manages | Portable? | Best for |
|---|---|---|---|
| venv + lock file | Python packages | yes, given the same interpreter | pure-Python projects, CI |
| conda / pixi + lock | Python, interpreter, compiled libraries | yes (per platform) | most scientific analysis |
| Spack / EasyBuild | everything, compiled for the machine | the recipe is; the build is per machine | HPC codes needing a tuned MPI, BLAS, GPU stack |
| Lmod modules | whatever the admins built | no | using the cluster's optimised builds |

:::example The laptop and the cluster disagree
**Problem.** Your fit gives $D = 2.4137$ (in units of $10^{-9}\ \mathrm{m^2/s}$) on the laptop and
$2.4152$ on the cluster. Both machines wrote environment snapshots. Find the likely cause.

**Plan.** Diff the snapshots, classify each change by how much it could matter, then think about
the size of the disagreement.

**Solution.**

```python run
laptop = {"python": "3.12.4", "numpy": "1.26.4", "scipy": "1.13.1", "pandas": "2.2.2",
          "openblas": "0.3.27", "matplotlib": "3.9.0"}
cluster = {"python": "3.11.9", "numpy": "2.0.1", "scipy": "1.13.1", "pandas": "2.2.2",
           "mkl": "2024.1", "matplotlib": "3.8.4"}

def parse(v):
    return tuple(int(x) for x in v.split("."))

def kind(old, new):
    a, b = parse(old), parse(new)
    if a == b:
        return "same"
    if b < a:
        return "DOWNGRADE"
    for i, label in enumerate(["MAJOR", "minor", "patch"]):
        if a[i] != b[i]:
            return label
    return "patch"

for name in sorted(laptop.keys() | cluster.keys()):
    if name not in cluster:
        print(f"{name:11} only on laptop ({laptop[name]})")
    elif name not in laptop:
        print(f"{name:11} only on cluster ({cluster[name]})")
    elif laptop[name] != cluster[name]:
        print(f"{name:11} {laptop[name]:>7} -> {cluster[name]:<7} {kind(laptop[name], cluster[name])}")
```

1. Plotting libraries (`matplotlib`) cannot change a fitted number. Ignore.
2. `python` 3.12 versus 3.11 rarely changes numerics, though it can change iteration orders and
   random-module algorithms in edge cases.
3. `numpy` 1.26 versus 2.0 is a **major** version: the NumPy 2 release changed type-promotion
   rules for scalars, which can change the precision of an intermediate result.
4. The **BLAS changed** from OpenBLAS to MKL. Different BLAS libraries block and order their
   sums differently and use different kernels, so results differ in the last bits.
5. The disagreement is in the fourth significant figure, $6 \times 10^{-4}$ relative. Last-bit
   differences ($10^{-16}$) can only grow that large if the fit is badly conditioned. So either
   the fit is ill-conditioned (a modelling problem worth knowing about) or a real behaviour
   change in NumPy 2 is involved.

**Check.** Build the laptop's exact lock on the cluster (or run the laptop's container there). If
the results then agree, the environment was the cause; then switch one package at a time (NumPy
first) to find which. If they still disagree, the hardware or the thread count is involved, and the
fit's conditioning should be examined.
:::

## Containers and content-addressed builds

A **container** packages a whole user-space environment (operating-system libraries, interpreter,
packages, your code) into an **image** that runs the same way on any Linux machine with a
container runtime. **Docker** dominates on laptops and in the cloud; on clusters you will meet
**Apptainer** (formerly Singularity), which runs images as an ordinary user, stores them as a
single file and works with the shared file systems, MPI and GPUs of a cluster.

```dockerfile
# Dockerfile
FROM python:3.12.4-slim@sha256:1f2e...9a7c     # pin the base image by DIGEST, not just by tag
ENV OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt
COPY . /opt/analysis
RUN pip install --no-deps /opt/analysis
ENTRYPOINT ["python", "-m", "analysis"]
```

```bash
docker build -t analysis:0.3.1 .
docker save analysis:0.3.1 -o analysis.tar
apptainer build analysis.sif docker-archive:analysis.tar     # on the cluster
srun apptainer exec --bind /scratch analysis.sif python -m analysis run config.toml
```

Note the `@sha256:...` on the base image. A **tag** such as `python:3.12` is a name that its
publisher moves to a new image every time they rebuild; a **digest** names one image by the hash of
its content, forever. The same goes for everything else: `apt-get install` inside a Dockerfile
installs whatever is current on build day, so a Dockerfile is a *recipe*, and building it twice a
year apart gives two different images. The reproducible artefact is the **built image**, which you
should archive with the paper, not just the Dockerfile.

**Functional package managers**, Nix and GNU Guix, take the hashing idea to its conclusion. Every
package is built in isolation from a **derivation**: its source, its build script and the exact
derivations of all its dependencies. The package is installed at a path containing a hash of
*all* of that, such as `/nix/store/7xq...-numpy-1.26.4`. Two consequences follow:

* Two builds with identical inputs land at the same path, so they can be shared and cached.
* Change *anything* below a package (a patch to OpenBLAS, a different compiler flag) and its hash
  changes, so every package above it gets a new hash and is rebuilt. Nothing is ever silently
  mixed.

This idea, naming a thing by the hash of everything that went into it, is called **content
addressing**. It appears in Git (a commit's name is a hash of its tree and its parents), in
container layers, in Nix and Guix, and in the workflow tools of lesson 5.

:::example What has to be rebuilt after a BLAS patch?
**Problem.** A security fix is released for OpenBLAS. In a content-addressed package set, which
packages of your analysis environment get new identities?

**Plan.** Give each package a hash computed from its own name, version and source plus the
hashes of its dependencies, computed recursively. Change OpenBLAS's source and compare.

**Solution.**

```python run
import hashlib

packages = {
    "glibc":      {"version": "2.39",   "source": "src-a1", "deps": []},
    "python":     {"version": "3.12.4", "source": "src-b2", "deps": ["glibc"]},
    "openblas":   {"version": "0.3.27", "source": "src-c3", "deps": ["glibc"]},
    "numpy":      {"version": "1.26.4", "source": "src-d4", "deps": ["python", "openblas"]},
    "scipy":      {"version": "1.13.1", "source": "src-e5", "deps": ["python", "numpy", "openblas"]},
    "pandas":     {"version": "2.2.2",  "source": "src-f6", "deps": ["python", "numpy"]},
    "matplotlib": {"version": "3.9.0",  "source": "src-a7", "deps": ["python", "numpy"]},
    "analysis":   {"version": "0.3.1",  "source": "src-b8", "deps": ["scipy", "pandas", "matplotlib"]},
}

def drv_hash(name, pkgs, memo):
    """Hash of everything that goes into a package, dependencies included."""
    if name not in memo:
        p = pkgs[name]
        dep_hashes = sorted(drv_hash(d, pkgs, memo) for d in p["deps"])
        text = "|".join([name, p["version"], p["source"], *dep_hashes])
        memo[name] = hashlib.sha256(text.encode()).hexdigest()[:12]
    return memo[name]

before = {n: drv_hash(n, packages, {}) for n in packages}
packages["openblas"]["source"] = "src-c3-with-security-patch"
after = {n: drv_hash(n, packages, {}) for n in packages}

for n in packages:
    flag = "REBUILD" if before[n] != after[n] else "same"
    print(f"{n:11} {before[n]} -> {after[n]}  {flag}")
```

1. `openblas` changes because its source changed.
2. `numpy` and `scipy` depend on it directly, so their hashes change.
3. `pandas` and `matplotlib` depend on `numpy`, so they change too, although they never call
   BLAS themselves.
4. `analysis` depends on all of those and changes.
5. `glibc` and `python` are below OpenBLAS, not above it, and keep their hashes.

**Check.** The changed set is exactly the packages from which OpenBLAS can be reached by following
dependencies: the "reverse dependencies" of OpenBLAS, plus OpenBLAS itself. That is the right
answer: `pandas` compiled against a NumPy that links a different BLAS is, strictly, a different
build.
:::

A related movement, **reproducible builds**, aims for *bit-for-bit identical* binaries from the
same source on any machine. The obstacles are mundane: timestamps embedded in archives, file-system
order in tarballs, build paths compiled into debug information. The usual fixes are to set the
environment variable `SOURCE_DATE_EPOCH` to a fixed time, sort file lists, and strip paths. These
are the same hidden inputs you met in lesson 1, at the level of compilers.

## Numbers that differ between machines, and recording what ran

Even in identical environments, numerics can differ between machines, for three reasons:

1. **Thread counts.** A BLAS dot product or matrix multiply splits the work into blocks, one per
   thread, and adds the partial results; a different thread count is a different summation order.
2. **Instruction sets.** A CPU with **fused multiply-add** (FMA) computes $a \times b + c$ with a
   single rounding instead of two. Libraries pick different kernels on different CPUs.
3. **Compiler flags.** `-ffast-math` (or `-Ofast`) lets the compiler reorder floating-point
   operations as if they were associative; never use it for code whose results must be
   reproducible without testing what it changes.

You can see the first effect by doing the blocking by hand:

```python run
import numpy as np

rng = np.random.default_rng(0)
x = rng.normal(size=1_000_000)
y = rng.normal(size=1_000_000)

def blocked_dot(x, y, block):
    """A dot product computed the way a threaded BLAS does: per-block partial sums."""
    return sum(float(np.dot(x[i:i + block], y[i:i + block])) for i in range(0, len(x), block))

for block in (1_000_000, 250_000, 62_500, 4096):
    print(f"block {block:>9}: {blocked_dot(x, y, block)!r}")
```

The practical policy has three parts:

* **Pin** the thread counts in your job scripts (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`,
  `MKL_NUM_THREADS`). Some libraries also offer a reproducibility mode that fixes their summation
  order whatever the thread count (Intel MKL's is controlled by `MKL_CBWR`); it costs some speed.
* **Record** the environment with every result: the lock file's hash, the container digest or the
  output of `module list`, the thread settings, the CPU model.
* **Test** with tolerances chosen from the science, not with `==` (lesson 3).

A short function that captures what matters can go into every provenance record from lesson 1:

```python run
import importlib.metadata as md
import json
import os
import platform

def environment_snapshot(packages=("numpy", "scipy", "pandas")):
    versions = {}
    for name in packages:
        try:
            versions[name] = md.version(name)
        except md.PackageNotFoundError:
            versions[name] = None
    threads = {k: os.environ.get(k) for k in
               ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "machine": platform.machine(),
        "system": platform.system(),
        "packages": versions,
        "threads": threads,
    }

print(json.dumps(environment_snapshot(), indent=2))
```

:::warning Common mistakes
1. **Pinning only your direct dependencies.** `numpy==1.26.4` in a requirements file still lets
   every transitive dependency float. Lock the whole tree, with hashes.
2. **Pinning exact versions in a library.** If your package declares `numpy==1.26.4`, nobody can
   install it next to anything that needs another NumPy. Libraries declare ranges; studies lock.
3. **Comparing version strings as strings.** `"1.10" < "1.9"` is `True` for strings. Compare
   tuples of integers, or use a proper version parser.
4. **Trusting a tag.** `FROM python:3.12` or `module load python/3` mean different things next
   year. Pin by digest or exact version, and archive the built image.
5. **Treating the Dockerfile as the reproducible artefact.** Rebuilding it later fetches newer
   packages. The built image (with its digest) is what reproduces the result.
6. **Not recording thread counts.** A job that inherits the node's default thread count computes
   different last bits on different nodes. Set the variables explicitly and write them into the
   output.
:::

:::quiz Quick check
- q: "You are publishing a small library of fitting routines that others will install next to their own code. What should its dependency declaration look like?"
  options: ["`numpy==1.26.4`, exactly the version you tested", "`numpy>=1.24`, the widest range you have tested it with", "No NumPy entry at all; users will have it anyway", "A full lock file with hashes for every transitive dependency"]
  answer: B
  solution: |
    1. A library is installed *alongside* other packages, so it must leave the resolver room: declare abstract requirements, the widest range that works: **B**.
    2. A exact pin makes the library uninstallable next to anything needing another NumPy.
    3. C leaves an import error for anyone in a fresh environment.
    4. D is right for a *study* or application, not for a library.
- q: "Which versions satisfy the specifier `~=2.1.3`? Select all that apply."
  type: multi
  options: ["`2.1.3`", "`2.1.9`", "`2.2.0`", "`2.1.2`"]
  answer: [A, B]
  solution: |
    1. `~=2.1.3` means `>=2.1.3` and `==2.1.*`: drop the last part, and the rest must match.
    2. A: equal to the lower bound, and starts with 2.1: yes.
    3. B: above 2.1.3 and starts with 2.1: yes.
    4. C: 2.2.0 does not start with 2.1. D: 2.1.2 is below the lower bound.
    5. So **A and B**.
- q: "In a content-addressed package set, the C library `glibc` gets a patch. Every other package depends on it, directly or indirectly. Which packages get new hashes?"
  options: ["Only `glibc`", "`glibc` and the packages that list it as a direct dependency", "Every package in the set", "None, because the version number did not change"]
  answer: C
  solution: |
    1. A package's hash includes the hashes of its dependencies, recursively.
    2. If `glibc`'s hash changes, every package that can reach `glibc` through the dependency graph changes too.
    3. Every package depends on it directly or indirectly, so **every** hash changes: **C**.
    4. B forgets the indirect dependents; D is wrong because the hash covers the source, not just the version number.
- q: "Why should a Dockerfile pin its base image as `python:3.12.4-slim@sha256:...` rather than `python:3.12`?"
  options: ["Digests download faster", "A tag can be moved to a new image at any time; a digest names one exact image by its content", "Docker refuses unpinned images", "The digest also pins every package installed later with pip"]
  answer: B
  solution: |
    1. A tag is a movable label: the publisher repoints `python:3.12` with every rebuild.
    2. A digest is the hash of the image's content, so it identifies one image forever: **B**.
    3. A and C are false. D is false: later `RUN pip install` lines are only pinned by your own lock file and hashes.
:::

## Exercises

:::exercise [easy] Read a freeze file
`pip freeze` prints one `name==version` line per package. Write `parse_freeze(text)` that returns
a dictionary from the **normalised** name to the version string. Normalise as the packaging
standard does: lower-case, with every run of `-`, `_` or `.` replaced by a single `-`. Skip blank
lines, lines starting with `#`, and lines starting with `-e` (editable installs).

```python starter
import re

def parse_freeze(text):
    # your code here
    pass
```

```python tests
text = """
# environment of run 42
numpy==1.26.4
Scikit_Learn==1.5.0
ruamel.yaml==0.18.6
-e ./my-package

zope.interface==6.4
"""
got = parse_freeze(text)
assert got == {"numpy": "1.26.4", "scikit-learn": "1.5.0", "ruamel-yaml": "0.18.6",
               "zope-interface": "6.4"}, got
assert parse_freeze("") == {}
```

:::solution
```python
import re

def parse_freeze(text):
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("-e"):
            continue
        name, version = line.split("==", 1)
        out[re.sub(r"[-_.]+", "-", name).lower()] = version.strip()
    return out
```
Name normalisation matters because `Scikit_Learn`, `scikit-learn` and `scikit.learn` are the same
package to an installer. Comparing two environments without normalising reports false differences.
:::
:::

:::exercise [easy] How big is the change?
Write `classify_change(old, new)` for numeric versions such as `"1.26.4"` (any number of parts;
treat missing parts as 0). Return `"same"`, `"downgrade"` (new is lower), or else the first part
that increased, as `"major"` (first part), `"minor"` (second) or `"patch"` (any later part).

```python starter
def classify_change(old, new):
    # your code here
    pass
```

```python tests
assert classify_change("1.26.4", "2.0.0") == "major"
assert classify_change("1.26.4", "1.27.0") == "minor"
assert classify_change("1.26.4", "1.26.5") == "patch"
assert classify_change("1.2", "1.2.0") == "same", "1.2 and 1.2.0 are the same version"
assert classify_change("2.0", "1.99.9") == "downgrade"
assert classify_change("1.9", "1.10") == "minor", "compare numbers, not strings"
assert classify_change("3.1.4.1", "3.1.4.2") == "patch"
```

:::solution
```python
def classify_change(old, new):
    a = [int(x) for x in old.split(".")]
    b = [int(x) for x in new.split(".")]
    n = max(len(a), len(b))
    a += [0] * (n - len(a))
    b += [0] * (n - len(b))
    if a == b:
        return "same"
    if b < a:
        return "downgrade"
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return ["major", "minor"][i] if i < 2 else "patch"
```
Padding with zeros makes `1.2` equal to `1.2.0`. Lists of integers compare element by element,
which is what version order means; `"1.9" < "1.10"` would be `False` as strings.
:::
:::

:::exercise [medium] Check a specifier
Write `satisfies(version, spec)` for numeric versions. `spec` is a comma-separated list of clauses,
all of which must hold. Support `==`, `!=`, `>=`, `<=`, `>`, `<`, the wildcard form `==X.Y.*`, and
`~=` (compatible release: `~=X.Y.Z` means `>=X.Y.Z` and `==X.Y.*`; `~=X.Y` means `>=X.Y` and
`==X.*`). Pad missing parts with zeros when comparing.

```python starter
def satisfies(version, spec):
    # your code here
    pass
```

```python tests
assert satisfies("1.26.4", ">=1.24,<2")
assert not satisfies("2.0.0", ">=1.24,<2")
assert satisfies("1.24", ">=1.24.0"), "1.24 == 1.24.0"
assert satisfies("2.1.9", "~=2.1.3") and not satisfies("2.2.0", "~=2.1.3") and not satisfies("2.1.2", "~=2.1.3")
assert satisfies("3.9.1", "~=3.8") and not satisfies("4.0", "~=3.8")
assert satisfies("1.13.1", "!=1.13.0") and not satisfies("1.13.0", ">=1.11, !=1.13.0")
assert satisfies("2.2.7", "==2.2.*") and not satisfies("2.3.0", "==2.2.*")
assert satisfies("1.10", ">1.9"), "numeric, not string, comparison"
```

:::hint
Parse each clause by checking the two-character operators (`~=`, `==`, `!=`, `>=`, `<=`) before
the one-character ones. A wildcard `==2.2.*` holds when the version's first parts equal `(2, 2)`.
`~=` is two clauses in disguise: a `>=` and a wildcard on all but the last part of its target.
:::

:::solution
```python
def satisfies(version, spec):
    def parse(v):
        return tuple(int(x) for x in v.split("."))

    def pad(a, b):
        n = max(len(a), len(b))
        return a + (0,) * (n - len(a)), b + (0,) * (n - len(b))

    def prefix_match(v, prefix):
        v = v + (0,) * max(0, len(prefix) - len(v))
        return v[:len(prefix)] == prefix

    v = parse(version)
    for clause in spec.split(","):
        clause = clause.strip()
        op = clause[:2] if clause[:2] in ("~=", "==", "!=", ">=", "<=") else clause[:1]
        target = clause[len(op):].strip()
        if op == "==" and target.endswith(".*"):
            ok = prefix_match(v, parse(target[:-2]))
        elif op == "~=":
            t = parse(target)
            a, b = pad(v, t)
            ok = a >= b and prefix_match(v, t[:-1])
        else:
            a, b = pad(v, parse(target))
            ok = {"==": a == b, "!=": a != b, ">=": a >= b, "<=": a <= b,
                  ">": a > b, "<": a < b}[op]
        if not ok:
            return False
    return True
```
Testing two-character operators first avoids reading `>=` as `>` followed by `=1.24`. The
compatible-release operator is the sensible default for "a version I tested, plus bug-fix
releases": `~=1.4.2` lets in 1.4.9 but not 1.5.0. Real versions also carry pre-releases such as
`2.0.0rc1`; the full rules are in the version-specifier standard and implemented by the
`packaging` library, which you should use in real code.
:::
:::

:::exercise [medium] Diff two environments
Write `env_diff(a, b)` for two dictionaries from package name to version. Return a dictionary with
keys `"added"` (sorted names only in `b`), `"removed"` (sorted names only in `a`) and `"changed"`
(a list of `(name, old, new)` tuples, sorted by name, for names in both with different versions).

```python starter
def env_diff(a, b):
    # your code here
    pass
```

```python tests
a = {"numpy": "1.26.4", "scipy": "1.13.1", "openblas": "0.3.27", "tqdm": "4.66.4"}
b = {"numpy": "2.0.1", "scipy": "1.13.1", "mkl": "2024.1", "tqdm": "4.66.5", "h5py": "3.11.0"}
d = env_diff(a, b)
assert d["added"] == ["h5py", "mkl"], d
assert d["removed"] == ["openblas"], d
assert d["changed"] == [("numpy", "1.26.4", "2.0.1"), ("tqdm", "4.66.4", "4.66.5")], d
assert env_diff(a, a) == {"added": [], "removed": [], "changed": []}
```

:::solution
```python
def env_diff(a, b):
    return {
        "added": sorted(b.keys() - a.keys()),
        "removed": sorted(a.keys() - b.keys()),
        "changed": [(n, a[n], b[n]) for n in sorted(a.keys() & b.keys()) if a[n] != b[n]],
    }
```
Dictionary key views support set operations directly, which makes each part one line. In
practice you would feed this two `parse_freeze` results (or two conda exports) and look at
`changed` first, ordered by `classify_change`: major changes and swapped compiled libraries
(`openblas` removed, `mkl` added) are the usual suspects.
:::
:::

:::exercise [hard] The rebuild order
In a content-addressed package set, changing some packages forces a rebuild of everything that
depends on them, directly or indirectly. Write `rebuild_order(deps, changed)`. `deps` maps every
package to the list of packages it depends on; `changed` is a set of packages. Return the list of
all packages that must be rebuilt (the changed ones and all their dependents), in an order where
every package comes after the packages it depends on; among packages that are ready at the same
time, take them in alphabetical order. Raise `ValueError` if the packages to rebuild contain a
dependency cycle.

```python starter
def rebuild_order(deps, changed):
    # your code here
    pass
```

```python tests
deps = {"glibc": [], "python": ["glibc"], "openblas": ["glibc"],
        "numpy": ["python", "openblas"], "scipy": ["python", "numpy", "openblas"],
        "pandas": ["python", "numpy"], "matplotlib": ["python", "numpy"],
        "analysis": ["scipy", "pandas", "matplotlib"], "docs": ["python"]}
assert rebuild_order(deps, {"openblas"}) == ["openblas", "numpy", "matplotlib", "pandas", "scipy", "analysis"], rebuild_order(deps, {"openblas"})
assert rebuild_order(deps, {"analysis"}) == ["analysis"]
assert rebuild_order(deps, {"python", "openblas"})[:2] == ["openblas", "python"]
assert rebuild_order(deps, {"glibc"})[0] == "glibc" and len(rebuild_order(deps, {"glibc"})) == len(deps)
assert rebuild_order(deps, set()) == []
cyc = {"a": ["b"], "b": ["a"], "c": []}
try:
    rebuild_order(cyc, {"a"})
    assert False, "a cycle must raise ValueError"
except ValueError:
    pass
assert rebuild_order(cyc, {"c"}) == ["c"], "a cycle elsewhere does not matter"
```

:::hint
First invert the graph: for each package, who depends on it? A search from the changed packages
along these reverse edges finds everything to rebuild. Then run Kahn's algorithm on just those
packages, counting only dependencies that are themselves being rebuilt, and keep the ready
packages in a heap so you always take the alphabetically smallest.
:::

:::solution
```python
import heapq

def rebuild_order(deps, changed):
    dependents = {p: [] for p in deps}
    for p, ds in deps.items():
        for d in ds:
            dependents[d].append(p)

    todo, stack = set(), list(changed)
    while stack:                                  # reverse reachability
        p = stack.pop()
        if p not in todo:
            todo.add(p)
            stack.extend(dependents[p])

    waiting = {p: sum(1 for d in deps[p] if d in todo) for p in todo}
    ready = [p for p in todo if waiting[p] == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        p = heapq.heappop(ready)
        order.append(p)
        for q in dependents[p]:
            if q in todo:
                waiting[q] -= 1
                if waiting[q] == 0:
                    heapq.heappush(ready, q)
    if len(order) != len(todo):
        raise ValueError("dependency cycle among packages to rebuild")
    return order
```
The first loop finds the **reverse transitive closure** of the changed set: exactly the packages
whose content hashes change. The second is Kahn's topological sort restricted to that set; a
package becomes ready once all of its *rebuilt* dependencies are done (dependencies that are not
rebuilt already exist). If a cycle is present, the packages on it never become ready, so fewer
packages come out than went in, which is how the cycle is detected. Nix, Guix and Spack schedule
builds this way, running all ready packages in parallel rather than one at a time.
:::
:::

:::exercise [hard] Why is this installed?
An environment contains packages nobody remembers asking for. Write `why_installed(deps, top)`.
`deps` maps each installed package to its list of dependencies; `top` is the list of top-level
requirements. Return a dictionary from every installed package to the sorted list of top-level
requirements that need it (directly, indirectly, or by being that requirement). Packages needed by
nothing get an empty list. Raise `ValueError` if any package depends on something that is not
installed. Dependency cycles can occur and must not cause infinite loops.

```python starter
def why_installed(deps, top):
    # your code here
    pass
```

```python tests
deps = {"analysis-tools": ["numpy", "pandas"], "pandas": ["numpy", "python-dateutil", "tzdata"],
        "python-dateutil": ["six"], "six": [], "numpy": [], "tzdata": [],
        "matplotlib": ["numpy", "pillow"], "pillow": [], "old-thing": ["six"],
        "cyc-a": ["cyc-b"], "cyc-b": ["cyc-a"]}
w = why_installed(deps, ["analysis-tools", "matplotlib", "cyc-a"])
assert w["numpy"] == ["analysis-tools", "matplotlib"], w["numpy"]
assert w["six"] == ["analysis-tools"], "six comes in via pandas -> python-dateutil"
assert w["pillow"] == ["matplotlib"]
assert w["old-thing"] == [], "nothing needs old-thing: a candidate for removal"
assert w["analysis-tools"] == ["analysis-tools"]
assert w["cyc-b"] == ["cyc-a"] and w["cyc-a"] == ["cyc-a"], "cycles are fine"
try:
    why_installed({"a": ["missing"]}, ["a"])
    assert False, "a missing dependency must raise ValueError"
except ValueError:
    pass
```

:::solution
```python
def why_installed(deps, top):
    for p, ds in deps.items():
        for d in ds:
            if d not in deps:
                raise ValueError(f"{p} depends on {d}, which is not installed")
    reasons = {p: set() for p in deps}
    for root in top:
        seen, stack = set(), [root]
        while stack:
            p = stack.pop()
            if p in seen:
                continue
            seen.add(p)
            reasons[p].add(root)
            stack.extend(deps[p])
    return {p: sorted(r) for p, r in reasons.items()}
```
One depth-first search per top-level requirement marks everything it reaches; the `seen` set makes
cycles harmless. Checking for missing dependencies first turns a confusing `KeyError` deep in the
search into a clear message. Packages with an empty list are leftovers from earlier experiments:
removing them shrinks the environment and, more importantly, the number of things that can
change your results. Tools such as pipdeptree (with its reverse mode) answer the same question
for a real environment.
:::
:::

:::summary
- An **environment** has layers: packages, interpreter, compiled libraries (BLAS, MPI, HDF5),
  system libraries, kernel and hardware. Your result depends on the whole **transitive**
  dependency tree, not just what you import.
- **Libraries** declare the widest version **ranges** that work; **studies** record a **lock
  file** with exact versions and hashes of the whole tree. Keep both: abstract requirements and a
  generated lock.
- Compare versions as numbers, never as strings; know the specifiers, including `~=`.
- **venv** isolates Python packages; **conda/pixi** also pin the interpreter and compiled
  libraries; **Spack/EasyBuild** and **modules** build for the cluster's hardware; **containers**
  (Docker, Apptainer on clusters) package a whole user space. Archive the built image and pin bases
  by digest.
- **Content addressing** (Nix, Guix, Git, container layers) names a build by the hash of all its
  inputs, so any change below a package changes its identity.
- Thread counts, CPU instruction sets and compiler flags change the last bits even in identical
  environments: pin the threads, record the environment with every result, and test with
  tolerances.
:::
