---
title: "Scope: where variables live"
minutes: 45
objectives:
  - "Explain what a local variable is and why it disappears when its function returns"
  - "Describe how each call gets its own fresh set of local variables (a frame)"
  - "Predict when a name refers to a local or a global variable, and explain `UnboundLocalError`"
  - "Use the LEGB rule to work out which variable a name refers to"
  - "Avoid global state by passing values in as arguments and returning them out"
---

A student is writing a quiz game. They keep the score in a variable and write a function to
add a point:

```python run expect-error
score = 0

def add_point():
    score = score + 1

add_point()
print(score)
```

It crashes with `UnboundLocalError: cannot access local variable 'score' where it is not
associated with a value`. But `score` is right there on the first line, holding 0! The
puzzle is real, it trips up experienced programmers too, and the explanation teaches you
one of the most important ideas in programming: every variable lives somewhere, and a
function has its own private place where its variables live. That place is called its
**scope**.

## Local variables

A variable created inside a function's body, by assigning to it, is a **local variable**.
It exists only while that function is running, and only code inside that function can see
it. When the function returns, its local variables are thrown away.

```python run expect-error
def make_greeting(name):
    message = "Hello, " + name + "!"
    return message

print(make_greeting("Lena"))
print(message)      # message only existed inside make_greeting
```

The first `print` works. The second fails with `NameError: name 'message' is not defined`.
`message` was created inside `make_greeting`, lived while it ran, and was discarded when it
returned. Only the **value** it held escaped, through `return`.

**Parameters are local variables too.** `name` above exists only inside `make_greeting`.
It just happens to get its first value from the argument rather than from an assignment in
the body.

The **scope** of a variable is the region of the program where that variable's name can be
used. A local variable's scope is the body of its function.

### Why is this a good thing?

At first, local variables may feel like a restriction. In fact they are what makes
functions safe to use. Imagine you call a function written by someone else, and it happens
to use a variable called `total` internally. If its `total` could overwrite *your* `total`,
every function call would be a potential bug, and you would have to read the source code of
every function you use. Local scope means a function is a sealed box: values go in through
parameters and come out through `return`, and nothing else leaks. That is what makes
abstraction work.

```python run
def count_spaces(text):
    total = 0
    for ch in text:
        if ch == " ":
            total = total + 1
    return total

total = 100                       # my own, unrelated variable
spaces = count_spaces("a b c d")
print("spaces:", spaces)
print("my total is still:", total)
```

The function's `total` and the program's `total` are two different variables that happen
to share a name. They never interfere.

## Every call gets its own frame

Each time a function is called, Python creates a fresh, private storage area for that
call's local variables. This storage area is called a **frame** (or **stack frame**). When
the call returns, its frame is destroyed. Here is a picture of the memory while this program
runs:

```python run
def area(width, height):
    result = width * height
    return result

def room_cost(width, height, price):
    a = area(width, height)
    return a * price

cost = room_cost(4, 3, 25)
print(cost)
```

At the moment Python is inside `area`, just before `return result`, memory looks like this:

```text
+-------------------------------------+
| area                                |   <- frame for the current call (top)
|   width = 4   height = 3            |
|   result = 12                       |
+-------------------------------------+
| room_cost                           |   <- waiting for area to return
|   width = 4   height = 3            |
|   price = 25  a = (not yet set)     |
+-------------------------------------+
| global (the main program)           |
|   area = <function>                 |
|   room_cost = <function>            |
|   cost = (not yet set)              |
+-------------------------------------+
```

Notice:

* `width` and `height` appear **twice**, in two different frames, with no conflict. Each
  frame is its own little world.
* The frames are stacked: the newest call is on top, and it must finish before the one
  below can continue. That is why this structure is called the **call stack**. When `area`
  returns 12, its frame is removed, and `room_cost` carries on with `a = 12`.
* The function names themselves are variables in the **global** frame. `def` is really an
  assignment: it creates a function and stores it under a name.

You'll use exactly this kind of diagram in lesson 6 to understand recursion, where a
function calls *itself* and many frames for the same function are stacked up at once.

## Global variables

A variable created at the top level of a program, outside any function, is a **global
variable**. Its scope is the whole file (technically, the whole **module**). Functions can
**read** global variables:

```python run
VAT_RATE = 0.15

def price_with_vat(price):
    return price * (1 + VAT_RATE)

print(price_with_vat(100))
print(price_with_vat(40))
```

