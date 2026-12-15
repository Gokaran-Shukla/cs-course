---
title: "Inclusion-exclusion and the pigeonhole principle"
minutes: 90
objectives:
  - "Count unions of overlapping sets with the inclusion-exclusion formula, for two, three and $n$ sets"
  - "Apply inclusion-exclusion to derangements, surjections and numbers with no small prime factor"
  - "State and use the simple and generalised pigeonhole principles"
  - "Write existence proofs with the pigeonhole principle and turn them into algorithms"
---

Twelve friends put their names in a hat for Secret Santa, and each draws one name. Somebody draws
their own name and the draw has to be redone. How likely is that? You might guess that with more
people a clash becomes either very likely or very rare. In fact the chance that nobody draws their
own name settles, astonishingly quickly, at about $36.8\%$, which is $1/e$, whatever the size of
the group. The tool that proves this is **inclusion-exclusion**, the sum rule repaired for sets
that overlap. Its companion in this lesson, the **pigeonhole principle**, looks almost too simple to
be useful: if you put more pigeons than holes, some hole gets two. Yet it proves that no compression
program can shrink every file, that every hash function has collisions, and a surprising number of
facts that sound hard. Both tools are about one thing: counting carefully when objects can be
counted twice, or must share.

## Two and three sets

Lesson 1's sum rule $|A \cup B| = |A| + |B|$ needs $A$ and $B$ to be disjoint. If they overlap,
$|A| + |B|$ counts every element of $A \cap B$ twice, once in each set. Subtract it once:

$$|A \cup B| = |A| + |B| - |A \cap B|.$$

For example, of 40 students, 25 take Python, 18 take Java and 10 take both. Then
$25 + 18 - 10 = 33$ take at least one, and by the complement rule $40 - 33 = 7$ take neither.

For three sets, adding the three sizes counts an element in exactly two sets twice and an element in
all three sets three times. Subtracting the three pairwise intersections fixes the first kind, but
now an element in all three sets has been added 3 times and subtracted 3 times: it is not counted
at all. So add the triple intersection back:

$$|A \cup B \cup C| = |A| + |B| + |C| - |A \cap B| - |A \cap C| - |B \cap C| + |A \cap B \cap C|.$$

| An element that lies in | is counted in the sum of the three sizes | minus pairs | plus triple | total |
|---|---|---|---|---|
| exactly one set | 1 | 0 | 0 | 1 |
| exactly two sets | 2 | 1 | 0 | 1 |
| all three sets | 3 | 3 | 1 | 1 |

Every element of the union is counted exactly once, which is what the formula claims.

:::example Numbers with no factor 2, 3 or 5
**Problem.** How many integers from 1 to 1000 are divisible by none of 2, 3 and 5?

**Plan.** Let $A_d$ be the multiples of $d$ in $\{1, \dots, 1000\}$; there are $\lfloor 1000/d \rfloor$ of
them (the **floor** $\lfloor x \rfloor$ is the largest integer $\le x$). A number is in
$A_2 \cap A_3$ exactly when it is divisible by both 2 and 3, i.e. by 6. Count the union of $A_2$,
$A_3$, $A_5$ by inclusion-exclusion, then take the complement.

**Solution.**

1. Singles: $|A_2| = 500$, $|A_3| = 333$, $|A_5| = 200$. Sum $1033$.
2. Pairs: $|A_6| = 166$, $|A_{10}| = 100$, $|A_{15}| = 66$. Sum $332$.
3. Triple: $|A_{30}| = 33$.
4. $|A_2 \cup A_3 \cup A_5| = 1033 - 332 + 33 = 734$.
5. Divisible by none: $1000 - 734 = 266$.

```python run
N = 1000
union = (N // 2 + N // 3 + N // 5) - (N // 6 + N // 10 + N // 15) + N // 30
print("inclusion-exclusion:", N - union)
print("brute force:        ", sum(1 for x in range(1, N + 1) if x % 2 and x % 3 and x % 5))
```

**Check.** Brute force agrees. A sanity check without a computer: about $\frac12 \cdot \frac23 \cdot \frac45 = \frac{4}{15}$
of all numbers avoid 2, 3 and 5, and $\frac{4}{15} \cdot 1000 \approx 267$. The intersection of
"multiples of 2" and "multiples of 3" is "multiples of 6" because 2 and 3 share no factor; for 4 and 6
it would be multiples of 12, their **least common multiple**, not 24.
:::

## The general formula

