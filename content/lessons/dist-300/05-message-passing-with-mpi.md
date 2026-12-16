---
title: "Message passing with MPI"
minutes: 95
objectives:
  - "Write SPMD programs with MPI ranks, communicators, and point-to-point sends and receives"
  - "Explain when blocking communication deadlocks, and avoid it with ordering, `MPI_Sendrecv` or non-blocking calls"
  - "Use the collective operations (broadcast, reduce, allreduce, scatter, gather) and predict their cost"
  - "Parallelise a grid computation with domain decomposition and halo exchange"
---

The machine you used in the OpenMP lesson had a few dozen cores at most, all sharing one memory.
The largest computers in the world have tens of thousands of nodes, each with its own memory,
joined by a fast network. No thread on one node can read a variable on another; the only way to
share data is to **send it**. Almost every program that runs on such machines, from weather
forecasts and climate models to molecular dynamics and the training of very large neural networks,
moves its data with the same library interface, designed in the early 1990s and still going
strong: MPI. This lesson teaches you to think the way MPI programs think: every process runs the
same code, owns its own slice of the data, and cooperates only by passing messages.

## Processes, ranks and the SPMD model

**MPI**, the **Message Passing Interface**, is a standard (MPI-1 in 1994, MPI-4 in 2021) for a
library of functions callable from C, C++ and Fortran; Open MPI and MPICH are the two main
open-source implementations, and Python programs use it through the `mpi4py` package. An MPI
program is launched as $p$ separate **processes**, usually one per core, possibly spread over many
nodes:

```text
$ mpicc hello.c -o hello          # a wrapper around the C compiler that adds the MPI library
$ mpirun -np 4 ./hello            # start 4 processes running the same program
```

Each process has its own memory. Processes are grouped into **communicators**; the communicator
`MPI_COMM_WORLD` contains all of them. Within a communicator each process has a **rank**, a
number from 0 to $p - 1$, and the program uses its rank to decide what to do. This is **SPMD**
(lesson 1): one program, many processes, each working on its own data.

```c
/* hello.c */
#include <mpi.h>
#include <stdio.h>

int main(int argc, char **argv) {
    MPI_Init(&argc, &argv);                     /* must come first */
    int rank, size;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);       /* who am I? */
    MPI_Comm_size(MPI_COMM_WORLD, &size);       /* how many of us? */
    printf("hello from rank %d of %d\n", rank, size);
    MPI_Finalize();                             /* must come last */
    return 0;
}
```

```text
hello from rank 2 of 4
hello from rank 0 of 4
hello from rank 3 of 4
hello from rank 1 of 4
```

The order varies from run to run, as with threads. Unlike OpenMP, there is no shared variable
at all: the four processes each have their own `rank`, `size` and everything else.

The pi integral from the last lesson becomes: each rank sums every $p$-th term (a cyclic split),
and one **collective** call combines the partial sums.

```c
/* pi_mpi.c:  mpicc -O2 pi_mpi.c -o pi && mpirun -np 4 ./pi */
#include <mpi.h>
#include <stdio.h>

int main(int argc, char **argv) {
    MPI_Init(&argc, &argv);
    int rank, size;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    const long n = 200000000;
    const double h = 1.0 / n;
    double local = 0.0;
    for (long i = rank; i < n; i += size) {     /* my share of the terms */
        double x = (i + 0.5) * h;
        local += 4.0 / (1.0 + x * x);
    }
    double total;
    MPI_Reduce(&local, &total, 1, MPI_DOUBLE, MPI_SUM, 0, MPI_COMM_WORLD);
    if (rank == 0) printf("pi = %.12f\n", total * h);
    MPI_Finalize();
    return 0;
}
```

```text
pi = 3.141592653590
```

`MPI_Reduce` combines one value from every rank with `MPI_SUM` and leaves the result on rank 0
(the **root**). It is the message-passing version of OpenMP's `reduction(+:sum)`.

## Point-to-point messages

The basic operations send a message from one rank to another:

```c
MPI_Send(buf, count, datatype, dest, tag, comm);
MPI_Recv(buf, count, datatype, source, tag, comm, &status);
```

A message is `count` items of an MPI **datatype** (`MPI_INT`, `MPI_DOUBLE`, ...) starting at `buf`.
A receive matches a send when the communicator agrees, the source is the sender's rank (or
`MPI_ANY_SOURCE`) and the **tag**, an integer label, agrees (or `MPI_ANY_TAG`). Messages between
the same pair of ranks with the same tag arrive in the order they were sent.

Both calls are **blocking**: they return only when the buffer can safely be reused. For
`MPI_Recv` that means the message has arrived. For `MPI_Send` the standard allows two
behaviours: the library may copy a small message into a buffer and return at once (**eager**,
or buffered), or it may wait until the receiver has started the matching receive
(**rendezvous**, or synchronous), which is what implementations do for large messages. A
correct MPI program must work under **both**.

To experiment, here is a tiny message-passing simulator in Python. Each rank is a generator that
yields `("send", dest, value)` or `("recv", src)`; a receive hands back the message. The
simulator runs the ranks round-robin and can use either send behaviour. If every unfinished rank
is blocked, the program has **deadlocked**, and the simulator says which rank waits for what.

