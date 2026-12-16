---
title: "Divide and conquer and the master theorem"
minutes: 100
objectives:
  - "Recognise the divide, conquer and combine steps in a recursive algorithm"
  - "Write the recurrence for a divide-and-conquer algorithm and solve it with a recursion tree"
  - "Apply the master theorem, and recognise recurrences it does not cover"
  - "Design divide-and-conquer algorithms such as Karatsuba multiplication and maximum subarray"
---

In 1960 the great mathematician Andrey Kolmogorov ran a seminar in Moscow where he conjectured
that multiplying two $n$-digit numbers needs about $n^2$ digit operations, the way you learnt in
school. Nobody had ever done better, and it seemed obvious that every digit of one number has to
meet every digit of the other. Within a week, a 23-year-old student in the audience, Anatoly
Karatsuba, found a way to do it in about $n^{1.585}$ operations, and the conjecture was dead. His
trick was not a clever piece of arithmetic so much as a way of *organising* the work: split each
number in half, solve smaller multiplications, and stitch the answers together. That pattern,
**divide and conquer**, gives you some of the fastest algorithms you will ever use, and this
lesson gives you the tool for predicting their speed at a glance: the **master theorem**.

## The divide-and-conquer pattern

A **divide-and-conquer** algorithm solves a problem in three steps:

1. **Divide** the problem into smaller **subproblems** of the same kind.
2. **Conquer** each subproblem by solving it **recursively** (calling the same algorithm on it),
   unless it is so small that you can solve it directly, the **base case**.
3. **Combine** the subproblem answers into an answer for the whole problem.

You have already met one member of the family: binary search (dsa-130 lesson 3) divides a sorted
list in half, conquers one half and throws the other away, and has nothing to combine. Algorithms
like that, with a single subproblem, are sometimes called **decrease and conquer**.

Here is the smallest example with real combining: finding the largest element of a list by
splitting it in two.

```python run
def dc_max(a, lo, hi):
    """Largest element of a[lo:hi], for a non-empty range."""
    if hi - lo == 1:                  # base case: one element
        return a[lo]
    mid = (lo + hi) // 2              # divide
    left = dc_max(a, lo, mid)         # conquer the left half
    right = dc_max(a, mid, hi)        # conquer the right half
    return left if left >= right else right   # combine

data = [31, 4, 15, 92, 65, 35, 89, 79]
print(dc_max(data, 0, len(data)))
```

Notice that we pass the indices `lo` and `hi` rather than slicing the list: a slice `a[lo:mid]`
copies its elements, and that hidden copying would change the running time.

Divide and conquer did not make this problem faster: a single loop also finds the maximum with
$n - 1$ comparisons, and so does `dc_max` (every comparison in the combine step eliminates one
candidate). The pattern pays off when the combine step can exploit structure that a simple loop
cannot, as you will see with Karatsuba and with merge sort in the next lesson.

:::definition Correctness of a recursive algorithm
A divide-and-conquer algorithm is proved correct by **strong induction on the size** of the input
(math-120 lesson 6): check the base case, then assume the recursive calls return correct answers for
the smaller subproblems and show that the combine step turns them into a correct answer for the
whole. You also need every subproblem to be strictly smaller, or the recursion never ends.
:::

## Recurrences and recursion trees

To find the running time of a recursive algorithm, write a **recurrence**: an equation that gives
the time $T(n)$ on an input of size $n$ in terms of the time on smaller inputs. For an algorithm
that makes $a$ recursive calls, each on an input of size $n/b$, and spends $f(n)$ time dividing and
combining,

$$
T(n) = a\,T(n/b) + f(n), \qquad T(1) = \Theta(1).
$$

| Algorithm | $a$ | $b$ | $f(n)$ | Recurrence |
|---|---|---|---|---|
| Binary search | 1 | 2 | constant | $T(n) = T(n/2) + 1$ |
| `dc_max` | 2 | 2 | constant | $T(n) = 2T(n/2) + 1$ |
| Merge sort (next lesson) | 2 | 2 | linear | $T(n) = 2T(n/2) + n$ |
| Karatsuba | 3 | 2 | linear | $T(n) = 3T(n/2) + n$ |

(Sizes like $n/2$ are really $\lfloor n/2 \rfloor$ and $\lceil n/2 \rceil$. The floors and
ceilings never change the $\Theta$ answer for recurrences like these, so we ignore them, and when
checking by computer we use powers of $b$.)

The most useful way to solve such a recurrence is to draw its **recursion tree**: the root is the
original call, labelled with the work it does *outside* its recursive calls, and its children are
the recursive calls. For $T(n) = 2T(n/2) + n$:

```text
level 0:                 n                          total n
                      /     \
level 1:           n/2       n/2                    total n
                  /   \     /   \
level 2:        n/4  n/4  n/4  n/4                  total n
                 ...   ...   ...   ...
level log2(n):  1  1  1  1  ...  1  1  1            total n   (n leaves)
```