:::theorem The principle of inclusion-exclusion
For finite sets $A_1, \dots, A_n$,

$$\Big|\bigcup_{i=1}^{n} A_i\Big| = \sum_{\emptyset \ne I \subseteq \{1,\dots,n\}} (-1)^{|I|+1} \Big|\bigcap_{i \in I} A_i\Big|.$$

That is: add the sizes of the sets, subtract the sizes of all pairwise intersections, add those of
all triple intersections, and so on, alternating.
:::

:::proof
Take any element $x$ of the union, and say it belongs to exactly $m \ge 1$ of the sets. It is counted
once in the term for $I$ exactly when $I$ is a non-empty subset of those $m$ sets. There are
$\binom{m}{j}$ such $I$ of size $j$, contributing $(-1)^{j+1}$ each, so $x$ is counted

$$\sum_{j=1}^{m} (-1)^{j+1}\binom{m}{j} = 1 - \sum_{j=0}^{m}(-1)^{j}\binom{m}{j} = 1 - (1 - 1)^m = 1 - 0 = 1$$

times, using the binomial theorem (lesson 2) with $x = -1$, $y = 1$. Elements outside the union are
counted 0 times. So the right side counts each element of the union exactly once. $\blacksquare$
:::

In practice you usually want the complement: the number of elements of a universe $U$ in **none**
of the sets,

$$\Big|U \setminus \bigcup_i A_i\Big| = \sum_{I \subseteq \{1,\dots,n\}} (-1)^{|I|} \Big|\bigcap_{i \in I} A_i\Big|,$$

where the term for $I = \emptyset$ is $|U|$. The formula has $2^n$ terms, so it is useful when the
intersections are easy to count and there are few sets, or when, by symmetry, all intersections of
the same size have the same size, so the sum collapses to $n + 1$ terms.

The code below turns the formula into a general tool for "divisible by at least one of these":

```python run
from itertools import combinations
from math import lcm

def count_divisible_by_any(N, divisors):
    """How many of 1..N are divisible by at least one d in divisors (inclusion-exclusion)."""
    total = 0
    for size in range(1, len(divisors) + 1):
        for group in combinations(divisors, size):
            total += (-1) ** (size + 1) * (N // lcm(*group))
    return total

print(count_divisible_by_any(1000, [2, 3, 5]))
print(count_divisible_by_any(1000, [4, 6, 10]), "vs brute force",
      sum(1 for x in range(1, 1001) if x % 4 == 0 or x % 6 == 0 or x % 10 == 0))
```

## Derangements and surjections

Two famous counts come from the "none of the sets" form when all intersections of the same size
are equal.

**Derangements.** A **derangement** of $\{1, \dots, n\}$ is a permutation with no **fixed point**: no
element stays in its own place. (In Secret Santa, nobody draws their own name.) Let $A_i$ be the
permutations that fix $i$. A permutation fixing a given set of $j$ elements is a free permutation of
the other $n - j$, so every $j$-fold intersection has $(n-j)!$ elements, and there are $\binom{n}{j}$ of
them. The number of derangements is therefore

$$D_n = \sum_{j=0}^{n} (-1)^j \binom{n}{j}(n-j)! = n! \sum_{j=0}^{n} \frac{(-1)^j}{j!}.$$

:::example Secret Santa
**Problem.** For 12 people, what is the probability that a random draw is a derangement? How does
it change with the group size?

**Plan.** Every one of the $n!$ draws is equally likely, so the probability is $D_n / n!$, which by the
formula is $\sum_{j=0}^{n} (-1)^j / j!$. Compare with the series $e^{-1} = \sum_{j=0}^{\infty} (-1)^j/j!$.

**Solution.**

1. $D_n / n! = 1 - 1 + \frac{1}{2!} - \frac{1}{3!} + \dots + \frac{(-1)^n}{n!}$: the first $n + 1$
   terms of the series for $e^{-1}$.
2. The series alternates with rapidly shrinking terms, so the partial sum differs from $1/e$ by
   less than the first omitted term, $\frac{1}{(n+1)!}$. For $n = 12$ that is about $1.6 \times 10^{-10}$.
3. So for 12 people the probability is $0.3678794\ldots \approx 1/e$, and from about $n = 5$ on it
   barely changes.

