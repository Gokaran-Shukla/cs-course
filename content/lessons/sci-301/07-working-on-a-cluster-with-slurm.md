---
title: "Working on a cluster with SLURM"
minutes: 100
objectives:
  - "Describe the parts of an HPC cluster (login and compute nodes, partitions, file systems, modules) and the rules for using each"
  - "Write SLURM job scripts for serial, OpenMP, MPI, hybrid, GPU and array jobs, and launch tasks with correct binding"
  - "Explain how the scheduler orders and backfills jobs, and simulate it to see why accurate time limits shorten your wait"
  - "Choose a checkpoint interval with Young's formula and make a job survive failures and time limits"
  - "Model the cost of I/O on a parallel file system and choose a strategy that avoids metadata storms"
---

You have a simulation that needs three days on 256 cores, and access to a cluster with a thousand
nodes. You log in, start it on the machine you logged in to, and an hour later receive an email
from the administrators: you have been running on the shared login node, slowing down everyone
else, and your process has been killed. You submit it properly, ask for 72 hours, and it waits in
the queue for two days, while smaller jobs submitted after yours start straight away. When it
finally runs, a node fails after 50 hours and the whole run is lost, because nothing was saved.
And the output, one small text file per process per step, has made the file system slow for the
whole machine. Every one of these is a beginner's mistake with a simple fix. This lesson is about
the working practices that let the methods of this module produce results: how to ask a cluster
for resources, how its scheduler decides, how to survive failures, and how to read and write data
at scale.

## The anatomy of a cluster

An HPC **cluster** is a set of **compute nodes**, each a server with one or two multi-core CPUs and
perhaps several GPUs, joined by a fast network (lesson 5), plus a few other kinds of machine:

* **Login nodes** are where you arrive (by SSH). They are shared by everyone, for editing,
  compiling, small tests and submitting jobs. Never run real computations there.
* A **scheduler**, or **workload manager**, owns the compute nodes and gives them to jobs.
  **SLURM** (the Simple Linux Utility for Resource Management, open source) runs a large share of
  the world's supercomputers; PBS Pro, LSF and HTCondor do the same job with different commands, and
  the ideas carry over. Nodes are grouped into **partitions** (queues) with different limits:
  short or long jobs, CPU or GPU nodes, large-memory nodes, a debug partition for quick tests.
* **Shared file systems** are mounted on every node. Typically a small, backed-up **home**
  directory for code and scripts; a large, fast, *not* backed-up **scratch** space for job data,
  often purged after some weeks; and **project** space for shared data. Many nodes also have a
  fast node-local disk, empty at the start of each job.
* **Software** is provided through **environment modules** (`module avail`, `module load gcc/13
  openmpi/5`), so that several versions of compilers and libraries coexist. Containers
  (Apptainer, formerly Singularity) package a whole software stack in one file.

You pay for compute time in **core-hours** (or node-hours, GPU-hours): 256 cores for 72 hours is
18,432 core-hours, whether or not your program used the cores well. Allocations are finite, which
is one more reason for the previous six lessons.

## Job scripts

A **job script** is a shell script whose first comment lines, starting with `#SBATCH`, tell the
scheduler what the job needs. You submit it with `sbatch`; the job waits in the queue until its
resources are free, then the script runs on the first node of its allocation. Here is the
anatomy of a hybrid MPI + OpenMP job, the most general CPU case:

```bash
#!/bin/bash
#SBATCH --job-name=heat3d
#SBATCH --partition=compute           # which queue
#SBATCH --nodes=4                     # whole nodes
#SBATCH --ntasks-per-node=8           # MPI ranks per node (e.g. one per NUMA domain)
#SBATCH --cpus-per-task=16            # cores per rank, for its OpenMP threads
#SBATCH --mem=200G                    # memory per node
#SBATCH --time=12:00:00               # wall-clock limit (hh:mm:ss); the job is killed after it
#SBATCH --output=heat3d_%j.out        # %j = job number
#SBATCH --error=heat3d_%j.err

module purge
module load gcc/13 openmpi/5          # the same modules you compiled with

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export OMP_PLACES=cores               # one thread per core ...
export OMP_PROC_BIND=close            # ... next to its rank's other threads

cd "$SLURM_SUBMIT_DIR"
srun --cpu-bind=cores ./heat3d input.cfg      # 32 ranks x 16 threads on 4 x 128 cores
```