Each level halves the size and doubles the number of calls, so each level does $n$ work in total.
There are $\log_2 n + 1$ levels, so $T(n) = n(\log_2 n + 1) = \Theta(n \log n)$.

In general, level $j$ of the tree for $T(n) = aT(n/b) + n^d$ has $a^j$ calls, each on a problem of
size $n/b^j$, so its total work is

$$
a^j \left(\frac{n}{b^j}\right)^{d} = n^d \left(\frac{a}{b^d}\right)^{j}.
$$

The total is a **geometric series** with ratio $r = a/b^d$, summed over $j = 0, 1, \dots, \log_b n$.
Everything that follows comes from asking whether that ratio is less than, equal to, or greater
than 1. You can check the bookkeeping by letting the computer add up the tree:

```python run
import math

def tree_work(n, a, b, d):
    """Total work of T(n) = a T(n/b) + n^d with T(1) = 1, for n a power of b."""
    if n == 1:
        return 1
    return a * tree_work(n // b, a, b, d) + n ** d

for a, b, d in [(2, 2, 1), (1, 2, 0), (4, 2, 1), (3, 2, 1), (2, 2, 2)]:
    print(f"T(n) = {a}T(n/{b}) + n^{d}")
    for k in [10, 14, 18]:
        n = b ** k
        w = tree_work(n, a, b, d)
        print(f"   n = 2^{k:<3} work = {w:<16} work / (n log2 n) = {w / (n * math.log2(n)):.3f}"
              f"   work / n^log_b(a) = {w / n ** math.log(a, b):.3f}")
```

Look at the ratios that settle down to a constant: for $2T(n/2) + n$ it is $n \log n$; for
$4T(n/2) + n$ and $3T(n/2) + n$ it is $n^{\log_b a}$ (that is $n^2$ and $n^{1.585}$); for
$2T(n/2) + n^2$ neither column settles, because the answer is $\Theta(n^2)$, the work at the root.

## The master theorem

The three possible behaviours of the geometric series give a ready-made answer for most
divide-and-conquer recurrences. The critical quantity is $n^{\log_b a}$, the number of leaves of the
recursion tree.

:::theorem The master theorem (polynomial form)
Let $a \ge 1$, $b > 1$ and $d \ge 0$ be constants, and $T(n) = a\,T(n/b) + \Theta(n^d)$. Then

1. if $a < b^d$ (the root dominates): $T(n) = \Theta(n^d)$;
2. if $a = b^d$ (all levels equal): $T(n) = \Theta(n^d \log n)$;
3. if $a > b^d$ (the leaves dominate): $T(n) = \Theta(n^{\log_b a})$.
:::

:::proof
Level $j$ does $n^d r^j$ work with $r = a/b^d$, for $j = 0, \dots, \log_b n$.

1. If $r < 1$, the geometric series $\sum_j r^j$ is at most $1/(1 - r)$, a constant, and at least
   its first term 1. So the total is $\Theta(n^d)$.
2. If $r = 1$, every level does exactly $n^d$, and there are $\log_b n + 1$ levels:
   $\Theta(n^d \log n)$.
3. If $r > 1$, the series is dominated by its last term, which is at most a constant factor
   ($r/(r-1)$) smaller than the whole sum. The last term is
   $n^d r^{\log_b n} = n^d \cdot a^{\log_b n} / b^{d \log_b n} = n^d \cdot n^{\log_b a} / n^d = n^{\log_b a}$,
   using the identity $a^{\log_b n} = n^{\log_b a}$ (take $\log_b$ of both sides). $\square$
:::

The comparison $a$ versus $b^d$ is the same as comparing $d$ with $\log_b a$. In words: the work
done at the root, $n^d$, competes with the number of leaves, $n^{\log_b a}$; the bigger one wins,
and a tie costs an extra $\log n$ factor.

:::note The general master theorem
Textbooks such as Cormen, Leiserson, Rivest and Stein, *Introduction to Algorithms*, state the
theorem for any function $f(n)$, not just $n^d$. Write $c^* = \log_b a$.

1. If $f(n) = O(n^{c^* - \varepsilon})$ for some $\varepsilon > 0$, then $T(n) = \Theta(n^{c^*})$.
2. If $f(n) = \Theta(n^{c^*} \log^k n)$ for some $k \ge 0$, then $T(n) = \Theta(n^{c^*} \log^{k+1} n)$.
3. If $f(n) = \Omega(n^{c^* + \varepsilon})$ for some $\varepsilon > 0$, and the **regularity
   condition** $a f(n/b) \le c f(n)$ holds for some $c < 1$ and all large $n$, then
   $T(n) = \Theta(f(n))$.

