---
title: "Dynamic memory: malloc and free"
minutes: 80
objectives:
  - "Describe the stack, the heap and static storage, and the lifetime of an object in each"
  - "Allocate, resize and release memory with `malloc`, `calloc`, `realloc` and `free`, checking every result"
  - "Grow an array of unknown final size by doubling, and explain why that costs amortised constant time"
  - "Decide who owns a block of memory and document it in a function's contract"
  - "Find leaks, use-after-free and double frees with Valgrind and AddressSanitizer"
---

Every array in the last lesson had a size fixed when you wrote the program: `int a[100]`,
`char buf[64]`. Real programs rarely know their sizes in advance. A program that reads a
file of numbers does not know whether there will be ten or ten million; a text editor does
not know how long your document will become. And lesson 3 left a puzzle unsolved: a
function cannot return the address of its local variable, because the variable dies when the
function returns. So how does a C function build something, such as a string or a list, and
hand it back to its caller? Python does this for you every time you write `[]` or `+` on
strings. In C you do it yourself, with two functions, `malloc` and `free`, and this lesson
shows how to use them without leaking or corrupting memory.

## Three places an object can live

Every object in a C program has a **storage duration**: the stretch of time during which its
memory belongs to it. There are three that matter here.

| Storage | Where | Created | Destroyed | Example |
|---|---|---|---|---|
| **Static** | data segment | when the program starts | when it ends | global variables, `static` locals, string literals |
| **Automatic** | the **stack** | when its block is entered | when the block is left | ordinary local variables and parameters |
| **Allocated** | the **heap** | when you call `malloc` | when you call `free` | anything whose size or lifetime is decided at run time |

The **stack** is a region the processor manages with one register, the stack pointer: a
function call moves it down to make room for the new frame, and the return moves it back up.
That is extremely fast, but it means locals cannot outlive their function, and the whole
stack is small (8 MB by default on Linux). The **heap** is a large pool of memory managed by
a library, the **allocator**. You ask it for a block of a given size, it gives you the
address, and the block stays yours until you give it back, however many functions return in
between.

This program prints one address from each region:

```c
#include <stdio.h>
#include <stdlib.h>

int global_counter = 7;              /* static storage: lives for the whole run */

int main(void)
{
    int local = 1;                   /* automatic storage: on the stack */
    int *heap = malloc(sizeof *heap);/* allocated storage: on the heap */
    const char *text = "hello";      /* string literal: read-only data */

    printf("code     main             %p\n", (void *)main);
    printf("literal  \"hello\"          %p\n", (void *)text);
    printf("global   global_counter   %p\n", (void *)&global_counter);
    printf("heap     *heap            %p\n", (void *)heap);
    printf("stack    local            %p\n", (void *)&local);
    free(heap);
    return 0;
}
```

```text
code     main             0x55d133a091a9
literal  "hello"          0x55d133a0a004
global   global_counter   0x55d133a0c010
heap     *heap            0x55d14d6fa2a0
stack    local            0x7fffe9da4304
```

The exact numbers change on every run (address space layout randomisation, lesson 3), but
the picture does not. The program's machine code sits low, then the read-only data, then
the globals, then the heap, which grows upwards; the stack sits near the top of the address
space and grows downwards towards it:

```text
 high addresses   ┌──────────────────────┐
                  │ stack  (grows down)  │  locals, parameters, return addresses
                  │          │           │
                  │          ▼           │
                  │                      │  (unused gap)
                  │          ▲           │
                  │          │           │
                  │ heap   (grows up)    │  malloc'd blocks
                  ├──────────────────────┤
                  │ globals, statics     │  data and bss segments
                  │ string literals      │  read-only data
                  │ machine code         │  text segment
 low addresses    └──────────────────────┘
```

## malloc and free

`malloc(n)` (memory allocate), declared in `<stdlib.h>`, asks the allocator for a block of
`n` bytes and returns its address as a `void *`, a **generic pointer** that converts
automatically to any other object pointer type. If no memory is available it returns
`NULL`. `free(p)` gives the block back.

The safest way to write the size is `count * sizeof *p`: "as many bytes as `count` of
whatever `p` points at". If you later change `p` from `int *` to `long *`, the size follows
automatically.

```c
#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    int n;
    printf("How many squares? ");
    if (scanf("%d", &n) != 1 || n <= 0) {
        return 1;
    }
    int *sq = malloc(n * sizeof *sq);    /* room for n ints, chosen at run time */
    if (sq == NULL) {
        fprintf(stderr, "out of memory\n");
        return 1;
    }
    for (int i = 0; i < n; i++) {
        sq[i] = i * i;                   /* use it exactly like an array */
    }
    printf("last square: %d, block of %zu bytes at %p\n",
           sq[n - 1], n * sizeof *sq, (void *)sq);
    free(sq);                            /* give it back */
    sq = NULL;
    return 0;
}
```

Two runs, typing 10 and then 40000:

```text
How many squares? last square: 81, block of 40 bytes at 0x557a5006f2c0
How many squares? last square: 1599920001, block of 160000 bytes at 0x7f3e93a4f010
```

Because `sq[i]` means `*(sq + i)` (lesson 4), a pointer to a heap block is used exactly like
an array. Notice that the big block landed at a very different address: glibc's allocator
serves large requests (128 KiB or more by default) straight from the operating system with a
separate mapping, rather than from the main heap.

The rest of the family:

