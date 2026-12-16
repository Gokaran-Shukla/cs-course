---
title: "Implementing virtual memory"
minutes: 110
objectives:
  - "Translate addresses with RISC-V Sv39 page tables, by hand and in code, and encode and decode page-table entries"
  - "Explain how xv6 builds the kernel's and each process's page tables with `kalloc`, `walk` and `mappages`"
  - "Implement physical-page allocators: a free list, a buddy allocator and a slab allocator"
  - "Use page faults to implement lazy allocation and copy-on-write `fork`"
---

xv6's `fork` copies every page of the parent's memory into fresh pages for the child. Then, in
the overwhelmingly common case, the child immediately calls `exec`, which throws all those copies
away and loads a new program. For a shell using a few pages this hardly matters; for a 2 GB
database server that forks a helper, it means copying 2 GB to use none of it. Linux forks such a
process in a fraction of a millisecond. The trick is **copy-on-write**: let parent and child
share every page, read-only, and copy a page only when one of them first writes to it. To build
that you need to manipulate page tables directly, allocate and free physical pages, and turn
page faults from errors into a tool. That is this lesson, and copy-on-write `fork` is the second
lab of the project.

## Sv39, bit by bit

sys-240 introduced paging with the 32-bit scheme Sv32, and sys-241 explained why page tables
have several levels. xv6 uses **Sv39**, the standard scheme for 64-bit RISC-V. A **virtual
address** has 39 meaningful bits (bits 63–39 must all equal bit 38). It is split into three
9-bit **virtual page numbers** and a 12-bit **offset**:

```text
 38        30 29        21 20        12 11                 0
┌────────────┬────────────┬────────────┬────────────────────┐
│  VPN[2]    │  VPN[1]    │  VPN[0]    │      offset        │
│  9 bits    │  9 bits    │  9 bits    │      12 bits       │
└────────────┴────────────┴────────────┴────────────────────┘
```

Each page table is one 4096-byte page holding 512 **page-table entries** (**PTE**s) of 8 bytes,
and 9 bits index 512 entries. A PTE holds a 44-bit **physical page number** (**PPN**) and ten
flag bits:

```text
 63      54 53                          10 9  8 7 6 5 4 3 2 1 0
┌──────────┬──────────────────────────────┬────┬─┬─┬─┬─┬─┬─┬─┬─┐
│ reserved │            PPN               │RSW │D│A│G│U│X│W│R│V│
└──────────┴──────────────────────────────┴────┴─┴─┴─┴─┴─┴─┴─┴─┘
```

| Bit | Name | Meaning |
|---|---|---|
| 0 | **V** | valid: the entry is in use |
| 1, 2, 3 | **R**, **W**, **X** | readable, writable, executable. If all three are 0, the entry points to the next-level table |
| 4 | **U** | accessible in U-mode (and, by default, *not* in S-mode) |
| 5 | **G** | global: present in every address space (for the TLB) |
| 6 | **A** | accessed: set by hardware when the page is used |
| 7 | **D** | dirty: set by hardware when the page is written |
| 8–9 | **RSW** | reserved for software: the hardware ignores them, so the kernel may use them |

The root table's physical page number lives in `satp`, together with a mode field (8 means
Sv39) in bits 63–60. A hardware **page-table walk** does this:

1. Take the root table at `satp.PPN × 4096`.
2. Read entry `VPN[2]`. If it is not valid, raise a page fault. If R, W or X is set, it is a
   **leaf**: translation ends here with a 1 GiB **gigapage**. Otherwise, the PPN names the next
   table.
3. Read entry `VPN[1]` of that table (a leaf here gives a 2 MiB **megapage**), then entry
   `VPN[0]` of the last table, which must be a leaf.
4. Check the permissions against the access (load, store, fetch) and the mode; on failure raise
   an instruction, load or store page fault (codes 12, 13, 15). Otherwise the physical address is
   `PPN × 4096 + offset`.

xv6 uses only 4 KiB pages and wraps the PTE arithmetic in macros in `kernel/riscv.h`:

```c
#define PGSIZE 4096
#define PX(level, va) ((((uint64) (va)) >> (12 + 9 * (level))) & 0x1FF)
#define PA2PTE(pa) ((((uint64)pa) >> 12) << 10)
#define PTE2PA(pte) (((pte) >> 10) << 12)
#define PTE_FLAGS(pte) ((pte) & 0x3FF)
#define MAXVA (1L << (9 + 9 + 9 + 12 - 1))
```

`MAXVA` is $2^{38}$, not $2^{39}$: xv6 uses only the lower half of the Sv39 space, so it never has
to deal with addresses whose top bits must be all ones.

```python run
V, R, W, X, U = 1, 2, 4, 8, 16

def PX(level, va):  return (va >> (12 + 9 * level)) & 0x1FF
def PA2PTE(pa):     return (pa >> 12) << 10
def PTE2PA(pte):    return (pte >> 10) << 12
def flags(pte):
    return "".join(ch if pte & bit else "-" for ch, bit in
                   [("V", V), ("R", R), ("W", W), ("X", X), ("U", U)])

va = 0x3FFFFFE123                     # a user address just below xv6's trampoline
print("VPN[2..0] =", [PX(l, va) for l in (2, 1, 0)], " offset =", hex(va & 0xFFF))
pte = PA2PTE(0x87F42000) | R | W | U | V
print(f"PTE {pte:#x}: flags {flags(pte)}, physical page {PTE2PA(pte):#x}")
satp = (8 << 60) | (0x80001000 >> 12)
print(f"satp for a root table at 0x80001000: {satp:#x}")
```

:::example A Sv39 walk by hand
**Problem.** `satp` names a root table at physical address `0x80001000`. Memory holds these PTEs
(only the relevant ones shown). Translate the user load from virtual address `0x40201abc`.

| Physical address | PTE value |
|---|---|
| `0x80001008` | `0x20000801` |
| `0x80002008` | `0x20000c01` |
| `0x80003008` | `0x21fd0817` |

