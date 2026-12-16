---
title: "CPU scheduling"
minutes: 80
objectives:
  - "Measure a schedule by turnaround time and response time"
  - "Simulate FIFO, SJF, STCF and round robin, and explain when each wins"
  - "Explain how a multi-level feedback queue learns which jobs are interactive"
  - "Explain proportional-share scheduling: lottery, stride and Linux's fair scheduler"
---

Start a long video export on your laptop, then type in a text editor. Each key you press
appears instantly, even though the exporter would happily use every cycle the processor
has. Somewhere in the kernel a piece of code decided, hundreds of times a second, that
the editor should run *now* and the exporter could wait a millisecond. How does it decide,
when it has no idea in advance which program is the editor and which is the exporter,
how long each will run, or what you will do next? This lesson builds that piece of code,
the **scheduler**, from the simplest possible policy up to the ideas inside Linux.

## The problem and how to measure an answer

Lesson 1 gave the kernel a **mechanism**: the timer interrupt and the context switch let it
take the CPU from one process and give it to another. Lesson 2 gave it a list of **ready**
processes. The **scheduling policy** answers the remaining question: *which* ready process
runs next, and for how long?

In scheduling, each process (or thread) that wants the CPU is called a **job**, and the
stretch of computing it wants before it blocks or ends is its **burst**. To compare
policies we need numbers. Two matter most:

* **Turnaround time**: the time from a job's arrival until it completes.
  $$T_\text{turnaround} = T_\text{completion} - T_\text{arrival}$$
  This is what a batch user cares about: "when is my result ready?"
* **Response time**: the time from arrival until the job first gets the CPU.
  $$T_\text{response} = T_\text{first run} - T_\text{arrival}$$
  This is what an interactive user cares about: "did my key press do anything yet?"

A third, **waiting time**, is the time a job spends ready but not running: turnaround
minus burst. We usually report the **average** over all jobs.

To start simply, assume (we will drop each assumption in turn): every job's burst length
is known; jobs only compute and never do I/O; and once started a job could run to the end.
Here is a small simulator we will use throughout the lesson. Time moves in steps of 1 ms;
at each step the policy picks a job and it runs for that step.

```python run
def schedule(jobs, policy, q=1):
    """jobs: {name: (arrival, burst)}. Returns first-run times, finish times and a trace."""
    rem = {n: b for n, (a, b) in jobs.items()}
    order = sorted(jobs, key=lambda n: (jobs[n][0], n))
    ready, running, used, t = [], None, 0, 0
    first, finish, trace = {}, {}, []
    while len(finish) < len(jobs):
        ready += [n for n in order if jobs[n][0] == t]          # arrivals join the queue
        if running is not None and (policy == "STCF" or (policy == "RR" and used == q)):
            ready.append(running)                               # preempt
            running = None
        if running is None and ready:
            if policy in ("FIFO", "RR"):
                running = ready.pop(0)                          # first in line
            else:                                               # SJF, STCF: least work left
                running = min(ready, key=lambda n: (rem[n], jobs[n][0], n))
                ready.remove(running)
            used = 0
        if running is None:                                     # nothing to run: idle
            trace.append(".")
            t += 1
            continue
        first.setdefault(running, t)
        trace.append(running)
        rem[running] -= 1
        used += 1
        t += 1
        if rem[running] == 0:
            finish[running] = t
            running = None
    return first, finish, "".join(trace)

def report(jobs, policy, q=1):
    first, finish, trace = schedule(jobs, policy, q)
    ta = sum(finish[n] - jobs[n][0] for n in jobs) / len(jobs)
    rs = sum(first[n] - jobs[n][0] for n in jobs) / len(jobs)
    short = trace if len(trace) <= 40 else trace[:40] + "..."
    print(f"{policy:4}  turnaround {ta:6.1f}  response {rs:5.1f}  {short}")

jobs = {"A": (0, 100), "B": (0, 10), "C": (0, 10)}   # A is long; B and C are short
for p in ["FIFO", "SJF"]:
    report(jobs, p)
```

The trace shows which job ran in each millisecond. The same three jobs give an average
turnaround of 110 ms under one policy and 50 ms under the other. Let's see why.

## FIFO and the convoy effect

The simplest policy is **first in, first out** (**FIFO**, also called first come, first
served): run jobs in the order they arrived, each to completion. It is easy to implement
and fair in a queue-at-the-bank way. When all jobs are the same length it is fine. But
put one long job at the front and every short job behind it waits for the whole of it.
This is the **convoy effect**, named after a line of cars stuck behind a slow lorry, and
you have met it in every supermarket: one trolley piled high ahead of three people holding
a single item each.