The resource options describe a job in terms of **tasks** (processes, usually MPI ranks) and
**CPUs per task** (cores for each task's threads):

| Option | Meaning |
|---|---|
| `--nodes=N` | number of nodes |
| `--ntasks=n`, `--ntasks-per-node=k` | number of tasks in total, or per node |
| `--cpus-per-task=c` | cores reserved for each task (its threads) |
| `--mem=M`, `--mem-per-cpu=M` | memory per node, or per core |
| `--time=D-hh:mm:ss` | wall-clock limit |
| `--gpus-per-node=g`, `--gpus-per-task=g` | GPUs (sometimes `--gres=gpu:g`) |
| `--array=0-99%10` | an array of 100 jobs, at most 10 running at once |
| `--dependency=afterok:12345` | start only after job 12345 finishes successfully |
| `--exclusive` | no other job may share the nodes |

Inside the job, **`srun`** launches the tasks across the allocation (it replaces `mpirun` on most
SLURM systems, and knows the layout already) and **binds** each task to its cores, which matters
as much as anything in lesson 2: an unbound process can be moved by the operating system away from
its cache and its memory. SLURM puts information in environment variables: `SLURM_JOB_ID`,
`SLURM_NTASKS`, `SLURM_CPUS_PER_TASK`, `SLURM_ARRAY_TASK_ID`, `SLURM_SUBMIT_DIR` and others.

The other common shapes, in short:

```bash
# Pure OpenMP on one node: one task, many cores
#SBATCH --nodes=1 --ntasks=1 --cpus-per-task=64 --time=02:00:00
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
./solver

# Pure MPI on 2 nodes: one task per core
#SBATCH --nodes=2 --ntasks-per-node=128 --cpus-per-task=1 --time=04:00:00
srun ./solver

# One MPI rank per GPU on a 4-GPU node (lesson 6)
#SBATCH --nodes=2 --ntasks-per-node=4 --gpus-per-task=1 --cpus-per-task=16 --time=06:00:00
srun --gpu-bind=closest ./gpu_solver

# A parameter sweep: 200 independent runs as one job array
#SBATCH --array=0-199%20 --ntasks=1 --cpus-per-task=4 --time=00:30:00
python3 sweep.py --index "$SLURM_ARRAY_TASK_ID"
```

A day at the terminal uses a handful of commands. A session might look like this (job numbers,
names and nodes will differ):

```text
$ sbatch heat3d.sh
Submitted batch job 4815162
$ squeue --me
  JOBID PARTITION     NAME     USER ST       TIME  NODES NODELIST(REASON)
4815162   compute   heat3d   ada     PD       0:00      4 (Priority)
$ squeue --me
  JOBID PARTITION     NAME     USER ST       TIME  NODES NODELIST(REASON)
4815162   compute   heat3d   ada      R      12:41      4 cn[101-104]
$ sacct -j 4815162 --format=JobID,Elapsed,State,MaxRSS,TotalCPU
$ scancel 4815162                    # cancel it
$ sinfo -p compute                   # what the partition's nodes are doing
$ salloc --nodes=1 --time=00:30:00   # an interactive allocation for debugging
```

`ST` is the state: `PD` pending (the reason in brackets: `Priority`, `Resources`,
`Dependency`...), `R` running, `CG` completing. After a job, `sacct` (and, where installed, `seff`)
reports the elapsed time, the peak memory per task (`MaxRSS`) and the CPU time actually used:
divide by elapsed time times cores to get the job's **CPU efficiency**, and fix the job (or its
request) if it is low.

## How the scheduler decides: priority and backfill

The scheduler keeps the pending jobs in **priority** order. The priority usually combines how long
a job has waited (age), the user's or project's **fair share** (groups that used little of their
allocation recently go first), the job size, and the partition or quality of service. Then it
starts jobs in that order while resources allow.

Strict priority order wastes the machine. Suppose a 64-node job is next in line, and only 40 nodes
are free: it must wait until 24 more nodes are freed, and in the meantime 40 nodes stand idle.
**Backfill** scheduling fills such holes: the scheduler computes when the top job will be able to
start, the **shadow time**, from the *time limits* of the running jobs, reserves the nodes for it
then, and lets lower-priority jobs start now if they will finish before the shadow time, or if
they use only nodes the top job will not need. This is **EASY backfill**, named after the
scheduler where it was introduced in the mid-1990s; SLURM's backfill plugin generalises it to reservations for many jobs.
The consequence for you is direct: **a job with a short, accurate time limit fits into holes and
starts sooner.** Asking for the partition's maximum "to be safe" puts you at the back.

:::example Backfill in action
**Problem.** A 10-node cluster receives six jobs. Compare the start times under strict
first-come-first-served (FCFS) order and under EASY backfill, and then with every user asking for
24 hours "to be safe".

**Plan.** Write an event-driven simulator: at each submission or completion, start jobs in order
while they fit; if the first waiting job does not fit, compute its shadow time from the running
jobs' *limits*, and backfill later jobs that fit now and either end (by their limit) before the
shadow time or use only spare nodes.

**Solution.**

```python run
def schedule(jobs, total, backfill=True):
    pending = sorted(jobs, key=lambda j: (j["submit"], j["id"]))
    queue, running, start = [], [], {}      # running: (actual end, limit end, nodes)
    t = 0
    while pending or queue:
        while pending and pending[0]["submit"] <= t:
            queue.append(pending.pop(0))
        running = [r for r in running if r[0] > t]
        free = total - sum(r[2] for r in running)
        while queue and queue[0]["nodes"] <= free:              # in priority order
            j = queue.pop(0)
            start[j["id"]] = t
            running.append((t + j["runtime"], t + j["limit"], j["nodes"]))
            free -= j["nodes"]
        if queue and backfill:
            head = queue[0]
            avail, shadow = free, None
            for end, n in sorted((r[1], r[2]) for r in running):  # ends by the LIMITS
                avail += n
                if avail >= head["nodes"]:
                    shadow = end
                    break
            extra = avail - head["nodes"]                         # nodes the head will not need
            for j in list(queue[1:]):
                if j["nodes"] > free:
                    continue
                ends_in_time = t + j["limit"] <= shadow
                if ends_in_time or j["nodes"] <= extra:
                    queue.remove(j)
                    start[j["id"]] = t
                    running.append((t + j["runtime"], t + j["limit"], j["nodes"]))
                    free -= j["nodes"]
                    if not ends_in_time:
                        extra -= j["nodes"]
        nxt = ([pending[0]["submit"]] if pending else []) + [r[0] for r in running]
        if not nxt:
            break
        t = min(nxt)
    return start

def job(name, submit, nodes, limit, runtime):
    return dict(id=name, submit=submit, nodes=nodes, limit=limit, runtime=runtime)

jobs = [job("A", 0, 6, 10, 8), job("B", 1, 8, 4, 4), job("C", 2, 2, 3, 3),
        job("D", 3, 4, 12, 12), job("E", 4, 3, 2, 1), job("F", 5, 1, 20, 20)]

def report(label, jobs, start):
    wait = sum(start[j["id"]] - j["submit"] for j in jobs)
    done = max(start[j["id"]] + j["runtime"] for j in jobs)
    order = "  ".join(f"{j['id']}@{start[j['id']]:g}" for j in sorted(jobs, key=lambda j: start[j["id"]]))
    print(f"{label:22} starts: {order}   total wait {wait:g} h, all done at {done:g} h")

report("FCFS", jobs, schedule(jobs, 10, backfill=False))
report("EASY backfill", jobs, schedule(jobs, 10))
lazy = [dict(j, limit=24) for j in jobs]
report("backfill, 24 h limits", lazy, schedule(lazy, 10))
```