**Plan.** Split the address, then read one entry per level, at `table + 8 × index`.

**Solution.**

1. Split: `0x40201abc` = `1 << 30` + `1 << 21` + `1 << 12` + `0xabc`, so VPN[2] = 1, VPN[1] = 1,
   VPN[0] = 1, offset = `0xabc`.
2. Level 2: entry at `0x80001000 + 8 × 1 = 0x80001008`, value `0x20000801`. Flags `0x001`: V only,
   so it points to a table. PPN = `0x20000801 >> 10` = `0x80002`, table at `0x80002000`.
3. Level 1: entry at `0x80002008`, value `0x20000c01`: V only, PPN `0x80003`, table at
   `0x80003000`.
4. Level 0: entry at `0x80003008`, value `0x21fd0817`. Flags `0x17` = V, R, W, U: a leaf,
   readable by the user. PPN = `0x87f42`.
5. Physical address = `0x87f42000 + 0xabc` = **`0x87f42abc`**.

```python run
mem = {0x80001008: 0x20000801, 0x80002008: 0x20000c01, 0x80003008: 0x21fd0817}
va, table = 0x40201abc, 0x80001000
for level in (2, 1, 0):
    addr = table + 8 * ((va >> (12 + 9 * level)) & 0x1FF)
    pte = mem.get(addr, 0)
    print(f"level {level}: PTE at {addr:#x} = {pte:#x}, flags {pte & 0x3FF:#05x}")
    if not pte & 1:
        raise SystemExit("page fault")
    table = (pte >> 10) << 12
    if pte & 0b1110:                          # R, W or X set: a leaf
        break
print(f"physical address: {table + (va & 0xFFF):#x}")
```

**Check.** Three memory reads to translate one address, which is why the TLB (sys-240) matters
so much. A store to the same address would also succeed (W is set); an instruction fetch would
fault (X is clear), with `scause` 12 and `stval = 0x40201abc`.
:::

## Building page tables in xv6

Page tables are made of physical pages, so the kernel first needs a **physical page allocator**.
xv6's is the simplest possible: `kinit` threads every free page between the end of the kernel
(`end`) and `PHYSTOP` onto a linked list, storing the `next` pointer *inside the free page
itself*, so the list needs no extra memory.

```c
struct run { struct run *next; };
struct { struct spinlock lock; struct run *freelist; } kmem;

void *
kalloc(void)
{
  struct run *r;

  acquire(&kmem.lock);
  r = kmem.freelist;
  if(r)
    kmem.freelist = r->next;
  release(&kmem.lock);

  if(r)
    memset((char*)r, 5, PGSIZE); // fill with junk
  return (void*)r;
}
```

`kfree` pushes a page back on the list, after filling it with 1s; the junk makes code that uses
freed or uninitialised memory fail quickly instead of working by accident.

The core of `kernel/vm.c` is `walk`, which does in software what the MMU does in hardware, but
can also *create* missing tables:

```c
pte_t *
walk(pagetable_t pagetable, uint64 va, int alloc)
{
  if(va >= MAXVA)
    panic("walk");

  for(int level = 2; level > 0; level--) {
    pte_t *pte = &pagetable[PX(level, va)];
    if(*pte & PTE_V) {
      pagetable = (pagetable_t)PTE2PA(*pte);
    } else {
      if(!alloc || (pagetable = (pde_t*)kalloc()) == 0)
        return 0;
      memset(pagetable, 0, PGSIZE);
      *pte = PA2PTE(pagetable) | PTE_V;
    }
  }
  return &pagetable[PX(0, va)];
}
```

It returns a pointer to the level-0 PTE for `va`. Notice that the kernel follows the PPN of an
entry by using the physical address directly as a pointer: that works only because the kernel
direct-maps all of RAM (below). On top of `walk`, `mappages(pagetable, va, size, pa, perm)` maps
a range page by page, writing `PA2PTE(pa) | perm | PTE_V` into each level-0 entry, and panics if
an entry is already valid (`"mappages: remap"`): remapping a live page by accident is always a
bug.

The kernel's own page table is built once, by `kvmmake`:

```c
  kvmmap(kpgtbl, UART0, UART0, PGSIZE, PTE_R | PTE_W);           // device registers
  kvmmap(kpgtbl, VIRTIO0, VIRTIO0, PGSIZE, PTE_R | PTE_W);
  ...                                                            // and the PLIC
  kvmmap(kpgtbl, KERNBASE, KERNBASE, (uint64)etext-KERNBASE, PTE_R | PTE_X);  // code
  kvmmap(kpgtbl, (uint64)etext, (uint64)etext, PHYSTOP-(uint64)etext, PTE_R | PTE_W); // data + RAM
  kvmmap(kpgtbl, TRAMPOLINE, (uint64)trampoline, PGSIZE, PTE_R | PTE_X);
  proc_mapstacks(kpgtbl);                                        // one kernel stack per slot
```

The kernel's view of memory is almost the identity: devices and RAM appear at virtual addresses
equal to their physical addresses (a **direct map**), with the code read-only and executable
and the data writable but not executable. Two things are mapped elsewhere, near the top: the
trampoline page (lesson 2), and the **kernel stacks**, each with an unmapped **guard page**
below it. A kernel stack overflow then runs into the guard page and faults, with a clear
`kerneltrap` panic, instead of silently overwriting the next process's stack.

```text
 Kernel virtual space                    Physical memory
 MAXVA ┌──────────────┐
       │ trampoline   │ ───────────────┐
       │ kstack 0     │ ───────┐       │
       │ guard (none) │        │       │
       │ kstack 1     │ ──┐    │       │
       │ guard (none) │   │    │       │  PHYSTOP ┌───────────┐
       │   ...        │   │    │       │          │ free pages│
       ├──────────────┤   └────┴───────┼────────▶ │ (some are │
       │ RAM  RW-     │ ═══════════════╪════════▶ │  stacks)  │
       │ text R-X     │ ═══════════════╪════════▶ │ kernel    │
  KERN │              │                └────────▶ │ code      │
  BASE ├──────────────┤                  KERNBASE └───────────┘
       │ devices RW-  │ ═══(same addresses)═══▶ devices
     0 └──────────────┘
```

