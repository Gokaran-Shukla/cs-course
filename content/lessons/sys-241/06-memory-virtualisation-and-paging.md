---
title: "Memory virtualisation and paging"
minutes: 90
objectives:
  - "Explain virtual addresses, physical addresses and why every process gets its own address space"
  - "Translate a virtual address to a physical address with a page table, by hand and in code"
  - "Explain how a TLB makes translation fast and how multi-level page tables make it small"
  - "Explain page faults and compare page-replacement policies, including Belady's anomaly"
---

Run this experiment from lesson 2: a process stores 0 in a global variable `x`, then
forks. The child sets `x` to 1 and prints the address of `x` and its value; the parent
waits and prints the same. Both lines show **exactly the same address**, yet the child
sees 1 and the parent sees 0. Two different values cannot live at one location in the
same memory chips. So the "address" a program sees cannot be where the data really is.
This lesson explains the illusion that every process has a private memory starting at
address 0, how the hardware and the kernel maintain it on every single load and store
without slowing the machine to a crawl, and what happens when programs want more memory
than the machine has.

```c
#include <stdio.h>
#include <unistd.h>
#include <sys/wait.h>

int x = 0;

int main(void) {
    if (fork() == 0) {
        x = 1;
        printf("child : &x = %p, x = %d\n", (void *)&x, x);
        return 0;
    }
    wait(NULL);
    printf("parent: &x = %p, x = %d\n", (void *)&x, x);
    return 0;
}
```

```text
$ ./sameaddr
child : &x = 0x55d0c4a1c014, x = 1
parent: &x = 0x55d0c4a1c014, x = 0
```

## Address spaces

Every process sees its own **address space**: a range of **virtual addresses**, on a
64-bit Linux machine from 0 up to about $2^{47}$, laid out the same way in every process.

```text
  0x0000...   ┌──────────────┐
              │  (unmapped)  │  address 0 is left invalid, so NULL dereferences crash
              │  code        │  the program's instructions (read-only)
              │  data        │  global variables
              │  heap  ↓     │  malloc'd memory, grows upward
              │              │
              │  stack ↑     │  local variables, grows downward
  0x7fff...   └──────────────┘
```

Every address a program uses, including every pointer you print in C, is virtual. The
actual memory chips are addressed by **physical addresses**. On every load, store and
instruction fetch, a piece of hardware in the CPU, the **memory management unit**
(**MMU**), **translates** the virtual address into a physical one, using tables the kernel
has set up. This is the third great virtualisation of lesson 1, after the CPU (lesson 3)
and it has the same three goals:

* **Transparency**: programs behave as if they had private memory and need not know
  where they really are.
* **Efficiency**: translation must cost almost nothing, in time and in space.
* **Protection**: a process must not be able to read or write another process's memory,
  or the kernel's. Translation enforces this: if no entry maps to some physical memory, the
  process has no way to even name it.

The earliest hardware for this was **base and bounds**: two registers per process. The
MMU checks that the virtual address is below `bounds` (otherwise it raises an exception)
and adds `base`. A process placed at physical address 32 KB sees its address 0 at physical
32 KB. It is fast and simple, but the whole address space must sit in one contiguous
chunk of physical memory, including the big unused gap between heap and stack.
**Segmentation** generalises it with one base and bounds per **segment** (code, heap,
stack), so the gap need not be backed by memory. But segments have different sizes, and
as they come and go, free memory is chopped into small holes between them, too small to
use: **external fragmentation**. The cure is to stop using variable-sized pieces.

## Paging

**Paging** splits the virtual address space into fixed-size **pages** and physical memory
into **frames** of the same size (4 KiB is standard). Any page can be placed in any frame.
Because every piece is the same size, there is no external fragmentation: any free frame
will do.

A virtual address then has two parts. With pages of $2^p$ bytes, the low $p$ bits are the
**offset** within the page, and the remaining high bits are the **virtual page number**
(**VPN**). Translation replaces the VPN by a **physical frame number** (**PFN**) and keeps
the offset unchanged, since a page and its frame have the same layout inside.

```text
 virtual address     [        VPN        |   offset   ]
                               │                │
                      page table lookup         │ (unchanged)
                               ▼                ▼
 physical address    [        PFN        |   offset   ]
```

