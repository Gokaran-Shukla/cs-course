---
title: "Type hints and static checking"
minutes: 80
objectives:
  - "Write type hints for variables, parameters and return values, and explain what they do (and do not do) at run time"
  - "Use the everyday types: built-in containers, `X | None`, `Any`, and the abstract types `Iterable`, `Iterator`, `Sequence`, `Mapping` and `Callable`"
  - "Write generic functions and classes with type variables, and describe duck types with `Protocol`, `TypedDict` and `Literal`"
  - "Run a static type checker such as mypy, read its errors, and narrow types so that the checker can prove your code safe"
---

This function picks the HTTP status code out of a line of a web server's log. It returns
`None` when a line has no status, which is sensible. Another function, written months
later by someone else, uses it to spot server errors. Run it.

```python run
def parse_status(line):
    parts = line.split()
    if len(parts) < 4 or not parts[3].isdigit():
        return None
    return int(parts[3])

def is_server_error(line):
    return parse_status(line) >= 500

for line in ["10.0.0.1 GET /api 503", "10.0.0.2 GET /home 200", "-- server restarted --"]:
    try:
        print(f"{line!r:30} -> {is_server_error(line)}")
    except TypeError as e:
        print(f"{line!r:30} -> CRASH: {e}")
```

The bug only shows itself on the rare line without a status, so it passes every test you
thought of and crashes in production at three in the morning. Now add a few words that
say what each function accepts and returns, and give the file to a **static type checker**,
a program that reads your code *without running it*:

```python
def parse_status(line: str) -> int | None:
    parts = line.split()
    if len(parts) < 4 or not parts[3].isdigit():
        return None
    return int(parts[3])


def is_server_error(line: str) -> bool:
    return parse_status(line) >= 500
```

```text
$ mypy --strict status.py
status.py:9: error: Unsupported operand types for <= ("int" and "None")  [operator]
status.py:9: note: Left operand is of type "int | None"
Found 1 error in 1 file (checked 1 source file)
```

The checker found the bug in a fraction of a second, before any line ran, on every
possible input at once. (It describes the comparison through its mirror image, `<=`, which
is the method Python falls back on when `>=` does not work.) This lesson teaches you to write those annotations, called
**type hints**, and to use a checker to make large Python programs safer to change.

## Annotations: what they are and what they are not

A **type hint** (or **annotation**) is an expression after a colon or an arrow that says what
type a value should have:

```python run
def apply_discount(price: float, percent: float = 0.0) -> float:
    return price * (1 - percent / 100)

rate: float = 15        # a variable annotation
names: list[str] = []   # an empty list that should only ever hold strings

print(apply_discount(80, rate))
print(apply_discount.__annotations__)
```

Parameters get `name: type` (with any default after it), the return type follows `->`, and a
variable can be annotated where it is first assigned. Python evaluates the annotations and
stores them in the function's `__annotations__` dictionary, and that is **all** it does with
them. Python does not check them when you run the program:

```python run
def apply_discount(price: float, percent: float = 0.0) -> float:
    return price * (1 - percent / 100)

def double(n: int) -> int:
    return n * 2

print(double("ab"))                 # no complaint at run time: prints abab
try:
    apply_discount(80, "10")
except TypeError as e:
    print("only the arithmetic fails:", e)
```

This is deliberate. Python is a **dynamically typed** language: types belong to values and are
checked as operations happen. Type hints add an *optional* layer of **static** checking, done by
a separate tool before the program runs, such as **mypy** or **pyright**. Editors use the same
hints for auto-completion, which is half the benefit even if you never run a checker.

Because checking is optional, you can add hints to a program gradually, one function at a time.
This is called **gradual typing**. An unannotated function is treated as "anything goes"; the
checker trusts it and checks only the code that has hints.

:::note Why bother, if Python ignores them?
Hints are documentation that a machine checks, so unlike a comment they cannot silently go
out of date. In large codebases the main payoff is **safe change**: change what a function
returns, and the checker lists every line that now needs updating.
:::

## The everyday types

For built-in types you use the class itself: `int`, `float`, `str`, `bool`, `bytes`, `None`. For
containers you also say what is **inside**, in square brackets:

| Hint | Means |
|---|---|
| `list[str]` | a list whose items are all strings |
| `dict[str, int]` | a dictionary from strings to integers |
| `set[int]` | a set of integers |
| `tuple[str, int]` | a tuple of exactly two items: a string, then an integer |
| `tuple[int, ...]` | a tuple of integers of any length |
| `int \| None` | an integer or `None` (older code writes `Optional[int]`) |
| `int \| str` | an integer or a string, a **union** (older code: `Union[int, str]`) |
| `Any` | anything at all: the checker stops checking (from `typing`) |
| `object` | any object, but you may only do what every object supports |

Two rules of thumb. An `int` is accepted where a `float` is expected, but not the other way
round. And `Any` is an escape hatch, not a type: errors flow through it unseen. Prefer `object`
when you mean "any value, I only pass it along".