Each process's page table maps its user memory from address 0 upwards, with the `U` bit, plus
the trapframe and the trampoline at the top without it:

```text
 MAXVA  trampoline   R-X      (shared code, no U)
        trapframe    RW-      (this process's saved registers, no U)
          ...
        heap         RW-U     (grows upwards with sbrk)
        stack        RW-U     (one page in xv6)
        guard page   ---      (U cleared: catches stack overflow)
        data         RW-U
     0  text         R-XU
```

`uvmalloc` grows the user part (allocating and mapping pages), `uvmdealloc` shrinks it,
`uvmcopy` copies it for `fork`, and `exec` builds a whole new page table, loads the program's
segments into it, adds the guard page and the stack, and only then swaps it in and frees the old
one. That order makes `exec` all-or-nothing: if anything fails, the old program is untouched and
`exec` returns -1.

The run block below builds a small Sv39 page table in a simulated physical memory, using the same
algorithm as `walk` and `mappages`, and then translates through it:

```python run
PGSIZE, V, R, W, X, U = 4096, 1, 2, 4, 8, 16

class Phys:
    """Physical memory as a dict: page address -> list of 512 PTEs (for table pages)."""
    def __init__(self, base, npages):
        self.free = [base + i * PGSIZE for i in range(npages)][::-1]
        self.pages = {}
    def kalloc(self):
        pa = self.free.pop()
        self.pages[pa] = [0] * 512
        return pa

def PX(level, va): return (va >> (12 + 9 * level)) & 0x1FF

def walk(m, root, va, alloc):
    table = root
    for level in (2, 1):
        e = m.pages[table][PX(level, va)]
        if e & V:
            table = (e >> 10) << 12
        else:
            if not alloc:
                return None
            new = m.kalloc()
            m.pages[table][PX(level, va)] = ((new >> 12) << 10) | V
            table = new
    return table, PX(0, va)               # "pointer" to the level-0 PTE

def mappages(m, root, va, size, pa, perm):
    for off in range(0, size, PGSIZE):
        table, i = walk(m, root, va + off, alloc=True)
        if m.pages[table][i] & V:
            raise RuntimeError("mappages: remap")
        m.pages[table][i] = (((pa + off) >> 12) << 10) | perm | V

def translate(m, root, va):
    loc = walk(m, root, va, alloc=False)
    if loc is None or not m.pages[loc[0]][loc[1]] & V:
        return None
    pte = m.pages[loc[0]][loc[1]]
    return ((pte >> 10) << 12) + (va & 0xFFF)

m = Phys(0x80100000, 64)
root = m.kalloc()
mappages(m, root, 0x0, 2 * PGSIZE, 0x87000000, R | X | U)          # user text, 2 pages
mappages(m, root, 0x3FFFFFF000, PGSIZE, 0x80000000, R | X)          # trampoline
print("table pages used:", len(m.pages), "(1 root + 2 for the low addresses + 2 for the high)")
for va in [0x0, 0x1234, 0x2000, 0x3FFFFFF010]:
    pa = translate(m, root, va)
    print(f"va {va:#012x} -> {'page fault' if pa is None else hex(pa)}")
```

Two pages at the bottom and one at the top of the address space needed five table pages: the
sparse layout costs a little, but an address space of 256 GiB costs only the tables it uses.

## Allocating physical memory: free lists, buddies and slabs

xv6's free list hands out exactly one page at a time, which is all xv6 needs. Real kernels need
more: a disk driver may want 64 KiB of *physically contiguous* memory, and the kernel creates
millions of small objects (inodes, process structures, network buffers) that would waste most
of a page each.

The **buddy allocator**, used by Linux for physical pages, manages blocks of $2^k$ pages
(order $k$). It keeps one free list per order. To allocate order $k$, take a block from list $k$;
if it is empty, take a block of order $k+1$, split it into two **buddies** of order $k$, use one
and put the other on list $k$ (recursively, if needed). To free a block, check whether its buddy
is also free; if so, remove the buddy from its list and **coalesce** them into one block of the
next order, and repeat. The beauty is that a block's buddy is found with one XOR: for a block at
offset `a` (from the start of the region) of size `s`, the buddy is at `a ^ s`.

```python run
class Buddy:
    def __init__(self, max_order):
        self.max = max_order
        self.free = {k: set() for k in range(max_order + 1)}
        self.free[max_order].add(0)                    # one big block at offset 0

    def alloc(self, k):
        j = k
        while j <= self.max and not self.free[j]:
            j += 1                                     # find a big enough block
        if j > self.max:
            return None
        a = min(self.free[j]); self.free[j].remove(a)
        while j > k:                                   # split down to order k
            j -= 1
            self.free[j].add(a + (1 << j))             # the upper half is a free buddy
        return a

    def free_block(self, a, k):
        while k < self.max and (a ^ (1 << k)) in self.free[k]:
            self.free[k].remove(a ^ (1 << k))          # buddy is free: merge
            a = min(a, a ^ (1 << k)); k += 1
        self.free[k].add(a)

    def show(self, label):
        lists = {k: sorted(v) for k, v in self.free.items() if v}
        print(f"{label:22} free lists (order: page offsets) {lists}")

b = Buddy(4)                                           # 16 pages
b.show("start")
x = b.alloc(0); b.show(f"alloc 1 page  -> {x}")
y = b.alloc(2); b.show(f"alloc 4 pages -> {y}")
z = b.alloc(0); b.show(f"alloc 1 page  -> {z}")
b.free_block(x, 0); b.show("free page 0")
b.free_block(z, 0); b.show("free page 1 (merges)")
b.free_block(y, 2); b.show("free 4-7 (merges)")
```