:::example FIFO versus shortest job first, by hand
**Problem.** Jobs A (100 ms), B (10 ms) and C (10 ms) all arrive at time 0, A just ahead
of the others. Find the average turnaround time under FIFO, and under running the
shortest job first.

**Plan.** With all arrivals at 0, each job's turnaround equals its completion time. Lay
the jobs end to end in the order the policy runs them.

**Solution.**

1. FIFO runs A, B, C. A completes at 100, B at 110, C at 120.
   Average turnaround $= (100 + 110 + 120)/3 = 110$ ms.
2. Shortest first runs B, C, A. B completes at 10, C at 20, A at 120.
   Average $= (10 + 20 + 120)/3 = 50$ ms.

**Check.** The simulator above printed 110.0 and 50.0. Notice that the long job's own
turnaround barely changed (100 to 120) while the short jobs' fell from 110 and 120 to 10
and 20. Running short jobs first moves a little delay onto the long job and removes a
lot of delay from everyone else.
:::

## Shortest job first, and preemption

The policy that runs the shortest job first is called **shortest job first** (**SJF**).
When all jobs arrive together, SJF is **optimal** for average turnaround: no other order
gives a lower average. The argument is an exchange: if a longer job $L$ runs immediately
before a shorter job $S$, swapping them makes $S$ finish $L$ earlier and $L$ finish only
$S$ later, and $S < L$, so the total falls. Keep swapping until no such pair remains and you
have sorted by length, which is SJF.

Now drop the assumption that all jobs arrive together. Suppose A (100 ms) arrives at 0
and B and C (10 ms each) arrive at 10. Plain SJF is **non-preemptive**: once A starts, it
runs to completion, so B and C are stuck behind it again. The fix uses the timer interrupt
from lesson 1. A **preemptive** scheduler may stop the running job and switch to another.
**Shortest time-to-completion first** (**STCF**, also called shortest remaining time
first) does this: whenever a job arrives, run whichever job has the **least remaining
work**, even if that means pausing the current one.

```python run
def schedule(jobs, policy, q=1):
    rem = {n: b for n, (a, b) in jobs.items()}
    order = sorted(jobs, key=lambda n: (jobs[n][0], n))
    ready, running, used, t = [], None, 0, 0
    first, finish, trace = {}, {}, []
    while len(finish) < len(jobs):
        ready += [n for n in order if jobs[n][0] == t]
        if running is not None and (policy == "STCF" or (policy == "RR" and used == q)):
            ready.append(running)
            running = None
        if running is None and ready:
            if policy in ("FIFO", "RR"):
                running = ready.pop(0)
            else:
                running = min(ready, key=lambda n: (rem[n], jobs[n][0], n))
                ready.remove(running)
            used = 0
        if running is None:
            trace.append("."); t += 1; continue
        first.setdefault(running, t)
        trace.append(running); rem[running] -= 1; used += 1; t += 1
        if rem[running] == 0:
            finish[running] = t; running = None
    return first, finish, "".join(trace)

jobs = {"A": (0, 100), "B": (10, 10), "C": (10, 10)}   # B and C arrive late
for p in ["SJF", "STCF"]:
    first, finish, trace = schedule(jobs, p)
    ta = {n: finish[n] - jobs[n][0] for n in jobs}
    print(p, "turnaround per job:", ta, " average:", round(sum(ta.values()) / 3, 1))
    print("    ", trace[:35], "...")
```

:::example STCF with late arrivals
**Problem.** For the jobs just simulated (A: arrives 0, 100 ms; B and C: arrive 10,
10 ms each), compute the average turnaround under non-preemptive SJF and under STCF.

**Plan.** Draw the timeline for each policy, read off completion times, subtract arrivals.

**Solution.**

1. SJF: at time 0 only A is ready, so A runs 0 to 100. Then B (100 to 110), then C
   (110 to 120). Turnarounds: A $100 - 0 = 100$, B $110 - 10 = 100$, C $120 - 10 = 110$.
   Average $310/3 \approx 103.3$ ms.
2. STCF: A runs 0 to 10. At 10, B and C arrive with 10 ms of work each; A has 90 left,
   so A is preempted. B runs 10 to 20, C 20 to 30, then A 30 to 120.
   Turnarounds: A 120, B 10, C 20. Average $150/3 = 50$ ms.