Here is what mypy says about a few mistakes:

```python
def apply_discount(price: float, percent: float) -> float:
    return price * (1 - percent / 100)

total: float = apply_discount(80, "10")
name: str = 42
counts: dict[str, int] = {}
counts["errors"] += 1.5
```

```text
basics.py:4: error: Argument 2 to "apply_discount" has incompatible type "str"; expected "float"  [arg-type]
basics.py:5: error: Incompatible types in assignment (expression has type "int", variable has type "str")  [assignment]
basics.py:7: error: Incompatible types in assignment (expression has type "float", target has type "int")  [assignment]
Found 3 errors in 1 file (checked 1 source file)
```

Each error names the file, the line, the problem and an **error code** in square brackets.
(Exact wording varies a little between mypy versions.)

### Narrowing

A checker follows your `if` statements. After `if x is None: return`, it knows that `x` is no
longer `None`; inside `if isinstance(x, int):`, it knows `x` is an `int`. This is called
**type narrowing**, and it is how you make a union safe to use. The special function
`reveal_type(expr)` asks the checker what it believes (mypy prints it as a note):

```python
def shout(text: str | None) -> str:
    if text is None:
        return "(nothing)"
    reveal_type(text)          # note: Revealed type is "str"
    return text.upper()

def size(x: int | str | list[int]) -> int:
    if isinstance(x, int):
        reveal_type(x)         # note: Revealed type is "int"
        return x
    reveal_type(x)             # note: Revealed type is "str | list[int]"
    return len(x)
```

:::example Let the checker find the `None` bug
**Problem.** Fix the hook's `is_server_error` so that it is correct for every line, and so that
mypy, run with `--strict`, reports no errors.

**Plan.** The checker told us exactly what is wrong: `parse_status` may return `None`, and
`None >= 500` is meaningless. Decide what a line without a status should mean (it is not a server
error), then narrow the type before comparing.

**Solution.**

1. Keep `parse_status`'s honest return type, `int | None`. Hiding the `None` (say, by returning
   `0`) would only move the bug.
2. Store the result in a variable and test it with `is not None`. After that test, the checker
   narrows `int | None` to `int`.
3. Compare only in the narrowed branch.

```python run
def parse_status(line: str) -> int | None:
    parts = line.split()
    if len(parts) < 4 or not parts[3].isdigit():
        return None
    return int(parts[3])

def is_server_error(line: str) -> bool:
    status = parse_status(line)
    return status is not None and status >= 500

for line in ["10.0.0.1 GET /api 503", "10.0.0.2 GET /home 200", "-- server restarted --"]:
    print(f"{line!r:30} -> {is_server_error(line)}")
```

**Check.** The malformed line now gives `False` instead of a crash. mypy accepts the code: in
`status is not None and status >= 500`, the right-hand side is only evaluated when the left is
true, and the checker narrows `status` to `int` there. Notice what happened: the type checker did
not fix the bug, but it refused to let it go unnoticed, and forced a decision about the
`None` case.
:::

## Accept general types, return specific ones

Suppose a function totals some numbers. If you write `def total(xs: list[float])`, the checker
will reject a call with a tuple, a `range`, a set or a generator, though the function works with
all of them. The `collections.abc` module provides **abstract** types that describe what a
value can *do* rather than what class it is. They match the protocols of lessons 1 and 2:

| Hint | The value must support | Examples that match |
|---|---|---|
| `Iterable[T]` | `for x in value` (has `__iter__`) | list, tuple, set, dict, str, range, file, generator |
| `Iterator[T]` | `next(value)` as well | generators, `iter(list)`, `map(...)`, files |
| `Sequence[T]` | `len`, indexing, slicing | list, tuple, str, range (not set, not generator) |
| `Mapping[K, V]` | read-only `[key]`, `.get`, `.items` | dict, `collections.Counter`, `defaultdict` |
| `MutableMapping[K, V]` | also assignment | dict |
| `Callable[[int, str], bool]` | a call with an `int` and a `str`, returning `bool` | functions, lambdas, classes, objects with `__call__` |

The guideline is: **be generous in what you accept, specific in what you return.** Parameters get
the most abstract type the function really needs, so callers have freedom; return types are
concrete, so callers know what they can do with the result.

Generators (lesson 3) are typed by what they yield. For an ordinary generator that is consumed
with `for`, write `Iterator[YieldType]`. If you use `send` or a `return` value, the full form is
`Generator[YieldType, SendType, ReturnType]`. A `@contextmanager` function (lesson 6) is a
generator too, so it is annotated as `Iterator[YieldedType]`:

```python run
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager

def non_blank(lines: Iterable[str]) -> Iterator[str]:
    for line in lines:
        if line.strip():
            yield line.strip()

def count_where(items: Iterable[str], keep: Callable[[str], bool]) -> int:
    return sum(1 for item in items if keep(item))

@contextmanager
def section(title: str) -> Iterator[None]:
    print(f"== {title} ==")
    try:
        yield
    finally:
        print(f"== end of {title} ==")

with section("demo"):
    lines = ["alpha", "", "  beta ", "gamma", "   "]
    print(list(non_blank(lines)))                                   # a list works
    print(count_where(non_blank(lines), lambda s: "a" in s))        # so does a generator
    print(count_where(("x", "ya"), str.isalpha))                   # and a tuple
```