Buddies waste memory to rounding (a 5-page request takes 8) but never leave free memory in
pieces too small to merge, and every operation takes $O(\log n)$ steps.

For small objects, Jeff Bonwick's **slab allocator** (from SunOS, 1994; Linux's SLUB is a
descendant) keeps a **cache** per object type. Each cache owns **slabs**, pages carved into
equal-sized slots, and tracks which slots are free. Allocating an inode takes a free slot from a
partly full slab; freeing returns it; a slab whose objects are all free can go back to the page
allocator. Objects of one type pack tightly, allocation is a few instructions, and objects can
even be kept partly initialised between uses. The last exercise builds one.

## Page faults as a tool

A page fault is not necessarily an error. The kernel's trap handler sees `scause` 12, 13 or 15
and the faulting address in `stval`, and it can *fix* the problem and return, in which case
`sret` re-executes the faulting instruction, which now succeeds. (Like an interrupt, and unlike a
system call, `epc` is not incremented.) Three classic uses:

* **Lazy allocation.** `sbrk(n)` just increases `p->sz` and maps nothing. When the program first
  touches a new page, the fault handler checks that the address is below `p->sz` (otherwise the
  program really is at fault), allocates a zeroed page and maps it. Programs that ask for a big
  heap and use little of it cost little.
* **Demand paging** from files: `exec` maps nothing and lets faults load each code page from the
  executable on first use. Together with **eviction** to swap space this gives sys-241's page
  replacement.
* **Copy-on-write `fork`**, below.

### Copy-on-write `fork`, step by step

The design has four parts, which are exactly the parts of the project's lab:

1. **`uvmcopy` shares instead of copying.** For each page of the parent, map the *same* physical
   page in the child. If the page is writable, clear `PTE_W` in **both** parent and child and set
   a software flag `PTE_COW`, using one of the RSW bits (bit 8), to remember that the page is
   writable "really". Read-only pages (code) are simply shared.
2. **Reference counts.** A physical page may now be mapped by several processes, so `kfree` must
   not free it while any still use it. Keep a count per physical page (an array indexed by
   `pa / PGSIZE`, protected by a lock): `kalloc` sets it to 1, sharing increments it, and `kfree`
   decrements it and frees the page only at 0.
3. **The fault handler.** A store to a COW page raises a store page fault (`scause` 15). In
   `usertrap`, look up the PTE for `stval`; if it has `PTE_COW`, allocate a new page, copy the old
   contents, map the new page with `PTE_W` set and `PTE_COW` cleared, and drop one reference to
   the old page. (If the count was already 1, the process is the last user, and it may simply
   make the existing page writable.) Anything else is a real fault: kill the process.
4. **`copyout`.** When the kernel writes into user memory, for example the status in `wait` or
   the data of `read`, it writes through the *physical* address it found with `walk`, so the
   MMU never checks `PTE_W` and no fault happens. `copyout` must therefore do the COW copy itself
   before writing, or the kernel would scribble on a page that another process shares.

Finally, flush the TLB (`sfence.vma`) after changing PTEs of the running process, so the hardware
stops using the old read-only translation.

:::example How many copies does copy-on-write save?
**Problem.** A process has 300 user pages: 40 of code (read-only), 260 writable. It forks; the
child writes to 3 pages and then calls `exec`; meanwhile the parent writes to 10 pages. How many
page copies do eager and copy-on-write `fork` make, and how many physical pages are in use just
before the child's `exec`?

**Plan.** Eager `fork` copies everything at once. COW copies one page per first write to a
shared writable page, by whichever process writes first.

**Solution.**