1. Under FCFS, job B (8 nodes) cannot start while A holds 6 nodes, and everything behind it
   waits too: C, E and F, which need only 1 to 3 nodes, sit idle until hour 8 or 12.
2. With backfill, B's shadow time is hour 10 (A's *limit*). C (3 hours) and E (2 hours) end before
   that, so they start in the gaps; F runs for 20 hours but needs 1 node, and at hour 10 there
   will be 2 spare nodes beyond B's 8, so it starts too. Total waiting drops from 37 to 17 hours.
3. When everyone asks for 24 hours, the scheduler can no longer prove that E ends before the
   shadow time, so E waits until hour 12. Only F, which uses spare nodes, still benefits.

**Check.** No backfilled job delays B: it starts at hour 8 in all three runs (A finished early,
after 8 of its 10 hours). That is the guarantee EASY backfill gives the job at the head of the
queue, and it holds only because every job is killed at its limit.
:::

## Surviving failures and time limits: checkpointing

A large job will meet failures. If one node fails on average once every 5 years (about 44,000
hours), a job on 1,000 nodes sees a failure on average every 44 hours: the **mean time between
failures** (**MTBF**) of the job is the node MTBF divided by the number of nodes. Time limits are a
second, certain kind of interruption: no partition lets a job run for ever. The defence against
both is **checkpoint/restart**: periodically write the state of the simulation (the fields, the
particle positions, the step number, the random-number generator state) to disk, so that a new job
can continue from the last checkpoint instead of from the start.

How often? Checkpointing costs $C$ seconds each time; a failure loses, on average, half an
interval of work plus a restart time $R$. With an interval $\tau$ between checkpoints and a job
MTBF $M$, the fraction of time wasted is approximately

$$ \text{waste}(\tau) \approx \frac{C}{\tau} + \frac{\tau}{2M}, $$

which is smallest at **Young's interval** (John Young, 1974):

$$ \tau_{\text{opt}} = \sqrt{2 C M}. $$

John Daly (2006) refined it for the case where $C$ is not small compared with $M$; the simple
formula is usually good enough, because the waste curve is flat near its minimum.

:::example Choosing a checkpoint interval
**Problem.** A week-long run (168 hours of computing) has a job MTBF of 24 hours; writing a
checkpoint takes 15 minutes and restarting takes 15 minutes. What interval should it use, and how
much does the choice matter?

**Plan.** Compute Young's interval, then simulate the job many times with exponentially distributed
failures for several intervals and compare the average wall-clock times.

**Solution.**

```python run
import math
import numpy as np

def run_job(work, tau, C, R, mtbf, rng):
    """Wall-clock time to finish `work` hours, checkpointing every `tau` hours of work."""
    t, done = 0.0, 0.0
    while done < work - 1e-12:
        seg = min(tau, work - done)
        need = seg + C                         # compute the segment, then write the checkpoint
        while True:
            fail = rng.exponential(mtbf)       # time until the next failure
            if fail >= need:
                t += need
                break
            t += fail + R                      # lose the partial segment, restart from the checkpoint
        done += seg
    return t

work, C, R, M = 168.0, 0.25, 0.25, 24.0
young = math.sqrt(2 * C * M)
print(f"Young's interval: {young:.2f} hours")
rng = np.random.default_rng(0)
for tau in [0.5, 1, 2, young, 8, 16, 168]:
    times = [run_job(work, tau, C, R, M, rng) for _ in range(200)]
    mean = np.mean(times)
    approx = C / tau + tau / (2 * M)
    print(f"interval {tau:6.2f} h: mean wall time {mean:6.1f} h, waste {mean / work - 1:6.1%}"
          f"  (simple formula {approx:6.1%})")
```

1. Young's interval is $\sqrt{2 \times 0.25 \times 24} \approx 3.5$ hours.
2. The simulation's waste is lowest near 3.5 to 4 hours, about 17%, and rises slowly on either
   side: checkpointing every 2 or every 8 hours costs only a few percent more.
3. Checkpointing every half hour wastes over 50% on writing checkpoints; never checkpointing (an
   interval of 168 hours) almost never finishes a week of work between failures: the job runs many
   times longer than the work it contains.

**Check.** The simple formula is a few percent too optimistic, because it ignores the restart cost
and failures during checkpoints, but its minimum is in the same place. It breaks down completely
for long intervals, where several failures within one interval become likely and the approximation
"at most one failure per interval" fails. Exercise 4 gives the exact expression for exponential failures.
:::

