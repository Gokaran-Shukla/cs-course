---
title: "Selection sort and insertion sort"
minutes: 65
objectives:
  - "Implement selection sort and insertion sort, and trace them by hand"
  - "Count the comparisons and swaps or shifts each algorithm makes in the best, worst and average case"
  - "Explain what makes a sort stable, and why stability matters for sorting by several keys"
  - "Relate insertion sort's running time to the number of inversions in its input"
---

Binary search can find one name among a billion in 30 steps, but only if the names are
sorted. So how do you sort them in the first place? Pick up a hand of playing cards and
you already know two answers. Some people scan the whole hand for the lowest card, move it
to the left, then look for the next lowest, and so on. Others take the cards one at a time
and slide each into its place among the cards already held. These two everyday methods are
**selection sort** and **insertion sort**. They are the first sorting algorithms everyone
learns because they are simple enough to analyse completely, and in this lesson you will
do exactly that: count every comparison and every move, and discover that two algorithms
with the same big-O can behave very differently in practice.

## The sorting problem

A list `a` is **sorted** (in increasing order) if `a[0] <= a[1] <= … <= a[n-1]`. The
**sorting problem** is: rearrange the elements of a list so that it is sorted. The output
must be a **permutation** of the input: the same elements, each appearing the same number of
times, only in a new order.

Both algorithms in this lesson are:

* **comparison sorts**: they learn about the data only by comparing two elements with `<`
  or `>`;
* **in place**: they rearrange the list itself, using only $O(1)$ extra memory (a few
  variables), rather than building a new list.

To analyse a sort we count two kinds of operation: **comparisons** between elements, and
data **moves**, either **swaps** (exchanging two elements) or **shifts** (copying an element
one place along). On some data, comparisons are the expensive part (comparing two long
strings); on other data, moves are (shifting large records around in memory).

Checking that a list is sorted takes one pass:

```python run
def is_sorted(a):
    return all(a[i] <= a[i + 1] for i in range(len(a) - 1))

print(is_sorted([1, 2, 2, 5]), is_sorted([3, 1, 2]), is_sorted([]))
```

## Selection sort

**Idea.** Find the smallest element and swap it into position 0. Then find the smallest
of the rest and swap it into position 1. Continue until the list is sorted. At every stage
the list is split into a sorted part on the left and an unsorted part on the right:

```text
  [ sorted, and the smallest i items | the rest, in any order ]
    a[0] ... a[i-1]                    a[i] ... a[n-1]
```

That picture is the **loop invariant**: before pass `i`, `a[:i]` holds the `i` smallest
elements in sorted order. Each pass selects the minimum of the unsorted part and moves the
boundary one step right.

```python run
def selection_sort(a):
    n = len(a)
    for i in range(n - 1):
        smallest = i
        for j in range(i + 1, n):          # find the minimum of a[i:]
            if a[j] < a[smallest]:
                smallest = j
        a[i], a[smallest] = a[smallest], a[i]   # put it at position i

data = [29, 10, 14, 37, 13]
selection_sort(data)
print(data)
```

The outer loop stops at `n - 2`: once the first `n - 1` positions hold the right elements,
the last one must be the largest.

:::example Tracing selection sort
**Problem.** Sort `[29, 10, 14, 37, 13]` with selection sort, recording each pass, and count
the comparisons and swaps.

**Plan.** In pass `i`, scan `a[i:]` for its minimum (that costs `n - 1 - i` comparisons), then
swap it into position `i`.

**Solution.** In the last column the sorted part (after the pass) is in bold.

| pass `i` | unsorted part scanned | minimum (index) | comparisons | list after the swap |
|---|---|---|---|---|
| 0 | 29 10 14 37 13 | 10 (1) | 4 | **10** 29 14 37 13 |
| 1 | 29 14 37 13 | 13 (4) | 3 | **10 13** 14 37 29 |
| 2 | 14 37 29 | 14 (2) | 2 | **10 13 14** 37 29 (swap with itself) |
| 3 | 37 29 | 29 (4) | 1 | **10 13 14 29 37** |

**Check.** Comparisons: $4 + 3 + 2 + 1 = 10 = 5 \times 4 / 2$. Swaps: four executed, but one
swaps an element with itself, so only 3 actually change the list. The result
`[10, 13, 14, 29, 37]` is sorted and contains the same five numbers.
:::

