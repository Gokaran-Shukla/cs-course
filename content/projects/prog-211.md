---
title: "Project: A dynamic array and a hash map in C"
lead: "Build the two data structures behind almost every program, a growable array and a hash map, in plain C, prove them with tests, and show a clean run under sanitizers and Valgrind."
---

Python gives you `list` and `dict` for free, and you have used them in nearly every program
you have written. Underneath, both are C code of exactly the kind this module taught: a block
from `malloc` that grows with `realloc`, structs linked by pointers, careful ownership, and
not one byte read out of bounds. In this project you build your own versions: a **dynamic
array** that can hold elements of any type, and a **hash map** from strings to integers. Then
you prove they work, not by eye but with an automated test suite that runs clean under
AddressSanitizer, UndefinedBehaviorSanitizer and Valgrind. Finally you put both to work in a
small word-frequency program.

Plan for several evenings. Work milestone by milestone, and keep `make check` passing at the
end of every sitting. A reference solution is folded away at the end.

## What you'll build

Five files and a Makefile:

```text
vec.h  vec.c          the dynamic array (Vec)
hashmap.h  hashmap.c  the hash map (HashMap)
test.c                the test suite
wordfreq.c            a program that uses both
Makefile              build, test, sanitize and valgrind targets
```

When you are done, a session looks like this:

```text
$ make check
gcc -std=c11 -Wall -Wextra -Werror -g   -c -o test.o test.c
gcc -std=c11 -Wall -Wextra -Werror -g   -c -o vec.o vec.c
gcc -std=c11 -Wall -Wextra -Werror -g   -c -o hashmap.o hashmap.c
gcc -std=c11 -Wall -Wextra -Werror -g -o test test.o vec.o hashmap.o
./test
41082 checks, 0 failures
$ make sanitize
...
41082 checks, 0 failures
$ make valgrind
...
==9179== All heap blocks were freed -- no leaks are possible
==9179== ERROR SUMMARY: 0 errors from 0 contexts (suppressed: 0 from 0)
$ make wordfreq && ./wordfreq < dickens.txt
20 distinct words
    10  it
    10  of
    10  the
    10  was
     2  age
     2  epoch
     2  season
     2  times
     1  belief
     1  best
```

