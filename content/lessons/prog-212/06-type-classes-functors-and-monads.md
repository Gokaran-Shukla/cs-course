---
title: "Type classes, functors and monads"
minutes: 75
objectives:
  - "Explain what a type class is, read constraints such as `Eq a =>`, and write instances"
  - "Use monoids to combine values and `fmap` to apply a function inside a structure"
  - "Chain computations that may fail with `>>=` and do-notation for `Maybe` and `Either`"
  - "Explain how `IO` keeps Haskell pure, and how do-notation sequences actions"
  - "Model functors and monads in Python to see what the abstractions do"
---

Here is a function that evaluates arithmetic where any division might be by zero. Every step
has to check whether the previous step failed:

```haskell
eval (Div a b) =
  case eval a of
    Nothing -> Nothing
    Just x  -> case eval b of
      Nothing -> Nothing
      Just y  -> safeDiv x y
```

The arithmetic is buried at the bottom of a staircase of checks (in Python, a ladder of `if
result is None: return None`). By the end of this lesson the same code will read

```haskell
eval (Div a b) = do
  x <- eval a
  y <- eval b
  safeDiv x y
```

and you will know what those arrows mean. The tool is the **monad**, a word with a fearsome
reputation for a simple idea: a standard way to chain steps that each produce a value *in some
context* (possibly missing, an error, many values, or an action on the world). First we need
**type classes**, which let one name such as `==` or `>>=` work for many types.

:::note About the code on this page
As in lessons 4 and 5, Haskell appears in plain boxes with GHCi's output underneath, and the
runnable Python boxes model the same ideas.
:::

## Type classes: one name, many types

Ask GHCi for the type of `==`:

```text
ghci> :t (==)
(==) :: Eq a => a -> a -> Bool
ghci> 'a' == 'b'
False
ghci> [1, 2] == [1, 2]
True
ghci> (\x -> x) == (\x -> x)
error: No instance for (Eq (p0 -> p0)) arising from a use of '=='   (message shortened)
```

Read `Eq a => a -> a -> Bool` as: *for any type `a` that belongs to the class `Eq`*, `==` takes
two `a`s and returns a `Bool`. The part before `=>` is a **constraint**. A **type class** is a
named set of operations, and a type joins the class by providing an **instance**: an
implementation of those operations for that type. Characters and lists are instances of `Eq`;
functions are not (there is no general way to test two functions for equality), so the last
comparison is rejected before the program runs.

Here is `Eq` (slightly simplified from the Prelude) and a hand-written instance for lesson 5's
colours:

```haskell
class Eq a where
  (==) :: a -> a -> Bool
  (/=) :: a -> a -> Bool
  x /= y = not (x == y)          -- a default, used unless an instance overrides it

data Colour = Red | Amber | Green

instance Eq Colour where
  Red   == Red   = True
  Amber == Amber = True
  Green == Green = True
  _     == _     = False
```

That instance is exactly what `deriving Eq` writes for you. The standard classes you will meet
most often:

| Class | Main operations | Instances include |
|---|---|---|
| `Eq` | `==`, `/=` | almost everything except functions |
| `Ord` | `<`, `<=`, `compare`, `max`, `min` | numbers, `Char`, lists and tuples (dictionary order) |
| `Show` | `show :: a -> String` | almost everything except functions |
| `Num` | `+`, `-`, `*`, `negate`, `abs`, `fromInteger` | `Int`, `Integer`, `Double` |
| `Fractional` | `/`, `fromRational` | `Double`, `Float` |
| `Enum`, `Bounded` | `succ`, `[a ..]`; `minBound`, `maxBound` | `Int`, `Char`, `Bool`, derived enumerations |

Constraints show up throughout the Prelude. `sort :: Ord a => [a] -> [a]` (from `Data.List`)
needs to compare elements. A bare number literal is polymorphic: `:t 3` gives `3 :: Num a => a`,
which is why `3` can be an `Int` in one place and a `Double` in another. Deriving `Ord` orders
constructors as listed, so with `data Colour = Red | Amber | Green deriving (Show, Eq, Ord)`,
`maximum [Amber, Red, Green]` is `Green` and `compare Red Green` is `LT`. (Some Prelude types
look more general in GHCi: `:t sum` mentions `Foldable t`, a class of containers. For lists,
read `t a` as `[a]`.)

You can define your own classes too:

```haskell
class Describable a where
  describe :: a -> String

instance Describable Bool where
  describe True  = "yes"
  describe False = "no"

instance Describable Colour where
  describe Red   = "stop"
  describe Amber = "get ready"
  describe Green = "go"
```

This is **ad hoc polymorphism**: one name, a separate implementation per type, chosen by the
type checker. It differs from the **parametric polymorphism** of `length :: [a] -> Int`, which
works the same way for every type. Philip Wadler and Stephen Blott introduced type classes in
1989 in a paper titled *How to make ad-hoc polymorphism less ad hoc*.

How does a constrained function find the right `==`? The compiler passes the instance as a
hidden argument: a record of the class's functions, called a **dictionary**. (Python's `__eq__`
and `__lt__` methods play a similar role, attached to objects.) Here is dictionary passing made
explicit:

```python run
# A "class" is a record of operations; an "instance" is one such record for one type.
eq_int = {"eq": lambda a, b: a == b}
eq_nocase = {"eq": lambda a, b: a.lower() == b.lower()}   # strings, ignoring case

def elem(eq, x, xs):            # Haskell: elem :: Eq a => a -> [a] -> Bool
    return any(eq["eq"](x, y) for y in xs)

def nub(eq, xs):                # remove duplicates, keeping first occurrences
    out = []
    for x in xs:
        if not elem(eq, x, out):
            out.append(x)
    return out

print(elem(eq_int, 3, [1, 2, 3]), elem(eq_nocase, "HELLO", ["hi", "hello"]))
print(nub(eq_nocase, ["Ada", "ADA", "Bob", "ada", "bob"]))
```

