---
title: "Algebraic data types and pattern matching"
minutes: 70
objectives:
  - "Define sum types, product types and records in Haskell, and model them in Python with frozen dataclasses"
  - "Use `Maybe` and `Either` to make failure part of a function's type instead of a crash or a `None` surprise"
  - "Define recursive, parameterised types such as lists, binary trees and expression trees"
  - "Write functions by pattern matching, including nested patterns, and explain exhaustiveness checking"
  - "Model a problem so that illegal states cannot be represented"
---

An online shop stores each order as a dictionary: `status` is a string, and the optional
fields `tracking` and `refund_reason` are filled in when they apply. One morning a support agent
finds a `"cancelled"` order with a tracking number, and a `"pending"` one with a refund reason.
Nothing in the code forbids these combinations, so some path through the program created them.
How do you describe data so that such nonsense **cannot even be written down**? Functional
languages answer with **algebraic data types**: you list exactly the shapes a value may take,
each carrying only the fields that make sense for it, and **pattern matching** handles each shape
in turn, with the compiler checking that you forgot none. The slogan, coined by Yaron Minsky of
the trading firm Jane Street, is *make illegal states unrepresentable*. Here is the order in
Haskell:

```haskell
data OrderStatus
  = Pending
  | Shipped String      -- the tracking number
  | Cancelled String    -- the reason
```

A pending order has no field to hold a tracking number, and a cancelled order has a reason and
nothing else. The bad states from the support desk are now impossible.

:::note About the code on this page
As in lesson 4, Haskell appears in plain boxes with GHCi's output shown underneath; the runnable
**Python** boxes model the same ideas. The Python uses the `match` statement, which needs Python
3.10 or later (the browser on this page has it).
:::

## Sum types: one of several cases

The simplest algebraic data type lists a few alternatives:

```haskell
data Colour = Red | Amber | Green
  deriving (Show, Eq)
```

This declares a new **type**, `Colour`, and three **constructors**, `Red`, `Amber` and `Green`,
which are its only values. The `|` reads "or". A type whose values are one of several
alternatives is a **sum type**. Type and constructor names start with a capital letter, variables
and functions with a lower-case one. `deriving (Show, Eq)` asks GHC to write the code that prints
and compares colours (lesson 6 explains how). Functions on a sum type have one equation per
constructor, like the equations for `[]` and `(x : xs)` in lesson 4:

```haskell
next :: Colour -> Colour
next Green = Amber
next Amber = Red
next Red   = Green

canGo :: Colour -> Bool
canGo Green = True
canGo _     = False
```

```text
ghci> next Red
Green
ghci> map next [Red, Amber, Green]
[Green,Red,Amber]
ghci> filter canGo [Red, Green, Amber, Green]
[Green,Green]
```

You have used a sum type all along: `Bool` is defined in the Prelude as `data Bool = False |
True`. Python's closest equivalent is an `Enum`, with the `match` statement doing the job of the
equations; a dotted name such as `Colour.RED` in a `case` compares with that value:

```python run
from enum import Enum

class Colour(Enum):
    RED = 1
    AMBER = 2
    GREEN = 3

def next_colour(c):
    match c:
        case Colour.GREEN:
            return Colour.AMBER
        case Colour.AMBER:
            return Colour.RED
        case Colour.RED:
            return Colour.GREEN

print([next_colour(c).name for c in Colour])
```

## Constructors with fields

Constructors can carry data. A shape is a circle with a radius, a rectangle with a width and a
height, or a triangle with three sides:

```haskell
data Shape
  = Circle Double
  | Rect Double Double
  | Triangle Double Double Double
  deriving (Show, Eq)

area :: Shape -> Double
area (Circle r)       = pi * r * r
area (Rect w h)       = w * h
area (Triangle a b c) = sqrt (s * (s - a) * (s - b) * (s - c))
  where
    s = (a + b + c) / 2
```

```text
ghci> area (Rect 3 4)
12.0
ghci> area (Triangle 3 4 5)
6.0
ghci> map area [Circle 1, Rect 2 3]
[3.141592653589793,6.0]
ghci> :t Rect
Rect :: Double -> Double -> Shape
```

The pattern `(Rect w h)` checks that the shape was built with `Rect` and **destructures** it,
naming the fields `w` and `h`. The triangle uses Heron's formula; its `where` belongs to that
equation alone. And a constructor is an ordinary function: `Rect` takes two `Double`s and returns
a `Shape`, so you can `map` it or partially apply it.

A constructor with several fields bundles values together, like a tuple: it is a **product
type**. Most real types are **sums of products**: several alternatives, each holding a few fields.

### Why "algebraic"?

Count the values. A pair `(Bool, Colour)` has one value per *combination*, $2 \times 3 = 6$:
products multiply. A type that holds a `Bool` *or* a `Colour` has $2 + 3 = 5$: sums add. Hence
the name, and a design tool: the hook's dictionary (three status strings, two optional fields)
allowed $3 \times 2 \times 2 = 12$ combinations, of which only the 3 that `OrderStatus` keeps made
sense.

| Type | Number of values |
|---|---|
| `Bool` | 2 |
| `Colour` | 3 |
| `(Bool, Colour)` | $2 \times 3 = 6$ |
| `data T = A Bool \| B Colour` | $2 + 3 = 5$ |
| `data U = C \| D Bool Bool` | $1 + 2 \times 2 = 5$ |

### Records

When a constructor has many fields, positions get hard to remember. **Record syntax** names them:

```haskell
data Person = Person { name :: String, age :: Int }
  deriving (Show, Eq)
```

```text
ghci> let ada = Person { name = "Ada", age = 36 }
ghci> ada
Person {name = "Ada", age = 36}
ghci> age ada
36
ghci> ada { age = 37 }
Person {name = "Ada", age = 37}
ghci> ada
Person {name = "Ada", age = 36}
```