The $\varepsilon$ matters: $f$ must be *polynomially* smaller or larger than $n^{c^*}$. For
example, $T(n) = 2T(n/2) + n \log n$ is case 2 with $k = 1$, giving $\Theta(n \log^2 n)$.
:::

:::example Reading off five recurrences
**Problem.** Solve each recurrence with the master theorem, or say why it does not apply:
(a) $T(n) = T(n/2) + 1$; (b) $T(n) = 8T(n/2) + n^2$; (c) $T(n) = 7T(n/2) + n^2$;
(d) $T(n) = 2T(n/4) + \sqrt n$; (e) $T(n) = T(n - 1) + n$.

**Plan.** For each, identify $a$, $b$, $d$ and compare $a$ with $b^d$.

**Solution.**

1. (a) $a = 1$, $b = 2$, $d = 0$: $b^d = 1 = a$, so case 2: $\Theta(\log n)$. This is binary search.
2. (b) $a = 8$, $b^d = 4$: $a > b^d$, case 3: $\Theta(n^{\log_2 8}) = \Theta(n^3)$. This is the
   obvious divide-and-conquer matrix multiplication (eight half-size products).
3. (c) $a = 7$, $b^d = 4$: case 3: $\Theta(n^{\log_2 7}) \approx \Theta(n^{2.807})$. This is
   **Strassen's algorithm** (1969), which multiplies $2 \times 2$ block matrices with seven products
   instead of eight. Saving one subproblem out of eight changes the exponent.
4. (d) $a = 2$, $b = 4$, $d = 1/2$: $b^d = 2 = a$, case 2: $\Theta(\sqrt n \log n)$.
5. (e) The subproblem has size $n - 1$, not $n/b$: the master theorem does **not** apply. Unrolling
   gives $n + (n-1) + \dots + 1 = n(n+1)/2 = \Theta(n^2)$.

**Check.** Run `tree_work(2**12, 7, 2, 2)` from the cell above and divide by $(2^{12})^{\log_2 7}$:
the ratio is about 2.33, and it stays near that constant for larger powers of 2, as case 3 predicts.
:::

## Karatsuba multiplication

Now the trick that beat Kolmogorov's conjecture. Write two $n$-digit numbers (take $n$ even) as
halves with $m = n/2$ digits each:

$$
x = x_1 \cdot 10^m + x_0, \qquad y = y_1 \cdot 10^m + y_0 .
$$

Then

$$
xy = x_1y_1 \cdot 10^{2m} + (x_1y_0 + x_0y_1)\cdot 10^m + x_0y_0 .
$$

That needs four half-size products: $T(n) = 4T(n/2) + \Theta(n)$ (the additions and shifts are
linear), which is case 3 with $\log_2 4 = 2$: still $\Theta(n^2)$. Splitting alone gained nothing.

Karatsuba's observation is that we need the *sum* $x_1y_0 + x_0y_1$, not the two products
separately, and

$$
(x_1 + x_0)(y_1 + y_0) = x_1y_1 + (x_1y_0 + x_0y_1) + x_0y_0 .
$$

So with three products, $p = x_1y_1$, $q = x_0y_0$ and $s = (x_1 + x_0)(y_1 + y_0)$, the middle term
is $s - p - q$. Now $T(n) = 3T(n/2) + \Theta(n)$, case 3, $\Theta(n^{\log_2 3}) \approx \Theta(n^{1.585})$.

:::example Karatsuba by hand
**Problem.** Multiply $1234 \times 5678$ with one level of Karatsuba.

**Plan.** Split at $m = 2$ digits, make the three products, then combine.

**Solution.**

1. $x_1 = 12$, $x_0 = 34$, $y_1 = 56$, $y_0 = 78$.
2. $p = 12 \times 56 = 672$.
3. $q = 34 \times 78 = 2652$.
4. $s = (12 + 34)(56 + 78) = 46 \times 134 = 6164$.
5. Middle term: $s - p - q = 6164 - 672 - 2652 = 2840$.
6. Combine: $672 \times 10^4 + 2840 \times 10^2 + 2652 = 6\,720\,000 + 284\,000 + 2652 = 7\,006\,652$.

**Check.** $1234 \times 5678 = 7\,006\,652$. Three two-digit products replaced four.
:::

Here it is as a program that counts single-digit multiplications, so you can watch the exponent:

```python run
import math, random

count = 0

def karatsuba(x, y):
    global count
    if x < 10 or y < 10:                  # base case: a one-digit factor
        count += 1
        return x * y
    m = max(len(str(x)), len(str(y))) // 2
    x1, x0 = divmod(x, 10 ** m)           # divide
    y1, y0 = divmod(y, 10 ** m)
    p = karatsuba(x1, y1)                 # conquer: three products, not four
    q = karatsuba(x0, y0)
    s = karatsuba(x1 + x0, y1 + y0)
    return p * 10 ** (2 * m) + (s - p - q) * 10 ** m + q   # combine

random.seed(1)
for n in [16, 32, 64, 128, 256]:
    x = random.randrange(10 ** (n - 1), 10 ** n)
    y = random.randrange(10 ** (n - 1), 10 ** n)
    count = 0
    assert karatsuba(x, y) == x * y
    print(f"n = {n:4}: {count:6} one-digit products   (schoolbook n^2 = {n * n:6},"
          f" n^1.585 = {n ** math.log2(3):8.0f})")
```

Each doubling of $n$ multiplies the count by about 3, not 4: that is the $n^{\log_2 3}$ growth. (Our
counting uses Python's own `*` for the shifts by powers of 10; a real implementation shifts arrays
of digits, which is linear time.) Python itself switches to Karatsuba for very large integers, and
the latest theory, by David Harvey and Joris van der Hoeven in 2019, multiplies in
$O(n \log n)$, though only for astronomically large numbers.

## Designing a divide-and-conquer algorithm: maximum subarray

Given a list of daily profits and losses, such as `[3, -4, 5, -1, 2, -6, 4]`, which run of
consecutive days has the largest total? This is the **maximum subarray** problem. Trying every pair
of start and end days is $\Theta(n^2)$ even with running sums. Divide and conquer does better.

Split the list at the middle. The best run is either

* entirely in the left half (solve recursively),
* entirely in the right half (solve recursively), or
* **crossing** the middle: it consists of a run ending at `mid - 1` plus a run starting at `mid`.

The crossing case is where the design work is. The best crossing run is the best run ending exactly
at `mid - 1` (scan leftwards from the middle, keeping the best running total) joined to the best
run starting exactly at `mid` (scan rightwards). That is a linear scan, so
$T(n) = 2T(n/2) + \Theta(n) = \Theta(n \log n)$.

:::example Maximum subarray by divide and conquer
**Problem.** Find the largest sum of a non-empty run of consecutive elements of
`[3, -4, 5, -1, 2, -6, 4]`.

**Plan.** Implement the three cases above and test against brute force.

**Solution.**

1. Base case: one element, whose only run is itself.
2. Recurse on the two halves.
3. Compute the best crossing run with two scans outwards from the middle.
4. Return the largest of the three.

```python run
import random

def max_subarray(a, lo=0, hi=None):
    """Largest sum of a non-empty run in a[lo:hi]."""
    if hi is None:
        hi = len(a)
    if hi - lo == 1:
        return a[lo]
    mid = (lo + hi) // 2
    best_left = max_subarray(a, lo, mid)
    best_right = max_subarray(a, mid, hi)
    # best run ending at mid - 1
    total, left_part = 0, float("-inf")
    for i in range(mid - 1, lo - 1, -1):
        total += a[i]
        left_part = max(left_part, total)
    # best run starting at mid
    total, right_part = 0, float("-inf")
    for i in range(mid, hi):
        total += a[i]
        right_part = max(right_part, total)
    return max(best_left, best_right, left_part + right_part)

def brute(a):
    return max(sum(a[i:j]) for i in range(len(a)) for j in range(i + 1, len(a) + 1))

print(max_subarray([3, -4, 5, -1, 2, -6, 4]))
random.seed(0)
for _ in range(300):
    a = [random.randint(-9, 9) for _ in range(random.randint(1, 12))]
    assert max_subarray(a) == brute(a)
print("agrees with brute force on 300 random lists")
```

**Check.** The answer is 6, from the run `[5, -1, 2]`, which crosses the middle (`mid = 3`): the best
run ending at index 2 is `[5]` with total 5, and the best starting at index 3 is `[-1, 2]` with
total 1. Brute force agrees on hundreds of random lists.
:::