**Check.** The simulator prints the same numbers. STCF is optimal for average turnaround
even when jobs arrive at different times (the same exchange argument, applied at every
moment). Its weakness is the next topic: response time, and the fact that it needs to know
the future.
:::

## Round robin: good response, at a price

STCF is great for batch jobs, but imagine typing into an editor while three 10-second
jobs are ahead of it. Under SJF or STCF your key press waits for a job to finish. For an
interactive user, **response time** matters more than turnaround.

**Round robin** (**RR**) runs each ready job for a fixed **time slice** (or **quantum**),
then moves it to the back of the queue and runs the next. With a 1 ms slice and three jobs
A, B, C of 5 ms each arriving at 0, the CPU runs A B C A B C ... and every job starts
within 2 ms. Compare SJF, which runs AAAAA BBBBB CCCCC: C waits 10 ms for its first turn.

```python run
def rr_trace(bursts, q):
    """Round robin for jobs that all arrive at time 0. Returns the trace and finish times."""
    queue = list(bursts)                 # names in arrival order
    rem = dict(bursts)
    t, trace, first, finish = 0, "", {}, {}
    while queue:
        n = queue.pop(0)
        first.setdefault(n, t)
        run = min(q, rem[n])
        trace += n * run
        t += run
        rem[n] -= run
        if rem[n] == 0:
            finish[n] = t
        else:
            queue.append(n)             # back of the line
    return trace, first, finish

bursts = {"A": 5, "B": 5, "C": 5}
for q in [1, 2, 5]:
    trace, first, finish = rr_trace(bursts, q)
    print(f"q={q}: {trace}  avg response {sum(first.values())/3:.1f}"
          f"  avg turnaround {sum(finish.values())/3:.1f}")
```

Read the output carefully. With $q = 1$ the average response is 1 ms but the average
turnaround is 14 ms; with $q = 5$, RR becomes FIFO and the numbers swap to 5 and 10. RR
stretches every job out as long as possible, so it is among the *worst* policies for
turnaround. This is a real trade-off, not a bug: any policy that is fair in the short
term (sharing the CPU evenly over small intervals) must delay the completion of jobs.

Why not make the slice tiny, say 1 µs? Because each switch has a cost. Saving and
restoring registers takes little time, but the new job also finds the CPU caches and the
**TLB** (lesson 6) full of the old job's data and runs slowly until they warm up. If a
switch costs 1 ms of lost work and the slice is 10 ms, then $1/11 \approx 9\%$ of the
machine is wasted; with a 100 ms slice it is about 1%. The slice is chosen long enough to
**amortise** the switch cost (spread it over enough useful work that it hardly matters) and
short enough to feel instant to a human, which in practice means a few milliseconds to a
few tens of milliseconds.

Jobs also do I/O. When a job starts a disk read it **blocks**, and the scheduler runs
something else; when the read completes, the job becomes ready again. A good scheduler
**overlaps** I/O with computation: while job A waits 10 ms for the disk, job B uses the
CPU. Treat each CPU burst between I/Os as its own small job and STCF naturally favours
interactive programs, whose bursts are short.

## The multi-level feedback queue

All of this leaves a hard problem. STCF needs to know how long each job will run, and
the operating system never knows. How can a scheduler get STCF-like turnaround for short
jobs *and* RR-like response for interactive ones without knowing the future? The answer
used, in some form, by BSD Unix, Solaris, Windows and macOS is the **multi-level feedback
queue** (**MLFQ**), first described by Fernando Corbató in 1962, work that contributed to
his Turing Award. The idea: **learn from the past to predict the future**. A job that has
used a lot of CPU will probably use more; a job that keeps giving up the CPU quickly is
probably interactive.

An MLFQ has several queues, each with a different **priority**. Five rules define it:

1. If priority(A) > priority(B), A runs and B doesn't.
2. If priority(A) = priority(B), A and B run in round robin.
3. A new job enters at the highest priority.
4. Once a job uses up its **time allotment** at a level (however many times it gave up the
   CPU in between), its priority drops by one level.
5. After some period $S$, move every job to the top queue (the **priority boost**).

```text
 high  Q2  ── B ── C        short slices: new and interactive jobs live here
       Q1  ──                (each level often has a longer slice than the one above)
 low   Q0  ── A ─────────── long CPU-bound jobs sink to the bottom
```

