---
title: "Workflows and automation on clusters"
minutes: 90
objectives:
  - "Express a computational study as a DAG of steps with declared inputs and outputs, and run it with a workflow manager"
  - "Recompute only what changed, using content-hash cache keys, atomic outputs and idempotent steps"
  - "Record provenance for every output and version large data by hashing, so any result can be traced and any change detected"
  - "Map a workflow onto a batch scheduler: job arrays, dependencies, grouping small tasks, retries and recovery of failed runs"
---

You submit a parameter sweep before going home: 20 temperatures, 20 random seeds, 400 jobs. In the
morning the queue is empty and the results folder has 400 subfolders. Your analysis script crashes on
the first file it cannot parse. Some runs hit the wall-clock limit and wrote half a trajectory; a node
failed and took six jobs with it; two runs found an input file still being written by another job.
Which of the 400 results can you trust? Without a record, the only safe answer is "none", and the
only safe action is to rerun everything: another 2000 core-hours and another night. This lesson is
about never being in that position. A **workflow** turns a study into an explicit graph of steps, so
that a tool, not your memory, knows what depends on what, what has been done, what failed and what
must be redone.

## A study is a DAG

Every computational study is a set of steps, each reading some files and writing others: generate
inputs, run simulations, post-process each run, aggregate, fit, plot. Draw an arrow from each step to
the steps that consume its outputs and you have a **directed acyclic graph** (DAG), the same structure
you met for builds and CI pipelines in se-370:

```text
config.yaml
    │
    ▼
 simulate(T, seed) ──► msd(T, seed) ──┐            one per (T, seed): 400 of each
                                      ├──► fit_D(T) ──┐        one per T: 20
 simulate(T, seed) ──► msd(T, seed) ──┘               ├──► figure_D_vs_T.pdf
                                                      │
                                       fit_D(T') ─────┘
```

A **workflow manager** reads a description of the steps, works out the graph from their declared
inputs and outputs, and runs whatever is needed to produce the files you ask for, in a valid order,
in parallel where the graph allows. You already know the oldest one, **Make**. Science has many more:

| Tool | Style | Typical users |
|---|---|---|
| Make | rules from file patterns, timestamps | small pipelines, compiling |
| **Snakemake** | Make-like rules in Python, wildcards, cluster executors | bioinformatics, physics, chemistry |
| **Nextflow** | dataflow processes and channels | genomics |
| CWL, WDL | language-neutral workflow standards | shared and archived pipelines |
| Parsl, Dask | workflows as Python function calls | Python-centred HPC and data work |
| **AiiDA**, FireWorks, atomate | databases of calculations with full provenance | materials science, high-throughput DFT |

A Snakemake description of the study above shows the idea. Each **rule** says how to make a file
whose name matches its `output` pattern; `{T}` and `{seed}` are **wildcards** filled in from the file
names that are needed:

```python
# Snakefile
configfile: "config.yaml"
SEEDS = range(config["n_seeds"])
TEMPS = config["temperatures"]

rule all:                                   # the target: what "done" means
    input: "results/figure_D_vs_T.pdf"

rule simulate:
    output: "runs/T{T}/seed{seed}/traj.h5"
    params: steps=config["steps"]
    threads: 4
    resources: mem_mb=8000, runtime=120     # minutes; used when submitting to SLURM
    shell: "md-run --T {wildcards.T} --seed {wildcards.seed} --steps {params.steps} "
           "--threads {threads} -o {output}"

rule msd:
    input: "runs/T{T}/seed{seed}/traj.h5"
    output: "runs/T{T}/seed{seed}/msd.npy"
    script: "scripts/msd.py"

rule fit_D:
    input: expand("runs/T{{T}}/seed{seed}/msd.npy", seed=SEEDS)
    output: "results/D_T{T}.json"
    script: "scripts/fit_D.py"

rule figure:
    input: expand("results/D_T{T}.json", T=TEMPS)
    output: "results/figure_D_vs_T.pdf"
    script: "scripts/plot.py"
```

```bash
snakemake -n                        # dry run: list the jobs that would run, and why
snakemake --cores 8                 # run on this machine
snakemake --dag | dot -Tpdf > dag.pdf
```

Two properties make this far better than a hand-written driver script. It is **declarative**: you say
what each step needs and makes, and the order is derived, so adding a step cannot break the order of
the others. And it is **target-driven**: asking for the figure runs exactly what the figure needs and
nothing else.

Python's standard library can do the graph part for you. `graphlib.TopologicalSorter` gives a valid
order, and its "ready" sets are the steps that can run in parallel:

```python run
from graphlib import TopologicalSorter

temps, seeds = [300, 350], [0, 1, 2]
deps = {}
for T in temps:
    for s in seeds:
        deps[f"simulate T={T} s={s}"] = []
        deps[f"msd T={T} s={s}"] = [f"simulate T={T} s={s}"]
    deps[f"fit_D T={T}"] = [f"msd T={T} s={s}" for s in seeds]
deps["figure"] = [f"fit_D T={T}" for T in temps]

ts = TopologicalSorter(deps)
ts.prepare()
wave = 1
while ts.is_active():
    ready = sorted(ts.get_ready())
    print(f"wave {wave}: {len(ready)} step(s) can run in parallel: {ready[:3]}{' ...' if len(ready) > 3 else ''}")
    ts.done(*ready)
    wave += 1
```