**Analysis.** Pass `i` always scans the whole unsorted part, whatever the data, so the
number of comparisons is

$$
(n-1) + (n-2) + \dots + 1 = \frac{n(n-1)}{2}
$$

for **every** input of size $n$: sorted, reversed or random. Selection sort is $\Theta(n^2)$
in the best, worst and average case alike. It cannot notice that a list is already sorted.

Its strength is moves: exactly one swap per pass, so at most $n - 1$ swaps, which is
$\Theta(n)$. When writing data is far more expensive than reading it (for example, on flash
memory that wears out with every write), that can matter.

## Insertion sort

**Idea.** Keep the left part of the list sorted. Take the next element (the **key**), and
slide it left past every larger element until it reaches its place. This is how most people
sort a hand of cards.

```text
  [ sorted (but not necessarily final) | key | not yet looked at ]
    a[0] ... a[i-1]                      a[i]  a[i+1] ... a[n-1]
```

The invariant is weaker than selection sort's: before pass `i`, `a[:i]` is sorted, but it
contains the first `i` elements *of the input*, not the `i` smallest. Later elements may
still need to slide in among them.

```python run
def insertion_sort(a):
    for i in range(1, len(a)):
        key = a[i]
        j = i - 1
        while j >= 0 and a[j] > key:   # shift larger elements one place right
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = key                 # drop the key into the gap

data = [5, 2, 4, 6, 1, 3]
insertion_sort(data)
print(data)
```

Rather than swapping the key leftwards step by step (three assignments per step), the code
lifts the key out, **shifts** each larger element one place right (one assignment each), and
drops the key into the gap at the end.

The condition `j >= 0 and a[j] > key` relies on **short-circuit evaluation**: when `j` reaches
`-1`, `and` stops before evaluating `a[-1]`, which in Python would silently read the *last*
element of the list.

:::example Tracing insertion sort and counting shifts
**Problem.** Sort `[5, 2, 4, 6, 1, 3]` with insertion sort. Count the shifts, and compare
them with the number of **inversions** in the input: pairs of positions $i < j$ with
$a[i] > a[j]$, that is, pairs that are in the wrong order.

**Plan.** Each pass takes the key `a[i]` and shifts every larger element of the sorted part
one place right.

**Solution.**

| pass `i` | key | sorted part before | elements shifted | list after the pass (sorted part in bold) | shifts |
|---|---|---|---|---|---|
| 1 | 2 | 5 | 5 | **2 5** 4 6 1 3 | 1 |
| 2 | 4 | 2 5 | 5 | **2 4 5** 6 1 3 | 1 |
| 3 | 6 | 2 4 5 | none | **2 4 5 6** 1 3 | 0 |
| 4 | 1 | 2 4 5 6 | 6, 5, 4, 2 | **1 2 4 5 6** 3 | 4 |
| 5 | 3 | 1 2 4 5 6 | 6, 5, 4 | **1 2 3 4 5 6** | 3 |

Total shifts: $1 + 1 + 0 + 4 + 3 = 9$.

Now the inversions of `[5, 2, 4, 6, 1, 3]`, listed by their first element:
5 is before and bigger than 2, 4, 1, 3 (4 pairs); 2 is before 1 (1 pair); 4 is before 1 and
3 (2 pairs); 6 is before 1 and 3 (2 pairs). Total: $4 + 1 + 2 + 2 = 9$.

**Check.** The two counts agree, and this is no coincidence. Each shift moves a larger
element past a smaller one that was after it, which fixes exactly one inversion and creates
none. The sorted list has no inversions. So **the number of shifts equals the number of
inversions in the input**, for every input.
:::

## Best, worst and average case

The **best case** of an algorithm is its cost on the most favourable input of each size,
the **worst case** its cost on the least favourable one, and the **average case** its
expected cost when inputs are drawn at random (here: all orderings of $n$ distinct items
equally likely). Insertion sort's three cases really are different.

* **Best case: already sorted.** Each key is compared once with its left neighbour, found
  to be in place, and nothing moves: $n - 1$ comparisons, 0 shifts, $\Theta(n)$ time.
* **Worst case: reverse sorted.** Every pair is an inversion, so there are
  $\binom{n}{2} = n(n-1)/2$ shifts and about as many comparisons: $\Theta(n^2)$.