```python run
from itertools import permutations
from math import factorial, comb, e

def derangements(n):
    return sum((-1)**j * comb(n, j) * factorial(n - j) for j in range(n + 1))

for n in range(1, 8):
    brute = sum(1 for p in permutations(range(n)) if all(p[i] != i for i in range(n)))
    print(f"n = {n}: D_n = {derangements(n):5}  brute force {brute:5}  fraction {derangements(n) / factorial(n):.6f}")
print("D_12 / 12! =", derangements(12) / factorial(12), "  1/e =", 1 / e)
```

**Check.** The brute-force counts match for $n \le 7$. Small cases by hand: $D_1 = 0$ (one person must
draw themselves), $D_2 = 1$ (swap), $D_3 = 2$ (the two 3-cycles). And the fraction is indeed
$1/e \approx 0.3679$: a Secret Santa draw succeeds first time a little over a third of the time, so a
group should expect about $e \approx 2.7$ attempts.
:::

**Surjections.** How many functions from an $m$-set onto an $n$-set (every output used at least once)?
Let $A_i$ be the functions that never use output $i$. Functions avoiding a given set of $j$ outputs
map into the other $n - j$: there are $(n-j)^m$. So the number of **surjections** is

$$\sum_{j=0}^{n} (-1)^j \binom{n}{j}(n-j)^m.$$

For $m = 4$, $n = 2$: $16 - 2 + 0 = 14$ (all $2^4$ functions except the two constant ones). This
counts, for example, the ways to assign $m$ distinct jobs to $n$ machines so that no machine is idle.

**Euler's totient.** The same argument as the 2-3-5 example shows that the number of integers in
$\{1, \dots, n\}$ sharing no prime factor with $n$, written $\varphi(n)$, is

$$\varphi(n) = n\Big(1 - \frac{1}{p_1}\Big)\Big(1 - \frac{1}{p_2}\Big)\cdots\Big(1 - \frac{1}{p_r}\Big)$$

where $p_1, \dots, p_r$ are the distinct primes dividing $n$. Lesson 7 and the RSA project depend on
this function.

## The pigeonhole principle

:::theorem The pigeonhole principle
If $N$ objects are placed in $k$ boxes and $N > k$, then some box contains at least two objects.
More generally (the **generalised pigeonhole principle**), some box contains at least
$\lceil N / k \rceil$ objects.
:::

Here $\lceil x \rceil$, the **ceiling** of $x$, is the smallest integer $\ge x$.

:::proof
Suppose every box contained at most $\lceil N/k \rceil - 1$ objects. Since
$\lceil N/k \rceil < N/k + 1$, that is fewer than $N/k$ objects per box, so the $k$ boxes would hold
fewer than $k \cdot N/k = N$ objects in total. Contradiction. $\blacksquare$
:::

In the language of math-120 lesson 3: if $|A| > |B|$, no function $A \to B$ is injective. The
principle tells you that two objects share a box, but not which two. That makes it a
**non-constructive** existence argument, although, as you will see, the proof often hints at an
algorithm.

Some quick consequences:

* Among any 367 people, two share a birthday (366 possible birthdays).
* Draw cards from a 52-card pack: after 5 cards, two have the same suit (4 suits); to be sure of
  3 of one suit you need $2 \cdot 4 + 1 = 9$ cards.
* **Hash collisions are unavoidable.** SHA-256 maps every file to a 256-bit value. There are far more
  than $2^{256}$ possible files, so infinitely many files share each hash value. Security relies on
  collisions being *hard to find*, never on their not existing.
* **No compressor shrinks every file.** There are $2^n$ files of exactly $n$ bits but only
  $2^0 + 2^1 + \dots + 2^{n-1} = 2^n - 1$ shorter ones (lesson 6 of math-120 summed this series).
  A lossless compressor must be injective (else two files decompress to the same thing), so it
  cannot map all $2^n$ files of length $n$ to shorter files. Any compressor that shrinks some files
  must enlarge others.

## Pigeonhole in proofs

The art is choosing the pigeons and the holes. Here are two classic examples, and then one that
becomes an algorithm.

**Two people with the same number of friends.** In any group of $n \ge 2$ people (friendship being
mutual), two people have the same number of friends within the group. *Proof.* Each person has
between $0$ and $n - 1$ friends: $n$ possible values for $n$ people, which is not enough pigeons.
But the values $0$ and $n - 1$ cannot both occur: someone with $n - 1$ friends is friends with
everyone, so nobody has 0. Hence at most $n - 1$ values are used by $n$ people, and two people share
a value. $\blacksquare$ (Lesson 6 restates this as a fact about graphs.)

