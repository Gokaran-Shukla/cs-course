---
title: "Virtual memory"
minutes: 100
objectives:
  - "Explain what virtual memory provides: isolation, a private address space per process, sharing and demand paging"
  - "Translate a virtual address with a single-level and a two-level (RISC-V Sv32) page table, including permission checks and page faults"
  - "Explain why multi-level page tables save memory, and compute page-table sizes"
  - "Describe the TLB, compute TLB reach and the cost of TLB misses"
  - "Simulate page replacement with the clock algorithm and estimate the cost of page faults"
---

Run the same program twice at the same time, and print the address of a global variable in
each: on most systems both print *the same address*, yet each copy changes its variable without
disturbing the other. A buggy program that writes through a wild pointer crashes with a
"segmentation fault" instead of overwriting your browser's memory. A 4 GB process can start on
a machine with 2 GB free. All three are the work of **virtual memory**: every address your
program uses is a *virtual* address, which hardware translates, on every single load, store and
instruction fetch, into a *physical* address in RAM. This lesson shows how that translation
works, how it can be fast enough to do billions of times a second, and what happens when it
fails.

## Virtual and physical addresses

Each process gets its own **virtual address space**: on 32-bit RISC-V, $2^{32}$ bytes numbered
from 0, laid out the same way for every program (code near the bottom, heap above it, stack near
the top). The physical memory is shared by all processes and the operating system. Between
them sits the **memory management unit** (MMU), hardware that translates each **virtual
address** (VA) into a **physical address** (PA) using tables set up by the operating system.

Translation gives the operating system four powers:

1. **Isolation.** A process can only reach the physical memory its tables map. Another
   process's memory simply has no virtual address in its space.
2. **A private, uniform address space.** Every program can be linked to run at the same
   addresses, wherever its memory actually is.
3. **Sharing.** Two processes' tables can map the same physical page, for shared libraries
   (one copy of the C library in RAM for every program using it) or shared memory.
4. **Demand paging.** A virtual page need not be in RAM at all. The OS can leave it on disk
   until it is first used, or move it out when memory is short, and the program never knows.

Memory is translated in fixed-size chunks called **pages**: 4 KB on RISC-V (and on x86 and
most ARM systems). A virtual page maps to a physical **frame** (or **physical page**) of the
same size. The low 12 bits of an address, the **page offset**, pass through translation
unchanged; only the upper bits, the **virtual page number** (VPN), are translated into a
**physical page number** (PPN):

```text
virtual address (32 bits):   |   VPN (20 bits)   | offset (12) |
                                       | translate        | copy
physical address:            |   PPN (22 bits)   | offset (12) |
```

(Sv32 physical page numbers have 22 bits, so physical addresses have 34 bits: a 32-bit
RISC-V system can have up to 16 GB of RAM, though each process sees at most 4 GB.)

## Page tables

The mapping is stored in memory, in a **page table**: conceptually an array indexed by VPN
whose entries, **page table entries** (PTEs), each hold a PPN and some flag bits. In RISC-V
Sv32 a PTE is one 32-bit word:

```text
 31                 20 19              10 9   8 7 6 5 4 3 2 1 0
+---------------------+------------------+-----+-+-+-+-+-+-+-+-+
|       PPN[1]        |      PPN[0]      | RSW |D|A|G|U|X|W|R|V|
+---------------------+------------------+-----+-+-+-+-+-+-+-+-+
```

