---
title: "A first look at Haskell"
minutes: 70
objectives:
  - "Run Haskell code in GHCi and from a file, and read its basic types"
  - "Define functions with type signatures, guards, `where` and pattern matching on lists"
  - "Explain currying and partial application in Haskell's function types"
  - "Use `map`, `filter`, folds, composition and list comprehensions in Haskell"
  - "Explain lazy evaluation and use infinite lists safely"
---

Here is a complete function, in a language you have not seen yet:

```haskell
sumOddSquares :: Int -> Int
sumOddSquares n = sum [x * x | x <- [1 .. n], odd x]
```

You can probably guess what it does: the sum of the squares of the odd numbers from 1 to
`n` (for `n = 10` that is $1 + 9 + 25 + 49 + 81 = 165$). The language is **Haskell**, and it
takes every idea of the last three lessons to its conclusion. Every function is pure, and
the compiler checks that. No variable can ever change. Every function is curried. Lists can be
infinite, because nothing is computed until it is needed. And a powerful type system catches
whole classes of bugs before the program runs. Haskell is used in industry (banks, chip
design, Meta's spam filtering system Sigma, the pandoc document converter), but its biggest
influence is on other languages: Python's list comprehensions, Rust's traits, Swift's optionals
and Java's streams all have roots in it. This lesson gets you reading and writing simple
Haskell.

:::note About the code on this page
Haskell does not run in this page's browser sandbox, so Haskell appears in plain boxes with
the output shown underneath, exactly as you would see it. The runnable **Python** boxes model
the same ideas so you can experiment here. To run the Haskell yourself, install the Glasgow
Haskell Compiler (**GHC**) with the **GHCup** installer, or use an online Haskell playground.
:::

## GHCi: Haskell's interactive prompt

GHC comes with **GHCi**, an interactive prompt like Python's. Type an expression and it prints
the value:

```text
ghci> 2 + 3 * 4
14
ghci> 7 / 2
3.5
ghci> 7 `div` 2
3
ghci> 2 ^ 64
18446744073709551616
ghci> "func" ++ "tional"
"functional"
ghci> reverse [1, 2, 3]
[3,2,1]
ghci> max 3 4 * 2
8
ghci> :quit
```

Three things to notice already:

* **Function application is just a space.** `reverse [1, 2, 3]` calls `reverse` on the list; no
  brackets or commas around arguments. `max 3 4` passes two arguments.
* **Application binds tighter than any operator.** `max 3 4 * 2` means `(max 3 4) * 2 = 8`, not
  `max 3 (4 * 2)`. Brackets are only for grouping: `max 3 (4 * 2)` is 8 for a different reason.
* **Any two-argument function can be used as an operator** by putting it in backticks:
  `` 7 `div` 2 `` is `div 7 2`, integer division. `/` is only for fractional numbers.

You will mostly write code in a file, say `First.hs`, and load it into GHCi with `ghci First.hs`
(or `:load First.hs` from inside GHCi, and `:reload` after each edit). GHCi commands start with
a colon; the most useful is `:type` (short `:t`), which shows an expression's type.

## Values and types

Every Haskell expression has a **type**, checked before the program runs. The basic ones:

| Type | Values | Notes |
|---|---|---|
| `Int` | `42`, `-7` | fixed size (64 bits on usual machines); can overflow |
| `Integer` | `2 ^ 100` | unbounded, like Python's `int` |
| `Double` | `3.14`, `1.0e-3` | floating point |
| `Bool` | `True`, `False` | `&&`, `\|\|`, `not` |
| `Char` | `'a'`, `'\n'` | single quotes, one character |
| `String` | `"hello"` | double quotes; a `String` *is* a list of `Char`, `[Char]` |
| `[Int]` | `[1, 2, 3]`, `[]` | a list: every element has the **same** type |
| `(Int, Bool)` | `(1, True)` | a tuple: fixed size, elements may differ |

```text
ghci> :t True
True :: Bool
ghci> :t 'x'
'x' :: Char
ghci> :t not
not :: Bool -> Bool
ghci> :t fst
fst :: (a, b) -> a
ghci> :t (2 :: Int) ^ 64
(2 :: Int) ^ 64 :: Int
ghci> (2 :: Int) ^ 64
0
```

Read `::` as "has type". `Bool -> Bool` is the type of a function from `Bool` to `Bool`. In
`fst :: (a, b) -> a`, the lower-case `a` and `b` are **type variables**: `fst` works for pairs of
*any* types, and returns something of the first component's type. A function whose type has
type variables is **polymorphic**. The last two lines show why `Integer` exists: the 64-bit
`Int` silently wraps around.

You rarely have to write types inside expressions, because GHC works them out from how values
are used. This is **type inference**. Even so, Haskell programmers write a **type signature** for
every top-level function: it documents the function, and the compiler checks that the code
matches it.

The operators you need first: arithmetic `+ - * / ^`, `` `div` `` and `` `mod` `` for
integers, comparison `== /= < <= > >=` (note `/=` for "not equal"), and `++` to join lists and
strings. There is no automatic conversion between number types: `length xs / 2` is a type
error, because `length` returns an `Int` and `/` needs a fractional type. Convert explicitly
with `fromIntegral (length xs) / 2`.

## Defining functions

Put definitions in a file. Each has an optional (but recommended) signature, then one or more
equations:

```haskell
double :: Int -> Int
double x = x * 2

hypotenuse :: Double -> Double -> Double
hypotenuse a b = sqrt (a * a + b * b)

isTeen :: Int -> Bool
isTeen age = age >= 13 && age <= 19
```

```text
ghci> double 21
42
ghci> hypotenuse 3 4
5.0
ghci> double (double 5)
20
```

`double x = x * 2` is an **equation**, not an assignment: it says that `double x` and `x * 2` are
equal, for every `x`. Since nothing can change, you could substitute one for the other anywhere,
which is lesson 1's referential transparency made into a language rule.

**Guards** choose between cases with conditions, tried top to bottom, and **`where`** names helper
values used by the guards:

```haskell
classify :: Int -> String
classify n
  | n < 0     = "negative"
  | n == 0    = "zero"
  | n < 10    = "small"
  | otherwise = "large"

bmiCategory :: Double -> Double -> String
bmiCategory weight height
  | bmi < 18.5 = "underweight"
  | bmi < 25   = "normal"
  | otherwise  = "overweight"
  where
    bmi = weight / height ^ 2
```

`otherwise` is simply another name for `True`. There is also `if ... then ... else ...`, which is
an *expression* (like Python's `a if c else b`), so the `else` is compulsory. Local definitions
can also be made with `let ... in ...`:

```haskell
cylinderArea :: Double -> Double -> Double
cylinderArea r h =
  let side = 2 * pi * r * h
      top  = pi * r ^ 2
  in  side + 2 * top
```

Haskell uses **indentation** to group code, like Python: the lines of a `where` or `let` block
must line up.

### Every function takes one argument

What does the type `Double -> Double -> Double` mean? The arrow groups to the right, so it is
`Double -> (Double -> Double)`: `hypotenuse` takes **one** `Double` and returns a *function* that
takes the second. Every Haskell function is curried (lesson 2), and `hypotenuse 3 4` is really
`(hypotenuse 3) 4`. So partial application is free:

```text
ghci> let fromOrigin3 = hypotenuse 3
ghci> fromOrigin3 4
5.0
ghci> map (hypotenuse 3) [4, 0]
[5.0,3.0]
```

Operators can be partially applied too, with a **section**: `(+ 1)` is "add one", `(2 *)` is
"double", `(/ 2)` is "halve", `` (`div` 10) `` is "integer-divide by 10". And `\x -> x * x` is a
**lambda**, Haskell's `lambda x: x * x` (the backslash is meant to look like the Greek letter
λ). Here is the same machinery in Python, which you can run:

```python run
def hypotenuse(a):                      # curried by hand, as Haskell does automatically
    return lambda b: (a * a + b * b) ** 0.5

from_origin3 = hypotenuse(3)
print(hypotenuse(3)(4), from_origin3(4), list(map(hypotenuse(3), [4, 0])))

add_one = lambda x: x + 1               # Haskell: (+ 1)
halve = lambda x: x / 2                 # Haskell: (/ 2)
print(add_one(41), halve(7))
```

## Lists and pattern matching

A Haskell list is exactly lesson 1's linked list: either empty, written `[]`, or an element
**cons**ed onto a list with the operator `:` (pronounced "cons"). `[1, 2, 3]` is just
convenient notation for `1 : (2 : (3 : []))`.

```text
ghci> 0 : [1, 2, 3]
[0,1,2,3]
ghci> 'h' : "ello"
"hello"
ghci> [1 .. 10]
[1,2,3,4,5,6,7,8,9,10]
ghci> [2, 4 .. 20]
[2,4,6,8,10,12,14,16,18,20]
ghci> ['a' .. 'e']
"abcde"
ghci> [x * x | x <- [1 .. 10], even x]
[4,16,36,64,100]
ghci> [(x, y) | x <- [1 .. 3], y <- "ab"]
[(1,'a'),(1,'b'),(2,'a'),(2,'b'),(3,'a'),(3,'b')]
```

The last two are **list comprehensions**, which Python borrowed (via an earlier language,
Miranda). `x <- [1 .. 10]` is a **generator** and `even x` a **guard**.

You define functions on lists by **pattern matching**: one equation for each shape of list,
exactly lesson 3's structural recursion. The pattern `(x:xs)` matches any non-empty list and
names its head `x` and its tail `xs` (read "x and the x's"):

```haskell
mySum :: [Int] -> Int
mySum []       = 0
mySum (x : xs) = x + mySum xs

myLength :: [a] -> Int
myLength []       = 0
myLength (_ : xs) = 1 + myLength xs

myElem :: Int -> [Int] -> Bool
myElem _ []       = False
myElem y (x : xs) = x == y || myElem y xs
```

```text
ghci> mySum [3, 1, 4]
8
ghci> myLength "haskell"
7
ghci> myElem 4 [3, 1, 4]
True
```

The underscore `_` is a **wildcard**: it matches anything without naming it. `myLength` has type
`[a] -> Int`, so it works on lists of anything, including strings. Equations are tried top to
bottom, and the first pattern that matches wins. You will do much more with patterns in lesson 5.

Useful list functions from the standard **Prelude** (the module every program imports
automatically): `head`, `tail`, `length`, `reverse`, `take`, `drop`, `elem`, `sum`, `product`,
`maximum`, `zip`, `concat`, `replicate`, `words`, `unwords`, `lines`, `unlines`, `show`
(turns a value into a `String`) and `read` (the reverse).

## Higher-order functions, folds and composition

Everything from lessons 2 and 3 is built in, with short names:

```text
ghci> map (* 2) [1, 2, 3]
[2,4,6]
ghci> filter odd [1 .. 10]
[1,3,5,7,9]
ghci> foldr (\x acc -> x + acc) 0 [1, 2, 3]
6
ghci> foldl (-) 0 [1, 2, 3]
-6
ghci> foldr (-) 0 [1, 2, 3]
2
ghci> zipWith (+) [1, 2, 3] [10, 20, 30]
[11,22,33]
ghci> takeWhile (< 10) [1, 4, 9, 16, 25]
[1,4,9]
ghci> (length . words) "the cat sat on the mat"
6
```

The dot `.` is **function composition**, $f \circ g$, right to left as in maths: `(length .
words) s` is `length (words s)`. The dollar sign `$` is application with the *lowest*
precedence, used to avoid brackets: `sum $ map (^ 2) $ filter odd [1 .. 10]` means
`sum (map (^ 2) (filter odd [1 .. 10]))`. With composition, the hook's function can be written in
point-free style:

```haskell
sumOddSquares :: Int -> Int
sumOddSquares n = (sum . map (^ 2) . filter odd) [1 .. n]
```

Read the pipeline right to left: take `[1 .. n]`, keep the odd numbers, square them, add up.

:::example The Collatz sequence in Haskell
**Problem.** Write `collatz :: Int -> [Int]`, the sequence from lesson 3's exercises: from `n`,
go to `n `div` 2` if `n` is even and `3n + 1` if odd, stopping at 1. Then find which starting
number below 30 gives the longest sequence.

**Plan.** Split it into a one-step function and a pipeline. The Prelude's `iterate f x` produces
the infinite list `[x, f x, f (f x), ...]`; `takeWhile (/= 1)` cuts it before the first 1, and we
add the 1 back. For the longest, pair each length with its starting number and take the
`maximum` of the pairs (tuples compare by first component, then second).

**Solution.**

1. A step function with guards.
2. `collatz` as a pipeline of Prelude functions.
3. A list comprehension of `(length, start)` pairs, and `maximum`.

```haskell
collatzStep :: Int -> Int
collatzStep n
  | even n    = n `div` 2
  | otherwise = 3 * n + 1

collatz :: Int -> [Int]
collatz n = takeWhile (/= 1) (iterate collatzStep n) ++ [1]

longestBelow :: Int -> (Int, Int)
longestBelow limit = maximum [(length (collatz n), n) | n <- [1 .. limit - 1]]
```

```text
ghci> collatz 6
[6,3,10,5,16,8,4,2,1]
ghci> longestBelow 30
(112,27)
```

**Check.** The same computation in Python gives the same answers:

```python run
def collatz(n):
    out = [n]
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        out.append(n)
    return out

print(collatz(6))
print(max((len(collatz(n)), n) for n in range(1, 30)))
```

Note that `iterate collatzStep n` is an **infinite** list, yet the program finishes. The next
section explains why.
:::

## Laziness and infinite lists

Python evaluates a function's arguments before the call: this is **strict** (or eager)
evaluation. Haskell does the opposite: an expression is evaluated only when, and as far as, its
value is actually needed. This is **lazy evaluation**. A list is produced one cons cell at a time,
on demand, so you can define infinite lists and use as much of them as you need:

```text
ghci> take 5 [1 ..]
[1,2,3,4,5]
ghci> take 5 (iterate (* 2) 1)
[1,2,4,8,16]
ghci> takeWhile (< 40) (map (^ 2) [1 ..])
[1,4,9,16,25,36]
```

Laziness allows strikingly direct definitions. The Fibonacci numbers are the list that starts
0, 1 and continues with the sum of itself and its own tail:

```haskell
fibs :: [Integer]
fibs = 0 : 1 : zipWith (+) fibs (tail fibs)

primes :: [Int]
primes = sieve [2 ..]
  where
    sieve (p : xs) = p : sieve [x | x <- xs, x `mod` p /= 0]
```

```text
ghci> take 10 fibs
[0,1,1,2,3,5,8,13,21,34]
ghci> take 10 primes
[2,3,5,7,11,13,17,19,23,29]
```

```text
fibs            = 0 : 1 : 1 : 2 : 3 : 5 : ...
tail fibs       =     1 : 1 : 2 : 3 : 5 : ...
zipWith (+) ... =         1 : 2 : 3 : 5 : 8 : ...   (which is fibs from its third element)
```

Python's generators (prog-210) are the closest Python analogue: they also produce values on
demand. Here are the same three infinite sequences:

```python run
from itertools import count, islice, takewhile

def iterate(f, x):              # Haskell's iterate: x, f(x), f(f(x)), ...
    while True:
        yield x
        x = f(x)

def fibs():
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b

def primes():
    found = []
    for n in count(2):
        if all(n % p for p in found):
            found.append(n)
            yield n

print(list(islice(iterate(lambda x: 2 * x, 1), 5)))
print(list(islice(fibs(), 10)))
print(list(islice(primes(), 10)))
print(list(takewhile(lambda sq: sq < 40, (n * n for n in count(1)))))
```

The difference is that in Haskell laziness is the *default for everything*, not a special kind of
function, so ordinary lists, `map` and `filter` all work on infinite data.

:::aside Is that really the Sieve of Eratosthenes?
The two-line `primes` above is famous, but Melissa O'Neill's paper *The Genuine Sieve of
Eratosthenes* (2009) points out that it is really **trial division**: each number is tested
against every earlier prime, whereas the real sieve only crosses off multiples. Her paper shows
how to write the genuine, much faster sieve lazily. It is a good example of how elegant code can
hide its true cost.
:::

Laziness has costs too: it can be hard to predict when work happens, and a chain of postponed
computations (a **thunk** is one such postponed computation) can use a lot of memory, the reason
for `foldl'` that you met in lesson 3.

## A complete program

So far everything was a pure function tried in GHCi. A standalone program needs a `main`:

```haskell
-- File: Squares.hs
module Main where

sumOddSquares :: Int -> Int
sumOddSquares n = sum [x * x | x <- [1 .. n], odd x]

describe :: Int -> String
describe n = "Up to " ++ show n ++ ": " ++ show (sumOddSquares n)

main :: IO ()
main = do
  putStrLn "Sums of odd squares"
  mapM_ (putStrLn . describe) [1, 5, 10]
```

```text
$ runghc Squares.hs
Sums of odd squares
Up to 1: 1
Up to 5: 35
Up to 10: 165
```

(`runghc` runs a file directly; `ghc Squares.hs` compiles it to a fast executable instead.) Look
at the types. `describe :: Int -> String` is pure: it *builds* a string but cannot print it. Only
`main`, whose type is `IO ()`, may perform input and output. `IO ()` means "an action that, when
run, interacts with the world and produces nothing interesting" (`()`, pronounced "unit", is the
type with one value, like Python's `None`). The `do` block lists actions to run in order, and
`mapM_` runs an action for each element of a list. This is lesson 1's "functional core,
imperative shell", **enforced by the type system**: a function whose type does not mention `IO`
cannot do input or output, whatever its body tries. Lesson 6 explains how `IO` and `do` work.

:::example A Caesar cipher
**Problem.** Write `encode :: Int -> String -> String` that shifts every lower-case letter `k`
places along the alphabet, wrapping round from `z` to `a`, and leaves other characters alone.
Decoding is encoding with `-k`.

**Plan.** Work on one character, then `map` over the string. Letters become numbers with `ord`
(the character's code) and back with `chr`; both live in the standard module `Data.Char`, so we
import them. Wrapping is arithmetic modulo 26. Haskell's `mod`, like Python's `%`, gives a
result with the sign of the divisor, so negative shifts work.

**Solution.**

```haskell
import Data.Char (chr, isLower, ord)

shift :: Int -> Char -> Char
shift k c
  | isLower c = chr (ord 'a' + (ord c - ord 'a' + k) `mod` 26)
  | otherwise = c

encode :: Int -> String -> String
encode k = map (shift k)

decode :: Int -> String -> String
decode k = encode (negate k)
```

```text
ghci> encode 3 "hello, world"
"khoor, zruog"
ghci> decode 3 (encode 3 "hello, world")
"hello, world"
ghci> encode 1 "xyz"
"yza"
```

**Check.** `encode k = map (shift k)` has no mention of the string: it is partial application of
`map`, giving a function `String -> String`, which matches the signature because of currying. The
Python model gives the same results:

```python run
def shift(k, c):
    return chr(ord("a") + (ord(c) - ord("a") + k) % 26) if c.islower() else c

def encode(k, s):
    return "".join(map(lambda c: shift(k, c), s))

print(encode(3, "hello, world"), "|", encode(-3, encode(3, "hello, world")), "|", encode(1, "xyz"))
```
:::

:::warning Common mistakes
1. **Missing brackets around arguments.** `double x + 1` is `(double x) + 1`. To double `x + 1`
   write `double (x + 1)`. Likewise `f (x : xs)`, not `f x : xs`.
2. **Negative numbers as arguments.** `abs -3` parses as `abs - 3` (subtract 3 from the function
   `abs`) and gives a baffling type error. Write `abs (-3)`.
3. **Mixing number types.** `length xs / 2` fails: `Int` is not fractional. Use `div` for integer
   division, or convert with `fromIntegral`. Haskell never converts numbers silently.
4. **`+` for strings.** Strings are joined with `++`; `"a" + "b"` is a type error.
5. **`if` without `else`.** `if` is an expression and must always produce a value.
6. **Partial functions on empty lists.** `head []` crashes at run time. Prefer pattern matching,
   which makes you handle the empty case (lesson 5 shows the safe alternatives).
7. **Bad indentation.** The lines of a `where`, `let` or `do` block must start in the same column.
   Use spaces, not tabs.
:::

:::quiz Quick check
- q: "What does GHCi print for `map (subtract 1) (filter even [1 .. 6])`?"
  options: ["`[1,3,5]`", "`[0,2,4]`", "`[2,4,6]`", "`[1,2,3,4,5]`"]
  answer: A
  solution: |
    1. `filter even [1 .. 6]` keeps the even numbers: `[2,4,6]`.
    2. `subtract 1` is the function `\x -> x - 1`, so the map gives `[1,3,5]`.
    3. So **A**. B subtracts 2; C forgets the map; D maps before filtering.
- q: "The type of `hypotenuse` is `Double -> Double -> Double`. Which statements are true? Select all that apply."
  type: multi
  options: ["It means `Double -> (Double -> Double)`", "`hypotenuse 3` is a valid expression of type `Double -> Double`", "`hypotenuse (3, 4)` is the normal way to call it", "`map (hypotenuse 3) [4, 0]` is a list of `Double`s"]
  answer: [A, B, D]
  solution: |
    1. `->` groups to the right, so A is true.
    2. Giving one argument returns the remaining function, `Double -> Double`: B is true.
    3. C passes one tuple, which is a type error; Haskell functions are applied to arguments separated by spaces: C is false.
    4. `hypotenuse 3` is a `Double -> Double` function, and mapping it over a list of Doubles gives a list of Doubles: D is true. So **A, B and D**.
- q: "What is `take 4 (iterate (* 3) 1)`?"
  options: ["`[3,9,27,81]`", "`[1,3,9,27]`", "It never finishes, because `iterate` builds an infinite list", "`[1,3,6,9]`"]
  answer: B
  solution: |
    1. `iterate f x` is `[x, f x, f (f x), ...]`, starting with `x` itself.
    2. With `f = (* 3)` and `x = 1`: `[1, 3, 9, 27, 81, ...]`.
    3. Laziness means `take 4` only forces the first four elements: **`[1,3,9,27]`**.
    4. A forgets that `iterate` starts with `x`; C ignores laziness; D adds 3 instead of multiplying.
- q: "Why can a Haskell function of type `Int -> String` never print to the screen?"
  options: ["Haskell has no way to print", "Its type does not mention `IO`, and only `IO` actions can interact with the outside world", "Strings cannot be printed", "Printing is only allowed in GHCi"]
  answer: B
  solution: |
    1. Haskell can print, with `putStrLn` and friends, so A and D are wrong.
    2. But `putStrLn` produces a value of type `IO ()`, an action; actions run only as part of `main` (or at the GHCi prompt).
    3. A function returning `String` returns a pure string; there is no way for its body to sneak an `IO` action in, because the types would not match: **B**. C is false: `putStrLn` prints strings.
:::

## Exercises

:::exercise [easy] Predict GHCi
Write down what GHCi prints for each expression (or "type error"), then check your answers
against the solution.

```text
1.  10 `mod` 3 + 2 * 3
2.  length [1, 3 .. 11]
3.  "abc" ++ ['d', 'e']
4.  head (reverse [4, 5, 6])
5.  zip [1, 2, 3] "ab"
6.  10 / length [1, 2]
7.  sum (map (`div` 2) [1 .. 6])
8.  (not . even) 7
```

:::solution
1. `7`: `` 10 `mod` 3 `` is 1 and `2 * 3` is 6. Operators in backticks have the same kind of
   precedence as `*`, so this is `1 + 6`.
2. `6`: the list is `[1,3,5,7,9,11]`.
3. `"abcde"`: a `String` is a list of `Char`, so `++` joins them.
4. `6`: the reversed list is `[6,5,4]`.
5. `[(1,'a'),(2,'b')]`: `zip` stops at the shorter list.
6. **Type error**: `length` gives an `Int`, and `/` needs a fractional type. Fix:
   `10 / fromIntegral (length [1, 2])`, which gives `5.0`.
7. `9`: the halves are `0,1,1,2,2,3`.
8. `True`: `(not . even) 7` is `not (even 7)`.
:::
:::

:::exercise [easy] What are the types?
Give the most general type of each function (use type variables where the code does not depend
on a particular type). Check by asking GHCi with `:t` if you have it installed.

```haskell
swap (x, y) = (y, x)
twice f x = f (f x)
firstOr d []      = d
firstOr _ (x : _) = x
isZero n = n == (0 :: Int)
```

:::solution
```haskell
swap    :: (a, b) -> (b, a)
twice   :: (a -> a) -> a -> a
firstOr :: a -> [a] -> a
isZero  :: Int -> Bool
```
- `swap` never looks at the values, so they can be anything, and the result has the
  components the other way round.
- `twice` applies `f` to `x` and then to the result, so `f`'s output must be acceptable as its
  input: `a -> a`. The whole type reads "given a function from `a` to `a` and an `a`, return an `a`".
  Because of currying it is also "given a function, return a function `a -> a`".
- `firstOr` returns either the default or an element of the list, so both have the same type.
- `isZero` compares with an `Int`, which pins the type down.
:::
:::

:::exercise [medium] FizzBuzz in Haskell
Write `fizzbuzz :: Int -> String`, which returns `"Fizz"` for multiples of 3, `"Buzz"` for
multiples of 5, `"FizzBuzz"` for multiples of both, and the number as a string otherwise; then a
`main` that prints `fizzbuzz` for 1 to 15, one per line. Use guards. Then model it in Python
below, so the tests can check your logic.

```python starter
def fizzbuzz(n):
    pass

def lines_up_to(k):
    """The list of fizzbuzz strings for 1..k (Haskell: map fizzbuzz [1 .. k])."""
    pass
```

```python tests
assert fizzbuzz(3) == "Fizz" and fizzbuzz(10) == "Buzz" and fizzbuzz(30) == "FizzBuzz"
assert fizzbuzz(7) == "7"
assert lines_up_to(15)[-1] == "FizzBuzz"
assert lines_up_to(5) == ["1", "2", "Fizz", "4", "Buzz"]
assert lines_up_to(0) == []
```

:::hint
Test for 15 (both) first: guards are tried from the top, and a multiple of 15 is also a
multiple of 3. `show n` turns a number into a string. In `main`, `mapM_ (putStrLn . fizzbuzz)
[1 .. 15]` prints each line.
:::

:::solution
```haskell
fizzbuzz :: Int -> String
fizzbuzz n
  | n `mod` 15 == 0 = "FizzBuzz"
  | n `mod` 3 == 0  = "Fizz"
  | n `mod` 5 == 0  = "Buzz"
  | otherwise       = show n

main :: IO ()
main = mapM_ (putStrLn . fizzbuzz) [1 .. 15]
```

```python
def fizzbuzz(n):
    if n % 15 == 0:
        return "FizzBuzz"
    if n % 3 == 0:
        return "Fizz"
    if n % 5 == 0:
        return "Buzz"
    return str(n)

def lines_up_to(k):
    return list(map(fizzbuzz, range(1, k + 1)))
```
The Haskell keeps the pure decision (`fizzbuzz`) apart from the printing (`main`), and the types
enforce the split: `fizzbuzz` could not print even if you tried. `putStrLn . fizzbuzz` composes
"make the string" with "print a string" into one function `Int -> IO ()`.
:::
:::

:::exercise [medium] Lazy Prelude functions in Python
Model four of Haskell's lazy list functions with Python generators: `iterate(f, x)` (infinite:
`x, f(x), f(f(x)), ...`), `take(n, xs)` (the first `n` items as a **list**), `take_while(p, xs)`
and `zip_with(f, xs, ys)` (both lazy generators). They must work on infinite inputs.

```python starter
def iterate(f, x):
    pass

def take(n, xs):
    pass

def take_while(p, xs):
    pass

def zip_with(f, xs, ys):
    pass
```

```python tests
from itertools import count
assert take(5, iterate(lambda x: x * 2, 1)) == [1, 2, 4, 8, 16]
assert take(0, count()) == []
assert take(3, [7, 8]) == [7, 8], "take stops early on a short input"
assert take(4, take_while(lambda x: x < 3, count())) == [0, 1, 2]
assert take(3, zip_with(lambda a, b: a * b, count(1), count(10))) == [10, 22, 36]
assert list(zip_with(lambda a, b: a + b, [1, 2, 3], "ab" and [10, 20])) == [11, 22]
squares_below_50 = list(take_while(lambda s: s < 50, (n * n for n in count(1))))
assert squares_below_50 == [1, 4, 9, 16, 25, 36, 49]
```

:::hint
`iterate`, `take_while` and `zip_with` should be generator functions (using `yield`). `take`
must pull items one at a time with a loop or `next`, and stop after `n`: never call `list` on
an infinite input. For `zip_with`, the built-in `zip` is already lazy.
:::

:::solution
```python
def iterate(f, x):
    while True:
        yield x
        x = f(x)

def take(n, xs):
    out = []
    if n <= 0:
        return out
    for x in xs:
        out.append(x)
        if len(out) == n:
            break
    return out

def take_while(p, xs):
    for x in xs:
        if not p(x):
            return
        yield x

def zip_with(f, xs, ys):
    for x, y in zip(xs, ys):
        yield f(x, y)
```
Each generator produces one value per request, so infinite inputs are fine as long as the
consumer stops: here `take` breaks after `n` items, and `take_while` stops at the first failure.
Checking `n <= 0` *before* the loop matters: otherwise `take(0, count())` would pull one item
and then loop forever waiting for `len(out) == 0`. In Haskell all of this is automatic, because
every list is lazy.
:::
:::

:::exercise [hard] Merge sort, Haskell style
Merge sort splits a list in half, sorts each half recursively and merges the two sorted
halves. Write it in Haskell with pattern matching (`merge :: [Int] -> [Int] -> [Int]` and
`msort :: [Int] -> [Int]`, using `splitAt` and `length`). Then write the Python model in the same
pure, recursive style: no mutation of any list, no loops in `merge`.

```python starter
def merge(xs, ys):
    pass

def msort(xs):
    pass
```

```python tests
import random
assert merge([1, 4, 9], [2, 3, 10]) == [1, 2, 3, 4, 9, 10]
assert merge([], [1]) == [1] and merge([1], []) == [1]
assert msort([5, 2, 9, 1, 5, 6]) == [1, 2, 5, 5, 6, 9]
assert msort([]) == [] and msort([3]) == [3]
data = [random.randint(-50, 50) for _ in range(200)]
copy = list(data)
assert msort(data) == sorted(data)
assert data == copy, "msort must not modify its input"
```

:::hint
`merge` has three cases: either list empty (return the other), or both non-empty, in which case
the smaller head goes first, followed by merging the rest. `msort` has two base cases (empty and
one element) and a recursive case. In Python use `xs[0]` and `xs[1:]` for head and tail.
:::

:::solution
```haskell
merge :: [Int] -> [Int] -> [Int]
merge [] ys = ys
merge xs [] = xs
merge (x : xs) (y : ys)
  | x <= y    = x : merge xs (y : ys)
  | otherwise = y : merge (x : xs) ys

msort :: [Int] -> [Int]
msort []  = []
msort [x] = [x]
msort xs  = merge (msort left) (msort right)
  where
    (left, right) = splitAt (length xs `div` 2) xs
```

```python
def merge(xs, ys):
    if not xs:
        return ys
    if not ys:
        return xs
    if xs[0] <= ys[0]:
        return [xs[0]] + merge(xs[1:], ys)
    return [ys[0]] + merge(xs, ys[1:])

def msort(xs):
    if len(xs) <= 1:
        return xs
    mid = len(xs) // 2
    return merge(msort(xs[:mid]), msort(xs[mid:]))
```
The Haskell reads almost like the definition of the algorithm. `msort [x]` matches exactly
one-element lists. `where (left, right) = splitAt ...` binds two names at once by matching a
tuple pattern. Using `<=` in `merge` keeps equal elements in their original order, which makes
the sort **stable**. The Python version mirrors it line for line; it recurses as deep as the
length of its inputs in `merge`, so it is fine for a few hundred items but would hit the
recursion limit on large lists, where a Python programmer would write `merge` with a loop.
Haskell has no such limit problem here, because laziness produces the merged list one element at
a time.
:::
:::

:::exercise [hard] Infinite sequences
Using your generators (or `itertools`), write two infinite generators that follow Haskell's
lazy definitions: `hamming()`, the numbers whose only prime factors are 2, 3 and 5, in
increasing order (1, 2, 3, 4, 5, 6, 8, 9, 10, 12, ...), and `triangles()`, the triangular numbers
$1, 3, 6, 10, \ldots$ (the running sums of $1, 2, 3, \ldots$). Then explain in a comment how the
Haskell definition below of the Hamming numbers works.

```haskell
hamming :: [Integer]
hamming = 1 : merge3 (map (* 2) hamming) (map (* 3) hamming) (map (* 5) hamming)
  where
    merge3 a b c = merge a (merge b c)
    merge xxs@(x : xs) yys@(y : ys)
      | x < y     = x : merge xs yys
      | x > y     = y : merge xxs ys
      | otherwise = x : merge xs ys
```

```python starter
from itertools import islice

def hamming():
    pass

def triangles():
    pass
```

```python tests
from itertools import islice
assert list(islice(hamming(), 15)) == [1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 16, 18, 20, 24]
h = list(islice(hamming(), 1691))
assert h[-1] == 2125764000, "the 1691st Hamming number"
assert all(a < b for a, b in zip(h, h[1:])), "strictly increasing, no duplicates"
assert list(islice(triangles(), 6)) == [1, 3, 6, 10, 15, 21]
```

:::hint
For `hamming`, keep the numbers produced so far in a list and three indices `i2`, `i3`, `i5`
pointing at the next number to multiply by 2, 3 and 5. The next Hamming number is the smallest
of the three candidates; advance every index whose candidate equals it (that removes
duplicates such as $6 = 2 \cdot 3 = 3 \cdot 2$). For `triangles`, `itertools.accumulate` over
`count(1)` is a one-liner.
:::

:::solution
```python
from itertools import accumulate, count

def hamming():
    h = [1]
    i2 = i3 = i5 = 0
    yield 1
    while True:
        c2, c3, c5 = 2 * h[i2], 3 * h[i3], 5 * h[i5]
        nxt = min(c2, c3, c5)
        h.append(nxt)
        if nxt == c2:
            i2 += 1
        if nxt == c3:
            i3 += 1
        if nxt == c5:
            i5 += 1
        yield nxt

def triangles():
    return accumulate(count(1))

# How the Haskell works: every Hamming number except 1 is 2, 3 or 5 times a smaller
# Hamming number. So the list is 1 followed by the sorted, duplicate-free merge of
# the list times 2, the list times 3 and the list times 5. That is circular, but
# laziness makes it work: each element of the merged lists depends only on EARLIER
# elements of hamming, which have already been computed. The equal case of merge
# keeps one copy of a number that appears in two lists.
```
The Python version makes explicit what Haskell's laziness does automatically: the three indices
are exactly the three positions reached so far in `map (* 2) hamming`, `map (* 3) hamming` and
`map (* 5) hamming`. The pattern `xxs@(x : xs)` in the Haskell is an **as-pattern**: it names the
whole list `xxs` while also splitting it into `x` and `xs`. This is a classic problem posed by
Richard Hamming, and Edsger Dijkstra's solution is the one modelled here.
:::
:::

:::summary
- Haskell is a **pure, lazy, statically typed** functional language. GHC compiles it, GHCi runs it interactively, `:t` shows types.
- Function application is a space and binds tightest: `f x + 1` is `(f x) + 1`. Backticks turn functions into operators; brackets turn operators into functions.
- Every expression has a type, mostly **inferred**; write a **type signature** for each top-level function. Type variables make functions **polymorphic**: `fst :: (a, b) -> a`.
- `a -> b -> c` means `a -> (b -> c)`: every function is curried, so partial application and **sections** like `(+ 1)` are free.
- Lists are built from `[]` and `:`; functions on them are defined by **pattern matching** on `[]` and `(x : xs)`, with **guards** and `where` for conditions and helpers.
- `map`, `filter`, `foldr`, `foldl`, `zipWith`, `takeWhile`, `iterate`, list comprehensions, composition `.` and application `$` are all built in.
- **Lazy evaluation** computes values only when needed, so infinite lists like `[1 ..]` and `fibs` are ordinary values.
- Only `IO` actions such as `main` can interact with the world; a function whose type lacks `IO` is guaranteed pure.
:::