**Two points close together.** Place 5 points in a $2 \times 2$ square. Then two of them are at
distance at most $\sqrt{2}$. *Proof.* Cut the square into four $1 \times 1$ squares (the holes). Two of
the 5 points lie in the same small square, and two points in a unit square are at most its diagonal,
$\sqrt{2}$, apart. $\blacksquare$

:::example A block that sums to a multiple of $n$
**Problem.** Prove that any list of $n$ integers $a_1, \dots, a_n$ has a non-empty block of
consecutive entries $a_{i+1} + \dots + a_j$ whose sum is divisible by $n$. Then write a program that
finds such a block in $O(n)$ time.

**Plan.** Use **prefix sums** $s_0 = 0$, $s_j = a_1 + \dots + a_j$. A block sum is a difference
$s_j - s_i$, and it is divisible by $n$ exactly when $s_i$ and $s_j$ leave the same remainder on
division by $n$. So the pigeons are the $n + 1$ prefix sums and the holes are the $n$ remainders.

**Solution.**

1. There are $n + 1$ prefix sums $s_0, \dots, s_n$ and only $n$ possible remainders $0, \dots, n-1$
   modulo $n$.
2. By the pigeonhole principle, two prefix sums $s_i$ and $s_j$ with $i < j$ have the same remainder.
3. Then $n$ divides $s_j - s_i = a_{i+1} + \dots + a_j$, a non-empty block. $\blacksquare$
4. The algorithm: walk through the list, keeping a dictionary from remainder to the first index
   where it appeared. The first repeated remainder gives the block.

```python run
def zero_sum_block(nums):
    """Return (i, j) with i < j such that sum(nums[i:j]) is divisible by len(nums)."""
    n = len(nums)
    first_seen = {0: 0}          # remainder of s_0 = 0 occurs at index 0
    s = 0
    for j, a in enumerate(nums, start=1):
        s += a
        r = s % n
        if r in first_seen:
            return first_seen[r], j
        first_seen[r] = j
    raise AssertionError("impossible, by the pigeonhole principle")

nums = [3, 8, 14, 1, 9, 22, 5]
i, j = zero_sum_block(nums)
print("block", nums[i:j], "sums to", sum(nums[i:j]), "which is divisible by", len(nums))
```

**Check.** The `raise` line can never run: the proof guarantees a repeat within $n + 1$ prefix sums.
Each step does constant work, so the program is $O(n)$. This is a pattern worth remembering:
a pigeonhole proof tells you *which collision to look for*, and a dictionary finds it.
:::

:::warning Common mistakes
1. **Forgetting to add back.** With three sets, after subtracting the pairwise intersections, the
   triple intersection has been removed entirely and must be added back. Check signs: odd-sized
   intersections are added, even-sized ones subtracted.
2. **Wrong intersections.** "Divisible by 4 and by 6" means divisible by $\operatorname{lcm}(4, 6) = 12$, not
   by 24. Intersections are where the real work of inclusion-exclusion lies.
3. **Using inclusion-exclusion for "at least one" when the complement is simpler**, or the other way
   round. Write down the universe, the "bad" sets $A_i$, and whether you want their union or the
   elements in none of them.
4. **Off-by-one pigeons.** The principle needs strictly more objects than boxes. 366 people can all
   have different birthdays; 367 cannot. To force $r$ objects in one of $k$ boxes you need
   $k(r-1) + 1$ objects.
5. **Claiming to know which box.** The principle proves that *some* box is crowded, not which. A
   proof that says "so box 1 has two objects" is wrong.
6. **Choosing the holes badly.** If an argument does not work, the holes are usually wrong: try
   remainders, prefix sums, small regions, or "values that cannot occur together", as in the friends
   proof.
:::

:::quiz Quick check
- q: |
    In a class of 30, 18 play football, 12 play chess and 5 do both. How many do neither?
  options: ["0", "5", "10", "25"]
  answer: B
  solution: |
    1. At least one: $|F \cup C| = 18 + 12 - 5 = 25$.
    2. Neither: $30 - 25 = 5$: **B**.
    3. A forgets to subtract the overlap ($18 + 12 = 30$). C subtracts the overlap twice. D is the number who do at least one.
- q: |
    How many integers from 1 to 100 are divisible by 4 or by 6?
  options: ["33", "41", "37", "29"]
  answer: A
  solution: |
    1. Multiples of 4: $\lfloor 100/4 \rfloor = 25$. Multiples of 6: $\lfloor 100/6 \rfloor = 16$.
    2. Both means multiples of $\operatorname{lcm}(4, 6) = 12$: $\lfloor 100/12 \rfloor = 8$.
    3. $25 + 16 - 8 = 33$: **A**.
    4. B adds without subtracting. C uses 24 as the intersection ($\lfloor 100/24 \rfloor = 4$, giving 37). D subtracts the overlap twice.