The per-process **page table** maps each VPN to a **page table entry** (**PTE**), which
holds the PFN and some bits:

| Bit | Meaning |
|---|---|
| **valid** | the page is part of the address space; using an invalid page is a segmentation fault |
| **protection** | whether the page may be read, written, executed (code pages are read-only; the stack is not executable) |
| **present** | the page is in physical memory now (if not, it is on disk: see the last section) |
| **dirty** | the page has been written since it was loaded |
| **accessed** (referenced) | the page has been used recently; replacement policies read this |
| **user/supervisor** | whether user mode may touch it (kernel pages are mapped but marked supervisor) |

Each process has its own page table, and a context switch loads the new process's table
into the MMU (on x86 by writing its physical address into the register `CR3`, on RISC-V
into `satp`). Same virtual address, different tables, different frames: that is the
`fork` experiment above. (In fact, after `fork` the parent's and child's tables at first
point to the *same* frames, marked read-only; only when one process writes does the kernel
copy that page. This **copy-on-write** is why `fork` is cheap even for huge processes.)

```python run
PAGE = 4096                      # 4 KiB pages: 12 offset bits

def translate(vaddr, page_table):
    vpn, offset = vaddr // PAGE, vaddr % PAGE     # same as vaddr >> 12, vaddr & 0xfff
    if vpn not in page_table:
        return f"vaddr {vaddr:#07x}: VPN {vpn} not valid -> segmentation fault"
    pfn = page_table[vpn]
    paddr = pfn * PAGE + offset
    return f"vaddr {vaddr:#07x}: VPN {vpn}, offset {offset:#05x} -> PFN {pfn} -> paddr {paddr:#07x}"

page_table = {0: 7, 1: 3, 2: 12}         # VPN -> PFN for a tiny 3-page process
for v in [0x0000, 0x0123, 0x1123, 0x2fff, 0x3000]:
    print(translate(v, page_table))
```

:::example Translating by hand
**Problem.** A toy machine has a 64-byte virtual address space and 16-byte pages.
A process's page table maps VPN 0 to PFN 3, VPN 1 to PFN 7, VPN 2 is invalid, and VPN 3
to PFN 2. Translate the virtual addresses 21 and 60, and say what happens for 40.

**Plan.** 64 bytes need 6 address bits. 16-byte pages need 4 offset bits, leaving 2 bits
of VPN (4 pages). Split, look up, rejoin.

**Solution.**

1. 21 in binary is `01 0101`: VPN `01` = 1, offset `0101` = 5. VPN 1 maps to PFN 7, so the
   physical address is $7 \times 16 + 5 = 117$ (binary `111 0101`).
2. 60 is `11 1100`: VPN 3, offset 12. PFN 2, so $2 \times 16 + 12 = 44$.
3. 40 is `10 1000`: VPN 2, which is invalid. The MMU raises an exception, the kernel finds
   the access illegal, and sends the process the signal `SIGSEGV`: a segmentation fault.

**Check.** The offset never changes, so the low 4 bits of each physical address must equal
the low 4 bits of the virtual one: `0101` in both 21 and 117, `1100` in both 60 and 44.
:::

## Making it fast: the TLB

Paging as described doubles the cost of memory: to load one word, the MMU must first load
the PTE from the page table (which is itself in memory), then the word. That would make
every program about twice as slow. The fix is a cache. The **translation lookaside
buffer** (**TLB**) is a small, very fast cache inside the MMU holding recent VPN-to-PFN
translations, typically 64 entries in the first level and a thousand or two in a second
level. On a **TLB hit** the translation costs nearly nothing. On a **TLB miss** the
hardware (or, on some architectures, the kernel) walks the page table, puts the
translation in the TLB, and retries.

TLBs work because programs have **locality** (the same idea as the caches of sys-240):

* **spatial locality**: after accessing an address, a program tends to access nearby
  addresses, which are usually on the same page;
* **temporal locality**: a program tends to access the same addresses again soon.