1. Eager: 300 copies (xv6's `uvmcopy` copies code pages too). Pages in use before `exec`:
   300 + 300 = 600.
2. COW: no copies at `fork`. The child's 3 writes copy 3 pages. The parent's 10 writes: if they
   hit pages the child has not copied, each copies a page; if one hits a page the child already
   copied, the original's count is now 1 and the parent just makes it writable again.
   Assume no overlap: 3 + 10 = **13 copies**.
3. Pages in use: 300 shared originals + 13 private copies = 313.

```python run
def cow_fork(writable, child_writes, parent_writes):
    ref = {pg: 2 for pg in range(300)}       # every page shared by two processes
    copies = 0
    for who, pages in (("child", child_writes), ("parent", parent_writes)):
        for pg in pages:
            if pg in writable:
                if ref[pg] > 1:
                    ref[pg] -= 1
                    copies += 1                # allocate + copy
                # else: last user, just set PTE_W again
    return copies

writable = set(range(40, 300))
print("COW copies, no overlap:  ", cow_fork(writable, [50, 51, 52], range(100, 110)))
print("COW copies, with overlap:", cow_fork(writable, [50, 51, 52], [50, 51] + list(range(100, 108))))
print("eager copies:            ", 300)
```

**Check.** With overlap (the parent writes two of the pages the child already copied) there are
only 11 copies, because those two originals are down to one reference. After the child's `exec`
frees its address space, all remaining shared pages drop to a count of 1 and belong to the parent
alone, still marked COW; the next write to each just turns `PTE_W` back on without copying.
:::

:::warning Common mistakes
1. **Confusing PTE and physical-address layouts.** The PPN sits at bit 10 of a PTE but at bit 12
   of an address: use `PA2PTE` and `PTE2PA`, never a single shift.
2. **Forgetting that non-leaf PTEs have R = W = X = 0.** Setting R on a pointer to a lower table
   turns it into a gigapage or megapage leaf, mapping a huge region to the wrong place.
3. **Leaving `U` set on kernel-only pages, or clearing it on user pages.** The trapframe and
   trampoline must not be user-accessible; user pages must be, or every user access faults.
4. **Forgetting the TLB.** After changing a PTE of an address space that is in use, run
   `sfence.vma`; otherwise the hardware may keep using the stale translation.
5. **Freeing a shared page.** With copy-on-write, `kfree` must decrement a reference count, not
   free unconditionally, or the other process keeps using a page now on the free list.
6. **Handling COW only in the fault handler.** The kernel's own writes into user memory
   (`copyout`) bypass the MMU's write check and must do the copy themselves.
7. **Treating every page fault as fixable.** A lazy or COW handler must check that the address
   is below `p->sz`, is not the guard page, and has the right kind of PTE; anything else is a
   genuine bug in the program, which must be killed.
:::

:::quiz Quick check
- q: "In Sv39, which bits of a virtual address index the root (level-2) page table?"
  options: ["Bits 11–0", "Bits 20–12", "Bits 29–21", "Bits 38–30"]
  answer: D
  solution: |
    1. The 12-bit offset is bits 11–0 (A).
    2. Above it come three 9-bit indexes: VPN[0] in bits 20–12 (B), VPN[1] in 29–21 (C) and VPN[2] in 38–30.
    3. The walk starts at the root with VPN[2], so **D**.
- q: "A PTE has the value `0x21fd0817`. Which statements are true? Select all that apply."
  type: multi
  options: ["It is valid", "It is a leaf (it maps a page rather than pointing to a table)", "User code may write the page", "It maps physical page `0x87f42000`", "The page is executable"]
  answer: [A, B, C, D]
  solution: |
    1. The low 10 bits are `0x017` = binary `00 0001 0111`: V (bit 0), R (bit 1), W (bit 2) and U (bit 4) are set; X (bit 3) is clear.
    2. V set: valid (A). R or W set: a leaf (B). W and U: user code may write (C). X clear: not executable, so E is false.
    3. PPN = `0x21fd0817 >> 10` = `0x87f42`, so the page starts at `0x87f42000` (D).
- q: "With copy-on-write `fork`, why must `copyout` check for COW pages itself?"
  options: ["Because `copyout` runs in user mode", "Because the kernel writes through the physical address it found with `walk`, so the MMU never checks `PTE_W` and no page fault occurs", "Because COW pages are not in the page table", "It does not need to; the fault handler covers it"]
  answer: B
  solution: |
    1. xv6's kernel writes user memory by translating the user address in software (`walkaddr`) and writing to the physical address through the kernel's direct map.
    2. The kernel's mapping of that physical page is writable, so the write succeeds silently, modifying a page that another process shares. So `copyout` must notice `PTE_COW` and copy first: **B**.
    3. A and C are false; D is exactly the bug the lab's tests catch.
- q: "In a buddy allocator managing 16 pages, a free block of order 2 (4 pages) starts at page 8. Where is its buddy?"
  options: ["Page 4", "Page 12", "Page 0", "Page 10"]
  answer: B
  solution: |
    1. The buddy of a block at offset `a` of size `s` is at `a ^ s`.
    2. `8 ^ 4 = 12`, so the buddy is pages 12–15: **B**.
    3. Together, 8–15 form an aligned block of order 3. Pages 4–7 (A) are the buddy of pages 0–3, not of 8–11.
:::

## Exercises

:::exercise [easy] Split an Sv39 address
Write `split(va)` that returns `(vpn2, vpn1, vpn0, offset)` for a Sv39 virtual address, and
`valid_xv6(va)` that returns `True` exactly when `0 <= va < MAXVA` with xv6's
`MAXVA = 2**38`.

```python starter
MAXVA = 1 << 38

def split(va):
    pass

def valid_xv6(va):
    pass
```

```python tests
assert split(0x40201abc) == (1, 1, 1, 0xabc)
assert split(0) == (0, 0, 0, 0)
assert split(0x3FFFFFF000) == (255, 511, 511, 0)
assert split((511 << 30) | (2 << 21) | (3 << 12) | 4) == (511, 2, 3, 4)
assert valid_xv6(0x3FFFFFFFFF) and valid_xv6(0)
assert not valid_xv6(MAXVA), "MAXVA itself is one past the end"
assert not valid_xv6(-1)
```

:::solution
```python
MAXVA = 1 << 38

def split(va):
    return ((va >> 30) & 0x1FF, (va >> 21) & 0x1FF, (va >> 12) & 0x1FF, va & 0xFFF)

def valid_xv6(va):
    return 0 <= va < MAXVA
```
Each index is 9 bits, so it is masked with `0x1FF` (511) after shifting by 12, 21 or 30. The
xv6 trampoline sits at `MAXVA - 4096 = 0x3FFFFFF000`, which gives VPN[2] = 255: the last entry
of the *lower half* of the root table, since xv6 avoids the upper half.
:::
:::

:::exercise [easy] Encode and decode PTEs
Write `make_pte(pa, perm)` returning `PA2PTE(pa) | perm | V` (raise `ValueError` if `pa` is not a
multiple of 4096), `pte_pa(pte)` returning the physical address, and `perm_str(pte)` returning a
5-character string over `"VRWXU"` with `-` for clear bits (as in the lesson).

```python starter
V, R, W, X, U = 1, 2, 4, 8, 16

def make_pte(pa, perm):
    pass

def pte_pa(pte):
    pass

def perm_str(pte):
    pass
```

```python tests
assert make_pte(0x87F42000, R | W | U) == 0x21FD0817
assert pte_pa(0x21FD0817) == 0x87F42000
assert perm_str(0x21FD0817) == "VRW-U"
assert perm_str(make_pte(0x80000000, R | X)) == "VR-X-"
assert perm_str(0x20000801) == "V----", "a pointer to the next table"
assert pte_pa(make_pte(0x12345000, 0)) == 0x12345000
try:
    make_pte(0x87F42010, R)
    assert False, "an unaligned physical address cannot be mapped"
except ValueError:
    pass
```

:::solution
```python
V, R, W, X, U = 1, 2, 4, 8, 16

def make_pte(pa, perm):
    if pa % 4096:
        raise ValueError("physical address not page-aligned")
    return ((pa >> 12) << 10) | perm | V

def pte_pa(pte):
    return (pte >> 10) << 12

def perm_str(pte):
    return "".join(c if pte & b else "-" for c, b in zip("VRWXU", (V, R, W, X, U)))
```
The shift by 12 removes the offset bits; the shift by 10 makes room for the flags. A single
shift by 2 gives the same bits for an aligned address, which is why buggy code that does this
seems to work until it meets an address whose low bits are not zero.
:::
:::

:::exercise [medium] `walk` and `mappages`
Represent physical memory as a dict `pages` from page address to a list of 512 integers, and use
the provided `kalloc`. Write `walk(pages, root, va, alloc)` returning `(table_addr, index)` for
`va`'s level-0 PTE, creating missing intermediate tables when `alloc` is true (returning `None`
when a table is missing and `alloc` is false), and `mappages(pages, root, va, size, pa, perm)`
that maps the range, raising `ValueError` for unaligned `va` or `size`, or for a zero `size`,
and `RuntimeError("remap")` if a page is already mapped.