* **Average case.** In a random ordering each of the $\binom{n}{2}$ pairs is inverted with
  probability $\tfrac12$, so the expected number of inversions (and shifts) is
  $n(n-1)/4$: half the worst case, but still $\Theta(n^2)$.

More precisely, insertion sort makes $I$ shifts and between $I$ and $I + n - 1$ comparisons,
where $I$ is the number of inversions. An algorithm whose running time improves when the
input is already nearly in order is called **adaptive**. Insertion sort is adaptive;
selection sort is not.

Let's measure both algorithms on the three kinds of input. Each function below counts its
comparisons and its moves (swaps for selection sort, shifts for insertion sort).

```python run
import random
import matplotlib.pyplot as plt

def selection_counts(a):
    a = list(a)
    comps = swaps = 0
    for i in range(len(a) - 1):
        smallest = i
        for j in range(i + 1, len(a)):
            comps += 1
            if a[j] < a[smallest]:
                smallest = j
        if smallest != i:
            a[i], a[smallest] = a[smallest], a[i]
            swaps += 1
    return comps, swaps

def insertion_counts(a):
    a = list(a)
    comps = shifts = 0
    for i in range(1, len(a)):
        key, j = a[i], i - 1
        while j >= 0:
            comps += 1
            if a[j] <= key:
                break
            a[j + 1] = a[j]
            shifts += 1
            j -= 1
        a[j + 1] = key
    return comps, shifts

sizes = [100, 200, 400, 800]
inputs = {
    "sorted":   lambda n: list(range(n)),
    "random":   lambda n: random.sample(range(n), n),
    "reversed": lambda n: list(range(n, 0, -1)),
}
print(f"{'n':>5} {'input':>9} | {'sel comps':>9} {'swaps':>6} | {'ins comps':>9} {'shifts':>7}")
results = {kind: [] for kind in inputs}
for n in sizes:
    for kind, make in inputs.items():
        data = make(n)
        sc, sw = selection_counts(data)
        ic, sh = insertion_counts(data)
        results[kind].append(ic)
        print(f"{n:>5} {kind:>9} | {sc:>9} {sw:>6} | {ic:>9} {sh:>7}")

for kind, comps in results.items():
    plt.plot(sizes, comps, "o-", label=f"insertion sort, {kind}")
plt.plot(sizes, [n * (n - 1) // 2 for n in sizes], "k--", label="selection sort, any input")
plt.xlabel("n")
plt.ylabel("comparisons")
plt.legend()
plt.title("Comparisons made by the two sorts")
plt.show()
```

Read the table carefully:

* Selection sort makes exactly $n(n-1)/2$ comparisons in every row. Only its swap count
  changes, and it never exceeds $n - 1$.
* Insertion sort makes $n - 1$ comparisons on sorted input (a straight line on the plot),
  about $n^2/4$ on random input and about $n^2/2$ on reversed input (both parabolas).
* For random input, insertion sort does about **half** the comparisons of selection sort but
  around $n^2/4$ shifts, against selection sort's $n - 1$ swaps.

| | Selection sort | Insertion sort |
|---|---|---|
| Comparisons, best case | $n(n-1)/2$ | $n - 1$ |
| Comparisons, worst case | $n(n-1)/2$ | $n(n-1)/2$ |
| Comparisons, average | $n(n-1)/2$ | about $n^2/4$ |
| Moves | at most $n - 1$ swaps | exactly $I$ shifts (0 to $n(n-1)/2$) |
| Time: best / worst / average | $\Theta(n^2)$ / $\Theta(n^2)$ / $\Theta(n^2)$ | $\Theta(n)$ / $\Theta(n^2)$ / $\Theta(n^2)$ |
| Adaptive? | no | yes |
| Stable? | no | yes |
| Extra memory | $O(1)$ | $O(1)$ |

The last two rows need explaining.

## Stability

Real data rarely consists of bare numbers. You sort **records**, such as students, files or
transactions, by a **key**, such as a grade, a size or a date. Records can share a key.

:::definition Stable sort
A sorting algorithm is **stable** if records with equal keys keep their original relative
order: if record $x$ came before record $y$ in the input and they have equal keys, then $x$
still comes before $y$ in the output.
:::

Why care? Because stability lets you sort by **several keys** in stages. Suppose a teacher's
list is already in alphabetical order and they sort it by grade with a stable sort. Students
with the same grade stay in alphabetical order, so the result is sorted by grade and then by
name, for free.

