---
title: "Project: An expression evaluator and simplifier"
---

Computer algebra systems, spreadsheet engines, database query optimisers and compilers all do
the same thing at heart: they read a formula, turn it into a tree, rewrite the tree into a
simpler one that means the same, and evaluate it. In this project you build a small version of
that pipeline in Haskell. It uses every idea from the module: algebraic data types for the
expression tree, pattern matching for the rewrite rules, folds and recursion over the tree,
`Either` and do-notation for errors, type classes for printing and comparing, and `IO` for a
thin interactive shell around a pure core. Build it yourself first; a reference solution is at
the very end, folded away.

## What you'll build

A program `Calc.hs` that runs as an interactive calculator over whole numbers. It understands
`+`, `-`, `*`, `/` (integer division), unary minus, brackets and variables. Each line you type
is either a definition, `name = expression`, or an expression to evaluate. Before evaluating, the
program simplifies the expression and shows the simplified form when that tells you something:

```text
$ runghc Calc.hs
calc> 2 * (3 + 4)
= 14
calc> x * 1 + 0
simplified: x
error: unbound variable x
calc> x = 5
x = 5
calc> (x + 0) * (2 + 3)
simplified: x * 5
= 25
calc> x + (y - y) * 7
simplified: x
error: unbound variable y
calc> 7 / (x - 5)
error: division by zero
calc> 2 +
error: unexpected end of input
calc> :q
```

Look at the fifth input: the simplifier knows that `(y - y) * 7` is 0 whatever `y` is, but the
calculator still reports that `y` is unbound, because it evaluates what you typed, not the
simplified form. Why that is the right choice is one of the design questions in this project.

## Specification

Your program must have these parts, each a pure function except the last:

1. **The data type.** `data Expr` with constructors for integer literals (`Num Integer`),
   variables (`Var String`), `Add`, `Sub`, `Mul`, `Div` and `Neg`. Use `Integer`, so there is no
   overflow.
2. **Evaluation.** `eval :: Env -> Expr -> Either String Integer`, where `type Env = [(String,
   Integer)]`. Division rounds down, like Haskell's `div`. Errors are `Left "division by zero"`
   and `Left ("unbound variable " ++ name)`.
3. **Pretty printing.** `pretty :: Expr -> String` with the **fewest brackets** needed: `*` and
   `/` bind tighter than `+` and `-`, all four are left-associative, and unary minus binds tightest.
   So `Sub (Num 1) (Sub (Num 2) (Num 3))` prints as `1 - (2 - 3)`, but `Sub (Sub (Num 1) (Num 2))
   (Num 3)` prints as `1 - 2 - 3`.
4. **Simplification.** `simplify :: Expr -> Expr`, applying at least these rules anywhere in the
   tree, repeatedly, until nothing changes:
   * constant folding: an operator whose operands are both numbers becomes a number (but leave
     a division by zero alone);
   * identities: $e + 0 = 0 + e = e$, $e - 0 = e$, $0 - e = -e$, $e \cdot 1 = 1 \cdot e = e$,
     $e / 1 = e$, $--e = e$;
   * absorbing zero: $e \cdot 0 = 0 \cdot e = 0$; and $e - e = 0$ when both sides are the same
     expression.
5. **Parsing.** `parse :: String -> Either String Expr`, accepting the syntax that `pretty`
   produces, with any spacing, and giving a helpful error for bad input.
6. **The shell.** `main :: IO ()` reads lines until `:q` or the end of input. A definition
   evaluates its right-hand side and remembers the variable; any other line is parsed,
   simplified and evaluated. Show `simplified: ...` only when the simplified form differs from
   the input and is not just a number. **All decisions live in pure functions**; `main` only
   reads, prints and loops.

The **correctness property** of the simplifier: whenever `eval env e` gives `Right v`,
`eval env (simplify e)` must also give `Right v`. (If `e` itself fails, the simplifier may do
anything sensible; `(1 / 0) * 0` may become `0`.)