```python run
from collections import deque

def mpirun(program, size, mode="buffered"):
    """Run program(rank, size), a generator, on `size` simulated ranks.
    mode 'buffered': a send completes at once (the message waits in a queue).
    mode 'sync'    : a send completes only when the destination is in a matching recv."""
    gens = [program(r, size) for r in range(size)]
    pending, result, done = [None] * size, [None] * size, [False] * size
    queues = {}                                  # (src, dest) -> waiting messages
    def resume(r):
        try:
            pending[r] = gens[r].send(result[r])
        except StopIteration:
            done[r], pending[r] = True, None
    for r in range(size):
        try:
            pending[r] = next(gens[r])
        except StopIteration:
            done[r] = True
    while not all(done):
        progress = False
        for r in range(size):
            if done[r]:
                continue
            op = pending[r]
            if op[0] == "send":
                _, dest, value = op
                if mode == "buffered":
                    queues.setdefault((r, dest), deque()).append(value)
                    result[r] = None; resume(r); progress = True
                elif (not done[dest] and pending[dest] is not None
                      and pending[dest][0] == "recv" and pending[dest][1] == r):
                    result[dest], result[r] = value, None      # rendezvous
                    resume(r); resume(dest); progress = True
            else:
                q = queues.get((op[1], r))
                if q:
                    result[r] = q.popleft(); resume(r); progress = True
        if not progress:
            return "DEADLOCK: " + ", ".join(f"rank {r} blocked in {pending[r][0]}"
                                            f" with {pending[r][1]}" for r in range(size) if not done[r])
    return "ok"

def exchange(rank, size):
    """Ranks 0 and 1 swap a value: both send first, then receive."""
    other = 1 - rank
    yield ("send", other, f"data from {rank}")
    msg = yield ("recv", other)
    print(f"  rank {rank} received '{msg}'")

for mode in ["buffered", "sync"]:
    print(f"{mode}:")
    print(" ", mpirun(exchange, 2, mode))
```

With buffered sends the swap works. With synchronous sends both ranks sit in `MPI_Send`, each
waiting for the other to post a receive that never comes: a deadlock. In real MPI this program
works for small messages and hangs as soon as the message is big enough to switch to rendezvous,
which is why such bugs often appear only when the problem size grows.

:::example Fixing the exchange deadlock
**Problem.** Each of $p$ ranks in a ring must send a value to its right neighbour and receive
one from its left neighbour. Write it so that it works with synchronous sends.

**Plan.** "Everybody sends, then everybody receives" deadlocks, since every send waits for a
receive. Break the symmetry: even ranks send first then receive; odd ranks receive first then
send.

**Solution.**

```python run
from collections import deque

def mpirun(program, size, mode="buffered"):
    gens = [program(r, size) for r in range(size)]
    pending, result, done = [None] * size, [None] * size, [False] * size
    queues = {}
    def resume(r):
        try:
            pending[r] = gens[r].send(result[r])
        except StopIteration:
            done[r], pending[r] = True, None
    for r in range(size):
        try:
            pending[r] = next(gens[r])
        except StopIteration:
            done[r] = True
    while not all(done):
        progress = False
        for r in range(size):
            if done[r]:
                continue
            op = pending[r]
            if op[0] == "send":
                _, dest, value = op
                if mode == "buffered":
                    queues.setdefault((r, dest), deque()).append(value)
                    result[r] = None; resume(r); progress = True
                elif (not done[dest] and pending[dest] is not None
                      and pending[dest][0] == "recv" and pending[dest][1] == r):
                    result[dest], result[r] = value, None
                    resume(r); resume(dest); progress = True
            else:
                q = queues.get((op[1], r))
                if q:
                    result[r] = q.popleft(); resume(r); progress = True
        if not progress:
            return "DEADLOCK"
    return "ok"

got = {}
def naive_shift(rank, size):
    yield ("send", (rank + 1) % size, rank)
    got[rank] = yield ("recv", (rank - 1) % size)

def ordered_shift(rank, size):
    right, left = (rank + 1) % size, (rank - 1) % size
    if rank % 2 == 0:
        yield ("send", right, rank)
        got[rank] = yield ("recv", left)
    else:
        got[rank] = yield ("recv", left)
        yield ("send", right, rank)

for p in [4, 5]:
    for prog in [naive_shift, ordered_shift]:
        got.clear()
        status = mpirun(prog, p, "sync")
        print(f"p={p} {prog.__name__:13}: {status:8} received {dict(sorted(got.items()))}")
```

1. `naive_shift` deadlocks for every $p$: all ranks are in `send`.
2. `ordered_shift` works for $p = 4$: even ranks send to odd ranks, which are receiving; then
   the odd ranks send to the even ranks, which have moved on to their receive.
3. It also works for $p = 5$, where the ring has two even neighbours (4 and 0). Rank 4 sends to
   rank 0, which is itself blocked sending to rank 1; but rank 1 receives, which frees rank 0 to
   receive from 4, and the chain unwinds. The odd ranks start the progress.