* `calloc(count, size)` allocates `count * size` bytes **and sets them all to zero**. It also
  checks that `count * size` does not overflow, which a hand-written multiplication does not.
* `realloc(p, new_size)` resizes the block at `p`, keeping its contents (up to the smaller
  of the old and new sizes). It may extend the block in place or move it, so it returns the
  possibly new address.
* `free(NULL)` is allowed and does nothing, which simplifies clean-up code.

`malloc` does not clear the block: its bytes are **indeterminate**, and reading them before
writing is a bug (Valgrind reports it as "Conditional jump or move depends on uninitialised
value(s)"). Use `calloc` when you want zeros.

:::note Why `sq = NULL` after `free`?
After `free(sq)`, the variable `sq` still holds the old address, now a **dangling pointer**.
Setting it to `NULL` means an accidental later use crashes immediately instead of quietly
reading reused memory, and a second `free(sq)` becomes a harmless `free(NULL)`.
:::

## Growing an array with realloc

The classic use of the heap is an array that grows as data arrives, which is exactly what
Python's `list` does behind `append`. Keep three things: a pointer to the block, the number
of elements in use (the **length**) and the number the block can hold (the **capacity**).
When the length reaches the capacity, make the block bigger.

How much bigger? If you add one slot each time, every append when full copies the whole
array, and $n$ appends copy $1 + 2 + \dots + (n-1) \approx n^2/2$ elements: quadratic. If you
**double** the capacity instead, copies happen only at sizes $1, 2, 4, 8, \dots$, and the
total copied is $1 + 2 + 4 + \dots < 2n$. Spread over $n$ appends that is fewer than 2
copies each: **amortised constant time**. (CPython grows lists by about 1.125 times plus a
little, and many C libraries use 1.5 or 2; any constant factor greater than 1 gives the
amortised bound.)

```python run
def total_copies(n, grow):
    cap, length, copies = 1, 0, 0
    for _ in range(n):
        if length == cap:
            copies += length          # realloc may have to copy every element
            cap = grow(cap)
        length += 1
    return copies

for n in [1_000, 10_000, 100_000]:
    plus_one = total_copies(n, lambda c: c + 1)
    doubling = total_copies(n, lambda c: 2 * c)
    print(f"n = {n:>7}: +1 growth copies {plus_one:>13,}   doubling copies {doubling:>7,}")
```

:::example Reading an unknown number of values
**Problem.** Write `read_all`, which reads integers from standard input until the input
ends and returns them all, however many there are.

**Plan.** Start with capacity 4 and double when full. The function returns a heap block,
which the **caller** must free; that is part of its contract, so say it in the comment. The
count goes out through a pointer parameter, the pattern from lesson 3. Be careful with
`realloc`: if it fails it returns `NULL` but leaves the old block untouched, so never write
`data = realloc(data, ...)` directly, which would lose your only pointer to the old block.

**Solution.**

1. Allocate the first block and check it.
2. In the loop, before storing, grow if `len == cap`: call `realloc` into a temporary, check
   it, then update `data` and `cap`.
3. Store the value and advance `len`.
4. At the end, report the count and return the block.

```c
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>

/* Read ints from stdin until end of input. Returns a malloc'd array
   (the caller must free it) and stores the count in *count.
   Returns NULL if memory runs out. */
int *read_all(size_t *count)
{
    size_t len = 0, cap = 4;
    int *data = malloc(cap * sizeof *data);
    if (data == NULL) {
        return NULL;
    }
    int x;
    while (scanf("%d", &x) == 1) {
        if (len == cap) {                         /* full: double the capacity */
            size_t new_cap = 2 * cap;
            uintptr_t old = (uintptr_t)data;      /* remember the address as a number */
            int *bigger = realloc(data, new_cap * sizeof *data);
            if (bigger == NULL) {                 /* old block is still valid */
                free(data);
                return NULL;
            }
            printf("  grew %zu -> %zu, block %s\n", cap, new_cap,
                   (uintptr_t)bigger == old ? "extended in place" : "moved");
            data = bigger;
            cap = new_cap;
        }
        data[len++] = x;
    }
    *count = len;
    return data;
}

int main(void)
{
    size_t n;
    int *v = read_all(&n);
    if (v == NULL) {
        fprintf(stderr, "out of memory\n");
        return 1;
    }
    long long sum = 0;
    for (size_t i = 0; i < n; i++) {
        sum += v[i];
    }
    printf("read %zu numbers, sum %lld\n", n, sum);
    free(v);
    return 0;
}
```

Feeding it the numbers 1 to 20 (`seq 1 20 | ./readall`):

```text
  grew 4 -> 8, block moved
  grew 8 -> 16, block moved
  grew 16 -> 32, block extended in place
read 20 numbers, sum 210
```

**Check.** $1 + 2 + \dots + 20 = 210$, and the capacity went 4, 8, 16, 32, as planned.
Sometimes `realloc` could extend the block where it was (the memory after it was free), and
sometimes it had to move it and copy the contents; your code must work either way, which is
why it always uses the returned pointer. We compared addresses as integers (`uintptr_t`)
because using the old pointer value after `realloc` has freed it is not allowed. Run under
Valgrind, the program reports no errors and no leaks.
:::

## Ownership: who calls free?

The compiler does not track heap blocks, so every program needs a rule, kept in your head
and in comments, about which piece of code is responsible for freeing each block. That piece
of code **owns** the block. Three conventions cover most C code:

1. **The allocator frees.** A module that creates something provides a matching destroy
   function: `fopen`/`fclose`, `matrix_new`/`matrix_free`. Callers never call `free` on its
   pointers directly.
2. **The caller frees what it receives.** A function documented as "returns a newly
   allocated string; the caller must free it" transfers ownership. POSIX's `strdup` works
   this way.
3. **Borrowing.** A function that only reads, such as `strlen(const char *s)`, takes a
   pointer but never frees it. The `const` hints at this.

Every block must be freed **exactly once**, by its owner, **after** the last use. Breaking
that rule gives the three classic heap bugs:

| Bug | What happens | Typical symptom |
|---|---|---|
| **Memory leak** | a block is never freed | memory use grows until the program is killed |
| **Use after free** | a block is used after `free` | reads garbage, or corrupts a block the allocator has handed to someone else |
| **Double free** | a block is freed twice | the allocator's lists are corrupted; glibc often aborts |

A leak in a program that runs for a second is harmless (the operating system reclaims
everything at exit), but a leak in a server, a browser or a game that runs for days is fatal.
Use after free is worse still: it is one of the commonest causes of security holes in C and
C++ programs, because an attacker who controls what gets allocated into the freed block
controls what your stale pointer reads.

:::example Finding a leak with Valgrind
**Problem.** This program works, but it leaks. Find where.

```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

char *shout(const char *s)               /* returns a new, upper-cased copy */
{
    size_t n = strlen(s);
    char *out = malloc(n + 1);
    if (out == NULL) {
        return NULL;
    }
    for (size_t i = 0; i <= n; i++) {    /* <= copies the '\0' too */
        char c = s[i];
        out[i] = (c >= 'a' && c <= 'z') ? c - 'a' + 'A' : c;
    }
    return out;
}

int main(void)
{
    const char *words[] = {"one", "two", "three"};
    for (int i = 0; i < 3; i++) {
        printf("%s\n", shout(words[i]));   /* the copy is never freed */
    }
    return 0;
}
```

**Plan.** Compile with `-g` (so tools can name source lines) and run under **Valgrind**, a
tool that runs your program on a simulated processor and watches every allocation and memory
access. `--leak-check=full` lists each leaked block with the place it was allocated.

**Solution.**

1. `gcc -std=c11 -Wall -Wextra -g -o leak leak.c`
2. `valgrind --leak-check=full ./leak` prints the program's output and then:

```text
==2558== HEAP SUMMARY:
==2558==     in use at exit: 14 bytes in 3 blocks
==2558==   total heap usage: 4 allocs, 1 frees, 4,110 bytes allocated
==2558==
==2558== 14 bytes in 3 blocks are definitely lost in loss record 1 of 1
==2558==    at 0x4846828: malloc (in /usr/libexec/valgrind/vgpreload_memcheck-amd64-linux.so)
==2558==    by 0x1091D8: shout (leak.c:8)
==2558==    by 0x109297: main (leak.c:23)
==2558==
==2558== LEAK SUMMARY:
==2558==    definitely lost: 14 bytes in 3 blocks
```

3. Read the stack trace from the top: the lost blocks were allocated by `malloc`, called
   from `shout` at line 8, called from `main` at line 23. **Definitely lost** means no
   pointer to them exists anywhere any more.
4. `shout` transfers ownership to its caller, but `main` passed the pointer straight to
   `printf` and dropped it. Keep it, use it, free it:

```c
for (int i = 0; i < 3; i++) {
    char *loud = shout(words[i]);
    if (loud != NULL) {
        printf("%s\n", loud);
        free(loud);
    }
}
```

**Check.** 14 bytes is "ONE" (4 with the terminator) + "TWO" (4) + "THREE" (6). The fourth
allocation and the one free in the summary belong to the C library itself: the 4096-byte
buffer `printf` uses for standard output. After the fix Valgrind says "All heap blocks were
freed -- no leaks are possible".
:::

## Catching use-after-free and double free

Here is a use after free. A second pointer into a block survives the `free`:

```c
#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    int *scores = malloc(3 * sizeof *scores);
    if (scores == NULL) {
        return 1;
    }
    scores[0] = 90; scores[1] = 75; scores[2] = 60;
    int *best = &scores[0];          /* a second pointer into the same block */
    free(scores);                    /* the block is gone ... */
    printf("best = %d\n", *best);    /* ... but best still points into it */
    return 0;
}
```

GCC 13 spots this simple case at compile time (`warning: pointer 'best' used after 'free'
[-Wuse-after-free]`), but it cannot follow pointers through real programs. Run normally, the
program printed `best = 1608452305`: glibc's allocator had already written its own
bookkeeping into the freed block. Under Valgrind it printed `best = 90`, so the bug's
symptom depends on which allocator is running, which is typical. Valgrind also reported it
precisely:

```text
==2568== Invalid read of size 4
==2568==    at 0x1091EF: main (uaf.c:13)
==2568==  Address 0x4a7b040 is 0 bytes inside a block of size 12 free'd
==2568==    at 0x484988F: free (in /usr/libexec/valgrind/vgpreload_memcheck-amd64-linux.so)
==2568==    by 0x1091EA: main (uaf.c:12)
==2568==  Block was alloc'd at
==2568==    at 0x4846828: malloc (in /usr/libexec/valgrind/vgpreload_memcheck-amd64-linux.so)
==2568==    by 0x10919E: main (uaf.c:6)
```

Three stack traces: where the bad read happened, where the block was freed and where it was
allocated. **AddressSanitizer** (lesson 4) gives the same three traces, and since it is
compiled into the program it runs about twice as slow as normal, where Valgrind is often
ten to fifty times slower:

```text
$ gcc -std=c11 -g -fsanitize=address -o uaf_asan uaf.c && ./uaf_asan
==2575==ERROR: AddressSanitizer: heap-use-after-free on address 0x502000000010 ...
READ of size 4 at 0x502000000010 thread T0
    #0 0x55d94f9d7389 in main /tmp/c211/l5/uaf.c:13
...
SUMMARY: AddressSanitizer: heap-use-after-free /tmp/c211/l5/uaf.c:13 in main
```

A double free sometimes gets caught by glibc itself, which checks its own lists and stops
the program rather than let them be corrupted:

```c
char *buf = malloc(64);
char *alias = buf;
free(buf);
free(alias);                     /* the same block, freed twice */
```

```text
free(): double free detected in tcache 2
Aborted
```

(The exit status was 134: 128 plus signal 6, SIGABRT.) Do not count on that check: it only
spots some patterns. Valgrind reports every one as `Invalid free()`.

## How malloc works inside

An allocator is ordinary code that manages a big region of bytes. A simple design puts a
small **header** in front of every block, recording its size and whether it is in use. The
headers chain the blocks together: from a block's address and its size you find the next
one. `malloc` walks the chain for a free block that is big enough (**first fit**), splits off
any unused tail, marks the block used and returns the address just *after* the header. `free`
steps back to the header and marks the block free. This is why `free` needs no size
argument: the size is stored just before the address you pass.

```python run
import struct

HEAP_SIZE = 128
heap = bytearray(HEAP_SIZE)
HEADER = 8                     # each block starts with an 8-byte header: size, in-use flag

def set_header(addr, size, used):
    struct.pack_into("<II", heap, addr, size, used)

def get_header(addr):
    return struct.unpack_from("<II", heap, addr)

set_header(0, HEAP_SIZE, 0)    # at first the heap is one big free block

def my_malloc(n):
    need = HEADER + (n + 7) // 8 * 8          # header + payload rounded up to 8
    addr = 0
    while addr < HEAP_SIZE:                   # first fit: walk the blocks in order
        size, used = get_header(addr)
        if not used and size >= need:
            if size - need >= HEADER + 8:     # split off the unused tail
                set_header(addr + need, size - need, 0)
                size = need
            set_header(addr, size, 1)
            return addr + HEADER              # the caller gets the address after the header
        addr += size
    return None                               # NULL: no block is big enough

def my_free(p):
    size, used = get_header(p - HEADER)
    set_header(p - HEADER, size, 0)           # just mark it free

def show():
    addr, parts = 0, []
    while addr < HEAP_SIZE:
        size, used = get_header(addr)
        parts.append(f"[{addr}:{'USED' if used else 'free'} {size}]")
        addr += size
    print(" ".join(parts))

a = my_malloc(10); print("a =", a); show()
b = my_malloc(30); print("b =", b); show()
c = my_malloc(20); print("c =", c); show()
my_free(b);        print("free(b)");  show()
d = my_malloc(16); print("d =", d, "(reuses b's space)"); show()

def free_bytes():
    addr, total = 0, 0
    while addr < HEAP_SIZE:
        size, used = get_header(addr)
        total += 0 if used else size
        addr += size
    return total

print("free bytes in total:", free_bytes())
print("malloc(40) needs", HEADER + 40, "bytes ->", my_malloc(40))
```

The last line shows **fragmentation**: 48 bytes are free, but in two separate pieces, so a
request for 48 contiguous bytes fails. Real allocators fight this by **coalescing**
(merging a freed block with free neighbours, which you will add in an exercise), by keeping
separate lists of free blocks for each size class, and by other tricks. glibc's real
allocator, `ptmalloc`, keeps an 8-byte size field before each block and rounds every block to
a multiple of 16 bytes, with a 32-byte minimum. You can see it on a real machine:

```c
size_t sizes[] = {1, 24, 25, 40, 100};
char *p[5];
for (int i = 0; i < 5; i++) {
    p[i] = malloc(sizes[i]);        /* allocate all five first */
}
for (int i = 0; i < 5; i++) {
    printf("malloc(%3zu): usable %3zu bytes", sizes[i], malloc_usable_size(p[i]));
    if (i > 0) {
        printf(", starts %3ju bytes after the previous block",
               (uintmax_t)((uintptr_t)p[i] - (uintptr_t)p[i - 1]));
    }
    printf("\n");
}
```

```text
malloc(  1): usable  24 bytes
malloc( 24): usable  24 bytes, starts  32 bytes after the previous block
malloc( 25): usable  40 bytes, starts  32 bytes after the previous block
malloc( 40): usable  40 bytes, starts  48 bytes after the previous block
malloc(100): usable 104 bytes, starts  48 bytes after the previous block
```

(`malloc_usable_size` is a glibc extension from `<malloc.h>`, useful for exploring but not
for portable code.) Asking for 1 byte really costs 32. Millions of tiny allocations are
therefore expensive in memory as well as time, which is why performance-minded C code often
allocates one big array of structs instead of many small blocks.

:::warning Common mistakes with dynamic memory
1. **Not checking for `NULL`.** `malloc`, `calloc` and `realloc` can fail. Check every
   result before using it.
2. **Forgetting the terminator.** A copy of a string needs `strlen(s) + 1` bytes.
3. **Wrong size.** `malloc(n)` for `n` ints allocates `n` *bytes*. Write
   `malloc(n * sizeof *p)`. `sizeof p` (the pointer, 8 bytes) instead of `sizeof *p` is the
   same mistake in disguise.
4. **`p = realloc(p, size)`.** If `realloc` fails it returns `NULL`, `p` is overwritten,
   and the old block leaks. Use a temporary.
5. **Keeping pointers into a block across `realloc`.** If the block moves, every old pointer
   into it dangles. Store indices, not pointers, into a growing array.
6. **Freeing something that was not malloc'd**, such as a local array, a string literal or
   a pointer into the *middle* of a block. Only pass `free` exactly what `malloc` returned.
7. **Use after free and double free.** Set pointers to `NULL` after freeing, decide who owns
   each block, and test under Valgrind or `-fsanitize=address`.
8. **Overflow in the size calculation.** `malloc(count * size)` with huge `count` can wrap
   around to a small number; `calloc(count, size)` checks for you.
:::

:::quiz Quick check
- q: "Which is the correct way to allocate an array of `n` `double`s for `double *v`?"
  options: ["`v = malloc(n);`", "`v = malloc(n * sizeof v);`", "`v = malloc(n * sizeof *v);`", "`v = malloc(sizeof(double));`"]
  answer: C
  solution: |
    1. `malloc` counts bytes, so we need `n` times the size of one `double`.
    2. `*v` is a `double`, so `sizeof *v` is 8, and `n * sizeof *v` is right: **C**.
    3. A allocates `n` bytes (one eighth of what is needed). B uses the size of the pointer, which happens to be 8 too on a 64-bit machine but is wrong in principle (it breaks for `float *`). D allocates one `double`.
- q: "A function `char *greet(const char *name)` returns a newly malloc'd string. Which call is correct?"
  options: ["`printf(\"%s\", greet(\"Ada\"));`", "`char *g = greet(\"Ada\"); printf(\"%s\", g); free(g);`", "`char *g = greet(\"Ada\"); free(g); printf(\"%s\", g);`", "`char *g = greet(\"Ada\"); printf(\"%s\", g); free(g); free(g);`"]
  answer: B
  solution: |
    1. Ownership passes to the caller, which must free the string exactly once, after its last use.
    2. **B** keeps the pointer, uses it, then frees it.
    3. A leaks (the pointer is dropped). C is a use after free. D is a double free.
- q: "Which of these are bugs? Select all that apply."
  type: multi
  options: ["`free(NULL);`", "`int a[4]; free(a);`", "`p = realloc(p, 2 * n);` with no other copy of `p`", "`char *s = malloc(strlen(t) + 1); if (s) strcpy(s, t);`"]
  answer: [B, C]
  solution: |
    1. A is allowed: `free(NULL)` does nothing.
    2. B frees a local array that was never malloc'd: a bug. GCC warns (`-Wfree-nonheap-object`), and the test program crashed with a segmentation fault inside `free`.
    3. C loses the only pointer to the old block if `realloc` fails, a leak: a bug.
    4. D is correct: room for the terminator, checked for `NULL` before use.
- q: "Appending $n$ elements to a dynamic array that doubles its capacity whenever it is full copies about how many elements in total?"
  options: ["$O(\\log n)$", "fewer than $2n$", "about $n^2/2$", "exactly $n$"]
  answer: B
  solution: |
    1. Copies happen only when the array is full, at lengths $1, 2, 4, \dots$ up to below $n$.
    2. Their sum $1 + 2 + 4 + \dots + 2^k$ is less than $2^{k+1} \le 2n$: **fewer than 2n**, so constant time per append on average.
    3. $n^2/2$ is what growing by one slot costs. $\log n$ counts the number of *growths*, not elements copied.
:::

## Exercises

:::exercise [easy] Counting the copies
Write `copies(n, factor)` returning the total number of elements copied while appending `n`
elements to a dynamic array that starts with capacity 1 and, when full, copies its elements
into a new block of capacity `max(cap + 1, int(cap * factor))`. Then check the claim that
doubling costs fewer than `2 * n` copies.

```python starter
def copies(n, factor):
    pass
```

```python tests
assert copies(0, 2) == 0
assert copies(1, 2) == 0, "the first element fits in capacity 1"
assert copies(2, 2) == 1
assert copies(5, 2) == 1 + 2 + 4
assert copies(100, 1) == sum(range(100)), "factor 1 means growing by one slot"
for n in [10, 1000, 12345]:
    assert copies(n, 2) < 2 * n
assert copies(1000, 1.5) < 3 * 1000
```

:::solution
```python
def copies(n, factor):
    cap, length, total = 1, 0, 0
    for _ in range(n):
        if length == cap:
            total += length                       # realloc copies every element
            cap = max(cap + 1, int(cap * factor))
        length += 1
    return total
```
A copy happens only when the array is full, and it copies everything in it. With factor 2
the copies are $1 + 2 + 4 + \dots$, a geometric series whose sum is less than twice its last
term, hence less than $2n$. With factor 1 (one slot at a time) they are $1 + 2 + \dots +
(n-1) = n(n-1)/2$. With factor 1.5 the series still converges: the total is below
$n \cdot \frac{1}{1.5 - 1} = 2n$ plus small rounding effects, so `3 * n` is a safe bound.
:::
:::

:::exercise [easy] Two heap bugs
This program prints `hello` and `3`, and looks fine. Find two heap bugs (and one more
problem) without running it, and fix them.

```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

char *copy_text(const char *t)
{
    char *s = malloc(strlen(t));
    strcpy(s, t);
    return s;
}

int main(void)
{
    char *c = copy_text("hello");
    printf("%s\n", c);
    int *v = malloc(4);
    for (int i = 0; i < 4; i++) {
        v[i] = i;
    }
    printf("%d\n", v[3]);
    return 0;
}
```

:::solution
1. `malloc(strlen(t))` has no room for the `'\0'`: `strcpy` writes 6 bytes into a 5-byte
   block. It should be `malloc(strlen(t) + 1)`, and the result should be checked for `NULL`.
2. `malloc(4)` allocates 4 *bytes*, room for one `int`, but the loop writes four. It should
   be `malloc(4 * sizeof *v)`.
3. Neither block is freed: add `free(c); free(v);` before `return 0`.

Valgrind confirms all of it:

```text
==2641== Invalid write of size 1
==2641==    at 0x484F39E: strcpy (in /usr/libexec/valgrind/vgpreload_memcheck-amd64-linux.so)
==2641==    by 0x109203: copy_text (bugs.c:8)
==2641==  Address 0x4a7b045 is 0 bytes after a block of size 5 alloc'd
...
==2641== Invalid write of size 4
==2641==    at 0x109263: main (bugs.c:18)
==2641==  Address 0x4a7c0d4 is 0 bytes after a block of size 4 alloc'd
...
==2641==    definitely lost: 9 bytes in 2 blocks
==2641== ERROR SUMMARY: 8 errors from 6 contexts (suppressed: 0 from 0)
```

The program "worked" only because glibc rounds every block up to 24 usable bytes, so the
overflowing writes landed in padding that nobody else was using. Change the string or the
allocator and the same code corrupts its neighbours. Working output proves nothing about
memory safety; a clean tool run is the evidence.
:::
:::

:::exercise [medium] glibc's block sizes
glibc's allocator stores an 8-byte size field before each block, rounds every block (field
included) up to a multiple of 16, and never makes a block smaller than 32 bytes. Write
`chunk_size(n)`, the total bytes a `malloc(n)` occupies, and `usable_size(n)`, the bytes the
caller may use (the chunk minus the 8-byte field). Check your functions against the real
measurements in the lesson.