## Leads

**First step.** Write the `Expr` type with `deriving (Show, Eq)` and the `eval` function for
`Num`, `Add` and `Mul` only, returning a plain `Integer`. Load it into GHCi and try
`eval (Add (Num 2) (Mul (Num 3) (Num 4)))`. Then grow the program one milestone at a time,
reloading (`:r`) after each change. Keep everything in one file until it works.

### Milestone 1: errors with Either

Add `Sub`, `Neg` and `Div`, and change `eval` to return `Either String Integer`, so that
division by zero is a `Left` instead of a crash.

:::hint
Every binary operator has the same shape: evaluate both sides, then combine. Write one helper,
`binary :: Env -> (Integer -> Integer -> Integer) -> Expr -> Expr -> Either String Integer`, as a
do-block (lesson 6), and use it for `Add`, `Sub` and `Mul`. `Div` needs its own do-block, because
its last step can fail: check the divisor before calling `div`.
:::

### Milestone 2: variables

Add `Var String` and an environment. Test with `eval [("x", 5)] (Mul (Var "x") (Var "x"))`.

:::hint
The Prelude's `lookup :: Eq a => a -> [(a, b)] -> Maybe b` does the search. Turn its `Maybe`
into an `Either` with a `case`, or with `maybe (Left ...) Right`. Every equation of `eval` now
takes `env` and passes it on in the recursive calls.
:::

### Milestone 3: pretty printing

Write `pretty` so that `pretty (Mul (Add (Num 2) (Num 3)) (Num 4))` is `"(2 + 3) * 4"` and
`pretty (Add (Num 2) (Mul (Num 3) (Num 4)))` is `"2 + 3 * 4"`.

:::hint
Give each operator a precedence number: 6 for `+` and `-`, 7 for `*` and `/`, 8 for unary minus.
Write a helper `go :: Int -> Expr -> String` that takes the precedence of the *context*, and
brackets the expression when its own precedence is lower than the context's. For a
left-associative operator at level $p$, print the left operand in context $p$ and the right
operand in context $p + 1$: that is what puts brackets round `2 - 3` in `1 - (2 - 3)` but not
round `1 - 2` in `1 - 2 - 3`. Start with `pretty = go 0`.
:::

### Milestone 4: one simplification step

Write `rule :: Expr -> Expr`, which applies one rewrite rule at the **root** of an expression
only, and test each rule on its own in GHCi.

:::hint
One equation per rule, with nested patterns from lesson 5: `rule (Add e (Num 0)) = e`,
`rule (Mul (Num a) (Num b)) = Num (a * b)`, and so on, ending with the catch-all `rule e = e`.
Order matters: constant folding goes before the identities. For "leave a division by zero
alone", a guard on the constant-folding equation, `rule (Div (Num a) (Num b)) | b /= 0 = ...`,
falls through to the next equation when the guard is false. For $e - e$, use a guard with `==`,
which works because you derived `Eq`.
:::

### Milestone 5: simplify the whole tree

Apply `rule` everywhere, bottom-up, and repeat until nothing changes. Check that
`simplify (Mul (Add (Var "x") (Num 0)) (Add (Num 2) (Num 3)))` is `Mul (Var "x") (Num 5)`.

:::hint
A function `step` that rebuilds each node from its *simplified* children and then calls `rule`
on the result does one bottom-up pass: `step (Add a b) = rule (Add (step a) (step b))`. It is a
fold over `Expr` (lesson 3). One pass is not always enough, because simplifying the children can
create a new opportunity at the root. So iterate: `simplify e = if e' == e then e else simplify
e'`, where `e' = step e`. This stops because every rule makes the tree smaller.
:::

### Milestone 6: tokens and parsing