Inside `price_with_vat`, Python looks for `VAT_RATE` among the local variables, doesn't
find it, and then looks among the globals, where it does. Reading a global like this is
perfectly fine when the global is a **constant**: a value that never changes while the
program runs. By convention, constants are written in `UPPER_CASE`.

### Assigning makes a variable local

Here is the rule that explains the opening puzzle:

> If a function **assigns** to a name anywhere in its body, that name is **local** to the
> function, everywhere in the body, for the whole call.

Python decides this before the function runs, by looking at the whole body. So in

```text
score = 0

def add_point():
    score = score + 1
```

the assignment `score = ...` makes `score` local to `add_point`. When the right-hand side
`score + 1` is evaluated, Python looks up the *local* `score`, which has not been given a
value yet. Hence the error: an **`UnboundLocalError`** means "you used a local variable
before assigning to it". Python does **not** fall back to the global `score`, because it
has already decided that, inside this function, `score` means the local one.

Assigning to a name that also exists globally creates a separate local variable that
**shadows** (hides) the global one inside the function:

```python run
x = 10

def f():
    x = 99          # a new, local x: the global x is untouched
    print("inside f, x =", x)

f()
print("outside, x =", x)
```

## The `global` statement, and why to avoid it

If you really want a function to change a global variable, you can say so with a
**`global`** declaration:

```python run
score = 0

def add_point():
    global score
    score = score + 1

add_point()
add_point()
print(score)
```

`global score` tells Python "inside this function, `score` means the global variable", so
the assignment changes the global one. It works. But most experienced programmers avoid
`global` almost entirely, for good reasons:

* **Hidden effects.** Reading `add_point()`, you cannot tell that it changes something. You
  have to read its body.
* **Hard to test.** The result depends on what happened before. Calling `add_point()` in a
  test changes the state for every test that follows.
* **Hard to reuse.** The function only works with that one global. You can't use it for two
  players.

The better pattern is the one you already know: **pass values in as arguments, and return
the new value out.**

```python run
def add_point(score):
    return score + 1

player1 = 0
player2 = 0
player1 = add_point(player1)
player1 = add_point(player1)
player2 = add_point(player2)
print(player1, player2)
```

Now `add_point` is pure, obviously correct, and works for any number of players. The
caller decides where the new score is stored.

:::example Removing a global from a program
**Problem.** This shopping-basket program works, but it relies on a global variable. Rewrite
it without `global`, so the functions can be tested and reused.

```text
total = 0

def add_item(price, quantity):
    global total
    total = total + price * quantity

add_item(3, 2)
add_item(10, 1)
print("Total:", total)
```

**Plan.** Whatever the function reads from the global becomes a **parameter**; whatever it
changes becomes its **return value**. The caller keeps the variable.

**Solution.**

1. `add_item` reads `total`, so add a parameter `total`.
2. It changes `total`, so return the new total instead of assigning to a global.
3. At each call site, pass the current total in and store the result: `total = add_item(total, 3, 2)`.

```python run
def add_item(total, price, quantity):
    return total + price * quantity

total = 0
total = add_item(total, 3, 2)
total = add_item(total, 10, 1)
print("Total:", total)

# Bonus: a second, independent basket is now trivial
other = add_item(0, 5, 4)
print("Other basket:", other)
```

**Check.** $0 + 3 \times 2 = 6$, then $6 + 10 \times 1 = 16$. Output `Total: 16`, the same as
before. The new version has no hidden state: everything `add_item` uses arrives as an
argument, and everything it produces leaves via `return`.
:::

## The LEGB rule

When Python meets a name, such as `x`, inside a function, how does it decide which `x` you
mean? It searches up to four scopes, in this order, and uses the first one where the name
exists:

```text
  L  Local      names assigned inside the current function (and its parameters)
  E  Enclosing  names in any function that *contains* the current one
  G  Global     names assigned at the top level of the file
  B  Built-in   names Python provides: print, len, range, int, max, sum, ...
```

This search order is called the **LEGB rule**. If the name is in none of the four, you get a
`NameError`.

You already know L, G and B. The **E** (enclosing) scope appears when you define a function
*inside* another function, which is legal in Python and sometimes useful for small helpers:

```python run
level = "global"

def outer():
    level = "enclosing"

    def inner():
        print("inner sees:", level)      # not local to inner -> try enclosing

    inner()

outer()
print("top level sees:", level)
```

`inner` has no local `level`, so Python looks in the enclosing function `outer`, finds
`level = "enclosing"`, and stops searching. At the top level, only the global `level` is
visible. Try deleting the line `level = "enclosing"`: now `inner` falls through to the global
and prints `global`.

### The built-in scope, and the danger of shadowing it

The **B** in LEGB is why you can use `print`, `len` and `max` everywhere without defining
them. But because the built-in scope is searched *last*, any variable you create with the
same name hides the built-in one. This is a classic and baffling bug:

```python run expect-error
max = 10                   # innocent-looking variable name...
print(max(3, 7))           # ...but now max is 10, not the built-in function
```

```text
TypeError: 'int' object is not callable
```

Python found `max` in the global scope (it is `10`) and never reached the built-in `max`.
Calling `10(3, 7)` makes no sense, hence "not callable". Common victims are `max`, `min`,
`sum`, `len`, `list`, `str`, `input` and `id`. Choose names like `largest`, `total` or
`user_id` instead.

:::example Tracing a scope puzzle
**Problem.** Predict the exact output of this program, then check by running it.

```python run
a = 1
b = 2

def f(a):
    b = a * 10
    c = a + b
    return c

def g():
    return a + b

print(f(5))
print(a, b)
print(g())
```

**Plan.** For each call, draw the frame and decide, for every name, whether it is local
(assigned in the body or a parameter) or found by LEGB in an outer scope.

**Solution.**

1. Globals: `a = 1`, `b = 2`, plus the functions `f` and `g`.
2. `f(5)`: `a` is a parameter, so **local**, `a = 5`. `b` is assigned in `f`, so `b` is
   **local**: `b = 50`. `c` is local: `c = 5 + 50 = 55`. Return 55. The frame is discarded.
   The globals were never touched.

   ```text
   f's frame:  a = 5   b = 50   c = 55
   globals:    a = 1   b = 2
   ```

3. `print(a, b)` at top level uses the globals: `1 2`.
4. `g()`: `g` assigns nothing, so `a` and `b` are not local. LEGB finds them in the global
   scope: `1 + 2 = 3`.

Output:

```text
55
1 2
3
```

**Check.** Running the program gives the same three lines. The key insight is step 2: the
local `a` and `b` in `f` shadow the globals for the duration of the call only.
:::

:::aside Going deeper: `nonlocal`, and why the rule is decided in advance
Just as `global` lets a function assign to a global name, `nonlocal x` lets a nested
function assign to a variable `x` of its *enclosing* function. You'll rarely need it until
you meet **closures** in the functional programming module.

Why does Python decide local-or-not by scanning the whole body in advance, rather than
line by line? Because a name must mean the same variable throughout a function. If
`score` meant the global on one line and a local on the next, code would be much harder to
reason about. Python compiles each function before running it, and at that moment it fixes
the scope of every name. You can even inspect the result: `f.__code__.co_varnames` lists a
function's local variable names.
:::

:::warning Common mistakes
1. **Using a local variable outside its function.** Symptom: `NameError` at the top level.
   Fix: `return` the value and store it in a variable at the call site.
2. **Changing a global without `global`.** Symptom: `UnboundLocalError` (if you read it
   first, as in `score = score + 1`) or a change that silently has no effect (if you only
   assign). Better fix than `global`: pass the value in and return the new value.
3. **Expecting a function to change the caller's variable by assigning to its parameter.**
   In `def reset(x): x = 0`, the assignment only changes the local `x`. The caller's variable
   keeps its value. Return the new value instead.
4. **Shadowing a built-in.** Naming a variable `max`, `sum`, `len`, `str` or `input` breaks the
   built-in function of that name for the rest of the scope. Symptom: `TypeError: '...'
   object is not callable`.
5. **Relying on globals that change.** A function whose result depends on a global variable
   gives different answers at different times for the same arguments. Read globals only when
   they are true constants, written in `UPPER_CASE`.
:::