## Generics: type variables

What is the return type of this function?

```python
def first(items):
    return items[0]
```

It depends on the argument: a list of `int` gives an `int`, a string gives a `str`. `Any` would
throw that information away. Instead, use a **type variable**: a placeholder that stands for
"some type, the same one everywhere it appears in this signature". A function that uses one is
**generic**.

```python run
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")

def first(items: Sequence[T]) -> T:
    return items[0]

print(first([3, 1, 2]), first("hello"), first([(1, "a")]))
```

The checker solves for `T` at each call:

```text
reveal_type(first([3, 1, 2]))     # Revealed type is "int"
reveal_type(first("hello"))       # Revealed type is "str"
reveal_type(first([(1, "a")]))    # Revealed type is "tuple[int, str]"
x: str = first([1, 2])            # error: Incompatible types in assignment (expression has type "int", variable has type "str")
```

Since Python 3.12 there is a shorter syntax that declares the type variable in square brackets
after the function name. It means exactly the same:

```python
def first[T](items: Sequence[T]) -> T:
    return items[0]
```

Classes can be generic too. A `Stack[T]` holds items of one type, chosen when you use it:

```python run
from typing import Generic, TypeVar

T = TypeVar("T")

class Stack(Generic[T]):                 # Python 3.12+: class Stack[T]:
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, item: T) -> None:
        self._items.append(item)

    def pop(self) -> T:
        return self._items.pop()

    def __len__(self) -> int:
        return len(self._items)

s: Stack[int] = Stack()
s.push(1)
s.push(2)
print(s.pop(), len(s))
# s.push("three")  -> mypy: Argument 1 to "push" of "Stack" has incompatible type "str"; expected "int"
```

:::example Typing a lazy pipeline stage
**Problem.** Lesson 3's pipelines pass items from stage to stage. Write a fully typed stage
`batched(items, n)` that groups any iterable into lists of `n` items (the last list may be
shorter), so that the checker knows a batch of strings is a `list[str]`.

**Plan.** Accept the most general input, `Iterable[T]`. The stage is a generator, so its return
type is `Iterator[...]` of what it yields, which is `list[T]`. The empty list we build needs an
annotation, because from `[]` alone the checker cannot tell what will go in it.

**Solution.**

1. Declare `T = TypeVar("T")`.
2. Annotate: `def batched(items: Iterable[T], n: int) -> Iterator[list[T]]`.
3. Annotate the accumulator: `batch: list[T] = []`.
4. Reject `n < 1` early, then yield full batches and finally any leftover.

```python run
from collections.abc import Iterable, Iterator
from typing import TypeVar

T = TypeVar("T")

def batched(items: Iterable[T], n: int) -> Iterator[list[T]]:
    if n < 1:
        raise ValueError("n must be at least 1")
    batch: list[T] = []
    for item in items:
        batch.append(item)
        if len(batch) == n:
            yield batch
            batch = []
    if batch:
        yield batch

print(list(batched("abcdefg", 3)))
print(list(batched(range(5), 2)))
print(next(batched((x * x for x in range(10**9)), 4)))   # lazy: only 4 items are computed
```

**Check.** The output is `[['a', 'b', 'c'], ['d', 'e', 'f'], ['g']]` and
`[[0, 1], [2, 3], [4]]`, and the billion-item generator costs nothing because only one batch is
requested. For the checker, `reveal_type` on a batch of `batched(["a", "b", "c"], 2)` gives
`list[str]`, and on `batched(range(10), 3)` gives `Iterator[list[int]]`: the element type flows
from input to output. (Python 3.12 added `itertools.batched`, which yields tuples.)
:::

### Typing decorators

A decorator (lesson 5) takes a callable and returns one with the same parameters. To say "the
same parameters, whatever they are", use a **parameter specification**, `ParamSpec`, alongside a
type variable for the return type:

```python run
from collections.abc import Callable
from functools import wraps
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")

def logged(func: Callable[P, R]) -> Callable[P, R]:
    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        print(f"calling {func.__name__}")
        return func(*args, **kwargs)
    return wrapper

@logged
def area(width: float, height: float) -> float:
    return width * height

print(area(3, 4))
# area("3", 4) -> mypy: Argument 1 to "area" has incompatible type "str"; expected "float"
```

Without `ParamSpec`, decorated functions often end up typed as `Callable[..., Any]`, and the
checker stops checking every call to them.

## Duck types the checker understands: `Protocol`, `TypedDict`, `Literal`

Python code relies on **duck typing**: a function that calls `thing.close()` works with any
object that has a `close` method, whatever its class. A **`Protocol`** describes such a duck
type for the checker. Any class with matching methods satisfies the protocol automatically,
without inheriting from it. This is called **structural typing** (compatible by structure),
as opposed to **nominal typing** (compatible by declared name, as with inheritance).

