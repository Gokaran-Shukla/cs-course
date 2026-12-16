---
title: "Memory management and garbage collection"
minutes: 85
objectives:
  - "Explain stack and heap allocation, and the bugs of manual memory management: leaks, dangling pointers and double frees"
  - "Define garbage as unreachable memory, and compute reachability from a set of roots"
  - "Implement and compare reference counting, mark-and-sweep, copying and compacting collectors on a model heap"
  - "Explain generational and concurrent collection, write barriers, and the trade-offs between pause time, throughput and memory"
  - "Recognise how CPython, the JVM, Go, JavaScript engines, Swift and Rust manage memory"
---

Every closure your interpreter built in lesson 3, every box in lesson 4 and every environment
dictionary took memory, and none of your code ever gave a byte of it back. You did not have to:
Python reclaimed it for you, silently, millions of times. In C you would have had to call `free`
at exactly the right moment for each one, and getting that wrong is not a small matter. Both
Microsoft and the Chromium project have reported that around 70% of their serious security
vulnerabilities are memory-safety bugs of the kind you will meet in this lesson. Automatic memory
management, **garbage collection**, is one of the great inventions of programming languages
(John McCarthy, for Lisp, in 1959). Here you will build the classic collectors on a model heap and
see what the collector inside every Python, Java, Go and JavaScript program is doing.

## Stack, heap and manual management

A running program stores data in two main places. The **stack** holds each function call's local
variables in a **frame**; a frame is pushed when the function is called and popped when it
returns, so stack memory is reclaimed automatically and instantly, in strict last-in-first-out
order. The **heap** holds data whose lifetime does not follow that order: objects returned from
functions, data structures that grow, and, as lesson 3 showed, closures and the environments
they capture, which outlive the call that created them.

Heap memory must be **allocated** and later **freed**. In C this is manual:

```c
#include <stdlib.h>
#include <string.h>

char *greeting(void) {
    char *s = malloc(6);          // allocate 6 bytes on the heap
    strcpy(s, "hello");
    return s;                     // fine: heap memory outlives the call
}

int main(void) {
    char *g = greeting();
    free(g);                      // give it back
    g[0] = 'J';                   // BUG 1: use after free (dangling pointer)
    free(g);                      // BUG 2: double free
    char *h = greeting();
    h = greeting();               // BUG 3: leak: the first string is now unreachable
    return 0;
}
```

```text
Compiled with gcc and run under AddressSanitizer:
ERROR: AddressSanitizer: heap-use-after-free on address 0x602000000010
WRITE of size 1 at 0x602000000010 thread T0
```

Each bug has its own symptom:

* A **memory leak** frees too late (never): the program's memory grows until it is killed.
* A **dangling pointer** frees too early: later code reads or writes memory that now belongs to
  something else, corrupting it silently. Attackers exploit exactly this.
* A **double free** frees twice, corrupting the allocator's own records.

The program cannot know when to free an object unless it knows that **nothing will use it
again**. That is the question a garbage collector answers automatically.

## Garbage is what you cannot reach

Whether an object will be used again is undecidable in general (it depends on which branches the
program will take). Collectors use a safe approximation: an object that the program has **no way
to reach** can certainly never be used again.

The **roots** are the references the program can use directly: local variables in every stack
frame, global variables, and values in CPU registers. An object is **reachable** if there is a
path of references to it from some root. Everything else is **garbage**. So the heap is a
directed graph (objects are nodes, references are edges), and finding the live objects is graph
search from the roots (dsa-230).

```text
 roots: [env]                                   reachable:  env, clo, n, body
                                                garbage:    old, tmp1, tmp2
   env ──► clo ──► body          old             (tmp1 and tmp2 point at each other,
    │       │                                     but nothing reachable points at them)
    └─► n ◄─┘           tmp1 ⇄ tmp2
```

In our model, the heap is a dictionary from object names to the list of objects each one
references:

```python run
def reachable(heap, roots):
    """All objects reachable from the roots, by depth-first search."""
    seen = set()
    stack = list(roots)
    while stack:
        obj = stack.pop()
        if obj not in seen:
            seen.add(obj)
            stack.extend(heap[obj])
    return seen

heap = {
    "env": ["clo", "n"],
    "clo": ["body", "n"],
    "body": [],
    "n": [],
    "old": [],
    "tmp1": ["tmp2"],
    "tmp2": ["tmp1"],
}
live = reachable(heap, ["env"])
print("live:   ", sorted(live))
print("garbage:", sorted(set(heap) - live))
```

The search uses an explicit stack rather than recursion: a linked list a million objects long
would overflow Python's recursion limit, and real collectors cannot use recursion for the same
reason. Note that `tmp1` and `tmp2` are garbage even though each is referenced: being referenced
is not enough, you must be referenced **from something live**. That distinction separates the two
great families of collectors.