In practice, three habits make checkpointing reliable:

* **Write atomically.** Write to a temporary file, then rename it over the old checkpoint; a rename
  on the same file system is atomic, so a crash mid-write never destroys the last good checkpoint.
  Keep the previous one too.
* **Checkpoint before the time limit.** Ask SLURM to send a signal shortly before the limit, and
  catch it: `#SBATCH --signal=B:USR1@600` sends `SIGUSR1` to the batch script 10 minutes before
  the end; a `trap` in the script, or a signal handler in the program, writes a final checkpoint
  and resubmits.
* **Make restarts automatic.** The program starts from the newest checkpoint if one exists, so the
  same script works for the first run and every continuation, and a chain of jobs with
  `--dependency=afterany:<job>` can carry a long simulation through many time limits.

```python
# checkpoint.py: atomic save and automatic restart
import os
import numpy as np

CKPT = "state.npz"

def save(step, u, rng):
    tmp = CKPT + ".tmp.npz"
    np.savez(tmp, step=step, u=u, rng=np.array(rng.bit_generator.state, dtype=object))
    os.replace(tmp, CKPT)                    # atomic: either the old or the new file, never half

def load_or_init(shape, seed):
    if os.path.exists(CKPT):
        d = np.load(CKPT, allow_pickle=True)
        rng = np.random.default_rng()
        rng.bit_generator.state = d["rng"].item()
        return int(d["step"]), d["u"], rng
    return 0, np.zeros(shape), np.random.default_rng(seed)
```

## I/O on a parallel file system

The shared scratch file system of a cluster is a **parallel file system** (Lustre, IBM Storage
Scale, BeeGFS, and others). Its design explains its behaviour:

* File *contents* are split into **stripes** spread across many **storage targets** (disks or
  servers), so one large file can be read or written by many nodes at once at an aggregate
  bandwidth of tens to thousands of GB/s.
* File *names*, sizes and permissions live on a few **metadata servers**. Every `open`, `create`,
  `stat` and `ls` is a metadata operation, and the metadata servers handle perhaps tens of
  thousands of them per second **for the whole machine**.

So parallel file systems are fast for few large files and slow for many small ones. A job whose
10,000 ranks each create a file every step issues a **metadata storm** that slows every user of the
machine. A simple cost model of writing $F$ files totalling $S$ bytes is

$$ T_{\text{write}} \approx F\, t_{\text{meta}} + \frac{S}{\min(B_{\text{clients}}, B_{\text{fs}})}, $$

with $t_{\text{meta}}$ the effective time per metadata operation (milliseconds under load, because
it is shared), $B_{\text{clients}}$ the bandwidth all writing nodes can push, and $B_{\text{fs}}$
the bandwidth of the storage targets the files are striped over.

```python run
def write_time(files, stripes, nodes, total_bytes, t_meta=1e-3, B_node=10e9,
               B_target=2e9, targets=64):
    clients = nodes * B_node                       # what the writing nodes can push
    fs = min(stripes, targets) * B_target          # the storage targets the data is spread over
    return files * t_meta + total_bytes / min(clients, fs)

nodes, ranks, per_rank = 64, 8192, 100e6           # 64 nodes x 128 ranks x 100 MB = 819 GB
S = ranks * per_rank
cases = {                                          # (files created, stripes used)
    "file per rank":             (ranks, ranks),
    "one shared file, 1 stripe": (1, 1),
    "one shared file, striped":  (1, 64),
    "one file per node":         (nodes, nodes),
}
for name, (files, stripes) in cases.items():
    print(f"{name:27}: {write_time(files, stripes, nodes, S):7.1f} s")
```

The file-per-rank checkpoint spends 8 seconds just creating its files, and does so at every
checkpoint, slowing the metadata servers for everyone; a shared file on a single stripe is bandwidth-starved; the good
strategies write a few large files striped across many targets, usually by **aggregating** data
from many ranks onto a few writers. You rarely code that yourself. **MPI-IO** collective writes
(`MPI_File_write_all`), and the libraries built on it, **parallel HDF5**, **NetCDF-4** and
**ADIOS2**, aggregate and stripe for you and produce self-describing files that analysis tools can
read. Striping is set per directory or file (`lfs setstripe -c 64 dir/` on Lustre); ask your
centre's documentation for its defaults.

Other I/O habits: read input once on one rank and broadcast it, rather than having 10,000 ranks
open the same file; keep small files in archives (tar, zip, HDF5) rather than directories of
millions of entries; use the node-local disk for temporary files; avoid `ls -l` and `find` in huge
directories while jobs run; and never write job output to your home directory.

:::warning Common mistakes
1. **Computing on the login node.** It is shared by everyone. Use `sbatch`, or `salloc`/`srun` for
   interactive work.
2. **Asking for the maximum time and memory "to be safe".** Over-long limits defeat backfill and
   delay your own jobs; over-large memory requests can leave cores idle. Measure with `sacct` or
   `seff` and ask for what you use plus a margin.
3. **Mismatched threads and cores.** Not setting `OMP_NUM_THREADS` from `SLURM_CPUS_PER_TASK`, or
   asking for `--cpus-per-task=1` for a threaded program, makes threads fight over one core.
4. **Not binding.** Without `--cpu-bind` (or the defaults of your site) processes migrate, losing
   their caches and NUMA locality. Check placement once with a small test that prints each rank's
   cores.