(The input was the first part of the opening sentence of Dickens's *A Tale of Two Cities*. Your check count will
differ from the reference's 41082, depending on how many tests you write.)

## Specification

**The dynamic array.** `vec.h` must provide exactly this interface (you may add more):

```c
typedef struct {
    void *data;
    size_t len;        /* elements in use */
    size_t cap;        /* elements the block can hold */
    size_t elem_size;  /* bytes per element */
} Vec;

int    vec_init(Vec *v, size_t elem_size);          /* 0 ok, -1 bad size */
void   vec_free(Vec *v);                            /* releases data; v may be re-initialised */
int    vec_reserve(Vec *v, size_t min_cap);         /* 0 ok, -1 out of memory */
int    vec_push(Vec *v, const void *elem);          /* 0 ok, -1 out of memory */
int    vec_pop(Vec *v, void *out);                  /* 0 ok, -1 if empty; out may be NULL */
void  *vec_get(const Vec *v, size_t i);             /* pointer to element i, NULL if i >= len */
int    vec_set(Vec *v, size_t i, const void *elem); /* 0 ok, -1 if i >= len */
size_t vec_len(const Vec *v);
```

1. Elements are stored contiguously, each `elem_size` bytes, copied in and out with `memcpy`.
   A `Vec` of `int`, of `double`, of `char *` or of a struct must all work.
2. `vec_push` is amortised $O(1)$: grow the capacity by a constant factor (such as 2), never
   by a constant amount.
3. Every allocation is checked. If memory runs out, the function returns -1 and the vector is
   left exactly as it was (no lost data, no leak).
4. Size calculations must not overflow: refuse a capacity whose size in bytes would exceed
   `SIZE_MAX`.
5. `vec_get` and `vec_set` check the index; nothing ever reads or writes outside the block.

**The hash map.** `hashmap.h` must provide:

```c
typedef struct HashMap HashMap;     /* opaque: members are private to hashmap.c */

HashMap *hm_new(void);                                  /* NULL if out of memory */
void     hm_free(HashMap *m);                           /* frees keys and the map; NULL is fine */
int      hm_put(HashMap *m, const char *key, int value);/* insert or update: 0 ok, -1 out of memory */
int      hm_get(const HashMap *m, const char *key, int *out); /* 1 found (stores *out), 0 not */
int      hm_remove(HashMap *m, const char *key);        /* 1 removed, 0 not present */
size_t   hm_size(const HashMap *m);
uint32_t hm_hash(const char *key);                      /* FNV-1a, exposed for testing */
```

6. `HashMap` is an **opaque type**: the header only declares `struct HashMap`, and its members
   are defined in `hashmap.c`, so users cannot depend on them.
7. The map stores its **own copy** of every key. Callers may change or free their key strings
   after `hm_put` returns.
8. `hm_hash` is the 32-bit **FNV-1a** hash: start with $h = 2166136261$; for each byte $b$ of
   the key, $h \leftarrow (h \oplus b) \times 16777619 \bmod 2^{32}$. Use `uint32_t`, whose
   arithmetic wraps by definition.
9. Collisions are handled by **separate chaining** (each bucket holds a linked list of
   entries) or by open addressing; your choice, documented in a comment.
10. The table grows (doubling the number of buckets) when the **load factor**, entries divided
    by buckets, would exceed 0.75, so `hm_put`, `hm_get` and `hm_remove` take expected $O(1)$
    time.
11. `hm_free` releases everything: entries, key copies, the bucket array and the map.

**Testing and tools.**

12. `test.c` exercises every function, including edge cases (empty vector, index equal to the
    length, the empty string as a key, updating an existing key, removing a missing key) and
    a long randomised test of the map against a simple reference model.
13. The Makefile has targets `check` (build and run the tests), `sanitize` (build and run them
    with `-fsanitize=address,undefined`), `valgrind` (run them under
    `valgrind --leak-check=full --error-exitcode=1`) and `clean`. All three test targets
    must report no errors and no leaks.
14. Everything compiles with `-std=c11 -Wall -Wextra -Werror`.

**The program.** 15. `wordfreq` reads text on standard input, counts each word (letters only,
lower-cased), and prints the number of distinct words and the ten commonest with their
counts, ties in alphabetical order. It frees everything before exiting.

## Leads

**First step.** Before writing any data structure, set up the build: a `vec.h` containing
only the struct and one prototype, a `vec.c` with an empty `vec_init`, a `test.c` with a
`CHECK` macro and one test, and the Makefile's `check` target. Make sure `make check` builds
and prints `1 checks, 0 failures`. From now on, every function you write gets tests in the
same sitting.

### Milestone 1: a test harness

You need a way to check conditions without stopping at the first failure, and to report the
file and line of each failure.

:::hint
A macro can do what a function cannot: turn the condition into text with `#cond` and record
`__FILE__` and `__LINE__` (lesson 7). Wrap the body in `do { ... } while (0)` so that the
macro behaves like a single statement after an `if`. Keep two counters, checks and failures,
and make `main` return non-zero when anything failed, so that `make` notices.
:::

### Milestone 2: a vector of ints

Implement `vec_init`, `vec_push`, `vec_get`, `vec_len` and `vec_free`, at first with
`elem_size` always `sizeof(int)`. Push a thousand numbers and read them back.

:::hint
This is lesson 5's `read_all` reorganised around a struct (lesson 6's `IntVec`). Start with
`data = NULL` and capacity 0, and let `realloc(NULL, n)` do the first allocation: it behaves
exactly like `malloc(n)`. Grow with a temporary pointer, never `v->data = realloc(v->data,
...)`. A good test of growth: after 1000 pushes, the capacity should be at least 1000 but
less than 2000.
:::

### Milestone 3: any element type

Make the vector generic: elements of `elem_size` bytes, passed in and out through
`const void *` and `void *`.

:::hint
You cannot do arithmetic on a `void *`, because the compiler does not know the size of what it
points to. Convert to `char *` (whose elements are bytes) to find element `i`:
`(char *)v->data + i * v->elem_size`. Copy with `memcpy(dest, src, v->elem_size)`. Test with
a struct containing a `double` and a `char`, so that padding is involved (lesson 6), and with
`char *` elements (a vector of pointers, where you must decide who owns the strings).
:::

### Milestone 4: safety

Add `vec_reserve`, `vec_pop` and `vec_set`, then go over every function asking: what if
memory runs out, what if the index is out of range, and what if a size calculation overflows?