Rules 1 to 3 make every new job look short at first. If it really is short, it finishes
at high priority, like SJF. If it is long, rule 4 pushes it down level by level, where it
runs only when nothing more interactive needs the CPU. An editor that runs for 1 ms after
each key press never uses its allotment, so it stays near the top and gets excellent
response time.

Rules 4 and 5 close two holes in a naive version. Without the "however many times it gave
up the CPU" clause, a clever program could **game the scheduler**: run for 99% of its
slice, then do a pointless tiny I/O to keep its high priority, and so monopolise the
machine. Counting the total allotment closes that. Without the boost, a steady stream of
interactive jobs could keep long jobs from running at all, which is called **starvation**;
and a job that changes behaviour (a long computation that becomes interactive) would be
stuck at the bottom forever.

```python run
def mlfq(jobs, quanta=(1, 2, 4), boost=None):
    """jobs: {name: (arrival, burst)}. Level 0 is the top. A job's allotment at a level
    is one quantum of that level. Returns the trace and finish times."""
    rem = {n: b for n, (a, b) in jobs.items()}
    level, queues = {}, [[] for _ in quanta]
    t, trace, finish, running, used = 0, [], {}, None, 0
    while len(finish) < len(jobs):
        for n in sorted(jobs):
            if jobs[n][0] == t:                       # rule 3: new jobs at the top
                level[n] = 0
                queues[0].append(n)
        if boost and t > 0 and t % boost == 0:        # rule 5: everyone back to the top
            everyone = [n for qu in queues for n in qu] + ([running] if running else [])
            queues = [everyone] + [[] for _ in quanta[1:]]
            for n in everyone:
                level[n] = 0
            running = None
        if running is not None:
            top = min([i for i, qu in enumerate(queues) if qu], default=99)
            if used == quanta[level[running]]:        # rule 4: allotment used, demote
                level[running] = min(level[running] + 1, len(quanta) - 1)
                queues[level[running]].append(running)
                running = None
            elif top < level[running]:                # rule 1: higher priority arrived
                queues[level[running]].insert(0, running)
                running = None
        if running is None:
            for qu in queues:                         # rules 1 and 2
                if qu:
                    running, used = qu.pop(0), 0
                    break
        if running is None:
            trace.append("."); t += 1; continue
        trace.append(running); rem[running] -= 1; used += 1; t += 1
        if rem[running] == 0:
            finish[running] = t; running = None
    return "".join(trace), finish

trace, finish = mlfq({"A": (0, 20), "B": (8, 3)})
print("long A, short B arrives at 8:", trace)
print("B's turnaround:", finish["B"] - 8, "ms (its burst is 3 ms)")
```

The trace shows A sinking through the levels; when B arrives at time 8 it enters at the
top, preempts A, and finishes 3 ms later, exactly as if the scheduler had known B was
short. Real MLFQs need many tuning knobs (how many queues, the slice per queue, the boost
period $S$), and choosing them well is part craft; Solaris shipped a table of about 60
levels that administrators could edit.

## Proportional share: lottery, stride and Linux

A different goal is **fairness by share**: if you pay for 25% of a server, you should get
25% of its CPU, whatever your jobs do. **Proportional-share** schedulers aim for that.

**Lottery scheduling** (Waldspurger and Weihl, 1994) gives each job some **tickets**.
At each slice the scheduler draws a random winning ticket, and its holder runs. A job with
25 of 100 tickets wins about 25% of draws. It is beautifully simple and needs almost no
state, but over short periods luck can be unfair.

**Stride scheduling**, from the same authors, removes the randomness. Each job has a
**stride** inversely proportional to its tickets, say $\text{stride} = 10000 / \text{tickets}$,
and a counter called its **pass**, starting at 0. Each slice, run the job with the
**lowest pass**, then add its stride to its pass. A job with twice the tickets has half
the stride, so its pass grows half as fast and it is chosen twice as often.

```python run
import random

def lottery(tickets, slices, seed=1):
    rng = random.Random(seed)
    names = list(tickets)
    wins = {n: 0 for n in names}
    for _ in range(slices):
        winner = rng.choices(names, weights=[tickets[n] for n in names])[0]
        wins[winner] += 1
    return wins

def stride(tickets, slices, big=10000):
    pass_ = {n: 0 for n in tickets}
    wins = {n: 0 for n in tickets}
    for _ in range(slices):
        n = min(pass_, key=lambda k: (pass_[k], k))   # lowest pass; ties by name
        wins[n] += 1
        pass_[n] += big // tickets[n]
    return wins

tickets = {"A": 100, "B": 50, "C": 250}     # shares 25%, 12.5%, 62.5%
for slices in [8, 40, 400]:
    print(f"{slices:3} slices  lottery {lottery(tickets, slices)}  stride {stride(tickets, slices)}")
```