## Reference counting

The first family keeps, in every object, a **reference count**: the number of references pointing
at it. Every time a reference is created the count goes up; every time one is destroyed (a
variable goes out of scope, a field is overwritten) it goes down. When a count reaches zero, the
object is unreachable, so it is freed at once, and the references **it** held are destroyed in
turn, which may free more objects in a cascade.

```python run
class RCHeap:
    def __init__(self):
        self.count = {}
        self.refs = {}
        self.freed = []

    def new(self, name):
        self.count[name] = 0
        self.refs[name] = []

    def incref(self, name):
        self.count[name] += 1

    def decref(self, name):
        self.count[name] -= 1
        if self.count[name] == 0:
            self.freed.append(name)
            for child in self.refs.pop(name):     # destroying an object drops its references
                self.decref(child)

    def point(self, src, dst):                    # src.field = dst
        self.refs[src].append(dst)
        self.incref(dst)

h = RCHeap()
for name in ["list", "a", "b", "c"]:
    h.new(name)
h.incref("list")                 # a local variable refers to the list
h.point("list", "a"); h.point("a", "b"); h.point("b", "c")
print("counts:", h.count)
h.decref("list")                 # the variable goes out of scope
print("freed in a cascade:", h.freed)

h2 = RCHeap()
h2.new("x"); h2.new("y")
h2.incref("x")                   # a variable refers to x
h2.point("x", "y"); h2.point("y", "x")
h2.decref("x")                   # the variable goes away
print("cycle: counts", h2.count, "freed", h2.freed)
```

Reference counting has real virtues. Memory is reclaimed **immediately**, so a program's memory
use stays close to what it truly needs, and **destructors** run at a predictable moment (which is
how Python closes a file when the last reference to it disappears). The work is spread through the
program rather than gathered into pauses. But it has three costs:

1. **Every** pointer assignment must update two counts, which costs time everywhere, and in
   multi-threaded programs the updates must be atomic, which costs more.
2. Freeing a large structure cascades, so a single `decref` can take a long time.
3. **Cycles leak.** In the second example, `x` and `y` keep each other's count at 1 forever, though
   nothing can reach them. Doubly linked lists, parent pointers in trees and closures that refer to
   themselves (the `letrec` knot from lesson 3!) all form cycles.

:::example A cycle in CPython
**Problem.** CPython, the standard Python implementation, uses reference counting. Show that it
frees ordinary objects immediately, that a cycle survives deletion, and how CPython recovers it.

**Plan.** Give a class a `__del__` method, which runs when an object is freed, so we can see each
free happen. `sys.getrefcount` shows a count (one higher than you might expect, because passing
the object to the function adds a temporary reference).

**Solution.**

1. Create an object, add a second name for it, and watch the count.
2. Delete the names: the object is freed the moment the last one goes.
3. Build a two-object cycle and delete both names: nothing is freed.
4. Call `gc.collect()`, CPython's supplementary **cycle collector**, which finds groups of objects
   referenced only from inside the group.

```python run
import gc, sys

class Node:
    def __init__(self, name):
        self.name = name
        self.other = None
    def __del__(self):
        print("    freeing", self.name)

a = Node("a")
print("references to a:", sys.getrefcount(a) - 1)
b = a
print("after b = a:", sys.getrefcount(a) - 1)
del b
print("deleting the last name for a:")
del a

x, y = Node("x"), Node("y")
x.other, y.other = y, x
print("deleting x and y, which point at each other:")
del x, y
print("  (nothing was freed)")
print("running the cycle collector:")
found = gc.collect()
print("the collector found", found, "unreachable objects")
```

**Check.** `a` is freed the instant its last name is deleted; the cycle is freed only by
`gc.collect()`. CPython runs the cycle collector automatically every so often (it is generational,
as described below), so you rarely call it yourself. Swift's ARC and C++'s `shared_ptr` have no
cycle collector at all: programmers must break cycles by hand with **weak references**, which
point to an object without counting. Python offers them too, in the `weakref` module.
:::

## Tracing: mark and sweep

The second family, **tracing** collectors, does not track references as the program runs. It
lets garbage accumulate, and when memory runs low it stops the program and computes
reachability directly. The original, McCarthy's 1959 collector for Lisp, works in two phases:

1. **Mark:** starting from the roots, visit every reachable object and set a mark bit in it.
2. **Sweep:** walk through the **entire** heap; free every unmarked object, and clear the marks on
   the rest for next time.

Cycles are no problem: unreachable cycles are simply never marked. And the running program pays
nothing extra on pointer assignments.