```python run
from typing import Protocol, runtime_checkable

@runtime_checkable
class SupportsClose(Protocol):
    def close(self) -> None: ...

class Door:
    def close(self) -> None:
        print("door closed")

class Window:
    def shut(self) -> None:
        print("window shut")

def close_all(things: list[SupportsClose]) -> None:
    for thing in things:
        thing.close()

close_all([Door()])
print(isinstance(Door(), SupportsClose), isinstance(Window(), SupportsClose))
# close_all([Window()]) -> mypy: List item 0 has incompatible type "Window"; expected "SupportsClose"
```

`Door` never mentions `SupportsClose`, yet it matches. The `...` bodies say "only the signature
matters". `@runtime_checkable` additionally allows `isinstance` checks at run time, which test
only that the methods exist, not their signatures. The standard library uses protocols for its
own duck types: `Iterable` and `Iterator` behave as protocols, and `typing` has small ones such as
`SupportsInt` and `SupportsAbs`.

Dictionaries with fixed keys, such as a parsed log record or a JSON object, are typed with a
**`TypedDict`**, which lists each key and the type of its value. A **`Literal`** type allows only
specific values:

```python
from typing import Literal, TypedDict

Level = Literal["INFO", "WARNING", "ERROR"]

class Record(TypedDict):
    level: Level
    message: str
    status: int

def make(level: Level, message: str, status: int = 200) -> Record:
    return {"level": level, "message": message, "status": status}

make("ERROR", "disk full", 500)                    # fine
make("DEBUG", "hello")
r: Record = {"level": "INFO", "message": "hi"}
print(r["mesage"])
```

```text
td.py:14: error: Argument 1 to "make" has incompatible type "Literal['DEBUG']"; expected "Literal['INFO', 'WARNING', 'ERROR']"  [arg-type]
td.py:15: error: Missing key "status" for TypedDict "Record"  [typeddict-item]
td.py:16: error: TypedDict "Record" has no key "mesage"  [typeddict-item]
td.py:16: note: Did you mean "message"?
```

At run time a `TypedDict` is an ordinary `dict`. For records that are your own data rather than
JSON, a `@dataclass(frozen=True)` (lesson 5) is usually better, and its fields are checked the
same way.

## Running a checker, and living with it

In a real project you install mypy (`pip install mypy`) and run it on your package:

```text
$ mypy src/                # default: unannotated functions are not checked
$ mypy --strict src/       # every function must be annotated; Any must not leak
Success: no issues found in 12 source files
```

`--strict` requires hints on every function and forbids `Any` from leaking. New code should aim
for strict mode; existing code adopts it file by file. Here is what `--strict` adds on a small
file that `mypy` alone accepts:

```python
import json

def load_port(text: str) -> int:
    data = json.loads(text)         # json.loads returns Any
    return data["port"]

def legacy(x):
    return x + 1

y: int = legacy("a")
```

```text
anyex.py:5: error: Returning Any from function declared to return "int"  [no-any-return]
anyex.py:7: error: Function is missing a type annotation  [no-untyped-def]
anyex.py:10: error: Call to untyped function "legacy" in typed context  [no-untyped-call]
```

Plain `mypy` reported nothing, although `legacy("a")` is certain to crash: unannotated code is
trusted. Some tools you will need when the checker cannot follow you:

* **`typing.cast(T, value)`** tells the checker "treat this as a `T`". It does nothing at run time:
  a promise you must keep. Prefer a real `isinstance` check.
* **`# type: ignore[code]`** silences one error code on one line. Always include the code.
* **Stub files** (`.pyi`) hold hints for code that has none, such as C extensions. The *typeshed*
  project provides them for the standard library and many popular packages; checkers use it
  automatically.
* **`from __future__ import annotations`** stores annotations as strings that are never
  evaluated at definition time. It allows forward references (a method returning its own class)
  and speeds up imports. `typing.get_type_hints(f)` evaluates them when you need the real objects.

Static checking trusts the edges of your program: data from files, networks and users arrives
as `str` or `Any`. Validate it once where it enters, parsing it into typed objects, and the
checker protects everything inside. Libraries such as *pydantic* use hints at run time for
exactly that boundary.

:::warning Common mistakes with type hints
1. **Believing hints are enforced.** `def f(n: int)` happily accepts `"ab"` when the program
   runs. Hints only help if a checker runs, so put mypy or pyright in your tests or your editor.
2. **Over-specific parameter types.** `list[str]` rejects tuples and generators that would work
   fine. Use `Iterable[str]` or `Sequence[str]` for parameters.
3. **Ignoring `None`.** `dict.get`, `re.match` and many parsers return `X | None`. Calling a method
   on the result without checking is the most common error a checker finds; narrow with
   `if result is None:` first.