**Check.** Every rank received its left neighbour's rank number. In C you would not write the
even/odd dance yourself: `MPI_Sendrecv(sendbuf, ..., dest, ..., recvbuf, ..., source, ...)` does a
send and a receive together and is guaranteed not to deadlock against itself, and non-blocking
calls (below) solve the problem in general.
:::

**Non-blocking** calls return immediately and give you an `MPI_Request`: `MPI_Isend` and
`MPI_Irecv` start the transfer, and `MPI_Wait` / `MPI_Waitall` wait for completion. You must
not touch the buffer between starting and completing. Besides avoiding deadlock, non-blocking
calls let you **overlap** communication with computation: start the transfers, do work that
does not need the incoming data, then wait.

## Domain decomposition and halo exchange

Lesson 1's 1-D heat equation is the standard example. Each rank owns $n = N/p$ cells, stored in
an array of $n + 2$ with one **ghost cell** at each end. Before each time step, every rank sends
its first real cell to its left neighbour and its last real cell to its right neighbour, and
receives their edge cells into its ghosts: a **halo exchange**. Ranks at the ends of the domain
have no neighbour there; MPI provides the dummy rank `MPI_PROC_NULL`, for which sends and receives
do nothing, so the boundary ghosts keep their fixed value of 0.

```c
/* heat_mpi.c:  mpicc -O2 heat_mpi.c -o heat && mpirun -np 4 ./heat */
#include <mpi.h>
#include <stdio.h>
#include <stdlib.h>

#define N 1000                   /* global number of cells */
#define STEPS 1000

int main(int argc, char **argv) {
    MPI_Init(&argc, &argv);
    int rank, size;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    int n = N / size;                          /* assume size divides N */
    int first = rank * n;                      /* global index of my first cell */
    double *u = calloc(n + 2, sizeof *u);      /* u[0] and u[n+1] are ghosts */
    double *v = calloc(n + 2, sizeof *v);
    for (int i = 1; i <= n; i++) {
        int g = first + i - 1;
        u[i] = (g >= 450 && g < 550) ? 1.0 : 0.0;   /* a block of heat in the middle */
    }
    int left  = rank > 0        ? rank - 1 : MPI_PROC_NULL;
    int right = rank < size - 1 ? rank + 1 : MPI_PROC_NULL;

    for (int s = 0; s < STEPS; s++) {
        /* my first cell goes left; my right ghost comes from the right */
        MPI_Sendrecv(&u[1],     1, MPI_DOUBLE, left,  0,
                     &u[n + 1], 1, MPI_DOUBLE, right, 0, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
        /* my last cell goes right; my left ghost comes from the left */
        MPI_Sendrecv(&u[n],     1, MPI_DOUBLE, right, 1,
                     &u[0],     1, MPI_DOUBLE, left,  1, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
        for (int i = 1; i <= n; i++)
            v[i] = u[i] + 0.25 * (u[i - 1] - 2.0 * u[i] + u[i + 1]);
        double *t = u; u = v; v = t;             /* swap old and new */
    }

    double local_sum = 0.0, local_max = 0.0, sum, max;
    for (int i = 1; i <= n; i++) {
        local_sum += u[i];
        if (u[i] > local_max) local_max = u[i];
    }
    MPI_Reduce(&local_sum, &sum, 1, MPI_DOUBLE, MPI_SUM, 0, MPI_COMM_WORLD);
    MPI_Reduce(&local_max, &max, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
    if (rank == 0) printf("total heat = %.6f, peak = %.6f\n", sum, max);
    free(u); free(v);
    MPI_Finalize();
    return 0;
}
```

```text
total heat = 100.000000, peak = 0.974640
```

The total is conserved (the heat has not yet reached the cold ends) and the peak has spread out
from 1. Run it on 1, 2, 4 or 10 ranks and the output is the same, because each rank computes
exactly the cells the serial program would, with exactly the neighbour values it would use.
We can check that claim in the browser: here is the same SPMD program running on the simulator,
with NumPy doing each rank's local update, compared against a serial NumPy version.