Write `tokenize :: String -> Either String [Token]` and a recursive-descent parser. Check that
`parse "2 + 3 * (x - 1)"` gives the tree you expect, and that `parse (pretty e)` evaluates to the
same value as `e`.

:::hint
A token is a number, a name or one symbol: `data Token = TNum Integer | TName String | TOp Char`.
`span isDigit` and `span isAlphaNum` (from `Data.Char`) split off a number or a name. For the
parser, use one function per precedence level, each taking a token list and returning
`Either String (Expr, [Token])`, the tree and the tokens left over:

```text
expr   = term   { ("+" | "-") term }
term   = factor { ("*" | "/") factor }
factor = "-" factor | number | name | "(" expr ")"
```

The `{ ... }` repetitions become a helper that loops while the next token is one of its
operators, building the tree to the **left** as it goes, which makes the operators
left-associative. Chain the steps of each function in the `Either` monad with do-notation.
:::

### Milestone 7: the shell

Write `main`: a prompt, a loop, definitions and `:q`.

:::hint
Put all the logic in a pure function `handle :: Env -> String -> ([String], Env)` that takes the
current environment and one input line and returns the lines to print and the new environment.
Then `main` is a short recursive `loop :: Env -> IO ()`. Print the prompt with `putStr` followed
by `hFlush stdout` (from `System.IO`), or it may not appear before the input is read, and use
`isEOF` to stop cleanly at the end of input. To spot a definition, `break (== '=') line` splits
at the first `=`.
:::

## How to test

Test each function in GHCi as you write it, with a list of cases and their expected results:

| Input | Expected |
|---|---|
| `eval [] (Div (Num 7) (Num 2))` | `Right 3` |
| `eval [] (Div (Num (-7)) (Num 2))` | `Right (-4)` (rounds down) |
| `eval [] (Div (Num 1) (Sub (Num 2) (Num 2)))` | `Left "division by zero"` |
| `eval [("x", 4)] (Mul (Var "x") (Var "y"))` | `Left "unbound variable y"` |
| `pretty <$> parse "(1 - 2) - 3"` | `Right "1 - 2 - 3"` |
| `pretty <$> parse "1 - (2 - 3)"` | `Right "1 - (2 - 3)"` |
| `pretty <$> parse "-(a + b) * c"` | `Right "-(a + b) * c"` |
| `simplify <$> parse "1 - (2 - 3)"` | `Right (Num 2)` |
| `simplify <$> parse "0 - x * 1"` | `Right (Neg (Var "x"))` |
| `parse "2 + * 3"` | a `Left` with a message, not a crash |
| `simplify (Div (Num 5) (Num 0))` | unchanged |

Hand-picked cases miss things. **Property-based testing** generates hundreds of random
expressions and checks a property for each. The idea, in Python: here is a simplifier with a
rule that is true for real numbers but **false** for integer division, $(a / b) \cdot b = a$.
Random testing finds a counterexample almost at once:

```python run
import random

# Expressions as tuples: ("num", n), ("var", "x"), (op, left, right) with op in + - * /
def ev(e, env):
    """The value of e, or None if evaluating it fails."""
    if e[0] == "num":
        return e[1]
    if e[0] == "var":
        return env.get(e[1])
    a, b = ev(e[1], env), ev(e[2], env)
    if a is None or b is None or (e[0] == "/" and b == 0):
        return None
    return {"+": a + b, "-": a - b, "*": a * b, "/": a // b if b else None}[e[0]]

def simplify(e):
    if e[0] in ("num", "var"):
        return e
    e = (e[0], simplify(e[1]), simplify(e[2]))
    if e[0] == "*" and e[1][0] == "/" and e[1][2] == e[2]:
        return e[1][1]                       # the buggy rule: (a / b) * b  ->  a
    return e

def gen(depth):
    if depth == 0 or random.random() < 0.3:
        return random.choice([("num", random.randint(-9, 9)), ("var", "x")])
    return (random.choice("+-*/"), gen(depth - 1), gen(depth - 1))

def show(e):
    return str(e[1]) if e[0] in ("num", "var") else f"({show(e[1])} {e[0]} {show(e[2])})"

random.seed(2)
env = {"x": 3}
for trial in range(1, 1001):
    a, b = gen(2), gen(2)
    e = ("*", ("/", a, b), b)                # make the rule's pattern likely to appear
    v = ev(e, env)
    if v is not None and ev(simplify(e), env) != v:
        print(f"trial {trial}: counterexample {show(e)} with x = 3")
        print(f"  original = {v}, simplified = {ev(simplify(e), env)}")
        break
```