Stride hits the exact shares at every multiple of 8 slices; lottery wanders and only
approaches them over time. The price of stride is global state: when a new job arrives,
what should its pass be? (Starting it at 0 would let it hog the CPU until it caught up.)
Lottery has no such problem, which is why both ideas survive.

Linux used the **Completely Fair Scheduler** (**CFS**) from 2007. CFS is stride
scheduling dressed for production. Each process has a **virtual runtime** (`vruntime`)
that grows as it runs; the scheduler always picks the process with the **smallest**
`vruntime`, keeping processes in a **red-black tree** (a balanced binary search tree, from
dsa-130) ordered by `vruntime`, so finding the minimum and reinserting take $O(\log n)$
time. Instead of tickets, a process has a **nice value** from -20 to +19; each step of nice
changes its weight by a factor of about 1.25, and `vruntime` grows more slowly for heavier
weights. Instead of a fixed slice, CFS divides a target period (the **scheduling
latency**) among the runnable processes, with a minimum slice so that very many processes
do not cause constant switching. A process that wakes after a long sleep gets its
`vruntime` set to near the current minimum, which answers the new-arrival question above.
In 2023 (kernel 6.6) Linux replaced CFS's selection rule with **EEVDF** (earliest eligible
virtual deadline first), which keeps the fair-share accounting but also lets
latency-sensitive tasks ask for shorter slices.

:::warning Common mistakes
1. **Mixing up turnaround and response.** Turnaround ends when the job *completes*;
   response ends when it *first runs*. Round robin is excellent for one and poor for the
   other.
2. **Forgetting to subtract the arrival time.** Completion time is not turnaround unless
   the job arrived at 0.
3. **Calling SJF preemptive.** SJF picks the shortest job only when the CPU becomes free;
   STCF also preempts when a shorter job arrives.
4. **"A smaller time slice is always better."** It improves response but each switch costs
   real time (and cold caches), so throughput falls.
5. **Assuming the OS knows burst lengths.** SJF and STCF are yardsticks. Real schedulers
   such as MLFQ *estimate* from past behaviour.
6. **Forgetting starvation.** Any strict-priority policy (SJF, STCF, MLFQ without boosts)
   can postpone a long or low-priority job forever if short jobs keep arriving.
:::

:::quiz Quick check
- q: "Jobs of 30, 10 and 20 ms arrive together at time 0. What is the average turnaround time under SJF?"
  options: ["`30` ms", "`33.3` ms", "`43.3` ms", "`60` ms"]
  answer: B
  solution: |
    1. SJF runs them shortest first: 10, then 20, then 30.
    2. They complete at 10, 30 and 60 ms. All arrived at 0, so these are the turnarounds.
    3. Average $= (10 + 30 + 60)/3 = 100/3 \approx 33.3$ ms: **B**.
    4. A is the length of one job; C is the FIFO average in the order given, 30, 10, 20 ($(30+40+60)/3 \approx 43.3$); D is the total length, which is the *last* completion time, not the average.
- q: "Which policies can stop a running job before it finishes its burst? Select all that apply."
  type: multi
  options: ["FIFO", "SJF", "STCF", "Round robin"]
  answer: [C, D]
  solution: |
    1. FIFO (A) and SJF (B) make a choice only when the CPU becomes free; the chosen job runs to the end of its burst. They are non-preemptive.
    2. STCF (C) preempts when a job with less remaining work arrives.
    3. Round robin (D) preempts at the end of every time slice, using the timer interrupt.
    4. So **C and D**.
- q: "Why does an MLFQ lower a job's priority once it has used its whole allotment, rather than each time it uses a whole time slice without blocking?"
  options: ["It is cheaper to compute", "So a job cannot keep a high priority by doing a tiny I/O just before each slice ends", "So that new jobs start at the bottom", "To avoid the need for a priority boost"]
  answer: B
  solution: |
    1. If demotion happened only when a job used a *whole* slice, a job that ran for 99% of each slice and then did a token I/O would never be demoted.
    2. Counting the total CPU used at a level, however it was split up, closes that loophole: **B**.
    3. A is not the reason (both are cheap). C contradicts rule 3: new jobs start at the top. D is wrong: the boost is still needed against starvation and for jobs that change behaviour.