```python run
def mark_and_sweep(heap, roots):
    """heap: name -> list of names. Returns the list of freed objects; mutates heap."""
    marked = set()
    stack = list(roots)
    while stack:                                   # mark phase
        obj = stack.pop()
        if obj not in marked:
            marked.add(obj)
            stack.extend(heap[obj])
    freed = [obj for obj in heap if obj not in marked]
    for obj in freed:                              # sweep phase
        del heap[obj]
    return freed

heap = {"env": ["clo", "n"], "clo": ["body", "n"], "body": [], "n": [],
        "old": [], "tmp1": ["tmp2"], "tmp2": ["tmp1"]}
print("freed:", mark_and_sweep(heap, ["env"]))
print("heap now:", heap)

# a cyclic environment like the letrec knot: garbage once the root is gone
heap = {"fact_env": ["fact_closure"], "fact_closure": ["fact_env"], "main": []}
print("freed:", mark_and_sweep(heap, ["main"]))
```

Collector designers describe marking with the **tri-colour abstraction**. **White** objects have
not been reached (yet); **grey** objects have been reached but their references not yet scanned
(the ones on the stack); **black** objects have been reached and fully scanned. Marking starts with
the roots grey and ends when no grey objects remain; whatever is still white is garbage. You will
need these colours to understand concurrent collection.

Mark and sweep has two weaknesses. The sweep touches every object, live or dead, so its cost grows
with the whole heap. And freed objects leave holes between live ones: after many collections, free
memory is **fragmented** into small pieces, and a large allocation may fail even though plenty of
memory is free in total.

## Copying and compacting collectors

A **copying collector** fixes both problems at once. C. J. Cheney's 1970 algorithm divides the
heap into two halves, **semispaces**. The program allocates in one, **from-space**, until it is
full. Then the collector copies every reachable object into the other half, **to-space**, packed
together, and the halves swap roles. Garbage is never touched at all: it is simply left behind.

Two ideas make it work:

* When an object is copied, a **forwarding address** (its new location) is left in its old place,
  so later references to it are redirected to the single copy instead of copying it twice.
* To-space doubles as the work queue of a breadth-first search. A **scan** pointer walks through
  the copied objects; each pointer field it finds is updated to point at the to-space copy (copying
  the target first if necessary, at the **free** pointer). When scan catches up with free, every
  reachable object has been copied and fixed up.

```python run
def cheney(from_space, roots):
    """Objects are lists of fields; a field is an int or ("ptr", index).
    Returns (to_space, new_roots)."""
    to_space = []
    forward = {}                         # old index -> new index (forwarding addresses)

    def copy(i):
        if i not in forward:
            forward[i] = len(to_space)   # the free pointer
            to_space.append(list(from_space[i]))
        return forward[i]

    new_roots = [copy(r) for r in roots]
    scan = 0
    while scan < len(to_space):          # breadth-first, with no other queue
        obj = to_space[scan]
        for k, field in enumerate(obj):
            if isinstance(field, tuple):
                obj[k] = ("ptr", copy(field[1]))
        scan += 1
    return to_space, new_roots

from_space = [
    [1, ("ptr", 3)],          # 0: garbage
    [2, ("ptr", 4)],          # 1: a root
    [3],                      # 2: garbage
    [4, ("ptr", 0)],          # 3: garbage (only garbage points to it)
    [5, ("ptr", 5), ("ptr", 1)],   # 4
    [6],                      # 5
]
to_space, roots = cheney(from_space, [1])
for i, obj in enumerate(to_space):
    print(i, obj)
print("roots now:", roots)
```

:::example Tracing Cheney's algorithm
**Problem.** Trace the run above: which objects are copied, in which order, and what do the
pointers become?

**Plan.** Keep track of `to_space`, the forwarding table and the scan position.

**Solution.**

1. Copy the root, object 1, to to-space position 0. Forward: {1 → 0}. Its field still says
   `("ptr", 4)`, an old address.
2. Scan position 0 (old 1): the field points to old 4, not yet copied, so copy it to position 1.
   Forward: {1 → 0, 4 → 1}. The field becomes `("ptr", 1)`.
3. Scan position 1 (old 4): `("ptr", 5)` copies old 5 to position 2; `("ptr", 1)` finds old 1
   already forwarded to 0, so it becomes `("ptr", 0)` without copying. That is the forwarding
   address preventing a second copy, and it is also what makes cycles safe.
4. Scan position 2 (old 5): no pointers. Scan has caught up with free: done.

**Check.** To-space holds 3 objects: `[2, ("ptr", 1)]`, `[5, ("ptr", 2), ("ptr", 0)]`, `[6]`,
matching the printed output. Objects 0, 2 and 3 were never visited, so the collection cost
depended only on the 3 live objects, not on the 6 in the heap. Old 0 and 3 point at each other
through old 3's field, and it did not matter.
:::