Each field name is also a function that extracts it (`age ada`). The **record update** `ada {
age = 37 }` builds a new record, like `dataclasses.replace` in lesson 1. The type and its
constructor may share the name `Person`, because types and constructors live in separate
namespaces.

### The Python model

In Python, model each constructor as a frozen dataclass and use `match` with **class
patterns**: `case Rect(w, h)` checks for a `Rect` and binds its two fields, like the Haskell
equation:

```python run
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Circle:
    r: float

@dataclass(frozen=True)
class Rect:
    w: float
    h: float

@dataclass(frozen=True)
class Triangle:
    a: float
    b: float
    c: float

Shape = Circle | Rect | Triangle      # a type alias, for documentation and type checkers

def area(shape):
    match shape:
        case Circle(r):
            return math.pi * r * r
        case Rect(w, h):
            return w * h
        case Triangle(a, b, c):
            s = (a + b + c) / 2
            return math.sqrt(s * (s - a) * (s - b) * (s - c))
        case _:
            raise TypeError(f"not a shape: {shape!r}")

print(area(Rect(3, 4)), area(Triangle(3, 4, 5)), [round(area(s), 3) for s in [Circle(1), Rect(2, 3)]])
print(Rect(3, 4) == Rect(3, 4), Rect(3, 4))
```

Dataclasses generate the `__match_args__` attribute that gives `match` the order of the fields.
The final `case _` is there because Python, unlike Haskell, cannot tell you when you have
forgotten a case (more on that below).

## Maybe and Either: failure as a value

Lesson 4 warned that `head []` crashes. The functional fix is not to crash, but to say in the
*type* that there might be no answer. The Prelude defines

```haskell
data Maybe a = Nothing | Just a
```

A `Maybe Int` is either `Nothing` or `Just` an `Int`. The lower-case `a` is a **type parameter**:
`Maybe` on its own is not a type but a **type constructor**, a function from types to types, and
`Maybe Int`, `Maybe String` and `Maybe [Bool]` are all types. A safe `head` returns a `Maybe`:

```haskell
safeHead :: [a] -> Maybe a
safeHead []      = Nothing
safeHead (x : _) = Just x
```

```text
ghci> safeHead [3, 1, 4]
Just 3
ghci> safeHead ""
Nothing
ghci> lookup "bob" [("ann", 31), ("bob", 27)]
Just 27
ghci> lookup "cy" [("ann", 31), ("bob", 27)]
Nothing
```

The Prelude's `lookup` searches a list of key-value pairs. Now the caller *cannot* forget the
missing case: a `Maybe Int` is not an `Int`, so `lookup "cy" table + 1` is a type error. You must
take the value apart, usually with a **`case` expression**, which pattern matches inside an
expression:

```haskell
describeAge :: String -> [(String, Int)] -> String
describeAge who table =
  case lookup who table of
    Nothing -> who ++ " is not in the table"
    Just a  -> who ++ " is " ++ show a
```

For common cases there are helpers: `maybe 0 (* 2) m` applies `(* 2)` inside a `Just` and returns
`0` for `Nothing`, and `fromMaybe 0 m` (from the module `Data.Maybe`) unwraps with a default.

In Python, nothing stops you writing `table.get("cy") + 1`, which fails at run time, perhaps far
from where the `None` came from. Tony Hoare, who introduced null references in ALGOL W in 1965,
later called them his "billion-dollar mistake". With `Maybe`, absence has a different type, and
the type checker makes you deal with it.

When you want to say *why* something failed, use `Either`:

```haskell
data Either a b = Left a | Right b

safeDiv :: Int -> Int -> Either String Int
safeDiv _ 0 = Left "division by zero"
safeDiv x y = Right (x `div` y)
```

```text
ghci> safeDiv 7 2
Right 3
ghci> safeDiv 7 0
Left "division by zero"
```

By convention `Left` carries the error and `Right` the result (the "right" answer). Unlike an
exception, an `Either` is a value you can store or pass on; you decide what to do about an error
when you pattern match. Here is a Python model of `Maybe`. A real `Nothing` class, rather than
`None`, keeps it faithful: `Just(Nothing())` stays different from `Nothing()`.

```python run
from dataclasses import dataclass

@dataclass(frozen=True)
class Just:
    value: object

@dataclass(frozen=True)
class Nothing:
    pass

def safe_head(xs):
    return Just(xs[0]) if xs else Nothing()

def lookup(key, pairs):
    for k, v in pairs:
        if k == key:
            return Just(v)
    return Nothing()

def describe_age(who, table):
    match lookup(who, table):
        case Nothing():
            return f"{who} is not in the table"
        case Just(a):
            return f"{who} is {a}"

table = [("ann", 31), ("bob", 27)]
print(safe_head([3, 1, 4]), safe_head([]))
print(describe_age("bob", table), "|", describe_age("cy", table))
print(Just(Nothing()) == Nothing())
```

## Recursive and parameterised types

A constructor's fields may mention the type being defined. That is how every recursive
structure from lesson 3 is described. Haskell's list is, in effect,

```haskell
data List a = Nil | Cons a (List a)
```

a list is empty, or an element followed by a list (the built-in version just spells `Nil` as `[]`
and `Cons` as `:`). A binary tree is empty, or a node with a left subtree, a value and a right
subtree:

```haskell
data Tree a = Leaf | Node (Tree a) a (Tree a)
  deriving Show
```

In lesson 3 a tree was `None` or a tuple `(left, value, right)`. The structure is the same, but
now it has a checked type: `Node Leaf 'x' Leaf` is a `Tree Char`, and `Node Leaf 1 'x'` is
rejected. Functions have one equation per constructor and recurse where the type recurses, and
every such type has a fold:

```haskell
size :: Tree a -> Int
size Leaf         = 0
size (Node l _ r) = size l + 1 + size r

foldTree :: (b -> a -> b -> b) -> b -> Tree a -> b
foldTree _ z Leaf         = z
foldTree f z (Node l v r) = f (foldTree f z l) v (foldTree f z r)

height :: Tree a -> Int
height = foldTree (\l _ r -> 1 + max l r) 0
```

:::example A binary search tree
**Problem.** Implement a set of numbers as a binary search tree: `insert`, `member` and
`toList` (which should return the elements in increasing order), and build a tree from a list.
No tree may ever be modified.

**Plan.** In a search tree, smaller values go left and larger ones right. `insert` walks down,
choosing a side by comparing, and rebuilds only the nodes on its path; untouched subtrees are
shared with the old tree (lesson 1's **structural sharing**). `member` walks the same way,
`toList` is an in-order traversal, and building from a list is a fold.

**Solution.**

1. `insert` has one equation for `Leaf` (make a node) and one for `Node`, with guards to pick a
   side. If the value is already there, return the tree unchanged.
2. `member` mirrors `insert`.
3. `toList` puts the left subtree's list, the value and the right subtree's list together.
4. `fromList` folds `insert` over the list, starting from `Leaf`.

```haskell
insert :: Int -> Tree Int -> Tree Int
insert x Leaf = Node Leaf x Leaf
insert x t@(Node l v r)
  | x < v     = Node (insert x l) v r
  | x > v     = Node l v (insert x r)
  | otherwise = t

member :: Int -> Tree Int -> Bool
member _ Leaf = False
member x (Node l v r)
  | x < v     = member x l
  | x > v     = member x r
  | otherwise = True

toList :: Tree Int -> [Int]
toList Leaf         = []
toList (Node l v r) = toList l ++ [v] ++ toList r

fromList :: [Int] -> Tree Int
fromList = foldl (\t x -> insert x t) Leaf
```

```text
ghci> fromList [2, 1, 3]
Node (Node Leaf 1 Leaf) 2 (Node Leaf 3 Leaf)
ghci> toList (fromList [5, 3, 8, 1, 9, 3])
[1,3,5,8,9]
ghci> member 8 (fromList [5, 3, 8]) && not (member 4 (fromList [5, 3, 8]))
True
```

The pattern `t@(Node l v r)` is an **as-pattern**: it names the whole tree `t` and also its
parts, so the last guard can return `t` itself rather than rebuilding it.

**Check.** The Python model, with one dataclass per constructor, gives the same results, and the
old tree is untouched after an insert:

```python run
from dataclasses import dataclass
from functools import reduce

@dataclass(frozen=True)
class Leaf:
    pass

@dataclass(frozen=True)
class Node:
    left: object
    value: int
    right: object

def insert(x, t):
    match t:
        case Leaf():
            return Node(Leaf(), x, Leaf())
        case Node(l, v, r) if x < v:
            return Node(insert(x, l), v, r)
        case Node(l, v, r) if x > v:
            return Node(l, v, insert(x, r))
        case _:
            return t

def member(x, t):
    match t:
        case Leaf():
            return False
        case Node(l, v, r):
            return member(x, l) if x < v else member(x, r) if x > v else True

def to_list(t):
    match t:
        case Leaf():
            return []
        case Node(l, v, r):
            return to_list(l) + [v] + to_list(r)

def from_list(xs):
    return reduce(lambda t, x: insert(x, t), xs, Leaf())

t = from_list([5, 3, 8, 1, 9, 3])
t2 = insert(4, t)
print(to_list(t), to_list(t2))
print(member(8, t), member(4, t), member(4, t2))
print(t.right is t2.right, "<- the right subtree is shared, not copied")
```

Inserting 4 rebuilt only the path down the left side, so both trees share the same right
subtree, which is safe because nothing can change it.
:::

## Pattern matching in depth

You have now seen most kinds of pattern. Here they are together:

| Pattern | Matches | Binds |
|---|---|---|
| `x` (a variable) | anything | `x` to the value |
| `_` (wildcard) | anything | nothing |
| `0`, `'a'`, `"yes"` (a literal) | that exact value | nothing |
| `Red`, `Nothing`, `Leaf` | that constructor | nothing |
| `Just x`, `Rect w h` | that constructor | its fields |
| `(a, b)` | a pair | both parts |
| `[]`, `[x]`, `(x : y : rest)` | empty list, one-element list, two or more | the parts named |
| `t@(Node l v r)` | a `Node` | the whole as `t`, and the parts |
| `Just (Rect w h)` (nested) | a `Just` holding a `Rect` | `w` and `h` |

Patterns **nest**: any field of a constructor pattern can itself be a pattern, so one equation
recognises a whole shape of data. Three rules that tidy arithmetic expressions (`Expr` is defined
in the next section):

```haskell
tidy :: Expr -> Expr
tidy (Neg (Neg e))     = e           -- --e is e
tidy (Add e (Lit 0))   = e           -- e + 0 is e
tidy (Mul _ (Lit 0))   = Lit 0       -- e * 0 is 0
tidy e                 = e           -- anything else: leave it
```

### Order matters

Equations are tried top to bottom, and the **first** whose pattern matches (and guard holds)
wins, so specific patterns go before general ones. Placed first, the catch-all `tidy e` would
swallow everything; GHC warns that the later equations are redundant.

### Exhaustiveness

Suppose you add a `Square Double` constructor to `Shape` and forget to update `area`. Then
`area (Square 2)` stops the program with "Non-exhaustive patterns in function area". But you need
not wait until run time: with warnings on (`ghc -Wall`, or `:set -Wall` in GHCi), GHC checks
every pattern match as it compiles:

```text
Shapes.hs:12:1: warning: [-Wincomplete-patterns]
    Pattern match(es) are non-exhaustive
    In an equation for 'area': Patterns of type 'Shape' not matched: Square _
```

(The exact wording varies between GHC versions.) This **exhaustiveness checking** is one of
the most valuable things a type system does: add a constructor, recompile, and you get a to-do
list of every function that needs a new case. Many teams make these warnings errors (`-Werror`).

Python's `match` does no such checking: if no case matches, it does nothing, and the function
silently returns `None`. Hence the `case _: raise TypeError(...)` in the models on this page. The
type checkers mypy and pyright can check exhaustiveness if you annotate the types and end with
`case _: assert_never(x)` (`assert_never` is in the `typing` module).

### Python's capture-pattern trap

In a Python `case`, a **bare name** is a capture pattern: it matches anything and binds it. Only
dotted names (`Colour.RED`) and literals (`"R"`, `0`) are compared with `==`. So this is wrong:

```python run
RED = "red"

def is_red(colour):
    match colour:
        case RED:            # NOT a comparison: matches anything and rebinds RED
            return True
    return False

print(is_red("red"), is_red("green"), "<- both True: the bug")
```

Python rejects such a pattern if another `case` follows it, but a lone `case RED:` runs without
complaint. Write `case "red":` or use an `Enum` member.

## Expression trees

An arithmetic expression such as $(2 + 3) \times -4$ is a tree: the multiplication is the root,
with the addition and the negation as children. A recursive sum type describes it exactly, and it
is the type at the heart of this module's project.

:::example Evaluating and printing expressions
**Problem.** Define a type for arithmetic expressions built from integer literals, addition,
multiplication and negation. Write `eval`, which computes the value, and `render`, which turns
an expression into a fully bracketed string.

**Plan.** One constructor per kind of expression, with sub-expressions as fields. Each function
has one equation per constructor and recurses into the sub-expressions.

**Solution.**

1. The type has four constructors; `Lit` holds an `Int`, the others hold sub-expressions.
2. `eval` replaces each constructor by the matching arithmetic.
3. `render` replaces each constructor by the matching piece of text.

```haskell
data Expr
  = Lit Int
  | Add Expr Expr
  | Mul Expr Expr
  | Neg Expr
  deriving Show

eval :: Expr -> Int
eval (Lit n)   = n
eval (Add a b) = eval a + eval b
eval (Mul a b) = eval a * eval b
eval (Neg a)   = negate (eval a)

render :: Expr -> String
render (Lit n)   = show n
render (Add a b) = "(" ++ render a ++ " + " ++ render b ++ ")"
render (Mul a b) = "(" ++ render a ++ " * " ++ render b ++ ")"
render (Neg a)   = "-" ++ render a
```

```text
ghci> let e = Mul (Add (Lit 2) (Lit 3)) (Neg (Lit 4))
ghci> eval e
-20
ghci> render e
"((2 + 3) * -4)"
ghci> e
Mul (Add (Lit 2) (Lit 3)) (Neg (Lit 4))
```

**Check.** $(2 + 3) \times (-4) = -20$. `eval` and `render` have the same shape: both are folds
over `Expr`, differing only in what replaces each constructor. The Python model makes that
explicit:

```python run
from dataclasses import dataclass

@dataclass(frozen=True)
class Lit:
    n: int

@dataclass(frozen=True)
class Add:
    a: object
    b: object

@dataclass(frozen=True)
class Mul:
    a: object
    b: object

@dataclass(frozen=True)
class Neg:
    a: object

def fold_expr(lit, add, mul, neg, e):
    go = lambda x: fold_expr(lit, add, mul, neg, x)
    match e:
        case Lit(n):
            return lit(n)
        case Add(a, b):
            return add(go(a), go(b))
        case Mul(a, b):
            return mul(go(a), go(b))
        case Neg(a):
            return neg(go(a))
        case _:
            raise TypeError(f"not an expression: {e!r}")

def evaluate(e):
    return fold_expr(lambda n: n, lambda x, y: x + y, lambda x, y: x * y, lambda x: -x, e)

def render(e):
    return fold_expr(str, lambda x, y: f"({x} + {y})", lambda x, y: f"({x} * {y})",
                     lambda x: "-" + x, e)

e = Mul(Add(Lit(2), Lit(3)), Neg(Lit(4)))
print(evaluate(e), render(e))
print(fold_expr(lambda n: 1, lambda x, y: x + y + 1, lambda x, y: x + y + 1, lambda x: x + 1, e),
      "nodes in the tree")
```
:::

With division, `eval` would have to return a `Maybe Int`, and adding two sub-results would mean
unpacking two `Maybe`s first. That gets clumsy fast; lesson 6 shows the elegant way out.

:::warning Common mistakes
1. **Confusing the type with a constructor.** In `data Shape = Circle Double | ...`, `Shape` is
   the type and `Circle` builds values. `area :: Circle -> Double` is an error: `Circle` is not a
   type. (A type and a constructor *may* share a name, as in `Person`, which adds to the
   confusion.)
2. **Forgetting brackets around constructor patterns.** `area Rect w h = w * h` defines a
   three-argument function; you need `area (Rect w h)`. The same goes for `(x : xs)` and
   `(Just x)`.
3. **A catch-all equation first.** `f _ = ...` placed before more specific equations swallows
   every value. Specific patterns go first.
4. **Ignoring incomplete-pattern warnings.** They are bugs waiting for the right input. Compile
   with `-Wall` and fix every warning.
5. **Treating `Maybe Int` as an `Int`.** `lookup k table + 1` is a type error. Unpack with `case`,
   `maybe` or `fromMaybe`, and think about what the missing case should mean.
6. **Python pitfalls.** `case RED:` captures, it does not compare; and a `match` with no
   matching case carries on silently, so end with `case _: raise TypeError(...)`.
:::

:::quiz Quick check
- q: "How many different values does the type `data Pair = P Bool Colour | Q Bool` have, where `Colour` has 3 values?"
  options: ["5", "6", "8", "12"]
  answer: C
  solution: |
    1. `P Bool Colour` is a product: $2 \times 3 = 6$ values.
    2. `Q Bool` has 2 values.
    3. The two constructors are alternatives, so the counts add: $6 + 2 = 8$, answer **C**.
    4. A adds everything ($2 + 3$); B forgets the `Q` case; D multiplies the alternatives together instead of adding them.
- q: "With the definitions below, what is `f (Just [])`?"
  code: |
    f :: Maybe [Int] -> String
    f Nothing        = "none"
    f (Just [])      = "empty"
    f (Just (x : _)) = "starts with " ++ show x
  lang: haskell
  options: ["`\"none\"`", "`\"empty\"`", "A run-time error, because the list has no first element", "`\"starts with 0\"`"]
  answer: B
  solution: |
    1. The first equation needs `Nothing`; the value is a `Just`, so it fails.
    2. The second needs `Just` holding an empty list: it matches, giving **`"empty"`** (B).
    3. The third equation is never tried, so nothing asks for a first element; C would only happen if the empty case were missing. A and D do not match the value.
- q: "Which statements about exhaustiveness are true? Select all that apply."
  type: multi
  options: ["GHC with `-Wall` warns when a function's patterns miss a constructor", "A Haskell function with a missing case fails at run time if called on that case", "Python's `match` raises an error when no case matches", "Adding a constructor to a type makes GHC flag every function that does not handle it, when warnings are on"]
  answer: [A, B, D]
  solution: |
    1. A is true: the `-Wincomplete-patterns` warning is part of `-Wall`.
    2. B is true: without the warning (or if it is ignored) the program stops with "Non-exhaustive patterns" when the missing case actually occurs.
    3. C is false: a Python `match` with no matching case simply does nothing, which is why the lesson adds `case _: raise ...`.
    4. D is true, and it is the main practical benefit: the warnings form a to-do list. So **A, B and D**.
:::

## Exercises

:::exercise [easy] Count the values
How many values does each type have? `Colour` has 3 values and `Bool` has 2. Write the
arithmetic, not just the answer.

```haskell
data Suit = Hearts | Diamonds | Clubs | Spades
data Card = Card Rank Suit          -- where Rank has 13 values
data Answer = Yes | No | Unsure Bool
type T1 = Maybe Bool
type T2 = Either Colour (Bool, Bool)
type T3 = Maybe (Maybe Colour)
```

(A `type` declaration just gives a new name to an existing type.) Finally, the order record in
the hook had a status string with 3 possible values and two optional fields. Explain in one
sentence why the data type `OrderStatus` is a better model.

:::solution
- `Suit`: 4 constructors with no fields, so **4**.
- `Card`: $13 \times 4 =$ **52**, a pack of cards.
- `Answer`: $1 + 1 + 2 =$ **4** (`Yes`, `No`, `Unsure True`, `Unsure False`).
- `T1 = Maybe Bool`: `Nothing` plus `Just` of each `Bool`, $1 + 2 =$ **3**.
- `T2`: $3 + 2 \times 2 =$ **7**.
- `T3`: each `Maybe` adds one value: $1 + (1 + 3) =$ **5**.

`OrderStatus` has exactly the 3 shapes that make sense, whereas the dictionary allowed 12
combinations, most of them meaningless. Counting values shows how many illegal states a design
lets in.
:::
:::

:::exercise [easy] Shapes in Python
Using the `Circle`, `Rect` and `Triangle` dataclasses from the lesson, write `perimeter(shape)`
and `scale(k, shape)`, which returns a new shape with every length multiplied by `k`. Use
`match` with class patterns, and raise `TypeError` for anything that is not a shape.

```python starter
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Circle:
    r: float

@dataclass(frozen=True)
class Rect:
    w: float
    h: float

@dataclass(frozen=True)
class Triangle:
    a: float
    b: float
    c: float

def perimeter(shape):
    pass

def scale(k, shape):
    pass
```

```python tests
import math
assert math.isclose(perimeter(Circle(1)), 2 * math.pi)
assert perimeter(Rect(3, 4)) == 14
assert perimeter(Triangle(3, 4, 5)) == 12
assert scale(2, Rect(3, 4)) == Rect(6, 8)
assert scale(3, Circle(1)) == Circle(3)
assert scale(0.5, Triangle(2, 4, 4)) == Triangle(1, 2, 2)
r = Rect(1, 2)
assert scale(10, r) == Rect(10, 20) and r == Rect(1, 2), "scale must not change its input"
try:
    perimeter("square")
    assert False, "perimeter should raise TypeError for a non-shape"
except TypeError:
    pass
```

:::solution
```python
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Circle:
    r: float

@dataclass(frozen=True)
class Rect:
    w: float
    h: float

@dataclass(frozen=True)
class Triangle:
    a: float
    b: float
    c: float

def perimeter(shape):
    match shape:
        case Circle(r):
            return 2 * math.pi * r
        case Rect(w, h):
            return 2 * (w + h)
        case Triangle(a, b, c):
            return a + b + c
        case _:
            raise TypeError(f"not a shape: {shape!r}")

def scale(k, shape):
    match shape:
        case Circle(r):
            return Circle(k * r)
        case Rect(w, h):
            return Rect(k * w, k * h)
        case Triangle(a, b, c):
            return Triangle(k * a, k * b, k * c)
        case _:
            raise TypeError(f"not a shape: {shape!r}")
```
The Haskell is the same shape, one equation per constructor:

```haskell
scale :: Double -> Shape -> Shape
scale k (Circle r)       = Circle (k * r)
scale k (Rect w h)       = Rect (k * w) (k * h)
scale k (Triangle a b c) = Triangle (k * a) (k * b) (k * c)
```
Each case mentions only the fields that shape has, and with frozen dataclasses `scale` can only
build a new shape.
:::
:::

:::exercise [medium] Working with Maybe
Using the `Just` and `Nothing` model from the lesson, write:

- `safe_div(x, y)`: `Just(x // y)`, or `Nothing()` when `y` is 0;
- `from_maybe(default, m)`: the value inside a `Just`, or `default` for `Nothing` (Haskell's
  `fromMaybe`);
- `average(xs)`: `Just` the mean of a list of numbers, or `Nothing()` for an empty list;
- `first_where(p, xs)`: `Just` the first element satisfying `p`, or `Nothing()` (Haskell's
  `find`, from `Data.List`).

Use `match` in `from_maybe`.

```python starter
from dataclasses import dataclass

@dataclass(frozen=True)
class Just:
    value: object

@dataclass(frozen=True)
class Nothing:
    pass

def safe_div(x, y):
    pass

def from_maybe(default, m):
    pass

def average(xs):
    pass

def first_where(p, xs):
    pass
```

```python tests
assert safe_div(7, 2) == Just(3) and safe_div(7, 0) == Nothing()
assert from_maybe(0, Just(5)) == 5 and from_maybe(0, Nothing()) == 0
assert from_maybe("x", Just(None)) is None, "Just(None) holds a value: None"
assert average([1, 2, 3, 6]) == Just(3.0) and average([]) == Nothing()
assert first_where(lambda n: n > 3, [1, 5, 2, 7]) == Just(5)
assert first_where(lambda n: n > 9, [1, 5]) == Nothing()
assert first_where(lambda n: n == 0, [0, 1]) == Just(0), "a falsy element is still found"
assert from_maybe(-1, first_where(lambda s: s.startswith("b"), ["ant", "bee"])) == "bee"
```

:::hint
`from_maybe` needs two cases: `case Just(v): return v` and `case Nothing(): return default`.
In `first_where`, return as soon as you find a match; do not test the found value for
truthiness, because `0` is a perfectly good answer.
:::

:::solution
```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Just:
    value: object

@dataclass(frozen=True)
class Nothing:
    pass

def safe_div(x, y):
    return Nothing() if y == 0 else Just(x // y)

def from_maybe(default, m):
    match m:
        case Just(v):
            return v
        case Nothing():
            return default
        case _:
            raise TypeError(f"not a Maybe: {m!r}")

def average(xs):
    return Just(sum(xs) / len(xs)) if xs else Nothing()

def first_where(p, xs):
    for x in xs:
        if p(x):
            return Just(x)
    return Nothing()
```
In Haskell:

```haskell
average :: [Double] -> Maybe Double
average [] = Nothing
average xs = Just (sum xs / fromIntegral (length xs))

firstWhere :: (a -> Bool) -> [a] -> Maybe a
firstWhere _ [] = Nothing
firstWhere p (x : xs)
  | p x       = Just x
  | otherwise = firstWhere p xs
```
The `Just(None)` test shows why the model has a separate `Nothing` class: "found `None`" and
"found nothing" are different answers. The test with `0` catches the bug of testing a found value
for truthiness.
:::
:::

:::exercise [medium] Tree functions
Using the `Leaf` and `Node` dataclasses from the binary search tree example, write
`fold_tree(node, z, t)` (replace `Leaf()` by `z` and each `Node(l, v, r)` by `node(l_result, v,
r_result)`), then define `size`, `height`, `total` and `mirror` (swap left and right everywhere)
**using `fold_tree`**, with no other recursion.

```python starter
from dataclasses import dataclass

@dataclass(frozen=True)
class Leaf:
    pass

@dataclass(frozen=True)
class Node:
    left: object
    value: object
    right: object

def fold_tree(node, z, t):
    pass

def size(t):
    pass

def height(t):
    pass

def total(t):
    pass

def mirror(t):
    pass
```

```python tests
L = Leaf()
t = Node(Node(Node(L, 1, L), 3, L), 5, Node(Node(L, 7, L), 8, Node(L, 9, L)))
assert size(t) == 6 and size(L) == 0
assert height(t) == 3 and height(L) == 0
assert total(t) == 33
m = mirror(t)
assert m == Node(Node(Node(L, 9, L), 8, Node(L, 7, L)), 5, Node(L, 3, Node(L, 1, L)))
assert mirror(m) == t, "mirroring twice gives the original"
assert fold_tree(lambda l, v, r: l + [v] + r, [], t) == [1, 3, 5, 7, 8, 9]
```

:::hint
`fold_tree` has two cases, `Leaf()` and `Node(l, v, r)`; in the second, fold both subtrees and
pass the results with `v` to `node`. For `mirror`, the "result" for each subtree is its mirrored
tree, so `node` builds `Node(r_result, v, l_result)`, and `z` is `Leaf()`.
:::

:::solution
```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Leaf:
    pass

@dataclass(frozen=True)
class Node:
    left: object
    value: object
    right: object

def fold_tree(node, z, t):
    match t:
        case Leaf():
            return z
        case Node(l, v, r):
            return node(fold_tree(node, z, l), v, fold_tree(node, z, r))
        case _:
            raise TypeError(f"not a tree: {t!r}")

def size(t):
    return fold_tree(lambda l, v, r: l + 1 + r, 0, t)

def height(t):
    return fold_tree(lambda l, v, r: 1 + max(l, r), 0, t)

def total(t):
    return fold_tree(lambda l, v, r: l + v + r, 0, t)

def mirror(t):
    return fold_tree(lambda l, v, r: Node(r, v, l), Leaf(), t)
```
In Haskell, with `foldTree` from the lesson:

```haskell
mirror :: Tree a -> Tree a
mirror = foldTree (\l v r -> Node r v l) Leaf
```
In `mirror` the fold's result is itself a tree. Folding with the constructors themselves,
`fold_tree(Node, Leaf(), t)`, rebuilds a copy of `t` (lesson 3's "replace the constructors");
`mirror` plugs the subtrees in the other way round.
:::
:::

:::exercise [hard] Symbolic differentiation
Computer algebra systems represent formulas as trees. Using `Const(n)`, `X()` (the variable
$x$), `Add(a, b)` and `Mul(a, b)`, write:

- `evaluate(e, x)`, the value of `e` at a number `x`;
- **smart constructors** `add(a, b)` and `mul(a, b)`, which build an `Add` or `Mul` but simplify
  the obvious cases: $0 + e = e + 0 = e$; $0 \cdot e = e \cdot 0 = 0$; $1 \cdot e = e \cdot 1 =
  e$; and two constants are combined into one constant;
- `deriv(e)`, the derivative with respect to $x$, using the rules $c' = 0$, $x' = 1$,
  $(a + b)' = a' + b'$ and $(a b)' = a' b + a b'$, built **with the smart constructors** so the
  result stays small.

```python starter
from dataclasses import dataclass

@dataclass(frozen=True)
class Const:
    n: float

@dataclass(frozen=True)
class X:
    pass

@dataclass(frozen=True)
class Add:
    a: object
    b: object

@dataclass(frozen=True)
class Mul:
    a: object
    b: object

def evaluate(e, x):
    pass

def add(a, b):
    pass

def mul(a, b):
    pass

def deriv(e):
    pass
```

```python tests
x = X()
assert evaluate(Add(Mul(Const(3), x), Const(1)), 2) == 7
assert add(Const(0), x) == x and add(x, Const(0)) == x
assert add(Const(2), Const(5)) == Const(7)
assert mul(Const(0), x) == Const(0) and mul(x, Const(1)) == x and mul(Const(2), Const(3)) == Const(6)
assert add(x, x) == Add(x, x), "only the listed simplifications"
assert deriv(Const(5)) == Const(0)
assert deriv(x) == Const(1)
assert deriv(Mul(Const(3), x)) == Const(3)
assert deriv(Mul(x, x)) == Add(x, x)
# d/dx (x^3 + 2x) = 3x^2 + 2; check numerically at several points
f = Add(Mul(x, Mul(x, x)), Mul(Const(2), x))
for v in [-2, 0, 1, 3.5]:
    assert abs(evaluate(deriv(f), v) - (3 * v * v + 2)) < 1e-9
```

:::hint
`evaluate` and `deriv` have one `case` per constructor. In `add`, match on the *pair* of
arguments: `match (a, b):` with cases like `case (Const(0), _): return b` and `case (Const(m),
Const(n)): return Const(m + n)`, and a final `case _: return Add(a, b)`. Order matters: check the
zero and one cases before the constant-folding case. In `deriv`, the product rule is
`add(mul(deriv(a), b), mul(a, deriv(b)))`.
:::

:::solution
```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Const:
    n: float

@dataclass(frozen=True)
class X:
    pass

@dataclass(frozen=True)
class Add:
    a: object
    b: object

@dataclass(frozen=True)
class Mul:
    a: object
    b: object

def evaluate(e, x):
    match e:
        case Const(n):
            return n
        case X():
            return x
        case Add(a, b):
            return evaluate(a, x) + evaluate(b, x)
        case Mul(a, b):
            return evaluate(a, x) * evaluate(b, x)
        case _:
            raise TypeError(f"not an expression: {e!r}")

def add(a, b):
    match (a, b):
        case (Const(0), _):
            return b
        case (_, Const(0)):
            return a
        case (Const(m), Const(n)):
            return Const(m + n)
        case _:
            return Add(a, b)

def mul(a, b):
    match (a, b):
        case (Const(0), _) | (_, Const(0)):
            return Const(0)
        case (Const(1), _):
            return b
        case (_, Const(1)):
            return a
        case (Const(m), Const(n)):
            return Const(m * n)
        case _:
            return Mul(a, b)

def deriv(e):
    match e:
        case Const(_):
            return Const(0)
        case X():
            return Const(1)
        case Add(a, b):
            return add(deriv(a), deriv(b))
        case Mul(a, b):
            return add(mul(deriv(a), b), mul(a, deriv(b)))
        case _:
            raise TypeError(f"not an expression: {e!r}")
```
In Haskell, with `data E = Const Double | X | Add E E | Mul E E`, the smart constructors are
equations with nested patterns, specific ones first:

```haskell
add :: E -> E -> E
add (Const 0) b         = b
add a (Const 0)         = a
add (Const m) (Const n) = Const (m + n)
add a b                 = Add a b

mul :: E -> E -> E
mul (Const 0) _         = Const 0
mul _ (Const 0)         = Const 0
mul (Const 1) b         = b
mul a (Const 1)         = a
mul (Const m) (Const n) = Const (m * n)
mul a b                 = Mul a b

deriv :: E -> E
deriv (Const _) = Const 0
deriv X         = Const 1
deriv (Add a b) = add (deriv a) (deriv b)
deriv (Mul a b) = add (mul (deriv a) b) (mul a (deriv b))
```
Without the smart constructors, `deriv(Mul(Const(3), x))` would be
`Add(Mul(Const(0), X()), Mul(Const(3), Const(1)))`; with them it is `Const(3)`. A **smart
constructor** builds a value while enforcing a tidiness rule. `case (Const(0), _) | (_,
Const(0))` is an **or-pattern**, and `Const(0)` also matches `Const(0.0)`, because literals
compare with `==`. This is the classic example from Abelson and Sussman's *Structure and
Interpretation of Computer Programs* (section 2.3.2), and the seed of this module's project.
:::
:::

:::exercise [hard] Red-black trees by pattern matching
A plain search tree becomes a long chain if you insert 1, 2, 3, ... in order. A **red-black
tree** colours each node red or black and keeps two rules: no red node has a red child, and every
path from the root to a leaf passes the same number of black nodes, which keeps it roughly
balanced. Chris Okasaki's paper *Red-Black Trees in a Functional Setting* (1999) showed that
insertion needs one function, `balance`, with four nested patterns:

```haskell
data Colour = R | B
data RB a = E | T Colour (RB a) a (RB a)

insert :: Ord a => a -> RB a -> RB a
insert x s = blacken (ins s)
  where
    ins E = T R E x E
    ins t@(T c a y b)
      | x < y     = balance c (ins a) y b
      | x > y     = balance c a y (ins b)
      | otherwise = t
    blacken (T _ a y b) = T B a y b
    blacken E           = E

balance :: Colour -> RB a -> a -> RB a -> RB a
balance B (T R (T R a x b) y c) z d = T R (T B a x b) y (T B c z d)
balance B (T R a x (T R b y c)) z d = T R (T B a x b) y (T B c z d)
balance B a x (T R (T R b y c) z d) = T R (T B a x b) y (T B c z d)
balance B a x (T R b y (T R c z d)) = T R (T B a x b) y (T B c z d)
balance c a x b                     = T c a x b
```

Translate it into Python. Use `E()` for the empty tree, `T(colour, left, value, right)` for a
node, and the strings `"R"` and `"B"` for colours. Write `balance(c, l, v, r)`, `insert(x, t)`
and `to_list(t)`.

```python starter
from dataclasses import dataclass

@dataclass(frozen=True)
class E:
    pass

@dataclass(frozen=True)
class T:
    colour: str
    left: object
    value: object
    right: object

def balance(c, l, v, r):
    pass

def insert(x, t):
    pass

def to_list(t):
    pass
```

```python tests
import random

def black_height(t):
    """Black nodes on every path, or -1 if paths differ or a red node has a red child."""
    if t == E():
        return 1
    lh, rh = black_height(t.left), black_height(t.right)
    if lh < 0 or rh < 0 or lh != rh:
        return -1
    if t.colour == "R" and any(isinstance(s, T) and s.colour == "R" for s in (t.left, t.right)):
        return -1
    return lh + (1 if t.colour == "B" else 0)

def depth(t):
    return 0 if t == E() else 1 + max(depth(t.left), depth(t.right))

t = E()
for k in range(1, 101):                       # sorted input: the worst case for a plain BST
    t = insert(k, t)
assert to_list(t) == list(range(1, 101))
assert t.colour == "B", "the root is always black"
assert black_height(t) > 0, "red-black rules broken"
assert depth(t) <= 14, f"tree too deep: {depth(t)}"
random.seed(7)
keys = [random.randint(0, 500) for _ in range(300)]
u = E()
for k in keys:
    u = insert(k, u)
assert to_list(u) == sorted(set(keys)) and black_height(u) > 0
before = to_list(u)
insert(1000, u)
assert to_list(u) == before, "insert must not change the old tree"
```

:::hint
Match on the tuple of all four arguments: `match (c, l, v, r):`. The first Haskell equation
becomes `case ("B", T("R", T("R", a, x, b), y, c2), z, d):`, and every case returns
`T("R", T("B", a, x, b), y, T("B", c2, z, d))`. Use string literals `"R"` and `"B"`, never bare
names, inside patterns. Rename the Haskell variable `c` (a subtree) so it does not clash with the
colour argument. `insert` needs an inner function `ins`; `blacken` just rebuilds the root with
colour `"B"`.
:::

:::solution
```python
from dataclasses import dataclass

@dataclass(frozen=True)
class E:
    pass

@dataclass(frozen=True)
class T:
    colour: str
    left: object
    value: object
    right: object

def balance(c, l, v, r):
    match (c, l, v, r):
        case ("B", T("R", T("R", a, x, b), y, cc), z, d):
            pass
        case ("B", T("R", a, x, T("R", b, y, cc)), z, d):
            pass
        case ("B", a, x, T("R", T("R", b, y, cc), z, d)):
            pass
        case ("B", a, x, T("R", b, y, T("R", cc, z, d))):
            pass
        case _:
            return T(c, l, v, r)
    return T("R", T("B", a, x, b), y, T("B", cc, z, d))

def insert(x, t):
    def ins(s):
        match s:
            case E():
                return T("R", E(), x, E())
            case T(c, a, y, b) if x < y:
                return balance(c, ins(a), y, b)
            case T(c, a, y, b) if x > y:
                return balance(c, a, y, ins(b))
            case _:
                return s
    match ins(t):
        case T(_, a, y, b):
            return T("B", a, y, b)
        case other:
            return other

def to_list(t):
    match t:
        case E():
            return []
        case T(_, l, v, r):
            return to_list(l) + [v] + to_list(r)
```
Each `balance` case spots one way a red node can have a red child below a black node, and all
four are repaired by the *same* tree: a red node with two black children, holding the three
values in order. In the Python the four cases bind the same names and share one `return`. The
imperative textbook version needs rotations, parent pointers and a page of case analysis; nested
patterns describe the shapes directly. The depth test holds because a red-black tree with $n$
nodes has depth at most $2 \log_2(n + 1)$, about 13.3 for 100 nodes.
:::
:::

:::summary
- An **algebraic data type** lists the shapes a value can take: a **sum type** offers alternatives, a **product type** bundles fields. Counts add for sums and multiply for products.
- **Constructors** are ordinary functions; **record syntax** names fields, and record update builds a new value.
- **Pattern matching** checks which constructor built a value and **destructures** it. Patterns nest, equations are tried top to bottom, and `case` matches inside an expression.
- `Maybe` and `Either` put failure into the type, so the caller cannot forget it.
- **Recursive, parameterised types** such as `Tree a` and `Expr` describe trees exactly; each has its own fold.
- GHC's **exhaustiveness checking** (`-Wall`) lists every function missing a case. Python's `match` does not check, and a bare name in a `case` captures rather than compares.
- Make **illegal states unrepresentable**, and use **smart constructors** to keep values tidy.
:::