- q: "In stride scheduling with `stride = 10000 / tickets`, job X has 200 tickets and job Y has 50. Over a long time, what fraction of slices does X get?"
  options: ["`20%`", "`50%`", "`75%`", "`80%`"]
  answer: D
  solution: |
    1. Strides: X has $10000/200 = 50$, Y has $10000/50 = 200$.
    2. Always running the lower pass keeps the passes level, so X must run 4 times for each time Y runs (4 × 50 = 200).
    3. X gets 4 of every 5 slices, its ticket share $200/250 = 80\%$: **D**.
    4. A is Y's share; B would be equal sharing; C confuses the ratio 4:1 with 3:1.
:::

## Exercises

:::exercise [easy] Measure a schedule
Write `metrics(jobs, first, finish)` where `jobs` maps each name to `(arrival, burst)`,
`first` maps each name to the time it first ran and `finish` to the time it completed.
Return a pair `(average_turnaround, average_response)` as floats.

```python starter
def metrics(jobs, first, finish):
    # your code here
    pass
```

```python tests
jobs = {"A": (0, 100), "B": (0, 10), "C": (0, 10)}
assert metrics(jobs, {"A": 0, "B": 100, "C": 110}, {"A": 100, "B": 110, "C": 120}) == (110.0, 70.0), "FIFO"
assert metrics(jobs, {"A": 20, "B": 0, "C": 10}, {"A": 120, "B": 10, "C": 20}) == (50.0, 10.0), "SJF"
jobs = {"A": (0, 100), "B": (10, 10), "C": (10, 10)}
assert metrics(jobs, {"A": 0, "B": 10, "C": 20}, {"A": 120, "B": 20, "C": 30}) == (50.0, 10 / 3), "subtract arrivals"
```

:::solution
```python
def metrics(jobs, first, finish):
    n = len(jobs)
    turnaround = sum(finish[j] - jobs[j][0] for j in jobs) / n
    response = sum(first[j] - jobs[j][0] for j in jobs) / n
    return (turnaround, response)
```
Both metrics are measured **from arrival**: turnaround to completion, response to the first
run. The third test is the one that catches forgetting to subtract the arrival time: B
completes at 20 but arrived at 10, so its turnaround is 10, not 20.
:::
:::

:::exercise [easy] FIFO by formula
All jobs arrive at time 0 and run in the order given. Write `fifo_turnaround(bursts)`
returning the average turnaround time. Then use it to show the convoy effect: compare
`[100, 10, 10]` with `[10, 10, 100]`.

```python starter
def fifo_turnaround(bursts):
    # your code here
    pass
```

```python tests
assert fifo_turnaround([100, 10, 10]) == 110
assert fifo_turnaround([10, 10, 100]) == 50
assert fifo_turnaround([7]) == 7
assert fifo_turnaround([3, 3, 3, 3]) == 7.5
```

:::solution
```python
def fifo_turnaround(bursts):
    t, total = 0, 0
    for b in bursts:
        t += b            # this job completes at the running total
        total += t
    return total / len(bursts)
```
Each job completes at the sum of all bursts up to and including its own, so the average is
the mean of the **prefix sums**. Putting the 100 first adds 100 to *every* prefix sum, which
is the convoy effect in one line: $(100 + 110 + 120)/3 = 110$ against $(10 + 20 + 120)/3 = 50$.
:::
:::

:::exercise [medium] Non-preemptive SJF with arrivals
Write `sjf(jobs)` for jobs `{name: (arrival, burst)}`. Whenever the CPU is free, run the
arrived job with the shortest burst to completion (break ties by earlier arrival, then by
name). If no job has arrived, the CPU idles until the next arrival. Return a dict of
completion times.

```python starter
def sjf(jobs):
    # your code here
    pass
```

```python tests
assert sjf({"A": (0, 100), "B": (0, 10), "C": (0, 10)}) == {"B": 10, "C": 20, "A": 120}
assert sjf({"A": (0, 100), "B": (10, 10), "C": (10, 10)}) == {"A": 100, "B": 110, "C": 120}, \
    "non-preemptive: A keeps the CPU"
assert sjf({"A": (5, 3)}) == {"A": 8}, "idle until the first arrival"
assert sjf({"A": (0, 2), "B": (10, 1), "C": (1, 5)}) == {"A": 2, "C": 7, "B": 11}
assert sjf({"X": (0, 4), "Y": (1, 3), "Z": (2, 1)}) == {"X": 4, "Z": 5, "Y": 8}
```