Insertion sort is stable because a key only moves left past elements that are **strictly
greater** (`a[j] > key`); it stops as soon as it meets an equal one, so it never jumps over
an equal key. (Write `>=` and you destroy stability.) Selection sort is not stable: its long
swaps can carry an element over an equal one.

:::example Watching selection sort lose stability
**Problem.** Sort the records `("Bo", 2)`, `("Al", 2)`, `("Cy", 1)` by their number, with
each algorithm, and see whether Bo stays ahead of Al.

**Plan.** Run both algorithms with a `key` function that compares only the numbers.

**Solution.**

```python run
def selection_sort_by(a, key):
    for i in range(len(a) - 1):
        smallest = i
        for j in range(i + 1, len(a)):
            if key(a[j]) < key(a[smallest]):
                smallest = j
        a[i], a[smallest] = a[smallest], a[i]

def insertion_sort_by(a, key):
    for i in range(1, len(a)):
        item = a[i]
        j = i - 1
        while j >= 0 and key(a[j]) > key(item):
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = item

records = [("Bo", 2), ("Al", 2), ("Cy", 1)]
for sort in (selection_sort_by, insertion_sort_by):
    r = list(records)
    sort(r, key=lambda rec: rec[1])
    print(f"{sort.__name__:>18}: {r}")
```

1. Selection sort, pass 0: the minimum is `("Cy", 1)` at index 2, and it is **swapped** with
   `("Bo", 2)` at index 0. Bo jumps from the front to the back, over Al:
   `[("Cy", 1), ("Al", 2), ("Bo", 2)]`. Pass 1 changes nothing.
2. Insertion sort, pass 1: the key is Al (2). Bo's 2 is not greater than 2, so Al stays
   where it is. Pass 2: the key Cy (1) slides left past both 2s, which keep their order:
   `[("Cy", 1), ("Bo", 2), ("Al", 2)]`.

**Check.** Both outputs are sorted by number, but only insertion sort kept Bo before Al.
One counterexample is enough to prove that selection sort is not stable.
:::

Python's own `sorted` and `list.sort` are guaranteed stable, which is why the "sort by the
secondary key first, then by the primary key" trick is common Python practice. You will use
it in lesson 5.

:::aside Going deeper: why these sorts are stuck at $n^2$
Insertion sort fixes one inversion per shift, because each shift exchanges two **adjacent**
elements. A random list has $n(n-1)/4$ inversions on average, so *any* algorithm that only
ever swaps neighbours (bubble sort is another) needs $\Omega(n^2)$ moves on average. To beat
$n^2$, an algorithm must move elements over long distances, fixing many inversions at once.
Merge sort, quicksort and heapsort do this and run in $O(n \log n)$; you will meet them in the
Level 2 module on algorithm design. A deeper result says that every comparison sort needs
$\Omega(n \log n)$ comparisons in the worst case, so $n \log n$ is the best possible.
:::

:::warning Common mistakes
1. **Off-by-one in the inner loop of selection sort.** The scan must start at `i + 1`
   (or `i`) and run to the **end** of the list, `range(i + 1, n)`, not `range(i + 1, n - 1)`,
   which never looks at the last element.
2. **Swapping inside the scan.** Swapping every time a smaller element is seen still sorts,
   but makes many swaps per pass and throws away selection sort's main strength.
3. **Forgetting `j >= 0` in insertion sort.** Without it, `j` runs past the front: Python reads
   `a[-1]`, `a[-2]`, … (elements from the *end*), shifts them wrongly and can scramble the list.
   Writing the test second, `a[j] > key and j >= 0`, still stops the loop, but it reads `a[-1]`
   first for no reason; in C or Java that read is outside the array, so keep `j >= 0` first.
4. **Writing `a[j] >= key`.** The list still gets sorted, but the sort is no longer stable,
   and equal elements cause pointless shifts.
5. **Dropping the key at `a[j]` instead of `a[j + 1]`.** When the loop stops, `j` points at
   the element that is *not* larger, so the gap is one to its right.
6. **Expecting selection sort to be fast on sorted input.** It always makes $n(n-1)/2$
   comparisons.