4. **Reaching for `Any`.** `Any` switches checking off for everything it touches, and spreads:
   whatever you compute from an `Any` is `Any` too. Use `object`, a union, a type variable or a
   `Protocol` instead.
5. **Mutable defaults and empty containers.** `items = []` gives the checker nothing to go on;
   annotate it (`items: list[str] = []`). And `def f(x: list[int] = [])` is still the mutable
   default bug of prog-111; hints do not change it.
6. **Blanket `# type: ignore`.** A bare ignore hides every future error on that line. Name the
   code, and treat each ignore as a small debt to repay.
7. **Old spellings.** `typing.List[int]` and `typing.Dict` are the pre-3.9 forms of `list[int]` and
   `dict`; import abstract types from `collections.abc`.
:::

:::quiz Quick check
- q: "What does this program print when it is run (not type-checked)?"
  code: |
    def triple(n: int) -> int:
        return n * 3

    print(triple("ab"))
  options: ["`ababab`", "A `TypeError`, because `\"ab\"` is not an `int`", "`9`", "A `SyntaxError`"]
  answer: A
  solution: |
    1. Python evaluates and stores the annotations but does not check them when the function is called.
    2. So `n` is `"ab"`, and `"ab" * 3` is string repetition: **ababab**, option A.
    3. B is what a *static checker* such as mypy would report, before running; at run time nothing complains. C and D are wrong because the code is valid and the argument is a string.
- q: "A function loops over its argument once and never indexes it. Callers pass lists, tuples, sets and generators of strings. Which annotation should the parameter have?"
  options: ["`list[str]`", "`Iterable[str]`", "`Sequence[str]`", "`Any`"]
  answer: B
  solution: |
    1. The function only needs `for x in value`, which is exactly what `Iterable[str]` promises.
    2. `list[str]` rejects tuples, sets and generators (A). `Sequence[str]` requires indexing and `len`, which sets and generators lack (C).
    3. `Any` would accept them but also accept everything else, and turn checking off (D).
    4. So **B**: the most general type the function really needs.
- q: "With `T = TypeVar('T')` and `def first(items: Sequence[T]) -> T`, what type does mypy infer for `first(('a', 'b'))`?"
  options: ["`str`", "`tuple[str, str]`", "`Any`", "`T`"]
  answer: A
  solution: |
    1. The argument `('a', 'b')` is a `tuple[str, str]`, which is a `Sequence[str]`.
    2. Matching `Sequence[T]` against `Sequence[str]` solves `T = str`.
    3. The return type `T` therefore becomes **`str`**, option A. B is the type of the argument, not of one item; C would only happen with an unannotated function; D is never shown, because the checker replaces `T` at each call.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["A class satisfies a `Protocol` if it has the right methods, even without inheriting from it", "`int | None` and `Optional[int]` mean the same thing", "`# type: ignore` makes Python skip the line at run time", "Running `mypy` without `--strict` does not check calls to unannotated functions"]
  answer: [A, B, D]
  solution: |
    1. A is true: protocols are structural, so matching methods are enough.
    2. B is true: `Optional[X]` is the older spelling of `X | None`.
    3. C is false: `# type: ignore` is a comment; it only tells the checker to suppress errors on that line, and the line runs as usual.
    4. D is true: by default mypy treats unannotated functions as untyped and trusts them; `--strict` reports them.
    5. So **A, B and D**.
:::

## Exercises

:::exercise [easy] Annotate three functions
Add type hints to these three functions, without changing what they do:
`mean` takes a list of floats and returns a float; `word_lengths` takes a list of strings and
returns a dictionary from strings to integers; `split_pair` takes a string `text` and a string
`sep` (default `"="`) and returns a tuple of exactly two strings.

```python starter
def mean(values):
    return sum(values) / len(values)

def word_lengths(words):
    return {w: len(w) for w in words}

def split_pair(text, sep="="):
    key, value = text.split(sep, 1)
    return key.strip(), value.strip()
```

```python tests
from typing import get_type_hints
assert get_type_hints(mean) == {"values": list[float], "return": float}, get_type_hints(mean)
assert get_type_hints(word_lengths) == {"words": list[str], "return": dict[str, int]}, get_type_hints(word_lengths)
assert get_type_hints(split_pair) == {"text": str, "sep": str, "return": tuple[str, str]}, get_type_hints(split_pair)
assert mean([1.0, 2.0, 6.0]) == 3.0
assert word_lengths(["hi", "there"]) == {"hi": 2, "there": 5}
assert split_pair(" level = debug ") == ("level", "debug")
assert split_pair("a:b:c", sep=":") == ("a", "b:c")
```

:::solution
```python
def mean(values: list[float]) -> float:
    return sum(values) / len(values)

def word_lengths(words: list[str]) -> dict[str, int]:
    return {w: len(w) for w in words}

def split_pair(text: str, sep: str = "=") -> tuple[str, str]:
    key, value = text.split(sep, 1)
    return key.strip(), value.strip()
```
`tuple[str, str]` means exactly two strings, which is what `split_pair` returns; a tuple of any
length would be `tuple[str, ...]`. A default value goes after the annotation: `sep: str = "="`.
The tests read the hints back with `typing.get_type_hints`, the reliable way to inspect
annotations at run time. (In real code, `mean` would accept `Sequence[float]`: it needs `len`
as well as iteration.)
:::
:::