```python run
import numpy as np
from collections import deque

def mpirun(program, size):
    """Buffered-send version of the simulator, enough for this program."""
    gens = [program(r, size) for r in range(size)]
    pending, result, done = [None] * size, [None] * size, [False] * size
    queues = {}
    def resume(r):
        try:
            pending[r] = gens[r].send(result[r])
        except StopIteration:
            done[r], pending[r] = True, None
    for r in range(size):
        try:
            pending[r] = next(gens[r])
        except StopIteration:            # a rank with no communication at all
            done[r] = True
    while not all(done):
        for r in range(size):
            if done[r]:
                continue
            op = pending[r]
            if op[0] == "send":
                queues.setdefault((r, op[1]), deque()).append(op[2])
                result[r] = None; resume(r)
            else:
                q = queues.get((op[1], r))
                if q:
                    result[r] = q.popleft(); resume(r)

N, STEPS, R = 1000, 1000, 0.25
init = np.zeros(N); init[450:550] = 1.0
final = {}

def heat(rank, size):
    n = N // size
    u = np.zeros(n + 2)
    u[1:-1] = init[rank * n:(rank + 1) * n]
    for _ in range(STEPS):
        if rank > 0:
            yield ("send", rank - 1, u[1])
        if rank < size - 1:
            yield ("send", rank + 1, u[n])
        if rank < size - 1:
            u[n + 1] = yield ("recv", rank + 1)
        if rank > 0:
            u[0] = yield ("recv", rank - 1)
        u[1:-1] = u[1:-1] + R * (u[:-2] - 2 * u[1:-1] + u[2:])   # data parallel update
    final[rank] = u[1:-1]

serial = init.copy()
for _ in range(STEPS):
    g = np.concatenate(([0.0], serial, [0.0]))
    serial = g[1:-1] + R * (g[:-2] - 2 * g[1:-1] + g[2:])

for p in [1, 4, 10]:
    final.clear()
    mpirun(heat, p)
    parallel = np.concatenate([final[r] for r in range(p)])
    print(f"p = {p:>2}: total {parallel.sum():.6f}, peak {parallel.max():.6f}, "
          f"max |parallel - serial| = {np.abs(parallel - serial).max():.1e}")
```

The parallel and serial results agree exactly (a difference of zero): the decomposition changes
who computes each cell, not what is computed.

## Collective operations

A **collective** operation involves every rank of a communicator, and every rank must call it.
MPI's main collectives:

| Call | Before | After |
|---|---|---|
| `MPI_Bcast` | root has `x` | every rank has `x` |
| `MPI_Reduce` | each rank $r$ has $x_r$ | root has $x_0 \oplus x_1 \oplus \cdots$ |
| `MPI_Allreduce` | each rank has $x_r$ | every rank has $x_0 \oplus \cdots \oplus x_{p-1}$ |
| `MPI_Scatter` | root has an array of $p$ blocks | rank $r$ has block $r$ |
| `MPI_Gather` | rank $r$ has block $r$ | root has all $p$ blocks |
| `MPI_Allgather` | rank $r$ has block $r$ | every rank has all blocks |
| `MPI_Barrier` | | nobody leaves until everybody has arrived |

The `v` variants (`MPI_Scatterv`, `MPI_Gatherv`, `MPI_Allgatherv`) allow blocks of different
sizes, given by arrays of **counts** and **displacements** (starting offsets). Use collectives
whenever they fit: they are shorter to write, and MPI libraries implement them with algorithms
tuned to the network that are far better than a loop of sends.

How fast are they? With the latency-bandwidth model of lesson 2 (a message of $n$ bytes costs
$\alpha + \beta n$), a broadcast done naively, the root sending to each rank in turn, costs
$(p - 1)(\alpha + \beta n)$. A **binomial tree** does much better: in round 1 the root sends to
one rank; in round 2 both of them send to one new rank each; the number of ranks holding the data
doubles every round, so it takes $\lceil \log_2 p \rceil$ rounds and costs
$\lceil \log_2 p \rceil(\alpha + \beta n)$. A reduce is the same tree run backwards.

```text
 binomial-tree broadcast from rank 0 to 8 ranks (3 rounds)
 round 1:  0 ──► 4
 round 2:  0 ──► 2            4 ──► 6
 round 3:  0 ──► 1    2 ──► 3    4 ──► 5    6 ──► 7
```

For large messages there is a cleverer trick. The **ring allreduce** splits the data into $p$
pieces and passes pieces around a ring: $p - 1$ steps of a **reduce-scatter** (after which each
rank holds the complete sum of one piece), then $p - 1$ steps of an **allgather** (after which
every rank holds every summed piece). Each step sends only $n/p$ bytes, so the total cost is
$2(p-1)\alpha + 2\frac{p-1}{p}\beta n$. The bandwidth term barely grows with $p$, which is why the
ring allreduce, popularised for deep learning by Baidu and then Horovod and NVIDIA's NCCL, is how
the gradients of large neural networks are summed across GPUs.

:::example Tree or ring?
**Problem.** 64 ranks must allreduce a buffer. The network has latency $\alpha = 2\ \mu$s and
bandwidth 10 GB/s ($\beta = 0.1$ ns/byte). Compare a tree allreduce (a reduce then a broadcast,
each $\lceil\log_2 p\rceil$ rounds of the full message) with the ring allreduce, for an 8-byte
value and for a 100 MB gradient buffer.

**Plan.** Evaluate both cost formulas.

**Solution.**

```python run
import math

alpha = 2e-6           # seconds
beta = 0.1e-9          # seconds per byte
p = 64

def tree(n):
    return 2 * math.ceil(math.log2(p)) * (alpha + beta * n)

def ring(n):
    return 2 * (p - 1) * alpha + 2 * (p - 1) / p * beta * n

for n, label in [(8, "8 bytes"), (100e6, "100 MB")]:
    print(f"{label:>8}: tree {tree(n) * 1e3:9.4f} ms   ring {ring(n) * 1e3:9.4f} ms")
print("crossover near", round(alpha * (2 * (p - 1) - 2 * math.ceil(math.log2(p)))
      / (beta * (2 * math.ceil(math.log2(p)) - 2 * (p - 1) / p)) / 1e3), "kB")
```