Copying collection has striking properties:

* Its cost is proportional to the **live** data only. If most objects are dead, which is usual, a
  collection is very cheap.
* The survivors end up **compacted**, so there is no fragmentation, and allocation becomes **bump
  allocation**: the free space is one block, so allocating is just "return the free pointer and add
  the size", a few machine instructions, faster than any `malloc`.
* Objects that reference each other end up close together, which helps the CPU cache.

The price is that half the heap sits empty at any moment, and that objects **move**, so every
reference in the program must be updated, including those in the roots. (That is why C, where
pointers are raw addresses the collector cannot find reliably, cannot easily use a moving
collector; conservative collectors such as the Boehm collector for C never move objects.)

A **mark-compact** collector gets compaction without the empty half: mark as usual, then slide the
live objects down to the start of the heap, updating pointers. It needs several passes over the
heap, so it is slower per collection, but it uses memory efficiently. You will write one in the
exercises.

## Generations, concurrency and real systems

Measurements of real programs across many languages show a pattern called the **weak generational
hypothesis**: **most objects die young**. The temporary lists, strings and environments created
while evaluating one expression are garbage microseconds later; objects that survive a while tend
to survive a long time.

A **generational collector** exploits this by dividing the heap by age. New objects are allocated
in a small **young generation** (the **nursery**), which is collected often with a fast copying
collector; since most of its objects are dead, each **minor collection** copies very little.
Survivors of a few minor collections are **promoted** to the **old generation**, which is
collected rarely, by a **major collection** using mark-sweep or mark-compact.

There is a catch. A minor collection wants to trace only the young generation, but an old object
might point to a young one, and that young object must survive. Scanning the whole old generation
to find such pointers would defeat the purpose. So the program itself helps: every pointer store
runs a few extra instructions, a **write barrier**, which notices when an old object is made to
point at a young one and records it in a **remembered set**. A minor collection treats the
remembered set as extra roots. You will build this in the last exercise.

Long pauses are unacceptable in many programs: a game cannot freeze for 200 milliseconds, nor can
a trading system or a web server under load. **Incremental** collectors interleave small slices of
collection with the program, and **concurrent** collectors mark on another CPU core while the
program runs. The danger is that the running program, the **mutator** in GC jargon, rearranges
pointers behind the marker's back: if it stores a pointer to a white object into a black object
and removes the only other path to it, the marker will never see that object, and a live object
is freed. Barriers again come to the rescue, by enforcing the **tri-colour invariant**: no black
object may point to a white one (for example, by colouring the white target grey whenever such a
pointer is stored).

Every collector trades between three goods, and no design wins on all of them:

| Goal | Who cares most |
|---|---|
| **Throughput**: little total time spent on memory management | batch jobs, compilers, data processing |
| **Latency**: short, predictable pauses | games, user interfaces, servers |
| **Footprint**: little memory beyond the live data | phones, embedded systems, containers |

Here is how the systems you use make that choice:

| System | Strategy |
|---|---|
| CPython | reference counting, plus a generational cycle collector |
| Java (HotSpot JVM) | generational; several collectors to choose from, such as G1 (the default, region-based) and ZGC (concurrent, compacting, pauses around a millisecond) |
| JavaScript (V8, in Chrome and Node.js) | generational: copying nursery ("scavenger"), concurrent mark-compact for the old generation |
| Go | concurrent, non-moving mark-sweep tuned for low latency, not generational |
| OCaml, Haskell (GHC) | generational, copying minor heap |
| Swift, Objective-C | automatic reference counting (ARC) inserted by the compiler; cycles broken with `weak` |
| Rust | no collector: **ownership** rules, checked at compile time, decide exactly where each value is freed; `Rc` and `Arc` offer opt-in reference counting |
| C, C++ | manual (`malloc`/`free`, `new`/`delete`), with smart pointers (`unique_ptr`, `shared_ptr`) in modern C++ |

Rust deserves a closer look, because it reaches the old goal of C (no collector, no pauses, frees
at predictable points) with the safety of a garbage-collected language. Each value has exactly one
**owner**; when the owner goes out of scope, the value is freed. References may **borrow** a value
temporarily, and the compiler's **borrow checker** proves that no reference outlives the value it
points to. The use-after-free in the C program at the start of this lesson does not compile in
Rust. It is a type system for memory, built on the same ideas as lesson 5's checker.

:::warning Common mistakes
1. **"Garbage collection means no memory leaks."** A collector frees only unreachable objects. An
   object you keep reachable but never use, such as an ever-growing cache or a forgotten list of
   event listeners, leaks just as surely.