7. **Returning a sorted copy when the task says "in place"** (or the reverse). In-place
   functions mutate their argument and, by Python convention, return `None`, as
   `list.sort` does.
:::

:::quiz Quick check
- q: "How many comparisons does selection sort make on an already sorted list of 10 elements?"
  options: ["9", "10", "45", "90"]
  answer: C
  solution: |
    1. Selection sort scans the whole unsorted part on every pass, whatever the data.
    2. The scans compare $9 + 8 + \dots + 1 = 10 \times 9 / 2 = 45$ pairs: **C**.
    3. A (9) is insertion sort's best case, not selection sort's. B and D come from using $n$ or $n(n-1)$ instead of $n(n-1)/2$.
- q: "How many shifts does insertion sort make on `[3, 1, 2]`?"
  options: ["1", "2", "3", "0"]
  answer: B
  solution: |
    1. Shifts equal the number of inversions.
    2. Inversions: (3, 1) and (3, 2). The pair (1, 2) is in order. So 2 inversions.
    3. Check by tracing: key 1 shifts 3 (one shift) giving `[1, 3, 2]`; key 2 shifts 3 (one shift) giving `[1, 2, 3]`. Total **2**.
- q: "Which statements about insertion sort are true? Select all that apply."
  type: multi
  options: ["It runs in $\\Theta(n)$ time on an already sorted list", "It is stable as written with `a[j] > key`", "It always makes $n(n-1)/2$ comparisons", "Its number of shifts equals the number of inversions in the input", "It never makes more than $n - 1$ moves"]
  answer: [A, B, D]
  solution: |
    1. A: on sorted input each key needs one comparison and no shifts, so $n - 1$ comparisons: true.
    2. B: a key never moves past an element equal to it, so equal keys keep their order: true.
    3. C: that is selection sort; insertion sort's count depends on the input. False.
    4. D: each shift fixes exactly one inversion: true.
    5. E: that describes selection sort's swaps; insertion sort can make $n(n-1)/2$ shifts on reversed input. False.
- q: "You must sort 1,000 large records where writing a record is 100 times more expensive than comparing two keys. Which algorithm in this lesson keeps the number of writes lowest?"
  options: ["Insertion sort", "Selection sort", "Both make the same number of writes", "Neither: both make about $n^2$ writes"]
  answer: B
  solution: |
    1. Selection sort makes at most $n - 1 = 999$ swaps (about 2,000 record writes).
    2. Insertion sort makes one shift per inversion: about $n^2/4 = 250{,}000$ writes on random data.
    3. So **selection sort** keeps writes lowest, even though it makes more comparisons. D is wrong because selection sort's writes are linear.
:::

## Exercises

:::exercise [easy] Is it sorted?
Write `is_sorted(a)` that returns `True` if `a` is in non-decreasing order
(`a[0] <= a[1] <= …`) and `False` otherwise. Use a single loop that stops as soon as it
finds a pair out of order.

```python starter
def is_sorted(a):
    # your code here
    pass
```
```python tests
assert is_sorted([]) is True, "the empty list is sorted"
assert is_sorted([7]) is True
assert is_sorted([1, 2, 2, 3]) is True, "equal neighbours are allowed"
assert is_sorted([1, 3, 2]) is False
assert is_sorted([2, 1]) is False
assert is_sorted(["a", "b", "c"]) is True
assert is_sorted(list(range(10**5))) is True
```

:::solution
```python
def is_sorted(a):
    for i in range(len(a) - 1):
        if a[i] > a[i + 1]:
            return False
    return True
```
It is enough to compare **neighbours**: if every adjacent pair is in order, then by chaining
the inequalities the whole list is. The loop runs to `len(a) - 2` so that `a[i + 1]` stays
inside the list, and for lists of length 0 or 1 it does not run at all, correctly giving
`True`. Worst case $n - 1$ comparisons: $\Theta(n)$.
:::
:::

:::exercise [easy] Selection sort
Write `selection_sort(a)` that sorts the list `a` **in place** (it should change `a` and
return `None`).

```python starter
def selection_sort(a):
    # your code here
    pass
```
```python tests
import random
for n in range(0, 12):
    data = [random.randint(0, 5) for _ in range(n)]
    expected = sorted(data)
    result = selection_sort(data)
    assert result is None, "sort in place and return None, like list.sort"
    assert data == expected, f"got {data}, expected {expected}"
words = ["pear", "apple", "fig"]
selection_sort(words)
assert words == ["apple", "fig", "pear"]
```