```python run
def tlb_sim(addresses, page_size, entries):
    """An LRU TLB. Returns the number of hits and a string of H (hit) / m (miss)."""
    tlb, hits, log = [], 0, ""
    for a in addresses:
        vpn = a // page_size
        if vpn in tlb:
            hits += 1
            log += "H"
            tlb.remove(vpn)
        else:
            log += "m"
            if len(tlb) == entries:
                tlb.pop(0)                  # evict the least recently used
        tlb.append(vpn)                     # most recently used at the end
    return hits, log

# an array of 10 four-byte ints starting at virtual address 100, 16-byte pages
addrs = [100 + 4 * i for i in range(10)]
hits, log = tlb_sim(addrs, 16, 16)
print("first pass: ", log, f"hit rate {hits / len(addrs):.0%}")
hits, log = tlb_sim(addrs * 2, 16, 16)
print("two passes: ", log, f"hit rate {hits / (2 * len(addrs)):.0%}")

# the same array walk with realistic 4 KiB pages: a million ints
addrs = [4 * i for i in range(1_000_000)]
hits, _ = tlb_sim(addrs, 4096, 64)
print(f"1,000,000 ints, 4 KiB pages: hit rate {hits / len(addrs):.3%}")
```

In the tiny example the array covers three pages, so the first pass misses three times and
hits seven times (70%); a second pass hits every time, thanks to temporal locality. With
real 4 KiB pages, 1,024 ints fit on a page and only one access in 1,024 misses.

What happens on a context switch? The TLB holds the *old* process's translations, which are
wrong for the new one. Either the kernel **flushes** the TLB (and the new process starts
with a burst of misses, part of the switch cost mentioned in lesson 3) or each entry carries
an **address-space identifier** (**ASID**; x86 calls it a PCID) so entries of several
processes can coexist.

## Making it small: multi-level page tables

A simple page table is an array indexed by VPN, a **linear page table**. How big is it? On
a 32-bit machine with 4 KiB pages there are $2^{32} / 2^{12} = 2^{20}$ pages, and with
4-byte PTEs the table is $2^{20} \times 4 = 4$ MiB, **per process**, even for a program
that uses a few pages. With 64-bit addresses it would be absurdly large. Yet almost all of
it is invalid entries for the empty middle of the address space.

The standard solution is to page the page table itself. A **multi-level page table**
splits the VPN into several indices. The top-level table, the **page directory**, has one
entry per chunk of the page table; if a whole chunk is invalid, it is simply not allocated
and the directory entry says so. For 32-bit x86, the 20-bit VPN splits into 10 + 10 bits:
a 1,024-entry directory points to up to 1,024 page tables of 1,024 entries each, and each
of those tables is exactly one 4 KiB page.

```text
 32-bit virtual address   [ dir index (10) | table index (10) | offset (12) ]
                                 │                  │
     CR3 ──▶ page directory ──▶ entry ──▶ page table ──▶ PTE ──▶ PFN
```

x86-64 uses **four levels** of 9 bits each above a 12-bit offset, so 48-bit virtual
addresses ($9 \times 4 + 12 = 48$); each table has $2^9 = 512$ eight-byte entries, again
exactly 4 KiB. Recent processors add a fifth level for 57-bit addresses.

```python run
def split_x86_64(vaddr):
    offset = vaddr & 0xFFF                       # low 12 bits
    idx = [(vaddr >> shift) & 0x1FF for shift in (39, 30, 21, 12)]   # four 9-bit indices
    return idx, offset

v = 0x00007F3A12345678
idx, off = split_x86_64(v)
print(f"vaddr {v:#018x}")
print("level-4 index", idx[0], " level-3", idx[1], " level-2", idx[2], " level-1", idx[3],
      " offset", hex(off))

# space: a process using 1 page of code, 1 of heap and 1 of stack, far apart
linear = 2**36 * 8                                # one 8-byte PTE for every 4 KiB page of 2**48
print(f"linear table for 48-bit addresses: {linear / 2**30:.0f} GiB")
print(f"4-level table, 3 scattered pages: at most {1 + 3 * 3} tables x 4 KiB = {(1 + 3 * 3) * 4} KiB")
```

The price is time: a TLB miss now needs one memory access **per level**, four on x86-64,
before the data access itself. This is the classic **time-space trade-off**, and the TLB is
what makes it affordable, since most accesses never walk the table. **Huge pages** (2 MiB or
1 GiB on x86-64) cut walks further: one TLB entry then covers far more memory.