- q: |
    What is the minimum number of people needed to be sure that at least 3 of them were born in the same month?
  options: ["13", "24", "25", "36"]
  answer: C
  solution: |
    1. Boxes: 12 months. We need some box to hold at least 3.
    2. With 24 people, every month could hold exactly 2, so 24 is not enough.
    3. With 25, $\lceil 25/12 \rceil = 3$: **C**.
    4. A guarantees only 2 in a month. D is more than needed.
- q: |
    Which statements are correct consequences of the pigeonhole principle? Select all that apply.
  type: multi
  options:
    - 'Every hash function from all files to 256-bit values has collisions.'
    - 'No lossless compression scheme makes every file shorter.'
    - 'Among any 5 integers, two leave the same remainder on division by 4.'
    - 'Among any 5 integers, two are equal.'
  answer: [A, B, C]
  solution: |
    1. A: there are more files than the $2^{256}$ hash values, so two files share a value.
    2. B: there are fewer shorter files than files of a given length, so an injective map into shorter files is impossible.
    3. C: 5 integers (pigeons), 4 remainders (holes): two share a remainder.
    4. D: false, e.g. 1, 2, 3, 4, 5. There are infinitely many possible values, so there is no finite set of holes to overfill.
    5. So **A, B and C**.
- q: |
    How many derangements of $\{1, 2, 3, 4\}$ are there?
  options: ["6", "8", "9", "24"]
  answer: C
  solution: |
    1. $D_4 = 4!\left(1 - 1 + \frac{1}{2} - \frac{1}{6} + \frac{1}{24}\right) = 24 - 24 + 12 - 4 + 1 = 9$: **C**.
    2. Check by structure: the derangements are the 3 products of two swaps, such as $(1\,2)(3\,4)$, and the 6 four-cycles: $3 + 6 = 9$.
    3. D counts all permutations; A and B are plausible miscounts that forget one of the two kinds.
:::

## Exercises

:::exercise [easy] Fizz or buzz
Write `count_3_or_5(N)`, the number of integers from 1 to $N$ divisible by 3 or by 5, using
inclusion-exclusion (no loop over the numbers).

```python starter
def count_3_or_5(N):
    pass
```

```python tests
for N in [0, 1, 3, 5, 14, 15, 16, 100, 999]:
    assert count_3_or_5(N) == sum(1 for x in range(1, N + 1) if x % 3 == 0 or x % 5 == 0), f"N = {N}"
assert count_3_or_5(10**12) == 10**12 // 3 + 10**12 // 5 - 10**12 // 15
```

:::solution
```python
def count_3_or_5(N):
    return N // 3 + N // 5 - N // 15
```
Multiples of 3: $\lfloor N/3 \rfloor$; of 5: $\lfloor N/5 \rfloor$; of both: multiples of 15. Two-set
inclusion-exclusion subtracts the overlap once. It takes constant time, so even $N = 10^{12}$ is instant,
where a loop would take hours.
:::
:::

:::exercise [easy] Drawing cards
A standard pack has 52 cards, 13 in each of 4 suits. Explain, using the pigeonhole principle and a
worst case, the smallest number of cards you must draw to be sure of having (i) two cards of the same
suit, (ii) four cards of the same suit, (iii) at least two hearts.

:::solution
1. **Two of a suit: 5 cards.** With 4 cards you might have one of each suit, so 4 is not enough. With
   5 cards in 4 suits, $\lceil 5/4 \rceil = 2$.
2. **Four of a suit: 13 cards.** With 12 you might have exactly 3 of each suit. With 13,
   $\lceil 13/4 \rceil = 4$. In general $k(r-1) + 1 = 4 \cdot 3 + 1$.
3. **Two hearts: 41 cards.** This is not a pigeonhole question about *some* box but about a specific
   one, so think of the worst case: you could draw all 39 non-hearts and one heart (40 cards) and still
   have only one heart. The 41st card must be a heart.

Part (iii) shows why the pigeonhole principle never tells you *which* box is full: guaranteeing a
particular box needs a different, worst-case argument.
:::
:::

:::exercise [medium] Divisible by any
Write `count_divisible_by_any(N, divisors)`: how many of $1, \dots, N$ are divisible by at least one
number in the list `divisors`. The divisors need not be prime or coprime. Use inclusion-exclusion.