:::solution
```python
def selection_sort(a):
    n = len(a)
    for i in range(n - 1):
        smallest = i
        for j in range(i + 1, n):
            if a[j] < a[smallest]:
                smallest = j
        a[i], a[smallest] = a[smallest], a[i]
```
After pass `i`, position `i` holds the smallest element of `a[i:]`, so `a[:i+1]` holds the
`i + 1` smallest elements in order. Python's tuple assignment swaps two items without a
temporary variable. Because the function only mutates `a`, it returns `None` automatically.
:::
:::

:::exercise [medium] Insertion sort
Write `insertion_sort(a)` that sorts `a` in place, using shifts rather than swaps.

```python starter
def insertion_sort(a):
    # your code here
    pass
```
```python tests
import random
for n in range(0, 15):
    data = [random.randint(-3, 3) for _ in range(n)]
    expected = sorted(data)
    insertion_sort(data)
    assert data == expected, f"got {data}, expected {expected}"
d = [5, 4, 3, 2, 1]
insertion_sort(d)
assert d == [1, 2, 3, 4, 5], "reverse-sorted input"
d = [1, 2, 3]
insertion_sort(d)
assert d == [1, 2, 3], "already sorted input"
```

:::hint
For each `i` from 1, save `key = a[i]`, then move `j` left from `i - 1` while `j >= 0` and
`a[j] > key`, copying `a[j]` to `a[j + 1]`. Finally put the key at `a[j + 1]`.
:::

:::solution
```python
def insertion_sort(a):
    for i in range(1, len(a)):
        key = a[i]
        j = i - 1
        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = key
```
The invariant is that `a[:i]` is sorted before each pass. The inner loop opens a gap by
shifting every larger element one step right, and stops at the first element that is not
larger (or at the front). That element's right-hand neighbour, `a[j + 1]`, is the gap, so
the key goes there. The order of the two tests in the `while` matters: `j >= 0` must be
checked first.
:::
:::

:::exercise [medium] Counting selection sort's work
Write `selection_counts(a)` that sorts a **copy** of `a` with selection sort and returns a
pair `(comparisons, swaps)`. Count a swap only when it actually exchanges two different
positions (`smallest != i`).

```python starter
def selection_counts(a):
    # your code here
    pass
```
```python tests
assert selection_counts([29, 10, 14, 37, 13]) == (10, 3), "the worked example"
assert selection_counts([1, 2, 3, 4, 5]) == (10, 0), "sorted: no swaps, same comparisons"
assert selection_counts([5, 4, 3, 2, 1]) == (10, 2), "reversed needs only 2 swaps!"
assert selection_counts([]) == (0, 0)
data = [3, 1, 2]
selection_counts(data)
assert data == [3, 1, 2], "sort a copy, leave the argument unchanged"
assert selection_counts(list(range(100, 0, -1)))[0] == 4950
```

:::solution
```python
def selection_counts(a):
    a = list(a)                     # work on a copy
    comparisons = swaps = 0
    n = len(a)
    for i in range(n - 1):
        smallest = i
        for j in range(i + 1, n):
            comparisons += 1
            if a[j] < a[smallest]:
                smallest = j
        if smallest != i:
            a[i], a[smallest] = a[smallest], a[i]
            swaps += 1
    return comparisons, swaps
```
The comparison count is always $n(n-1)/2$. The swap count depends on the data, and the
reversed list is a surprise: pass 0 swaps 5 and 1, giving `[1, 4, 3, 2, 5]`; pass 1 swaps 4
and 2, giving `[1, 2, 3, 4, 5]`; the remaining passes find each minimum already in place.
Each swap of a reversed list fixes **two** positions at once.
:::
:::

:::exercise [medium] Counting inversions
Write `count_inversions(a)` that returns the number of pairs of indices $i < j$ with
$a[i] > a[j]$. A simple $O(n^2)$ double loop is fine. The tests also check the fact from the
lesson: insertion sort makes exactly that many shifts.