5. **No checkpoints, or non-atomic ones.** A failure or time limit then destroys the whole run, or
   leaves a corrupted checkpoint. Write to a temporary file and rename.
6. **Many small files.** File-per-rank-per-step output overloads the metadata servers. Aggregate,
   or use HDF5, NetCDF or ADIOS2.
7. **Scaling up without testing small.** Run the full workflow on a debug partition with a tiny
   input first: a typo in the script found after two days in the queue costs two days.
:::

:::quiz Quick check
- q: "A hybrid job uses `--nodes=2 --ntasks-per-node=4 --cpus-per-task=32`. How many MPI ranks and how many cores does it have in total?"
  options: ["8 ranks, 256 cores", "4 ranks, 128 cores", "8 ranks, 64 cores", "2 ranks, 256 cores"]
  answer: A
  solution: |
    1. Ranks = nodes x tasks per node = $2 \times 4 = 8$.
    2. Cores = ranks x CPUs per task = $8 \times 32 = 256$.
    3. B counts one node only; C forgets the 32 cores per task; D confuses nodes with ranks.
- q: "Why does a job with an accurate, short time limit often start earlier than an identical job that asks for the partition maximum?"
  options: ["The scheduler gives short jobs a higher priority by definition", "Backfill can start it in a gap only if its limit shows it will end before the reserved start of a higher-priority job", "Short jobs run on faster nodes", "SLURM kills long jobs first"]
  answer: B
  solution: |
    1. Backfill uses each job's *limit* to decide whether it fits in the gap before the shadow time.
    2. A short limit fits more gaps, so the job starts in them; the scheduler cannot know that a job asking for 72 hours will really take 3.
    3. Some sites do favour small jobs in their priority formula, but A is not the general reason; C and D are false.
- q: "Checkpoints cost 6 minutes and the job MTBF is 30 hours. What is Young's checkpoint interval?"
  options: ["About 2.4 hours", "About 6 hours", "About 0.6 hours", "About 15 hours"]
  answer: A
  solution: |
    1. Young's interval is $\tau = \sqrt{2 C M}$, with $C = 0.1$ h (6 minutes) and $M = 30$ h.
    2. $2 \times 0.1 \times 30 = 6$, and $\sqrt 6 \approx 2.45$ hours.
    3. 6 hours forgets the square root; 15 hours is $M/2$, which ignores the checkpoint cost; 0.6 hours is far too often: the waste $C/\tau$ alone would be about 17%.
- q: "Which I/O practices reduce load on a parallel file system's metadata servers? Select all that apply."
  type: multi
  options: ["Writing one HDF5 file per checkpoint with MPI-IO instead of one file per rank", "Having rank 0 read the input file and broadcast it", "Running `ls -l` every minute in the output directory to monitor progress", "Packing many small result files into one archive"]
  answer: [A, B, D]
  solution: |
    1. A replaces thousands of file creations by one.
    2. B replaces thousands of opens of the same file by one.
    3. C does the opposite: `ls -l` stats every file in the directory, repeatedly.
    4. D turns millions of tiny files into one.
:::

## Exercises

:::exercise [easy] What a job costs
Write `core_hours(nodes, cores_per_node, hours, exclusive=True, cores_used=None)`: with
`exclusive=True` the job is charged for whole nodes; otherwise for `cores_used` cores only. Then
write `cpu_efficiency(total_cpu_hours, elapsed_hours, cores)` returning the fraction of the
reserved core time actually used.

```python starter
def core_hours(nodes, cores_per_node, hours, exclusive=True, cores_used=None):
    # your code here
    pass

def cpu_efficiency(total_cpu_hours, elapsed_hours, cores):
    # your code here
    pass
```

```python tests
assert core_hours(2, 128, 72) == 18432
assert core_hours(1, 128, 10, exclusive=False, cores_used=16) == 160
assert core_hours(4, 64, 0.5) == 128
assert abs(cpu_efficiency(150, 2, 128) - 150 / 256) < 1e-12
assert cpu_efficiency(0, 1, 8) == 0
```

:::solution
```python
def core_hours(nodes, cores_per_node, hours, exclusive=True, cores_used=None):
    cores = nodes * cores_per_node if exclusive else cores_used
    return cores * hours

def cpu_efficiency(total_cpu_hours, elapsed_hours, cores):
    return total_cpu_hours / (elapsed_hours * cores)
```
A job that held 128 cores for 2 hours but used only 150 CPU-hours ran at 59% efficiency: either it
waited (for I/O, for communication) or it reserved more cores than it had threads. `sacct` reports
the job's `TotalCPU` and `Elapsed`, from which this number follows. Checking it after every new kind
of job is the cheapest optimisation there is.
:::
:::

:::exercise [easy] Generate a job script header
Write `sbatch_header(spec)` that turns a dict into `#SBATCH` lines in this fixed order, including
only the keys present: `job-name`, `partition`, `nodes`, `ntasks-per-node`, `cpus-per-task`, `mem`,
`gpus-per-task`, `time`, `array`. The first line is `#!/bin/bash`. A `time` value given as a number
of minutes (an `int`) must be formatted as `hh:mm:00`; a string is used as it is.

```python starter
def sbatch_header(spec):
    # your code here
    pass
```