In Haskell the standard tool is **QuickCheck** (by Koen Claessen and John Hughes), installed with
`cabal install --lib QuickCheck`. You tell it how to generate random expressions, by writing an
`Arbitrary` instance, and state properties as ordinary Boolean functions:

```haskell
import Test.QuickCheck

instance Arbitrary Expr where
  arbitrary = sized gen
    where
      gen 0 = oneof [Num <$> choose (-5, 5), Var <$> elements ["x", "y"]]
      gen n = oneof
        [ gen 0
        , Add <$> sub <*> sub, Sub <$> sub <*> sub
        , Mul <$> sub <*> sub, Div <$> sub <*> sub
        , Neg <$> gen (n - 1)
        ]
        where
          sub = gen (n `div` 2)

testEnv :: Env
testEnv = [("x", 3), ("y", -2)]

prop_simplifyKeepsValue :: Expr -> Bool
prop_simplifyKeepsValue e =
  case eval testEnv e of
    Left _  -> True
    Right v -> eval testEnv (simplify e) == Right v

prop_simplifyIdempotent :: Expr -> Bool
prop_simplifyIdempotent e = simplify (simplify e) == simplify e

prop_roundTrip :: Expr -> Bool
prop_roundTrip e = (parse (pretty e) >>= eval testEnv) == eval testEnv e
```

Then `quickCheck prop_simplifyKeepsValue` in GHCi runs 100 random tests and, if one fails,
**shrinks** it to a small counterexample. Add each new rewrite rule, then rerun all three
properties.

## Stretch goals