```python starter
def count_inversions(a):
    # your code here
    pass
```
```python tests
assert count_inversions([5, 2, 4, 6, 1, 3]) == 9, "the worked example"
assert count_inversions([1, 2, 3]) == 0
assert count_inversions([3, 2, 1]) == 3
assert count_inversions([2, 2]) == 0, "equal elements are not inverted"
assert count_inversions(list(range(50, 0, -1))) == 50 * 49 // 2

def shifts(a):
    a, s = list(a), 0
    for i in range(1, len(a)):
        key, j = a[i], i - 1
        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]; j -= 1; s += 1
        a[j + 1] = key
    return s

import random
for _ in range(100):
    data = [random.randint(0, 9) for _ in range(random.randint(0, 20))]
    assert count_inversions(data) == shifts(data), f"mismatch on {data}"
```

:::solution
```python
def count_inversions(a):
    n = len(a)
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            if a[i] > a[j]:
                count += 1
    return count
```
We look at each unordered pair once (that is $n(n-1)/2$ pairs) and count those in the
wrong order. Using strict `>` means equal elements are not inversions, matching insertion
sort, which never shifts past an equal key. (Inversions can be counted in $O(n \log n)$ time
with a modified merge sort, a classic exercise you will meet later.)
:::
:::

:::exercise [hard] A stable selection sort
Selection sort is unstable because of its long swaps. Fix that: write
`stable_selection_sort(a, key)` that sorts the list `a` in place by `key(item)`, still
selecting the minimum of the unsorted part each pass, but placing it so that equal keys keep
their original order.

```python starter
def stable_selection_sort(a, key):
    # your code here
    pass
```
```python tests
records = [("Bo", 2), ("Al", 2), ("Cy", 1), ("Di", 2), ("Ed", 1)]
r = list(records)
stable_selection_sort(r, key=lambda rec: rec[1])
assert r == sorted(records, key=lambda rec: rec[1]), f"not stable: {r}"
assert r == [("Cy", 1), ("Ed", 1), ("Bo", 2), ("Al", 2), ("Di", 2)]
import random
for _ in range(100):
    data = [(random.randint(0, 3), k) for k in range(random.randint(0, 15))]
    expected = sorted(data, key=lambda t: t[0])
    stable_selection_sort(data, key=lambda t: t[0])
    assert data == expected
```

:::hint
Two changes. When scanning for the minimum, use strict `<` so that you find the **first**
of several equal minima. Then, instead of swapping, remove the minimum from its position and
insert it at position `i`, shifting the elements in between one place right, so nobody
jumps over anybody.
:::

:::solution
```python
def stable_selection_sort(a, key):
    n = len(a)
    for i in range(n - 1):
        smallest = i
        for j in range(i + 1, n):
            if key(a[j]) < key(a[smallest]):     # strict: keeps the FIRST minimum
                smallest = j
        item = a[smallest]
        for k in range(smallest, i, -1):         # shift a[i:smallest] right by one
            a[k] = a[k - 1]
        a[i] = item
```
The swap is replaced by a **rotation** of `a[i..smallest]`: the minimum moves to the front
of that block and everything else in it moves one step right, keeping its order. Since we
take the first of equal minima, records with equal keys are placed in their original order.
Stability costs us selection sort's main advantage: rotations can make $\Theta(n^2)$ moves
in total instead of $n - 1$ swaps. (`a.insert(i, a.pop(smallest))` does the same rotation
in one line, with the same cost.)
:::
:::

:::exercise [hard] Binary insertion sort
Insertion sort finds each key's place by walking left one comparison at a time. But
`a[:i]` is sorted, so the place can be found by **binary search**. Write
`binary_insertion_sort(a)` that sorts `a` in place this way and returns the number of
comparisons it made between elements. Write your own binary search (do not use `bisect`),
and make it stable: an equal key goes **after** the existing equal keys.

```python starter
def binary_insertion_sort(a):
    comparisons = 0
    # your code here
    return comparisons
```
```python tests
import random
for n in range(0, 20):
    data = [random.randint(0, 6) for _ in range(n)]
    expected = sorted(data)
    binary_insertion_sort(data)
    assert data == expected, f"got {data}"
rev = list(range(1024, 0, -1))
c = binary_insertion_sort(rev)
assert rev == list(range(1, 1025))
assert c <= 10 * 1024, f"{c} comparisons is too many for binary search (plain insertion sort needs 523776)"
assert binary_insertion_sort([]) == 0
```