```python tests
h = sbatch_header({"nodes": 2, "time": 90, "job-name": "heat"})
assert h == "#!/bin/bash\n#SBATCH --job-name=heat\n#SBATCH --nodes=2\n#SBATCH --time=01:30:00"
h = sbatch_header({"array": "0-99%10", "cpus-per-task": 4, "time": "00:30:00"})
assert h.splitlines() == ["#!/bin/bash", "#SBATCH --cpus-per-task=4", "#SBATCH --time=00:30:00", "#SBATCH --array=0-99%10"]
assert sbatch_header({"time": 2 * 24 * 60 + 5}).endswith("--time=48:05:00")
assert sbatch_header({}) == "#!/bin/bash"
```

:::solution
```python
ORDER = ["job-name", "partition", "nodes", "ntasks-per-node", "cpus-per-task", "mem",
         "gpus-per-task", "time", "array"]

def sbatch_header(spec):
    lines = ["#!/bin/bash"]
    for key in ORDER:
        if key not in spec:
            continue
        value = spec[key]
        if key == "time" and isinstance(value, int):
            value = f"{value // 60:02d}:{value % 60:02d}:00"
        lines.append(f"#SBATCH --{key}={value}")
    return "\n".join(lines)
```
Generating job scripts from a specification is how workflow tools (and careful researchers) avoid
copy-and-paste errors across hundreds of runs. Note that `hh:mm:ss` may exceed 24 hours
(`48:05:00`); SLURM also accepts the form `2-00:05:00` (days-hours:minutes:seconds).
:::
:::

:::exercise [medium] Lay out a hybrid job
A node has `cores` cores in `domains` NUMA domains of equal size. Write `layout(nodes, cores,
domains, ranks_per_domain)` returning a dict with `ntasks` (total ranks), `ntasks_per_node`,
`cpus_per_task` and `omp_num_threads`, filling every core with exactly one thread. Raise
`ValueError` if the cores of a domain cannot be divided evenly among its ranks, or if `cores` is not
divisible by `domains`.

```python starter
def layout(nodes, cores, domains, ranks_per_domain):
    # your code here
    pass
```

```python tests
assert layout(4, 128, 8, 1) == {"ntasks": 32, "ntasks_per_node": 8, "cpus_per_task": 16, "omp_num_threads": 16}
assert layout(1, 64, 2, 4) == {"ntasks": 8, "ntasks_per_node": 8, "cpus_per_task": 8, "omp_num_threads": 8}
assert layout(2, 128, 8, 16)["cpus_per_task"] == 1, "flat MPI: one rank per core"
for bad in [(1, 128, 8, 3), (1, 100, 8, 1)]:
    try:
        layout(*bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"{bad} should be rejected")
```

:::solution
```python
def layout(nodes, cores, domains, ranks_per_domain):
    if cores % domains:
        raise ValueError("cores must divide evenly into NUMA domains")
    per_domain = cores // domains
    if per_domain % ranks_per_domain:
        raise ValueError("ranks must divide the cores of a domain evenly")
    threads = per_domain // ranks_per_domain
    per_node = domains * ranks_per_domain
    return {"ntasks": nodes * per_node, "ntasks_per_node": per_node,
            "cpus_per_task": threads, "omp_num_threads": threads}
```
Keeping each rank and its threads inside one NUMA domain gives every thread local memory (lesson
2) while reducing the number of ranks (lesson 5). With 8 domains of 16 cores, one rank per domain
gives 8 ranks of 16 threads per node; the job script then sets `--ntasks-per-node=8
--cpus-per-task=16` and `OMP_NUM_THREADS=16`. Uneven splits leave some threads sharing cores or
some cores idle, which is why the function refuses them.
:::
:::

:::exercise [medium] The checkpoint interval, exactly
For failures that arrive at random (exponentially distributed with mean `M`), the expected
wall-clock time of a job of `work` hours, checkpointing every `tau` hours of work at cost `C` and
restarting at cost `R` after each failure, is

$$ E[T] = \frac{\text{work}}{\tau}\,(M + R)\left(e^{(\tau + C)/M} - 1\right). $$

Write `job_mtbf(node_mtbf_hours, nodes)`, `young(C, M)`, `expected_time(work, tau, C, R, M)` and
`best_interval(work, C, R, M)`, which returns the `tau` minimising `expected_time` over a grid of
values from 0.01 to 100 hours in steps of 0.01.

```python starter
import math

def job_mtbf(node_mtbf_hours, nodes):
    # your code here
    pass

def young(C, M):
    # your code here
    pass

def expected_time(work, tau, C, R, M):
    # your code here
    pass

def best_interval(work, C, R, M):
    # your code here
    pass
```

```python tests
import math
assert abs(job_mtbf(43800, 1000) - 43.8) < 1e-9
assert abs(young(0.25, 24) - math.sqrt(12)) < 1e-12
assert abs(expected_time(168, 3.0, 0.25, 0.25, 24) - 56 * 24.25 * (math.exp(3.25 / 24) - 1)) < 1e-9
assert expected_time(168, 4, 0.0, 0.0, 1e9) > 167.99 and expected_time(168, 4, 0.0, 0.0, 1e9) < 168.01, "no failures, free checkpoints: just the work"
b = best_interval(168, 0.25, 0.25, 24)
assert abs(b - young(0.25, 24)) < 0.5, f"Young's formula should be close: {b} vs {young(0.25, 24):.2f}"
assert best_interval(168, 0.25, 0.25, 2) < best_interval(168, 0.25, 0.25, 24), "more failures: checkpoint more often"
```