In Haskell you never pass `eq_int` yourself: the type checker sees that `x` is an `Int` and
supplies the `Eq Int` dictionary automatically.

## Monoids: combining things

Many types have a way of combining two values into one, plus a "do nothing" value. Lists have
`++` and `[]`; numbers have `+` and `0`, and also `*` and `1`; booleans have `&&` and `True`.
Haskell captures the pattern in two classes:

```haskell
class Semigroup a where
  (<>) :: a -> a -> a            -- must be associative

class Semigroup a => Monoid a where
  mempty :: a                    -- mempty <> x == x == x <> mempty
```

A **semigroup** is a type with an associative operation, $(x \diamond y) \diamond z = x \diamond
(y \diamond z)$. A **monoid** also has an **identity element** `mempty`. The `Semigroup a =>` in
the second class says every monoid must first be a semigroup. These rules are **laws**: the
compiler cannot check them, but every instance is expected to obey them, and code relies on
them.

```text
ghci> [1, 2] <> [3]
[1,2,3]
ghci> mconcat ["fun", "ctional"]
"functional"
ghci> import Data.Monoid
ghci> getSum (foldMap Sum [1 .. 10])
55
ghci> getProduct (foldMap Product [1 .. 5])
120
```

Numbers have two sensible monoids, so the wrappers `Sum` and `Product` say which you mean.
`foldMap f` maps `f` over a structure and combines the results with `<>` from `mempty`: lesson
3's fold, with the combining function and start value packaged as a monoid. Associativity lets
such a fold be split into chunks, run in parallel and recombined, the idea behind MapReduce.

## Functors: mapping inside a structure

`map` applies a function to every element of a list. The same idea makes sense for many other
structures: apply a function to the value inside a `Just` (and leave `Nothing` alone), to the
`Right` result of an `Either`, to every value in a tree. The class for "things you can map over"
is `Functor`:

```haskell
class Functor f where
  fmap :: (a -> b) -> f a -> f b

instance Functor Maybe where
  fmap _ Nothing  = Nothing
  fmap f (Just x) = Just (f x)

instance Functor Tree where                 -- lesson 5's Tree
  fmap _ Leaf         = Leaf
  fmap f (Node l v r) = Node (fmap f l) (f v) (fmap f r)
```

```text
ghci> fmap (+ 1) (Just 3)
Just 4
ghci> fmap (+ 1) Nothing
Nothing
ghci> fmap length (Right "abc" :: Either String String)
Right 3
ghci> fmap length (Left "oops" :: Either String String)
Left "oops"
ghci> (* 2) <$> [1, 2, 3]
[2,4,6]
```

Look at the class: the `f` in `Functor f` is not a type but a type constructor such as `Maybe`,
`[]`, `Tree` or `Either String`, something still waiting for its element type. `<$>` is an
operator spelling of `fmap`. Every functor must obey two laws:

$$\texttt{fmap id} = \texttt{id} \qquad\qquad \texttt{fmap (f . g)} = \texttt{fmap f . fmap g}$$

Mapping the do-nothing function changes nothing, and mapping two functions in turn equals
mapping their composition. Together they say `fmap` touches only the values, never the *shape*:
it cannot drop or reorder elements or turn a `Just` into a `Nothing`.

```python run
from dataclasses import dataclass

@dataclass(frozen=True)
class Just:
    value: object

@dataclass(frozen=True)
class Nothing:
    pass

@dataclass(frozen=True)
class Leaf:
    pass

@dataclass(frozen=True)
class Node:
    left: object
    value: object
    right: object

def fmap(f, x):
    """One fmap for lists, Maybe and trees, choosing by shape like Haskell's instances."""
    match x:
        case list():
            return [f(v) for v in x]
        case Nothing():
            return x
        case Just(v):
            return Just(f(v))
        case Leaf():
            return x
        case Node(l, v, r):
            return Node(fmap(f, l), f(v), fmap(f, r))
        case _:
            raise TypeError(f"no Functor instance for {x!r}")

tree = Node(Node(Leaf(), 1, Leaf()), 2, Node(Leaf(), 3, Leaf()))
print(fmap(lambda n: n * 10, tree))
print(fmap(str, Just(42)), fmap(str, Nothing()), fmap(len, ["ab", "cde"]))

identity = lambda v: v
f, g = (lambda n: n + 1), (lambda n: n * 2)
for structure in [tree, Just(5), Nothing(), [1, 2, 3]]:
    assert fmap(identity, structure) == structure
    assert fmap(lambda v: f(g(v)), structure) == fmap(f, fmap(g, structure))
print("both functor laws hold on these examples")
```

:::aside Applicative: functors with several arguments
`fmap` applies a one-argument function inside a structure. What about `(+)` applied to two
`Maybe Int`s? The class **`Applicative`**, between `Functor` and `Monad`, adds `pure` (put a plain
value into the structure) and `<*>` (apply a function that is itself inside the structure):
`(+) <$> Just 3 <*> Just 4` is `Just 7`, and `(+) <$> Just 3 <*> Nothing` is `Nothing`. Every monad
is an applicative, which is why a `Monad` instance in modern Haskell needs `Functor` and
`Applicative` instances too.
:::

## Monads: chaining steps that produce values in a context

Back to the hook. The staircase appears because each step returns a `Maybe`, and the next step
needs the plain value inside it. `fmap` cannot help: mapping `\x -> safeDiv x y` over `Just 10`
gives `Just (Just 5)` or `Just Nothing`, a `Maybe` inside a `Maybe`. What we need is a function
that takes a `Maybe a` and a next step `a -> Maybe b`, runs the step only if there is a value,
and returns the step's `Maybe b` directly:

```haskell
andThen :: Maybe a -> (a -> Maybe b) -> Maybe b
andThen Nothing  _    = Nothing
andThen (Just x) next = next x
```