:::exercise [easy] An honest return type
Write `parse_port(text: str) -> int | None`: it returns the port number if `text`, after
stripping spaces, is a whole number from 1 to 65535, and `None` otherwise. Then write
`port_or_default(text: str, default: int = 8080) -> int`, which uses `parse_port` and narrows
its result, so that it always returns an `int`.

```python starter
def parse_port(text: str) -> int | None:
    pass

def port_or_default(text: str, default: int = 8080) -> int:
    pass
```

```python tests
from typing import get_type_hints, get_args
assert parse_port("443") == 443
assert parse_port(" 8000 ") == 8000
assert parse_port("0") is None and parse_port("65536") is None, "only 1 to 65535"
assert parse_port("http") is None and parse_port("") is None and parse_port("-5") is None
assert port_or_default("22") == 22
assert port_or_default("x") == 8080 and port_or_default("x", 1) == 1
assert set(get_args(get_type_hints(parse_port)["return"])) == {int, type(None)}
assert get_type_hints(port_or_default)["return"] is int
```

:::hint
`str.isdigit()` rejects `""` and `"-5"`. In `port_or_default`, store the result in a variable and
test it with `is None`; do not use `or`, which would also replace a legitimate result that is
falsy.
:::

:::solution
```python
def parse_port(text: str) -> int | None:
    text = text.strip()
    if not text.isdigit():
        return None
    port = int(text)
    return port if 1 <= port <= 65535 else None

def port_or_default(text: str, default: int = 8080) -> int:
    port = parse_port(text)
    if port is None:
        return default
    return port
```
`int | None` tells every caller, and the checker, that they must handle the missing case. In
`port_or_default`, after `if port is None: return default` the checker narrows `port` to `int`, so
`return port` matches the declared `-> int`. Writing `return parse_port(text) or default` works
here only because 0 is never a valid port; with values where 0 is legitimate, `or` would be a
bug, and `is None` states the intent exactly.
:::
:::

:::exercise [medium] A generic default
Write a generic function `first_or_default(items, default)` that returns the first item of any
iterable, or `default` if it is empty. Annotate it with a type variable `T` so that the checker
knows the result has the same type as the items and the default. It must work with generators
(no indexing, no `len`).

```python starter
from collections.abc import Iterable
from typing import TypeVar

def first_or_default(items, default):
    pass
```

```python tests
from typing import TypeVar, get_type_hints, get_args, get_origin
from collections.abc import Iterable
assert first_or_default([5, 6], 0) == 5
assert first_or_default([], 0) == 0
assert first_or_default((c for c in "xyz"), "?") == "x", "must work with a generator"
assert first_or_default(iter([]), None) is None
hints = get_type_hints(first_or_default)
t = hints["default"]
assert isinstance(t, TypeVar), "default should be annotated with a type variable"
assert hints["return"] is t, "the return type should be the same type variable"
assert get_origin(hints["items"]) is Iterable and get_args(hints["items"]) == (t,), "items should be Iterable[T]"
```

:::hint
`T = TypeVar("T")`, then `items: Iterable[T], default: T` and `-> T`. Get the first item with
`next(iter(items), default)` (lesson 2), or with a loop that returns on its first iteration.
:::

:::solution
```python
from collections.abc import Iterable
from typing import TypeVar

T = TypeVar("T")

def first_or_default(items: Iterable[T], default: T) -> T:
    return next(iter(items), default)
```
`next` with a second argument returns that value instead of raising `StopIteration` when the
iterator is empty. Because `T` appears in both parameters and the return type, the checker infers
`first_or_default([5, 6], 0)` as `int`. For `first_or_default(["a"], 0)` it looks for one type
that covers both `str` and `int` and settles on `object`, so you could do almost nothing with the
result without a check: a quiet hint that mixing the two was a mistake. `Iterable[T]` rather than `Sequence[T]` is what
lets generators in.
:::
:::

:::exercise [medium] A protocol for shapes
Define a protocol `HasArea` with one method `area(self) -> float`, marked
`@runtime_checkable`. Write two classes that do **not** inherit from it, `Square(side)` and
`Circle(radius)`, each with an `area` method (use `math.pi`). Then write
`total_area(shapes: Iterable[HasArea]) -> float`.

```python starter
import math
from collections.abc import Iterable
from typing import Protocol, runtime_checkable

# your code here
```

```python tests
import math
from typing import Protocol
assert Protocol in HasArea.__mro__, "HasArea must be a Protocol"
assert HasArea not in Square.__mro__ and HasArea not in Circle.__mro__, "do not inherit from the protocol"
assert isinstance(Square(2), HasArea) and isinstance(Circle(1), HasArea)
assert not isinstance("square", HasArea), "a str has no area method"
assert Square(3).area() == 9
assert math.isclose(Circle(2).area(), 4 * math.pi)
assert math.isclose(total_area([Square(1), Circle(1), Square(2)]), 5 + math.pi)
assert total_area([]) == 0
assert math.isclose(total_area(Square(n) for n in range(1, 4)), 14), "must accept a generator"
```