2. **"Reference counting is not garbage collection."** It is one of the two classic strategies,
   with different trade-offs. It reclaims promptly but leaks cycles and taxes every pointer write.
3. **Recursive marking.** A recursive `mark` overflows the stack on a long linked list. Use an
   explicit work list.
4. **Forgetting roots.** Every reference the program holds directly, including in registers and in
   every stack frame, is a root. A collector that misses one frees live data: the worst possible
   bug.
5. **Assuming objects stay put.** Under a copying or compacting collector, an object's address
   changes. Never store raw addresses where the collector cannot update them.
6. **Relying on destructors in tracing collectors.** In Java or C#, finalisers run at an
   unpredictable time, or never. Release files and locks explicitly (`with`, `try`-with-resources).
:::

:::quiz Quick check
- q: "Roots are `[A]`, and the heap is `A → B`, `B → C`, `C → B`, `D → A`, `E → E`. Which objects are garbage?"
  options: ["`D` and `E`", "`E` only", "`B`, `C` and `E`", "None: every object is referenced by something"]
  answer: A
  solution: |
    1. From the root `A` we reach `B`, then `C` (and `C` leads back to `B`). So `A`, `B` and `C` are live.
    2. `D` points to `A`, but nothing live points to `D`: garbage.
    3. `E` points only to itself: garbage.
    4. So the answer is **A**. Option D confuses "referenced" with "reachable"; option B misses `D`; option C wrongly treats the `B`-`C` cycle as dead even though `A` reaches it.
- q: "Which statements about reference counting are true? Select all that apply."
  type: multi
  options: ["It frees an object as soon as its last reference disappears", "It reclaims unreachable cycles without help", "It adds work to every pointer assignment", "CPython combines it with a cycle collector"]
  answer: [A, C, D]
  solution: |
    1. A: the count reaching zero triggers the free immediately.
    2. B is false: in a cycle every count stays at least 1, so nothing is freed.
    3. C: each assignment increments one count and decrements another.
    4. D: CPython's `gc` module is exactly that supplement. So **A, C and D**.
- q: "Why is a copying collection cheap when most objects are dead?"
  options: ["It frees dead objects in a single pass over the heap", "Its work is proportional to the live objects, since dead ones are never visited", "It does not need to update pointers", "It uses reference counts to skip dead objects"]
  answer: B
  solution: |
    1. Cheney's algorithm starts at the roots and copies only what it reaches.
    2. Dead objects are never touched; the old semispace is simply reused, so the cost depends on the **live** data: **B**.
    3. A describes a sweep, which is what copying avoids; C is false (it must update every pointer to moved objects); D mixes up the two families.
- q: "What is a write barrier for in a generational collector?"
  options: ["To stop the program while the collector runs", "To record old-to-young pointers so a minor collection need not scan the old generation", "To prevent the program from writing to freed memory", "To count references"]
  answer: B
  solution: |
    1. A minor collection traces only the young generation, but must not free a young object that an old object points to.
    2. The barrier runs on each pointer store and records old-to-young pointers in a **remembered set**, used as extra roots: **B**.
    3. A describes a stop-the-world pause, not a barrier; C is what memory-safe languages guarantee by other means; D is reference counting.
:::

## Exercises

:::exercise [easy] Reachability
Write `garbage(heap, roots)` that returns the **sorted list** of objects that are not reachable
from the roots. `heap` maps each object name to the list of names it references. Use an explicit
stack, not recursion.

```python starter
def garbage(heap, roots):
    # your code here
    pass
```

```python tests
heap = {"A": ["B"], "B": ["C"], "C": ["B"], "D": ["A"], "E": ["E"]}
assert garbage(heap, ["A"]) == ["D", "E"]
assert garbage(heap, ["D"]) == ["E"]
assert garbage(heap, []) == ["A", "B", "C", "D", "E"]
long_chain = {i: [i + 1] for i in range(200000)}
long_chain[200000] = []
long_chain["lost"] = [0]
assert garbage(long_chain, [0]) == ["lost"], "must not hit the recursion limit"
```

:::hint
Keep a `seen` set and a `stack` list initialised from the roots. Pop, skip if seen, otherwise mark
and push its references. At the end, the garbage is every key not in `seen`. Object names may be
numbers or strings, but in each test they are all of one kind, so `sorted` works.
:::

:::solution
```python
def garbage(heap, roots):
    seen = set()
    stack = list(roots)
    while stack:
        obj = stack.pop()
        if obj not in seen:
            seen.add(obj)
            stack.extend(heap[obj])
    return sorted(obj for obj in heap if obj not in seen)
```
This is the mark phase of every tracing collector. With 200,001 objects in a chain, a recursive
version would need 200,001 nested calls, far beyond Python's default limit of about 1,000; the
explicit stack lives on the heap and can grow as large as needed. Real collectors face the same
problem in C, and some use clever tricks (such as **pointer reversal**, the Deutsch-Schorr-Waite
algorithm) to mark with no extra stack at all.
:::
:::