* **Powers.** Add `^` with higher precedence than `*` and **right** associativity, so `2 ^ 3 ^ 2`
  is $2^9 = 512$. What should `eval` do with a negative exponent? Add simplification rules
  $e^1 = e$ and $e^0 = 1$, and decide what $0^0$ should be (Haskell's `^` says 1).
* **Collecting like terms.** Make `x + x` simplify to `2 * x` and `2 * x + 3 * x` to `5 * x`.
  Rewrite rules alone get tangled here; instead convert to a **normal form**, a sum of
  coefficient-times-variable terms stored in a `Data.Map`, and convert back.
* **Exact fractions.** Replace `Integer` with `Rational` (from `Data.Ratio`), so that `7 / 2`
  is $7/2$ and $(a / b) \cdot b = a$ becomes a valid rule. Print fractions as `7/2`.
* **Symbolic differentiation.** Add a command `:d x expression` that prints the derivative with
  respect to `x`, simplified, extending lesson 5's exercise with `Sub`, `Div` (quotient rule) and
  `Neg`.
* **Exact round trips.** Make `parse (pretty e) == e` hold exactly, not just up to value. The
  difficulty is negative literals: decide whether `-3` means `Num (-3)` or `Neg (Num 3)`, and make
  the printer and parser agree.
* **Error positions.** Make parse errors say where they happened: `2 + * 3` should report the
  column of the `*`.

:::challenge Build your own
Now take the ideas further in a direction of your own. Each idea comes with a lead.

1. **A parser combinator library.** Your hand-written parser repeats the same plumbing in every
   function. Replace it with a parser monad. *Lead:* read chapter 13, "Monadic parsing", of
   Graham Hutton's *Programming in Haskell* (2nd edition). Define `newtype Parser a = P (String ->
   [(a, String)])`, write its `Functor`, `Applicative` and `Monad` instances, then `item`, `sat`,
   `many` and `some`. First milestone: re-implement `parse` in a dozen lines and check it passes
   your round-trip property. Then compare with the industrial library megaparsec.
2. **A verified compiler to a stack machine.** Compile `Expr` to a list of instructions for a
   stack machine (`PUSH n`, `ADD`, `MUL`, ...) and run them. *Lead:* Hutton's chapters 16
   ("Reasoning about programs") and 17 ("Calculating compilers") show how to *derive* the compiler
   from the evaluator by equational reasoning. First milestone: `comp :: Expr -> [Instr]` and
   `exec :: [Instr] -> [Integer] -> [Integer]` with the QuickCheck property `exec (comp e) [] ==
   [value of e]` for expressions without variables or division.
3. **Equality saturation.** Your simplifier applies rules greedily, so the order of the rules can
   change the answer and a good rewrite can be missed. The research answer is the **e-graph**, a
   data structure that stores many equivalent forms of an expression at once. *Lead:* read the
   paper *egg: Fast and Extensible Equality Saturation* by Max Willsey and colleagues (POPL 2021)
   and look at its open-source Rust library egg. First milestone: in Haskell, implement
   hash-consing of expressions plus a union-find structure, so that `x * 1` and `x` can be
   recorded as equal without deleting either. Then apply your rules to every class until nothing
   new appears, and extract the smallest expression.
4. **A typed expression language.** Add booleans, comparisons and `if`, so that `if x < 3 then 1
   else 2` works and `1 + (2 < 3)` is rejected. *Lead:* first write a type checker
   `typeOf :: Expr -> Either String Type` with `data Type = TInt | TBool`, run before evaluation.
   Then learn about generalised algebraic data types (GADTs) in the GHC user's guide, and write
   `data Expr a` where the Haskell compiler itself rejects ill-typed expressions. First
   milestone: an evaluator `eval :: Expr a -> a` with no `Either` at all.
5. **A tiny computer algebra system.** Decide automatically whether two polynomial expressions
   are equal, for example that $(x + 1)^2 = x^2 + 2x + 1$. *Lead:* section 2.5.3 of Abelson and
   Sussman's *Structure and Interpretation of Computer Programs* ("Example: Symbolic Algebra")
   represents polynomials as term lists. First milestone: `normalise :: Expr -> Map [String]
   Integer`, mapping each monomial (a sorted list of variable names) to its coefficient, so that
   equality of polynomials becomes equality of maps.
:::

## Reference solution

Open this only once you have a working calculator of your own. There are many good designs;
compare the structure with yours rather than the details. It uses only the standard `base`
library; run it with `runghc Calc.hs`.

:::solution Show a reference solution
```haskell
-- Calc.hs: an interactive evaluator and simplifier for integer arithmetic.
module Main where

import Data.Char (isAlpha, isAlphaNum, isDigit, isSpace)
import System.IO (hFlush, isEOF, stdout)

---------------------------------------------------------------- the language

data Expr
  = Num Integer
  | Var String
  | Add Expr Expr
  | Sub Expr Expr
  | Mul Expr Expr
  | Div Expr Expr
  | Neg Expr
  deriving (Show, Eq)

type Env = [(String, Integer)]

---------------------------------------------------------------- evaluation

eval :: Env -> Expr -> Either String Integer
eval _   (Num n)   = Right n
eval env (Var v)   = maybe (Left ("unbound variable " ++ v)) Right (lookup v env)
eval env (Add a b) = binary env (+) a b
eval env (Sub a b) = binary env (-) a b
eval env (Mul a b) = binary env (*) a b
eval env (Neg a)   = negate <$> eval env a
eval env (Div a b) = do
  x <- eval env a
  y <- eval env b
  if y == 0 then Left "division by zero" else Right (x `div` y)