All the `case Nothing -> Nothing` lines of the staircase live inside `andThen`, written once. In
Haskell this operation is called **bind** and written `>>=`. It belongs to the class `Monad`:

```haskell
class Applicative m => Monad m where
  (>>=)  :: m a -> (a -> m b) -> m b
  return :: a -> m a               -- the same as pure: wrap a plain value

instance Monad Maybe where
  Nothing >>= _    = Nothing
  Just x  >>= next = next x
```

A **monad** is a type constructor `m` with `>>=` and `return` (`pure`), obeying three laws:

| Law | Equation | Meaning |
|---|---|---|
| Left identity | `return a >>= f` $=$ `f a` | wrapping then binding does nothing extra |
| Right identity | `m >>= return` $=$ `m` | binding to "just wrap it" changes nothing |
| Associativity | `(m >>= f) >>= g` $=$ `m >>= (\x -> f x >>= g)` | how you group a chain does not matter |

Note that `return` is an ordinary function that wraps a value: it does not end a function or
jump anywhere, as it does in Python.

:::example A safe evaluator with Maybe
**Problem.** Evaluate expressions with literals, addition and integer division, giving `Nothing`
if any division anywhere is by zero.

**Plan.** `eval` returns `Maybe Int`. For an operator, evaluate both sides and combine them,
using `>>=` to pass each plain result to the next step.

**Solution.**

1. A literal can never fail, so it is `Just n`.
2. For `Add`, bind the left value to `x`, then the right to `y`, and return `Just (x + y)`.
3. For `Div`, the last step is `safeDiv x y`, which may itself fail.

```haskell
data Expr = Lit Int | Add Expr Expr | Div Expr Expr

safeDiv :: Int -> Int -> Maybe Int
safeDiv _ 0 = Nothing
safeDiv x y = Just (x `div` y)

eval :: Expr -> Maybe Int
eval (Lit n)   = Just n
eval (Add a b) = eval a >>= \x -> eval b >>= \y -> Just (x + y)
eval (Div a b) = eval a >>= \x -> eval b >>= \y -> safeDiv x y
```

```text
ghci> eval (Add (Lit 1) (Div (Lit 7) (Lit 2)))
Just 4
ghci> eval (Div (Lit 10) (Add (Lit 3) (Lit (-3))))
Nothing
```

A lambda extends as far right as it can, so the `Div` line reads `eval a >>= (\x -> (eval b >>=
(\y -> safeDiv x y)))`: by the time `safeDiv x y` runs, both `x` and `y` are in scope.

**Check.** $7 \div 2 = 3$ (integer division), plus 1 is 4; and $3 + (-3) = 0$, so the second
division fails. The Python model gives the same answers:

```python run
from dataclasses import dataclass

@dataclass(frozen=True)
class Just:
    value: object

@dataclass(frozen=True)
class Nothing:
    pass

@dataclass(frozen=True)
class Lit:
    n: int

@dataclass(frozen=True)
class Add:
    a: object
    b: object

@dataclass(frozen=True)
class Div:
    a: object
    b: object

def bind(m, next_step):                 # Haskell's >>= for Maybe
    match m:
        case Nothing():
            return m
        case Just(x):
            return next_step(x)

def safe_div(x, y):
    return Nothing() if y == 0 else Just(x // y)

def eval_expr(e):
    match e:
        case Lit(n):
            return Just(n)
        case Add(a, b):
            return bind(eval_expr(a), lambda x: bind(eval_expr(b), lambda y: Just(x + y)))
        case Div(a, b):
            return bind(eval_expr(a), lambda x: bind(eval_expr(b), lambda y: safe_div(x, y)))

print(eval_expr(Add(Lit(1), Div(Lit(7), Lit(2)))))
print(eval_expr(Div(Lit(10), Add(Lit(3), Lit(-3)))))
print(eval_expr(Add(Div(Lit(1), Lit(0)), Lit(5))), "<- a failure deep inside propagates")
```
:::

## Do-notation, Either and lists

Chains of `>>=` and lambdas are common enough that Haskell has a special syntax for them,
**do-notation**. It is translated mechanically:

```text
do { x <- m; rest }       becomes   m >>= \x -> do { rest }
do { m; rest }            becomes   m >> do { rest }          (m >> k  =  m >>= \_ -> k)
do { let y = e; rest }    becomes   let y = e in do { rest }
do { m }                  becomes   m
```

Read `x <- m` as "run `m` and call its result `x`". So the evaluator becomes

```haskell
eval :: Expr -> Maybe Int
eval (Lit n)   = return n
eval (Add a b) = do
  x <- eval a
  y <- eval b
  return (x + y)
eval (Div a b) = do
  x <- eval a
  y <- eval b
  safeDiv x y
```

Now the payoff. `Either e` is a monad too: `Left err >>= _ = Left err` and `Right x >>= next =
next x`. Change the types to `Either String Int`, make `safeDiv` return `Left ("divide " ++ show x
++ " by zero")`, and **the body of `eval` does not change at all**. The same do-blocks now report
*which* division failed:

```text
ghci> eval (Div (Lit 10) (Add (Lit 3) (Lit (-3))))
Left "divide 10 by zero"
```

Code written against the `Monad` interface works for every monad. The standard library is full
of such functions. `mapM f xs` applies a step to every element and collects the results, failing
if any step fails:

```text
ghci> import Text.Read (readMaybe)
ghci> mapM readMaybe ["1", "2", "3"] :: Maybe [Int]
Just [1,2,3]
ghci> mapM readMaybe ["1", "two", "3"] :: Maybe [Int]
Nothing
```

:::example Validating a sign-up form with Either
**Problem.** A sign-up form supplies a name and an age, both as strings. Build a `User` if the
name is non-empty and at most 20 characters and the age is a whole number from 0 to 150;
otherwise report the first problem.

**Plan.** Write one small validator per field, each returning `Either String` something, and
chain them in a do-block. The first `Left` stops the chain.