:::exercise [easy] Counting references
Write `ref_counts(heap, roots)` returning a dictionary from every object to the number of
references to it: one for each time it appears in a root list or in another object's reference
list. Then a reference-counting collector would free exactly the objects whose count is 0.

```python starter
def ref_counts(heap, roots):
    # your code here
    pass
```

```python tests
heap = {"A": ["B", "B"], "B": ["C"], "C": [], "D": ["D"]}
assert ref_counts(heap, ["A"]) == {"A": 1, "B": 2, "C": 1, "D": 1}
assert ref_counts(heap, []) == {"A": 0, "B": 2, "C": 1, "D": 1}
assert ref_counts({"x": [], "y": ["x"]}, ["x", "x"]) == {"x": 3, "y": 0}
```

:::solution
```python
def ref_counts(heap, roots):
    counts = {obj: 0 for obj in heap}
    for r in roots:
        counts[r] += 1
    for refs in heap.values():
        for target in refs:
            counts[target] += 1
    return counts
```
Compare the counts with reachability. With no roots, `A` has count 0 and would be freed, which
would cascade to `B` and `C`; but `D`, referenced only by itself, keeps a count of 1 forever.
Count zero implies garbage, but garbage does not imply count zero: reference counting is
**incomplete** in exactly the cyclic cases.
:::
:::

:::exercise [medium] Cascading frees
Complete the reference-counting heap: `decref(name)` decreases the count and, when it reaches
zero, records `name` in `freed` and drops each of its references in turn (which may free more).
Also write `set_field(src, index, dst)`, which overwrites `src`'s reference at position `index`
with `dst`, adjusting both counts. Increment **before** decrementing, so that assigning a field
to the object it already holds is safe.

```python starter
class RCHeap:
    def __init__(self):
        self.count = {}
        self.refs = {}
        self.freed = []

    def new(self, name, refs=()):
        self.count[name] = 0
        self.refs[name] = list(refs)
        for r in refs:
            self.count[r] += 1

    def incref(self, name):
        self.count[name] += 1

    def decref(self, name):
        pass   # your code here

    def set_field(self, src, index, dst):
        pass   # your code here
```

```python tests
h = RCHeap()
h.new("c"); h.new("b", ["c"]); h.new("a", ["b"])
h.incref("a")                       # a root
h.decref("a")
assert h.freed == ["a", "b", "c"], f"cascade expected, got {h.freed}"

h = RCHeap()
h.new("x"); h.new("y"); h.new("holder", ["x"])
h.incref("holder"); h.incref("y")
h.set_field("holder", 0, "y")       # holder.field0 = y : x loses its only reference
assert h.freed == ["x"] and h.count["y"] == 2

h = RCHeap()
h.new("z"); h.new("h", ["z"]); h.incref("h")
h.set_field("h", 0, "z")            # assigning the same object again must not free it
assert h.freed == [] and h.count["z"] == 1

h = RCHeap()
h.new("p"); h.new("q", ["p"]); h.refs["p"].append("q"); h.count["q"] += 1
h.incref("p"); h.decref("p")
assert h.freed == [], "a cycle is never freed by counting alone"
```

:::hint
In `decref`, after freeing, iterate over `self.refs.pop(name)` and call `decref` on each. In
`set_field`, read the old target, store the new one, `incref(dst)`, then `decref(old)`. Think about
what would go wrong in the third test if you decremented first.
:::

:::solution
```python
class RCHeap:
    def __init__(self):
        self.count = {}
        self.refs = {}
        self.freed = []

    def new(self, name, refs=()):
        self.count[name] = 0
        self.refs[name] = list(refs)
        for r in refs:
            self.count[r] += 1

    def incref(self, name):
        self.count[name] += 1

    def decref(self, name):
        self.count[name] -= 1
        if self.count[name] == 0:
            self.freed.append(name)
            for child in self.refs.pop(name):
                self.decref(child)

    def set_field(self, src, index, dst):
        old = self.refs[src][index]
        self.refs[src][index] = dst
        self.incref(dst)
        self.decref(old)
```
If `set_field` decremented first, then in `h.field = h.field` the count of `z` would drop from 1
to 0, `z` would be freed, and the field would then point at a freed object: a dangling pointer
created by the memory manager itself. Incrementing first makes the operation safe in every case.
CPython's `Py_SETREF` macro and C++'s `shared_ptr` assignment follow the same order for the same
reason. Note too that the cascade is recursive: freeing a long list this way can be slow and deep,
which is why some reference-counting systems defer the cascade.
:::
:::