:::solution
```python
import math
from collections.abc import Iterable
from typing import Protocol, runtime_checkable

@runtime_checkable
class HasArea(Protocol):
    def area(self) -> float: ...

class Square:
    def __init__(self, side: float) -> None:
        self.side = side

    def area(self) -> float:
        return self.side ** 2

class Circle:
    def __init__(self, radius: float) -> None:
        self.radius = radius

    def area(self) -> float:
        return math.pi * self.radius ** 2

def total_area(shapes: Iterable[HasArea]) -> float:
    return sum(shape.area() for shape in shapes)
```
`Square` and `Circle` satisfy `HasArea` purely by having a matching `area` method: structural
typing. A class written later, by someone who has never seen `HasArea`, also works, which is
exactly the freedom duck typing gives and inheritance does not. The checker would reject
`total_area(["square"])` because `str` has no `area`. At run time, `isinstance` with a
`runtime_checkable` protocol only checks that an attribute named `area` exists; it does not
check the signature, so it is a weaker test than the static one.
:::
:::

:::exercise [hard] Enforce simple hints at run time
Write a decorator `enforce_types` that checks arguments and the return value against the
function's hints **when the function is called**:

* read the hints once, at decoration time, with `typing.get_type_hints`;
* on each call, bind the arguments to parameter names with `inspect.signature(func).bind(*args,
  **kwargs)` and apply defaults;
* for every parameter whose hint is a **plain class** (such as `int`, `str` or a class of your
  own, but not `list[int]`, `int | None` or a type variable), raise `TypeError` mentioning the
  parameter's name if the value is not an instance of it;
* check the return value the same way against a plain-class return hint, mentioning `return`;
* skip every hint that is not a plain class, and keep the function's name with `functools.wraps`.

```python starter
import inspect
import types
from functools import wraps
from typing import get_type_hints

def enforce_types(func):
    # your code here
    pass
```

```python tests
@enforce_types
def repeat(text: str, times: int = 2) -> str:
    return text * times

assert repeat("ab") == "abab"
assert repeat(text="x", times=3) == "xxx"
assert repeat.__name__ == "repeat"
for bad_call, name in [(lambda: repeat(3), "text"), (lambda: repeat("a", times="2"), "times")]:
    try:
        bad_call()
    except TypeError as e:
        assert name in str(e), f"the message should name {name!r}: {e}"
    else:
        assert False, f"a wrong type for {name!r} must raise TypeError"

@enforce_types
def broken(x: int) -> str:
    return x
try:
    broken(1)
except TypeError as e:
    assert "return" in str(e), str(e)
else:
    assert False, "a wrong return type must raise TypeError"

@enforce_types
def flexible(items: list[int], label: int | None = None, anything=0) -> None:
    return None
flexible("not checked: list[int] is not a plain class", label="nor is int | None")

@enforce_types
def scale(n: int) -> int:
    return n * 2
assert scale(True) == 2, "bool is a subclass of int, so isinstance accepts it"
```

:::hint
`hints = get_type_hints(func)` maps names (and `"return"`) to hints. A plain class is one for
which `isinstance(hint, type)` is true; also exclude `types.GenericAlias` to be safe, since
`list[int]` imitates a class on some Python versions. In the wrapper:
`bound = sig.bind(*args, **kwargs)`, `bound.apply_defaults()`, then loop over
`bound.arguments.items()`. Note that `-> None` becomes `NoneType` in `get_type_hints`, which is a
plain class, and the check `isinstance(None, NoneType)` is correct.
:::

:::solution
```python
import inspect
import types
from functools import wraps
from typing import get_type_hints

def _is_plain_class(hint):
    return isinstance(hint, type) and not isinstance(hint, types.GenericAlias)

def enforce_types(func):
    hints = get_type_hints(func)
    sig = inspect.signature(func)

    @wraps(func)
    def wrapper(*args, **kwargs):
        bound = sig.bind(*args, **kwargs)
        bound.apply_defaults()
        for name, value in bound.arguments.items():
            hint = hints.get(name)
            if _is_plain_class(hint) and not isinstance(value, hint):
                raise TypeError(f"argument {name!r} must be {hint.__name__}, "
                                f"not {type(value).__name__}")
        result = func(*args, **kwargs)
        ret = hints.get("return")
        if _is_plain_class(ret) and not isinstance(result, ret):
            raise TypeError(f"return value must be {ret.__name__}, "
                            f"not {type(result).__name__}")
        return result
    return wrapper
```
This joins lessons 5 and 7: a decorator that reads annotations. Work done at decoration time
(reading hints, building the signature) is paid once, not on every call. `sig.bind` maps
positional and keyword arguments to parameter names exactly as Python would, and raises
`TypeError` itself for a call with missing or extra arguments. Checking generics is much harder
(is every item of a list an `int`? a generator cannot be inspected without consuming it), which is
why we skip them. Remember the trade-off: this checks one call at a time, at run-time cost,
while a static checker checks all calls once, for free, before the program runs.
:::
:::