:::example How much does a two-level table save?
**Problem.** On 32-bit x86 (10-bit directory index, 10-bit table index, 12-bit offset,
4-byte entries), a process uses its code at the bottom of the address space (4 pages from
address 0), a heap of 8 pages straight after it, and a stack of 2 pages just below
`0xC0000000`. How much page-table memory does it need with a linear table, and with the
two-level table?

**Plan.** Each second-level table covers $2^{10}$ pages $\times$ 4 KiB = 4 MiB of address
space. Count how many 4 MiB regions the used pages touch.

**Solution.**

1. Linear: $2^{20}$ entries $\times$ 4 bytes = **4 MiB**, whatever the process uses.
2. Two-level: the directory is one page, 4 KiB.
3. Code and heap are 12 pages from address 0, all inside the first 4 MiB region: one
   second-level table.
4. The stack's 2 pages are just below `0xC0000000` (3 GiB), inside the region that ends
   there: one more second-level table.
5. Total: $1 + 2 = 3$ pages $=$ **12 KiB**, more than 300 times smaller.

**Check.** Directory entries for the other 1,022 regions are marked invalid, and no table
exists for them. If the heap grew past 4 MiB, the kernel would allocate one more 4 KiB table
at that moment: the page table grows with the memory actually used.
:::

## Beyond physical memory: page faults and replacement

Programs together often want more memory than the machine has. The kernel can keep some
pages on disk, in **swap space**, and only the pages in use in memory. The **present** bit
says which. When a program touches a valid page that is not present, the MMU raises a
**page fault**, and the kernel:

1. finds a free frame, or chooses a **victim** page to evict (writing it to swap first if
   it is **dirty**; a clean page can just be dropped);
2. reads the wanted page from disk into the frame (the process **blocks** meanwhile, and the
   scheduler runs someone else);
3. updates the PTE: new PFN, present = 1;
4. restarts the faulting instruction, which now succeeds.

The same mechanism gives **demand paging**: `exec` does not read a program into memory;
it maps the file, and pages are read in on first touch. A page fault that needs no disk
(say, a never-touched heap page that only needs a zeroed frame) is a **minor** fault; one
that reads from disk is a **major** fault. A disk read takes milliseconds (an SSD around
0.1 ms), so even one major fault in 10,000 accesses can make memory effectively several
times slower. Choosing the victim well is therefore worth a lot. The **replacement policy**
is that choice:

| Policy | Evicts | Notes |
|---|---|---|
| **OPT** (Bélády, 1966) | the page used **furthest in the future** | provably fewest faults, but needs to know the future: a yardstick |
| **FIFO** | the page loaded longest ago | simple; ignores use, can evict a hot page |
| **Random** | any page | surprisingly decent, no bad worst case |
| **LRU** | the page **least recently used** | uses the past to predict the future (locality); exact LRU is too costly in hardware |
| **Clock** | sweeps a "hand" over frames, clearing accessed bits; evicts the first page whose bit is already 0 | a cheap approximation of LRU used by real kernels |

```python run
def faults(refs, frames, policy):
    mem, count = [], 0                     # mem: resident pages, oldest/least recent first
    for i, page in enumerate(refs):
        if page in mem:
            if policy == "LRU":            # refresh its position: now most recent
                mem.remove(page)
                mem.append(page)
            continue
        count += 1                          # a page fault
        if len(mem) == frames:
            if policy == "OPT":
                future = refs[i + 1:]
                victim = max(mem, key=lambda p: future.index(p) if p in future else len(refs))
                mem.remove(victim)
            else:                           # FIFO and LRU both evict the front
                mem.pop(0)
        mem.append(page)
    return count

refs = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]
for policy in ["OPT", "FIFO", "LRU"]:
    print(f"{policy:4}", {f"{n} frames": faults(refs, n, policy) for n in (3, 4)})
```

Look at FIFO: with **more** memory it has **more** faults, 10 instead of 9. This is
**Belady's anomaly**. It cannot happen with LRU or OPT, which are **stack algorithms**: the
set of pages they keep in $n$ frames is always a subset of what they would keep in $n + 1$,
so extra memory can only help.

When the processes running need more memory than exists, called their **working sets**,
the system spends its time moving pages to and from disk rather than computing. This is
**thrashing**: the machine seems to freeze while the disk light stays on. Kernels respond
by running fewer processes at once, or (Linux) with an **out-of-memory killer** that picks
a large process and kills it.