binary :: Env -> (Integer -> Integer -> Integer) -> Expr -> Expr -> Either String Integer
binary env op a b = do
  x <- eval env a
  y <- eval env b
  return (op x y)

---------------------------------------------------------------- printing

pretty :: Expr -> String
pretty = go 0
  where
    go :: Int -> Expr -> String
    go _ (Num n)   = show n
    go _ (Var v)   = v
    go p (Add a b) = bracket (p > 6) (go 6 a ++ " + " ++ go 7 b)
    go p (Sub a b) = bracket (p > 6) (go 6 a ++ " - " ++ go 7 b)
    go p (Mul a b) = bracket (p > 7) (go 7 a ++ " * " ++ go 8 b)
    go p (Div a b) = bracket (p > 7) (go 7 a ++ " / " ++ go 8 b)
    go p (Neg a)   = bracket (p > 8) ("-" ++ go 8 a)

    bracket :: Bool -> String -> String
    bracket True s  = "(" ++ s ++ ")"
    bracket False s = s

---------------------------------------------------------------- simplification

simplify :: Expr -> Expr
simplify e
  | e' == e   = e
  | otherwise = simplify e'
  where
    e' = step e

-- One bottom-up pass: simplify the children, then try the rules at the root.
step :: Expr -> Expr
step (Add a b) = rule (Add (step a) (step b))
step (Sub a b) = rule (Sub (step a) (step b))
step (Mul a b) = rule (Mul (step a) (step b))
step (Div a b) = rule (Div (step a) (step b))
step (Neg a)   = rule (Neg (step a))
step e         = e

-- One rewrite at the root. Every rule makes the tree smaller, so simplify stops.
rule :: Expr -> Expr
rule (Add (Num a) (Num b))          = Num (a + b)
rule (Sub (Num a) (Num b))          = Num (a - b)
rule (Mul (Num a) (Num b))          = Num (a * b)
rule (Div (Num a) (Num b)) | b /= 0 = Num (a `div` b)
rule (Neg (Num a))                  = Num (negate a)
rule (Add (Num 0) e)                = e
rule (Add e (Num 0))                = e
rule (Sub e (Num 0))                = e
rule (Sub (Num 0) e)                = Neg e
rule (Mul (Num 1) e)                = e
rule (Mul e (Num 1))                = e
rule (Mul (Num 0) _)                = Num 0
rule (Mul _ (Num 0))                = Num 0
rule (Div e (Num 1))                = e
rule (Neg (Neg e))                  = e
rule (Sub a b) | a == b             = Num 0
rule e                              = e

---------------------------------------------------------------- parsing

data Token = TNum Integer | TName String | TOp Char
  deriving (Show, Eq)

tokenize :: String -> Either String [Token]
tokenize [] = Right []
tokenize (c : cs)
  | isSpace c = tokenize cs
  | isDigit c =
      let (ds, rest) = span isDigit (c : cs)
      in  (TNum (read ds) :) <$> tokenize rest
  | isAlpha c =
      let (name, rest) = span isAlphaNum (c : cs)
      in  (TName name :) <$> tokenize rest
  | c `elem` "+-*/()=" = (TOp c :) <$> tokenize cs
  | otherwise = Left ("unexpected character " ++ show c)

showToken :: Token -> String
showToken (TNum n)  = show n
showToken (TName v) = v
showToken (TOp c)   = [c]

-- A parser takes tokens and returns a result and the tokens it did not use.
type Parser a = [Token] -> Either String (a, [Token])

parseExpr :: Parser Expr
parseExpr ts = do
  (lhs, rest) <- parseTerm ts
  exprLoop lhs rest

exprLoop :: Expr -> Parser Expr
exprLoop lhs (TOp '+' : ts) = do
  (rhs, rest) <- parseTerm ts
  exprLoop (Add lhs rhs) rest