```python starter
V = 1
NEXT = [0x80200000]

def kalloc(pages):
    pa = NEXT[0]
    NEXT[0] += 4096
    pages[pa] = [0] * 512
    return pa

def walk(pages, root, va, alloc):
    pass

def mappages(pages, root, va, size, pa, perm):
    pass
```

```python tests
pages = {}
root = kalloc(pages)
assert walk(pages, root, 0x1000, False) is None
mappages(pages, root, 0x1000, 0x3000, 0x87000000, 2 | 4 | 16)
assert len(pages) == 3, "root + one level-1 + one level-0 table"
t, i = walk(pages, root, 0x2000, False)
assert i == 2 and pages[t][i] == ((0x87001000 >> 12) << 10) | 2 | 4 | 16 | V
mappages(pages, root, 0x3FFFFFF000, 0x1000, 0x80000000, 2 | 8)
assert len(pages) == 5
t, i = walk(pages, root, 0x3FFFFFF000, False)
assert (pages[t][i] >> 10) << 12 == 0x80000000
try:
    mappages(pages, root, 0x3000, 0x1000, 0x88000000, 2)
    assert False, "0x3000 is already mapped"
except RuntimeError:
    pass
for bad in [(0x1001, 0x1000), (0x5000, 0x800), (0x5000, 0)]:
    try:
        mappages(pages, root, bad[0], bad[1], 0x88000000, 2)
        assert False, f"{bad} should be rejected"
    except ValueError:
        pass
```

:::hint
Translate xv6's `walk` line by line: for levels 2 and 1, look at entry `PX(level, va)` of the
current table; if valid, follow `(pte >> 10) << 12`; otherwise allocate, store
`((new >> 12) << 10) | V`, and continue there. At the end return the level-0 table and
`PX(0, va)`.
:::

:::solution
```python
V = 1
NEXT = [0x80200000]

def kalloc(pages):
    pa = NEXT[0]
    NEXT[0] += 4096
    pages[pa] = [0] * 512
    return pa

def PX(level, va):
    return (va >> (12 + 9 * level)) & 0x1FF

def walk(pages, root, va, alloc):
    table = root
    for level in (2, 1):
        e = pages[table][PX(level, va)]
        if e & V:
            table = (e >> 10) << 12
        else:
            if not alloc:
                return None
            new = kalloc(pages)
            pages[table][PX(level, va)] = ((new >> 12) << 10) | V
            table = new
    return table, PX(0, va)

def mappages(pages, root, va, size, pa, perm):
    if va % 4096 or size % 4096 or size == 0:
        raise ValueError("unaligned or empty range")
    for off in range(0, size, 4096):
        t, i = walk(pages, root, va + off, True)
        if pages[t][i] & V:
            raise RuntimeError("remap")
        pages[t][i] = (((pa + off) >> 12) << 10) | perm | V
```
Three consecutive pages share one level-0 table, so the first mapping costs two new tables;
the trampoline at the top of the address space needs two more. In C, xv6 frees nothing if
`mappages` fails half-way: the caller (`uvmalloc`, `uvmcopy`) cleans up the pages it already
mapped with `uvmunmap`.
:::
:::

:::exercise [medium] A buddy allocator
Implement `Buddy(max_order)` managing $2^{\text{max\_order}}$ pages, with `alloc(k)` returning the
**lowest** page offset of a free block of order $k$ (splitting larger blocks as needed; `None`
if impossible) and `free(a, k)` returning a block and coalescing with free buddies. Add
`free_pages()` returning the total number of free pages.

```python starter
class Buddy:
    def __init__(self, max_order):
        pass

    def alloc(self, k):
        pass

    def free(self, a, k):
        pass

    def free_pages(self):
        pass
```

```python tests
b = Buddy(4)
assert b.free_pages() == 16
assert b.alloc(0) == 0
assert b.alloc(0) == 1
assert b.alloc(1) == 2
assert b.alloc(2) == 4
assert b.alloc(3) == 8
assert b.free_pages() == 0 and b.alloc(0) is None
b.free(1, 0)
assert b.free_pages() == 1
b.free(0, 0)
assert b.alloc(1) == 0, "pages 0 and 1 merged into an order-1 block"
b.free(0, 1); b.free(2, 1); b.free(4, 2); b.free(8, 3)
assert b.free_pages() == 16
assert b.alloc(4) == 0, "everything merged back into one block"
c = Buddy(3)
assert c.alloc(3) == 0 and c.alloc(0) is None
c.free(0, 3)
assert c.alloc(2) == 0 and c.alloc(2) == 4 and c.alloc(2) is None
```

:::hint
One set of free offsets per order. `alloc`: find the smallest order $j \ge k$ with a free block,
take its lowest offset, and while $j > k$, decrease $j$ and free the upper half `a + 2**j`. `free`:
while the buddy `a ^ (1 << k)` is in the free set of order $k$ (and $k$ is below the maximum),
remove it, set `a` to the lower of the two, and increase $k$.
:::