**Solution.**

```haskell
import Text.Read (readMaybe)

data User = User { userName :: String, userAge :: Int }
  deriving Show

validateName :: String -> Either String String
validateName n
  | null n        = Left "name is empty"
  | length n > 20 = Left "name is too long"
  | otherwise     = Right n

validateAge :: String -> Either String Int
validateAge s =
  case readMaybe s of
    Nothing -> Left ("not a number: " ++ s)
    Just a
      | a < 0 || a > 150 -> Left "age out of range"
      | otherwise        -> Right a

mkUser :: String -> String -> Either String User
mkUser n a = do
  name <- validateName n
  age  <- validateAge a
  return (User name age)
```

```text
ghci> mkUser "Ada" "36"
Right (User {userName = "Ada", userAge = 36})
ghci> mkUser "" "36"
Left "name is empty"
ghci> mkUser "Ada" "old"
Left "not a number: old"
```

`readMaybe` (from `Text.Read`) parses a string, returning `Nothing` if it is not valid; the
alternative `Just a` uses guards inside a `case`.

**Check.** The same logic in Python, with `Left` and `Right` classes and a `bind` for `Either`:

```python run
from dataclasses import dataclass

@dataclass(frozen=True)
class Left:
    error: object

@dataclass(frozen=True)
class Right:
    value: object

def bind(m, next_step):
    match m:
        case Left():
            return m
        case Right(x):
            return next_step(x)

def validate_name(n):
    if not n:
        return Left("name is empty")
    if len(n) > 20:
        return Left("name is too long")
    return Right(n)

def validate_age(s):
    if not s.isdigit():
        return Left(f"not a number: {s}")
    a = int(s)
    return Left("age out of range") if a > 150 else Right(a)

def mk_user(n, a):
    return bind(validate_name(n), lambda name:
           bind(validate_age(a), lambda age:
           Right({"name": name, "age": age})))

for args in [("Ada", "36"), ("", "36"), ("Ada", "old"), ("Ada", "200")]:
    print(args, "->", mk_user(*args))
```

(`isdigit` rejects negative numbers, so the Python needs no `a < 0` test.)
:::

Lists form a monad as well, one where a step may produce *many* results. Bind runs the next step
on every result and concatenates: `xs >>= f` is `concat (map f xs)`. A do-block over lists
explores every combination, which is exactly what a list comprehension does:

```text
ghci> [1, 2] >>= \x -> [x, x * 10]
[1,10,2,20]
ghci> do { x <- [1, 2]; y <- "ab"; return (x, y) }
[(1,'a'),(1,'b'),(2,'a'),(2,'b')]
```

So `Maybe` is "zero or one result", `Either e` is "a result or an error", and a list is "any
number of results". The monad is the common interface for chaining steps in each of these
contexts.

## IO: actions as values

Lesson 4 promised to explain `main :: IO ()`. A value of type `IO a` is a **description of an
action** that, when run, may interact with the world and produces an `a`. `getLine :: IO String`
describes reading a line; `putStrLn :: String -> IO ()` takes a string and returns a description
of printing it. Building or passing around these descriptions does nothing. Only the runtime
system runs one: the action called `main`.

`IO` is a monad, so do-notation sequences actions:

```haskell
main :: IO ()
main = do
  putStrLn "What is your name?"
  name <- getLine
  let greeting = "Hello, " ++ name ++ "!"
  putStrLn greeting
```

By the translation rules this is `putStrLn "What is your name?" >> (getLine >>= \name -> let
greeting = ... in putStrLn greeting)`. The arrow `name <- getLine` is the only way to get the
`String` out of an `IO String`, and it is only allowed inside another `IO` action. So there is
no way for a pure function to sneak an action in, which is how the type system enforces lesson
1's functional core and imperative shell.

Because actions are values, referential transparency survives: `putStrLn "hi"` always denotes
the same action, run or not. Actions can be stored, passed and combined: `mapM_ print [1, 2, 3]`
is one action that prints three numbers. A Python model makes the idea concrete:

```python run
class IO:
    """A description of an action. Nothing happens until run() is called."""
    def __init__(self, action):
        self._action = action

    def run(self):
        return self._action()

    def bind(self, next_step):          # >>=
        return IO(lambda: next_step(self.run()).run())

    def then(self, other):              # >>
        return self.bind(lambda _: other)

def put_str_ln(s):
    return IO(lambda: print(s))

hello = put_str_ln("Hello!")
twice = hello.then(hello)               # combine two descriptions into a bigger one
print("Built 'twice'; nothing printed yet. Now run it:")
twice.run()

answers = iter(["Ada"])                 # stands in for the keyboard
get_line = IO(lambda: next(answers))
program = put_str_ln("What is your name?").then(
    get_line.bind(lambda name: put_str_ln(f"Hello, {name}!")))
program.run()
```

The idea of using monads to structure effects in a pure language came from Eugenio Moggi's work
on the semantics of programming languages around 1989 to 1991, and Philip Wadler's paper *Monads
for functional programming* (1995) brought it to programmers. It is still a lively research area:
**algebraic effects**, now built into the OCaml language, generalise monads to let a program mix
several kinds of effect cleanly.

:::warning Common mistakes
1. **Treating `return` as a jump.** In Haskell, `return x` just wraps `x` in the monad;
   statements after it in a do-block still run.
2. **Mixing monads in one do-block.** Every line of a do-block must be in the *same* monad.
   `name <- getLine` inside a `Maybe` block is a type error.
3. **Using `<-` for a pure value.** `x <- length xs` fails, because `length xs` is not an action.
   Use `let x = length xs`.
4. **Expecting `fmap` to remove a layer.** `fmap` with a function that returns a `Maybe` gives a
   `Maybe (Maybe b)`. When the step itself can fail, you want `>>=`.
5. **Forgetting the laws.** An instance that type-checks but breaks the functor or monad laws
   will make library code behave strangely. Test the laws on examples, as the Python above does.