```python starter
from itertools import combinations
from math import lcm

def count_divisible_by_any(N, divisors):
    pass
```

```python tests
def brute(N, ds):
    return sum(1 for x in range(1, N + 1) if any(x % d == 0 for d in ds))
for N in [0, 1, 50, 1000]:
    for ds in [[], [2], [2, 3, 5], [4, 6, 10], [6, 4], [2, 4], [7, 11, 13, 17]]:
        assert count_divisible_by_any(N, ds) == brute(N, ds), (N, ds)
assert count_divisible_by_any(3 * 10**14, [2, 3, 5]) == 3 * 10**14 - 3 * 10**14 // 30 * 8
```

:::hint
For every non-empty group of divisors, the numbers divisible by all of them are the multiples of their
least common multiple, `lcm(*group)`. Add or subtract $\lfloor N / \text{lcm} \rfloor$ according to the
size of the group.
:::

:::solution
```python
from itertools import combinations
from math import lcm

def count_divisible_by_any(N, divisors):
    total = 0
    for size in range(1, len(divisors) + 1):
        sign = 1 if size % 2 == 1 else -1
        for group in combinations(divisors, size):
            total += sign * (N // lcm(*group))
    return total
```
$A_d$ is the set of multiples of $d$; $\bigcap_{d \in I} A_d$ is the set of multiples of
$\operatorname{lcm}(I)$, which has $\lfloor N/\operatorname{lcm}(I) \rfloor$ elements. Inclusion-exclusion then
adds odd-sized groups and subtracts even-sized ones. The last test uses the fact that the pattern of
divisibility by 2, 3 and 5 repeats every 30 numbers, with 8 numbers per block divisible by none
(1, 7, 11, 13, 17, 19, 23, 29). That is $\varphi(30) = 30 \cdot \frac12 \cdot \frac23 \cdot \frac45 = 8$.
:::
:::

:::exercise [medium] Derangements by recurrence
Derangements satisfy $D_0 = 1$, $D_1 = 0$ and $D_n = (n-1)(D_{n-1} + D_{n-2})$ for $n \ge 2$. Write
`derangements(n)` using this recurrence with a loop, and explain the recurrence by counting: where can
element $n$ go, and what happens to the element it displaces?

```python starter
def derangements(n):
    pass
```

```python tests
from itertools import permutations
for n in range(0, 8):
    brute = sum(1 for p in permutations(range(n)) if all(p[i] != i for i in range(n)))
    assert derangements(n) == brute, f"n = {n}"
from math import factorial, comb
assert derangements(20) == sum((-1)**j * comb(20, j) * factorial(20 - j) for j in range(21))
```

:::hint
Element $n$ goes to some position $k \ne n$: $n - 1$ choices. Now ask where element $k$ goes. Either it
goes to position $n$ (the two swap), or it does not.
:::

:::solution
```python
def derangements(n):
    if n == 0:
        return 1
    prev2, prev1 = 1, 0          # D_0, D_1
    for m in range(2, n + 1):
        prev2, prev1 = prev1, (m - 1) * (prev1 + prev2)
    return prev1
```
**Why the recurrence holds.** In a derangement of $\{1, \dots, n\}$, element $n$ moves to some
position $k \ne n$: $n - 1$ choices, each giving the same number of completions (by symmetry). Fix $k$.

* If element $k$ moves to position $n$, then $n$ and $k$ swap, and the other $n - 2$ elements form any
  derangement of themselves: $D_{n-2}$ ways.
* If element $k$ does not move to position $n$, then treat position $n$ as $k$'s "forbidden" place.
  The elements other than $n$ must be placed in the positions other than $k$, each avoiding one forbidden
  position: exactly a derangement of $n - 1$ elements, $D_{n-1}$ ways.

So $D_n = (n-1)(D_{n-1} + D_{n-2})$. Two values are kept, so the loop runs in $O(n)$ arithmetic
operations, with no factorials. Lesson 4 is all about recurrences like this one.
:::
:::

:::exercise [medium] Onto functions
Write `surjections(m, n)`, the number of functions from an $m$-element set onto an $n$-element set.

```python starter
from math import comb

def surjections(m, n):
    pass
```

```python tests
from itertools import product
for m in range(0, 6):
    for n in range(0, 5):
        brute = sum(1 for f in product(range(n), repeat=m) if len(set(f)) == n)
        assert surjections(m, n) == brute, (m, n)
assert surjections(4, 2) == 14
assert surjections(10, 3) == 3**10 - 3 * 2**10 + 3
```