:::exercise [medium] Mark and sweep with a free list
Model a heap of fixed-size cells: `cells` is a list where each entry is either `None` (free) or a
list of cell indices that the cell references. Write `collect(cells, roots)` that marks from the
roots, sets every unmarked, non-free cell to `None`, and returns the sorted list of **all** free
indices (the **free list**, from which the next allocations will be served).

```python starter
def collect(cells, roots):
    # your code here
    pass
```

```python tests
cells = [[1], [], [3], [2], None, [0, 1]]
free = collect(cells, [0])
assert free == [2, 3, 4, 5], free
assert cells == [[1], [], None, None, None, None]
cells = [[0]]
assert collect(cells, []) == [0], "a self-referencing cell with no roots is garbage"
cells = [[1], [0], []]
assert collect(cells, [1]) == [2]
assert cells == [[1], [0], None]
```

:::hint
Mark with an explicit stack and a set. Then sweep with one loop over `range(len(cells))`: a cell
that is not marked becomes `None`; collect every index whose cell is `None` (whether freed now or
before).
:::

:::solution
```python
def collect(cells, roots):
    marked = set()
    stack = list(roots)
    while stack:
        i = stack.pop()
        if i not in marked:
            marked.add(i)
            stack.extend(cells[i])
    free = []
    for i in range(len(cells)):
        if i not in marked:
            cells[i] = None
            free.append(i)
    return free
```
The sweep visits every cell, live or dead, so its cost is proportional to the heap size, while the
mark phase costs in proportion to the live cells. After the first test, the free cells are 2 to 5,
but in a real heap of different-sized objects the holes would be scattered between live objects:
**fragmentation**, which a compacting collector removes. Allocators that serve requests from a
free list are how Lisp systems worked for decades.
:::
:::

:::exercise [hard] Mark-compact
Write a **sliding compactor**. `heap` is a list of objects; each object is a list of fields, where
a field is an `int` or a pointer `("ptr", index)`. `compact(heap, roots)` must keep exactly the
reachable objects, **in their original order**, packed at the start of a new list, with every
pointer (in objects and in the returned roots) updated. Return `(new_heap, new_roots)`.

```python starter
def compact(heap, roots):
    # your code here
    pass
```

```python tests
heap = [
    [10, ("ptr", 3)],      # 0 live
    [99],                  # 1 garbage
    [7, ("ptr", 0)],       # 2 garbage
    [20, ("ptr", 5)],      # 3 live
    [88, ("ptr", 4)],      # 4 garbage (self-loop)
    [30, ("ptr", 0)],      # 5 live (cycle back to 0)
]
new_heap, new_roots = compact(heap, [0])
assert new_heap == [[10, ("ptr", 1)], [20, ("ptr", 2)], [30, ("ptr", 0)]], new_heap
assert new_roots == [0]
new_heap, new_roots = compact([[1], [2], [3, ("ptr", 1)]], [2, 0])
assert new_heap == [[1], [2], [3, ("ptr", 1)]] and new_roots == [2, 0], "all live: nothing moves"
new_heap, new_roots = compact([[1], [2, ("ptr", 3)], [3], [4]], [1])
assert new_heap == [[2, ("ptr", 1)], [4]] and new_roots == [0]
```

:::hint
Three phases, as in the LISP 2 algorithm. (1) **Mark** the reachable indices. (2) **Compute new
addresses**: walk the heap in order; the k-th live object (counting from 0) moves to index k;
store this in a dictionary. (3) **Update and move**: build the new heap from the live objects in
order, replacing each `("ptr", i)` by `("ptr", new_address[i])`, and map the roots the same way.
:::

:::solution
```python
def compact(heap, roots):
    marked = set()
    stack = list(roots)
    while stack:
        i = stack.pop()
        if i not in marked:
            marked.add(i)
            stack.extend(f[1] for f in heap[i] if isinstance(f, tuple))
    new_address = {}
    for i in range(len(heap)):
        if i in marked:
            new_address[i] = len(new_address)
    new_heap = []
    for i in range(len(heap)):
        if i in marked:
            new_heap.append([("ptr", new_address[f[1]]) if isinstance(f, tuple) else f
                             for f in heap[i]])
    return new_heap, [new_address[r] for r in roots]
```
Unlike Cheney's copying collector, sliding compaction keeps objects in **allocation order**, which
some programs depend on for cache locality, and it needs no second semispace. The cost is three
passes over the heap instead of one pass over the live data. In a real implementation the heap is
compacted **in place**: because every live object moves to a lower (or equal) address, sliding
them down in order never overwrites one that has not yet moved, and the forwarding addresses are
stored in the objects' headers rather than in a separate dictionary.
:::
:::