:::hint
For key `a[i]`, search the half-open range `[0, i)` for the first position whose element is
**greater** than the key (like `bisect_right`): if `a[mid] <= key` go right (`lo = mid + 1`),
else `hi = mid`. Count one comparison per probe. Then shift `a[pos:i]` right by one and put
the key at `pos`.
:::

:::solution
```python
def binary_insertion_sort(a):
    comparisons = 0
    for i in range(1, len(a)):
        key = a[i]
        lo, hi = 0, i                     # find first index in a[0:i] with a[idx] > key
        while lo < hi:
            mid = (lo + hi) // 2
            comparisons += 1
            if a[mid] <= key:
                lo = mid + 1
            else:
                hi = mid
        for k in range(i, lo, -1):        # shift a[lo:i] right by one
            a[k] = a[k - 1]
        a[lo] = key
    return comparisons
```
Each search costs about $\log_2 i$ comparisons, so the total is about
$\log_2 1 + \log_2 2 + \dots + \log_2(n-1) = \log_2((n-1)!) = \Theta(n \log n)$; for the reversed
list of 1,024 it is under 10,000, against 523,776 for plain insertion sort. Going right on
equality (`<=`) places a key after its equals, which keeps the sort stable. But the
**shifts** are unchanged: one per inversion, $\Theta(n^2)$ in the worst case. So the
algorithm is still $\Theta(n^2)$ overall. It wins when comparisons are expensive (long
strings, complex keys) and moves are cheap, which is exactly why Python's Timsort uses binary
insertion sort for its short runs (lesson 5).
:::
:::

:::exercise [hard] Nearly sorted data
A list is **$k$-sorted** if every element is at most $k$ positions away from where it belongs
in the sorted order. (Think of timestamps from network messages that arrive slightly out of
order.) Prove that insertion sort runs in $O(nk)$ time on a $k$-sorted list of length $n$.
Then say which algorithm from this lesson you would use for a million-item list that is
3-sorted, and roughly how many shifts it would make at most.

:::hint
Bound the number of inversions. If $a[i] > a[j]$ with $i < j$, how far apart can $i$ and $j$
be, given that neither element is more than $k$ places from home?
:::

:::solution
Insertion sort costs $O(n + I)$, where $I$ is the number of inversions (it makes $I$ shifts
and at most $I + n - 1$ comparisons). So it suffices to show $I \le 2kn$.

Take an inversion: $i < j$ but $a[i] > a[j]$. Let $p$ and $q$ be the final sorted positions
of these two elements. Since $a[i] > a[j]$, the element at $i$ belongs **after** the one at
$j$; with distinct values, $p > q$. Each element is at most $k$ from home, so
$p \le i + k$ and $q \ge j - k$. Therefore $j - k \le q < p \le i + k$, which gives
$j - i < 2k$. So every inversion pairs an element with one of the fewer than $2k$ elements
just after it, and $I < 2kn$. (With equal values, pick final positions for equal elements in
their original order; the same argument applies.)

Hence insertion sort makes $O(nk)$ shifts and comparisons, and runs in $O(n + nk) = O(nk)$ time.
For a 3-sorted list of a million items that is fewer than $2 \times 3 \times 10^6 = 6$ million
shifts: effectively linear. Selection sort would still make $n(n-1)/2 \approx 5 \times 10^{11}$
comparisons, because it cannot take advantage of the order. This is the practical meaning of
"adaptive".
:::
:::

:::summary
- **Selection sort** repeatedly selects the minimum of the unsorted part and swaps it into place: always $n(n-1)/2$ comparisons, at most $n - 1$ swaps, $\Theta(n^2)$ in every case, not stable, not adaptive.
- **Insertion sort** slides each element left into a growing sorted prefix: $n - 1$ comparisons on sorted input ($\Theta(n)$), $n(n-1)/2$ on reversed input, about $n^2/4$ on average; stable and adaptive.
- Insertion sort's shifts equal the number of **inversions** (pairs in the wrong order), which is why it is fast on nearly sorted data.
- **Best, worst and average case** are the cost on the most favourable input, the least favourable input, and a random input; for selection sort they coincide, for insertion sort they do not.
- A **stable** sort keeps records with equal keys in their original order, which allows sorting by several keys in stages.
- Both are in place with $O(1)$ extra memory. Sorts that only fix one inversion per move are stuck at $\Theta(n^2)$ on average; $O(n \log n)$ sorts move elements over long distances.
:::