```python starter
def chunk_size(n):
    pass

def usable_size(n):
    pass
```

```python tests
measured = {1: 24, 24: 24, 25: 40, 40: 40, 100: 104}      # from malloc_usable_size
for n, usable in measured.items():
    assert usable_size(n) == usable, f"malloc({n}) should give {usable} usable bytes"
assert [chunk_size(n) for n in (1, 24, 25, 40)] == [32, 32, 48, 48], "the gaps between blocks"
assert chunk_size(0) == 32
assert all(chunk_size(n) % 16 == 0 for n in range(500))
assert all(usable_size(n) >= n for n in range(500))
```

:::hint
The chunk must hold `n` bytes plus the 8-byte field. Round `n + 8` up to a multiple of 16
with `(x + 15) // 16 * 16`, then apply the minimum.
:::

:::solution
```python
def chunk_size(n):
    return max(32, (n + 8 + 15) // 16 * 16)

def usable_size(n):
    return chunk_size(n) - 8
```
The 8-byte size field sits before the pointer `malloc` returns; everything else up to the
next chunk is yours. Rounding to 16 keeps every returned address 16-byte aligned, which any
type (including `long double` and vector types) needs. The minimum of 32 exists because a
*free* chunk stores two list pointers inside itself, and they must fit. The usable size
equalling the chunk minus only 8 bytes reflects a glibc trick: the next chunk's "previous
size" field overlaps the end of this one while this one is in use.
:::
:::