:::hint
Overflow first: `new_cap * elem_size` can wrap around for a huge `new_cap`, and `realloc`
would then succeed with a tiny block. Test before multiplying: `new_cap > SIZE_MAX /
elem_size` means it would not fit (lesson 8's "check before you compute"). For out-of-memory,
the rule is "change nothing until every allocation has succeeded": compute everything into
local variables, and update the struct's members only at the end.
:::

### Milestone 5: the hash function and a fixed-size map

Write `hm_hash`, then a map with a fixed number of buckets (say 8) and separate chaining:
`hm_new`, `hm_put`, `hm_get`, `hm_size`, `hm_free`.

:::hint
Check `hm_hash` against the published FNV-1a test vectors before anything else (see How to
test). Each bucket is the head of a linked list of entries, exactly lesson 6's `Node` with a
key and a value added. Allocate the bucket array with `calloc` so every chain starts empty.
Find a key's bucket with `hash % nbuckets`, or `hash & (nbuckets - 1)` if `nbuckets` is a power
of two. In `hm_put`, search the chain first: if the key is there, update the value; otherwise
allocate an entry *and* a copy of the key (`strlen(key) + 1` bytes). Store the hash in each
entry too; you will want it when growing. In `hm_free`, read `next` before freeing an entry.
:::

### Milestone 6: removal and growth

Add `hm_remove`, then make the table double its buckets when the load factor would pass 0.75.

:::hint
Removal from a singly linked chain is lesson 6's `remove_value`: walking with an
`Entry **link` handles the first node and later nodes with the same code. The same "pointer
to the link" search also serves `hm_put` and `hm_get`, so write it once as a `static` helper.
To grow, allocate a new, larger bucket array and *move* every entry into it (no new entries,
no new key copies: just relink them), using the stored hash. Then free the old array. Avoid
the load-factor test in floating point: `(size + 1) * 4 > nbuckets * 3` is exact.
:::

### Milestone 7: prove it

Write the randomised test against a reference model, then run all three test targets until
they are clean.

:::hint
The reference model can be deliberately simple and slow: an array of keys `"key0"` to
`"key4999"` with a "present" flag and a value for each. Perform tens of thousands of random
puts and removes on both, then compare everything. Use your own small random number
generator with a fixed seed (an **xorshift** generator is three lines) so a failure is
repeatable. Then check that your tests can actually fail: break `hm_remove` on purpose (forget
to decrement the size) and make sure a `CHECK` catches it. This trick, **mutation testing**,
tells you whether your tests are worth trusting.
:::

### Milestone 8: wordfreq

Write the word-frequency program using both structures.

:::hint
Read characters with `getchar()`, building a word in a fixed buffer while `isalpha` is true;
when a word ends, look it up and `hm_put` its count plus one. To print the top ten you need
the words in an array, but the map is opaque and has no iteration function. Either add one
(`hm_foreach` taking a function pointer is a nice design), or keep a `Vec` of the distinct
words alongside the map, adding each word the first time you see it. Then build a `Vec` of
`{word, count}` structs and sort it with `qsort` and a comparison function (lesson 6). Remember
to free the word copies you made.
:::

## How to test

Use the Makefile targets on every change: `make check` for speed, `make sanitize` and
`make valgrind` before you call a milestone finished. These are the behaviours your suite
must cover:

| Test | Expected |
|---|---|
| `vec_init(&v, 0)` | returns -1 |
| empty vector: `vec_len`, `vec_get(&v, 0)`, `vec_pop` | 0, `NULL`, -1 |
| 1000 pushes of `int` | all read back; capacity between 1000 and 1999 |
| `vec_get(&v, len)`, `vec_set(&v, len, ...)` | `NULL`, -1 (the index equal to the length is out of range) |
| a vector of structs with padding | members read back intact |
| `vec_reserve(&v, 500)` on a vector of 50 | capacity at least 500, length still 50 |
| `vec_free` then `vec_len` | 0, and no leak |
| `hm_hash("")`, `hm_hash("a")`, `hm_hash("foobar")` | `0x811c9dc5`, `0xe40c292c`, `0xbf9cf968` |
| `hm_get` on an empty map | 0 |
| `hm_put` of an existing key | value updated, size unchanged |
| change the caller's key buffer after `hm_put` | the map still finds the original key |
| the empty string as a key | works like any other key |
| `hm_remove` twice | 1, then 0 |
| `hm_free(NULL)` | does nothing |
| 40,000 random puts and removes against a reference model | identical contents and size |
| `make sanitize`, `make valgrind` | no errors, "All heap blocks were freed" |

The FNV-1a test vectors come from the hash's published specification; you can confirm them,
and see how evenly the hash spreads keys over buckets, with this model:

```python run
def fnv1a(key: str) -> int:
    h = 2166136261
    for byte in key.encode("utf-8"):
        h ^= byte
        h = (h * 16777619) % 2**32          # C's uint32_t wraps modulo 2**32
    return h

for k in ["", "a", "foobar", "apple"]:
    print(f"fnv1a({k!r:9}) = 0x{fnv1a(k):08x}")

# How even is the spread? Put 6000 keys into 8192 buckets (load factor 0.73).
nbuckets, keys = 8192, [f"key{i}" for i in range(6000)]
chains = [0] * nbuckets
for k in keys:
    chains[fnv1a(k) & (nbuckets - 1)] += 1
print("longest chain:", max(chains))
print("average chain length when you search a stored key:",
      round(sum(c * (c + 1) / 2 for c in chains) / len(keys), 3))
print("empty buckets:", chains.count(0), "of", nbuckets)
```

With a good hash and load factor $\alpha$, a successful search in a chained table inspects
about $1 + \alpha/2$ entries on average: here $1 + 0.73/2 \approx 1.37$, and the model's 1.347
agrees. If your map is much slower than that, print its chain lengths the same way.

## Stretch goals

* **Shrink on demand.** Add `vec_shrink_to_fit`, and make the map halve its buckets when the
  load factor falls below 0.25. Make sure a long sequence of pushes and pops alternating at a
  boundary does not resize every time (use different thresholds for growing and shrinking).
* **Insert and remove in the middle.** `vec_insert(v, i, elem)` and `vec_remove(v, i, out)`,
  using `memmove` (not `memcpy`: the regions overlap). Test that both are $O(n)$ and correct
  at both ends.
* **Iteration.** `hm_foreach(m, fn, ctx)` calls `fn(key, value, ctx)` for every entry, where
  `ctx` is a `void *` the caller passes through. Use it to simplify `wordfreq`.
* **Generic values.** Store `void *` values with an optional "free value" function supplied
  to `hm_new`, so the map can own whatever it holds.
* **Open addressing.** Write a second map that stores entries directly in one array and
  resolves collisions by **linear probing**, with "tombstones" for removed entries. Run the
  same test suite against both, and compare their speed on a million keys.
* **Benchmark against Python.** Time inserting and looking up a million keys in your map and
  in a Python `dict`. CPython's `dict` is an open-addressing table written in C; read its
  design notes in the file `Objects/dictobject.c` of the CPython source.

:::challenge Build your own
These directions start from your two data structures and lead to the research and industrial
frontier. Each has a first step.

1. **Robin Hood hashing.** In linear probing, a key can end up far from its home slot.
   Robin Hood hashing, from Pedro Celis's 1986 PhD thesis at the University of Waterloo,
   lets an inserted key displace a "richer" key that is closer to its own home, which makes
   probe lengths far more even. *Lead:* add the probe distance to each slot of your
   open-addressing map and swap on insertion when the newcomer is further from home.
   *First milestone:* a histogram of probe lengths at load factor 0.9, with and without the
   Robin Hood rule.
2. **Swiss tables.** Google's hash tables (`absl::flat_hash_map` in the Abseil C++ library)
   keep one control byte per slot, holding 7 bits of the hash, and compare 16 control bytes
   at once with SIMD instructions. Matt Kulukundis's CppCon 2017 talk *Designing a Fast,
   Efficient, Cache-friendly Hash Table, Step by Step* explains the design; Rust's standard
   `HashMap` uses the same idea (the hashbrown crate). *First milestone:* a control-byte array
   checked one byte at a time; then use the SSE2 intrinsics `_mm_cmpeq_epi8` and
   `_mm_movemask_epi8` from `<emmintrin.h>` to check 16 at once, and measure the speed-up.
3. **Hash flooding.** If attackers can choose your keys, they can make every key land in one
   bucket, turning $O(1)$ into $O(n)$: Scott Crosby and Dan Wallach's paper *Denial of Service
   via Algorithmic Complexity Attacks* (USENIX Security 2003) showed this against real
   servers. *Lead:* with FNV-1a and 1024 buckets, brute-force a few thousand keys that all
   share the same low 10 bits of the hash, and time your map on them. Then switch to a
   *keyed* hash, **SipHash** (Jean-Philippe Aumasson and Daniel J. Bernstein, 2012), which
   Python and Rust use for exactly this reason. *First milestone:* the attack's slowdown
   measured, then gone.
4. **Fuzzing.** Coverage-guided fuzzers generate millions of inputs, steering towards new
   code paths. *Lead:* with Clang, write a `LLVMFuzzerTestOneInput(const uint8_t *data,
   size_t size)` function that reads the bytes as a sequence of operations (put, get, remove,
   push, pop) applied both to your structures and to a simple reference, and aborts on any
   difference. Build it with `clang -g -fsanitize=fuzzer,address,undefined`. **AFL++** is the
   other widely used fuzzer. *First milestone:* run it for an hour; then plant a bug that only
   shows after a resize and see how long the fuzzer takes to find it.
5. **Proving it correct.** Tests show the presence of bugs, not their absence. *Lead:*
   **Frama-C** with its WP plugin proves C functions correct against contracts written in
   ACSL, a specification language in comments; **CBMC**, a bounded model checker, checks every
   execution up to a size bound for out-of-bounds accesses and overflow. *First milestone:*
   prove with either tool that `vec_get` never returns a pointer outside the allocated block,
   and that `vec_reserve`'s size computation cannot overflow.
6. **Arena allocation.** Your map calls `malloc` twice per entry (entry and key). An **arena**
   (or region) allocator carves many small objects out of a few large blocks and frees them
   all at once. *Lead:* allocate entries and key bytes from an arena of 64 KiB chunks, measure
   memory with Valgrind's **Massif** tool (`valgrind --tool=massif`) and time with `perf stat`
   before and after. Read about Emery Berger, Benjamin Zorn and Kathryn McKinley's study
   *Reconsidering Custom Memory Allocation* (OOPSLA 2002) for when this pays off and when it
   does not. *First milestone:* `wordfreq` on a large book (any long public-domain text from
   Project Gutenberg) with fewer than 100 calls to `malloc`.
:::

## Reference solution

Only open this after your own version passes your own tests. Compare the design decisions
(where ownership lies, how failure is handled, what is tested) rather than the exact code.

:::solution Show a reference solution

The interface files are as in the specification, with include guards:

```c
#ifndef VEC_H
#define VEC_H

#include <stddef.h>

/* A growable array of elements of elem_size bytes each. */
typedef struct {
    void *data;
    size_t len;        /* elements in use */
    size_t cap;        /* elements the block can hold */
    size_t elem_size;  /* bytes per element */
} Vec;

int    vec_init(Vec *v, size_t elem_size);          /* 0 ok, -1 bad size */
void   vec_free(Vec *v);                            /* releases data; v may be re-initialised */
int    vec_reserve(Vec *v, size_t min_cap);         /* 0 ok, -1 out of memory */
int    vec_push(Vec *v, const void *elem);          /* 0 ok, -1 out of memory */
int    vec_pop(Vec *v, void *out);                  /* 0 ok, -1 if empty; out may be NULL */
void  *vec_get(const Vec *v, size_t i);             /* pointer to element i, NULL if i >= len */
int    vec_set(Vec *v, size_t i, const void *elem); /* 0 ok, -1 if i >= len */
size_t vec_len(const Vec *v);

#endif
```

**`vec.c`**: lazy first allocation, doubling growth with overflow checks, and no change to the vector unless `realloc` succeeds.

```c
#include "vec.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

int vec_init(Vec *v, size_t elem_size)
{
    if (elem_size == 0) {
        return -1;
    }
    v->data = NULL;                 /* allocate lazily, on the first push */
    v->len = 0;
    v->cap = 0;
    v->elem_size = elem_size;
    return 0;
}

void vec_free(Vec *v)
{
    free(v->data);
    v->data = NULL;
    v->len = v->cap = 0;
}

int vec_reserve(Vec *v, size_t min_cap)
{
    if (min_cap <= v->cap) {
        return 0;
    }
    size_t new_cap = v->cap ? v->cap : 4;
    while (new_cap < min_cap) {
        if (new_cap > SIZE_MAX / 2) {               /* doubling would overflow */
            new_cap = min_cap;
            break;
        }
        new_cap *= 2;
    }
    if (new_cap > SIZE_MAX / v->elem_size) {        /* bytes would overflow */
        return -1;
    }
    void *bigger = realloc(v->data, new_cap * v->elem_size);
    if (bigger == NULL) {
        return -1;                                  /* v is unchanged */
    }
    v->data = bigger;
    v->cap = new_cap;
    return 0;
}

int vec_push(Vec *v, const void *elem)
{
    if (v->len == v->cap && vec_reserve(v, v->len + 1) != 0) {
        return -1;
    }
    memcpy((char *)v->data + v->len * v->elem_size, elem, v->elem_size);
    v->len++;
    return 0;
}

int vec_pop(Vec *v, void *out)
{
    if (v->len == 0) {
        return -1;
    }
    v->len--;
    if (out != NULL) {
        memcpy(out, (char *)v->data + v->len * v->elem_size, v->elem_size);
    }
    return 0;
}

void *vec_get(const Vec *v, size_t i)
{
    if (i >= v->len) {
        return NULL;
    }
    return (char *)v->data + i * v->elem_size;
}

int vec_set(Vec *v, size_t i, const void *elem)
{
    void *slot = vec_get(v, i);
    if (slot == NULL) {
        return -1;
    }
    memcpy(slot, elem, v->elem_size);
    return 0;
}

size_t vec_len(const Vec *v)
{
    return v->len;
}
```

```c
#ifndef HASHMAP_H
#define HASHMAP_H

#include <stddef.h>
#include <stdint.h>

/* A map from strings to ints. The map keeps its own copy of every key. */
typedef struct HashMap HashMap;     /* opaque: members are private to hashmap.c */

HashMap *hm_new(void);                                  /* NULL if out of memory */
void     hm_free(HashMap *m);                           /* frees keys and the map; NULL is fine */
int      hm_put(HashMap *m, const char *key, int value);/* insert or update: 0 ok, -1 out of memory */
int      hm_get(const HashMap *m, const char *key, int *out); /* 1 found (stores *out), 0 not */
int      hm_remove(HashMap *m, const char *key);        /* 1 removed, 0 not present */
size_t   hm_size(const HashMap *m);
uint32_t hm_hash(const char *key);                      /* FNV-1a, exposed for testing */

#endif
```

**`hashmap.c`**: separate chaining, a power-of-two bucket count, cached hashes, and one `static` search helper used by every operation.

```c
#include "hashmap.h"

#include <stdlib.h>
#include <string.h>

typedef struct Entry {
    char *key;              /* owned copy */
    int value;
    uint32_t hash;          /* cached, so resizing need not rehash strings */
    struct Entry *next;     /* next entry in the same bucket */
} Entry;

struct HashMap {
    Entry **buckets;        /* array of nbuckets chain heads */
    size_t nbuckets;        /* always a power of two */
    size_t size;            /* number of entries */
};

uint32_t hm_hash(const char *key)
{
    uint32_t h = 2166136261u;                 /* FNV offset basis */
    for (const unsigned char *p = (const unsigned char *)key; *p != '\0'; p++) {
        h ^= *p;
        h *= 16777619u;                       /* FNV prime; unsigned, so wrapping is defined */
    }
    return h;
}

HashMap *hm_new(void)
{
    HashMap *m = malloc(sizeof *m);
    if (m == NULL) {
        return NULL;
    }
    m->nbuckets = 8;
    m->size = 0;
    m->buckets = calloc(m->nbuckets, sizeof *m->buckets);   /* all chains empty */
    if (m->buckets == NULL) {
        free(m);
        return NULL;
    }
    return m;
}

void hm_free(HashMap *m)
{
    if (m == NULL) {
        return;
    }
    for (size_t b = 0; b < m->nbuckets; b++) {
        Entry *e = m->buckets[b];
        while (e != NULL) {
            Entry *next = e->next;            /* read before freeing */
            free(e->key);
            free(e);
            e = next;
        }
    }
    free(m->buckets);
    free(m);
}

static Entry **find_link(const HashMap *m, const char *key, uint32_t h)
{
    Entry **link = &m->buckets[h & (m->nbuckets - 1)];
    while (*link != NULL && ((*link)->hash != h || strcmp((*link)->key, key) != 0)) {
        link = &(*link)->next;
    }
    return link;                              /* points at the match, or at the final NULL */
}

static int grow(HashMap *m)
{
    size_t new_n = m->nbuckets * 2;
    Entry **nb = calloc(new_n, sizeof *nb);
    if (nb == NULL) {
        return -1;
    }
    for (size_t b = 0; b < m->nbuckets; b++) {
        Entry *e = m->buckets[b];
        while (e != NULL) {                   /* move each entry to its new bucket */
            Entry *next = e->next;
            size_t i = e->hash & (new_n - 1);
            e->next = nb[i];
            nb[i] = e;
            e = next;
        }
    }
    free(m->buckets);
    m->buckets = nb;
    m->nbuckets = new_n;
    return 0;
}

int hm_put(HashMap *m, const char *key, int value)
{
    uint32_t h = hm_hash(key);
    Entry **link = find_link(m, key, h);
    if (*link != NULL) {                      /* existing key: update */
        (*link)->value = value;
        return 0;
    }
    if ((m->size + 1) * 4 > m->nbuckets * 3) {   /* keep load factor <= 0.75 */
        if (grow(m) != 0) {
            return -1;
        }
        link = find_link(m, key, h);          /* buckets moved: find the slot again */
    }
    Entry *e = malloc(sizeof *e);
    if (e == NULL) {
        return -1;
    }
    size_t n = strlen(key) + 1;
    e->key = malloc(n);
    if (e->key == NULL) {
        free(e);
        return -1;
    }
    memcpy(e->key, key, n);
    e->value = value;
    e->hash = h;
    e->next = NULL;
    *link = e;                                /* append at the end of the chain */
    m->size++;
    return 0;
}

int hm_get(const HashMap *m, const char *key, int *out)
{
    Entry *e = *find_link(m, key, hm_hash(key));
    if (e == NULL) {
        return 0;
    }
    if (out != NULL) {
        *out = e->value;
    }
    return 1;
}

int hm_remove(HashMap *m, const char *key)
{
    Entry **link = find_link(m, key, hm_hash(key));
    Entry *e = *link;
    if (e == NULL) {
        return 0;
    }
    *link = e->next;                          /* unhook, then free */
    free(e->key);
    free(e);
    m->size--;
    return 1;
}

size_t hm_size(const HashMap *m)
{
    return m->size;
}
```

**`test.c`**: a `CHECK` macro, edge-case tests, and a randomised comparison with a reference model.

```c
#include <stdio.h>
#include <string.h>

#include "vec.h"
#include "hashmap.h"

static int failures = 0, checks = 0;

#define CHECK(cond)                                                        \
    do {                                                                   \
        checks++;                                                          \
        if (!(cond)) {                                                     \
            failures++;                                                    \
            fprintf(stderr, "%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #cond); \
        }                                                                  \
    } while (0)

static unsigned rng_state = 211;
static unsigned rng(void)                     /* xorshift32: repeatable "random" numbers */
{
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 17;
    rng_state ^= rng_state << 5;
    return rng_state;
}

static void test_vec_basics(void)
{
    Vec v;
    CHECK(vec_init(&v, 0) == -1);
    CHECK(vec_init(&v, sizeof(int)) == 0);
    CHECK(vec_len(&v) == 0);
    CHECK(vec_get(&v, 0) == NULL);
    CHECK(vec_pop(&v, NULL) == -1);
    for (int i = 0; i < 1000; i++) {
        CHECK(vec_push(&v, &i) == 0);
    }
    CHECK(vec_len(&v) == 1000);
    CHECK(v.cap >= 1000 && v.cap < 2000);
    CHECK(*(int *)vec_get(&v, 0) == 0 && *(int *)vec_get(&v, 999) == 999);
    CHECK(vec_get(&v, 1000) == NULL);
    int x = -5;
    CHECK(vec_set(&v, 10, &x) == 0 && *(int *)vec_get(&v, 10) == -5);
    CHECK(vec_set(&v, 1000, &x) == -1);
    int out;
    CHECK(vec_pop(&v, &out) == 0 && out == 999 && vec_len(&v) == 999);
    vec_free(&v);
    CHECK(vec_len(&v) == 0 && v.data == NULL);
}

static void test_vec_structs(void)
{
    struct pt { double x, y; char tag; } p;   /* an element bigger than a pointer */
    Vec v;
    vec_init(&v, sizeof p);
    for (int i = 0; i < 50; i++) {
        p.x = i; p.y = -i; p.tag = (char)('a' + i % 26);
        CHECK(vec_push(&v, &p) == 0);
    }
    struct pt *q = vec_get(&v, 27);
    CHECK(q != NULL && q->x == 27 && q->y == -27 && q->tag == 'b');
    CHECK(vec_reserve(&v, 500) == 0 && v.cap >= 500 && vec_len(&v) == 50);
    vec_free(&v);
}

static void test_hash_function(void)
{
    CHECK(hm_hash("") == 0x811c9dc5u);         /* published FNV-1a test vectors */
    CHECK(hm_hash("a") == 0xe40c292cu);
    CHECK(hm_hash("foobar") == 0xbf9cf968u);
}

static void test_map_basics(void)
{
    HashMap *m = hm_new();
    CHECK(m != NULL);
    int v = 0;
    CHECK(hm_get(m, "missing", &v) == 0);
    CHECK(hm_put(m, "apple", 3) == 0);
    CHECK(hm_put(m, "pear", 5) == 0);
    CHECK(hm_get(m, "apple", &v) == 1 && v == 3);
    CHECK(hm_put(m, "apple", 4) == 0 && hm_size(m) == 2);   /* update, not insert */
    CHECK(hm_get(m, "apple", &v) == 1 && v == 4);
    char buf[16];
    strcpy(buf, "plum");
    CHECK(hm_put(m, buf, 7) == 0);
    strcpy(buf, "XXXX");                                    /* map must have its own copy */
    CHECK(hm_get(m, "plum", &v) == 1 && v == 7);
    CHECK(hm_get(m, "", &v) == 0 && hm_put(m, "", 1) == 0 && hm_get(m, "", &v) == 1);
    CHECK(hm_remove(m, "pear") == 1 && hm_remove(m, "pear") == 0);
    CHECK(hm_get(m, "pear", NULL) == 0 && hm_size(m) == 3);
    hm_free(m);
    hm_free(NULL);
}

#define N 5000
static void test_map_against_reference(void)
{
    /* Reference model: a plain array searched linearly. Slow but obviously right. */
    static char keys[N][16];
    static int values[N];
    static int present[N];
    HashMap *m = hm_new();
    size_t expected_size = 0;
    for (int step = 0; step < 40000; step++) {
        int k = (int)(rng() % N);
        snprintf(keys[k], sizeof keys[k], "key%d", k);
        unsigned action = rng() % 3;
        if (action < 2) {                                   /* put */
            int val = (int)(rng() % 1000);
            CHECK(hm_put(m, keys[k], val) == 0);
            if (!present[k]) {
                present[k] = 1;
                expected_size++;
            }
            values[k] = val;
        } else {                                            /* remove */
            CHECK(hm_remove(m, keys[k]) == present[k]);
            if (present[k]) {
                present[k] = 0;
                expected_size--;
            }
        }
    }
    CHECK(hm_size(m) == expected_size);
    int bad = 0;
    for (int k = 0; k < N; k++) {
        char key[16];
        snprintf(key, sizeof key, "key%d", k);
        int v;
        int found = hm_get(m, key, &v);
        if (found != present[k] || (found && v != values[k])) {
            bad++;
        }
    }
    CHECK(bad == 0);
    hm_free(m);
}

int main(void)
{
    test_vec_basics();
    test_vec_structs();
    test_hash_function();
    test_map_basics();
    test_map_against_reference();
    printf("%d checks, %d failures\n", checks, failures);
    return failures != 0;
}
```

**`wordfreq.c`**: a `Vec` remembers each distinct word in the order seen (the map is opaque and has no iterator), and a second `Vec` of structs is sorted with `qsort`.

```c
/* wordfreq: count the words on standard input and print the 10 commonest. */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hashmap.h"
#include "vec.h"

typedef struct {
    char *word;          /* owned copy */
    int count;
} WordCount;

static int by_count_desc(const void *pa, const void *pb)
{
    const WordCount *a = pa, *b = pb;
    if (a->count != b->count) {
        return (a->count < b->count) ? 1 : -1;
    }
    return strcmp(a->word, b->word);
}

int main(void)
{
    HashMap *counts = hm_new();
    Vec words;                              /* each distinct word once, in order seen */
    vec_init(&words, sizeof(char *));
    if (counts == NULL) {
        return 1;
    }
    char buf[64];
    size_t n = 0;
    int c;
    do {
        c = getchar();
        if (c != EOF && isalpha(c)) {
            if (n < sizeof buf - 1) {
                buf[n++] = (char)tolower(c);
            }
        } else if (n > 0) {                 /* a word just ended */
            buf[n] = '\0';
            n = 0;
            int old = 0;
            if (!hm_get(counts, buf, &old)) {
                char *copy = malloc(strlen(buf) + 1);
                if (copy == NULL || vec_push(&words, &copy) != 0) {
                    free(copy);
                    break;
                }
                strcpy(copy, buf);
            }
            if (hm_put(counts, buf, old + 1) != 0) {
                break;
            }
        }
    } while (c != EOF);

    Vec table;
    vec_init(&table, sizeof(WordCount));
    for (size_t i = 0; i < vec_len(&words); i++) {
        WordCount wc;
        wc.word = *(char **)vec_get(&words, i);
        hm_get(counts, wc.word, &wc.count);
        vec_push(&table, &wc);
    }
    qsort(table.data, vec_len(&table), sizeof(WordCount), by_count_desc);
    printf("%zu distinct words\n", hm_size(counts));
    for (size_t i = 0; i < vec_len(&table) && i < 10; i++) {
        WordCount *wc = vec_get(&table, i);
        printf("%6d  %s\n", wc->count, wc->word);
    }

    for (size_t i = 0; i < vec_len(&words); i++) {
        free(*(char **)vec_get(&words, i));
    }
    vec_free(&words);
    vec_free(&table);
    hm_free(counts);
    return 0;
}
```

**`Makefile`**: rules without commands, such as `vec.o: vec.c vec.h`, use make's built-in rule for compiling a `.c` file with `$(CC) $(CFLAGS) -c`.

```text
CC      = gcc
CFLAGS  = -std=c11 -Wall -Wextra -Werror -g
OBJS    = vec.o hashmap.o

test: test.o $(OBJS)
	$(CC) $(CFLAGS) -o test test.o $(OBJS)

vec.o: vec.c vec.h
hashmap.o: hashmap.c hashmap.h
test.o: test.c vec.h hashmap.h

wordfreq: wordfreq.o $(OBJS)
	$(CC) $(CFLAGS) -o wordfreq wordfreq.o $(OBJS)

wordfreq.o: wordfreq.c vec.h hashmap.h

check: test
	./test

sanitize:
	$(CC) $(CFLAGS) -fsanitize=address,undefined -fno-sanitize-recover=all -o test_san test.c vec.c hashmap.c
	./test_san

valgrind: test
	valgrind --leak-check=full --error-exitcode=1 ./test

clean:
	rm -f test test_san wordfreq *.o

.PHONY: check sanitize valgrind clean
```

How it fits together:

* **Failure leaves things unchanged.** `vec_reserve` computes the new capacity and checks
  both overflows before calling `realloc`, and updates `v->data` and `v->cap` only after it
  succeeds. `hm_put` grows the table *before* allocating the entry, and frees the entry if
  the key copy fails. A caller that gets -1 still has a valid structure with all its data.
* **Ownership is explicit.** The map owns its entries and its key copies; `hm_free` releases
  them. In `wordfreq`, the `words` vector holds pointers to strings that `main` allocated, so
  `main` frees each string before freeing the vector itself: the vector owns the *pointers*,
  not what they point to.
* **One search helper.** `find_link` returns the address of the link that points at the
  matching entry, or at the `NULL` that ends the chain. `hm_get` reads through it, `hm_remove`
  unhooks through it, and `hm_put` either updates the entry or appends a new one *at* that
  link. After a resize the buckets have moved, so `hm_put` calls it again: a pointer into the
  old bucket array would be dangling.
* **Cached hashes** make growth cheap (no string is rehashed) and make most failed comparisons
  cost one integer test instead of a `strcmp`.
* **No undefined behaviour in the hash.** FNV-1a's multiplication overflows on almost every
  byte, which is fine only because `uint32_t` is unsigned. The bytes are read as
  `unsigned char`, so non-ASCII text hashes the same on every platform.
* **The tests can fail.** Removing the `m->size--;` line from `hm_remove` makes the
  randomised test report `CHECK failed: hm_size(m) == expected_size`. The same suite passes
  under `make sanitize` and `make valgrind` (22,460 allocations, 22,460 frees, 0 errors).
:::