:::solution
```python
class Buddy:
    def __init__(self, max_order):
        self.max = max_order
        self.lists = {k: set() for k in range(max_order + 1)}
        self.lists[max_order].add(0)

    def alloc(self, k):
        j = k
        while j <= self.max and not self.lists[j]:
            j += 1
        if j > self.max:
            return None
        a = min(self.lists[j])
        self.lists[j].remove(a)
        while j > k:
            j -= 1
            self.lists[j].add(a + (1 << j))
        return a

    def free(self, a, k):
        while k < self.max and (a ^ (1 << k)) in self.lists[k]:
            self.lists[k].remove(a ^ (1 << k))
            a &= ~(1 << k)
            k += 1
        self.lists[k].add(a)

    def free_pages(self):
        return sum(len(s) << k for k, s in self.lists.items())
```
`a &= ~(1 << k)` is a neat way to take the lower of a block and its buddy: they differ only in
bit `k`. Linux's allocator also keeps free lists per memory zone and per CPU, and a
`/proc/buddyinfo` file shows how many free blocks of each order there are, a quick measure of how
fragmented physical memory has become.
:::
:::

:::exercise [hard] Copy-on-write `fork`
Model a machine with physical pages and per-process page tables. Physical memory is a dict
`data[pa] -> bytearray(4096)` with reference counts `ref[pa]`. A page table is a dict
`vpn -> {"pa": pa, "W": bool, "COW": bool}`. Implement in class `Mem`:

* `fork(parent_pt)`: return a child page table sharing every page. Writable pages become
  read-only and COW in **both** tables; read-only pages are just shared. Increment `ref`.
* `store(pt, va, value)`: a user store of one byte. If the page is writable, write. If it is COW,
  handle the fault: if `ref[pa] == 1` just make it writable (clear COW); otherwise allocate a new
  page (`self.kalloc()`), copy, decrement the old page's count, remap writable, then write.
  Otherwise raise `PermissionError` (a real fault).
* `load(pt, va)`: return the byte.
* `free_pt(pt)`: drop one reference to each page, freeing (deleting from `data` and `ref`) pages
  that reach 0.

Count copies in `self.copies`.

```python starter
class Mem:
    def __init__(self):
        self.data, self.ref, self.next, self.copies = {}, {}, 0x80000000, 0

    def kalloc(self):
        pa = self.next
        self.next += 4096
        self.data[pa] = bytearray(4096)
        self.ref[pa] = 1
        return pa

    def fork(self, parent_pt):
        pass

    def store(self, pt, va, value):
        pass

    def load(self, pt, va):
        pass

    def free_pt(self, pt):
        pass
```

```python tests
m = Mem()
parent = {0: {"pa": m.kalloc(), "W": False, "COW": False},     # code
          1: {"pa": m.kalloc(), "W": True, "COW": False},      # data
          2: {"pa": m.kalloc(), "W": True, "COW": False}}
m.store(parent, 0x1000, 7)
child = m.fork(parent)
assert m.copies == 0 and len(m.data) == 3, "fork copies nothing"
assert not parent[1]["W"] and parent[1]["COW"] and child[1]["COW"], "both sides become COW"
assert child[0] == {"pa": parent[0]["pa"], "W": False, "COW": False}, "code is just shared"
assert m.load(child, 0x1000) == 7
m.store(child, 0x1000, 9)
assert m.copies == 1 and m.load(child, 0x1000) == 9 and m.load(parent, 0x1000) == 7
assert child[1]["W"] and not child[1]["COW"]
m.store(parent, 0x1004, 5)
assert m.copies == 1, "the parent is now the only user of the original: no copy"
assert parent[1]["W"] and m.load(parent, 0x1004) == 5
try:
    m.store(child, 0x10, 1)
    assert False, "writing the code page is a real fault"
except PermissionError:
    pass
m.free_pt(child)
assert len(m.data) == 3 and all(r == 1 for r in m.ref.values()), "the child's private copy is freed"
m.store(parent, 0x2000, 1)
assert m.copies == 1, "page 2 is COW but unshared after the child exits"
m.free_pt(parent)
assert m.data == {} and m.ref == {}
```

:::hint
`va // 4096` is the virtual page number and `va % 4096` the offset. In `fork`, mutate the
parent's entries (clear `W`, set `COW`) for pages that were writable, then give the child a
*copy* of each entry dict, not the same dict object, or a later change to one would change
both.
:::

:::solution
```python
class Mem:
    def __init__(self):
        self.data, self.ref, self.next, self.copies = {}, {}, 0x80000000, 0

    def kalloc(self):
        pa = self.next
        self.next += 4096
        self.data[pa] = bytearray(4096)
        self.ref[pa] = 1
        return pa

    def fork(self, parent_pt):
        child = {}
        for vpn, e in parent_pt.items():
            if e["W"] or e["COW"]:
                e["W"], e["COW"] = False, True
            child[vpn] = dict(e)
            self.ref[e["pa"]] += 1
        return child

    def store(self, pt, va, value):
        e = pt[va // 4096]
        if not e["W"]:
            if not e["COW"]:
                raise PermissionError("store page fault")
            old = e["pa"]
            if self.ref[old] > 1:                    # still shared: copy
                new = self.kalloc()
                self.data[new][:] = self.data[old]
                self.ref[old] -= 1
                e["pa"] = new
                self.copies += 1
            e["W"], e["COW"] = True, False
        self.data[e["pa"]][va % 4096] = value

    def load(self, pt, va):
        e = pt[va // 4096]
        return self.data[e["pa"]][va % 4096]

    def free_pt(self, pt):
        for e in pt.values():
            pa = e["pa"]
            self.ref[pa] -= 1
            if self.ref[pa] == 0:
                del self.ref[pa], self.data[pa]
        pt.clear()
```
The `ref == 1` shortcut is what makes the common pattern cheap: after the child execs or exits,
the parent's COW pages are unshared, and each first write merely flips `W` back on. In the C lab
the same logic runs in `usertrap` for `scause == 15` and again in `copyout`, the reference
counts live in an array indexed by `(pa - KERNBASE) / PGSIZE` under a spinlock, and the COW flag
is the RSW bit `1L << 8`. Note that `fork` must also mark the *parent's* pages read-only; forget
that and the parent's writes silently change the child's memory.
:::
:::