6. **Thinking "a monad is a container".** Some are (`Maybe`, lists); `IO` holds nothing, it
   describes an action. Focus on what `>>=` does, not on boxes.
:::

:::quiz Quick check
- q: "What is `Just 3 >>= \\x -> if x > 5 then Just x else Nothing`?"
  options: ["`Just 3`", "`Nothing`", "`Just Nothing`", "A type error"]
  answer: B
  solution: |
    1. `Just 3 >>= next` is `next 3` by the `Maybe` instance.
    2. `next 3` tests `3 > 5`, which is `False`, so it returns `Nothing`: answer **B**.
    3. A ignores the step; C is what `fmap` with this function would give; D is wrong because the step has type `Int -> Maybe Int`, exactly what `>>=` needs.
- q: "What does `do { x <- [1, 2]; y <- [10, 20]; return (x + y) }` evaluate to?"
  options: ["`[11,21,12,22]`", "`[11,22]`", "`[33]`", "`[11,12,21,22]`"]
  answer: A
  solution: |
    1. In the list monad, `x` takes each value in turn, and for each `x`, `y` takes each value.
    2. `x = 1`: sums 11, 21. `x = 2`: sums 12, 22.
    3. Concatenated in that order: **`[11,21,12,22]`** (A).
    4. B pairs elements like `zipWith`; C adds everything; D has the loops in the wrong order (that would be `y` outermost).
- q: "Which statements about `fmap` are true? Select all that apply."
  type: multi
  options: ["`fmap (+ 1) (Just 4)` is `Just 5`", "`fmap` can turn a `Just` into a `Nothing` if the function fails", "`fmap id x == x` must hold for every lawful functor", "`fmap` on a tree applies the function to every value and keeps the tree's shape"]
  answer: [A, C, D]
  solution: |
    1. A: the `Maybe` instance applies the function inside the `Just`: true.
    2. B: false. `fmap` never changes the structure; the function's type `a -> b` has no way to signal failure. That is the job of `>>=`.
    3. C: the identity law, true.
    4. D: true; the laws guarantee that the shape is preserved. So **A, C and D**.
- q: "What is the type of `\\x y -> x == y || x < y`, as GHC infers it?"
  options: ["`Eq a => a -> a -> Bool`", "`Ord a => a -> a -> Bool`", "`a -> a -> Bool`", "`(Eq a, Num a) => a -> a -> Bool`"]
  answer: B
  solution: |
    1. `==` needs `Eq a`, and `<` needs `Ord a`.
    2. `Ord` has `Eq` as a superclass (every ordered type can be compared for equality), so `Ord a` alone covers both: **B**.
    3. A misses the `<`; C has no constraint, but you cannot compare values of an arbitrary type; D invents a `Num` constraint, as nothing here does arithmetic.
:::

## Exercises

:::exercise [easy] Read the constraints
Give the most general type GHC would infer for each function (for `average`, give the type for
lists). Say which constraint comes from which operation.

```haskell
allSame xs   = and (zipWith (==) xs (drop 1 xs))
largest x y  = if x > y then x else y
label x      = "value: " ++ show x
addOne xs    = fmap (+ 1) xs
average xs   = sum xs / fromIntegral (length xs)
pairUp mx my = do { a <- mx; b <- my; return (a, b) }
```

:::solution
```haskell
allSame :: Eq a => [a] -> Bool                       -- (==)
largest :: Ord a => a -> a -> a                      -- (>)
label   :: Show a => a -> String                     -- show
addOne  :: (Functor f, Num b) => f b -> f b          -- fmap, and (+ 1)
average :: Fractional a => [a] -> a                  -- (/); sum needs Num, implied by Fractional
pairUp  :: Monad m => m a -> m b -> m (a, b)         -- the do-block uses >>= and return
```
- `allSame` compares neighbours, so it needs only `Eq`.
- `largest` needs `>`, so `Ord`; it returns one of its arguments, so the result has type `a`.
- `addOne` works for *any* functor (lists, `Maybe`, trees...) whose elements are numbers. Two
  constraints on two different type variables.
- `average`: `Fractional` is a subclass of `Num`, so one constraint is enough. GHC actually
  infers the more general `(Foldable t, Fractional a) => t a -> a`, because `sum` and `length`
  work on any `Foldable` container.
- `pairUp` works in any monad: `pairUp (Just 1) (Just 'x')` is `Just (1,'x')`, and with lists it
  gives all pairs.
:::
:::

:::exercise [easy] fmap for three structures
Using the `Just`/`Nothing` and `Leaf`/`Node` classes from the lesson, write `fmap_maybe(f, m)`,
`fmap_tree(f, t)` and `fmap_either(f, e)` (which applies `f` inside a `Right` and leaves a `Left`
alone). None may change its input.

```python starter
from dataclasses import dataclass

@dataclass(frozen=True)
class Just:
    value: object

@dataclass(frozen=True)
class Nothing:
    pass

@dataclass(frozen=True)
class Leaf:
    pass

@dataclass(frozen=True)
class Node:
    left: object
    value: object
    right: object

@dataclass(frozen=True)
class Left:
    error: object

@dataclass(frozen=True)
class Right:
    value: object

def fmap_maybe(f, m):
    pass

def fmap_tree(f, t):
    pass

def fmap_either(f, e):
    pass
```

```python tests
assert fmap_maybe(len, Just("abc")) == Just(3)
assert fmap_maybe(len, Nothing()) == Nothing()
t = Node(Node(Leaf(), 1, Leaf()), 2, Leaf())
assert fmap_tree(lambda n: n * n, t) == Node(Node(Leaf(), 1, Leaf()), 4, Leaf())
assert fmap_tree(str, Leaf()) == Leaf()
assert fmap_either(abs, Right(-5)) == Right(5)
assert fmap_either(abs, Left("bad")) == Left("bad")
inc, dbl = (lambda n: n + 1), (lambda n: n * 2)
for s in [t, Leaf()]:
    assert fmap_tree(lambda v: v, s) == s, "identity law"
    assert fmap_tree(lambda v: inc(dbl(v)), s) == fmap_tree(inc, fmap_tree(dbl, s)), "composition law"
```