1. For 8 bytes, latency dominates. The tree needs 12 messages in sequence (0.024 ms); the ring
   needs 126 (0.25 ms). Tree wins by a factor of ten.
2. For 100 MB, bandwidth dominates. The tree sends the whole buffer 12 times in sequence
   (120 ms); the ring sends a total of about twice the buffer (20 ms). Ring wins by a factor of
   six.
3. Equating the two formulas gives a crossover around 230 kB for these parameters.

**Check.** This is why MPI libraries switch algorithm by message size, and why you should call
`MPI_Allreduce` rather than write your own: the library knows the crossover for your network.
:::

:::warning Common mistakes
1. **Relying on buffered sends.** Code where two ranks both `MPI_Send` before they `MPI_Recv`
   works for small messages and hangs for large ones. Use `MPI_Sendrecv` or non-blocking calls.
2. **Mismatched collectives.** Every rank in the communicator must call the same collectives in
   the same order. A `MPI_Bcast` inside `if (rank == 0)` hangs (or corrupts data).
3. **Mismatched tags, counts or types.** A receive that names the wrong source or tag waits
   forever; a receive buffer shorter than the message is an error (`MPI_ERR_TRUNCATE`).
4. **Touching a buffer before the request completes.** After `MPI_Isend` or `MPI_Irecv`, do not
   read or write the buffer until `MPI_Wait` returns.
5. **Too many small messages.** Each message costs $\alpha$, around a microsecond: pack data into
   one larger message where you can.
6. **Printing from every rank and trusting the order.** Output from different ranks interleaves
   arbitrarily. Gather results to rank 0 and print there.
7. **Thinking of ranks as threads.** Ranks share nothing. A global variable changed on rank 0 is
   unchanged on every other rank until you send it.
:::

:::quiz Quick check
- q: "Two ranks each call `MPI_Send` to the other and then `MPI_Recv` from the other, with 100 MB messages. What happens?"
  options: ["It always works", "It deadlocks, because large messages are sent with rendezvous: each send waits for a receive that is never posted", "MPI detects the problem and reorders the calls", "Only rank 0's message is delivered"]
  answer: B
  solution: |
    1. A blocking `MPI_Send` may return only when the receiver has started the matching receive; implementations do this (rendezvous) for large messages, since they cannot buffer 100 MB.
    2. Both ranks are inside `MPI_Send`, so neither reaches its `MPI_Recv`: deadlock. So **B**.
    3. A is true only for small, eagerly buffered messages, and a correct program must not rely on that. C: MPI does not reorder your calls. D: neither send completes.
- q: "Which calls must be made by every rank of the communicator? Select all that apply."
  type: multi
  options: ["`MPI_Bcast`", "`MPI_Send`", "`MPI_Allreduce`", "`MPI_Barrier`", "`MPI_Irecv`"]
  answer: [A, C, D]
  solution: |
    1. Collective operations involve every rank of the communicator, and all must call them in the same order.
    2. `MPI_Bcast` (A), `MPI_Allreduce` (C) and `MPI_Barrier` (D) are collectives.
    3. `MPI_Send` (B) and `MPI_Irecv` (E) are point-to-point: only the sender and the receiver take part.
    4. So **A, C and D**.
- q: "How many rounds does a binomial-tree broadcast take on 100 ranks?"
  options: ["7", "10", "50", "99"]
  answer: A
  solution: |
    1. The number of ranks holding the data doubles each round: 1, 2, 4, 8, 16, 32, 64, 128.
    2. After 6 rounds 64 ranks have it, not enough; after 7 rounds up to 128 could, so 100 are covered.
    3. $\lceil \log_2 100 \rceil = 7$. So **A**.
    4. D is the naive loop of sends from the root; B and C are not what the doubling gives.
- q: "In the ring allreduce of $n$ bytes on $p$ ranks, roughly how many bytes does each rank send in total?"
  options: ["$n$", "About $2n$", "$n \\log_2 p$", "$(p-1) n$"]
  answer: B
  solution: |
    1. There are $p - 1$ reduce-scatter steps and $p - 1$ allgather steps, and in each step a rank sends one piece of $n/p$ bytes.
    2. Total: $2(p-1) \cdot n/p \approx 2n$ for large $p$. So **B**.
    3. C is the tree allreduce's per-rank volume along the critical path, roughly. D is what a naive gather-then-broadcast would put through the root.
:::

## Exercises

:::exercise [easy] Neighbours on a process grid
Processes are arranged in a 2-D grid of `px` columns and `py` rows, numbered row by row: rank
`r` is at column `r % px`, row `r // px`. The grid is **periodic** (it wraps around at the edges).
Write `grid_neighbours(rank, px, py)` returning `(north, south, west, east)`, where north is the
row above (row - 1) and west is the column to the left.

```python starter
def grid_neighbours(rank, px, py):
    pass
```