:::hint
Loop until every job is done. At each decision point, collect the jobs that have arrived
(`arrival <= t`) and are not done. If there are none, jump `t` to the earliest remaining
arrival. Otherwise pick the minimum by `(burst, arrival, name)` and advance `t` by its burst.
:::

:::solution
```python
def sjf(jobs):
    t, finish = 0, {}
    while len(finish) < len(jobs):
        ready = [n for n in jobs if n not in finish and jobs[n][0] <= t]
        if not ready:
            t = min(jobs[n][0] for n in jobs if n not in finish)   # idle
            continue
        n = min(ready, key=lambda k: (jobs[k][1], jobs[k][0], k))
        t += jobs[n][1]
        finish[n] = t
    return finish
```
Because SJF never preempts, the only moments a decision is made are when the CPU becomes
free, so we can jump from one completion to the next instead of stepping 1 ms at a time.
In the last test X starts alone at 0 and runs to 4; by then Y (3) and Z (1) are both
waiting, and Z, the shorter, goes first.
:::
:::

:::exercise [medium] Round robin finish times
Write `round_robin(bursts, q)` where `bursts` is a list of `(name, burst)` pairs, all
arriving at time 0 in that order. Run round robin with time slice `q` (a job that finishes
early gives up the rest of its slice; ignore switch costs). Return `(trace, finish)`: the
string of names, one character per millisecond, and a dict of completion times.

```python starter
def round_robin(bursts, q):
    # your code here
    pass
```

```python tests
tr, fin = round_robin([("A", 5), ("B", 5), ("C", 5)], 1)
assert tr == "ABCABCABCABCABC" and fin == {"A": 13, "B": 14, "C": 15}
tr, fin = round_robin([("A", 5), ("B", 5), ("C", 5)], 2)
assert tr == "AABBCCAABBCCABC", tr
tr, fin = round_robin([("A", 3), ("B", 1), ("C", 4)], 2)
assert tr == "AABCCACC" and fin == {"B": 3, "A": 6, "C": 8}, (tr, fin)
tr, fin = round_robin([("A", 4)], 3)
assert tr == "AAAA" and fin == {"A": 4}, "a lone job keeps getting new slices"
```

:::hint
Use a list as a queue: pop from the front, run for `min(q, remaining)`, and append the job
to the back only if it still has work left.
:::

:::solution
```python
def round_robin(bursts, q):
    queue = [name for name, b in bursts]
    rem = dict(bursts)
    t, trace, finish = 0, "", {}
    while queue:
        n = queue.pop(0)
        run = min(q, rem[n])
        trace += n * run
        t += run
        rem[n] -= run
        if rem[n] == 0:
            finish[n] = t
        else:
            queue.append(n)
    return trace, finish
```
The queue is the heart of RR: a job that used its whole slice goes to the **back**, so
every other ready job runs before it again. In the third test B needs only 1 ms of its
2 ms slice, so C starts at 3, not 4. (In real systems `collections.deque` makes `popleft`
$O(1)$; a list is fine at this size.)
:::
:::

:::exercise [hard] STCF
Write `stcf(jobs)` for jobs `{name: (arrival, burst)}`, simulating 1 ms at a time. At the
start of every millisecond, run the arrived, unfinished job with the **least remaining
time** (ties: earlier arrival, then name). Return `(trace, finish)` as in the previous
exercise, with `"."` in the trace for idle milliseconds.

```python starter
def stcf(jobs):
    # your code here
    pass
```

```python tests
tr, fin = stcf({"A": (0, 100), "B": (10, 10), "C": (10, 10)})
assert fin == {"B": 20, "C": 30, "A": 120}, fin
assert tr[:31] == "A" * 10 + "B" * 10 + "C" * 10 + "A"
tr, fin = stcf({"A": (0, 8), "B": (1, 4), "C": (2, 9), "D": (3, 5)})
assert fin == {"B": 5, "D": 10, "A": 17, "C": 26}, fin
tr, fin = stcf({"A": (2, 2)})
assert tr == "..AA" and fin == {"A": 4}
tr, fin = stcf({"A": (0, 3), "B": (1, 2)})
assert tr == "AAAB" or tr == "AAABB"
assert fin == {"A": 3, "B": 5}, "tie on remaining time goes to the earlier arrival"
```

:::hint
Keep `rem[name]`. Each millisecond: list the jobs with `arrival <= t` and `rem > 0`; if
none, append `"."`; otherwise choose the minimum by `(rem, arrival, name)`, append its
name, subtract 1, and record its finish time if it reaches 0. Because you re-choose every
millisecond, preemption happens automatically.
:::