:::warning Common mistakes
1. **Translating the offset.** Only the VPN is looked up; the offset is copied unchanged.
2. **Mixing bits and bytes.** A 4 KiB page has a 12-*bit* offset because $2^{12} = 4096$
   bytes. A 32-bit address space has $2^{20}$ pages of 4 KiB, not $2^{32}$.
3. **Thinking the page table lives in the MMU.** It lives in ordinary memory; the MMU
   holds only a pointer to it (CR3, `satp`) and the TLB caches a few entries.
4. **Confusing invalid with not present.** An invalid page is not part of the address
   space: the access is an error (segmentation fault). A valid page that is not present is
   on disk: the kernel loads it and the program never notices.
5. **Assuming more frames always means fewer faults.** True for LRU and OPT, false for FIFO
   (Belady's anomaly).
6. **Forgetting the TLB on a context switch.** Its entries belong to the old address space
   unless tagged with an ASID.
:::

:::quiz Quick check
- q: "With 4 KiB pages, what are the VPN and offset of virtual address `0x3A7F`?"
  options: ["VPN `0x3`, offset `0xA7F`", "VPN `0x3A`, offset `0x7F`", "VPN `0xA7F`, offset `0x3`", "VPN `0x3A7`, offset `0xF`"]
  answer: A
  solution: |
    1. 4 KiB = $2^{12}$ bytes, so the offset is the low 12 bits: three hex digits, `0xA7F`.
    2. The VPN is what remains above them: `0x3`.
    3. So **A**. B splits after 8 bits (256-byte pages); C swaps the parts; D splits after 4 bits.
- q: "A 32-bit machine has 4 KiB pages and 4-byte page table entries. How big is one process's linear page table?"
  options: ["`4 KiB`", "`1 MiB`", "`4 MiB`", "`4 GiB`"]
  answer: C
  solution: |
    1. Pages: $2^{32} / 2^{12} = 2^{20}$, about a million.
    2. One 4-byte entry each: $2^{20} \times 4 = 2^{22}$ bytes = **4 MiB**: C.
    3. A is one page of entries (1,024 of them); B forgets the 4 bytes per entry; D is the whole address space.
- q: "Which events cause a page fault that the kernel resolves without the program noticing? Select all that apply."
  type: multi
  options: ["Touching a valid page that was swapped out to disk", "Dereferencing a NULL pointer", "First touch of a heap page that was never used", "A TLB miss on a present page"]
  answer: [A, C]
  solution: |
    1. A: valid but not present: a major fault; the kernel reads the page from swap and restarts the instruction.
    2. C: demand allocation: a minor fault; the kernel provides a zeroed frame.
    3. B: address 0 is deliberately left invalid; the kernel sends SIGSEGV and the program (usually) dies, so it certainly notices.
    4. D: a TLB miss is not a page fault at all; the page-table walk finds a present page and fills the TLB.
    5. So **A and C**.
- q: "Why does a TLB miss on x86-64 cost up to four extra memory accesses?"
  options: ["The TLB has four ways", "The page table has four levels, and each level's entry must be read", "Each PTE is four bytes", "The CPU retries the access four times"]
  answer: B
  solution: |
    1. With no cached translation, the MMU walks the 4-level page table from CR3.
    2. Each level needs one read of an entry in memory, to find the next table, and the last gives the PFN: **B**.
    3. A, C and D are not reasons: x86-64 PTEs are 8 bytes, and the access is retried once after the walk.
:::

## Exercises

:::exercise [easy] Split an address
Write `split(vaddr, page_size)` returning `(vpn, offset)`. `page_size` is a power of two;
use bit operations (`>>` and `&`) and `int.bit_length()` to find the number of offset bits.

```python starter
def split(vaddr, page_size):
    # your code here
    pass
```

```python tests
assert split(0x3A7F, 4096) == (0x3, 0xA7F)
assert split(21, 16) == (1, 5)
assert split(60, 16) == (3, 12)
assert split(0x12345678, 4096) == (0x12345, 0x678)
assert split(4095, 4096) == (0, 4095) and split(4096, 4096) == (1, 0), "page boundaries"
```

:::solution
```python
def split(vaddr, page_size):
    bits = page_size.bit_length() - 1      # 4096 = 2**12 has bit_length 13
    return (vaddr >> bits, vaddr & (page_size - 1))
```
For a power of two $2^p$, `page_size - 1` is $p$ one-bits, a **mask** that keeps exactly the
offset; shifting right by $p$ drops the offset and leaves the VPN. This is what the MMU's
wiring does: no division, just picking out bits.
:::
:::

:::exercise [easy] Page table sizes
Write `linear_table_bytes(va_bits, page_size, pte_bytes)` giving the size in bytes of one
linear page table. Then use it to fill in the comment: how big would a linear table be for
x86-64's 48-bit addresses with 4 KiB pages and 8-byte PTEs?

```python starter
def linear_table_bytes(va_bits, page_size, pte_bytes):
    # your code here
    pass

# 48-bit, 4 KiB pages, 8-byte PTEs: ____ GiB
```

```python tests
assert linear_table_bytes(32, 4096, 4) == 4 * 2**20
assert linear_table_bytes(6, 16, 1) == 4, "the toy machine: 4 pages"
assert linear_table_bytes(48, 4096, 8) == 512 * 2**30
assert linear_table_bytes(32, 2**22, 4) == 4096, "4 MiB huge pages"
```

:::solution
```python
def linear_table_bytes(va_bits, page_size, pte_bytes):
    pages = 2**va_bits // page_size
    return pages * pte_bytes

# 48-bit, 4 KiB pages, 8-byte PTEs: 512 GiB
```
$2^{48} / 2^{12} = 2^{36}$ pages, times 8 bytes, is $2^{39}$ bytes = 512 GiB per process,
which is why no 64-bit system uses a linear table. With 4 MiB pages a 32-bit linear table
needs only 1,024 entries: bigger pages mean smaller tables, at the cost of wasting memory
inside partly used pages (**internal fragmentation**).
:::
:::

:::exercise [medium] An MMU with protection
Write `mmu(vaddr, op, page_table, page_size)`. `page_table` maps a VPN to a dict with keys
`pfn`, `valid`, `present` and `writable`. `op` is `"read"` or `"write"`. Return the physical
address, or one of the strings `"segfault"` (no entry, or not valid), `"protection fault"`
(a write to a read-only page) or `"page fault"` (valid but not present). Check in that
order. On a successful write, set the entry's `dirty` key to `True`.

```python starter
def mmu(vaddr, op, page_table, page_size):
    # your code here
    pass
```

```python tests
pt = {0: {"pfn": 9, "valid": True, "present": True, "writable": False},
      1: {"pfn": 4, "valid": True, "present": True, "writable": True},
      2: {"pfn": 0, "valid": False, "present": False, "writable": False},
      3: {"pfn": 0, "valid": True, "present": False, "writable": True}}
assert mmu(0x0010, "read", pt, 4096) == 9 * 4096 + 0x10
assert mmu(0x0010, "write", pt, 4096) == "protection fault", "code page is read-only"
assert mmu(0x1ABC, "write", pt, 4096) == 4 * 4096 + 0xABC
assert pt[1].get("dirty") is True, "a write marks the page dirty"
assert pt[0].get("dirty") is not True
assert mmu(0x2000, "read", pt, 4096) == "segfault"
assert mmu(0x9000, "read", pt, 4096) == "segfault", "no entry at all"
assert mmu(0x3004, "write", pt, 4096) == "page fault"
```

:::hint
Split the address first. Then test, in order: is there an entry and is it valid? Is it a
write to a non-writable page? Is it present? Only then compute `pfn * page_size + offset`.
Why does validity come before presence? Because an invalid page has no meaningful present
bit.
:::

:::solution
```python
def mmu(vaddr, op, page_table, page_size):
    vpn, offset = vaddr // page_size, vaddr % page_size
    pte = page_table.get(vpn)
    if pte is None or not pte["valid"]:
        return "segfault"
    if op == "write" and not pte["writable"]:
        return "protection fault"
    if not pte["present"]:
        return "page fault"
    if op == "write":
        pte["dirty"] = True
    return pte["pfn"] * page_size + offset
```
This is the decision the hardware makes on every access, in this order. A segfault and a
protection fault end with a signal to the process; a page fault is handled by the kernel,
which loads the page and retries. Setting the **dirty** bit is how the kernel later knows the
page must be written back to disk before its frame is reused. (Real MMUs also set the
**accessed** bit on every use, for the replacement policy.)
:::
:::

:::exercise [medium] TLB hit rate
Write `tlb_hits(addresses, page_size, entries)` for a fully associative TLB with LRU
replacement, starting empty. Return the number of hits. Then predict before running: what
hit rate does a program get that reads every 4,096th byte of a 1 MiB array twice, with a
64-entry TLB? With a 256-entry TLB?

```python starter
def tlb_hits(addresses, page_size, entries):
    # your code here
    pass
```

```python tests
assert tlb_hits([100 + 4 * i for i in range(10)], 16, 16) == 7
assert tlb_hits([0, 4096, 0, 4096], 4096, 1) == 0, "one entry, alternating pages"
assert tlb_hits([0, 4096, 0, 4096], 4096, 2) == 2
strided = list(range(0, 2**20, 4096)) * 2          # 256 pages, read twice
assert tlb_hits(strided, 4096, 64) == 0, "LRU with a loop bigger than the TLB: always miss"
assert tlb_hits(strided, 4096, 256) == 256
```

:::hint
Keep the TLB as a list of VPNs ordered from least to most recently used. On a hit, move the
VPN to the end; on a miss, evict from the front if full, then append.
:::

:::solution
```python
def tlb_hits(addresses, page_size, entries):
    tlb, hits = [], 0
    for a in addresses:
        vpn = a // page_size
        if vpn in tlb:
            hits += 1
            tlb.remove(vpn)
        elif len(tlb) == entries:
            tlb.pop(0)
        tlb.append(vpn)
    return hits
```
The strided loop touches 256 different pages, one access each. With 64 entries LRU fails
completely: by the time a page comes round again it is always the least recently used and
has just been evicted, so the hit rate is **0%**. With 256 entries every page of the second
pass hits: **50%** overall. LRU's worst case is a loop slightly bigger than the cache;
random replacement would do better there, a reminder that no policy wins everywhere.
:::
:::

:::exercise [hard] Walk a two-level page table
Simulate 32-bit x86 translation: 10-bit directory index, 10-bit table index, 12-bit offset.
`pgdir` maps a directory index to the **number of a page table**; `tables` maps that number
to a dict of table index to PFN. Write `walk(vaddr, pgdir, tables, tlb)` returning
`(paddr, memory_reads)`, or `(None, memory_reads)` if any level is missing. `tlb` is a dict
from VPN to PFN: on a hit, use it and make **no** memory reads; on a miss, walk the table
(1 read for the directory entry, 1 for the PTE) and, if the translation succeeds, add it
to `tlb`.

```python starter
def walk(vaddr, pgdir, tables, tlb):
    # your code here
    pass
```

```python tests
pgdir = {0: 5, 767: 6}                      # 767 covers 0xBFC00000-0xBFFFFFFF
tables = {5: {0: 100, 1: 101}, 6: {1023: 200}}
tlb = {}
assert walk(0x00001234, pgdir, tables, tlb) == (101 * 4096 + 0x234, 2)
assert tlb == {1: 101}, "the translation is cached under its VPN"
assert walk(0x00001FFF, pgdir, tables, tlb) == (101 * 4096 + 0xFFF, 0), "TLB hit: no reads"
assert walk(0xBFFFF010, pgdir, tables, tlb) == (200 * 4096 + 0x010, 2)
assert walk(0x00002000, pgdir, tables, tlb) == (None, 2), "directory ok, no PTE"
assert walk(0x40000000, pgdir, tables, tlb) == (None, 1), "no page table for this region"
assert len(tlb) == 2, "failed walks are not cached"
```

:::hint
`dir_i = vaddr >> 22`, `tab_i = (vaddr >> 12) & 0x3FF`, `offset = vaddr & 0xFFF`, and the
VPN is `vaddr >> 12`. Count one read when you look in `pgdir` and one more only if you get
as far as looking in a page table.
:::

:::solution
```python
def walk(vaddr, pgdir, tables, tlb):
    vpn, offset = vaddr >> 12, vaddr & 0xFFF
    if vpn in tlb:
        return (tlb[vpn] * 4096 + offset, 0)
    reads = 1                                  # read the page directory entry
    dir_i, tab_i = vaddr >> 22, (vaddr >> 12) & 0x3FF
    if dir_i not in pgdir:
        return (None, reads)
    table = tables[pgdir[dir_i]]
    reads += 1                                 # read the page table entry
    if tab_i not in table:
        return (None, reads)
    pfn = table[tab_i]
    tlb[vpn] = pfn
    return (pfn * 4096 + offset, reads)
```
`0xBFFFF010` has directory index $\text{0xBFFFF010} \gg 22 = 767$ and table index 1023: the
very last page below 3 GiB, where a 32-bit Linux process's stack lived. The address
`0x40000000` (1 GiB) lies in a 4 MiB region with no page table at all, so the walk stops
after one read: that is the space saving of the multi-level design. On real hardware these
reads go through the data caches, so a walk is often cheaper than four trips to DRAM.
:::
:::

:::exercise [hard] Clock replacement
Real kernels approximate LRU with the **clock** algorithm. Frames form a circle with a
"hand". Each resident page has a **use bit**, set to 1 whenever the page is referenced
(including when it is loaded). On a fault with all frames full, look at the page under the
hand: if its use bit is 1, clear it and advance the hand; if 0, evict it, put the new page
in that frame with use bit 1, and advance the hand past it. Free frames are filled in order
0, 1, 2, ... and the hand starts at frame 0. Write `clock_faults(refs, frames)` returning
the number of faults.

```python starter
def clock_faults(refs, frames):
    # your code here
    pass
```

```python tests
assert clock_faults([1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5], 3) == 9
assert clock_faults([1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5], 4) == 10
assert clock_faults([1, 2, 3, 1, 4, 1, 5, 1, 6], 3) == 7, "all bits set: a full sweep evicts page 1"
assert clock_faults([1, 1, 1], 2) == 1
assert clock_faults([], 3) == 0
```

:::hint
Keep `pages` (a list of the page in each frame, or `None`), `use` (a list of bits) and
`hand`. On a hit, set the page's use bit to 1. On a fault, if a frame is `None`, fill it;
otherwise loop: while `use[hand] == 1`, clear it and move `hand = (hand + 1) % frames`.
:::

:::solution
```python
def clock_faults(refs, frames):
    pages, use = [None] * frames, [0] * frames
    hand, faults = 0, 0
    for p in refs:
        if p in pages:
            use[pages.index(p)] = 1            # referenced: second chance next time
            continue
        faults += 1
        if None in pages:
            i = pages.index(None)
        else:
            while use[hand] == 1:
                use[hand] = 0                  # give it a second chance
                hand = (hand + 1) % frames
            i = hand
            hand = (hand + 1) % frames
        pages[i], use[i] = p, 1
    return faults
```
Clock gives each page a **second chance**: a page referenced since the hand last passed has
its bit cleared and survives one more sweep. The third test shows how crude the approximation is.
When page 4 faults, all three use bits are 1, so the hand clears all of them, comes back to
frame 0 and evicts page 1, the most recently used page, which is faulted straight back in:
7 faults, where LRU needs only 6.
On the Belady sequence clock behaves like FIFO (no page is re-used before the hand comes
round), so it shows the same anomaly, 9 then 10 faults: clock is only an *approximation* of
LRU. Clock needs one bit per frame, set by the MMU's accessed bit, instead of a full
ordering updated on every memory access, which is why kernels use it.
:::
:::

:::summary
- Each process sees a private **address space** of **virtual addresses**; the **MMU** translates every access to a **physical address** using tables the kernel maintains, giving transparency, efficiency and **protection**.
- **Paging** splits memory into fixed-size **pages** and **frames**. A virtual address is **VPN | offset**; the **page table** maps VPN to PFN, with valid, protection, present, dirty and accessed bits. The offset is never translated.
- The **TLB** caches translations and works because of spatial and temporal **locality**; it must be flushed or tagged with **ASIDs** on a context switch.
- A linear page table is huge (4 MiB per 32-bit process). **Multi-level page tables** (two levels on 32-bit x86, four on x86-64) allocate only the parts in use, at the cost of one memory read per level on a TLB miss.
- A **page fault** on a valid, non-present page makes the kernel fetch the page from disk (demand paging, swapping). The **replacement policy** picks the victim: OPT is optimal but needs the future; LRU is good; **clock** approximates it cheaply; FIFO can suffer **Belady's anomaly**. Too little memory leads to **thrashing**.
:::