exprLoop lhs (TOp '-' : ts) = do
  (rhs, rest) <- parseTerm ts
  exprLoop (Sub lhs rhs) rest
exprLoop lhs ts = Right (lhs, ts)

parseTerm :: Parser Expr
parseTerm ts = do
  (lhs, rest) <- parseFactor ts
  termLoop lhs rest

termLoop :: Expr -> Parser Expr
termLoop lhs (TOp '*' : ts) = do
  (rhs, rest) <- parseFactor ts
  termLoop (Mul lhs rhs) rest
termLoop lhs (TOp '/' : ts) = do
  (rhs, rest) <- parseFactor ts
  termLoop (Div lhs rhs) rest
termLoop lhs ts = Right (lhs, ts)

parseFactor :: Parser Expr
parseFactor (TOp '-' : ts) = do
  (e, rest) <- parseFactor ts
  return (Neg e, rest)
parseFactor (TNum n : ts)  = Right (Num n, ts)
parseFactor (TName v : ts) = Right (Var v, ts)
parseFactor (TOp '(' : ts) = do
  (e, rest) <- parseExpr ts
  case rest of
    TOp ')' : rest' -> Right (e, rest')
    _               -> Left "missing )"
parseFactor (t : _) = Left ("unexpected " ++ showToken t)
parseFactor []      = Left "unexpected end of input"

parse :: String -> Either String Expr
parse s = do
  ts <- tokenize s
  (e, rest) <- parseExpr ts
  case rest of
    []      -> Right e
    (t : _) -> Left ("unexpected " ++ showToken t)

---------------------------------------------------------------- the pure core of the shell

-- Given the variables so far and one input line: the lines to print and the new variables.
handle :: Env -> String -> ([String], Env)
handle env line =
  case break (== '=') line of
    (lhs, '=' : rhs)
      | [v@(c : _)] <- words lhs, isAlpha c, all isAlphaNum v ->
          case parse rhs >>= eval env of
            Left err -> (["error: " ++ err], env)
            Right n  -> ([v ++ " = " ++ show n], (v, n) : env)
    _ ->
      case parse line of
        Left err -> (["error: " ++ err], env)
        Right e  ->
          let s     = simplify e
              shown = ["simplified: " ++ pretty s | s /= e, not (isNum s)]
              value = either ("error: " ++) (("= " ++) . show) (eval env e)
          in  (shown ++ [value], env)

isNum :: Expr -> Bool
isNum (Num _) = True
isNum _       = False

---------------------------------------------------------------- the imperative shell

main :: IO ()
main = loop []

loop :: Env -> IO ()
loop env = do
  putStr "calc> "
  hFlush stdout
  done <- isEOF
  if done
    then putStrLn ""
    else do
      line <- getLine
      case words line of
        [":q"] -> return ()
        []     -> loop env
        _      -> do
          let (output, env') = handle env line
          mapM_ putStrLn output
          loop env'
```

How it fits together:

* **Data first.** Everything follows the shape of `Expr`: `eval`, `pretty`, `step` and the
  parser's output all have one case per constructor.
* **Errors are values.** `eval`, `tokenize` and every parser function return `Either String`,
  chained with do-notation or `<$>`. Nothing in the program throws an exception.
* **Rules are data-shaped.** `rule` is a list of nested patterns read straight off the
  specification. Because every rule shrinks the tree, `simplify` must reach a fixed point.
* **A pure core in an imperative shell.** `handle` is a pure function from the environment and a
  line to the output and the new environment, so it can be tested in GHCi without typing into a
  prompt. `loop` threads the environment through recursive calls: a hand-written version of the
  State monad from lesson 6.
* **Evaluating the input, not the simplified form.** `handle` shows `simplify e` but evaluates
  `e`. The simplifier is allowed to turn an error into a value (`(1 / 0) * 0` becomes `0`), so
  evaluating its output could hide a mistake in the user's input.
:::