:::hint
Use the "in none of the sets" form with $A_i$ = the functions that never output $i$. All $j$-fold
intersections have the same size.
:::

:::solution
```python
from math import comb

def surjections(m, n):
    return sum((-1)**j * comb(n, j) * (n - j)**m for j in range(n + 1))
```
A function avoiding a particular set of $j$ outputs is any function into the remaining $n - j$:
$(n-j)^m$ of them, and there are $\binom{n}{j}$ ways to choose the avoided set. Inclusion-exclusion in
complement form gives the alternating sum. The edge cases come out right too: $m = 0, n = 0$ gives
$0^0 = 1$ (the empty function is onto the empty set), and $m < n$ gives 0 (by the pigeonhole principle, a
function from a smaller set cannot be onto a larger one), which is a nice identity you get for free.
:::
:::

:::exercise [hard] Find the block
Write `block(nums, n)` that, given a list of **at least $n$** integers and $n \ge 1$, returns a pair
$(i, j)$ with $i < j \le n$ such that `sum(nums[i:j])` is divisible by $n$, looking only at the first
$n$ entries. It must run in $O(n)$ time, so no double loop over $i$ and $j$.

```python starter
def block(nums, n):
    pass
```

```python tests
import random
random.seed(7)
for trial in range(300):
    n = random.randint(1, 40)
    nums = [random.randint(-1000, 1000) for _ in range(n + random.randint(0, 5))]
    i, j = block(nums, n)
    assert 0 <= i < j <= n, f"bad indices {(i, j)} for n = {n}"
    assert sum(nums[i:j]) % n == 0, f"sum of nums[{i}:{j}] is not divisible by {n}"
assert block([5], 1) == (0, 1)
```

:::solution
```python
def block(nums, n):
    first_seen = {0: 0}
    s = 0
    for j in range(1, n + 1):
        s += nums[j - 1]
        r = s % n
        if r in first_seen:
            return first_seen[r], j
        first_seen[r] = j
    raise AssertionError("unreachable: n + 1 prefix sums, n remainders")
```
This is the worked example's algorithm, restricted to the first $n$ entries. Python's `%` always
returns a remainder in $\{0, \dots, n-1\}$, even for negative sums, so negative numbers cause no trouble
(in C or Java, `%` can be negative and you would have to adjust it). The pigeonhole argument guarantees
a repeat among $s_0, \dots, s_n$, so the loop returns before the `raise`.
:::
:::

:::exercise [hard] Erdős–Szekeres
The **Erdős–Szekeres theorem** says that any sequence of $n^2 + 1$ distinct numbers contains an
increasing subsequence of length $n + 1$ or a decreasing subsequence of length $n + 1$ (a subsequence
keeps the original order but may skip entries). Write `longest_monotone(seq)` returning the pair
`(inc, dec)`: the lengths of the longest increasing and longest decreasing subsequences, using an
$O(m^2)$ dynamic programme for a sequence of length $m$. Then prove the theorem.

```python starter
def longest_monotone(seq):
    pass
```

```python tests
import random
from itertools import combinations
def brute(seq):
    best_i = best_d = 0
    for r in range(len(seq) + 1):
        for c in combinations(seq, r):
            if all(a < b for a, b in zip(c, c[1:])): best_i = max(best_i, r)
            if all(a > b for a, b in zip(c, c[1:])): best_d = max(best_d, r)
    return best_i, best_d
random.seed(3)
for _ in range(40):
    seq = random.sample(range(100), random.randint(0, 9))
    assert longest_monotone(seq) == brute(seq), seq
for n in range(1, 6):
    for _ in range(50):
        seq = random.sample(range(1000), n * n + 1)
        inc, dec = longest_monotone(seq)
        assert max(inc, dec) >= n + 1, "Erdős–Szekeres guarantees n + 1"
assert longest_monotone([3, 2, 1, 6, 5, 4, 9, 8, 7]) == (3, 3), "n^2 = 9 is not enough"
```

:::hint
For each position $k$, compute $I_k$, the length of the longest increasing subsequence **ending** at
position $k$, and $D_k$ for decreasing. $I_k = 1 + \max\{I_j : j < k, a_j < a_k\}$ (or 1 if there is no
such $j$). For the proof, show that the pairs $(I_k, D_k)$ are all different, and count how many pairs
are possible if both are at most $n$.
:::