:::solution
```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Just:
    value: object

@dataclass(frozen=True)
class Nothing:
    pass

@dataclass(frozen=True)
class Leaf:
    pass

@dataclass(frozen=True)
class Node:
    left: object
    value: object
    right: object

@dataclass(frozen=True)
class Left:
    error: object

@dataclass(frozen=True)
class Right:
    value: object

def fmap_maybe(f, m):
    match m:
        case Just(v):
            return Just(f(v))
        case Nothing():
            return m
    raise TypeError(f"not a Maybe: {m!r}")

def fmap_tree(f, t):
    match t:
        case Leaf():
            return t
        case Node(l, v, r):
            return Node(fmap_tree(f, l), f(v), fmap_tree(f, r))
    raise TypeError(f"not a tree: {t!r}")

def fmap_either(f, e):
    match e:
        case Right(v):
            return Right(f(v))
        case Left():
            return e
    raise TypeError(f"not an Either: {e!r}")
```
Each function changes the values and keeps the shape: one case per constructor, with the
function applied only where a value of the element type sits. In Haskell the `Either` instance is

```haskell
instance Functor (Either e) where
  fmap _ (Left err) = Left err
  fmap f (Right x)  = Right (f x)
```
The instance is for `Either e`, with the error type fixed, because `fmap` may only change the
type of the *last* parameter, the result.
:::
:::

:::exercise [medium] Monoids and foldMap
Represent a monoid in Python as a pair `(empty, combine)`. Define `SUM`, `PRODUCT`, `ALL`
(booleans with `and`), `ANY`, and `MAX`, whose identity is `None` ("no maximum yet"). Then write
`fold_map(monoid, f, xs)`, which maps `f` over `xs` and combines the results, and
`pair(m1, m2)`, the monoid of pairs that combines each component with its own monoid. With
`pair`, one pass over a list can compute two summaries at once.

```python starter
SUM = None
PRODUCT = None
ALL = None
ANY = None
MAX = None

def fold_map(monoid, f, xs):
    pass

def pair(m1, m2):
    pass
```

```python tests
assert fold_map(SUM, len, ["ab", "cde", ""]) == 5
assert fold_map(PRODUCT, lambda n: n, [1, 2, 3, 4]) == 24
assert fold_map(ALL, lambda n: n % 2 == 0, [2, 4, 6]) is True
assert fold_map(ALL, lambda n: n > 0, []) is True, "ALL of nothing is True"
assert fold_map(ANY, lambda n: n > 0, []) is False
assert fold_map(MAX, lambda n: n, [3, 9, 2]) == 9
assert fold_map(MAX, lambda n: n, []) is None
assert fold_map(MAX, lambda n: n, [-5, -2]) == -2
stats = pair(SUM, MAX)
assert fold_map(stats, lambda n: (n, n), [4, 1, 7]) == (12, 7)
assert fold_map(pair(SUM, SUM), lambda w: (1, len(w)), "the cat sat".split()) == (3, 9)
# the laws, on some samples
for m, samples in [(SUM, [1, 5, -2]), (MAX, [None, 3, 8]), (ALL, [True, False])]:
    empty, op = m
    for a in samples:
        assert op(empty, a) == a and op(a, empty) == a, "identity law"
        for b in samples:
            for c in samples:
                assert op(op(a, b), c) == op(a, op(b, c)), "associativity"
```

:::hint
`SUM = (0, lambda a, b: a + b)`. For `MAX`, the combine function must treat `None` as "no value":
if either side is `None`, return the other. `fold_map` is a `reduce` starting from `empty`.
`pair(m1, m2)` has empty value `(e1, e2)` and combines `(a1, a2)` with `(b1, b2)` component by
component.
:::

:::solution
```python
from functools import reduce

SUM = (0, lambda a, b: a + b)
PRODUCT = (1, lambda a, b: a * b)
ALL = (True, lambda a, b: a and b)
ANY = (False, lambda a, b: a or b)
MAX = (None, lambda a, b: a if b is None else b if a is None else max(a, b))

def fold_map(monoid, f, xs):
    empty, combine = monoid
    return reduce(combine, map(f, xs), empty)

def pair(m1, m2):
    (e1, c1), (e2, c2) = m1, m2
    return ((e1, e2), lambda a, b: (c1(a[0], b[0]), c2(a[1], b[1])))
```
`MAX` shows a standard trick: a semigroup with no identity becomes a monoid by adding a "nothing
yet" element. Haskell does this with `Maybe`: if `a` is a semigroup, `Maybe a` is a monoid with
`mempty = Nothing`. `pair` shows that monoids combine, so one pass can compute a count and a
total; Haskell's instance `(Monoid a, Monoid b) => Monoid (a, b)` does the same.
:::
:::