:::exercise [medium] A heap that catches bugs
Write a class `CheckedHeap` that models what Valgrind checks. `malloc(n)` returns a new
integer "address" (start at 1000 and add 100 for each block; never reuse an address).
`write(p, i, value)` and `read(p, i)` access byte `i` of the block at `p`. Raise
`RuntimeError` with a message containing:

* `"use after free"` for reading or writing a freed block,
* `"double free"` for freeing a block twice,
* `"invalid free"` for freeing an address that `malloc` never returned,
* `"out of bounds"` for an index outside `0 <= i < n`,
* `"uninitialised"` for reading a byte that was never written.

`leaks()` returns the total size of blocks still allocated.

```python starter
class CheckedHeap:
    def __init__(self):
        pass

    def malloc(self, n):
        pass

    def free(self, p):
        pass

    def write(self, p, i, value):
        pass

    def read(self, p, i):
        pass

    def leaks(self):
        pass
```

```python tests
def raises(fn, words):
    try:
        fn()
    except RuntimeError as e:
        assert words in str(e), f"message should mention {words!r}, got {e}"
        return
    assert False, f"expected an error about {words}"

h = CheckedHeap()
a = h.malloc(4)
b = h.malloc(10)
assert a != b
h.write(a, 0, 65)
assert h.read(a, 0) == 65
raises(lambda: h.read(a, 1), "uninitialised")
raises(lambda: h.write(a, 4, 0), "out of bounds")
raises(lambda: h.read(a, -1), "out of bounds")
assert h.leaks() == 14
h.free(a)
raises(lambda: h.read(a, 0), "use after free")
raises(lambda: h.write(a, 0, 1), "use after free")
raises(lambda: h.free(a), "double free")
raises(lambda: h.free(12345), "invalid free")
raises(lambda: h.free(b + 1), "invalid free")
assert h.leaks() == 10
c = h.malloc(3)
assert c not in (a, b), "addresses are never reused"
h.free(b); h.free(c)
assert h.leaks() == 0
```