:::quiz Quick check
- q: "What does this program print?"
  code: |
    x = 5

    def f():
        x = 7
        return x

    print(f(), x)
  options: ["`7 7`", "`7 5`", "`5 5`", "An `UnboundLocalError`"]
  answer: B
  solution: |
    1. `x = 5` creates a global `x`.
    2. Inside `f`, `x = 7` assigns, so `x` is local to `f`; it shadows the global during the call. `f()` returns 7.
    3. The global `x` was never changed, so the top-level `x` is still 5.
    4. Output: **7 5**. A assumes the function changed the global. There is no `UnboundLocalError` because the local `x` is assigned before it is read.
- q: "Why does this code raise `UnboundLocalError`?"
  code: |
    count = 0

    def bump():
        count = count + 1
  options: ["Because `count` was never defined anywhere", "Because assigning to `count` makes it local to `bump`, and the right-hand side reads that local before it has a value", "Because functions cannot read global variables", "Because `count` is a built-in name"]
  answer: B
  solution: |
    1. Python scans `bump`'s body before running it and sees the assignment `count = ...`, so `count` is local throughout `bump`.
    2. Evaluating `count + 1` reads the local `count`, which has no value yet: **B**.
    3. A is wrong: there is a global `count`. C is wrong: functions can read globals (if they don't assign to that name). D is wrong: `count` is not a built-in.
- q: "Which names are local to `area` in this code? Select all that apply."
  type: multi
  code: |
    UNIT = "m2"

    def area(w, h):
        result = w * h
        print(result, UNIT)
        return result
  options: ["`w`", "`h`", "`result`", "`UNIT`", "`print`"]
  answer: [A, B, C]
  solution: |
    1. Parameters are local: `w` and `h` (A, B).
    2. `result` is assigned in the body, so it is local (C).
    3. `UNIT` is only read, never assigned in `area`, so LEGB finds it in the **global** scope.
    4. `print` is only read; LEGB finds it in the **built-in** scope.
    5. So the local names are **A, B and C**.
- q: "In what order does Python search scopes to find a name used inside a nested function?"
  options: ["Global, Local, Enclosing, Built-in", "Local, Enclosing, Global, Built-in", "Built-in, Global, Enclosing, Local", "Local, Global, Built-in only"]
  answer: B
  solution: |
    1. Python starts closest to where the name is used: the **L**ocal scope.
    2. Then any **E**nclosing function, then the **G**lobal (module) scope, then the **B**uilt-ins.
    3. That is the LEGB rule: **B**. Option D forgets the enclosing scope, which matters for nested functions.
:::

## Exercises

:::exercise [easy] Predict the output
Read the program in the starter carefully and work out what it prints, **without running
it**. Then set the variables `line1` and `line2` to the two numbers it prints. (Then run it
to check yourself.)

```python starter
n = 3

def triple(n):
    n = n * 3
    return n

print(triple(10))
print(n)

# Fill in what the two prints show:
line1 = 0
line2 = 0
```
```python tests
assert line1 == 30, "triple(10): the parameter n is 10 inside the call"
assert line2 == 3, "the global n is never changed by triple"
```

:::solution
```python
line1 = 30
line2 = 3
```
Inside `triple`, `n` is the parameter, a local variable that starts as 10 and becomes 30.
The global `n` is a different variable and stays 3. Changing a parameter never changes the
caller's variable.
:::
:::

:::exercise [easy] Let the value escape
This function builds a string in a local variable, but the program then tries to use that
local outside the function and crashes with a `NameError`. Fix `initials` so that it
**returns** the initials of a first and last name (for example `initials("Ada", "Lovelace")`
returns `"A.L."`).

```python starter
def initials(first, last):
    result = first[0] + "." + last[0] + "."

initials("Ada", "Lovelace")
print(result)
```
```python tests
assert initials("Ada", "Lovelace") == "A.L."
assert initials("alan", "turing") == "a.t."
assert initials("G", "Hopper") == "G.H."
```

:::solution
```python
def initials(first, last):
    result = first[0] + "." + last[0] + "."
    return result

print(initials("Ada", "Lovelace"))
```
`result` is local, so it vanishes when `initials` returns. The only way to get its value out
is `return`. At the call site we then print the returned value directly (or store it in a
variable of our own).
:::
:::

:::exercise [easy] No more global
Rewrite this temperature log without the `global` statement. `record(highest, reading)`
should take the highest reading so far and a new reading, and **return** the new highest.

```python starter
highest = -1000

def record(reading):
    global highest
    if reading > highest:
        highest = reading

record(21)
record(25)
record(19)
print(highest)
```
```python tests
assert record(-1000, 21) == 21
assert record(21, 25) == 25
assert record(25, 19) == 25, "a lower reading keeps the old highest"
h = -1000
for r in (21, 25, 19, 30, 2):
    h = record(h, r)
assert h == 30
```

:::solution
```python
def record(highest, reading):
    if reading > highest:
        return reading
    return highest

h = -1000
h = record(h, 21)
h = record(h, 25)
h = record(h, 19)
print(h)
```
The value the function used to read from the global is now a parameter, and the value it
used to change is now returned. The function has no hidden state, so the tests can call it
with any values in any order.
:::
:::

:::exercise [medium] Fix the shadowed built-in
This function should return the length of the longest word in a sentence (words are
separated by single spaces). It crashes with `TypeError: 'int' object is not callable`.
Run it to see the error, find the cause and fix it.

```python starter
def longest_word_length(sentence):
    max = 0
    word = ""
    for ch in sentence + " ":
        if ch == " ":
            max = max(max, len(word))
            word = ""
        else:
            word = word + ch
    return max

print(longest_word_length("the quick brown fox"))
```
```python tests
assert longest_word_length("the quick brown fox") == 5
assert longest_word_length("a bb ccc") == 3
assert longest_word_length("") == 0
assert longest_word_length("supercalifragilistic") == 20
```

:::hint
The function assigns to a variable called `max`. By the rule "assigning makes a name local",
what does `max` mean everywhere inside this function, including in `max(...)`?
:::

:::solution
```python
def longest_word_length(sentence):
    longest = 0
    word = ""
    for ch in sentence + " ":
        if ch == " ":
            longest = max(longest, len(word))
            word = ""
        else:
            word = word + ch
    return longest
```
Because the body assigns `max = ...`, the name `max` is **local** throughout the function,
so `max(max, len(word))` tries to call the number 0. LEGB never reaches the built-in `max`.
Renaming the variable to `longest` frees the name, and `max(...)` once again means the
built-in function. Adding a space to the end of the sentence makes sure the last word is
also measured.
:::
:::

:::exercise [medium] Enclosing scope
Write `count_matching(text, kind)` that returns how many characters of `text` are of the
given `kind`, where `kind` is `"digit"`, `"vowel"` or `"space"`. Inside it, define a nested
helper `matches(ch)` that returns `True` or `False` for one character, reading `kind` from
the enclosing scope.

```python starter
def count_matching(text, kind):
    def matches(ch):
        # use kind from the enclosing function
        pass

    count = 0
    # loop over text and use matches(ch)
    return count
```
```python tests
assert count_matching("a1b22c333", "digit") == 6
assert count_matching("Hello World", "vowel") == 3
assert count_matching("a b  c", "space") == 3
assert count_matching("", "digit") == 0
```

:::hint
`matches` has no parameter called `kind` and doesn't assign to it, so by LEGB the name
`kind` inside `matches` refers to the enclosing function's parameter.
:::

:::solution
```python
def count_matching(text, kind):
    def matches(ch):
        if kind == "digit":
            return ch in "0123456789"
        if kind == "vowel":
            return ch in "aeiouAEIOU"
        if kind == "space":
            return ch == " "
        return False

    count = 0
    for ch in text:
        if matches(ch):
            count = count + 1
    return count
```
`matches` only takes the character; `kind` comes from the **E** in LEGB. This keeps the
helper's job small, and the helper is invisible outside `count_matching`, which is exactly
right for a function nobody else needs.
:::
:::

:::exercise [medium] A bank account without globals
Write two pure functions for a bank balance:

* `deposit(balance, amount)` returns the new balance;
* `withdraw(balance, amount)` returns a tuple `(new_balance, ok)`, where `ok` is `True` if the
  withdrawal happened, or `False` (with the balance unchanged) if there wasn't enough money.

```python starter
def deposit(balance, amount):
    pass

def withdraw(balance, amount):
    pass
```
```python tests
assert deposit(100, 50) == 150
assert withdraw(100, 30) == (70, True)
assert withdraw(100, 100) == (0, True), "you may withdraw everything"
assert withdraw(100, 101) == (100, False), "not enough money: unchanged"
b = 0
b = deposit(b, 20)
b, ok = withdraw(b, 5)
assert (b, ok) == (15, True)
```

:::solution
```python
def deposit(balance, amount):
    return balance + amount

def withdraw(balance, amount):
    if amount > balance:
        return balance, False
    return balance - amount, True
```
Neither function stores anything: the balance lives with the caller. Returning a tuple
lets `withdraw` report two things at once, the new balance and whether it succeeded,
without printing or touching any global.
:::
:::

:::exercise [hard] Scope detective
Predict all four lines printed by this program, without running it, and store them as
strings in `out1` to `out4` (for example `out1 = "A"`). Then run it to check.

```python starter
name = "global"

def first():
    return name

def second():
    name = "second"
    def inner():
        return name
    return inner()

def third(name):
    def inner():
        name = "inner"
        return name
    inner()
    return name

print(first())
print(second())
print(third("argument"))
print(name)

out1 = ""
out2 = ""
out3 = ""
out4 = ""
```
```python tests
assert out1 == "global", "first() has no local name"
assert out2 == "second", "inner() finds name in the enclosing function"
assert out3 == "argument", "inner's assignment creates its own local"
assert out4 == "global", "nobody changed the global"
```

:::hint
For each function, ask: is `name` assigned (or a parameter) *in this function*? If yes, it is
local here. If no, go outward: enclosing function, then global, then built-in.
:::

:::solution
```python
out1 = "global"
out2 = "second"
out3 = "argument"
out4 = "global"
```
1. `first` never assigns `name`, so LEGB finds the global: `global`.
2. In `second`, `inner` doesn't assign `name`; the enclosing `second` has `name = "second"`.
3. In `third`, `name` is a parameter (`"argument"`). `inner` assigns `name = "inner"`, which
   creates a local of `inner` only. `third` returns its own `name`: `argument`.
4. No function used `global`, so the global `name` is still `global`.
:::
:::

:::exercise [hard] Counting calls without a global
A teacher wants to know how many times a function is called during a calculation. The usual
beginner solution uses a global counter. Do it without one: write `sum_of_squares_counted(n)`
that returns a tuple `(total, calls)`, where `total` is $1^2 + 2^2 + \dots + n^2$ computed by
calling a helper `square(x)` for each term, and `calls` is how many times `square` was
called. Keep the count in a local variable of `sum_of_squares_counted`.

```python starter
def square(x):
    return x * x

def sum_of_squares_counted(n):
    pass
```
```python tests
assert sum_of_squares_counted(3) == (14, 3), "1 + 4 + 9 = 14, three calls"
assert sum_of_squares_counted(0) == (0, 0)
assert sum_of_squares_counted(10) == (385, 10)
a = sum_of_squares_counted(4)
b = sum_of_squares_counted(4)
assert a == b == (30, 4), "calling twice gives the same answer: no hidden state"
```

:::hint
The caller of `square` is the loop inside `sum_of_squares_counted`, so that is where you know
each call happens. Increase a local `calls` variable next to each call.
:::

:::solution
```python
def square(x):
    return x * x

def sum_of_squares_counted(n):
    total = 0
    calls = 0
    for k in range(1, n + 1):
        total = total + square(k)
        calls = calls + 1
    return total, calls
```
Because `calls` is local, it starts at 0 on every call. A global counter would keep growing
between calls, so the last test (calling twice gives the same answer) would fail unless
someone remembered to reset it. Results that depend only on the arguments are what
"no hidden state" means. As a check, the formula $\frac{n(n+1)(2n+1)}{6}$ gives
$\frac{10 \cdot 11 \cdot 21}{6} = 385$ for $n = 10$.
:::
:::

:::summary
- The **scope** of a name is the part of the program where it can be used. A **local variable** (assigned in a function, or a parameter) exists only during a call, and only inside that function.
- Each call gets a fresh **frame** for its locals. Frames are stacked on the **call stack**; the same name can exist in many frames at once without conflict.
- **Global variables** live at the top level. Functions may read them; treat globals as constants in `UPPER_CASE`.
- **Assigning** to a name anywhere in a function makes it local for the whole body. Reading it before the assignment gives `UnboundLocalError`.
- `global name` lets a function assign to a global, but prefer the clean pattern: pass values in, return results out.
- The **LEGB rule**: Python looks up a name in the Local, Enclosing, Global and Built-in scopes, in that order.
- Don't name variables after built-ins such as `max`, `sum`, `len` or `input`: they hide the real function.
:::