```python tests
assert grid_neighbours(5, 4, 3) == (1, 9, 4, 6)
assert grid_neighbours(0, 4, 3) == (8, 4, 3, 1), "wraps around in both directions"
assert grid_neighbours(11, 4, 3) == (7, 3, 10, 8)
assert grid_neighbours(0, 1, 1) == (0, 0, 0, 0), "a 1x1 grid is its own neighbour"
assert grid_neighbours(2, 3, 1) == (2, 2, 1, 0)
```

:::solution
```python
def grid_neighbours(rank, px, py):
    col, row = rank % px, rank // px
    def at(c, r):
        return (r % py) * px + (c % px)
    return (at(col, row - 1), at(col, row + 1), at(col - 1, row), at(col + 1, row))
```
Convert the rank to coordinates, move, wrap each coordinate with `%` (which gives a
non-negative result in Python even for `-1`; in C you must write `(c + px) % px`), and convert
back. MPI can do this for you: `MPI_Cart_create` builds a communicator with grid topology and
`MPI_Cart_shift` returns the neighbours, with `MPI_PROC_NULL` at non-periodic edges.
:::
:::

:::exercise [easy] Counts and displacements for Scatterv
To scatter `n` items over `p` ranks as evenly as possible (the first `n % p` ranks get one
extra), `MPI_Scatterv` needs an array `counts` (items per rank) and an array `displs` (the
offset of each rank's block in the root's array). Write `scatterv_args(n, p)` returning
`(counts, displs)`, and `scatterv(data, p)` that uses them to return the list of blocks.

```python starter
def scatterv_args(n, p):
    pass

def scatterv(data, p):
    pass
```

```python tests
assert scatterv_args(10, 4) == ([3, 3, 2, 2], [0, 3, 6, 8])
assert scatterv_args(8, 4) == ([2, 2, 2, 2], [0, 2, 4, 6])
assert scatterv_args(2, 3) == ([1, 1, 0], [0, 1, 2])
assert scatterv(list(range(10)), 4) == [[0, 1, 2], [3, 4, 5], [6, 7], [8, 9]]
assert sum(scatterv(list(range(100)), 7), []) == list(range(100))
```

:::solution
```python
def scatterv_args(n, p):
    q, extra = divmod(n, p)
    counts = [q + (1 if r < extra else 0) for r in range(p)]
    displs = [0] * p
    for r in range(1, p):
        displs[r] = displs[r - 1] + counts[r - 1]
    return counts, displs

def scatterv(data, p):
    counts, displs = scatterv_args(len(data), p)
    return [list(data[d:d + c]) for c, d in zip(counts, displs)]
```
The displacements are the running (exclusive) prefix sum of the counts: each block starts
where the previous one ended. You will meet this prefix sum again, as the parallel scan of
lesson 7. In C the call is `MPI_Scatterv(data, counts, displs, MPI_DOUBLE, mine,
counts[rank], MPI_DOUBLE, 0, MPI_COMM_WORLD)`.
:::
:::

:::exercise [medium] A binomial-tree broadcast schedule
Write `bcast_rounds(p, root=0)` returning a list of rounds; each round is a list of
`(sender, receiver)` pairs. Use the doubling pattern: in round $k$ ($k = 0, 1, \ldots$) every
rank that already has the data at **relative** position $j < 2^k$ (relative to the root,
$j = (\text{rank} - \text{root}) \bmod p$) sends to relative position $j + 2^k$, if that is less
than $p$. Convert relative positions back to ranks.

```python starter
def bcast_rounds(p, root=0):
    pass
```

```python tests
assert bcast_rounds(1) == []
assert bcast_rounds(2) == [[(0, 1)]]
assert bcast_rounds(4) == [[(0, 1)], [(0, 2), (1, 3)]]
assert bcast_rounds(5, root=2) == [[(2, 3)], [(2, 4), (3, 0)], [(2, 1)]]
import math
for p in range(1, 40):
    for root in [0, p // 2, p - 1]:
        rounds = bcast_rounds(p, root)
        assert len(rounds) == math.ceil(math.log2(p)) if p > 1 else len(rounds) == 0
        have = {root}
        for rnd in rounds:
            senders = [s for s, _ in rnd]
            assert len(set(senders)) == len(senders), "a rank sends at most once per round"
            for s, d in rnd:
                assert s in have and d not in have, (p, root, rnd)
            have |= {d for _, d in rnd}
        assert have == set(range(p))
```

:::hint
Loop `k = 0, 1, 2, ...` while `2**k < p`. In each round, for each `j` in `range(2**k)`, the
target is `j + 2**k`; skip it if it is `>= p`. The rank of relative position `j` is
`(j + root) % p`.
:::

:::solution
```python
def bcast_rounds(p, root=0):
    rounds = []
    step = 1
    while step < p:
        rnd = []
        for j in range(step):
            if j + step < p:
                rnd.append(((j + root) % p, (j + step + root) % p))
        rounds.append(rnd)
        step *= 2
    return rounds
```
After round $k$, relative positions $0$ to $2^{k+1} - 1$ have the data, so $\lceil\log_2 p\rceil$
rounds cover everyone, and in each round the senders are distinct ranks, so the sends can
happen at the same time. Working in relative positions makes any root behave like root 0. (MPI
libraries often use the mirror image, sending to $j + p/2$ first, which is better for
reductions; the round count is the same.)
:::
:::