:::hint
Keep a dictionary from address to a record: its size, whether it is freed, and a dictionary
of written bytes. Freed blocks stay in the dictionary, so you can tell "double free" (known
and freed) from "invalid free" (never known).
:::

:::solution
```python
class CheckedHeap:
    def __init__(self):
        self.blocks = {}          # address -> {"size", "freed", "data"}
        self.next_addr = 1000

    def malloc(self, n):
        p = self.next_addr
        self.next_addr += 100
        self.blocks[p] = {"size": n, "freed": False, "data": {}}
        return p

    def _block(self, p, i):
        blk = self.blocks.get(p)
        if blk is None:
            raise RuntimeError("invalid address")
        if blk["freed"]:
            raise RuntimeError(f"use after free of block {p}")
        if not 0 <= i < blk["size"]:
            raise RuntimeError(f"out of bounds: index {i} in a block of {blk['size']} bytes")
        return blk

    def free(self, p):
        blk = self.blocks.get(p)
        if blk is None:
            raise RuntimeError(f"invalid free of {p}")
        if blk["freed"]:
            raise RuntimeError(f"double free of {p}")
        blk["freed"] = True

    def write(self, p, i, value):
        self._block(p, i)["data"][i] = value

    def read(self, p, i):
        data = self._block(p, i)["data"]
        if i not in data:
            raise RuntimeError(f"read of uninitialised byte {i} in block {p}")
        return data[i]

    def leaks(self):
        return sum(b["size"] for b in self.blocks.values() if not b["freed"])
```
This is the essence of Valgrind's Memcheck: it keeps extra information about every byte (is
it addressable? has it been initialised?) and every block (allocated or freed, and where),
and checks each access against it. Never reusing addresses is how such tools catch use after
free reliably; Valgrind and ASan approximate it by holding freed blocks in a **quarantine**
for a while before handing them out again. The price is memory and speed, which is why these
checks are for testing, not production.
:::
:::