:::exercise [hard] Typed composition
Write a generic function `compose(f, g)` that returns the function `x -> g(f(x))` (first `f`,
then `g`). Annotate it with three type variables `A`, `B`, `C` so that the checker knows: `f`
takes an `A` and returns a `B`, `g` takes a `B` and returns a `C`, and the result takes an `A` and
returns a `C`. Use `Callable` from `collections.abc`.

Then write `pipeline(*stages)` that composes any number of one-argument functions left to right
(with no stages it returns the identity function). Annotate it as precisely as you can, and
explain in a comment why it cannot be as precise as `compose`.

```python starter
from collections.abc import Callable
from typing import Any, TypeVar

def compose(f, g):
    pass

def pipeline(*stages):
    pass
```

```python tests
from typing import TypeVar, get_type_hints, get_args
from collections.abc import Callable
add_one = lambda n: n + 1
assert compose(len, add_one)("abcd") == 5
assert compose(str.split, len)("a b c") == 3
assert pipeline()("same") == "same"
assert pipeline(str.strip, str.upper, len)("  hi  ") == 2
assert pipeline(add_one, add_one, str)(1) == "3"

hints = get_type_hints(compose)
(fa,), fb = get_args(hints["f"])
(ga,), gc = get_args(hints["g"])
(ra,), rc = get_args(hints["return"])
assert all(isinstance(t, TypeVar) for t in (fa, fb, gc)), "use type variables"
assert len({fa, fb, gc}) == 3, "three different type variables"
assert fb is ga, "g must accept what f returns"
assert ra is fa and rc is gc, "the result goes from f's input to g's output"
```

:::hint
`Callable[[A], B]` is "a function taking an `A` and returning a `B`". For `compose`, define an
inner function `composed(x: A) -> C` that returns `g(f(x))`. For `pipeline`, think about what
type each stage would need: stage 1 maps `A` to `B`, stage 2 maps `B` to `C`, and so on, with a
new type variable per position. Can a `*stages` parameter express a different type at each
position?
:::

:::solution
```python
from collections.abc import Callable
from typing import Any, TypeVar

A = TypeVar("A")
B = TypeVar("B")
C = TypeVar("C")

def compose(f: Callable[[A], B], g: Callable[[B], C]) -> Callable[[A], C]:
    def composed(x: A) -> C:
        return g(f(x))
    return composed

def pipeline(*stages: Callable[[Any], Any]) -> Callable[[Any], Any]:
    # *stages gives every stage the SAME annotation, but each stage of a real pipeline has its
    # own input and output types, chained: A -> B, B -> C, C -> D ... There is no way to write a
    # different, linked type variable for each position of *stages, so we fall back to Any and
    # lose checking. Use compose (or overloads for 2, 3, 4 stages) when precision matters.
    def run(x: Any) -> Any:
        for stage in stages:
            x = stage(x)
        return x
    return run
```
In `compose`, the shared `B` is the important part: it ties `f`'s output to `g`'s input, so
`compose(len, str.upper)` is rejected (`len` returns `int`, `str.upper` wants a `str`, so mypy
reports that it cannot find a type for `B`), before the program runs. `pipeline` shows a real limit of the type system: variadic parameters
share one type. Typed libraries work around it with `typing.overload` (separate signatures
for 2, 3, 4 ... stages). Knowing where the checker cannot see is as important as using it where
it can.
:::
:::

:::summary
- **Type hints** annotate parameters (`x: int`), return values (`-> str`) and variables. Python stores them (`__annotations__`, `typing.get_type_hints`) but does **not** enforce them; a **static checker** such as mypy or pyright reads them and finds errors without running the code.
- Everyday types: `int`, `str`, `list[str]`, `dict[str, int]`, `tuple[int, str]`, `tuple[int, ...]`, unions `int | str`, optionals `int | None`. `Any` disables checking; prefer `object`, unions, type variables or protocols.
- Checkers **narrow** types after `is None` and `isinstance` tests; that is how you make an `X | None` safe to use. `reveal_type` shows what the checker believes.
- Accept general types (`Iterable`, `Sequence`, `Mapping`, `Callable` from `collections.abc`), return specific ones. Generators are `Iterator[Y]`; `@contextmanager` functions are `Iterator[Y]` too.
- **Type variables** (`T = TypeVar("T")`, or `def f[T](...)` in 3.12+) make functions and classes **generic**; `ParamSpec` types decorators.
- `Protocol` describes duck types structurally; `TypedDict` types fixed-key dictionaries; `Literal` allows specific values.
- Run `mypy --strict` on new code; use `cast` and `# type: ignore[code]` sparingly, and validate untyped data where it enters the program.
:::