:::exercise [medium] Halo exchange with NumPy
Each element of `locals_` is one rank's array of `n + 2` values: a ghost cell, `n` owned cells,
a ghost cell. Write `exchange_halos(locals_)` that fills every ghost cell from the neighbouring
rank's edge cell, in place, with fixed value 0 at the two outer ends of the global domain. Then
write `heat_step(locals_, r)` that exchanges halos and updates the owned cells of every rank with
`u + r * (left - 2u + right)`.

```python starter
import numpy as np

def exchange_halos(locals_):
    pass

def heat_step(locals_, r):
    pass
```

```python tests
import numpy as np
L = [np.array([9., 1, 2, 9]), np.array([9., 3, 4, 9]), np.array([9., 5, 6, 9])]
exchange_halos(L)
assert [list(a) for a in L] == [[0, 1, 2, 3], [2, 3, 4, 5], [4, 5, 6, 0]]
N, p, r = 120, 4, 0.25
init = np.zeros(N); init[50:70] = 1.0
locs = [np.concatenate(([0.0], init[k * 30:(k + 1) * 30], [0.0])) for k in range(p)]
serial = init.copy()
for _ in range(200):
    heat_step(locs, r)
    g = np.concatenate(([0.0], serial, [0.0]))
    serial = g[1:-1] + r * (g[:-2] - 2 * g[1:-1] + g[2:])
par = np.concatenate([a[1:-1] for a in locs])
assert np.allclose(par, serial, atol=1e-14), np.abs(par - serial).max()
```

:::hint
For rank `k`, its left ghost `locals_[k][0]` is the last owned cell `locals_[k-1][-2]` of rank
`k - 1` (or 0 for rank 0), and its right ghost `locals_[k][-1]` is the first owned cell
`locals_[k+1][1]` of rank `k + 1` (or 0 for the last rank). In `heat_step`, compute the new owned
values from slices before assigning, e.g. `u[1:-1] = u[1:-1] + r * (u[:-2] - 2 * u[1:-1] + u[2:])`
(NumPy evaluates the right-hand side fully first).
:::

:::solution
```python
import numpy as np

def exchange_halos(locals_):
    p = len(locals_)
    for k in range(p):
        locals_[k][0] = locals_[k - 1][-2] if k > 0 else 0.0
        locals_[k][-1] = locals_[k + 1][1] if k < p - 1 else 0.0

def heat_step(locals_, r):
    exchange_halos(locals_)
    for u in locals_:
        u[1:-1] = u[1:-1] + r * (u[:-2] - 2 * u[1:-1] + u[2:])
```
Ghosts are read only from neighbours' *owned* cells, never from their ghosts, so the order in
which the ranks are processed in `exchange_halos` does not matter, just as in MPI, where all
ranks exchange at the same time. The whole exchange must finish before any rank updates: in
MPI that is guaranteed because each rank's receives complete before its update loop. The test
checks the decomposed run against the serial one after 200 steps.
:::
:::

:::exercise [hard] Ring allreduce
Implement the ring allreduce on a list of `p` NumPy arrays (one per rank, all the same length,
at least `p`). Split each array into `p` pieces with `np.array_split`. In reduce-scatter step
$s = 0, \ldots, p-2$, rank $r$ sends its piece $(r - s) \bmod p$ to rank $(r + 1) \bmod p$, which
**adds** it into its own copy of that piece. In allgather step $s = 0, \ldots, p-2$, rank $r$
sends its piece $(r + 1 - s) \bmod p$ to rank $(r + 1) \bmod p$, which **overwrites** its copy.
All sends of a step happen simultaneously (take copies before applying them). Return
`(result_arrays, steps, bytes_sent_per_rank)`, where the last value counts the bytes rank 0 sent
(`piece.nbytes` summed).

```python starter
import numpy as np

def ring_allreduce(arrays):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
for p in [1, 2, 3, 4, 7]:
    arrays = [rng.integers(0, 100, size=50).astype(np.int64) for _ in range(p)]
    total = sum(arrays)
    out, steps, sent = ring_allreduce([a.copy() for a in arrays])
    assert all(np.array_equal(o, total) for o in out), p
    assert steps == 2 * (p - 1)
arrays = [np.ones(800, dtype=np.float64) for _ in range(8)]
out, steps, sent = ring_allreduce(arrays)
assert sent == 2 * 7 * 100 * 8, "2(p-1) pieces of n/p doubles"
```

:::hint
Keep `pieces[r]`, the list of `p` pieces of rank `r` (copies). In each step, first build the
list of messages `(dest, index, data.copy())` for every rank, then apply them all. After the
reduce-scatter, rank $r$ holds the full sum of piece $(r + 1) \bmod p$; that is why the
allgather starts from that index. Finally `np.concatenate` each rank's pieces.
:::