The number of waves is the length of the **critical path**; the size of the widest wave is the most
parallelism the study can use.

## Only redo what changed

The second job of a workflow manager is deciding what is **up to date**. Make uses **timestamps**: an
output is stale if any input is newer. That is simple and fast, but wrong in both directions. Copying
a project, restoring from a backup, or running `touch` changes timestamps without changing content, and
triggers needless recomputation (expensive when a step takes a day). Changing a *parameter* or the
*code* of a step changes nothing on disk that Make watches, so stale results survive.

The robust alternative is a **content-addressed cache**, the idea of lessons 1 and 2 applied to steps.
Each step's **cache key** is a hash of everything that determines its output:

$$\text{key}(\text{step}) = H\big(\text{step's code version},\ \text{canonical parameters},\ \text{keys (or content hashes) of its inputs}\big).$$

If the key has been computed before, the stored result is reused; otherwise the step runs. Change a
parameter and that step's key changes, which changes the keys of everything downstream, and only those
steps rerun. Snakemake tracks code and parameter changes alongside timestamps, and tools such as DVC,
Nix-style builders and AiiDA's caching use keys like this.

Two more properties make reruns safe:

* **Atomic outputs.** A step that is killed halfway must not leave a half-written file with the final
  name, or the next run will think it is done. Write to a temporary file in the same directory and
  rename it at the end: on POSIX file systems a rename within one file system is atomic, so the final
  name either does not exist or names a complete file.
* **Idempotent steps.** Running a step twice must give the same result as running it once: no
  appending to a shared log file, no incrementing a counter in a database, no reading an output of
  your own previous attempt.

```python run
import os
import tempfile
from pathlib import Path

def write_atomically(path: Path, data: bytes):
    """Either the old file, or the complete new one: never half a file."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())       # make sure the bytes reach the disk before the rename
        os.replace(tmp, path)          # atomic within one file system
    except BaseException:
        os.unlink(tmp)
        raise

out = Path(tempfile.mkdtemp()) / "msd.npy"
write_atomically(out, b"\x93NUMPY fake payload")
print(out.name, "exists:", out.exists(), "size:", out.stat().st_size)
print("stray temporary files:", [p.name for p in out.parent.iterdir() if p.name.endswith(".tmp")])
```

:::example A pipeline that reruns only what changed
**Problem.** Build a tiny content-addressed pipeline engine and show that (1) a second run computes
nothing, (2) changing one temperature's parameter reruns only that branch, and (3) changing the code
version of the plotting step reruns only the plot.

**Plan.** Store each task's function, inputs, parameters and code version. Compute keys recursively;
keep a cache from key to result; log every real computation.

**Solution.**

```python run
import hashlib
import json

def H(*parts):
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:12]

class Pipeline:
    def __init__(self):
        self.tasks, self.cache, self.log = {}, {}, []

    def add(self, name, func, inputs=(), params=None, version="1"):
        self.tasks[name] = dict(func=func, inputs=list(inputs), params=params or {}, version=version)

    def key(self, name):
        t = self.tasks[name]
        params = json.dumps(t["params"], sort_keys=True, separators=(",", ":"))
        return H(name, t["version"], params, *(self.key(i) for i in t["inputs"]))

    def run(self, name):
        k = self.key(name)
        if k not in self.cache:
            t = self.tasks[name]
            args = [self.run(i) for i in t["inputs"]]
            self.cache[k] = t["func"](*args, **t["params"])
            self.log.append(name)
        return self.cache[k]

def simulate(T, steps):            # stands in for an expensive run
    return [T * 1e-3 * (i + 1) for i in range(steps)]

def fit(msd):                      # slope of msd against step number
    return (msd[-1] - msd[0]) / (len(msd) - 1)

def plot(*Ds, style="line"):
    return f"{style} plot of {len(Ds)} points"

p = Pipeline()
for T in (300, 350, 400):
    p.add(f"sim{T}", simulate, params={"T": T, "steps": 100})
    p.add(f"fit{T}", fit, inputs=[f"sim{T}"])
p.add("figure", plot, inputs=["fit300", "fit350", "fit400"], params={"style": "line"})

for label, change in [("first run", None),
                      ("second run, nothing changed", None),
                      ("steps changed for T=350", lambda: p.tasks["sim350"]["params"].update(steps=200)),
                      ("plot code version bumped", lambda: p.tasks["figure"].update(version="2"))]:
    if change:
        change()
    p.log.clear()
    result = p.run("figure")
    print(f"{label:30} computed: {p.log or 'nothing'}")
```

1. The first run computes all seven tasks.
2. The second run computes nothing: every key is in the cache.
3. Changing `steps` for $T = 350$ changes `sim350`'s key, hence `fit350`'s and `figure`'s; the other
   two branches are reused.
4. Bumping the plot's version reruns only the plot.

**Check.** The cache never holds a stale result, because a stale result would need the same key as
the new inputs, and the key covers everything the step depends on. The weak point is the version
string: if you edit a step's code and forget to bump it, the cache is wrong. Real tools hash the
code itself (the script file, or the function's source) to remove that weakness.
:::

## Provenance and data versioning

A workflow manager knows, for every file it made, which step, parameters, code and inputs made it. Keep
that knowledge. A **provenance graph** records it: in the vocabulary of the W3C PROV standard, **entities**
(files, datasets) are *generated by* **activities** (runs of steps), which *used* other entities and
were *associated with* **agents** (a person, a version of a program). AiiDA is built on exactly this
graph: every calculation, input and output is a node in a database, and any result can be traced back to
the raw inputs and codes that produced it.

With provenance stored, two questions become easy:

* **Lineage:** where did this number in Figure 3 come from? Walk the graph backwards from the result to
  its raw inputs.
* **Impact:** a raw data file turned out to be corrupt. Which results are affected? Walk the graph
  forwards from the bad file to every result that used it, directly or indirectly.

Large data does not belong in Git, but it still needs versions. Tools such as **DVC**, **git-annex** and
**DataLad** keep the data elsewhere (a shared file system, an object store) and commit to Git only a
small file listing each data file's **content hash**. A dataset's version is then the hash of that
listing. When the listing is itself hashed in a tree, directory by directory, it is a **Merkle tree**,
the structure Git uses for commits: change any one file and the root hash changes, and comparing two
trees finds the changed files quickly without reading unchanged ones.

```python run
import hashlib

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def manifest(files):
    """files: {path: bytes} -> {path: content hash}"""
    return {path: sha(data) for path, data in files.items()}

def dataset_version(man):
    lines = "".join(f"{h}  {path}\n" for path, h in sorted(man.items()))
    return sha(lines.encode())[:16]

v1 = {"raw/run01.dat": b"1 2 3\n", "raw/run02.dat": b"4 5 6\n", "meta/instrument.json": b'{"gain": 2}'}
v2 = dict(v1, **{"raw/run02.dat": b"4 5 7\n", "raw/run03.dat": b"8 9\n"})

m1, m2 = manifest(v1), manifest(v2)
print("version 1:", dataset_version(m1))
print("version 2:", dataset_version(m2))
print("modified:", sorted(p for p in m1.keys() & m2.keys() if m1[p] != m2[p]))
print("added   :", sorted(m2.keys() - m1.keys()))
print("same data, different order -> same version:",
      dataset_version(manifest(dict(reversed(list(v1.items()))))) == dataset_version(m1))
```

Put the dataset version into every provenance record (lesson 1), and a result says not only which code
made it but exactly which data.

## Running a workflow on a cluster

On a cluster (sci-301), each step becomes a batch job, and the workflow manager becomes a client of the
scheduler. There are three ways to arrange this.

**1. The scheduler's own tools.** For a simple sweep followed by an analysis, SLURM's **job arrays**
and **dependencies** are enough:

```bash
#!/bin/bash
# sweep.sh: one array task per (T, seed) pair, at most 50 running at once
#SBATCH --job-name=md-sweep
#SBATCH --array=0-399%50
#SBATCH --ntasks=1 --cpus-per-task=4 --mem=8G --time=02:00:00
#SBATCH --output=logs/sweep_%A_%a.out
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
python -m mdstudy.run --index "$SLURM_ARRAY_TASK_ID" --config config.yaml
```

```bash
jid=$(sbatch --parsable sweep.sh)                     # prints only the job id
sbatch --dependency=afterok:$jid analyse.sh           # starts only if ALL array tasks succeed
```

`afterok` waits for every task of the array and refuses to start if any failed, which is usually what
you want for the aggregate step; `afterany` starts regardless. The trouble starts with the second
level of the graph: per-temperature fits that each need only their own twenty seeds, retries of failed
tasks, partial reruns. Writing that logic by hand is how driver scripts grow into unmaintainable
workflow managers.

**2. A workflow manager that submits jobs.** Snakemake (with its SLURM executor), Nextflow and Parsl run
a lightweight controller process that submits each ready step as a job, watches the queue and submits
the next ones as their inputs appear. The resource requests live in the rules (`threads`,
`resources`), so each step asks for what it needs:

```bash
# Run the controller itself as a small, long job (or in a terminal multiplexer on a login
# node, if your site allows it); it submits the real work as separate jobs.
snakemake --executor slurm --jobs 100 --retries 2 \
          --default-resources slurm_partition=batch mem_mb=4000 runtime=60
```

```groovy
// nextflow.config
process {
    executor = 'slurm'
    queue = 'batch'
    errorStrategy = 'retry'
    maxRetries = 2
    withName: simulate { cpus = 4; memory = '8 GB'; time = '2h' }
}
```

**3. Many small tasks in few jobs.** Schedulers are built for hundreds or thousands of jobs, not
millions. Every job costs scheduling time and start-up time (loading modules and Python can take
tens of seconds), and many sites cap the number of jobs per user. When steps are short, **group** them:
one array task runs a chunk of steps in a loop (or with a pilot-job tool such as Parsl's or Dask's
workers, or a task farm). For $N$ steps of $t$ seconds each with a per-job overhead of $s$ seconds,
grouping $k$ steps per job gives

$$\text{efficiency} = \frac{k\,t}{k\,t + s}, \qquad \text{jobs} = \lceil N/k \rceil.$$

With $N = 100\,000$ steps of $t = 20$ s and $s = 30$ s, one step per job gives 40% efficiency and
100 000 jobs; $k = 500$ gives 99.7% and 200 jobs, each running for under three hours. Choose $k$ so jobs
last long enough to amortise overheads but short enough to fit the wall-time limit with a margin and to
lose little work when a node fails.

Whatever the arrangement, plan for failure. Nodes die, jobs hit their time limits, file systems stall.
Make each step **idempotent** and its outputs **atomic** (above), let the manager **retry** a failed step
a small number of times (perhaps with a larger time or memory request on the retry), **checkpoint** long
steps (sci-301), and keep each job's log next to its output.

:::example Recovering the 400-job sweep
**Problem.** The overnight sweep from the opening finished. Each run was supposed to write
`traj.h5` and a `record.json` containing `"status": "ok"` and the SHA-256 of the trajectory. Find the
runs that must be redone, and write the array specification to resubmit only those.

**Plan.** A run is valid only if its record exists, says `ok`, and the trajectory exists and matches the
recorded hash. Collect invalid indices and compress them into SLURM's range syntax.

**Solution.**

```python run
import hashlib
import json
import random

rng = random.Random(42)
files = {}                                          # stands in for the file system
for i in range(400):
    traj = f"trajectory of run {i}".encode() * 10
    fate = rng.random()
    if fate < 0.015:
        continue                                    # node failure: nothing written
    if fate < 0.03:
        files[f"run{i:03d}/traj.h5"] = traj[:37]    # killed at the time limit: truncated, no record
        continue
    if fate < 0.04:
        files[f"run{i:03d}/traj.h5"] = traj
        files[f"run{i:03d}/record.json"] = json.dumps({"status": "diverged"}).encode()
        continue
    files[f"run{i:03d}/traj.h5"] = traj
    files[f"run{i:03d}/record.json"] = json.dumps(
        {"status": "ok", "traj_sha256": hashlib.sha256(traj).hexdigest()}).encode()

def valid(i):
    rec, traj = files.get(f"run{i:03d}/record.json"), files.get(f"run{i:03d}/traj.h5")
    if rec is None or traj is None:
        return False
    rec = json.loads(rec)
    return rec.get("status") == "ok" and rec.get("traj_sha256") == hashlib.sha256(traj).hexdigest()

def array_spec(indices):
    out, idx = [], sorted(indices)
    start = prev = idx[0]
    for i in idx[1:] + [None]:
        if i is not None and i == prev + 1:
            prev = i
            continue
        out.append(f"{start}-{prev}" if prev > start else f"{start}")
        if i is not None:
            start = prev = i
    return ",".join(out)

bad = [i for i in range(400) if not valid(i)]
print(f"{400 - len(bad)} runs valid, {len(bad)} to redo")
print(f"sbatch --array={array_spec(bad)}%20 sweep.sh")
```

1. A missing record catches node failures and time-limit kills: the record is written last, after the
   trajectory is complete.
2. The hash check catches truncated or overwritten trajectories even when a record exists.
3. `"status"` catches runs that finished but failed scientifically (a diverged simulation). Whether to
   rerun those with the same seed is a scientific decision: a deterministic divergence will repeat.
4. The array specification resubmits only the invalid runs.

**Check.** About 4% of the runs are invalid, matching the failure rates simulated; the other 96% are
kept, which saves about 96% of the rerun cost. A workflow manager does this bookkeeping for you; this
is what it is doing.
:::

## Parameter sweeps without chaos

Sweeps are where research bookkeeping usually collapses, so give them a structure from the start:

1. **One directory per run, named by its parameters' hash.** `runs/3f9a21c4be07/` is ugly but
   unambiguous; put the parameters themselves in `runs/3f9a21c4be07/params.json`. Names like
   `T300_dt0.5_new2` break as soon as a third parameter matters.
2. **One table of runs.** A single file lists every run's index, parameters and directory. The array
   task index selects a row; nothing else is computed from the index.
3. **A record per run**, written last and atomically: status, output hashes, environment, wall time.
4. **An aggregator that refuses to aggregate incomplete data**, or at least reports which runs it
   skipped and why, rather than silently averaging whatever it found.
5. **Never edit outputs by hand.** If an outlier must be excluded, exclude it in code, with the reason
   in a comment and the list of exclusions in the provenance.

Following these, the question "which runs are done, valid and included in Figure 3?" is answered by a
script in seconds, for you, for a referee, or for the student who inherits the project.

:::warning Common mistakes
1. **A driver script with the order hard-coded.** Adding a step, skipping a finished one or rerunning a
   failed one each needs manual edits. Declare inputs and outputs and let a tool derive the order.
2. **Trusting timestamps.** Copies and restores change them; parameter and code changes do not. Use
   content hashes in cache keys, including the code and parameters.
3. **Writing outputs in place.** A killed job leaves a half-written file with the final name, which the
   next run trusts. Write to a temporary name and rename.
4. **Treating "the file exists" as "the step succeeded".** Write a record last, with a status and
   output hashes, and check it.
5. **One job per tiny task.** Tens of thousands of 20-second jobs overload the scheduler and waste time
   on start-up. Group tasks into longer jobs.
6. **Running heavy work on the login node.** The workflow controller is light; the steps are not.
   Submit them as jobs, and check your site's policy on long-running processes on login nodes.
:::

:::quiz Quick check
- q: "A Make-style tool decides what to rebuild from file timestamps. Which of these leads it to the wrong decision? Select all that apply."
  type: multi
  options: ["You change a parameter in the config that the step reads only through a command-line flag in the rule", "You copy the project to a new disk, which gives every file a new timestamp", "You edit an input data file", "You edit the analysis script, which is not listed as an input"]
  answer: [A, B, D]
  solution: |
    1. A: the flag lives in the rule, not in a file the tool watches, so stale results are kept.
    2. B: content is unchanged, but the new timestamps can trigger needless (or, if outputs end up newer, missing) rebuilds.
    3. C is the case timestamps handle correctly: the input is newer than the output, so the step reruns.
    4. D: the code changed but is not a declared input, so nothing reruns.
    5. So **A, B and D**. Content-hash cache keys covering code and parameters fix all three.
- q: "Why should a step write its output to a temporary file and then rename it?"
  options: ["Renaming compresses the file", "So that a job killed mid-write never leaves an incomplete file under the final name", "Because SLURM requires it", "To make the output read-only"]
  answer: B
  solution: |
    1. A rename within one file system is atomic: the final name refers either to the old state or to the complete new file.
    2. A killed job leaves only a temporary file, which the next run ignores, so it cannot mistake half a result for a finished one: **B**.
    3. A, C and D are not effects of renaming.
- q: "You have 60 000 tasks of 30 s each, and each batch job costs 30 s of start-up overhead. What is the smallest number of tasks per job that gives at least 99% efficiency?"
  options: ["1", "10", "99", "1000"]
  answer: C
  solution: |
    1. With $k$ tasks per job, efficiency is $kt/(kt + s) = 30k/(30k + 30) = k/(k + 1)$.
    2. $k/(k + 1) \ge 0.99$ gives $k \ge 99$, and $k = 99$ gives exactly $99/100$: **C**.
    3. A gives 50% and 60 000 jobs; B gives about 91%. D works too, but is not the smallest, and makes each job last over eight hours, so a single failure loses more work.
- q: "A raw data file is found to be corrupt. Which question does the provenance graph let you answer by walking *forwards* from it?"
  options: ["Which code version produced it", "Which results, directly or indirectly, were computed from it", "Who uploaded it", "How large it is"]
  answer: B
  solution: |
    1. Walking forwards follows *used* edges from the file to the activities that read it and the entities they generated, recursively.
    2. That gives every affected downstream result: the **impact** query, **B**.
    3. A is a backwards (lineage) question; C and D are attributes of the file, not graph walks.
:::

## Exercises

:::exercise [easy] An array specification
Write `array_spec(indices, limit=None)` that turns a collection of non-negative integers into SLURM's
compact form: sorted, duplicates removed, runs of consecutive numbers as `a-b`, separated by commas,
followed by `%limit` if `limit` is given. For example `{9, 0, 1, 2, 3, 7, 10, 11}` gives
`"0-3,7,9-11"`. Raise `ValueError` for an empty collection.

```python starter
def array_spec(indices, limit=None):
    # your code here
    pass
```

```python tests
assert array_spec({9, 0, 1, 2, 3, 7, 10, 11}) == "0-3,7,9-11"
assert array_spec([5]) == "5"
assert array_spec([4, 4, 5, 2]) == "2,4-5", "sort and remove duplicates"
assert array_spec(range(400), limit=50) == "0-399%50"
assert array_spec([1, 3, 5], limit=2) == "1,3,5%2"
try:
    array_spec([])
    assert False, "empty must raise"
except ValueError:
    pass
```

:::solution
```python
def array_spec(indices, limit=None):
    idx = sorted(set(indices))
    if not idx:
        raise ValueError("no indices")
    parts = []
    start = prev = idx[0]
    for i in idx[1:]:
        if i == prev + 1:
            prev = i
            continue
        parts.append(f"{start}-{prev}" if prev > start else str(start))
        start = prev = i
    parts.append(f"{start}-{prev}" if prev > start else str(start))
    spec = ",".join(parts)
    return f"{spec}%{limit}" if limit is not None else spec
```
Walk through the sorted indices keeping the start and end of the current run; when the run breaks,
emit it. The `%limit` throttles how many array tasks run at once, which is courteous on a shared
cluster and stops a broken job from burning through the whole sweep before you notice.
:::
:::

:::exercise [easy] A directory name for a run
Write `run_dir(params, prefix="runs")` returning `f"{prefix}/{h}"`, where `h` is the first 12 hex
characters of the SHA-256 of the canonical JSON of `params` (`sort_keys=True`,
`separators=(",", ":")`). Floats that are equal must give the same name whatever the key order.

```python starter
import hashlib
import json

def run_dir(params, prefix="runs"):
    # your code here
    pass
```

```python tests
import hashlib
a = run_dir({"T": 300, "dt": 0.5, "seed": 1})
b = run_dir({"seed": 1, "dt": 0.5, "T": 300})
assert a == b, "key order must not matter"
assert a == "runs/" + hashlib.sha256(b'{"T":300,"dt":0.5,"seed":1}').hexdigest()[:12]
assert run_dir({"T": 300, "dt": 0.5, "seed": 2}) != a, "different parameters, different directory"
assert run_dir({"T": 300}, prefix="scratch/sweep").startswith("scratch/sweep/")
assert len(a.split("/")[1]) == 12
```

:::solution
```python
import hashlib
import json

def run_dir(params, prefix="runs"):
    canon = json.dumps(params, sort_keys=True, separators=(",", ":"))
    return f"{prefix}/{hashlib.sha256(canon.encode()).hexdigest()[:12]}"
```
The name is a function of the parameters alone, so rerunning a sweep finds existing results in the
same places, two people cannot give one run two names, and adding a new parameter cannot collide with
old names. Twelve hex characters (48 bits) make an accidental collision vanishingly unlikely for any
realistic sweep. One caution: `0.5` and `0.50000000001` are different parameters, so generate
parameter values in code (for example with `round` or from a grid), never by typing them twice.
:::
:::

:::exercise [medium] Which steps are stale?
Each task is described by a dictionary with `"version"`, `"params"` (a dictionary) and `"inputs"` (names
of other tasks). Its key is the first 16 hex characters of the SHA-256 of the string
`name|version|canonical_params|key(input1)|key(input2)|...`, with inputs in the order listed and
`canonical_params = json.dumps(params, sort_keys=True, separators=(",", ":"))`. Write
`task_keys(tasks)` returning all keys, and `stale(tasks, old_keys)` returning the sorted names whose key
differs from `old_keys` or is missing from it.

```python starter
import hashlib
import json

def task_keys(tasks):
    # your code here
    pass

def stale(tasks, old_keys):
    # your code here
    pass
```

```python tests
import copy
tasks = {
    "sim300": {"version": "1", "params": {"T": 300}, "inputs": []},
    "sim350": {"version": "1", "params": {"T": 350}, "inputs": []},
    "fit300": {"version": "1", "params": {}, "inputs": ["sim300"]},
    "fit350": {"version": "1", "params": {}, "inputs": ["sim350"]},
    "figure": {"version": "1", "params": {"style": "line"}, "inputs": ["fit300", "fit350"]},
}
old = task_keys(tasks)
assert len(old) == 5 and all(len(k) == 16 for k in old.values())
assert stale(tasks, old) == []
t2 = copy.deepcopy(tasks); t2["sim350"]["params"]["T"] = 351
assert stale(t2, old) == ["figure", "fit350", "sim350"]
t3 = copy.deepcopy(tasks); t3["figure"]["version"] = "2"
assert stale(t3, old) == ["figure"]
t4 = copy.deepcopy(tasks); t4["fit300"]["params"] = {"method": "ols"}
assert stale(t4, old) == ["figure", "fit300"]
assert stale(tasks, {}) == sorted(tasks), "with no record, everything is stale"
manual = hashlib.sha256(('sim300|1|{"T":300}').encode()).hexdigest()[:16]
assert old["sim300"] == manual, "key format: name|version|params|input keys..."
```

:::hint
Compute keys with a recursive helper and a memo dictionary, so each key is computed once even when
many tasks share an input. Then `stale` is a comparison of two dictionaries.
:::

:::solution
```python
import hashlib
import json

def task_keys(tasks):
    memo = {}

    def key(name):
        if name not in memo:
            t = tasks[name]
            params = json.dumps(t["params"], sort_keys=True, separators=(",", ":"))
            parts = [name, t["version"], params] + [key(i) for i in t["inputs"]]
            memo[name] = hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]
        return memo[name]

    return {name: key(name) for name in tasks}

def stale(tasks, old_keys):
    new = task_keys(tasks)
    return sorted(n for n, k in new.items() if old_keys.get(n) != k)
```
Because a task's key includes its inputs' keys, a change propagates downstream automatically:
changing `sim350` changes `fit350` and `figure`, but not the `T = 300` branch. Without the memo, a wide
graph would recompute shared keys exponentially many times. Comparing keys rather than timestamps
means copying the project or touching files changes nothing, while changing code (through
`version`) or parameters always does.
:::
:::

:::exercise [medium] Compare two dataset versions
Write `manifest(files)` mapping each path in a `{path: bytes}` dictionary to its SHA-256 hex digest, and
`compare(old, new)` taking two manifests and returning `{"added": [...], "removed": [...],
"modified": [...], "renamed": [(old_path, new_path), ...]}`, all sorted. A **rename** is a removed path
and an added path with the same hash (pair each removed path with an added path of equal hash, taking
paths in sorted order); renamed files must not also appear as added or removed.

```python starter
import hashlib

def manifest(files):
    # your code here
    pass

def compare(old, new):
    # your code here
    pass
```

```python tests
v1 = manifest({"raw/a.dat": b"1 2 3", "raw/b.dat": b"4 5 6", "raw/c.dat": b"7 8", "meta.json": b"{}"})
v2 = manifest({"raw/a.dat": b"1 2 3", "raw/b.dat": b"4 5 0", "data/c.dat": b"7 8",
               "raw/d.dat": b"new", "meta.json": b"{}"})
d = compare(v1, v2)
assert d == {"added": ["raw/d.dat"], "removed": [], "modified": ["raw/b.dat"],
             "renamed": [("raw/c.dat", "data/c.dat")]}, d
assert compare(v1, v1) == {"added": [], "removed": [], "modified": [], "renamed": []}
d2 = compare(v1, manifest({"meta.json": b"{}"}))
assert d2["removed"] == ["raw/a.dat", "raw/b.dat", "raw/c.dat"] and d2["renamed"] == []
import hashlib
assert v1["meta.json"] == hashlib.sha256(b"{}").hexdigest()
```

:::hint
First find added and removed paths with set differences, and modified ones among the common paths.
Then build a dictionary from hash to the sorted list of added paths with that hash, and for each
removed path (in sorted order) pop a match if there is one.
:::

:::solution
```python
import hashlib

def manifest(files):
    return {path: hashlib.sha256(data).hexdigest() for path, data in files.items()}

def compare(old, new):
    added = sorted(new.keys() - old.keys())
    removed = sorted(old.keys() - new.keys())
    modified = sorted(p for p in old.keys() & new.keys() if old[p] != new[p])
    by_hash = {}
    for p in added:
        by_hash.setdefault(new[p], []).append(p)
    renamed = []
    for p in removed:
        candidates = by_hash.get(old[p])
        if candidates:
            renamed.append((p, candidates.pop(0)))
    moved_from = {a for a, _ in renamed}
    moved_to = {b for _, b in renamed}
    return {"added": [p for p in added if p not in moved_to],
            "removed": [p for p in removed if p not in moved_from],
            "modified": modified,
            "renamed": sorted(renamed)}
```
Content hashes make renames detectable for free: the bytes did not change, so neither did the hash.
This matters for provenance, because a reorganised data folder should not invalidate every result
computed from it, while a single changed byte in `raw/b.dat` must invalidate everything downstream
of that file. Data-versioning tools compare dataset versions in exactly this way.
:::
:::

:::exercise [hard] Run a workflow with retries
Write `run_workflow(deps, attempt, max_retries=2)`. `deps` maps each task to the list of tasks it
depends on. `attempt(task, n)` runs the task's `n`-th try (`n` = 1, 2, ...) and returns `True` on success.
Process tasks in a topological order that takes ready tasks alphabetically. A task is tried up to
`1 + max_retries` times; if every try fails, it is `"failed"`. A task is not tried at all, and is
`"skipped"`, if any of its dependencies failed or was skipped. Return `(status, tries)`: dictionaries
from task to `"done"`, `"failed"` or `"skipped"`, and from task to the number of tries made (0 for
skipped). Raise `ValueError` on a cycle.

```python starter
import heapq

def run_workflow(deps, attempt, max_retries=2):
    # your code here
    pass
```

```python tests
deps = {"sim_a": [], "sim_b": [], "fit_a": ["sim_a"], "fit_b": ["sim_b"],
        "figure": ["fit_a", "fit_b"], "table": ["fit_a"]}
calls = []
def flaky(task, n):
    calls.append((task, n))
    if task == "sim_b":
        return n >= 3               # succeeds on its third try
    return True
status, tries = run_workflow(deps, flaky)
assert all(s == "done" for s in status.values()), status
assert tries["sim_b"] == 3 and tries["figure"] == 1
assert calls[0] == ("sim_a", 1), "ready tasks are taken alphabetically"
assert [t for t, _ in calls].index("fit_a") < [t for t, _ in calls].index("figure")

def broken(task, n):
    return task != "sim_b"
status, tries = run_workflow(deps, broken, max_retries=1)
assert status == {"sim_a": "done", "sim_b": "failed", "fit_a": "done", "fit_b": "skipped",
                  "figure": "skipped", "table": "done"}, status
assert tries["sim_b"] == 2 and tries["fit_b"] == 0 and tries["figure"] == 0
try:
    run_workflow({"a": ["b"], "b": ["a"]}, flaky)
    assert False, "a cycle must raise ValueError"
except ValueError:
    pass
```

:::hint
Use Kahn's algorithm with a heap of ready tasks. When you pop a task, first look at its dependencies'
statuses: if any is not `"done"`, mark it skipped without calling `attempt`. Either way, release its
dependents afterwards, so skipping propagates down the graph. Count processed tasks to detect cycles.
:::

:::solution
```python
import heapq

def run_workflow(deps, attempt, max_retries=2):
    dependents = {t: [] for t in deps}
    waiting = {t: len(ds) for t, ds in deps.items()}
    for t, ds in deps.items():
        for d in ds:
            dependents[d].append(t)
    ready = [t for t, n in waiting.items() if n == 0]
    heapq.heapify(ready)
    status, tries = {}, {}
    while ready:
        task = heapq.heappop(ready)
        if any(status[d] != "done" for d in deps[task]):
            status[task], tries[task] = "skipped", 0
        else:
            status[task] = "failed"
            tries[task] = 0
            for n in range(1, max_retries + 2):
                tries[task] = n
                if attempt(task, n):
                    status[task] = "done"
                    break
        for nxt in dependents[task]:
            waiting[nxt] -= 1
            if waiting[nxt] == 0:
                heapq.heappush(ready, nxt)
    if len(status) != len(deps):
        raise ValueError("dependency cycle")
    return status, tries
```
Skipped tasks still release their dependents, which is how a single permanent failure marks its whole
downstream subgraph as skipped while independent branches (`table` above) carry on. Retrying makes
transient failures (a node crash, a file-system hiccup) disappear, but it is only safe because steps
are idempotent; a step that appended to a shared file would corrupt it on every retry. Real managers
run every ready task at once instead of one at a time, and can raise the time or memory request on
each retry.
:::
:::

:::exercise [hard] Lineage and impact
Provenance records map each generated entity to `{"activity": name, "inputs": [entities]}`. Entities
that never appear as keys are **raw** inputs. Write `lineage(records, entity)` returning the sorted list
of raw inputs that `entity` was ultimately computed from (a raw entity's lineage is itself), and
`impact(records, bad)` returning the sorted list of **final results** (generated entities that no record
uses as an input) that depend, directly or indirectly, on any entity in the set `bad`.

```python starter
def lineage(records, entity):
    # your code here
    pass

def impact(records, bad):
    # your code here
    pass
```

```python tests
records = {
    "traj_300_0.h5": {"activity": "simulate", "inputs": ["config.yaml", "ff.xml"]},
    "traj_300_1.h5": {"activity": "simulate", "inputs": ["config.yaml", "ff.xml"]},
    "traj_350_0.h5": {"activity": "simulate", "inputs": ["config.yaml", "ff_v2.xml"]},
    "D_300.json": {"activity": "fit", "inputs": ["traj_300_0.h5", "traj_300_1.h5"]},
    "D_350.json": {"activity": "fit", "inputs": ["traj_350_0.h5"]},
    "fig3.pdf": {"activity": "plot", "inputs": ["D_300.json", "D_350.json"]},
    "table1.csv": {"activity": "tabulate", "inputs": ["D_300.json"]},
    "rdf_350.npy": {"activity": "rdf", "inputs": ["traj_350_0.h5"]},
}
assert lineage(records, "D_350.json") == ["config.yaml", "ff_v2.xml"]
assert lineage(records, "fig3.pdf") == ["config.yaml", "ff.xml", "ff_v2.xml"]
assert lineage(records, "ff.xml") == ["ff.xml"], "a raw input's lineage is itself"
assert impact(records, {"ff_v2.xml"}) == ["fig3.pdf", "rdf_350.npy"]
assert impact(records, {"traj_300_1.h5"}) == ["fig3.pdf", "table1.csv"]
assert impact(records, {"config.yaml"}) == ["fig3.pdf", "rdf_350.npy", "table1.csv"]
assert impact(records, {"fig3.pdf"}) == ["fig3.pdf"], "a bad final result affects itself"
assert impact(records, set()) == []
```

:::hint
For lineage, search backwards through `inputs`, collecting entities that have no record. For impact,
first build the reverse map from each entity to the entities generated from it, search forwards from
the bad set, and keep what you reach that is a final result.
:::

:::solution
```python
def lineage(records, entity):
    raw, seen, stack = set(), set(), [entity]
    while stack:
        e = stack.pop()
        if e in seen:
            continue
        seen.add(e)
        if e in records:
            stack.extend(records[e]["inputs"])
        else:
            raw.add(e)
    return sorted(raw)

def impact(records, bad):
    used_by = {}
    for out, rec in records.items():
        for i in rec["inputs"]:
            used_by.setdefault(i, []).append(out)
    final = {e for e in records if e not in used_by}
    reached, stack = set(), list(bad)
    while stack:
        e = stack.pop()
        if e in reached:
            continue
        reached.add(e)
        stack.extend(used_by.get(e, []))
    return sorted(reached & final)
```
Lineage walks the provenance graph backwards along *used* edges; impact walks it forwards along the
reversed edges. The `seen` and `reached` sets keep shared ancestors from being visited twice, which
matters in real graphs where thousands of results share a few inputs. With these two queries, "which
force field produced Figure 3?" and "which figures must we redo now that `ff_v2.xml` is known to be
wrong?" take milliseconds instead of an afternoon of archaeology in old folders.
:::
:::

:::summary
- A study is a **DAG** of steps with declared inputs and outputs; a **workflow manager** (Make,
  Snakemake, Nextflow, Parsl, AiiDA and others) derives the order and runs only what a target needs.
- Decide what is up to date with **content-hash cache keys** covering code version, parameters and
  inputs, not timestamps; changes then propagate exactly downstream.
- Make outputs **atomic** (write to a temporary name, then rename) and steps **idempotent**, so a
  killed or retried step can never leave or read half a result.
- Keep a **provenance graph** of entities, activities and agents: walk it backwards for **lineage** and
  forwards for **impact**. Version large data by hashing it (DVC, git-annex, DataLad; Merkle trees).
- On clusters, use job **arrays** and **dependencies** for simple cases, a workflow manager's scheduler
  executor for real graphs, and **group** short tasks into longer jobs; plan for failure with records,
  retries and checkpoints.
- Run sweeps with one hash-named directory and one record per run, a single table of runs, and an
  aggregator that refuses or reports incomplete data.
:::