:::hint
The node failures add up: a job on `n` nodes fails `n` times as often, so its MTBF is the node
MTBF divided by `n`. For `best_interval`, loop over `k = 1 .. 10000`, `tau = k / 100`, and keep the
smallest expected time; `min(range(...), key=...)` is a compact way.
:::

:::solution
```python
import math

def job_mtbf(node_mtbf_hours, nodes):
    return node_mtbf_hours / nodes

def young(C, M):
    return math.sqrt(2 * C * M)

def expected_time(work, tau, C, R, M):
    return work / tau * (M + R) * (math.exp((tau + C) / M) - 1)

def best_interval(work, C, R, M):
    k = min(range(1, 10001), key=lambda k: expected_time(work, k / 100, C, R, M))
    return k / 100
```
For a segment of length `tau + C` the expected time to get through it without a failure, when each
failure costs `R` extra, is $(M + R)(e^{(\tau + C)/M} - 1)$, a classic result for exponential
failures; multiplying by the number of segments gives the formula. Expanding the exponential to
second order recovers the waste $C/\tau + \tau/(2M)$ and hence Young's $\sqrt{2CM}$, which is why
the two optima agree when $C \ll M$. The exact optimum (here about 3.3 hours) is a little shorter
than Young's 3.5, the direction of Daly's correction.
:::
:::

:::exercise [hard] An EASY backfill simulator
Write `schedule(jobs, total, backfill=True)` as described in the lesson's worked example, from
scratch: `jobs` is a list of dicts with `id`, `submit`, `nodes`, `limit` and `runtime` (`runtime <=
limit`, `nodes <= total`), and the function returns a dict `id -> start time`. Rules: jobs have
priority in order of `submit` time (ties by `id`); at every submission or completion, start
waiting jobs in priority order while the first one fits; then, if backfill is on and a job is still
waiting at the head, compute its shadow time from the running jobs' limit-based end times, and
start any later waiting job that fits now and either ends (by its limit) no later than the shadow
time or uses no more nodes than the spare nodes at the shadow time (which it then uses up).

```python starter
def schedule(jobs, total, backfill=True):
    # your code here
    pass
```

```python tests
def job(name, submit, nodes, limit, runtime):
    return dict(id=name, submit=submit, nodes=nodes, limit=limit, runtime=runtime)

jobs = [job("A", 0, 6, 10, 8), job("B", 1, 8, 4, 4), job("C", 2, 2, 3, 3),
        job("D", 3, 4, 12, 12), job("E", 4, 3, 2, 1), job("F", 5, 1, 20, 20)]
assert schedule(jobs, 10, backfill=False) == {"A": 0, "B": 8, "C": 8, "D": 12, "E": 12, "F": 12}
assert schedule(jobs, 10) == {"A": 0, "C": 2, "E": 5, "F": 5, "B": 8, "D": 12}
lazy = [dict(j, limit=24) for j in jobs]
s = schedule(lazy, 10)
assert s["E"] == 12 and s["F"] == 5 and s["B"] == 8
one = [job("X", 0, 4, 5, 5), job("Y", 0, 4, 5, 5), job("Z", 1, 4, 5, 5)]
assert schedule(one, 8) == {"X": 0, "Y": 0, "Z": 5}
big = [job("P", 0, 5, 10, 10), job("Q", 0, 10, 2, 2), job("R", 0, 5, 30, 30)]
assert schedule(big, 10) == {"P": 0, "Q": 10, "R": 12}, "R would delay Q's reservation, so it must wait"
```

:::hint
Keep three collections: `pending` (not yet submitted, sorted), `queue` (submitted, waiting, in
priority order) and `running` as tuples `(actual_end, limit_end, nodes)`. Loop: admit jobs
submitted by time `t`, drop finished jobs, start jobs from the head while they fit, then backfill.
For the shadow time, sort running jobs by `limit_end` and add up their nodes to the free count until
the head job fits; the spare nodes are what is left over then. Advance `t` to the next submission or
the next *actual* end.
:::

:::solution
```python
def schedule(jobs, total, backfill=True):
    pending = sorted(jobs, key=lambda j: (j["submit"], j["id"]))
    queue, running, start = [], [], {}
    t = 0
    while pending or queue:
        while pending and pending[0]["submit"] <= t:
            queue.append(pending.pop(0))
        running = [r for r in running if r[0] > t]
        free = total - sum(r[2] for r in running)
        while queue and queue[0]["nodes"] <= free:
            j = queue.pop(0)
            start[j["id"]] = t
            running.append((t + j["runtime"], t + j["limit"], j["nodes"]))
            free -= j["nodes"]
        if queue and backfill:
            head = queue[0]
            avail, shadow = free, None
            for end, n in sorted((r[1], r[2]) for r in running):
                avail += n
                if avail >= head["nodes"]:
                    shadow = end
                    break
            extra = avail - head["nodes"]
            for j in list(queue[1:]):
                if j["nodes"] > free:
                    continue
                ends_in_time = t + j["limit"] <= shadow
                if ends_in_time or j["nodes"] <= extra:
                    queue.remove(j)
                    start[j["id"]] = t
                    running.append((t + j["runtime"], t + j["limit"], j["nodes"]))
                    free -= j["nodes"]
                    if not ends_in_time:
                        extra -= j["nodes"]
        nxt = ([pending[0]["submit"]] if pending else []) + [r[0] for r in running]
        if not nxt:
            break
        t = min(nxt)
    return start
```
The last test shows the reservation at work: Q (all 10 nodes) is reserved to start at hour 10, when
P's limit expires. R fits in the 5 free nodes at hour 0, but its 30-hour limit runs past the shadow
time and there are no spare nodes at hour 10 (Q needs them all), so backfilling it would delay Q.
EASY backfill refuses, and R starts after Q. Real schedulers add priorities that change over time,
reservations for several jobs, and many partitions, but this loop is the core of the idea.
:::
:::