:::exercise [hard] A slab allocator
Build `SlabCache(obj_size, page_size=4096)` on top of a page allocator given as two functions
`get_page()` (returns a page id, or `None` when memory is exhausted) and `put_page(pid)`. Each
slab is one page holding `page_size // obj_size` objects. `alloc()` returns an object handle
`(page_id, slot)`, preferring a slab that is **partly full** (choose the one with the fewest free
slots, then the lowest page id; within a slab, the lowest free slot), and only then an empty slab
the cache still holds, and only then a fresh page; it returns `None` if no page is available.
`free(obj)` returns the slot; the cache keeps **at most one** completely empty slab and returns
any other empty slab to the page allocator at once. `stats()` returns
`(slabs_held, objects_in_use)`.

```python starter
class SlabCache:
    def __init__(self, obj_size, get_page, put_page, page_size=4096):
        pass

    def alloc(self):
        pass

    def free(self, obj):
        pass

    def stats(self):
        pass
```

```python tests
pool = list(range(10, 14))[::-1]           # four pages: 10, 11, 12, 13
returned = []
def get_page():
    return pool.pop() if pool else None
def put_page(p):
    returned.append(p)
    pool.append(p)
c = SlabCache(1024, get_page, put_page)    # 4 objects per slab
objs = [c.alloc() for _ in range(6)]
assert objs[:4] == [(10, 0), (10, 1), (10, 2), (10, 3)]
assert objs[4:] == [(11, 0), (11, 1)]
assert c.stats() == (2, 6)
c.free((10, 2))
assert c.alloc() == (10, 2), "slab 10 has fewer free slots than slab 11"
c.free((11, 0)); c.free((11, 1))
assert c.stats() == (2, 4), "one empty slab is kept"
assert returned == []
for o in [(10, 0), (10, 1), (10, 2), (10, 3)]:
    c.free(o)
assert c.stats() == (1, 0) and len(returned) == 1, "a second empty slab is given back"
big = SlabCache(2048, get_page, put_page)
got = [big.alloc() for _ in range(9)]
assert got[-1] is None, "only 4 pages exist in total; one is held by the first cache"
assert sum(o is not None for o in got) == 6, "three free pages, two 2048-byte objects each"
```

:::hint
Keep a dict `slabs: page_id -> set of free slots`. For `alloc`, compute the partial slabs
(free set neither empty nor full), pick with `min(partial, key=lambda p: (len(free[p]), p))`;
if there are none, use any completely free slab; if none, call `get_page()`. For `free`, after
returning the slot, if the slab is now completely free and another completely free slab exists,
give this one back.
:::

:::solution
```python
class SlabCache:
    def __init__(self, obj_size, get_page, put_page, page_size=4096):
        self.per = page_size // obj_size
        self.get_page, self.put_page = get_page, put_page
        self.slabs = {}                         # page id -> set of free slots

    def _empty(self):
        return [p for p, f in self.slabs.items() if len(f) == self.per]

    def alloc(self):
        partial = [p for p, f in self.slabs.items() if 0 < len(f) < self.per]
        if partial:
            p = min(partial, key=lambda q: (len(self.slabs[q]), q))
        else:
            empty = self._empty()
            if empty:
                p = min(empty)
            else:
                p = self.get_page()
                if p is None:
                    return None
                self.slabs[p] = set(range(self.per))
        slot = min(self.slabs[p])
        self.slabs[p].remove(slot)
        return (p, slot)

    def free(self, obj):
        p, slot = obj
        self.slabs[p].add(slot)
        if len(self.slabs[p]) == self.per and len(self._empty()) > 1:
            del self.slabs[p]
            self.put_page(p)

    def stats(self):
        used = sum(self.per - len(f) for f in self.slabs.values())
        return len(self.slabs), used
```
Preferring the *fullest* partial slab packs objects into few pages, so other slabs empty out
and can be returned: the same idea as best-fit packing. Keeping one empty slab avoids
**thrashing**, where a cache alternately frees and re-allocates a page as an object count
oscillates around a slab boundary. Bonwick's original paper, "The Slab Allocator: An
Object-Caching Kernel Memory Allocator" (USENIX 1994), adds per-CPU caches and colouring of slab
start offsets to spread objects across cache lines.
:::
:::

:::summary
- **Sv39** splits a virtual address into three 9-bit VPNs and a 12-bit offset; each 4 KiB table holds 512 PTEs with a 44-bit PPN and flags V, R, W, X, U, G, A, D and two software bits. R = W = X = 0 marks a pointer to the next table; `satp` holds the root.
- xv6 allocates physical pages from a free list threaded through the free pages; `walk` finds (and optionally creates) the level-0 PTE for an address, and `mappages` fills PTEs for a range.
- The kernel page table direct-maps devices and RAM (code R-X, data RW-), and maps the trampoline and per-process kernel stacks (with **guard pages**) near the top. Each process's table maps its text, data, guard page, stack and heap with `U`, plus the trapframe and trampoline without it.
- Real kernels add a **buddy allocator** (blocks of $2^k$ pages, buddy at `a ^ size`, coalescing on free) and **slab allocators** for small objects.
- Page faults can be fixed and the instruction retried: **lazy allocation**, demand paging and **copy-on-write `fork`**, which shares pages read-only with a software COW bit, keeps reference counts, copies on the first store fault, and must also be handled in `copyout`.
:::
