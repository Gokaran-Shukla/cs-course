---
title: "Counting principles"
minutes: 75
objectives:
  - "Use the sum rule and the product rule to count sets built by choices, and know when each one applies"
  - "Count strings, subsets and functions, and count 'at least one' by counting the complement"
  - "Use the bijection principle and the division rule to count by matching one set with another"
  - "Check every counting answer with a brute-force Python count on small cases"
---

A website tells you that your password must be exactly 8 characters long, using lower-case
letters and digits. How many such passwords are there? If an attacker's computer can try a
billion passwords a second, how long does it need to try them all? And if the site adds
"at least one digit", does that make passwords stronger or weaker? These are counting
questions, and they matter: the security of passwords, PINs, keys and hash functions rests on
counting arguments, and so does the running time of every algorithm that searches through
possibilities. In this lesson you learn the handful of rules from which almost every counting
argument is built, and a habit that will save you again and again: check the formula by letting
the computer count small cases one by one.

## The sum rule and the product rule

Counting means finding the number of elements of a finite set, its **cardinality** $|A|$
(math-120, lesson 3). Two rules do most of the work.

:::definition The sum rule
If $A$ and $B$ are finite sets with no element in common (they are **disjoint**, $A \cap B = \emptyset$), then

$$|A \cup B| = |A| + |B|.$$

More generally, if $A_1, \dots, A_k$ are **pairwise disjoint** (no two share an element), then
$|A_1 \cup \dots \cup A_k| = |A_1| + \dots + |A_k|$.
:::

In words: if you can do a job in one of several *separate* ways, count each way and add. A
café offers 4 hot drinks and 3 cold drinks; you buy one drink, so you have $4 + 3 = 7$ choices.

:::definition The product rule
If a set is built by a sequence of $k$ choices, where the first choice can be made in $n_1$ ways,
and, **whatever was chosen before**, the second in $n_2$ ways, the third in $n_3$ ways, and so on,
then the number of outcomes is

$$n_1 \cdot n_2 \cdots n_k.$$

In set form: $|A_1 \times A_2 \times \dots \times A_k| = |A_1| \cdot |A_2| \cdots |A_k|$.
:::

In words: if a job is done in *steps*, multiply. The café also sells 5 cakes; a drink *and* a
cake can be chosen in $7 \cdot 5 = 35$ ways. The rule of thumb is "**or** means add, **and then**
means multiply", but always check the conditions: the sets must be disjoint to add, and the
number of options at each step must not depend on the earlier choices to multiply.

Why is the product rule true? Picture the choices as a **tree diagram**: the root branches into
$n_1$ first choices, each of those into $n_2$ second choices, and so on. Every outcome is one path
from the root to a leaf, and the number of leaves is $n_1 n_2 \cdots n_k$. (A proof by induction on
$k$ is a one-line exercise using the sum rule: the leaves split into $n_1$ disjoint groups of equal size.)

```text
               start
         /       |       \           first letter: 3 ways (a, b, c)
        a        b        c
       / \      / \      / \         second: digit 0 or 1, 2 ways each time
     a0  a1   b0  b1   c0  c1        3 * 2 = 6 leaves = 6 outcomes
```

Now the password question. Each of the 8 positions is a choice from 36 symbols (26 letters and
10 digits), independent of the others, so there are $36^8$ passwords.

```python run
lower, digits = 26, 10
n = (lower + digits) ** 8
print(f"{n:,} passwords of length 8 over 36 symbols")
seconds = n / 1e9                       # a billion guesses per second
print(f"about {seconds:,.0f} seconds = {seconds / 3600:.1f} hours to try them all")
print(f"with upper case too: {62**8:,} passwords, {62**8 / 1e9 / 86400:.1f} days")
```

Under an hour for the 36-symbol passwords. Adding upper-case letters multiplies the work by about
77, and each extra character multiplies it by the alphabet size again. That is the product rule
explaining why length beats cleverness in passwords.

## Strings, subsets and functions

Three families of objects appear so often in computing that their counts are worth knowing by heart.