:::exercise [hard] An allocator that coalesces
Write a class `Allocator(size)` that manages `size` bytes as a list of blocks
`[addr, size, used]`, in address order, starting as one free block `[0, size, False]`.
There are no headers in this model; addresses are block starts.

* `malloc(n)`: round `n` up to a multiple of 8 (minimum 8), take the **first** free block
  that is large enough, split off the rest as a new free block if anything remains, and
  return the block's address. Return `None` if nothing fits.
* `free(addr)`: mark the block free, then **coalesce**: merge it with the next block if that
  is free, and with the previous block if that is free.
* `blocks()`: return the list of blocks as tuples.

```python starter
class Allocator:
    def __init__(self, size):
        pass

    def malloc(self, n):
        pass

    def free(self, addr):
        pass

    def blocks(self):
        pass
```

```python tests
A = Allocator(64)
a = A.malloc(10)          # 16 bytes
b = A.malloc(8)
c = A.malloc(20)          # 24 bytes
assert (a, b, c) == (0, 16, 24)
assert A.blocks() == [(0, 16, True), (16, 8, True), (24, 24, True), (48, 16, False)]
A.free(b)
assert A.blocks() == [(0, 16, True), (16, 8, False), (24, 24, True), (48, 16, False)]
assert A.malloc(16) == 48, "first fit skips the 8-byte hole"
A.free(a)                  # merges with the free block after it
assert A.blocks()[0] == (0, 24, False), A.blocks()
assert A.malloc(24) == 0, "the merged hole fits 24 bytes"
A.free(0); A.free(24); A.free(48)
assert A.blocks() == [(0, 64, False)], "everything coalesces back into one block"
assert A.malloc(65) is None
assert A.malloc(0) == 0 and A.blocks()[0] == (0, 8, True)
```