:::solution
```python
import numpy as np

def ring_allreduce(arrays):
    p = len(arrays)
    pieces = [[c.copy() for c in np.array_split(a, p)] for a in arrays]
    steps = 0
    sent = 0
    for s in range(p - 1):                       # reduce-scatter
        msgs = [((r + 1) % p, (r - s) % p, pieces[r][(r - s) % p].copy()) for r in range(p)]
        sent += msgs[0][2].nbytes
        for dest, i, data in msgs:
            pieces[dest][i] = pieces[dest][i] + data
        steps += 1
    for s in range(p - 1):                       # allgather
        msgs = [((r + 1) % p, (r + 1 - s) % p, pieces[r][(r + 1 - s) % p].copy()) for r in range(p)]
        sent += msgs[0][2].nbytes
        for dest, i, data in msgs:
            pieces[dest][i] = data
        steps += 1
    return [np.concatenate(pc) for pc in pieces], steps, sent
```
In reduce-scatter step $s$, rank $r$ forwards the partial sum of piece $(r - s) \bmod p$
that it has been accumulating, and its right neighbour adds its own contribution. Each piece
travels $p - 1$ hops, collecting one contribution per hop, so after $p - 1$ steps rank $r$ holds
the complete sum of piece $(r + 1) \bmod p$. The
allgather then circulates the complete pieces. Every rank sends one piece per step, so all
links of the ring are busy all the time and each rank sends $2(p-1)/p$ of the buffer in total:
for 800 doubles on 8 ranks, 14 pieces of 800 bytes. Copying before applying matters: without it
a piece could be updated and forwarded twice in one step, which a real network cannot do.
:::
:::

:::exercise [hard] Will it deadlock?
Model a program as one list of operations per rank, each `("send", peer)` or `("recv", peer)`,
executed in order with **synchronous** semantics: a send and the matching receive complete
together, and only when both ranks have reached them. Write `completes(program)` returning
`True` if every rank finishes and `False` if the program deadlocks.

```python starter
def completes(program):
    pass
```

```python tests
swap = [[("send", 1), ("recv", 1)], [("send", 0), ("recv", 0)]]
assert completes(swap) is False
swap_ok = [[("send", 1), ("recv", 1)], [("recv", 0), ("send", 0)]]
assert completes(swap_ok) is True
def ring(p, first_receives):
    prog = []
    for r in range(p):
        s, v = ("send", (r + 1) % p), ("recv", (r - 1) % p)
        prog.append([v, s] if r in first_receives else [s, v])
    return prog
assert completes(ring(5, set())) is False
assert completes(ring(5, {0})) is True, "one rank receiving first breaks the cycle"
assert completes(ring(6, {1, 3, 5})) is True
assert completes([[("recv", 1)], []]) is False, "rank 1 never sends"
assert completes([[], [], []]) is True
```

:::hint
Keep a position `pc[r]` for each rank. Repeatedly look for a pair of ranks `a`, `b` whose
current operations are `("send", b)` at `a` and `("recv", a)` at `b`; when you find one, advance
both. If a full search finds no such pair and some rank is unfinished, it is a deadlock.
:::

:::solution
```python
def completes(program):
    p = len(program)
    pc = [0] * p
    def current(r):
        return program[r][pc[r]] if pc[r] < len(program[r]) else None
    while True:
        progress = False
        for a in range(p):
            op = current(a)
            if op is not None and op[0] == "send":
                b = op[1]
                if current(b) == ("recv", a):
                    pc[a] += 1
                    pc[b] += 1
                    progress = True
        if all(pc[r] == len(program[r]) for r in range(p)):
            return True
        if not progress:
            return False
```
With synchronous sends, a deadlock is a cycle of ranks each waiting for the next. In the ring
where everyone sends first, every rank waits for its right neighbour to receive: a cycle of
length $p$. Making a single rank receive first breaks the cycle: its left neighbour's send
completes, so that neighbour moves on to its receive, and the completions ripple around the
ring. Tools such as MUST and the deadlock checkers of MPI correctness tools look for exactly
these wait-for cycles in real programs.
:::
:::

:::summary
- MPI runs $p$ **processes** with private memories; each has a **rank** in a **communicator** (`MPI_COMM_WORLD`), and SPMD code branches on the rank.
- `MPI_Send` and `MPI_Recv` move typed data, matched by source, tag and communicator. A blocking send may be buffered or may wait for the receiver: correct programs work either way, so avoid send-send cycles with ordering, `MPI_Sendrecv`, or non-blocking `MPI_Isend`/`MPI_Irecv` plus `MPI_Wait`, which also allow overlap.
- **Domain decomposition** with **halo exchange** of ghost cells parallelises grid codes exactly; `MPI_PROC_NULL` handles the edges.
- **Collectives** (`Bcast`, `Reduce`, `Allreduce`, `Scatter(v)`, `Gather(v)`, `Allgather`, `Barrier`) must be called by every rank. A tree broadcast takes $\lceil\log_2 p\rceil(\alpha + \beta n)$; the ring allreduce costs $2(p-1)\alpha + 2\tfrac{p-1}{p}\beta n$, best for large messages.
- Cost model: messages cost $\alpha + \beta n$, so send fewer, larger messages, and let the library choose collective algorithms.
:::