:::exercise [hard] Choose an output strategy
`ranks` processes each produce `per_rank` bytes per output step. Using the model of the lesson,
`T = files * t_meta + total_bytes / min(clients, fs)` where `clients = nodes * B_node` (with
`nodes = ceil(writers / ranks_per_node)`) and `fs = min(files_or_stripes, targets) * B_target`,
write `strategy_times(ranks, per_rank, ranks_per_node, t_meta, B_node, B_target, targets,
aggregators)` returning a dict with the times of:

* `"file_per_rank"`: `ranks` files, `ranks` writers;
* `"aggregated"`: data first gathered to `aggregators` writers (one file each), which costs
  `per_rank * ranks / (B_node * nodes_all)` extra for the gather, where `nodes_all = ceil(ranks /
  ranks_per_node)`; then `aggregators` files and `aggregators` writers;
* `"shared_striped"`: one file striped over all `targets` (so `files = 1` for metadata, but
  `targets` stripes for bandwidth), written by all ranks.

Also write `best(...)` (same arguments) returning the name of the fastest.

```python starter
import math

def strategy_times(ranks, per_rank, ranks_per_node, t_meta, B_node, B_target, targets, aggregators):
    # your code here
    pass

def best(*args):
    # your code here
    pass
```

```python tests
args = (8192, 100e6, 128, 1e-3, 10e9, 2e9, 64, 64)
t = strategy_times(*args)
S = 8192 * 100e6
assert abs(t["file_per_rank"] - (8192 * 1e-3 + S / min(64 * 10e9, 64 * 2e9))) < 1e-9
assert abs(t["shared_striped"] - (1e-3 + S / min(64 * 10e9, 64 * 2e9))) < 1e-9
gather = S / (10e9 * 64)
assert abs(t["aggregated"] - (gather + 64 * 1e-3 + S / min(1 * 10e9, 64 * 2e9))) < 1e-9
assert best(*args) == "shared_striped"
small = (8192, 1e3, 128, 1e-3, 10e9, 2e9, 64, 64)     # tiny outputs: metadata dominates
assert best(*small) in ("shared_striped", "aggregated")
assert strategy_times(*small)["file_per_rank"] > 8.0
```

:::hint
Write a helper `write(files, stripes, writers)` computing `files * t_meta + S / min(nodes *
B_node, min(stripes, targets) * B_target)`. File-per-rank: `write(ranks, ranks, ranks)`. Shared:
`write(1, targets, ranks)`. Aggregated: `gather + write(aggregators, aggregators, aggregators)`;
note that 64 aggregators on one node of 128 ranks share one node's bandwidth.
:::

:::solution
```python
import math

def strategy_times(ranks, per_rank, ranks_per_node, t_meta, B_node, B_target, targets, aggregators):
    S = ranks * per_rank

    def write(files, stripes, writers):
        nodes = math.ceil(writers / ranks_per_node)
        return files * t_meta + S / min(nodes * B_node, min(stripes, targets) * B_target)

    nodes_all = math.ceil(ranks / ranks_per_node)
    gather = S / (B_node * nodes_all)
    return {
        "file_per_rank": write(ranks, ranks, ranks),
        "aggregated": gather + write(aggregators, aggregators, aggregators),
        "shared_striped": write(1, targets, ranks),
    }

def best(*args):
    t = strategy_times(*args)
    return min(t, key=t.get)
```
With 100 MB per rank, file-per-rank pays 8 seconds of metadata per output step, a cost shared by
every user of the file system, while a striped shared file uses all 64 targets with a single create.
The aggregated version is limited here by placing its 64 writers on one node: spreading aggregators
over nodes (one per node is the usual default of MPI-IO's "collective buffering") would fix that,
which is exactly the tuning that parallel HDF5 and ADIOS2 do for you. For tiny outputs the bandwidth
term vanishes and the number of files is all that matters.
:::
:::

:::summary
- A cluster has shared **login nodes** (no computing), **compute nodes** owned by the **scheduler**, **partitions** with limits, **home**, **scratch** and project file systems, and **modules** for software. Compute time is paid in core-hours.
- A **job script** states its resources with `#SBATCH` lines: nodes, tasks, CPUs per task, memory, GPUs, time, arrays and dependencies. Launch tasks with `srun`, bind them to cores, and set `OMP_NUM_THREADS` from `SLURM_CPUS_PER_TASK`.
- Monitor with `squeue`, `sacct`, `seff`, `sinfo`; check CPU efficiency and peak memory after each new kind of job.
- Schedulers order jobs by **priority** (age, fair share, size) and **backfill** gaps using the jobs' **time limits**: accurate, short limits start sooner.
- Big jobs meet failures (job MTBF = node MTBF / nodes) and always meet time limits: **checkpoint** at about Young's interval $\sqrt{2CM}$, atomically, before the limit (`--signal`), with automatic restart.
- Parallel file systems are fast for **few large, striped files** and slow for many small ones, because metadata is centralised. Aggregate output with MPI-IO, parallel HDF5, NetCDF or ADIOS2.
- Test small on a debug partition first, then scale up, and be a good citizen of a shared machine.
:::