:::exercise [medium] Maybe, bind and sequence
Write `bind(m, f)` for the `Maybe` model, then `eval_expr(e)` for expressions with `Lit`, `Add`,
`Sub`, `Mul` and `Div` (integer division, `Nothing()` on division by zero), using `bind` rather
than nested `match` statements. Finally write `sequence_maybe(ms)`, which turns a list of
`Maybe`s into `Just` a list of their values if all are `Just`, or `Nothing()` if any is
`Nothing` (Haskell's `sequence`).

```python starter
from dataclasses import dataclass

@dataclass(frozen=True)
class Just:
    value: object

@dataclass(frozen=True)
class Nothing:
    pass

@dataclass(frozen=True)
class Lit:
    n: int

@dataclass(frozen=True)
class Add:
    a: object
    b: object

@dataclass(frozen=True)
class Sub:
    a: object
    b: object

@dataclass(frozen=True)
class Mul:
    a: object
    b: object

@dataclass(frozen=True)
class Div:
    a: object
    b: object

def bind(m, f):
    pass

def eval_expr(e):
    pass

def sequence_maybe(ms):
    pass
```

```python tests
assert bind(Just(4), lambda x: Just(x + 1)) == Just(5)
assert bind(Nothing(), lambda x: Just(x + 1)) == Nothing()
assert bind(Just(4), lambda x: Nothing()) == Nothing()
e = Sub(Mul(Lit(6), Lit(7)), Div(Lit(10), Lit(3)))
assert eval_expr(e) == Just(39)
assert eval_expr(Div(Lit(1), Sub(Lit(2), Lit(2)))) == Nothing()
assert eval_expr(Mul(Lit(0), Div(Lit(5), Lit(0)))) == Nothing(), "a failure anywhere fails the whole"
assert eval_expr(Div(Lit(-7), Lit(2))) == Just(-4), "floor division, like Haskell's div"
assert sequence_maybe([Just(1), Just(2)]) == Just([1, 2])
assert sequence_maybe([Just(1), Nothing(), Just(3)]) == Nothing()
assert sequence_maybe([]) == Just([])
assert sequence_maybe([eval_expr(Lit(1)), eval_expr(Add(Lit(1), Lit(1)))]) == Just([1, 2])
```

:::hint
For the four operators, write one helper `binary(op, a, b)` that binds both sub-results and then
calls `op(x, y)`, where `op` returns a `Maybe`. Then `Add` is `binary(lambda x, y: Just(x + y),
a, b)` and `Div` uses `safe_div`. For `sequence_maybe`, fold from the right: start with
`Just([])`, and for each `m`, bind it and bind the rest, then return `Just([x] + rest)`.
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

@dataclass(frozen=True)
class Lit:
    n: int

@dataclass(frozen=True)
class Add:
    a: object
    b: object

@dataclass(frozen=True)
class Sub:
    a: object
    b: object

@dataclass(frozen=True)
class Mul:
    a: object
    b: object

@dataclass(frozen=True)
class Div:
    a: object
    b: object

def bind(m, f):
    match m:
        case Nothing():
            return m
        case Just(x):
            return f(x)
    raise TypeError(f"not a Maybe: {m!r}")

def safe_div(x, y):
    return Nothing() if y == 0 else Just(x // y)

def binary(op, a, b):
    return bind(eval_expr(a), lambda x: bind(eval_expr(b), lambda y: op(x, y)))

def eval_expr(e):
    match e:
        case Lit(n):
            return Just(n)
        case Add(a, b):
            return binary(lambda x, y: Just(x + y), a, b)
        case Sub(a, b):
            return binary(lambda x, y: Just(x - y), a, b)
        case Mul(a, b):
            return binary(lambda x, y: Just(x * y), a, b)
        case Div(a, b):
            return binary(safe_div, a, b)
    raise TypeError(f"not an expression: {e!r}")

def sequence_maybe(ms):
    result = Just([])
    for m in reversed(ms):
        result = (lambda m, rest: bind(m, lambda x: bind(rest, lambda xs: Just([x] + xs))))(m, result)
    return result
```
In Haskell, `sequence` for `Maybe` is a `foldr` in do-notation:

```haskell
sequenceMaybe :: [Maybe a] -> Maybe [a]
sequenceMaybe = foldr step (Just [])
  where
    step m rest = do
      x  <- m
      xs <- rest
      return (x : xs)
```
The `binary` helper is the point of the exercise: the plumbing of failure is written once, in
`bind`, and each operator only says what to do with two plain numbers. Note that
`Mul(Lit(0), Div(...))` still fails: `bind` evaluates both sides before multiplying. (The
`lambda m, rest:` wrapper in the loop fixes the current values, avoiding lesson 2's late-binding
closure trap.)
:::
:::

:::exercise [hard] The State monad: labelling a tree
Some computations thread a value through every step: a counter, a random-number seed, a symbol
table. Passing it in and out by hand is tedious and easy to get wrong. The **State monad** hides
the plumbing. A stateful computation is a function from a state `s` to a pair `(result,
new_state)`. Write, in Python:

- `pure(x)`: return `x`, leaving the state alone;
- `bind(m, f)`: run `m` on the state, pass its result to `f`, and run the computation `f` returns
  on the new state;
- `fresh`: a computation that returns the current counter and adds 1 to it;
- `label(t)`: a computation that replaces every value `v` in a tree with `(n, v)`, numbering the
  nodes in order (left subtree, then the node, then the right subtree), using only `pure`,
  `bind` and `fresh`.

`run_state(m, s)` is given: it just calls `m(s)`.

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

def run_state(m, s):
    return m(s)

def pure(x):
    pass

def bind(m, f):
    pass

fresh = None

def label(t):
    pass
```

```python tests
assert run_state(pure("x"), 7) == ("x", 7)
assert run_state(fresh, 5) == (5, 6)
two = bind(fresh, lambda a: bind(fresh, lambda b: pure((a, b))))
assert run_state(two, 10) == ((10, 11), 12)
L = Leaf()
t = Node(Node(L, "a", L), "b", Node(L, "c", Node(L, "d", L)))
labelled, count = run_state(label(t), 0)
assert count == 4
assert labelled == Node(Node(L, (0, "a"), L), (1, "b"), Node(L, (2, "c"), Node(L, (3, "d"), L)))
assert run_state(label(t), 100)[1] == 104
assert run_state(label(L), 0) == (L, 0)
```

:::hint
`pure(x)` is `lambda s: (x, s)`. `bind(m, f)` is a function of `s`: compute `a, s2 = m(s)`, then
return `f(a)(s2)`. `fresh` is `lambda n: (n, n + 1)`. In `label`, a `Leaf` becomes `pure(Leaf())`;
for a `Node`, bind the labelled left subtree, then `fresh`, then the labelled right subtree, and
finally `pure` the new node.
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

def run_state(m, s):
    return m(s)

def pure(x):
    return lambda s: (x, s)

def bind(m, f):
    def run(s):
        a, s2 = m(s)
        return f(a)(s2)
    return run

fresh = lambda n: (n, n + 1)

def label(t):
    match t:
        case Leaf():
            return pure(t)
        case Node(l, v, r):
            return bind(label(l), lambda l2:
                   bind(fresh, lambda n:
                   bind(label(r), lambda r2:
                   pure(Node(l2, (n, v), r2)))))
    raise TypeError(f"not a tree: {t!r}")
```
In Haskell, with the standard trick for supplying the `Functor` and `Applicative` instances that
every `Monad` needs:

```haskell
import Control.Monad (ap, liftM)

newtype State s a = State { runState :: s -> (a, s) }

instance Functor (State s) where
  fmap = liftM
instance Applicative (State s) where
  pure x = State (\s -> (x, s))
  (<*>)  = ap
instance Monad (State s) where
  m >>= f = State (\s -> let (a, s') = runState m s in runState (f a) s')

fresh :: State Int Int
fresh = State (\n -> (n, n + 1))

label :: Tree a -> State Int (Tree (Int, a))
label Leaf = return Leaf
label (Node l v r) = do
  l' <- label l
  n  <- fresh
  r' <- label r
  return (Node l' (n, v) r')
```
The do-block reads like imperative code with a global counter, yet it is pure: `>>=` threads
the counter from step to step, and `label` never mentions it. (`newtype` is like `data` for a
type with one constructor and one field.)
:::
:::

:::exercise [hard] A knight's quest with the list monad
Can a chess knight get from one square to another in exactly three moves? Squares are pairs
`(column, row)` with both from 1 to 8. Write `bind_list(xs, f)` (the list monad's `>>=`:
apply `f` to each element and concatenate the resulting lists), `moves(pos)` (all squares a knight
can reach in one move, staying on the board), `in_n(n, start)` (every square reachable in exactly
`n` moves, built by binding `moves` `n` times, duplicates allowed) and `can_reach(start, end, n)`.

```python starter
def bind_list(xs, f):
    pass

def moves(pos):
    pass

def in_n(n, start):
    pass

def can_reach(start, end, n):
    pass
```

```python tests
assert bind_list([1, 2], lambda x: [x, x * 10]) == [1, 10, 2, 20]
assert bind_list([], lambda x: [x]) == []
assert sorted(moves((1, 1))) == [(2, 3), (3, 2)]
assert len(moves((4, 4))) == 8
assert in_n(0, (5, 5)) == [(5, 5)]
assert sorted(in_n(1, (1, 1))) == [(2, 3), (3, 2)]
assert len(in_n(3, (1, 1))) == 64 and len(set(in_n(3, (1, 1)))) == 22
assert can_reach((6, 2), (6, 1), 3) is True
assert can_reach((6, 2), (7, 3), 3) is False
assert not can_reach((1, 1), (1, 2), 2), "a knight changes square colour on every move"
```

:::hint
`bind_list` is a nested comprehension: `[y for x in xs for y in f(x)]`. For `moves`, list the
eight offsets `(±1, ±2)` and `(±2, ±1)` and keep the results that stay on the board. `in_n` starts
from `[start]` and binds `moves` `n` times, a loop or a `reduce`.
:::

:::solution
```python
from functools import reduce

def bind_list(xs, f):
    return [y for x in xs for y in f(x)]

OFFSETS = [(1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)]

def moves(pos):
    c, r = pos
    return [(c + dc, r + dr) for dc, dr in OFFSETS
            if 1 <= c + dc <= 8 and 1 <= r + dr <= 8]

def in_n(n, start):
    return reduce(lambda positions, _: bind_list(positions, moves), range(n), [start])

def can_reach(start, end, n):
    return end in in_n(n, start)
```
In Haskell, `guard` (from `Control.Monad`) discards the current branch of a list do-block when its
condition is false:

```haskell
import Control.Monad (guard)

type Pos = (Int, Int)

moveKnight :: Pos -> [Pos]
moveKnight (c, r) = do
  (dc, dr) <- [(1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)]
  let (c', r') = (c + dc, r + dr)
  guard (c' `elem` [1 .. 8] && r' `elem` [1 .. 8])
  return (c', r')

inN :: Int -> Pos -> [Pos]
inN n start = iterate (>>= moveKnight) [start] !! n

canReach :: Int -> Pos -> Pos -> Bool
canReach n start end = end `elem` inN n start
```
The list monad models **nondeterminism**: each `<-` means "try every possibility". The 64 paths
of length 3 from a corner end on only 22 distinct squares; longer searches should remove
duplicates at each step. The puzzle is adapted from Miran Lipovača's *Learn You a Haskell for
Great Good!*.
:::
:::

:::summary
- A **type class** names a set of operations; an **instance** implements them for one type. A **constraint** such as `Eq a =>` restricts a type variable to instances of a class, and the compiler passes the right implementation (a **dictionary**) automatically.
- `deriving` writes standard instances (`Eq`, `Ord`, `Show`) for you; your own classes give **ad hoc polymorphism**.
- A **monoid** has an associative `<>` and an identity `mempty`; `foldMap` maps and combines, and associativity makes the fold parallelisable.
- A **functor** supports `fmap`, which applies a function inside a structure without changing its shape; the two **functor laws** say exactly that.
- A **monad** adds `>>=` (bind), which chains steps that each return a value in a context, and `return`/`pure`. `Maybe` handles failure, `Either` failure with a reason, lists many results, `State` a threaded value.
- **Do-notation** is syntax for chains of `>>=`; code written for any monad works for all of them.
- `IO a` is a **description of an action**; only `main` runs, so Haskell stays pure while still talking to the world.
:::