**Strings.** A **string of length $n$ over an alphabet $\Sigma$** is a sequence of $n$ symbols from
$\Sigma$. Each position is an independent choice, so there are $|\Sigma|^n$ of them. In particular
there are $2^n$ **bit strings** of length $n$, which is why an $n$-bit register has $2^n$ states.

**Subsets.** How many subsets does an $n$-element set $S = \{s_1, \dots, s_n\}$ have? Build a subset by
$n$ yes-or-no decisions: is $s_1$ in it? Is $s_2$? Two choices per element gives $2^n$ subsets, which
is the size of the **power set** $\mathcal{P}(S)$. Equivalently, each subset matches one bit string,
its **characteristic vector**: bit $i$ is 1 exactly when $s_i$ is in the subset. Programmers use this
every day, storing a subset of $\{0, \dots, 63\}$ as a single 64-bit integer.

**Functions.** A function $f : A \to B$ chooses one output for each input. If $|A| = m$ and
$|B| = n$, there are $n$ choices for each of the $m$ inputs, so there are $n^m$ functions. (That is
why the set of all functions from $A$ to $B$ is often written $B^A$.) An **injective** function
must give different inputs different outputs: the first input has $n$ choices, the second $n - 1$
(anything but the first one's output), and so on, giving

$$n (n-1) (n-2) \cdots (n - m + 1)$$

injections. This product of $m$ decreasing factors is called a **falling factorial** and written
$n^{\underline{m}}$. When $m = n$ it is $n(n-1)\cdots 2 \cdot 1$, written $n!$ ("$n$ **factorial**"):
the number of ways to put $n$ objects in a row. Lesson 2 studies these in depth.

Python's `itertools` module builds all the tuples for you, so you can check such formulas by
counting directly:

```python run
from itertools import product

A = ["x", "y", "z"]          # m = 3 inputs
B = [0, 1, 2, 3]             # n = 4 possible outputs
functions = list(product(B, repeat=len(A)))   # each tuple lists f(x), f(y), f(z)
injective = [f for f in functions if len(set(f)) == len(f)]
print("functions:", len(functions), " formula n^m =", 4**3)
print("injections:", len(injective), " formula 4*3*2 =", 4 * 3 * 2)
print("a few injections:", injective[:4])
```

:::tip Brute force is your friend
Every formula in this module can be checked by generating all the objects for a small case and
counting them with `len`. Do this before trusting a formula, and especially before trusting a
formula *you* derived. It catches most mistakes in seconds.
:::

## Counting the complement

Sometimes the set you want is awkward, but what is left over is easy. If $A$ is a subset of a
finite **universe** $U$, the sum rule applied to the disjoint union $U = A \cup (U \setminus A)$ gives

$$|A| = |U| - |U \setminus A|.$$

This is the **complement rule**. It is the natural tool for any condition containing "at least one".

:::example Passwords with at least one digit
**Problem.** How many 6-character passwords over lower-case letters and digits contain at least
one digit?

**Plan.** "At least one digit" splits into many cases (exactly one digit, exactly two, ...). Its
complement, "no digit at all", is a single easy case. Count everything, subtract the bad ones.

**Solution.**

1. The universe $U$ is all 6-character strings over 36 symbols: $|U| = 36^6$ by the product rule.
2. The complement is the strings with no digit, i.e. over the 26 letters only: $26^6$ of them.
3. So the answer is $36^6 - 26^6$.

```python run
from itertools import product
from string import ascii_lowercase, digits

print("formula:", 36**6 - 26**6)

# brute-force check on a smaller version: length 3 over {a, b, c, 0, 1}
small = "abc01"
count = sum(1 for s in product(small, repeat=3) if any(ch in "01" for ch in s))
print("length 3 over 5 symbols, brute force:", count, " formula 5^3 - 3^3 =", 5**3 - 3**3)
```

**Check.** $36^6 - 26^6 = 2{,}176{,}782{,}336 - 308{,}915{,}776 = 1{,}867{,}866{,}560$. The small case agrees
with brute force: $125 - 27 = 98$.

Notice what the rule did to security: requiring a digit *removed* the $26^6$ all-letter passwords,
so it made the set of allowed passwords smaller, not bigger. Rules like this help only because
people, left alone, choose letters-only passwords far more often than a uniform choice would.
:::

A tempting wrong method for "at least one digit" is: choose the position of the digit (6 ways),
choose the digit (10 ways), fill the other 5 positions freely ($36^5$ ways), giving $6 \cdot 10 \cdot 36^5$.
This is far too big, because a password with two digits, such as `a1b2cd`, is counted once for
"the digit is in position 2" and again for "the digit is in position 4". Let the computer show you:

```python run
right = 36**6 - 26**6
wrong = 6 * 10 * 36**5
print("right:", right)
print("wrong:", wrong, f"({wrong / right:.2f} times too many)")
```

The choices in the wrong method do not correspond one-to-one with the passwords. That is the
deepest idea in counting, and it has a name.

## Bijections and the division rule

:::definition The bijection principle
If there is a bijection $f : A \to B$ (a function that is injective and surjective, math-120 lesson 3),
then $|A| = |B|$.
:::

Every counting argument is, at heart, a bijection between the set you want and a set of choice
sequences you can count. The product rule counts choice sequences; the argument is correct only if
each object comes from **exactly one** choice sequence. If each object comes from exactly $k$ of
them, you have overcounted by a factor of $k$, and you can repair it:

:::definition The division rule
If $f : A \to B$ is **$k$-to-1**, meaning every element of $B$ is the image of exactly $k$ elements
of $A$, then $|A| = k \cdot |B|$, so $|B| = |A| / k$.
:::

**Handshakes.** At a meeting of $n$ people, everyone shakes hands with everyone else once. How many
handshakes? Count ordered pairs (first person, second person) of different people: $n(n-1)$ by the
product rule. Map each ordered pair $(p, q)$ to the handshake $\{p, q\}$. Each handshake comes from
exactly two ordered pairs, $(p, q)$ and $(q, p)$, so the map is 2-to-1 and there are
$\frac{n(n-1)}{2}$ handshakes. For 30 people that is 435.

**Round tables.** In how many ways can $n$ people sit at a round table, if only who sits next to whom
matters (rotating everyone one seat gives the same seating)? Arrange them in a row first: $n!$ ways.
Bend the row into a circle. Each circular seating arises from exactly $n$ rows (start reading the
circle at any of the $n$ seats), so the map from rows to circles is $n$-to-1 and there are
$\frac{n!}{n} = (n-1)!$ circular seatings.

```python run
from itertools import permutations

def canonical(seating):
    """Rotate a circular seating so that person 0 comes first."""
    i = seating.index(0)
    return seating[i:] + seating[:i]

for n in range(3, 7):
    circles = {canonical(p) for p in permutations(range(n))}
    rows = len(list(permutations(range(n))))
    print(f"n = {n}: rows = {rows:4}, distinct circles = {len(circles):3}, rows / n = {rows // n}")
```

The trick in `canonical` deserves a name: to count objects "up to" some symmetry, choose one
standard representative of each, and count the representatives.

## Putting the rules together

Real problems need several rules at once. The order in which you make the choices can turn an
impossible-looking product into an easy one.

:::example Even four-digit numbers with distinct digits
**Problem.** How many four-digit numbers (1000 to 9999) are even and have four different digits?

**Plan.** The restrictions are: the first digit is not 0, the last digit is even, and all digits
differ. If we choose digits left to right, the number of choices for the last digit depends on
whether 0 or another even digit was already used: the product rule does not apply directly. So
choose the most restricted positions first, and split into cases where it still depends.

**Solution.**

1. Split by the last digit. The two cases are disjoint, so we will add them (sum rule).
2. **Case 1: the last digit is 0.** Then the first digit can be any of 1 to 9 (9 ways), the second
   any of the 8 digits not yet used, the third any of the remaining 7: $9 \cdot 8 \cdot 7 = 504$.
3. **Case 2: the last digit is 2, 4, 6 or 8** (4 ways). The first digit must be nonzero and differ
   from the last: 8 ways. The second may now be 0: $10 - 2 = 8$ ways. The third: 7 ways.
   Total $4 \cdot 8 \cdot 8 \cdot 7 = 1792$.
4. Answer: $504 + 1792 = 2296$.

```python run
count = sum(1 for x in range(1000, 10000)
            if x % 2 == 0 and len(set(str(x))) == 4)
print("brute force:", count, "  formula:", 9 * 8 * 7 + 4 * 8 * 8 * 7)
```

**Check.** Brute force agrees. Why did we need cases? In case 1 the zero is used up at the end, so
the first digit has 9 options; in case 2 it is not, and the first digit has only 8. Whenever the
number of options at a step depends on earlier choices, either reorder the choices or split into
cases until it does not.
:::

:::example How many divisors?
**Problem.** How many positive divisors does $720$ have?

**Plan.** Use the prime factorisation (math-120 lesson 6 proved it exists):
$720 = 2^4 \cdot 3^2 \cdot 5$. Every divisor has the form $2^a 3^b 5^c$, and different exponent
choices give different divisors (by the uniqueness of prime factorisation, lesson 7). So divisors
are in bijection with exponent triples.

**Solution.**

1. Choose $a \in \{0, 1, 2, 3, 4\}$: 5 ways.
2. Choose $b \in \{0, 1, 2\}$: 3 ways.
3. Choose $c \in \{0, 1\}$: 2 ways.
4. By the product rule, $720$ has $5 \cdot 3 \cdot 2 = 30$ divisors.

```python run
divisors = [d for d in range(1, 721) if 720 % d == 0]
print(len(divisors), "divisors:", divisors)
```

**Check.** In general, $n = p_1^{e_1} \cdots p_r^{e_r}$ has $(e_1 + 1)(e_2 + 1)\cdots(e_r + 1)$
divisors. The "$+1$" is the choice of exponent $0$, the one people forget.
:::

:::warning Common mistakes
1. **Adding overlapping cases.** The sum rule needs disjoint sets. "Strings that start with `a` or
   end with `b`" are not two disjoint sets: strings like `a...b` belong to both. Lesson 3's
   inclusion-exclusion fixes this.
2. **Multiplying when the options depend on earlier choices.** The product rule needs the *number*
   of options at each step to be the same whatever was chosen before. If it is not, reorder the
   steps (most restricted first) or split into cases.
3. **Overcounting "at least one".** Fixing "the" special position and filling the rest freely counts
   objects with several special positions several times. Count the complement instead.
4. **Confusing ordered and unordered.** A president and a vice-president is an ordered pair
   ($n(n-1)$ ways); a two-person team is unordered ($n(n-1)/2$ ways). Ask: if I swap the two
   choices, do I get a different object?
5. **Forgetting the empty or zero case**, such as the exponent $0$ when counting divisors, or the
   empty set among subsets.
6. **Trusting a formula you have not tested.** Generate all objects for a small case and count them.
:::

:::quiz Quick check
- q: |
    A restaurant offers 3 starters, 5 mains and 2 desserts. A set menu is one starter, one main and one dessert. How many set menus are there?
  options: ["10", "30", "15", "$3^5 \\cdot 2$"]
  answer: B
  solution: |
    1. Building a menu is a sequence of three choices: starter, then main, then dessert.
    2. The number of options at each step does not depend on earlier choices, so the product rule applies: $3 \cdot 5 \cdot 2 = 30$: **B**.
    3. A adds the numbers, which would count choosing *one* dish from the whole menu (sum rule). C forgets the dessert. D is not a count of anything here.
- q: |
    How many functions are there from a 3-element set to a 5-element set, and how many of them are injective?
  options: ["$125$ functions, $60$ injective", "$243$ functions, $60$ injective", "$125$ functions, $10$ injective", "$15$ functions, $60$ injective"]
  answer: A
  solution: |
    1. Each of the 3 inputs independently chooses one of 5 outputs: $5^3 = 125$ functions.
    2. For an injection the outputs must differ: $5 \cdot 4 \cdot 3 = 60$.
    3. So **A**. B computes $3^5$, the functions in the other direction. C's 10 counts 3-element *subsets* of the outputs (order ignored, lesson 2). D multiplies $3 \cdot 5$.
- q: |
    How many 4-bit strings contain at least one 1?
  options: ["4", "8", "15", "16"]
  answer: C
  solution: |
    1. There are $2^4 = 16$ bit strings of length 4.
    2. Exactly one of them, `0000`, has no 1.
    3. By the complement rule, $16 - 1 = 15$ contain at least one 1: **C**. D forgets to remove `0000`; A counts only the strings with exactly one 1.
- q: |
    Which of these are valid ways to count the handshakes among 10 people (each pair shakes once)? Select all that apply.
  type: multi
  options:
    - '$10 \cdot 9 / 2$'
    - '$9 + 8 + 7 + \dots + 1$'
    - '$10 \cdot 9$'
    - '$10^2 / 2$'
  answer: [A, B]
  solution: |
    1. A: $10 \cdot 9 = 90$ ordered pairs of different people, and each handshake corresponds to exactly 2 of them (division rule): 45. Valid.
    2. B: person 1 shakes with 9 people, person 2 with 8 new ones, and so on (sum rule over disjoint groups): $9 + 8 + \dots + 1 = 45$. Valid.
    3. C counts each handshake twice (90). D includes "shaking hands with yourself" in the $10^2$ ordered pairs and then halves, giving 50, which is wrong.
    4. So the valid ones are **A and B**.
:::

## Exercises

:::exercise [easy] Number plates
A number-plate format is a string of `L` (a letter, 26 choices) and `D` (a digit, 10 choices),
such as `"LLLDDDD"`. Write `plate_count(pattern)` that returns how many plates fit the pattern.

```python starter
def plate_count(pattern):
    # your code here
    pass
```

```python tests
assert plate_count("D") == 10
assert plate_count("L") == 26
assert plate_count("LLLDDDD") == 26**3 * 10**4, "three letters then four digits"
assert plate_count("DLD") == 10 * 26 * 10
assert plate_count("") == 1, "the empty pattern has exactly one plate: the empty one"
```

:::solution
```python
def plate_count(pattern):
    total = 1
    for symbol in pattern:
        total *= 26 if symbol == "L" else 10
    return total
```
Each position is an independent choice, so the product rule multiplies the number of options per
position. Starting the product at 1 (the empty product) makes the empty pattern count as one plate,
which is correct: there is exactly one string of length 0.
:::
:::

:::exercise [easy] Vowels
Over the 26 lower-case letters, with vowels `a e i o u`, write `no_vowel(n)`, the number of strings
of length `n` that contain no vowel, and `some_vowel(n)`, the number containing at least one vowel.

```python starter
def no_vowel(n):
    pass

def some_vowel(n):
    pass
```

```python tests
from itertools import product
assert no_vowel(1) == 21 and some_vowel(1) == 5
assert no_vowel(3) == 21**3
assert some_vowel(0) == 0, "the empty string contains no vowel"
# brute force over a smaller alphabet would need other numbers, so check the identity instead
for n in range(6):
    assert no_vowel(n) + some_vowel(n) == 26**n, "the two sets partition all strings"
assert some_vowel(5) == 26**5 - 21**5
```

:::solution
```python
def no_vowel(n):
    return 21 ** n

def some_vowel(n):
    return 26 ** n - 21 ** n
```
Strings with no vowel use only the 21 consonants: $21^n$ by the product rule. "At least one vowel"
is the complement of "no vowel" inside all $26^n$ strings. Note $n = 0$: the empty string has no
vowel, so `some_vowel(0)` is $1 - 1 = 0$, as it should be.
:::
:::

:::exercise [medium] Even numbers with distinct digits
Generalise the worked example: write `even_distinct(k)`, the number of $k$-digit numbers
(no leading zero) that are even and have $k$ different digits, for $2 \le k \le 10$. Use counting,
not a loop over all numbers (the tests check it against brute force for small $k$).

```python starter
def even_distinct(k):
    pass
```

```python tests
def brute(k):
    return sum(1 for x in range(10**(k - 1), 10**k)
               if x % 2 == 0 and len(set(str(x))) == k)
for k in range(2, 6):
    assert even_distinct(k) == brute(k), f"k = {k}: expected {brute(k)}"
assert even_distinct(4) == 2296
assert even_distinct(10) == 9 * 8 * 7 * 6 * 5 * 4 * 3 * 2 * 1 + 4 * 8 * (8 * 7 * 6 * 5 * 4 * 3 * 2 * 1)
```

:::hint
Split by the last digit exactly as in the worked example. In case 1 (last digit 0), the first
digit has 9 options and the remaining $k - 2$ middle positions are filled from the unused digits
in decreasing numbers of ways. Write a helper `falling(n, r)` for $n(n-1)\cdots(n-r+1)$.
:::

:::solution
```python
def falling(n, r):
    result = 1
    for i in range(r):
        result *= n - i
    return result

def even_distinct(k):
    # case 1: last digit 0. First digit: 9 ways (1-9); middle k-2 positions from the 8 left.
    case0 = 9 * falling(8, k - 2)
    # case 2: last digit in {2,4,6,8}. First digit: 8 ways (not 0, not the last digit);
    # middle k-2 positions from the 8 digits still unused (0 is now allowed).
    case_even = 4 * 8 * falling(8, k - 2)
    return case0 + case_even
```
The cases are disjoint (the last digit is either 0 or not), so we add. Within each case we choose the
last digit, then the first, then the middle ones, so that the number of options never depends on
which digits were chosen, only on how many. For $k = 4$: $9 \cdot 56 + 32 \cdot 56 = 2296$.
:::
:::

:::exercise [medium] Functions and injections
Write `count_functions(m, n)` and `count_injections(m, n)`: the number of functions, and of
injective functions, from an $m$-element set to an $n$-element set.

```python starter
def count_functions(m, n):
    pass

def count_injections(m, n):
    pass
```

```python tests
from itertools import product
for m in range(0, 4):
    for n in range(0, 5):
        fs = list(product(range(n), repeat=m))
        assert count_functions(m, n) == len(fs), f"functions {m} -> {n}"
        inj = [f for f in fs if len(set(f)) == m]
        assert count_injections(m, n) == len(inj), f"injections {m} -> {n}"
assert count_injections(5, 3) == 0, "no injection into a smaller set (pigeonhole)"
assert count_functions(0, 0) == 1, "there is exactly one function from the empty set"
```

:::solution
```python
def count_functions(m, n):
    return n ** m

def count_injections(m, n):
    result = 1
    for i in range(m):
        result *= n - i       # becomes 0 as soon as i reaches n, when m > n
    return result
```
Each input chooses an output: $n^m$. For injections the $i$-th input (counting from 0) must avoid
the $i$ outputs already used: $n - i$ options. If $m > n$, one factor is $n - n = 0$, matching the
pigeonhole principle: you cannot map more inputs injectively into fewer outputs. Python's
`0 ** 0 == 1` agrees with the mathematics: the empty function is the one function from $\emptyset$.
:::
:::

:::exercise [medium] Counting divisors
Write `num_divisors(factors)`, where `factors` is a dictionary `{prime: exponent}` describing
$n = \prod p^{e}$, returning the number of positive divisors of $n$. Then write
`divisors(factors)` that returns the sorted list of the divisors themselves, built by choosing an
exponent for each prime.

```python starter
def num_divisors(factors):
    pass

def divisors(factors):
    pass
```

```python tests
assert num_divisors({2: 4, 3: 2, 5: 1}) == 30
assert num_divisors({}) == 1, "n = 1 has one divisor"
assert num_divisors({7: 3}) == 4
assert divisors({2: 2, 3: 1}) == [1, 2, 3, 4, 6, 12]
n = 2**3 * 3**2 * 7
assert divisors({2: 3, 3: 2, 7: 1}) == [d for d in range(1, n + 1) if n % d == 0]
assert len(divisors({2: 4, 3: 2, 5: 1})) == num_divisors({2: 4, 3: 2, 5: 1})
```

:::hint
For the list, start with `[1]` and, for each prime $p$ with exponent $e$, replace the list by all
products of an existing divisor with $p^0, p^1, \dots, p^e$. That loop *is* the product rule.
:::

:::solution
```python
def num_divisors(factors):
    count = 1
    for e in factors.values():
        count *= e + 1
    return count

def divisors(factors):
    divs = [1]
    for p, e in factors.items():
        divs = [d * p**k for d in divs for k in range(e + 1)]
    return sorted(divs)
```
A divisor is a choice of exponent $0..e$ for each prime, independently: $(e+1)$ options per prime,
multiplied. The list-building loop performs exactly those choices, one prime at a time, so the
number of elements it produces is the same product. Uniqueness of factorisation guarantees that
different choices give different numbers, so there are no repeats.
:::
:::

:::exercise [hard] Strong passwords
A site accepts passwords of length 8 to 12 (inclusive) over 52 letters (upper and lower case) and
10 digits, and requires **at least one letter and at least one digit**. Write
`strong_passwords(lo, hi)` returning how many passwords with length from `lo` to `hi` are accepted.

```python starter
def strong_passwords(lo, hi):
    pass
```

```python tests
assert strong_passwords(1, 1) == 0, "one character cannot be both a letter and a digit"
assert strong_passwords(2, 2) == 62**2 - 52**2 - 10**2
assert strong_passwords(8, 8) == 62**8 - 52**8 - 10**8
assert strong_passwords(8, 12) == sum(62**n - 52**n - 10**n for n in range(8, 13))
# brute-force check of the method on a tiny alphabet: letters {a, b}, digits {0}
from itertools import product
for n in range(1, 6):
    brute = sum(1 for s in product("ab0", repeat=n)
                if any(c in "ab" for c in s) and "0" in s)
    assert brute == 3**n - 2**n - 1**n, f"method fails for n = {n}"
```

:::hint
Use the sum rule over the lengths (passwords of different lengths are different). For a fixed
length, count the complement: the bad passwords have no digit **or** no letter. Are those two bad
sets disjoint?
:::

:::solution
```python
def strong_passwords(lo, hi):
    total = 0
    for n in range(lo, hi + 1):
        all_strings = 62 ** n
        no_digit = 52 ** n          # letters only
        no_letter = 10 ** n         # digits only
        total += all_strings - no_digit - no_letter
    return total
```
For a fixed length $n \ge 1$, a rejected password has no digit or has no letter. These two sets are
disjoint: a non-empty string with no digit and no letter would have to consist of nothing. So the
sum rule gives $52^n + 10^n$ rejected passwords, and the complement rule gives
$62^n - 52^n - 10^n$ accepted ones. Different lengths give disjoint sets, so we add over $n$. The
disjointness argument fails for $n = 0$ (the empty string is in both bad sets), which is why the
formula would give $1 - 1 - 1 = -1$ there; lesson 3's inclusion-exclusion handles overlapping sets
in general.
:::
:::

:::exercise [hard] Even and odd subsets
Prove that for every $n \ge 1$, an $n$-element set has exactly as many subsets of even size as of
odd size, so each kind numbers $2^{n-1}$. Use a bijection. Then explain why the claim is false for
$n = 0$.

:::hint
Fix one element $x$ of the set. What happens to the size of a subset if you "toggle" $x$: remove it
if it is there, add it if it is not?
:::

:::solution
Let $S$ have $n \ge 1$ elements and fix $x \in S$ (possible because $S$ is non-empty). Define
$t : \mathcal{P}(S) \to \mathcal{P}(S)$ by $t(A) = A \setminus \{x\}$ if $x \in A$, and
$t(A) = A \cup \{x\}$ if $x \notin A$.

1. Toggling changes the size by exactly one, so $t$ maps even-size subsets to odd-size subsets and
   odd-size subsets to even-size ones.
2. Toggling twice gives back the original set: $t(t(A)) = A$. So $t$ is its own inverse, hence a
   bijection.
3. Restricted to the even-size subsets, $t$ is therefore a bijection onto the odd-size subsets. By the
   bijection principle, the two families have the same size.
4. Together they are all $2^n$ subsets (sum rule: every subset is even or odd, not both), so each has
   $2^n / 2 = 2^{n-1}$. $\blacksquare$

For $n = 0$ the only subset is $\emptyset$, which has even size 0, so there is one even subset and
no odd one. The proof breaks at its first step: there is no element $x$ to toggle.

A quick numerical check:

```python
from itertools import combinations
for n in range(1, 7):
    sizes = [k for k in range(n + 1) for _ in combinations(range(n), k)]
    print(n, sum(1 for k in sizes if k % 2 == 0), sum(1 for k in sizes if k % 2 == 1))
```
:::
:::

:::exercise [hard] Necklaces, the hard way
You make a necklace of $n$ beads in a circle, each bead red or blue. Two necklaces count as the
same if one is a **rotation** of the other (but not a reflection). Write `necklaces(n)` that counts
the different necklaces by choosing one canonical representative of each rotation class, as in the
round-table example. Then explain why the division rule does **not** give $2^n / n$ here.

```python starter
def necklaces(n):
    pass
```

```python tests
assert necklaces(1) == 2
assert necklaces(2) == 3, "RR, BB, RB (BR is a rotation of RB)"
assert necklaces(3) == 4
assert necklaces(4) == 6
assert necklaces(6) == 14
assert necklaces(7) == 20, "for prime n the answer is (2^n - 2)/n + 2"
```

:::hint
Represent a necklace as a tuple of 0s and 1s. Its canonical form can be the smallest of its $n$
rotations, `min(t[i:] + t[:i] for i in range(n))`. Put all canonical forms in a set.
:::

:::solution
```python
from itertools import product

def necklaces(n):
    seen = set()
    for t in product((0, 1), repeat=n):
        seen.add(min(t[i:] + t[:i] for i in range(n)))
    return len(seen)
```
Each rotation class has exactly one smallest member, so the set of canonical forms is in bijection
with the necklaces.

The division rule needs the map "string to necklace" to be exactly $n$-to-1. It is not: the
all-red string `RRRR` has only one distinct rotation, and `RBRB` has only two. Strings with
symmetry are counted fewer than $n$ times, so $2^n / n$ is not even a whole number in general
($2^4 / 4 = 4$, but the true answer is 6). For prime $n$, only the two one-colour strings are
symmetric; the other $2^n - 2$ fall into classes of exactly $n$, giving $(2^n - 2)/n + 2$. The general
answer comes from **Burnside's lemma**, which averages, over all rotations, the number of strings
each rotation leaves unchanged: a beautiful result from group theory that you can read about in
*Concrete Mathematics* or any book on combinatorics.
:::
:::

:::summary
- **Sum rule**: for disjoint sets, $|A \cup B| = |A| + |B|$. **Product rule**: a sequence of choices with $n_1, n_2, \dots$ options, the counts not depending on earlier choices, gives $n_1 n_2 \cdots$ outcomes.
- There are $|\Sigma|^n$ strings of length $n$, $2^n$ subsets of an $n$-set, $n^m$ functions from an $m$-set to an $n$-set and $n(n-1)\cdots(n-m+1)$ injections.
- **Complement rule**: $|A| = |U| - |U \setminus A|$. Use it for "at least one".
- **Bijection principle**: sets in bijection have equal size; a counting argument is correct when each object comes from exactly one choice sequence. **Division rule**: a $k$-to-1 map divides the count by $k$.
- When the number of options depends on earlier choices, choose the most restricted positions first, or split into disjoint cases.
- Check every formula by brute force on small cases with `itertools.product`, `permutations` and `combinations`.
:::