:::exercise [hard] A write barrier and a minor collection
Model a two-generation heap. `heap[name] = {"gen": "young" or "old", "refs": [names]}`. Write
`write(heap, remembered, src, dst)`, which performs `src.refs.append(dst)` and, if `src` is old and
`dst` is young, adds `src` to the set `remembered` (the write barrier). Then write
`minor_gc(heap, roots, remembered)`: trace **only through young objects**, starting from the roots
and from the references of every object in `remembered`; delete every unreached young object;
promote every surviving young object to `"old"`; clear `remembered`; return the sorted list of
deleted names. Old objects are never deleted by a minor collection.

```python starter
def write(heap, remembered, src, dst):
    pass   # your code here

def minor_gc(heap, roots, remembered):
    pass   # your code here
```

```python tests
heap = {"O1": {"gen": "old", "refs": []}, "O2": {"gen": "old", "refs": []},
        "Y1": {"gen": "young", "refs": []}, "Y2": {"gen": "young", "refs": []},
        "Y3": {"gen": "young", "refs": []}, "Y4": {"gen": "young", "refs": []}}
remembered = set()
write(heap, remembered, "O1", "Y1")      # old -> young: recorded by the barrier
write(heap, remembered, "Y1", "Y2")      # young -> young: not recorded
write(heap, remembered, "Y3", "O2")      # young -> old: not recorded
assert remembered == {"O1"}
freed = minor_gc(heap, ["Y4"], remembered)
assert freed == ["Y3"], freed
assert all(heap[n]["gen"] == "old" for n in heap), "survivors are promoted"
assert remembered == set()
assert set(heap) == {"O1", "O2", "Y1", "Y2", "Y4"}

heap = {"Old": {"gen": "old", "refs": []}, "Kid": {"gen": "young", "refs": []}}
heap["Old"]["refs"].append("Kid")         # a store that bypassed the barrier
assert minor_gc(heap, [], set()) == ["Kid"], "without the barrier, a live object is lost"
```

:::hint
`write`: append, then test the two generations. `minor_gc`: start the work list with the roots
plus every reference of every remembered object; when you pop a name, skip it unless it is young
and unseen (old objects stop the trace: we assume they are live). Then delete the young names not
reached, and set the reached young ones to old.
:::

:::solution
```python
def write(heap, remembered, src, dst):
    heap[src]["refs"].append(dst)
    if heap[src]["gen"] == "old" and heap[dst]["gen"] == "young":
        remembered.add(src)

def minor_gc(heap, roots, remembered):
    stack = list(roots)
    for old in remembered:
        stack.extend(heap[old]["refs"])
    reached = set()
    while stack:
        name = stack.pop()
        if heap[name]["gen"] == "young" and name not in reached:
            reached.add(name)
            stack.extend(heap[name]["refs"])
    freed = sorted(n for n in heap if heap[n]["gen"] == "young" and n not in reached)
    for n in freed:
        del heap[n]
    for n in reached:
        heap[n]["gen"] = "old"
    remembered.clear()
    return freed
```
The minor collection never looks inside an old object unless the barrier recorded it, which is
what makes it fast: its work is proportional to the young live objects plus the remembered set,
not to the (usually much larger) old generation. The last test shows why the barrier is not
optional: a pointer store that skips it hides a live young object, and the collector frees it,
leaving `Old` with a dangling reference. This is also the conservative side of generational
collection: `Y3` pointed at `O2`, but `O2` survives regardless, and an old object that has died
since the last major collection keeps its young targets alive until the next major collection
(this is called **nepotism**).
:::
:::

:::summary
- The **stack** frees each call's locals automatically; the **heap** holds data with longer or irregular lifetimes, including closures and their environments. Manual heap management risks **leaks**, **dangling pointers** (use after free) and **double frees**.
- Collectors approximate "will never be used again" by **unreachable from the roots** (stack frames, globals, registers): finding live data is graph search.
- **Reference counting** frees objects the moment their count reaches zero, but taxes every pointer write and **leaks cycles**; CPython adds a cycle collector, Swift and C++ rely on weak references.
- **Mark-and-sweep** traces from the roots and frees the unmarked; it handles cycles but sweeps the whole heap and fragments memory. The **tri-colour** abstraction (white, grey, black) describes marking.
- **Copying** collectors (Cheney) move live objects into a fresh semispace with **forwarding addresses**, costing time proportional to live data and enabling **bump allocation**; **mark-compact** slides live objects together without the spare half.
- **Generational** collectors exploit "most objects die young", using **write barriers** and **remembered sets** for old-to-young pointers; **incremental** and **concurrent** collectors cut pauses using barriers that maintain the tri-colour invariant. Every design trades throughput, latency and footprint; Rust avoids a collector with compile-time **ownership**.
:::