:::solution
```python
def stcf(jobs):
    rem = {n: b for n, (a, b) in jobs.items()}
    t, trace, finish = 0, "", {}
    while len(finish) < len(jobs):
        ready = [n for n in jobs if jobs[n][0] <= t and rem[n] > 0]
        if not ready:
            trace += "."
        else:
            n = min(ready, key=lambda k: (rem[k], jobs[k][0], k))
            trace += n
            rem[n] -= 1
            if rem[n] == 0:
                finish[n] = t + 1
        t += 1
    return trace, finish
```
The second test is the classic textbook example. At 1, B (4 left) beats A (7 left) and
preempts it; B finishes at 5. Then D (5) beats A (7) and C (9), finishing at 10; A
finishes at 17 and C at 26. Average turnaround $= (17 + 4 + 24 + 7)/4 = 13$ ms, against
$(8 + 11 + 24 + 12)/4 = 13.75$ for non-preemptive SJF, which would run A to completion first.
In the last test, at time 1 A has 2 left and B has 2: equal, so the earlier arrival A keeps going.
:::
:::

:::exercise [hard] Stride scheduling with a late arrival
Write `stride_run(tickets, slices, arrivals)`, a stride scheduler with
`stride = 10000 // tickets[name]`. `arrivals` maps some names to the slice number at which
they join (others are present from slice 0). Each slice: first admit any job arriving at
this slice, setting its pass to the **minimum pass of the jobs already present** (0 if
none); then run the present job with the lowest pass (ties by name) and add its stride.
Return the string of names run.

```python starter
def stride_run(tickets, slices, arrivals):
    # your code here
    pass
```

```python tests
t = {"A": 100, "B": 50, "C": 250}
assert stride_run(t, 8, {}) == "ABCCCACC"
r = stride_run(t, 800, {})
assert (r.count("A"), r.count("B"), r.count("C")) == (200, 100, 500)
r = stride_run({"A": 100, "B": 100}, 10, {"B": 6})
assert r == "AAAAAAABAB", r
r = stride_run({"A": 100, "B": 100}, 40, {"B": 20})
assert r.count("B") == 10, "B must not hog the CPU to catch up"
```

:::hint
Keep `pass_` only for jobs that are present. When admitting a job, compute
`min(pass_.values())` *before* adding it. The last test is why this rule exists: with a
starting pass of 0, B would run for 20 slices in a row.
:::

:::solution
```python
def stride_run(tickets, slices, arrivals):
    pass_ = {}
    out = ""
    for s in range(slices):
        for n in sorted(tickets):
            if arrivals.get(n, 0) == s and n not in pass_:
                pass_[n] = min(pass_.values()) if pass_ else 0
        n = min(pass_, key=lambda k: (pass_[k], k))
        out += n
        pass_[n] += 10000 // tickets[n]
    return out
```
Strides are 100, 200 and 40, so in any 8 slices the passes of A, B and C can stay level only
if they run 2, 1 and 5 times: exactly the ticket shares 25%, 12.5% and 62.5%. For a newcomer,
starting at the current minimum pass treats it as if it had always been present and had
received its fair share, so it competes fairly from now on rather than being repaid for
time when it did not exist. CFS does the same with `vruntime`. In the third test A has run six times (pass 600) when B joins with pass 600; the tie goes to A by name, then the two alternate.
:::
:::

:::summary
- A **scheduling policy** picks which ready job runs next. Measure it by **turnaround** (completion − arrival) and **response** (first run − arrival).
- **FIFO** is simple but suffers the **convoy effect**. **SJF** is optimal for average turnaround when jobs arrive together; **STCF** (preemptive) is optimal in general. Both need burst lengths the OS cannot know.
- **Round robin** gives each job a **time slice** in turn: excellent response, poor turnaround. The slice must be long enough to **amortise** the cost of a context switch (including cold caches) and short enough to feel instant.
- The **MLFQ** learns from behaviour: new jobs start at top priority, jobs that use up their allotment sink, and a periodic **priority boost** prevents **starvation** and gaming.
- **Proportional-share** schedulers give each job a share: **lottery** by random draws of tickets, **stride** deterministically by always running the lowest **pass**. Linux's **CFS** runs the lowest `vruntime` from a red-black tree, weighted by nice values; since 2023 Linux uses **EEVDF**.
- Every policy trades something: turnaround against response, fairness against throughput, simplicity against tuning.
:::