Divide and conquer is not the last word here: in lesson 5 you will see a dynamic-programming
solution (Kadane's algorithm) that runs in $\Theta(n)$. That is a recurring lesson of algorithm
design: a technique gives you *a* good algorithm, and looking at the structure again may give a
better one.

:::warning Common mistakes
1. **Slicing in the recursion.** `dc_max(a[:mid])` copies half the list at every call, adding
   $\Theta(n)$ work per level that your recurrence did not include. Pass indices instead.
2. **A base case that is never reached.** With `mid = (lo + hi) // 2` and a range of length 1,
   one half is empty; if your base case only handles length 1, an empty half recurses forever.
   Decide whether ranges can be empty and handle that size explicitly.
3. **Forgetting the combine cost.** $T(n) = 2T(n/2)$ and $T(n) = 2T(n/2) + n$ have different
   answers ($\Theta(n)$ versus $\Theta(n \log n)$). Count everything done outside the recursive
   calls, including copying and building results.
4. **Comparing $d$ with $a$ instead of with $\log_b a$.** In $4T(n/2) + n^2$, $\log_2 4 = 2 = d$, so
   it is case 2, $\Theta(n^2 \log n)$, not $\Theta(n^2)$.
5. **Applying the master theorem where it does not fit.** It needs $a$ subproblems of equal size
   $n/b$ with constant $a$ and $b$. $T(n) = T(n-1) + n$, $T(n) = T(n/3) + T(2n/3) + n$ and
   $T(n) = 2T(n/2) + n/\log n$ are all outside it; use a recursion tree (or the more general
   **Akra–Bazzi** method) instead.
:::

:::aside Uneven splits and the Akra–Bazzi method
The recursion tree still works when the pieces are unequal. For $T(n) = T(n/3) + T(2n/3) + n$, every
level that is complete does exactly $n$ work (the sizes at each level add up to $n$), and the
longest path has $\log_{3/2} n$ levels while the shortest has $\log_3 n$. So $T(n)$ is between
$n \log_3 n$ and $n \log_{3/2} n$: $\Theta(n \log n)$. The **Akra–Bazzi** theorem (1998) turns this
reasoning into a formula for recurrences $T(n) = \sum_i a_i T(n/b_i) + f(n)$ with different
$b_i$. You will see this exact recurrence when quicksort splits a list 1:2 in the next lesson.
:::

:::quiz Quick check
- q: "What does the master theorem give for $T(n) = 4T(n/2) + n$?"
  options: ["$\\Theta(n)$", "$\\Theta(n \\log n)$", "$\\Theta(n^2)$", "$\\Theta(n^2 \\log n)$"]
  answer: C
  solution: |
    1. $a = 4$, $b = 2$, $d = 1$, so $b^d = 2$.
    2. $a = 4 > 2 = b^d$: the leaves dominate (case 3).
    3. $T(n) = \Theta(n^{\log_2 4}) = \Theta(n^2)$: **C**.
    4. A is the root's work only; B would need $a = b^d$; D would need $d = 2$ (a tie at $n^2$).
- q: "What does the master theorem give for $T(n) = 9T(n/3) + n^2$?"
  options: ["$\\Theta(n^2)$", "$\\Theta(n^2 \\log n)$", "$\\Theta(n^3)$", "$\\Theta(n^9)$"]
  answer: B
  solution: |
    1. $a = 9$, $b = 3$, $d = 2$, so $b^d = 9 = a$.
    2. A tie: every level of the recursion tree does $n^2$ work, and there are $\log_3 n + 1$ levels.
    3. $T(n) = \Theta(n^2 \log n)$: **B**. A forgets the levels; C and D misuse the numbers.
- q: "Which recurrences can the polynomial master theorem solve directly? Select all that apply."
  type: multi
  options:
    - "$T(n) = 3T(n/2) + n$"
    - "$T(n) = T(n - 1) + 1$"
    - "$T(n) = T(n/3) + T(2n/3) + n$"
    - "$T(n) = 2T(n/2) + n^3$"
  answer: [A, D]
  solution: |
    1. A has the form $aT(n/b) + n^d$ with $a = 3$, $b = 2$, $d = 1$: case 3, $\Theta(n^{\log_2 3})$.
    2. B shrinks by subtraction, not division, so it is outside the theorem (its answer is $\Theta(n)$ by unrolling).
    3. C has two subproblems of different sizes, so there is no single $b$ (the answer, $\Theta(n \log n)$, needs a recursion tree or Akra–Bazzi).
    4. D has $a = 2$, $b = 2$, $d = 3$: case 1, $\Theta(n^3)$.
    5. So **A and D**.
- q: "Karatsuba's algorithm is faster than the obvious split into halves because it..."
  options:
    - "splits the numbers into three parts instead of two"
    - "computes three half-size products instead of four"
    - "avoids the additions in the combine step"
    - "uses fewer levels of recursion"
  answer: B
  solution: |
    1. Both versions split into halves, so the number of levels ($\log_2 n$) is the same: D is wrong, and so is A.
    2. The middle term $x_1y_0 + x_0y_1$ is found as $(x_1 + x_0)(y_1 + y_0) - x_1y_1 - x_0y_0$, so only three products are needed: **B**.
    3. Karatsuba actually does *more* additions (C is wrong); additions are linear, so they do not affect the exponent, which is $\log_2 3$ instead of $\log_2 4$.
:::

## Exercises

:::exercise [easy] A master-theorem calculator
Write `master(a, b, d)` that solves $T(n) = aT(n/b) + \Theta(n^d)$ and returns a pair `(e, k)`
meaning $T(n) = \Theta(n^e \log^k n)$, where `k` is 0 or 1 and `e` is a float.

```python starter
import math

def master(a, b, d):
    # your code here
    pass
```

```python tests
import math
def close(p, q):
    return abs(p[0] - q[0]) < 1e-9 and p[1] == q[1]
assert close(master(2, 2, 1), (1, 1)), "merge sort is n log n"
assert close(master(1, 2, 0), (0, 1)), "binary search is log n"
assert close(master(3, 2, 1), (math.log2(3), 0)), "Karatsuba is n^log2(3)"
assert close(master(2, 2, 2), (2, 0)), "the root dominates: n^2"
assert close(master(7, 2, 2), (math.log2(7), 0)), "Strassen"
assert close(master(9, 3, 2), (2, 1))
```

:::hint
Compare `a` with `b ** d`. Floating-point powers can be slightly off, so for the tie test use
`math.isclose(a, b ** d)` rather than `==`.
:::

:::solution
```python
import math

def master(a, b, d):
    if math.isclose(a, b ** d):
        return (d, 1)                    # all levels equal: n^d log n
    if a < b ** d:
        return (d, 0)                    # root dominates: n^d
    return (math.log(a, b), 0)           # leaves dominate: n^(log_b a)
```
The three branches are the three cases. The tie test uses `isclose` because, for example,
`b ** d` with `d = 0.5` is a float. Note that case 2 returns the exponent $d$, which equals
$\log_b a$ there anyway.
:::
:::

:::exercise [easy] Sum by halves
Write `dc_sum(a, lo, hi)` that returns the sum of `a[lo:hi]` by divide and conquer: split the range
in half, sum each half recursively, and add. An empty range has sum 0. Do not slice the list.

```python starter
def dc_sum(a, lo, hi):
    # your code here
    pass
```

```python tests
assert dc_sum([], 0, 0) == 0, "empty range"
assert dc_sum([5], 0, 1) == 5
assert dc_sum([1, 2, 3, 4, 5], 0, 5) == 15
assert dc_sum([1, 2, 3, 4, 5], 1, 4) == 9, "only a[1:4]"
data = list(range(1000))
assert dc_sum(data, 0, 1000) == sum(data)
```

:::solution
```python
def dc_sum(a, lo, hi):
    if hi - lo == 0:
        return 0
    if hi - lo == 1:
        return a[lo]
    mid = (lo + hi) // 2
    return dc_sum(a, lo, mid) + dc_sum(a, mid, hi)
```
Both base cases are needed: length 0 for an empty input and length 1 to stop splitting (a range of
length 1 would otherwise split into lengths 0 and 1 for ever). The recurrence is
$T(n) = 2T(n/2) + 1$, case 3 with $\log_2 2 = 1 > 0$: $\Theta(n)$, the same as a loop. The recursion
depth is only $\log_2 n$, so even large lists are safe.
:::
:::

:::exercise [medium] Fast modular powers
Computing $x^n$ by multiplying $n$ times is hopeless for $n = 10^{18}$. Write `power_mod(x, n, m)`
that returns $x^n \bmod m$ using **exponentiation by squaring**: $x^n = (x^{n/2})^2$ for even $n$
and $x \cdot x^{n-1}$ for odd $n$. Do not use Python's three-argument `pow` or `**` with a big
exponent. Then state its recurrence.

```python starter
def power_mod(x, n, m):
    # your code here
    pass
```

```python tests
assert power_mod(2, 10, 1000) == 24, "1024 mod 1000"
assert power_mod(3, 0, 7) == 1, "x^0 = 1"
assert power_mod(7, 1, 100) == 7
for x, n, m in [(5, 117, 19), (123456789, 10**18, 10**9 + 7), (2, 10**18 + 1, 97)]:
    assert power_mod(x, n, m) == pow(x, n, m), f"wrong for {x}^{n} mod {m}"
```

:::hint
Recurse on `n // 2`, square the result, and multiply by one extra `x` when `n` is odd. Take
`% m` after every multiplication so the numbers stay small.
:::

:::solution
```python
def power_mod(x, n, m):
    if n == 0:
        return 1 % m
    half = power_mod(x, n // 2, m)
    result = half * half % m
    if n % 2 == 1:
        result = result * (x % m) % m
    return result
```
Each call halves $n$ and does at most two multiplications, so $T(n) = T(n/2) + \Theta(1)$, case 2
with $a = 1$, $b = 2$, $d = 0$: $\Theta(\log n)$. For $n = 10^{18}$ that is about 60 calls instead of
$10^{18}$ multiplications. This is decrease and conquer: one subproblem, used twice. Calling
`power_mod(x, n // 2, m)` twice instead of squaring would give $T(n) = 2T(n/2) + 1 = \Theta(n)$ and
throw the gain away. This algorithm is the workhorse of RSA cryptography (math-220 lesson 7).
:::
:::

:::exercise [medium] Maximum subarray with positions
Extend the maximum-subarray algorithm so that `best_run(a)` returns a triple `(total, i, j)`:
the largest sum and a half-open range `a[i:j]` that achieves it. Use divide and conquer.

```python starter
def best_run(a):
    # your code here
    pass
```

```python tests
import random
t, i, j = best_run([3, -4, 5, -1, 2, -6, 4])
assert t == 6 and sum([3, -4, 5, -1, 2, -6, 4][i:j]) == 6 and j > i
t, i, j = best_run([-3, -1, -2])
assert t == -1 and (i, j) == (1, 2), "all negative: the best run is the largest single element"
random.seed(5)
for _ in range(200):
    a = [random.randint(-9, 9) for _ in range(random.randint(1, 10))]
    t, i, j = best_run(a)
    best = max(sum(a[p:q]) for p in range(len(a)) for q in range(p + 1, len(a) + 1))
    assert t == best and 0 <= i < j <= len(a) and sum(a[i:j]) == t, f"wrong for {a}"
```

:::hint
Make the recursive helper return triples too. In the crossing scans, remember the index where the
best left total and the best right total occurred. Return the triple with the largest first entry:
`max(..., key=lambda r: r[0])`.
:::

:::solution
```python
def best_run(a):
    def solve(lo, hi):
        if hi - lo == 1:
            return (a[lo], lo, hi)
        mid = (lo + hi) // 2
        left = solve(lo, mid)
        right = solve(mid, hi)
        total, best_l, start = 0, float("-inf"), mid
        for i in range(mid - 1, lo - 1, -1):
            total += a[i]
            if total > best_l:
                best_l, start = total, i
        total, best_r, end = 0, float("-inf"), mid
        for j in range(mid, hi):
            total += a[j]
            if total > best_r:
                best_r, end = total, j + 1
        cross = (best_l + best_r, start, end)
        return max(left, right, cross, key=lambda r: r[0])
    return solve(0, len(a))
```
The structure is unchanged; each case now carries its range with it. The crossing run is
`a[start:end]`, made of the best run ending at `mid - 1` and the best run starting at `mid`. The
running time is still $\Theta(n \log n)$.
:::
:::

:::exercise [hard] Karatsuba without counting
Write `kmul(x, y)` that multiplies two non-negative integers with Karatsuba's method, splitting in
**binary** rather than decimal: use `n = max(x.bit_length(), y.bit_length())`, `m = n // 2`,
`x1, x0 = x >> m, x & ((1 << m) - 1)`. Use Python's `*` only in the base case, when one factor is
below $2^{32}$.

```python starter
def kmul(x, y):
    # your code here
    pass
```

```python tests
import random
random.seed(7)
assert kmul(0, 12345) == 0
assert kmul(1234, 5678) == 7006652
for bits in [10, 40, 100, 500, 3000]:
    for _ in range(5):
        x, y = random.getrandbits(bits), random.getrandbits(bits)
        assert kmul(x, y) == x * y, f"wrong product for {bits}-bit numbers"
```

:::hint
Shifting left by `m` bits multiplies by $2^m$, so the combine step is
`(p << (2 * m)) + ((s - p - q) << m) + q`. The base case keeps the recursion from going all the way
down to single bits, which would be slow in Python.
:::

:::solution
```python
def kmul(x, y):
    if x < (1 << 32) or y < (1 << 32):
        return x * y
    n = max(x.bit_length(), y.bit_length())
    m = n // 2
    mask = (1 << m) - 1
    x1, x0 = x >> m, x & mask
    y1, y0 = y >> m, y & mask
    p = kmul(x1, y1)
    q = kmul(x0, y0)
    s = kmul(x1 + x0, y1 + y0)
    return (p << (2 * m)) + ((s - p - q) << m) + q
```
Splitting at a bit position instead of a decimal digit makes divide and combine pure shifts and
masks, which is how real implementations work (they split arrays of machine words). Stopping the
recursion at a sensible size and using the simple method below it is standard practice: the
asymptotically faster method has larger constant factors, so it only wins on big inputs. Python's
own integers do exactly this, with a cut-off of a few thousand bits.
:::
:::

:::exercise [hard] Majority by divide and conquer
A **majority element** of a list occurs in more than half of its positions. Write `majority(a)` that
returns the majority element, or `None` if there is none, using divide and conquer in
$O(n \log n)$ time, and comparing elements only with `==` (they might not be orderable or hashable).

```python starter
def majority(a):
    # your code here
    pass
```

```python tests
assert majority([3, 1, 3, 3, 2]) == 3
assert majority([1, 2, 1, 2]) is None, "exactly half is not a majority"
assert majority([]) is None
assert majority([[1], [2], [1]]) == [1], "unhashable elements are allowed"
import random
random.seed(3)
for _ in range(300):
    a = [random.randint(0, 2) for _ in range(random.randint(0, 9))]
    want = next((v for v in set(a) if a.count(v) > len(a) / 2), None)
    assert majority(a) == want, f"wrong for {a}"
```

:::hint
Key fact: if $v$ is a majority of the whole list, it is a majority of at least one of the two
halves (otherwise it fills at most half of each half). So recursively find the majority candidate of
each half, then count each candidate in the whole range with a linear scan.
:::

:::solution
```python
def majority(a):
    def count(v, lo, hi):
        return sum(1 for i in range(lo, hi) if a[i] == v)

    def solve(lo, hi):
        if hi - lo == 0:
            return None
        if hi - lo == 1:
            return a[lo]
        mid = (lo + hi) // 2
        for cand in (solve(lo, mid), solve(mid, hi)):
            if cand is not None and count(cand, lo, hi) > (hi - lo) / 2:
                return cand
        return None

    return solve(0, len(a))
```
**Why it is correct.** Suppose $v$ occurs more than $(hi - lo)/2$ times in the range. If it were
not a majority of either half, it would occur at most half of each half's length, so at most half
the range in total, a contradiction. So $v$ is returned by at least one recursive call, and the
counting check confirms it. Conversely, anything returned has been counted and really is a majority.
**Running time.** Two half-size calls plus two linear counts: $T(n) = 2T(n/2) + \Theta(n)$, so
$\Theta(n \log n)$. (The **Boyer–Moore voting algorithm** solves it in $\Theta(n)$ time and $O(1)$
space, a nice puzzle to look up after this one.)
:::
:::

:::exercise [hard] When the master theorem is silent
For each recurrence, find the $\Theta$ answer with a recursion tree or by unrolling, and explain why
the polynomial master theorem does not apply directly:
(a) $T(n) = 2T(n/2) + n \log_2 n$; (b) $T(n) = T(\sqrt n) + 1$; (c) $T(n) = T(n/2) + T(n/4) + n$.
Check (c) numerically.

```python starter
# Check (c): compute T(n) = T(n/2) + T(n/4) + n for n = 2^k, with T(1) = 1, and divide by n.

```

:::hint
(a) Level $j$ does $n \log_2(n/2^j)$ work. (b) Substitute $n = 2^m$ and $S(m) = T(2^m)$.
(c) Add up the sizes on each level of the tree: $n$, then $\frac{3}{4}n$, then ...
:::

:::solution
(a) $f(n) = n \log n$ is not of the form $n^d$. Level $j$ has $2^j$ calls of size $n/2^j$, total
$n \log_2(n/2^j) = n(\log_2 n - j)$. Summing over $j = 0, \dots, \log_2 n$ gives
$n(\log_2 n + (\log_2 n - 1) + \dots + 0) = \Theta(n \log^2 n)$. (This is case 2 of the general
theorem with $k = 1$.)

(b) The size is reduced by a square root, not a constant factor. With $n = 2^m$, $S(m) = T(2^m)$
satisfies $S(m) = S(m/2) + 1$, so $S(m) = \Theta(\log m)$ and $T(n) = \Theta(\log \log n)$.

(c) The two subproblems have different sizes. The level sums are $n$, $(\frac12 + \frac14)n =
\frac34 n$, $(\frac34)^2 n$, ..., a geometric series with ratio $\frac34 < 1$, so the total is at
most $4n$: $\Theta(n)$.

```python
def T(n):
    if n <= 1:
        return 1
    return T(n // 2) + T(n // 4) + n

for k in [8, 12, 16, 20]:
    n = 2 ** k
    print(n, T(n) / n)
```
The ratio settles just under 4, confirming $\Theta(n)$ with constant about 4.
:::
:::

:::summary
- **Divide and conquer**: divide into smaller subproblems of the same kind, conquer them recursively (with a base case), combine their answers. Prove it correct by strong induction on the size.
- Its running time satisfies a **recurrence** $T(n) = aT(n/b) + f(n)$. A **recursion tree** turns it into a sum over levels; with $f(n) = n^d$, level $j$ does $n^d (a/b^d)^j$ work.
- **Master theorem**: compare $a$ with $b^d$ (equivalently $d$ with $\log_b a$). Root dominates: $\Theta(n^d)$; tie: $\Theta(n^d \log n)$; leaves dominate: $\Theta(n^{\log_b a})$.
- It does not cover subtractive recurrences like $T(n-1) + n$, unequal splits or non-polynomial gaps; use recursion trees, substitution, or Akra–Bazzi.
- Reducing the **number** of subproblems lowers the exponent: Karatsuba (3 products, $n^{1.585}$) and Strassen (7 products, $n^{2.807}$).
- The design work is usually in the **combine** step, as in the crossing case of maximum subarray ($\Theta(n \log n)$). Pass indices, not slices, so hidden copying does not change the recurrence.
:::