:::hint
Work on a Python list of lists. In `free`, find the block's index `i`. First, if `i + 1`
exists and is free, add its size to block `i` and delete it. Then, if `i - 1` exists and is
free, add block `i`'s size to it and delete block `i`. Doing "next" first means the index
`i` is still right when you look backwards.
:::

:::solution
```python
class Allocator:
    def __init__(self, size):
        self.list = [[0, size, False]]

    def malloc(self, n):
        n = max(8, (n + 7) // 8 * 8)
        for i, (addr, size, used) in enumerate(self.list):
            if not used and size >= n:
                if size > n:                                  # split
                    self.list.insert(i + 1, [addr + n, size - n, False])
                self.list[i] = [addr, n, True]
                return addr
        return None

    def free(self, addr):
        i = next(k for k, b in enumerate(self.list) if b[0] == addr)
        self.list[i][2] = False
        if i + 1 < len(self.list) and not self.list[i + 1][2]:   # merge with next
            self.list[i][1] += self.list[i + 1][1]
            del self.list[i + 1]
        if i > 0 and not self.list[i - 1][2]:                    # merge with previous
            self.list[i - 1][1] += self.list[i][1]
            del self.list[i]

    def blocks(self):
        return [tuple(b) for b in self.list]
```
Without coalescing, freeing every block would leave the heap as a row of small free pieces,
and a large request could fail even with all memory free. Merging with both neighbours on
every `free` keeps the invariant "no two free blocks are adjacent", so each hole is as large
as it can be. Real allocators find the neighbours in constant time instead of searching a
list: each block's header records its size (giving the next block) and a **boundary tag**, a
copy of the size at the block's end, lets `free` step backwards to the previous block. That
technique is due to Donald Knuth and is described in *The Art of Computer Programming*,
volume 1.
:::
:::

