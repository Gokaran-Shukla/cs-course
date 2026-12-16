---
title: "Caches and the memory hierarchy"
minutes: 110
objectives:
  - "Explain temporal and spatial locality and why a memory hierarchy works"
  - "Split an address into tag, index and offset, and trace accesses through direct-mapped and set-associative caches"
  - "Classify misses as compulsory, capacity or conflict, and compare write-through with write-back"
  - "Compute average memory access time for one and two cache levels"
  - "Rewrite loops (order, tiling) to improve hit rates, and measure the effect with a simulator"
---

Here are two C loops that add up the same 4,096 × 4,096 matrix of `int`s. They execute
exactly the same instructions, the same number of times:

```c
for (i = 0; i < N; i++)              for (j = 0; j < N; j++)
    for (j = 0; j < N; j++)              for (i = 0; i < N; i++)
        sum += a[i][j];                      sum += a[i][j];
```

On a typical laptop the left one runs in a few tens of milliseconds and the right one takes
several times longer. Nothing in the last two lessons explains this:
both loops have the same instruction count and the same pipeline behaviour. The difference is
in how they use **memory**, and specifically the **caches** that sit between the processor and
main memory. In this lesson you will learn how caches work, build a simulator, and use it to
predict which loop is fast before you run anything.

## The memory wall and the principle of locality

A modern processor core can start several instructions every nanosecond, but a read from main
memory (DRAM) takes around 60 to 100 nanoseconds. If every load went to DRAM, the processor
would spend almost all of its time waiting. This gap, which widened for decades as processors
sped up faster than memory, is called the **memory wall**.

The solution is a **memory hierarchy**: a few levels of small, fast memories in front of
large, slow ones. Typical figures for a recent desktop processor (orders of magnitude matter
here, not the exact values):

| Level | Typical size | Typical latency |
|---|---|---|
| Registers | about 100 words | under 1 cycle |
| L1 cache (per core) | 32-64 KB | about 4 cycles (1 ns) |
| L2 cache (per core) | 256 KB - 2 MB | about 12-15 cycles |
| L3 cache (shared) | 8-64 MB | about 40-60 cycles |
| Main memory (DRAM) | 8-64 GB | about 200-300 cycles (60-100 ns) |
| SSD | about 1 TB | tens of microseconds |
| Hard disk | several TB | several milliseconds |

Each level holds a subset of the data of the level below it. The hierarchy works because
real programs do not access memory at random. They show **locality**:

* **Temporal locality**: an address used now is likely to be used again soon (a loop counter,
  the top of the stack, a frequently called function's code).
* **Spatial locality**: addresses *near* one just used are likely to be used soon (the next
  element of an array, the next instruction).

A **cache** exploits both. It keeps recently used data (temporal) and, on every miss, fetches
not just the requested word but a whole **block** (also called a **cache line**) of
neighbouring bytes, typically 64 (spatial). When the data requested is in the cache, the
access is a **hit**; otherwise it is a **miss**, and the block is fetched from the next level,
taking the **miss penalty**. The fraction of accesses that hit is the **hit rate**; the rest
is the **miss rate**.

## Finding data: direct-mapped caches

A cache must answer, in about a nanosecond, "is the block containing address $A$ here, and
where?". The simplest design, a **direct-mapped** cache, allows each block of memory exactly one
place in the cache. The address is split into three fields:

```text
 address:  |        tag        |   index   |  offset  |
                                 log2(sets)  log2(block size)
```

* The **offset** selects the byte within the block. With 64-byte blocks it is the low 6 bits.
* The **index** selects the cache **line** (here, one line per set). With 64 lines it is the next
  6 bits.
* The **tag** is everything left. It is stored alongside the data and identifies *which* of
  the many memory blocks that share this index is currently there.

A lookup reads the line at the index, compares its stored tag with the address's tag, and
checks the line's **valid bit** (false when the line holds nothing yet). Equal tag and valid
bit means a hit. In hardware all of this happens in parallel in a single cycle.

Equivalently, in arithmetic: the block number is `addr // block_size`; the index is
`block_number % number_of_sets`; the tag is `block_number // number_of_sets`. Powers of two make
these divisions just a matter of picking bits.

:::example Tracing a tiny direct-mapped cache
**Problem.** A direct-mapped cache has 4 lines of 16 bytes (64 bytes in all). The processor
reads the byte addresses `0, 4, 16, 64, 0, 132, 68, 4` in that order. Which accesses hit?

**Plan.** For each address compute block = `addr // 16`, index = `block % 4`, tag = `block // 4`.
A hit needs the line at `index` to hold the same tag.

**Solve.**

| Address | Block | Index | Tag | Line before | Result |
|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | empty | miss (compulsory) |
| 4 | 0 | 0 | 0 | tag 0 | **hit** (spatial locality) |
| 16 | 1 | 1 | 0 | empty | miss |
| 64 | 4 | 0 | 1 | tag 0 | miss, evicts block 0 |
| 0 | 0 | 0 | 0 | tag 1 | miss, evicts block 4 |
| 132 | 8 | 0 | 2 | tag 0 | miss, evicts block 0 |
| 68 | 4 | 0 | 1 | tag 2 | miss |
| 4 | 0 | 0 | 0 | tag 1 | miss |

```python run
# ---- a configurable cache simulator (LRU replacement) ----
class Cache:
    def __init__(self, size, block, ways):
        assert size % (block * ways) == 0
        self.block, self.ways = block, ways
        self.nsets = size // (block * ways)
        self.sets = [[] for _ in range(self.nsets)]   # each set: tags, least recent first
        self.hits = self.misses = 0

    def split(self, addr):
        blk = addr // self.block
        return blk // self.nsets, blk % self.nsets, addr % self.block   # tag, index, offset

    def access(self, addr):
        tag, index, _ = self.split(addr)
        s = self.sets[index]
        if tag in s:
            s.remove(tag)
            s.append(tag)                  # now the most recently used
            self.hits += 1
            return True
        self.misses += 1
        if len(s) == self.ways:
            s.pop(0)                       # evict the least recently used
        s.append(tag)
        return False

    def hit_rate(self):
        return self.hits / max(1, self.hits + self.misses)

c = Cache(size=64, block=16, ways=1)
for a in (0, 4, 16, 64, 0, 132, 68, 4):
    tag, index, offset = c.split(a)
    print(f"addr {a:3}: tag {tag} index {index} offset {offset:2} ->",
          "hit" if c.access(a) else "miss")
print(f"hit rate {c.hit_rate():.0%}")
```

**Check.** One hit in eight. Blocks 0, 4 and 8 all map to line 0 and keep throwing each
other out, while lines 2 and 3 are never used. The cache is three-quarters empty, yet almost
every access misses. That is the weakness of direct mapping, and the next section's fix.
:::

## Associativity, replacement and the three kinds of miss

An **$n$-way set-associative** cache groups its lines into **sets** of $n$; the index selects a
set, and the block may live in any of the $n$ lines of that set. The hardware compares all $n$
tags at once. A direct-mapped cache is 1-way; a **fully associative** cache is one single set
containing every line, so any block can go anywhere. More ways means fewer collisions but more
comparators, more power and a slightly slower hit, so real L1 caches are typically 8- to
12-way and larger caches 16-way.

When a set is full, a miss must **evict** one block. The usual policy is **LRU** (least
recently used): throw out the block unused for longest, betting on temporal locality. True LRU
is expensive for many ways, so real hardware uses cheap approximations (pseudo-LRU); the
simulator below uses exact LRU.

Every miss falls into one of three classes, the **three Cs**:

1. **Compulsory** (cold) misses: the first access to a block can never hit. Bigger blocks
   reduce them, by bringing in more neighbours each time.
2. **Capacity** misses: the program's working set does not fit, so blocks are evicted and
   later needed again. Even a fully associative cache of the same size would miss. Only a
   bigger cache (or a smaller working set) helps.
3. **Conflict** misses: the data would fit, but too many blocks map to the same set. A fully
   associative cache of the same size would have hit. More associativity helps.

The simulator below implements any size, block size and associativity. It models only hits
and misses, not the data itself, which is all you need to measure behaviour.

```python run
# ---- a configurable cache simulator (LRU replacement) ----
class Cache:
    def __init__(self, size, block, ways):
        assert size % (block * ways) == 0
        self.block, self.ways = block, ways
        self.nsets = size // (block * ways)
        self.sets = [[] for _ in range(self.nsets)]   # each set: tags, least recent first
        self.hits = self.misses = 0

    def split(self, addr):
        blk = addr // self.block
        return blk // self.nsets, blk % self.nsets, addr % self.block   # tag, index, offset

    def access(self, addr):
        tag, index, _ = self.split(addr)
        s = self.sets[index]
        if tag in s:
            s.remove(tag)
            s.append(tag)                  # now the most recently used
            self.hits += 1
            return True
        self.misses += 1
        if len(s) == self.ways:
            s.pop(0)                       # evict the least recently used
        s.append(tag)
        return False

    def hit_rate(self):
        return self.hits / max(1, self.hits + self.misses)

trace = [0, 4, 16, 64, 0, 132, 68, 4]
for ways in (1, 2, 4):
    c = Cache(size=64, block=16, ways=ways)
    for a in trace:
        c.access(a)
    print(f"{ways}-way: {c.hits} hits, {c.misses} misses")
```

With 2 ways, blocks 0 and 4 can share a set, which saves one miss. But blocks 0, 4 and 8 all
want the same set, and two ways are not enough for three blocks. The 4-way cache here is fully
associative (one set of 4 lines): it holds all three at once, and only compulsory misses remain.

:::example Row order versus column order
**Problem.** A 64 × 64 matrix of 4-byte `int`s is stored in **row-major** order (as in C:
`a[i][j]` is at byte `4 * (64*i + j)`), so one row is 256 bytes. Predict the hit rate of
reading it row by row and column by column, with a 4 KB cache and 64-byte blocks, for a
direct-mapped, a 2-way and a fully associative cache. Then check with the simulator.

**Plan.** Think about which blocks each order touches, and where they map.

**Solve.**

1. **Row order** walks consecutive addresses. Each 64-byte block holds 16 `int`s: one
   compulsory miss, then 15 hits. Hit rate $15/16 = 93.75\%$, for any associativity.
2. **Column order** reads `a[0][j], a[1][j], ...`: addresses 256 bytes apart, each in a
   different block. Going down a column touches 64 blocks; the next column, `j + 1`, uses
   the *same* 64 blocks (the next `int` in each). So if those 64 blocks stay in the cache,
   15 out of every 16 accesses hit.
3. Do they stay? The cache has $4096 / 64 = 64$ lines: exactly enough, if the blocks can go
   anywhere (fully associative).
4. Direct-mapped: there are 64 sets; block number $4i$ for row $i$ (since 256 bytes = 4 blocks)
   maps to set $4i \bmod 64$, so only 16 of the 64 sets are used, and each is wanted by 4
   rows. Every access evicts a block that will be needed again: conflict misses everywhere.
5. 2-way: 32 sets, still only every 4th set used ($4i \bmod 32$ gives 8 distinct sets,
   16 lines for 64 blocks). Still thrashing.

```python run
# ---- a configurable cache simulator (LRU replacement) ----
class Cache:
    def __init__(self, size, block, ways):
        assert size % (block * ways) == 0
        self.block, self.ways = block, ways
        self.nsets = size // (block * ways)
        self.sets = [[] for _ in range(self.nsets)]   # each set: tags, least recent first
        self.hits = self.misses = 0

    def split(self, addr):
        blk = addr // self.block
        return blk // self.nsets, blk % self.nsets, addr % self.block   # tag, index, offset

    def access(self, addr):
        tag, index, _ = self.split(addr)
        s = self.sets[index]
        if tag in s:
            s.remove(tag)
            s.append(tag)                  # now the most recently used
            self.hits += 1
            return True
        self.misses += 1
        if len(s) == self.ways:
            s.pop(0)                       # evict the least recently used
        s.append(tag)
        return False

    def hit_rate(self):
        return self.hits / max(1, self.hits + self.misses)

N = 64
orders = {"row-by-row": [(i, j) for i in range(N) for j in range(N)],
          "column-by-column": [(i, j) for j in range(N) for i in range(N)]}
for name, order in orders.items():
    for ways in (1, 2, 64):
        c = Cache(size=4096, block=64, ways=ways)
        for i, j in order:
            c.access(4 * (N * i + j))
        print(f"{name:17} {ways:2}-way: hit rate {c.hit_rate():6.2%}")
```

**Check.** Row order: 93.75% everywhere. Column order: 0% for direct-mapped and 2-way, and
93.75% fully associative. The same data and the same cache size give opposite results: the
column traversal's misses are all conflict misses caused by the power-of-two row length.
Real programs meet this when an array dimension is a large power of two, and the classic fix
is to **pad** each row by a few elements so that columns spread over all the sets. (A real
4 KB-per-row matrix like the one in the introduction is far bigger than any L1 cache, so the
column loop misses on capacity as well.)
:::

## Writes: write-through and write-back

Reads are simple because the cache only holds copies. Writes must eventually reach memory,
and there are two policies:

* **Write-through**: every write updates both the cache and the next level. Simple, and memory
  is always up to date, but every store generates traffic. A **write buffer** lets the
  processor continue while the writes drain.
* **Write-back**: writes update only the cache, and the line is marked **dirty** (one extra bit
  per line). A dirty line is written to the next level only when it is evicted. Repeated writes
  to the same block cost one write-back instead of many. Almost all modern caches above the
  smallest embedded ones are write-back.

On a write *miss* there is a second choice. **Write-allocate** fetches the block into the cache
and then writes it (natural with write-back: the following writes to the same block will hit).
**No-write-allocate** sends the write straight to the next level without filling the cache
(common with write-through).

When several cores have private caches, a write-back cache creates a new problem: two cores can
hold different values for the same address. **Cache coherence** protocols such as MESI keep
them consistent by tracking which caches hold each line and invalidating stale copies. That is
a topic for the course's parallel computing module.

## Measuring the cost: average memory access time

The single number that summarises a cache is the **average memory access time**:

$$ \text{AMAT} = \text{hit time} + \text{miss rate} \times \text{miss penalty}. $$

With several levels, the miss penalty of one level is the AMAT of the next:

$$ \text{AMAT} = t_{L1} + m_{L1}\,\bigl(t_{L2} + m_{L2}\, t_{\text{mem}}\bigr), $$

where $m_{L2}$ is the **local** miss rate of L2: the fraction of the accesses *reaching* L2 that
miss there.

:::example Is an L2 cache worth it?
**Problem.** L1 hits in 1 cycle and misses 5% of the time. Main memory takes 100 cycles. Find
the AMAT without an L2, then with an L2 that hits in 10 cycles and has a local miss rate of 20%.
For a program where 30% of instructions are loads or stores, and instruction fetches always hit,
what does each mean for the CPI of a pipeline whose ideal CPI is 1, if every extra cycle of
memory time stalls it?

**Plan.** Apply the formula, then add (memory accesses per instruction) × (AMAT − 1) to the CPI
(the 1-cycle hit is already part of the pipeline's normal timing).

**Solve.**

```python run
def amat(hit, miss_rate, penalty):
    return hit + miss_rate * penalty

no_l2 = amat(1, 0.05, 100)
with_l2 = amat(1, 0.05, amat(10, 0.20, 100))
for name, t in (("no L2", no_l2), ("with L2", with_l2)):
    print(f"{name:8}: AMAT = {t:.2f} cycles, CPI = {1 + 0.30 * (t - 1):.2f}")
print(f"global L2 miss rate: {0.05 * 0.20:.1%} of all accesses go to memory")
```

1. Without L2: $1 + 0.05 \times 100 = 6$ cycles.
2. With L2: the L1 miss penalty is $10 + 0.2 \times 100 = 30$, so AMAT $= 1 + 0.05 \times 30 = 2.5$.
3. CPI: $1 + 0.3 \times 5 = 2.5$ without L2; $1 + 0.3 \times 1.5 = 1.45$ with it.

**Check.** The L2 cuts the program's run time by about 42% ($1.45 / 2.5 = 0.58$), although it
is ten times slower than L1, because only 1% of all accesses ($0.05 \times 0.2$, the **global**
miss rate) still go to memory. Notice also how a 5% miss rate more than doubled the CPI of an
otherwise perfect pipeline: on modern machines, memory behaviour often matters more than
instruction count.
:::

## Writing cache-friendly code

You rarely control the cache, but you always control the order of your accesses. Three habits
cover most situations:

1. **Walk memory in the order it is laid out.** In C and NumPy (by default) the last index
   varies fastest, so the innermost loop should run over the last index. (Fortran, MATLAB and
   Julia store column by column, so there it is the other way round.)
2. **Reuse data while it is in the cache: tiling.** When a computation must touch data in
   two orders at once (a transpose reads rows of one matrix and writes columns of another,
   matrix multiplication reads a row of one and a column of the other), split the matrices into
   small square **tiles** (blocks) that fit in the cache together, and finish all the work on
   one tile before moving on. This is called **blocking** or **tiling**.
3. **Keep what you use together.** If a loop reads only the `x` field of a million structs, an
   array of structs drags every other field into the cache too; a struct of arrays (one array
   per field) uses every byte of every block it fetches.

```python run
# ---- a configurable cache simulator (LRU replacement) ----
class Cache:
    def __init__(self, size, block, ways):
        assert size % (block * ways) == 0
        self.block, self.ways = block, ways
        self.nsets = size // (block * ways)
        self.sets = [[] for _ in range(self.nsets)]   # each set: tags, least recent first
        self.hits = self.misses = 0

    def split(self, addr):
        blk = addr // self.block
        return blk // self.nsets, blk % self.nsets, addr % self.block   # tag, index, offset

    def access(self, addr):
        tag, index, _ = self.split(addr)
        s = self.sets[index]
        if tag in s:
            s.remove(tag)
            s.append(tag)                  # now the most recently used
            self.hits += 1
            return True
        self.misses += 1
        if len(s) == self.ways:
            s.pop(0)                       # evict the least recently used
        s.append(tag)
        return False

    def hit_rate(self):
        return self.hits / max(1, self.hits + self.misses)

def transpose_hit_rate(order, n, cache):
    for i, j in order:
        cache.access(4 * (n * i + j))              # read  A[i][j]
        cache.access(4 * n * n + 4 * (n * j + i))  # write B[j][i]
    return cache.hit_rate()

n, t = 64, 8
naive = [(i, j) for i in range(n) for j in range(n)]
tiled = [(i, j) for ii in range(0, n, t) for jj in range(0, n, t)
         for i in range(ii, ii + t) for j in range(jj, jj + t)]
for name, order in (("naive", naive), (f"tiled {t}x{t}", tiled)):
    rate = transpose_hit_rate(order, n, Cache(size=2048, block=32, ways=2))
    print(f"{name:10}: hit rate {rate:.1%}")
```

On a 2 KB cache, tiling the transpose with 8 × 8 tiles roughly doubles the hit rate. Libraries
such as BLAS implementations (OpenBLAS, Intel MKL) and NumPy's matrix multiplication are tiled
for every level of the hierarchy at once, which is a large part of why they are so much faster
than a straightforward triple loop.

:::warning Common mistakes
1. **Mixing up bytes and words.** The offset counts bytes. A 64-byte block holds 16 `int`s, so
   an `int` array walk hits 15 times in 16, not 63 in 64.
2. **Forgetting associativity in the address split.** The index selects a *set*, so its width is
   $\log_2(\text{size} / (\text{block} \times \text{ways}))$, not $\log_2(\text{number of lines})$.
3. **Calling every repeated miss a capacity miss.** If a fully associative cache of the same
   size would have hit, it is a conflict miss, and the fix is different (associativity or
   padding, not a bigger cache).
4. **Adding miss rates across levels incorrectly.** In $t_{L1} + m_{L1}(t_{L2} + m_{L2} t_{mem})$,
   $m_{L2}$ is the *local* rate. Multiply local rates to get the global rate.
5. **Assuming a bigger block is always better.** Larger blocks cut compulsory misses but mean
   fewer blocks fit (more capacity and conflict misses) and a longer miss penalty.
6. **Benchmarking a cold cache.** The first run of a loop pays every compulsory miss; measure
   after a warm-up, or say that you measured a cold cache.
:::

:::quiz Quick check
- q: "A 32 KB, 8-way set-associative cache has 64-byte blocks and 32-bit addresses. How many bits are tag, index and offset?"
  options: ["20, 6, 6", "17, 9, 6", "21, 6, 5", "18, 8, 6"]
  answer: A
  solution: |
    1. Offset: 64-byte blocks need $\log_2 64 = 6$ bits.
    2. Sets: $32768 / (64 \times 8) = 64$ sets, so the index has 6 bits.
    3. Tag: $32 - 6 - 6 = 20$ bits.
    4. B computes the index from the number of lines (512) instead of sets; C uses a 32-byte block; D uses a wrong set count.
- q: "Which changes can reduce conflict misses? Select all that apply."
  type: multi
  options: ["Increasing associativity", "Padding array rows so their length is not a large power of two", "Prefetching every block earlier", "Making the cache fully associative"]
  answer: [A, B, D]
  solution: |
    1. Conflict misses come from too many live blocks mapping to one set.
    2. More ways (A), or full associativity (D, which by definition has no conflict misses), give each set more room.
    3. Padding (B) changes the addresses so the blocks spread over more sets.
    4. Prefetching (C) mainly hides compulsory and capacity misses; it can even add conflicts by bringing in extra blocks.
- q: "L1: 1 cycle hit time, 10% miss rate. L2: 8 cycles, 25% local miss rate. Memory: 120 cycles. What is the AMAT?"
  options: ["4.8 cycles", "39 cycles", "3.8 cycles", "4.0 cycles"]
  answer: A
  solution: |
    1. The L1 miss penalty is the time to get the data from L2 or beyond: $8 + 0.25 \times 120 = 38$ cycles.
    2. AMAT $= 1 + 0.10 \times 38 = 1 + 3.8 = 4.8$ cycles.
    3. C forgets to add the L1 hit time; D forgets the L2 hit time ($1 + 0.1 \times 30$); B adds all the times without weighting by the miss rates.
- q: "Why does a write-back cache usually generate less memory traffic than a write-through cache?"
  options: ["It never writes to memory", "It writes a block back once when it is evicted, however many times it was written while cached", "It writes only the bytes that changed", "It disables writes to dirty lines"]
  answer: B
  solution: |
    1. Write-through sends every store to the next level.
    2. Write-back marks the line dirty and writes the whole block once, on eviction; many stores to the same block cost one write-back.
    3. A is false (dirty data must reach memory eventually); C describes neither policy; D is nonsense.
:::

## Exercises

:::exercise [easy] Split an address
Write `split(addr, size, block, ways)` returning `(tag, index, offset)` for a cache of `size`
bytes with `block`-byte blocks and `ways`-way associativity (all powers of two).

```python starter
def split(addr, size, block, ways):
    # your code here
    pass
```

```python tests
assert split(0, 64, 16, 1) == (0, 0, 0)
assert split(132, 64, 16, 1) == (2, 0, 4)
assert split(0x12345678, 32 * 1024, 64, 8) == (0x12345678 >> 12, (0x12345678 >> 6) & 63, 0x38)
assert split(0x12345678, 32 * 1024, 64, 512)[1] == 0, "fully associative: one set, index 0"
assert split(1000, 256, 32, 2) == (7, 3, 8)
```

:::solution
```python
def split(addr, size, block, ways):
    nsets = size // (block * ways)
    blk = addr // block
    return blk // nsets, blk % nsets, addr % block
```
Dividing by the block size removes the offset; the remainder modulo the number of *sets* is the
index; what is left is the tag. With powers of two these are bit fields: for the 32 KB 8-way
cache, offset = bits 5-0, index = bits 11-6, tag = bits 31-12. Check the last test by hand:
$1000 = 31 \times 32 + 8$, so block 31 and offset 8; 4 sets, so index $31 \bmod 4 = 3$ and tag
$31 // 4 = 7$.
:::
:::

:::exercise [easy] Average memory access time
Write `amat(levels, memory)` where `levels` is a list of `(hit_time, local_miss_rate)` pairs from
L1 outwards and `memory` is the main memory access time. Return the AMAT.

```python starter
def amat(levels, memory):
    # your code here
    pass
```

```python tests
assert abs(amat([(1, 0.05)], 100) - 6.0) < 1e-9
assert abs(amat([(1, 0.05), (10, 0.20)], 100) - 2.5) < 1e-9
assert abs(amat([(1, 0.10), (8, 0.25)], 120) - 4.8) < 1e-9
assert abs(amat([(4, 0.1), (12, 0.5), (40, 0.4)], 250) - 12.2) < 1e-9
assert amat([], 100) == 100, "no cache at all"
```

:::hint
Work from the outside in: start with `t = memory`, then for each level from the last to the
first, `t = hit + miss_rate * t`.
:::

:::solution
```python
def amat(levels, memory):
    t = memory
    for hit, miss_rate in reversed(levels):
        t = hit + miss_rate * t
    return t
```
Each level's miss penalty is the AMAT of everything beyond it, so the formula nests from the
outside in. Check the third case: $8 + 0.25 \times 120 = 38$, then $1 + 0.1 \times 38 = 4.8$.
The fourth is a three-level hierarchy: $40 + 0.4 \times 250 = 140$, then
$12 + 0.5 \times 140 = 82$, then $4 + 0.1 \times 82 = 12.2$ cycles. With no cache at all,
the loop does nothing and every access costs the full memory time.
:::
:::

:::exercise [medium] A direct-mapped cache from scratch
Write `direct_mapped(trace, lines, block)` returning a string with one character per access,
`"H"` for a hit and `"M"` for a miss, for a direct-mapped cache with `lines` lines of `block`
bytes, initially empty.

```python starter
def direct_mapped(trace, lines, block):
    # your code here
    pass
```

```python tests
assert direct_mapped([0, 4, 16, 64, 0, 132, 68, 4], 4, 16) == "MHMMMMMM"
assert direct_mapped([0, 4, 8, 12, 16], 2, 16) == "MHHHM"
assert direct_mapped([], 4, 16) == ""
assert direct_mapped([0, 32, 0, 32], 2, 16) == "MMMM", "0 and 32 share line 0"
assert direct_mapped([0, 16, 0, 16], 2, 16) == "MMHH"
assert direct_mapped(list(range(0, 256, 4)) * 2, 16, 16) == ("MHHH" * 16) + ("H" * 64)
```

:::solution
```python
def direct_mapped(trace, lines, block):
    tags = [None] * lines              # None plays the part of the valid bit
    out = []
    for addr in trace:
        blk = addr // block
        index, tag = blk % lines, blk // lines
        if tags[index] == tag:
            out.append("H")
        else:
            out.append("M")
            tags[index] = tag
    return "".join(out)
```
A direct-mapped cache needs no replacement policy: there is only one place a block can go, so a
miss simply overwrites it. Storing `None` for an empty line is the software version of the valid
bit; without it, a cold line with tag 0 would wrongly hit address 0. The last test is a 256-byte
array in a 256-byte cache: the first pass misses once per block, and the second pass hits
every time because everything fits.
:::
:::

:::exercise [medium] Tile a transpose
Write `transpose_order(n)` returning a list of all `(i, j)` pairs with $0 \le i, j < n$, in the
order a transpose `B[j][i] = A[i][j]` should visit them. The tests simulate it for $n = 64$ on a
2 KB, 2-way cache with 32-byte blocks (each pair reads `A[i][j]` then writes `B[j][i]`; both
matrices of 4-byte `int`s, row-major, `B` right after `A`) and require a hit rate of at least 80%.
The naive row-by-row order reaches only about 44%.

```python starter
def transpose_order(n):
    return [(i, j) for i in range(n) for j in range(n)]    # naive: improve me
```

```python tests
# ---- a configurable cache simulator (LRU replacement) ----
class Cache:
    def __init__(self, size, block, ways):
        assert size % (block * ways) == 0
        self.block, self.ways = block, ways
        self.nsets = size // (block * ways)
        self.sets = [[] for _ in range(self.nsets)]   # each set: tags, least recent first
        self.hits = self.misses = 0

    def split(self, addr):
        blk = addr // self.block
        return blk // self.nsets, blk % self.nsets, addr % self.block   # tag, index, offset

    def access(self, addr):
        tag, index, _ = self.split(addr)
        s = self.sets[index]
        if tag in s:
            s.remove(tag)
            s.append(tag)                  # now the most recently used
            self.hits += 1
            return True
        self.misses += 1
        if len(s) == self.ways:
            s.pop(0)                       # evict the least recently used
        s.append(tag)
        return False

    def hit_rate(self):
        return self.hits / max(1, self.hits + self.misses)

n = 64
order = transpose_order(n)
assert len(order) == n * n and set(order) == {(i, j) for i in range(n) for j in range(n)}, \
    "visit every (i, j) exactly once"
c = Cache(size=2048, block=32, ways=2)
for i, j in order:
    c.access(4 * (n * i + j))
    c.access(4 * n * n + 4 * (n * j + i))
assert c.hit_rate() >= 0.80, f"hit rate {c.hit_rate():.1%}, need at least 80%"
```

:::hint
Visit the matrix tile by tile: two outer loops step `ii` and `jj` by a tile size `t`, two inner
loops run `i` from `ii` to `ii + t` and `j` from `jj` to `jj + t`. A tile of `A` and the
matching tile of `B` must both fit in 2 KB. With 32-byte blocks, a row of a tile of width 8 is
exactly one block. Try `t = 4`, `8` and `16` and see which works best.
:::

:::solution
```python
def transpose_order(n, t=8):
    return [(i, j)
            for ii in range(0, n, t) for jj in range(0, n, t)
            for i in range(ii, ii + t) for j in range(jj, jj + t)]
```
An 8 × 8 tile of `A` is 8 blocks (each tile row is 32 bytes), and the matching tile of `B` is
another 8 blocks: 16 of the cache's 64 lines. Within a tile every block is used 8 times before
the tile is left, so most accesses hit (about 85%). Tiles of 16 × 16 need $2 \times 16 \times 2 = 64$
blocks, the whole cache, and conflicts destroy the benefit (about 44% again): the best tile is
large enough to use whole blocks and small enough to fit with room to spare. Real libraries
choose tile sizes from the cache parameters, or by trying several (**autotuning**, as in the
ATLAS library).
:::
:::

:::exercise [hard] A write-back cache
Write a class `WBCache(size, block, ways)` modelling a write-back, write-allocate, LRU cache. It
has a method `access(addr, write=False)` returning `True` on a hit, and counters `hits`,
`misses` and `writebacks` (evictions of dirty blocks). A method `flush()` writes back every dirty
block, adds them to `writebacks`, marks them clean and returns how many there were.

```python starter
class WBCache:
    def __init__(self, size, block, ways):
        self.hits = self.misses = self.writebacks = 0
        # your code here

    def access(self, addr, write=False):
        pass

    def flush(self):
        pass
```

```python tests
c = WBCache(128, 32, 1)
for a, w in [(0, True), (128, False), (0, False), (4, True), (256, True), (0, False)]:
    c.access(a, w)
assert (c.hits, c.misses, c.writebacks) == (1, 5, 3), (c.hits, c.misses, c.writebacks)
assert c.flush() == 0

c = WBCache(256, 32, 2)
for i in range(64):
    c.access(4 * i, True)            # write 256 bytes: fills the cache exactly
for i in range(64):
    assert c.access(4 * i), "everything fits: second pass must hit"
assert (c.hits, c.misses, c.writebacks) == (120, 8, 0)
assert c.flush() == 8 and c.writebacks == 8 and c.flush() == 0

import random
random.seed(3)
c = WBCache(512, 32, 2)
for _ in range(3000):
    c.access(random.randrange(0, 2048, 4), random.random() < 0.3)
assert (c.hits, c.misses, c.writebacks) == (733, 2267, 789), (c.hits, c.misses, c.writebacks)
assert c.flush() == 4
```

:::hint
Store each set as a list of `[tag, dirty]` entries, least recently used first. On a hit, move
the entry to the end and set `dirty` if this is a write. On a miss, if the set is full pop the
first entry and count a write-back if it was dirty; then append `[tag, write]`.
:::

:::solution
```python
class WBCache:
    """Write-back, write-allocate, LRU. Counts memory traffic in blocks."""
    def __init__(self, size, block, ways):
        self.block, self.ways = block, ways
        self.nsets = size // (block * ways)
        self.sets = [[] for _ in range(self.nsets)]   # entries [tag, dirty], LRU first
        self.hits = self.misses = self.writebacks = 0

    def access(self, addr, write=False):
        blk = addr // self.block
        s, tag = self.sets[blk % self.nsets], blk // self.nsets
        for e in s:
            if e[0] == tag:
                s.remove(e)
                s.append(e)
                e[1] = e[1] or write
                self.hits += 1
                return True
        self.misses += 1
        if len(s) == self.ways:
            old = s.pop(0)
            if old[1]:
                self.writebacks += 1         # dirty victim goes back to memory
        s.append([tag, write])               # write-allocate: fetch, then write
        return False

    def flush(self):
        n = sum(e[1] for s in self.sets for e in s)
        self.writebacks += n
        for s in self.sets:
            for e in s:
                e[1] = False
        return n
```
The dirty bit is the only extra state a write-back cache needs. Trace the first test: the write
to 0 makes line 0 dirty; reading 128 (same line) evicts it (write-back 1); reading 0 brings it
back clean; writing 4 hits and dirties it; writing 256 evicts it (write-back 2) and is itself
dirty; reading 0 evicts 256 (write-back 3). A write-through cache would have sent all three
writes to memory as they happened; here the three write-backs happen to equal them, but in the
second test 64 writes become just 8 block write-backs, at flush time.
:::
:::

:::exercise [hard] The three Cs
Write `classify(trace, size, block, ways)` returning a dictionary with the counts `"hit"`,
`"compulsory"`, `"capacity"` and `"conflict"` for an LRU cache. A miss is **compulsory** if the
block was never accessed before; otherwise **capacity** if a fully associative LRU cache of the
same size would also miss; otherwise **conflict**.

```python starter
def classify(trace, size, block, ways):
    counts = {"hit": 0, "compulsory": 0, "capacity": 0, "conflict": 0}
    # your code here
    return counts
```

```python tests
assert classify([0, 64, 0, 128, 0], 128, 64, 1) == {"hit": 1, "compulsory": 3, "capacity": 0, "conflict": 1}
assert classify([0, 256, 0, 256], 256, 64, 1) == {"hit": 0, "compulsory": 2, "capacity": 0, "conflict": 2}
assert classify([0, 64, 128, 192, 256, 0], 256, 64, 4) == {"hit": 0, "compulsory": 5, "capacity": 1, "conflict": 0}
N = 32
col = [4 * (i * N + j) for j in range(N) for i in range(N)]
assert classify(col, 1024, 32, 1) == {"hit": 0, "compulsory": 128, "capacity": 0, "conflict": 896}
assert classify(col, 1024, 32, 32) == {"hit": 896, "compulsory": 128, "capacity": 0, "conflict": 0}
row = [4 * (i * N + j) for i in range(N) for j in range(N)]
assert classify(row + row, 1024, 32, 1) == {"hit": 1792, "compulsory": 128, "capacity": 128, "conflict": 0}
import random
random.seed(7)
tr = [random.randrange(0, 4096, 4) for _ in range(2000)]
assert classify(tr, 512, 32, 2) == {"hit": 255, "compulsory": 128, "capacity": 1557, "conflict": 60}
```

:::hint
Run two caches side by side on the same trace: the real one, and a fully associative one with
`size // block` lines (one set). Keep a set of block numbers seen so far. For each access, update
both caches, then decide the category from "real hit?", "seen before?" and "fully associative
hit?" in that order.
:::

:::solution
```python
def classify(trace, size, block, ways):
    def make(nsets, w): return {"nsets": nsets, "ways": w, "sets": [[] for _ in range(nsets)]}
    def access(c, blk):
        s = c["sets"][blk % c["nsets"]]
        tag = blk // c["nsets"]
        if tag in s:
            s.remove(tag); s.append(tag); return True
        if len(s) == c["ways"]: s.pop(0)
        s.append(tag); return False
    real = make(size // (block * ways), ways)
    full = make(1, size // block)                    # fully associative, same size
    seen, counts = set(), {"hit": 0, "compulsory": 0, "capacity": 0, "conflict": 0}
    for addr in trace:
        blk = addr // block
        hit_real, hit_full = access(real, blk), access(full, blk)
        if hit_real:              counts["hit"] += 1
        elif blk not in seen:     counts["compulsory"] += 1
        elif not hit_full:        counts["capacity"] += 1
        else:                     counts["conflict"] += 1
        seen.add(blk)
    return counts
```
Both caches must see *every* access, hits included, or their LRU orders drift apart. The
column-order trace shows the classification at work: a 1 KB direct-mapped cache misses every
time, but 896 of those misses are conflicts, because a fully associative 1 KB cache would hit
them all. The repeated row walk of a 4 KB matrix through a 1 KB cache is the opposite: its 128
second-pass misses are capacity misses, and no associativity would save them. One caveat: LRU
is not an optimal policy, so now and then the set-associative cache hits where the fully
associative one would miss. Such accesses simply count as hits; the three Cs are a diagnostic
that tells you which remedy to try, not an exact law.
:::
:::

:::summary
- Programs show temporal and spatial locality, so a hierarchy of small fast caches in front of large slow memory gives most accesses the speed of the cache.
- A cache stores blocks (lines); an address splits into tag, index (selects a set) and offset; a hit needs a valid line in the set with a matching tag.
- Direct-mapped caches give each block one place; $n$-way set-associative caches give it $n$; LRU chooses the victim on a miss.
- Misses are compulsory (first touch), capacity (working set too big) or conflict (too many blocks in one set).
- Write-back caches mark lines dirty and write them on eviction; write-through caches write every store to the next level.
- AMAT $= t_{hit} + m \times \text{penalty}$, nested across levels with local miss rates; small miss rates can still dominate CPI.
- Cache-friendly code walks memory in layout order, tiles computations that use data in two orders, and keeps hot data together.
:::