:::solution
```python
def longest_monotone(seq):
    m = len(seq)
    I = [1] * m          # longest increasing subsequence ending at k
    D = [1] * m          # longest decreasing subsequence ending at k
    for k in range(m):
        for j in range(k):
            if seq[j] < seq[k]:
                I[k] = max(I[k], I[j] + 1)
            elif seq[j] > seq[k]:
                D[k] = max(D[k], D[j] + 1)
    return (max(I, default=0), max(D, default=0))
```
**Proof of the theorem.** Let the sequence be $a_1, \dots, a_{n^2+1}$ and label position $k$ with the pair
$(I_k, D_k)$ as in the hint.

1. *The labels are distinct.* Take $j < k$. If $a_j < a_k$, any increasing subsequence ending at $a_j$
   extends by $a_k$, so $I_k \ge I_j + 1$. If $a_j > a_k$, then likewise $D_k \ge D_j + 1$. Either way the
   pairs differ (the numbers are distinct, so one case holds).
2. *Counting.* Suppose, for contradiction, that every monotone subsequence has length at most $n$. Then
   every label lies in $\{1, \dots, n\} \times \{1, \dots, n\}$: only $n^2$ possible pairs (the holes).
3. There are $n^2 + 1$ positions (the pigeons) with distinct labels, which is impossible by the pigeonhole
   principle. So some $I_k$ or $D_k$ is at least $n + 1$. $\blacksquare$

The last test shows the bound is sharp: $3, 2, 1, 6, 5, 4, 9, 8, 7$ has $3^2 = 9$ terms and no monotone
subsequence of length 4. The proof's labels are exactly the arrays the program computes, another case of
a pigeonhole proof and an algorithm being the same idea.
:::
:::

:::exercise [hard] One divides another
Prove that if you choose any $n + 1$ numbers from $\{1, 2, \dots, 2n\}$, then one of the chosen numbers
divides another. Show also that $n$ numbers are not enough.

:::hint
Write every number as $2^a \cdot m$ with $m$ odd. How many possible values does the odd part $m$ have?
:::

:::solution
1. Every positive integer can be written uniquely as $x = 2^a m$ with $a \ge 0$ and $m$ odd (divide by 2
   until the result is odd). Call $m$ the **odd part** of $x$.
2. For $x \le 2n$ the odd part is an odd number in $\{1, 3, 5, \dots, 2n - 1\}$: there are $n$ possible
   values (the holes).
3. With $n + 1$ chosen numbers (the pigeons), two of them, say $x = 2^a m$ and $y = 2^b m$ with $x < y$,
   have the same odd part $m$.
4. Then $a < b$ and $y = 2^{b-a} x$, so $x$ divides $y$. $\blacksquare$

**$n$ is not enough:** choose $\{n + 1, n + 2, \dots, 2n\}$. If $x < y$ are both in this range, then
$y < 2n + 1 \le 2x + 1$, so $y < 2x$, meaning $y$ is not a multiple of $x$ (its next multiple after $x$
itself is $2x$). No chosen number divides another.

A quick check of both claims for small $n$:

```python
from itertools import combinations
for n in range(1, 7):
    sets = combinations(range(1, 2 * n + 1), n + 1)
    always = all(any(b % a == 0 for a, b in combinations(s, 2)) for s in sets)
    print(n, always)
```
:::
:::

:::summary
- **Inclusion-exclusion**: $|A \cup B| = |A| + |B| - |A \cap B|$; in general add single sets, subtract pairwise intersections, add triples, and so on. The proof is the binomial theorem with $x = -1$.
- The complement form counts the elements in **none** of the sets; when all $j$-fold intersections have equal size it collapses to $\sum_j (-1)^j \binom{n}{j} \cdot (\text{size})$.
- Applications: numbers avoiding given divisors (intersections are multiples of the **lcm**), **derangements** $D_n = n!\sum_j (-1)^j/j! \approx n!/e$, **surjections** $\sum_j (-1)^j\binom{n}{j}(n-j)^m$, and Euler's $\varphi(n)$.
- **Pigeonhole principle**: $N > k$ objects in $k$ boxes force a box with two; generally some box has $\ge \lceil N/k \rceil$.
- It proves existence without saying where: hash collisions exist, no compressor shrinks every file, two people have equally many friends.
- The skill is choosing pigeons and holes (remainders, prefix sums, regions, labels); the resulting proof often becomes an algorithm with a dictionary or a table.
:::