:::exercise [hard] Two ways to allocate a matrix
You need an `R`-by-`C` matrix of `double`s whose size is known only at run time. Write, in
C, (a) `double **matrix_rows(size_t R, size_t C)`, which allocates an array of `R` row
pointers and one block per row, used as `m[r][c]`, with a matching free function; and (b) a
version that makes one contiguous block used as `m[r * C + c]`. Then answer: how many calls
to `malloc` does each need, in what order must design (a) be freed, what must (a) do if the
third row's allocation fails, and which design is friendlier to the processor's cache?

:::hint
For (a), if a row allocation fails you must free every row allocated so far *and* the pointer
array, or the function leaks on failure. `calloc` gives zeroed rows.
:::

:::solution
```c
#include <stdio.h>
#include <stdlib.h>

/* Design A: one block for the row pointers, one block per row. */
double **matrix_rows(size_t rows, size_t cols)
{
    double **m = malloc(rows * sizeof *m);
    if (m == NULL) {
        return NULL;
    }
    for (size_t r = 0; r < rows; r++) {
        m[r] = calloc(cols, sizeof *m[r]);
        if (m[r] == NULL) {                /* undo what we did so far */
            while (r > 0) {
                free(m[--r]);
            }
            free(m);
            return NULL;
        }
    }
    return m;
}

void matrix_rows_free(double **m, size_t rows)
{
    if (m == NULL) {
        return;
    }
    for (size_t r = 0; r < rows; r++) {
        free(m[r]);                        /* rows first ... */
    }
    free(m);                               /* ... then the pointer array */
}

/* Design B: one contiguous block, indexed by hand. */
double *matrix_flat(size_t rows, size_t cols)
{
    return calloc(rows * cols, sizeof(double));
}

int main(void)
{
    size_t R = 3, C = 4;
    double **a = matrix_rows(R, C);
    double *b = matrix_flat(R, C);
    if (a == NULL || b == NULL) {
        matrix_rows_free(a, R);
        free(b);
        return 1;
    }
    for (size_t r = 0; r < R; r++) {
        for (size_t c = 0; c < C; c++) {
            a[r][c] = 10.0 * r + c;
            b[r * C + c] = 10.0 * r + c;
        }
    }
    printf("a[2][3] = %.0f, b[2*C+3] = %.0f\n", a[2][3], b[2 * C + 3]);
    matrix_rows_free(a, R);
    free(b);
    return 0;
}
```

```text
a[2][3] = 23, b[2*C+3] = 23
```

Under Valgrind: `total heap usage: 6 allocs, 6 frees` (one pointer array, three rows, one
flat block, and `printf`'s buffer) and "All heap blocks were freed".

* **Allocations.** Design (a) needs $R + 1$ allocations; design (b) needs one.
* **Freeing order.** In (a), free the rows *before* the pointer array: once the array is
  freed, reading `m[r]` to find the rows would be a use after free.
* **Failure.** If row 2 fails, rows 0 and 1 and the pointer array are already allocated and
  must be freed before returning `NULL`; the `while (r > 0) free(m[--r]);` loop does exactly
  that. Code that skips this "unwinding" leaks whenever memory runs short.
* **Cache.** In (b) all the numbers are contiguous, in row-major order like a true 2D array
  (lesson 4), so a loop over the matrix streams through memory. In (a) the rows are
  scattered around the heap and each `m[r][c]` costs two memory reads (the row pointer, then
  the value). Design (b) is what NumPy and most numerical C code use. Design (a)'s one
  advantage is that rows can have different lengths (a **jagged array**).
:::
:::

:::summary
- Objects have **static** (whole run), **automatic** (stack, until the block ends) or **allocated** (heap, until `free`) storage duration. Use the heap when a size or a lifetime is only known at run time.
- `malloc(count * sizeof *p)` returns a block or `NULL`; `calloc` also zeroes it and checks the multiplication; `free` returns it. Check every allocation.
- `realloc` may move the block: assign its result to a temporary, check it, then update your pointer. Never keep old pointers into a block that may move.
- Growing an array by a constant **factor** (such as doubling) makes appends amortised $O(1)$; growing by a constant amount makes them $O(n)$.
- Every block needs exactly one **owner** that frees it once, after its last use. Document ownership in function comments.
- Leaks, use after free and double free are found with **Valgrind** (`--leak-check=full`) and **AddressSanitizer** (`-fsanitize=address`); compile with `-g` so they can name source lines.
- An allocator stores a header with each block's size, finds free blocks (first fit), splits and coalesces them; small allocations carry real overhead (32 bytes minimum in glibc).
:::