| Bit | Name | Meaning |
|---|---|---|
| V | valid | the entry is in use; if 0, any access through it is a **page fault** |
| R, W, X | read, write, execute | what accesses are allowed |
| U | user | the page is accessible in user mode (the kernel's own pages have U = 0) |
| G | global | the mapping exists in every address space (used for kernel pages) |
| A | accessed | set when the page is used (the OS reads it to choose pages to evict) |
| D | dirty | set when the page is written (a dirty page must be saved before eviction) |

When a translation fails (no valid entry, or the access is not permitted), the MMU raises a
**page fault**, an exception that jumps into the operating system. The OS then decides: if the
page is legitimately part of the process but not in RAM, it loads it and retries the
instruction (the program never notices); if the access is illegal, it kills the process
(on Unix, with the signal `SIGSEGV`, the "segmentation fault").

A single flat table has a problem. With 20-bit VPNs it needs $2^{20}$ entries of 4 bytes:
**4 MB per process**, almost all describing unused addresses. With 64-bit addresses a flat table
would be absurdly large. The fix is to make the page table itself a tree.

## Multi-level page tables: RISC-V Sv32

**Sv32**, the virtual memory scheme of 32-bit RISC-V, splits the VPN into two 10-bit halves:

```text
virtual address:  | VPN[1] (10) | VPN[0] (10) | offset (12) |
```

The **root** page table has $2^{10} = 1024$ entries (exactly one 4 KB page) indexed by
`VPN[1]`. Each valid root entry points to a second-level table, also one page, indexed by
`VPN[0]`, whose entries map the actual pages. A special register, **`satp`** (supervisor address
translation and protection), holds the root table's PPN; switching processes means writing
a new value into `satp`.

The **page-table walk** that the MMU performs is:

1. Read the root PTE at `satp.PPN * 4096 + VPN[1] * 4`.
2. If it is invalid (`V = 0`, or `W = 1` with `R = 0`, a reserved combination), page fault.
3. If it has `R` or `X` set, it is a **leaf**: it maps a whole 4 MB **megapage** directly.
   (Its PPN[0] must be zero, so the megapage is aligned.)
4. Otherwise it points to the next table: read the PTE at `PPN * 4096 + VPN[0] * 4`, check it
   the same way; it must be a leaf.
5. Check the leaf's permissions against the access; if allowed, the physical address is
   `leaf.PPN * 4096 + offset`.

Why does this save memory? A table that would describe only unused addresses is simply not
allocated: its root entry is invalid. A small process with code, data and stack in three
different 4 MB regions needs the root table plus three second-level tables: 16 KB instead of
4 MB. The 64-bit RISC-V schemes **Sv39** and **Sv48** use the same idea with three and four
levels of 9-bit indices; x86-64 and ARMv8 use four levels too (five on the newest x86 chips).

The model below implements the Sv32 walk on a dictionary that plays the part of physical memory
(physical byte address to 32-bit word), with a helper that maps pages.

```python run
# ---- Sv32 virtual memory: page table entries, a page-table walk, a helper to map pages ----
V, R, W, X, U, G, A, D = (1 << i for i in range(8))      # PTE flag bits 0..7
PAGE = 4096

class PageFault(Exception):
    pass

def make_pte(ppn, flags):
    return ppn << 10 | flags

def walk(mem, root_ppn, va, access="r", verbose=False):
    """Translate a 32-bit virtual address. mem maps physical byte address -> 32-bit word.
    access is 'r', 'w' or 'x'. User mode: every leaf must have U set."""
    vpn = [(va >> 12) & 0x3FF, (va >> 22) & 0x3FF]       # vpn[0], vpn[1]
    offset = va & 0xFFF
    table = root_ppn * PAGE
    for level in (1, 0):
        pte_addr = table + 4 * vpn[level]
        pte = mem.get(pte_addr, 0)
        if verbose:
            print(f"  level {level}: read PTE at {pte_addr:#010x} = {pte:#010x}")
        if not pte & V or (pte & W and not pte & R):
            raise PageFault(f"invalid PTE at level {level} for va {va:#010x}")
        if pte & (R | X):                                  # a leaf
            need = {"r": R, "w": W, "x": X}[access]
            if not pte & need or not pte & U:
                raise PageFault(f"permission denied ({access}) for va {va:#010x}")
            ppn = pte >> 10
            if level == 1:                                 # 4 MB megapage
                if ppn & 0x3FF:
                    raise PageFault("misaligned megapage")
                return (ppn >> 10) << 22 | vpn[0] << 12 | offset
            return ppn << 12 | offset
        table = (pte >> 10) * PAGE                         # next level
    raise PageFault(f"no leaf found for va {va:#010x}")

def map_page(mem, root_ppn, va, ppn, flags, next_free):
    """Map the 4 KB page containing va to physical page ppn. next_free is a one-element list
    holding the next unused physical page number, used for new second-level tables."""
    root_entry = root_ppn * PAGE + 4 * ((va >> 22) & 0x3FF)
    if not mem.get(root_entry, 0) & V:
        mem[root_entry] = make_pte(next_free[0], V)        # pointer to a new table
        next_free[0] += 1
    table = (mem[root_entry] >> 10) * PAGE
    mem[table + 4 * ((va >> 12) & 0x3FF)] = make_pte(ppn, flags | V)

mem, root, free = {}, 0x100, [0x101]       # root table in physical page 0x100
map_page(mem, root, 0x00010000, 0x200, R | X | U, free)   # code
map_page(mem, root, 0x10000000, 0x300, R | W | U, free)   # data
map_page(mem, root, 0x7FFFF000, 0x400, R | W | U, free)   # stack
print("page tables in use:", free[0] - root, "pages =", 4 * (free[0] - root), "KB\n")

for va, access in ((0x00010ABC, "x"), (0x10000010, "w"), (0x7FFFFFF0, "w"),
                   (0x00010000, "w"), (0x20000000, "r")):
    print(f"{access} {va:#010x}:")
    try:
        print(f"  -> physical {walk(mem, root, va, access, verbose=True):#011x}")
    except PageFault as e:
        print("  -> PAGE FAULT:", e)
```

The write to the code page faults even though the page is mapped: its PTE lacks `W`. That is
how operating systems make code read-only, and why modern systems can refuse to execute data
pages (no `X`), which blocks a whole family of attacks that inject code into a buffer.

:::example A page-table walk by hand
**Problem.** `satp` holds root PPN `0x100`. Translate the virtual address `0x10000010` for a
write, step by step, using the tables built in the code above.

**Plan.** Split the address into `VPN[1]`, `VPN[0]` and offset, then follow the walk.

**Solve.**

1. `0x10000010` in binary: the top 10 bits are `0001000000` = `0x040`; the next 10 are all
   zero, `VPN[0] = 0`; the offset is `0x010`.
2. Root PTE address: $0x100 \times 4096 + 0x040 \times 4 = 0x100000 + 0x100 = 0x100100$.
   The model stored `0x00040801` there: flags `0x001` (only V) and PPN `0x00040801 >> 10 = 0x102`.
   Not a leaf (no R, no X), so it points to the table in physical page `0x102`.
3. Second-level PTE address: $0x102 \times 4096 + 0 \times 4 = 0x102000$. The PTE is
   `0x000C0017`: flags `0x17` = V, R, W, U, and PPN `0x300`. A leaf.
4. The access is a write: `W` is set and so is `U` (user mode). Allowed.
5. Physical address: $0x300 \times 4096 + 0x010 = 0x300010$.

**Check.** The verbose trace above printed exactly these two PTE reads and the result
`0x300010`. Notice the cost: **two extra memory reads** for every translation. Without a cache
for translations, every load would become three memory accesses. That is what the next section
fixes.
:::

## The TLB: caching translations

The **translation lookaside buffer** (TLB) is a small cache of recent translations: VPN to PPN
plus the permission bits. It is checked on every access, in parallel with (or just before) the
L1 cache. A **TLB hit** costs nothing extra; a **TLB miss** triggers the page-table walk (done by
hardware on RISC-V, x86 and ARM; by an OS trap handler on some older designs) and fills the TLB.

TLBs are small (typically 32 to 128 entries at the first level, often fully associative, and a
second level of one to two thousand entries), but they work because one entry covers a whole
page: walking through an array of `int`s touches the same page 1,024 times in a row. The
memory a TLB can map without missing is its **TLB reach**:

$$ \text{TLB reach} = \text{entries} \times \text{page size}. $$

64 entries × 4 KB = 256 KB: smaller than a typical L2 cache. Programs with large, scattered
working sets (databases, big graphs, scientific codes) suffer frequent TLB misses. The cure is
**huge pages** (Sv32's 4 MB megapages; 2 MB and 1 GB pages on x86-64 and Sv39): one entry then
covers hundreds of times more memory.

The TLB holds translations for one address space, so a context switch must make the old ones
unusable. Flushing the TLB on every switch is simple but makes every new time slice start with a
burst of misses. Instead, modern TLBs tag entries with an **address space identifier** (ASID;
on RISC-V it is a field of `satp`), so entries of different processes can coexist.

```python run
class TLB:
    def __init__(self, entries, page=4096):
        self.entries, self.page, self.lru = entries, page, []
        self.hits = self.misses = 0
    def access(self, va):
        vpn = va // self.page
        if vpn in self.lru:
            self.lru.remove(vpn); self.hits += 1
        else:
            self.misses += 1
            if len(self.lru) == self.entries:
                self.lru.pop(0)
        self.lru.append(vpn)

MB = 1 << 20
def run(addresses, page=4096):
    t = TLB(64, page)
    for a in addresses:
        t.access(a)
    return t.misses / (t.hits + t.misses)

seq = range(0, 1 * MB, 4)                   # every int of a 1 MB array, in order
stride = [p * 4096 for _ in range(4) for p in range(256)]  # one int per page, 4 passes
print(f"sequential 1 MB:        miss rate {run(seq):.4%}")
print(f"page stride, 1 MB x4:   miss rate {run(stride):.1%}  (256 pages, 64 entries)")
print(f"page stride, 4 MB pages: miss rate {run(stride, page=4 * MB):.1%}")
print(f"TLB reach: {64 * 4096 // 1024} KB with 4 KB pages, {64 * 4} MB with 4 MB pages")
```

The sequential walk misses once per page (1 in 1,024 accesses). The strided walk touches 256
pages in a loop through a 64-entry LRU TLB and misses *every* time, as an LRU cache always does on
a loop slightly bigger than itself. With 4 MB pages the same 1 MB fits in one entry.

:::example What do TLB misses and page faults cost?
**Problem.** (a) A memory access takes 100 ns when its translation hits in the TLB. A TLB miss
needs a two-level walk, each PTE read costing 100 ns. What is the average access time if 99% of
accesses hit the TLB? (b) A page fault that must read the page from an SSD costs 50 µs, and from
a hard disk 8 ms. For each, what page-fault rate keeps the slowdown under 10%?

**Plan.** (a) average = hit time + miss rate × walk cost. (b) average
$= (1 - p) \cdot 100 + p \cdot t_{\text{fault}}$; require it to be below 110 ns and solve for $p$.

**Solve.**

```python run
mem_ns = 100
avg = mem_ns + 0.01 * 2 * mem_ns
print(f"(a) average access with 1% TLB misses: {avg:.0f} ns ({avg / mem_ns - 1:.0%} slower)")
for device, fault_ns in (("SSD", 50_000), ("hard disk", 8_000_000)):
    p = (1.10 * mem_ns - mem_ns) / (fault_ns - mem_ns)
    print(f"(b) {device:9}: fault rate below {p:.2e}, i.e. at most one fault per "
          f"{1 / p:,.0f} accesses")
```

1. (a) $100 + 0.01 \times 2 \times 100 = 102$ ns: TLB misses cost only 2%. (In practice page-table
   entries are themselves cached in L1 and L2, so walks are often much cheaper than this.)
2. (b) $(1-p) \cdot 100 + p \cdot t \le 110$ gives $p \le 10 / (t - 100)$. For the SSD,
   $p \le 2 \times 10^{-4}$: about one fault in 5,000 accesses. For the disk, $p \le 1.25 \times 10^{-6}$:
   about one fault in 800,000 accesses.

**Check.** The TLB makes translation almost free, but page faults are in a different league: a
single disk fault costs as much as 80,000 memory accesses. A program whose working set does
not fit in RAM and keeps faulting runs thousands of times slower; this collapse is called
**thrashing**, and it is why a computer that starts swapping heavily seems to freeze.
:::

## Page faults and page replacement

When memory is full and a new page is needed, the OS must choose a **victim** frame to free,
writing it to disk first if its D bit says it is dirty. The ideal victim is the page used furthest
in the future (Belady's optimal algorithm), which is impossible to know. **LRU** is a good
approximation, but tracking the exact order of millions of pages on every access is too
expensive. So operating systems use the **clock** (or **second-chance**) algorithm, which
needs only the A bit that the hardware sets:

1. Arrange the frames in a circle, with a "hand" pointing at one.
2. On a fault, look at the frame under the hand. If its A bit (here called the *use* bit) is
   1, clear it and advance the hand: the page gets a second chance. Repeat.
3. When the hand reaches a frame whose bit is 0, that page has not been used since the hand
   last passed: evict it, load the new page there (bit set to 1), and advance the hand.

Pages in active use keep getting their bit set again and survive; idle pages are found within
one turn of the hand. Real kernels (Linux's active and inactive lists, for example) are
elaborations of the same idea. One surprise worth knowing: with the simplest policy, FIFO, giving
a program *more* frames can *increase* its faults on some reference strings (**Belady's
anomaly**); LRU never does this.

:::aside Where the cache fits
On every access the processor needs both a translation and a cache lookup. If the L1 cache used
physical addresses only, every access would wait for the TLB first. Most L1 caches are
therefore **virtually indexed, physically tagged** (VIPT): the set index comes from the page
offset bits, which translation does not change, so the cache and the TLB are looked up at the
same time, and the physical tag from the TLB is compared at the end. This only works if
index plus offset fit within the 12 page-offset bits, which is one reason L1 caches are often
32 to 48 KB with 8 to 12 ways: $32\,\text{KB} / 8 \text{ ways} = 4\,\text{KB}$ per way, exactly
one page.
:::

:::warning Common mistakes
1. **Translating the offset.** Only the page number is translated; the low 12 bits are copied
   unchanged.
2. **Mixing up the two VPN halves.** In Sv32, `VPN[1]` (bits 31-22) indexes the *root* table and
   `VPN[0]` (bits 21-12) the second level. And PTE addresses are `table + 4 * index`: entries are
   4 bytes.
3. **Treating every valid root PTE as a pointer.** A root PTE with R or X set is a leaf mapping
   a 4 MB megapage; only V-only entries point to another table.
4. **Thinking a mapped page is always accessible.** Permissions (R, W, X, U) are checked on every
   access; a write to a read-only page faults even though the page is mapped.
5. **Confusing TLB misses with page faults.** A TLB miss is handled by a quick walk of tables
   that are in memory; a page fault means the walk failed, and the OS must step in. One costs
   tens of nanoseconds, the other microseconds to milliseconds.
6. **Forgetting that the page tables themselves use memory**, and that a single flat table for
   a 32-bit space is 4 MB per process.
:::

:::quiz Quick check
- q: "In Sv32, which bits of the virtual address `0x12345678` form `VPN[1]`, `VPN[0]` and the offset?"
  options: ["`0x048`, `0x345`, `0x678`", "`0x123`, `0x456`, `0x78`", "`0x048`, `0x0D1`, `0x678`", "`0x12345`, `0x678`, none"]
  answer: A
  solution: |
    1. The offset is the low 12 bits: `0x678`.
    2. `VPN[0]` is bits 21-12: `(0x12345678 >> 12) & 0x3FF` = `0x12345 & 0x3FF` = `0x345`.
    3. `VPN[1]` is bits 31-22: `0x12345678 >> 22` = `0x048`.
    4. B splits on hex digits instead of bits; C miscomputes `VPN[0]`; D is a single-level split.
- q: "A process uses three 4 KB pages, at virtual addresses in three different 4 MB regions. How much memory do its Sv32 page tables use?"
  options: ["4 KB", "12 KB", "16 KB", "4 MB"]
  answer: C
  solution: |
    1. The root table is always one 4 KB page.
    2. Each 4 MB region needing a mapping needs its own second-level table: three tables of 4 KB.
    3. Total $4 + 3 \times 4 = 16$ KB.
    4. A forgets the second level; B forgets the root; D is the cost of a flat table.
- q: "Which of these can cause a page fault? Select all that apply."
  type: multi
  options: ["Writing to a page whose PTE has V = 1, R = 1, W = 0", "Reading an address whose root PTE has V = 0", "A TLB miss on a page whose PTEs are valid and allow the access", "Executing code on a page whose leaf PTE has X = 0"]
  answer: [A, B, D]
  solution: |
    1. A: the page is mapped but not writable: a permission fault.
    2. B: the walk finds no valid entry: a fault.
    3. C: a TLB miss just triggers a walk, which succeeds; no fault.
    4. D: fetching instructions needs X: a fault. This is how "no-execute" protection works.
- q: "A TLB has 64 entries and pages are 4 KB. A program loops repeatedly over a 1 MB array, touching one word per page. Roughly what TLB miss rate does it get with LRU replacement?"
  options: ["About 0%", "About 25%", "About 100%", "About 6%"]
  answer: C
  solution: |
    1. The loop touches $1\,\text{MB} / 4\,\text{KB} = 256$ distinct pages in order, over and over.
    2. The TLB reach is $64 \times 4\,\text{KB} = 256$ KB, a quarter of what is needed.
    3. With LRU, each page has been evicted (by the 64 pages touched after it) by the time the loop comes back: every access misses.
    4. B assumes a quarter of the pages always stay; LRU keeps the *most recent* ones, which are exactly the ones not needed next.
:::

## Exercises

:::exercise [easy] Split a virtual address
Write `split_va(va)` returning `(vpn1, vpn0, offset)` for an Sv32 virtual address.

```python starter
def split_va(va):
    # your code here
    pass
```

```python tests
assert split_va(0x12345678) == (0x048, 0x345, 0x678)
assert split_va(0) == (0, 0, 0)
assert split_va(0xFFFFFFFF) == (0x3FF, 0x3FF, 0xFFF)
assert split_va(0x10000010) == (0x040, 0, 0x010)
assert split_va(0x00401000) == (1, 1, 0)
```

:::solution
```python
def split_va(va):
    return (va >> 22) & 0x3FF, (va >> 12) & 0x3FF, va & 0xFFF
```
Shift the field down to bit 0, then mask to its width: 10 bits (`0x3FF`) for each VPN half, 12
(`0xFFF`) for the offset. `0x00401000` is $4\,\text{MB} + 4\,\text{KB}$: the second page of the
second 4 MB region, so both halves are 1.
:::
:::

:::exercise [easy] How big are the page tables?
Write `table_bytes(vpns)` returning the bytes of Sv32 page tables needed to map the given set of
20-bit virtual page numbers: one 4 KB root table (always, even for an empty set) plus one 4 KB
second-level table for each distinct `VPN[1]` (the top 10 bits of a 20-bit VPN). Also write
`flat_bytes()` returning the size of a single-level table with 4-byte entries.

```python starter
def table_bytes(vpns):
    pass

def flat_bytes():
    pass
```

```python tests
assert table_bytes(set()) == 4096
assert table_bytes({0x00010}) == 8192
assert table_bytes({0x00010, 0x00011, 0x003FF}) == 8192, "same 4 MB region"
assert table_bytes({0x00010, 0x10000, 0x7FFFF}) == 16384
assert table_bytes(set(range(0, 1 << 20, 1 << 10))) == 4096 * 1025, "one page in every region"
assert flat_bytes() == 4 * 1024 * 1024
```

:::solution
```python
def table_bytes(vpns):
    return 4096 * (1 + len({v >> 10 for v in vpns}))

def flat_bytes():
    return (1 << 20) * 4
```
A 20-bit VPN's top 10 bits are `VPN[1]`, the root index. Pages in the same 4 MB region share one
second-level table. The worst case, one page in each of the 1,024 regions, needs $1025 \times 4$
KB, slightly *more* than a flat table: multi-level tables win only because real address spaces
are sparse and clustered.
:::
:::

:::exercise [medium] Translate with a single-level table
A tiny system has a single-level page table stored as a dictionary from VPN to `(ppn, perms)`,
where `perms` is a string containing any of `"r"`, `"w"`, `"x"`. Pages are 4 KB. Write
`translate(va, table, access)` returning the physical address, or raising the provided
`PageFault` exception if the VPN is not in the table or `access` (one of `"r"`, `"w"`, `"x"`)
is not in its `perms`.

```python starter
class PageFault(Exception):
    pass

def translate(va, table, access):
    # your code here
    pass
```

```python tests
table = {0x10: (0x200, "rx"), 0x11: (0x201, "rw"), 0x7FFFF: (0x5, "rw")}
assert translate(0x10ABC, table, "x") == 0x200ABC
assert translate(0x11004, table, "w") == 0x201004
assert translate(0x7FFFFFFC, table, "r") == 0x5FFC
for va, acc in ((0x10ABC, "w"), (0x12000, "r"), (0x11000, "x"), (0, "r")):
    try:
        translate(va, table, acc)
    except PageFault:
        pass
    else:
        assert False, f"{va:#x} with {acc!r} should fault"
```

:::solution
```python
class PageFault(Exception):
    pass

def translate(va, table, access):
    vpn, offset = va >> 12, va & 0xFFF
    if vpn not in table:
        raise PageFault(f"no mapping for {va:#x}")
    ppn, perms = table[vpn]
    if access not in perms:
        raise PageFault(f"{access!r} not allowed at {va:#x}")
    return ppn << 12 | offset
```
This is the whole idea of paging in eight lines: split, look up, check, glue the offset back on.
Real hardware differs in where the table lives (in memory, as an array, which is why the
multi-level trick matters) and in caching the result in a TLB.
:::
:::

:::exercise [medium] Count TLB misses
Write `tlb_misses(trace, entries, page=4096)` returning the number of misses of a fully
associative LRU TLB with `entries` entries, initially empty, for a list of virtual addresses.

```python starter
def tlb_misses(trace, entries, page=4096):
    # your code here
    pass
```

```python tests
assert tlb_misses([], 4) == 0
assert tlb_misses(list(range(0, 8192, 4)), 4) == 2, "two pages, sequential"
assert tlb_misses([0, 4096, 8192, 0, 4096, 8192], 2) == 6, "LRU loop one page too big"
assert tlb_misses([0, 4096, 8192, 0, 4096, 8192], 3) == 3
assert tlb_misses([p * 4096 for _ in range(4) for p in range(256)], 64) == 1024
assert tlb_misses([p * 4096 for _ in range(4) for p in range(256)], 64, page=4 << 20) == 1
assert tlb_misses([0, 4096, 0, 8192, 0, 12288, 0], 2) == 4, "a hot page survives"
```

:::solution
```python
def tlb_misses(trace, entries, page=4096):
    lru, misses = [], 0
    for va in trace:
        vpn = va // page
        if vpn in lru:
            lru.remove(vpn)
        else:
            misses += 1
            if len(lru) == entries:
                lru.pop(0)               # least recently used
        lru.append(vpn)
    return misses
```
A TLB is a cache whose "blocks" are pages, so this is the cache simulator of the last lesson with
the page size as block size and a single set. The last test shows LRU at its best: page 0 is
used every other access, so it is always recently used and never evicted, while the other pages
take turns in the second entry.
:::
:::

:::exercise [hard] A full Sv32 walk
Write `walk(mem, root_ppn, va, access="r", user=True)` implementing the Sv32 page-table walk
described in this lesson, on a `mem` dictionary from physical byte address to 32-bit word
(missing addresses read as 0). Raise the provided `PageFault` for an invalid PTE (`V = 0`, or
`W = 1` with `R = 0`), a missing permission, a misaligned megapage, or no leaf after the second
level. Privilege: in user mode (`user=True`) the leaf must have `U = 1`; in supervisor mode it must
have `U = 0`. On success, behave like hardware that manages A and D: set the leaf PTE's A bit,
and its D bit too if the access is a write, and return the physical address.

```python starter
V, R, W, X, U, G, A, D = (1 << i for i in range(8))
PAGE = 4096

class PageFault(Exception):
    pass

def walk(mem, root_ppn, va, access="r", user=True):
    # your code here
    pass
```

```python tests
F = {"V": 1, "R": 2, "W": 4, "X": 8, "U": 16, "A": 64, "D": 128}
def pte(ppn, *flags): return ppn << 10 | sum(F[f] for f in flags)
def faults(*args, **kw):
    try:
        walk(*args, **kw)
    except PageFault:
        return True
    return False

ROOT = 0x100
mem = {
    ROOT * 4096 + 4 * 0x000: pte(0x101, "V"),                    # -> table for 0x00000000-0x003FFFFF
    ROOT * 4096 + 4 * 0x040: pte(0x101, "V"),                    # 0x10000000: same table, shared
    ROOT * 4096 + 4 * 0x080: pte(0x80000, "V", "R", "W", "U"),   # 0x20000000: 4 MB megapage
    ROOT * 4096 + 4 * 0x0C0: pte(0x80001, "V", "R", "U"),        # 0x30000000: misaligned megapage
    ROOT * 4096 + 4 * 0x100: pte(0x500, "V", "W"),               # 0x40000000: W without R: invalid
    ROOT * 4096 + 4 * 0x140: pte(0x0, "V", "R", "X"),            # 0x50000000: kernel megapage (no U)
    0x101 * 4096 + 4 * 0x010: pte(0x200, "V", "R", "X", "U"),    # va 0x00010000: code
    0x101 * 4096 + 4 * 0x011: pte(0x201, "V", "R", "W", "U"),    # va 0x00011000: data
    0x101 * 4096 + 4 * 0x012: pte(0x202, "V", "R", "W"),         # va 0x00012000: kernel data
}
assert walk(mem, ROOT, 0x00010ABC, "x") == 0x200ABC
assert walk(mem, ROOT, 0x00010ABC, "r") == 0x200ABC
assert faults(mem, ROOT, 0x00010ABC, "w"), "code page is not writable"
assert walk(mem, ROOT, 0x00011004, "w") == 0x201004
assert walk(mem, ROOT, 0x10011004, "r") == 0x201004, "two virtual pages, one physical page"
assert faults(mem, ROOT, 0x00013000, "r"), "unmapped page"
assert faults(mem, ROOT, 0x60000000, "r"), "unmapped region"
assert walk(mem, ROOT, 0x20345678, "w") == (0x80000 << 12) | 0x345678, "megapage"
assert faults(mem, ROOT, 0x30000000, "r"), "misaligned megapage"
assert faults(mem, ROOT, 0x40000000, "r"), "W without R is reserved"
assert faults(mem, ROOT, 0x00012000, "r"), "user mode cannot touch kernel pages"
assert walk(mem, ROOT, 0x00012000, "r", user=False) == 0x202000
assert faults(mem, ROOT, 0x00011000, "r", user=False), "kernel may not touch user pages here"
assert walk(mem, ROOT, 0x50001234, "x", user=False) == 0x1234
# accessed and dirty bits
leaf_code, leaf_data = 0x101 * 4096 + 4 * 0x010, 0x101 * 4096 + 4 * 0x011
assert mem[leaf_code] & F["A"] and not mem[leaf_code] & F["D"], "code: accessed, never written"
assert mem[leaf_data] & F["A"] and mem[leaf_data] & F["D"], "data page was written: dirty"
assert not mem[0x101 * 4096 + 4 * 0x012] & F["D"], "read-only use leaves D clear"
assert mem[ROOT * 4096 + 4 * 0x080] & F["D"], "the megapage was written"
assert not mem[ROOT * 4096 + 4 * 0x000] & F["A"], "A and D are set only on leaf PTEs"
```

:::hint
Loop over the levels 1 then 0, keeping the address of the current table. At each level read the
PTE, check validity, and if it is a leaf, do all the checks, update A and D in `mem`, and return.
A megapage's physical address is `PPN[1] << 22 | VPN[0] << 12 | offset`: the VPN[0] bits pass
through untranslated, like an offset.
:::

:::solution
```python
V, R, W, X, U, G, A, D = (1 << i for i in range(8))
PAGE = 4096

class PageFault(Exception):
    pass

def walk(mem, root_ppn, va, access="r", user=True):
    vpn = [(va >> 12) & 0x3FF, (va >> 22) & 0x3FF]
    offset = va & 0xFFF
    table = root_ppn * PAGE
    for level in (1, 0):
        pte_addr = table + 4 * vpn[level]
        pte = mem.get(pte_addr, 0)
        if not pte & V or (pte & W and not pte & R):
            raise PageFault("invalid PTE")
        if pte & (R | X):                                  # leaf
            need = {"r": R, "w": W, "x": X}[access]
            if not pte & need:
                raise PageFault("permission")
            if bool(pte & U) != user:                      # user pages for user mode only
                raise PageFault("privilege")
            ppn = pte >> 10
            if level == 1 and ppn & 0x3FF:
                raise PageFault("misaligned megapage")
            mem[pte_addr] = pte | A | (D if access == "w" else 0)
            if level == 1:
                return (ppn >> 10) << 22 | vpn[0] << 12 | offset
            return ppn << 12 | offset
        table = (pte >> 10) * PAGE
    raise PageFault("no leaf at level 0")
```
The checks happen in the same order as in the RISC-V privileged specification: validity first,
then leaf or pointer, then permissions, then megapage alignment, then the A/D update. Two virtual
pages map to one physical page in the test (both root entries point at the same second-level
table): that is how shared libraries and shared memory work. The specification allows two ways
of handling A and D: hardware may set them as here, or it may raise a page fault and let the OS
set them; Linux works with either.
:::
:::

:::exercise [hard] The clock algorithm
Write `clock_faults(refs, nframes)` returning the number of page faults when the page reference
string `refs` runs with `nframes` frames (initially empty) under the clock algorithm. Rules: on
a hit, set the page's use bit. On a fault, while the frame under the hand has its use bit set,
clear it and advance the hand; then put the new page in that frame with its use bit set, and
advance the hand. Empty frames have use bit 0 and the hand starts at frame 0, so the first
pages fill the frames in order.

```python starter
def clock_faults(refs, nframes):
    # your code here
    pass
```

```python tests
belady = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]
assert clock_faults(belady, 3) == 9, clock_faults(belady, 3)
assert clock_faults(belady, 4) == 10, "this string shows Belady's anomaly for clock too"
assert clock_faults([1, 2, 3, 1, 4, 1, 5], 3) == 6
assert clock_faults([1, 2, 1, 3, 1, 4, 1, 5, 1, 6], 2) == 8
assert clock_faults([], 3) == 0
assert clock_faults([7, 7, 7], 1) == 1
import random
random.seed(5)
refs = [random.choice(range(8)) if random.random() < 0.8 else random.randrange(20)
        for _ in range(500)]
assert clock_faults(refs, 4) == 308 and clock_faults(refs, 8) == 157
```

:::hint
Keep three things: a list `frames` of pages (`None` for empty), a list `use` of bits, and the
`hand` index. `page in frames` tells you whether it is a hit. Advance with
`hand = (hand + 1) % nframes`.
:::

:::solution
```python
def clock_faults(refs, nframes):
    frames, use, hand, faults = [None] * nframes, [0] * nframes, 0, 0
    for page in refs:
        if page in frames:
            use[frames.index(page)] = 1           # hardware sets the accessed bit
            continue
        faults += 1
        while use[hand]:                          # second chance: clear and move on
            use[hand] = 0
            hand = (hand + 1) % nframes
        frames[hand], use[hand] = page, 1
        hand = (hand + 1) % nframes
    return faults
```
Trace `[1, 2, 3, 1, 4, 1, 5]` with 3 frames: 1, 2, 3 fill the frames (3 faults), all with use
bits set; 1 hits. For 4, the hand clears all three bits and comes back to frame 0, evicting 1
(4 faults). Then 1 faults (5), replacing 2, and 5 faults (6), replacing 3. Evicting page 1, which
was just used, shows the weakness: when every bit is set, clock degenerates to FIFO, and that is
why clock, like FIFO, can show Belady's anomaly on the classic reference string while LRU cannot.
Real systems sample the A bits periodically and keep more history to approximate LRU better.
:::
:::

:::summary
- Virtual memory gives each process a private address space; the MMU translates every virtual address to a physical one using page tables that the OS controls, providing isolation, sharing and demand paging.
- Translation works on pages (4 KB): the VPN is translated to a PPN and the 12-bit offset is copied.
- A PTE holds the PPN and flags V, R, W, X, U, G, A, D; an invalid entry or a forbidden access raises a page fault that the OS handles.
- Sv32 uses a two-level table (10 + 10 + 12 bits); unused regions need no second-level table, so a sparse address space costs kilobytes instead of 4 MB. Root leaves map 4 MB megapages.
- The TLB caches translations; TLB reach = entries × page size, and huge pages extend it. ASIDs avoid flushing on context switches.
- Page faults cost microseconds to milliseconds, so fault rates must be tiny; the clock algorithm approximates LRU with the hardware-set accessed bit.
:::
