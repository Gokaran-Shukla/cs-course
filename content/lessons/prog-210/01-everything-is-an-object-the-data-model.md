---
title: "Everything is an object: the data model"
minutes: 75
objectives:
  - "Describe every Python value by its identity, type and value, and choose correctly between `is` and `==`"
  - "Explain how names, attributes and the instance and class dictionaries work together during attribute lookup"
  - "Explain how Python turns syntax such as `len(x)`, `x[i]`, `if x:` and `f(x)` into special-method calls on the object's type"
  - "Use the data model to make your own classes behave like built-in numbers, containers and functions"
---

Here is a puzzle that has fooled experienced Python programmers. A tuple cannot be
changed, and a list can. So what happens when you try to extend a list that sits
*inside* a tuple?

```python run
t = (1, 2, [30, 40])
try:
    t[2] += [50, 60]
except TypeError as e:
    print("Error:", e)
print("But look at t:", t)
```

Python raises an error saying the tuple does not support item assignment, and yet the list
inside it *has* changed. Both things happen. By the end of this lesson you will be able to
explain exactly why, step by step, because you will know what Python actually does when it
runs `+=`, `len(x)`, `x[i]`, `if x:` or `f(x)`. The rules that answer these questions are
called the **data model**: the contract between Python's syntax and the objects it works on.
Every other lesson in this module builds on it.

## Identity, type and value

In Python, **every value is an object**: numbers, strings, lists, `None`, functions,
classes, modules, even types themselves. Every object has three things:

| Property | What it is | How to see it | Can it change? |
|---|---|---|---|
| **Identity** | which object this is; in CPython, its address in memory | `id(x)` | never, for the object's whole life |
| **Type** | what kind of object it is, which decides what it can do | `type(x)` | no (in practice) |
| **Value** | the data it holds | depends on the type | only if the type is **mutable** |

```python run
x = [1, 2, 3]
print(id(x), type(x), x)

def greet():
    return "hi"

for obj in [42, 3.5, "text", None, greet, len, int, type]:
    print(f"{obj!r:40} is an instance of {type(obj).__name__}")
```

Look at the last few lines. The function `greet` is an object of type `function`. The
built-in `len` is a `builtin_function_or_method`. The class `int` is an object whose type is
`type`, and so is `type` itself. Classes are objects that make other objects.

There are two ways to compare objects, and they ask different questions:

* `a == b` asks: **do they have the same value?** The answer comes from the type's
  `__eq__` method, so each type decides what "equal" means.
* `a is b` asks: **are they the same object?** It compares identities and cannot be
  changed by any class.

```python run
a = [1, 2, 3]
b = [1, 2, 3]
c = a
print("a == b:", a == b)   # same value
print("a is b:", a is b)   # two different list objects
print("a is c:", a is c)   # two names for one object
c.append(4)
print("a after c.append(4):", a)
```

You met this in prog-112 as **aliasing**: `c = a` does not copy anything. It makes the
name `c` refer to the same object as `a`. A **name** (a variable) is just a label attached
to an object; an assignment attaches a label, and never copies the object.

:::warning Use `is` only for identity
Use `is` for `None` (`if result is None:`) and for other one-of-a-kind objects, and `==`
for values. CPython keeps one shared copy of the small integers from -5 to 256 and of
some short strings, so `x is 256` may happen to be `True` while `x is 257` is `False` for
an equal value. That is an implementation detail that differs between Python versions;
code that relies on it is wrong even when it seems to work.
:::

## Mutable and immutable objects

A type is **mutable** if its objects' values can change after they are made (`list`,
`dict`, `set`, most of your own classes) and **immutable** if they cannot (`int`, `float`,
`str`, `tuple`, `frozenset`, `bytes`). With an immutable object, every "change" really
builds a new object and moves the name to it:

```python run
s = "cat"
print(id(s))
s += "s"            # builds a NEW string "cats" and rebinds s to it
print(id(s), s)

nums = [1, 2]
print(id(nums))
nums += [3]         # changes the SAME list in place
print(id(nums), nums)
```

The identity of `s` changed; the identity of `nums` did not. The same operator `+=` did two
different things, and the type decided which. This is the data model at work: `x += y`
first tries the special method `__iadd__` ("in-place add") on `x`'s type. A list has
`__iadd__`, which extends the list in place and returns the same list. A string has no
`__iadd__`, so Python falls back to `x = x + y`, which calls `__add__` and builds a new
object. Either way, **Python then assigns the result back to the target**.

Now the opening puzzle falls apart neatly. `t[2] += [50, 60]` runs as:

1. Get `t[2]`: that is the list `[30, 40]`.
2. Call that list's `__iadd__([50, 60])`: the list becomes `[30, 40, 50, 60]` **in place**
   and returns itself.
3. Assign the result back: `t[2] = <the list>`. This calls the tuple's `__setitem__`,
   which does not exist, so Python raises `TypeError`.

Step 2 succeeded before step 3 failed, so you get both the error and the change. The tuple
itself never changed: it still holds the same three objects. One of those objects, the list,
changed its own value.

:::note Immutable does not mean "deeply frozen"
A tuple is immutable in the sense that it always holds the **same objects**. If one of those
objects is mutable, the tuple's *value* (as `==` sees it) can still change. That is also
why a tuple containing a list cannot be hashed: `hash((1, [2]))` raises `TypeError`.
:::

## Attributes live in dictionaries

When you write `obj.name`, Python performs an **attribute lookup**. For ordinary objects,
the attributes you set on an instance are stored in a dictionary on the instance, called
`__dict__`, and methods and class-level values are stored in the class's own `__dict__`.

```python run
class Dog:
    species = "Canis familiaris"     # class attribute: shared by all dogs

    def __init__(self, name):
        self.name = name             # instance attribute: one per dog

    def speak(self):
        return f"{self.name} says woof"

rex = Dog("Rex")
print("instance dict:", rex.__dict__)
print("class has:", [k for k in Dog.__dict__ if not k.startswith("__")])
print(rex.species, "|", rex.speak())

rex.species = "Robot dog"           # creates an INSTANCE attribute that shadows the class one
print(rex.__dict__)
print(rex.species, "|", Dog.species, "|", Dog("Fido").species)
```

The rule for reading `obj.attr`, slightly simplified, is:

1. Look in the instance's `__dict__`.
2. If it is not there, look in the class's `__dict__`, then in each base class in turn
   (the order is called the **method resolution order**, `Dog.__mro__`).
3. If it is still not found, call the class's `__getattr__` method, if it has one.
4. Otherwise raise `AttributeError`.

Writing `obj.attr = value` is simpler: it stores into the instance's `__dict__`. That is why
`rex.species = ...` did not change the class; it created a new instance attribute that
**shadows** the class attribute for `rex` only. (The full rule has one more twist, for
objects called *descriptors* such as `@property`; the aside at the end of this lesson
explains it.)

Methods are found by the same lookup. `rex.speak()` finds `speak` in the class, and Python
binds it to `rex` so that `self` is `rex`. You can even call it the long way:

```python run
class Dog:
    def __init__(self, name):
        self.name = name
    def speak(self):
        return f"{self.name} says woof"

rex = Dog("Rex")
print(Dog.speak(rex))            # the function, called with rex as self
bound = rex.speak                # a "bound method" object remembers rex
print(bound, "->", bound())
```

Python also lets you do attribute access by name, with strings, which is useful when the
name is only known at run time:

```python run
class Settings:
    pass

s = Settings()
for key, value in [("width", 80), ("colour", "blue")]:
    setattr(s, key, value)               # same as s.width = 80, ...
print(getattr(s, "width"))               # same as s.width
print(getattr(s, "height", 24))          # a default instead of AttributeError
print(hasattr(s, "colour"), hasattr(s, "font"))
print(vars(s))                           # vars(s) is s.__dict__
```

## Special methods: how syntax becomes method calls

In prog-114 you wrote `__repr__`, `__eq__`, `__lt__` and `__len__`. Now look at the
general rule behind them. Python's syntax and built-in functions do not do the work
themselves; they call **special methods** (also called **dunder methods**, for "double
underscore") on the object's **type**:

| You write | Python calls (roughly) |
|---|---|
| `len(x)` | `type(x).__len__(x)` |
| `x[i]` / `x[i] = v` / `del x[i]` | `__getitem__`, `__setitem__`, `__delitem__` |
| `v in x` | `__contains__` (falls back to iterating) |
| `for v in x:` | `__iter__` (falls back to `__getitem__` with 0, 1, 2, ...) |
| `if x:` / `bool(x)` | `__bool__`, else `__len__`, else always true |
| `x + y` | `x.__add__(y)`, else `y.__radd__(x)` |
| `x += y` | `__iadd__`, else `x = x + y` |
| `x == y`, `x < y` | `__eq__`, `__lt__` |
| `f(a, b)` | `type(f).__call__(f, a, b)` |
| `hash(x)` | `__hash__` |
| `repr(x)`, `str(x)`, `format(x, spec)` | `__repr__`, `__str__`, `__format__` |
| `with x:` | `__enter__`, `__exit__` (lesson 6) |

The collection of these hooks is the data model. It is why Python can be so consistent:
`len` works on strings, lists, dicts, sets and your own classes, because each of them
answers `__len__`. The design choice is that you write `len(x)`, not `x.length()`, and
every type plugs into the same function.

Two details matter in practice.

**Special methods are looked up on the type, not the instance.** Setting `x.__len__ = ...`
on one object does nothing for `len(x)`:

```python run
class Box:
    def __len__(self):
        return 3

b = Box()
b.__len__ = lambda: 99          # stored in the instance dict...
print(len(b))                   # ...but len looks on type(b), so this is 3
print(b.__len__())              # an ordinary attribute call does see the instance dict: 99
```

**Fallbacks give you a lot for a little.** Define only `__getitem__` that accepts 0, 1, 2,
... and raises `IndexError` at the end, and `for`, `in`, `list()` and unpacking all work,
because they fall back to indexing:

```python run
class Squares:
    """The squares of 0..n-1, computed on demand."""
    def __init__(self, n):
        self.n = n
    def __getitem__(self, i):
        if not 0 <= i < self.n:
            raise IndexError(i)
        return i * i

sq = Squares(5)
print(list(sq), 9 in sq, 10 in sq)
for v in sq:
    print(v, end=" ")
print()
a, b, *rest = sq
print(a, b, rest)
```

Truth works the same way. An object is false if its `__bool__` returns `False`; if it has no
`__bool__` but has `__len__`, it is false when the length is 0; otherwise it is always true.
That is the rule behind "empty containers are false".

:::example Why `if obj:` was always true
**Problem.** A student writes a `Queue` class with an `items` list and a method `size()`,
then writes `while queue:` to process items until it is empty. The loop never stops. Why, and
what is the fix?

**Plan.** Apply the truth rule: `__bool__`, then `__len__`, then "always true".

**Solution.**

1. The class defines neither `__bool__` nor `__len__`.
2. So by the third rule every `Queue` object is true, even an empty one.
3. The fix is to plug into the data model with `__len__`, which also makes `len(queue)` work:

```python run
class Queue:
    def __init__(self):
        self.items = []
    def push(self, x):
        self.items.append(x)
    def pop(self):
        return self.items.pop(0)
    def __len__(self):
        return len(self.items)

q = Queue()
for job in ["a", "b", "c"]:
    q.push(job)
while q:                          # uses __len__: stops when the length is 0
    print("processing", q.pop())
print("empty queue is false:", not q, "| len:", len(q))
```

**Check.** The loop processes three jobs and stops. An empty queue is now false, and
`len(q)` reports 0.
:::

## Callables: functions are objects too

A **callable** is any object you can put `(...)` after. Functions, methods and classes are
callable, and so is any object whose type defines `__call__`. The built-in `callable(x)`
tells you which objects are.

Because functions are objects, they have attributes, and you can add your own:

```python run
def area(width, height=1):
    """Area of a rectangle."""
    return width * height

print(area.__name__, "|", area.__doc__, "|", area.__defaults__)
print(area.__code__.co_varnames)        # the function's local variable names
area.unit = "m^2"                       # functions have a __dict__ too
print(area(3, 4), area.unit)
Cat = type("Cat", (), {"sound": "miaow"})   # build a class at run time
print(callable(area), callable(Cat), callable(42), Cat().sound)
```

(The `Cat` line shows that `type(name, bases, namespace)` builds a class at run time: a
class really is just an object made by calling `type`.)

Making your own objects callable is useful when something behaves like a function but
needs to carry data or configuration:

```python run
class Polynomial:
    """A polynomial with coefficients from the constant term upwards."""
    def __init__(self, *coeffs):
        self.coeffs = list(coeffs)

    def __call__(self, x):                 # p(x) evaluates the polynomial
        result = 0
        for c in reversed(self.coeffs):    # Horner's rule
            result = result * x + c
        return result

    def __repr__(self):
        return f"Polynomial{tuple(self.coeffs)}"

p = Polynomial(1, 0, 2)                    # 1 + 0x + 2x^2
print(p, p(0), p(3), callable(p))
print([p(x) for x in range(5)])
print(list(map(p, [1, 2, 3])))            # usable anywhere a function is expected
```

`map` does not care whether `p` is a function or a `Polynomial`; it only needs something it
can call. This attitude, judging an object by what it can do rather than by what class it
is, is called **duck typing** ("if it walks like a duck and quacks like a duck..."). The
data model is what makes duck typing work: "can be called", "has a length" and "can be
iterated" all mean "has the right special method".

:::example A polynomial that behaves like a number
**Problem.** Extend `Polynomial` so that `p + q` adds polynomials, `p + 5` and `5 + p` add a
constant, `p == q` compares them, `len(p)` gives the number of coefficients, and the zero
polynomial is false.

**Plan.** Map each requirement onto the table above: `__add__` and `__radd__`, `__eq__`,
`__len__`, `__bool__`. Strip trailing zero coefficients so that equal polynomials have equal
lists. Return `NotImplemented` (not an error) for types we do not understand, so Python can
try the other operand.

**Solution.**

```python run
class Polynomial:
    def __init__(self, *coeffs):
        c = list(coeffs)
        while c and c[-1] == 0:          # 1. normalise: drop trailing zeros
            c.pop()
        self.coeffs = c

    def __call__(self, x):
        result = 0
        for c in reversed(self.coeffs):
            result = result * x + c
        return result

    def __add__(self, other):            # 2. p + q and p + 5
        if isinstance(other, (int, float)):
            other = Polynomial(other)
        if not isinstance(other, Polynomial):
            return NotImplemented
        n = max(len(self.coeffs), len(other.coeffs))
        a = self.coeffs + [0] * (n - len(self.coeffs))
        b = other.coeffs + [0] * (n - len(other.coeffs))
        return Polynomial(*[x + y for x, y in zip(a, b)])

    __radd__ = __add__                    # 3. 5 + p: addition is symmetric

    def __eq__(self, other):              # 4. value equality
        if not isinstance(other, Polynomial):
            return NotImplemented
        return self.coeffs == other.coeffs

    def __len__(self):                    # 5. number of coefficients
        return len(self.coeffs)

    def __bool__(self):                   # 6. the zero polynomial is false
        return bool(self.coeffs)

    def __repr__(self):
        return f"Polynomial{tuple(self.coeffs)}"

p = Polynomial(1, 2)          # 1 + 2x
q = Polynomial(0, -2, 3)      # -2x + 3x^2
print(p + q, (p + q)(2))
print(p + 5, 5 + p)
print(p + Polynomial(0, -2) == Polynomial(1), len(p + q))
zero = Polynomial(1) + Polynomial(-1)
print(zero, bool(zero), bool(p))
```

**Check.** $(1 + 2x) + (-2x + 3x^2) = 1 + 3x^2$, and at $x = 2$ that is $13$, which matches.
`5 + p` works because `int.__add__` returns `NotImplemented` for a `Polynomial`, so Python
tries `p.__radd__(5)`. The sum $1 + (-1)$ normalises to no coefficients and is false.
Because we defined `__eq__` without `__hash__`, Python set `__hash__` to `None`, so these
mutable polynomials cannot be used as dictionary keys: exactly the rule from prog-114.
:::

:::warning Common mistakes with the data model
1. **Using `is` to compare values.** `if name is "admin":` or `if n is 1000:` may work in a
   quick test and fail later. Use `==` for values, `is` for `None`.
2. **Expecting assignment to copy.** `b = a` makes an alias. For a copy of a list use
   `a.copy()` or `list(a)`; for nested data use `copy.deepcopy(a)`.
3. **Calling special methods directly.** Write `len(x)`, not `x.__len__()`. The built-ins
   do extra work (for example `len` checks that the result is a non-negative `int`), and
   the operator forms handle `NotImplemented` and reflected methods for you.
4. **Raising instead of returning `NotImplemented`.** In `__add__` or `__eq__`, an unknown
   operand type should `return NotImplemented` so that Python can try the other object.
   (Do not confuse it with `NotImplementedError`, an exception for unfinished methods.)
5. **Forgetting that `__getattr__` must raise `AttributeError`.** If it raises `KeyError`
   or returns `None` for unknown names, `hasattr`, `getattr` with a default and `copy`
   all misbehave.
6. **Shadowing a class attribute by accident.** `self.count += 1` on a class attribute
   `count` creates an instance attribute; the class's counter never changes. Write
   `type(self).count += 1` (or `ClassName.count += 1`) when you mean the shared value.
:::

:::quiz Quick check
- q: "After `a = [1, 2]; b = a; a = a + [3]`, what is `b`?"
  options: ["`[1, 2]`", "`[1, 2, 3]`", "`[3]`", "An error"]
  answer: A
  solution: |
    1. `b = a` makes `b` another name for the list `[1, 2]`.
    2. `a + [3]` calls `list.__add__`, which builds a **new** list `[1, 2, 3]`.
    3. `a = ...` rebinds only the name `a` to the new list. `b` still refers to the old one.
    4. So `b` is **`[1, 2]`**. B would be the answer for `a += [3]`, which changes the list in place.
- q: "A class defines `__len__` returning 0 but no `__bool__`. What does `bool(obj)` give?"
  options: ["`True`, because every object is true", "`False`", "An error, because `__bool__` is missing", "`0`"]
  answer: B
  solution: |
    1. Python looks for `__bool__` first. It is missing.
    2. It then uses `__len__`: a length of 0 means false.
    3. So `bool(obj)` is **`False`**. A describes only objects with neither method; D is wrong because `bool` always returns a bool.
- q: "Which of these are objects in Python? Select all that apply."
  type: multi
  options: ["The number `7`", "The function `print`", "The class `str`", "The module `math` after `import math`"]
  answer: [A, B, C, D]
  solution: |
    1. Every value in Python is an object, with an identity, a type and a value.
    2. `7` is an `int` object; `print` is a built-in function object; `str` is a class, which is an object of type `type`; an imported module is an object of type `module`.
    3. So **all four** are objects.
- q: "Why does `t = (1, [2]); t[1] += [3]` both raise `TypeError` and change `t[1]`?"
  options: ["Because tuples are secretly mutable", "Because `+=` first extends the list in place, then tries to assign it back into the tuple, which fails", "Because Python retries the operation after the error", "Because `+=` copies the tuple"]
  answer: B
  solution: |
    1. `t[1] += [3]` gets `t[1]` (the list), then calls its `__iadd__`, which extends it in place: now `[2, 3]`.
    2. Python then assigns the result back with `t[1] = ...`, which needs the tuple's `__setitem__`; tuples have none, so `TypeError` is raised.
    3. Step 1 already happened, so the list stays changed. The answer is **B**. A is wrong: the tuple still holds the same objects; C and D describe things Python never does.
:::

## Going deeper

:::aside Descriptors: how methods and properties really work
Attribute lookup has one more layer. If the attribute found **in the class** is an object
whose type defines `__get__`, Python calls that `__get__` instead of returning the object.
Such an object is a **descriptor**. Plain functions are descriptors: `Dog.__dict__["speak"]`
is a function, and its `__get__` produces the bound method when you write `rex.speak`.
`@property`, `@classmethod` and `@staticmethod` (lesson 5) are descriptors too. A
descriptor that also defines `__set__` (a **data descriptor**, such as a property) takes
priority even over the instance's `__dict__`, which is how a property can intercept
`obj.x = 5`. Ramalho's *Fluent Python* (2nd ed.), chapter 23, is the classic explanation.
:::

:::aside `__slots__`: objects without a `__dict__`
A class can declare `__slots__ = ("x", "y")`. Its instances then store exactly those
attributes in a fixed array instead of a dictionary: they use less memory and refuse any
other attribute (`p.z = 1` raises `AttributeError`). This matters when you create millions
of small objects; `@dataclass(slots=True)` does it for you.
:::

## Exercises

:::exercise [easy] Same object or same value?
Write `compare(a, b)` that returns one of three strings: `"same object"` if `a` and `b` are
the identical object, `"equal values"` if they are different objects with equal values, and
`"different"` otherwise.

```python starter
def compare(a, b):
    # your code here
    pass
```

```python tests
x = [1, 2]
assert compare(x, x) == "same object"
assert compare(x, [1, 2]) == "equal values", "two separate lists with the same items"
assert compare([1], [2]) == "different"
assert compare(None, None) == "same object"
assert compare(1, 1.0) == "equal values", "1 == 1.0 but they are different objects"
```

:::solution
```python
def compare(a, b):
    if a is b:
        return "same object"
    if a == b:
        return "equal values"
    return "different"
```
The order matters: an object is always equal to itself, so test identity **first**.
`1 == 1.0` is `True` but an `int` and a `float` can never be the same object, so that pair
gives `"equal values"`.
:::
:::

:::exercise [easy] Describe an object
Write `describe(obj)` that returns a string of the form `"<type name>, callable"` or
`"<type name>, not callable"`, for example `describe(len)` gives
`"builtin_function_or_method, callable"` and `describe([1])` gives `"list, not callable"`.

```python starter
def describe(obj):
    # your code here
    pass
```

```python tests
assert describe([1]) == "list, not callable"
assert describe(len) == "builtin_function_or_method, callable"
assert describe(int) == "type, callable", "a class is an object of type 'type', and classes are callable"
def f(): pass
assert describe(f) == "function, callable"
assert describe("hi") == "str, not callable"
```

:::solution
```python
def describe(obj):
    kind = "callable" if callable(obj) else "not callable"
    return f"{type(obj).__name__}, {kind}"
```
`type(obj)` is the object's class, and every class has a `__name__`. `callable` checks
whether the object's type defines `__call__`. Classes are callable (calling one makes an
instance), and their own type is `type`.
:::
:::

:::exercise [medium] A vector that acts like a sequence
Write a class `Vector` that stores any number of numbers. Make `len(v)` give the number of
components, `v[i]` return a component (negative indexes and slices should work as for lists;
a slice may return a plain list), `bool(v)` be false only when every component is 0 (or there
are none), `v == w` compare components, and `repr(v)` look like `Vector(1, 2, 3)`.

```python starter
class Vector:
    def __init__(self, *components):
        self.components = list(components)
    # add special methods here
```

```python tests
v = Vector(1, 2, 3)
assert len(v) == 3
assert v[0] == 1 and v[-1] == 3
assert v[1:] == [2, 3]
assert list(v) == [1, 2, 3], "iteration should work through __getitem__ or __iter__"
assert 2 in v
assert bool(v) and not bool(Vector(0, 0)) and not bool(Vector())
assert v == Vector(1, 2, 3) and v != Vector(1, 2)
assert repr(v) == "Vector(1, 2, 3)", repr(v)
```

:::hint
Delegate to the list: `__getitem__` can simply return `self.components[i]`, which handles
negative indexes and slices for you, and raises `IndexError` at the end so iteration works.
`__bool__` is `any(self.components)`. In `__repr__`, `", ".join(map(str, ...))` builds the
inside.
:::

:::solution
```python
class Vector:
    def __init__(self, *components):
        self.components = list(components)

    def __len__(self):
        return len(self.components)

    def __getitem__(self, i):
        return self.components[i]

    def __bool__(self):
        return any(x != 0 for x in self.components)

    def __eq__(self, other):
        if not isinstance(other, Vector):
            return NotImplemented
        return self.components == other.components

    def __repr__(self):
        inside = ", ".join(repr(x) for x in self.components)
        return f"Vector({inside})"
```
Iteration and `in` work without `__iter__` or `__contains__` because Python falls back to
calling `__getitem__` with 0, 1, 2, ... until `IndexError`. We define `__bool__` explicitly
because the default (via `__len__`) would make `Vector(0, 0)` true.
:::
:::

:::exercise [medium] Count the calls
Write a class `CallCounter` that wraps a function. Calling the wrapper calls the function
with the same arguments and returns its result, and the wrapper's `count` attribute records
how many times it has been called.

```python starter
class CallCounter:
    def __init__(self, func):
        pass
```

```python tests
def add(a, b):
    return a + b

counted = CallCounter(add)
assert counted.count == 0
assert counted(2, 3) == 5
assert counted(b=1, a=1) == 2, "keyword arguments must be passed on too"
assert counted.count == 2
assert callable(counted)
```

:::hint
Store the function and a counter in `__init__`. In `__call__(self, *args, **kwargs)`,
increase the counter and return `self.func(*args, **kwargs)`.
:::

:::solution
```python
class CallCounter:
    def __init__(self, func):
        self.func = func
        self.count = 0

    def __call__(self, *args, **kwargs):
        self.count += 1
        return self.func(*args, **kwargs)
```
`*args, **kwargs` (prog-111) collects any positional and keyword arguments and passes them
on unchanged, so the wrapper works for any function. This object "is" a function in every
way that matters, by duck typing. In lesson 5 you will write the same thing as a decorator.
:::
:::

:::exercise [hard] An attribute dictionary
Write a class `AttrDict` that stores its data in a dictionary but lets you use attribute
syntax as well as item syntax: after `d = AttrDict(host="x")`, both `d.host` and
`d["host"]` give `"x"`; `d.port = 80` stores `"port"` in the dictionary; reading a missing
attribute raises `AttributeError` (so that `hasattr` and `getattr(d, name, default)` work),
and reading a missing key raises `KeyError`. `d.to_dict()` returns a copy of the data.

```python starter
class AttrDict:
    def __init__(self, **data):
        pass
```

```python tests
d = AttrDict(host="example", debug=False)
assert d.host == "example" and d["debug"] is False
d.port = 80
assert d["port"] == 80
d["user"] = "ana"
assert d.user == "ana"
assert hasattr(d, "port") and not hasattr(d, "nope")
assert getattr(d, "missing", 42) == 42
try:
    d["missing"]
    assert False, "a missing key must raise KeyError"
except KeyError:
    pass
assert d.to_dict() == {"host": "example", "debug": False, "port": 80, "user": "ana"}
c = d.to_dict(); c["host"] = "changed"
assert d.host == "example", "to_dict must return a copy"
```

:::hint
`__getattr__` is called only when normal lookup fails, so it is the right place to look in
the dictionary. Convert `KeyError` into `AttributeError` there. `__setattr__` is called for
**every** assignment, including `self._data = {}` in `__init__`; to store the dictionary
itself without recursion, use `object.__setattr__(self, "_data", {})`.
:::

:::solution
```python
class AttrDict:
    def __init__(self, **data):
        object.__setattr__(self, "_data", dict(data))   # bypass our own __setattr__

    def __getattr__(self, name):          # only called when normal lookup fails
        try:
            return self._data[name]
        except KeyError:
            raise AttributeError(name) from None

    def __setattr__(self, name, value):   # called for every attribute assignment
        self._data[name] = value

    def __getitem__(self, key):
        return self._data[key]

    def __setitem__(self, key, value):
        self._data[key] = value

    def to_dict(self):
        return dict(self._data)
```
Three points make this work. `__getattr__` only runs for names that normal lookup could not
find, so `self._data` and `self.to_dict` are found normally and never recurse. Converting the
`KeyError` into `AttributeError` is what lets `hasattr` and `getattr` with a default behave.
And `__setattr__` intercepts every assignment, so `__init__` must store `_data` with
`object.__setattr__`, the base behaviour, or it would try to put `_data` inside `_data`
before `_data` exists.
:::
:::

:::exercise [hard] Explain, then predict
Without running it, predict each printed line of this program and explain each one using the
ideas of this lesson. Then write a function `predictions()` that returns your five lines as a
list of strings, exactly as printed.

```python starter
class Counter:
    total = 0
    def __init__(self):
        self.total += 1

a = Counter()
b = Counter()
print(Counter.total)
print(a.total, b.total)
nums = [1, 2]
alias = nums
nums += [3]
print(alias)
word = "ab"
same = word
word += "c"
print(same)
print(len([[]]), bool([[]]))

def predictions():
    return ["", "", "", "", ""]
```

```python tests
assert predictions() == ["0", "1 1", "[1, 2, 3]", "ab", "1 True"], predictions()
```

:::hint
`self.total += 1` reads `self.total` (found on the class), adds 1 and then **assigns**
`self.total`: where does an assignment to `self.something` store the value? For the list
and the string, ask which type has `__iadd__`.
:::

:::solution
```python
def predictions():
    return ["0", "1 1", "[1, 2, 3]", "ab", "1 True"]
```
1. `self.total += 1` reads `self.total`, which lookup finds on the class (0), computes 1 and
   assigns `self.total = 1`, which creates an **instance** attribute. The class attribute
   is never changed, so `Counter.total` is `0`.
2. Each instance has its own `total` of 1: `1 1`.
3. `list` has `__iadd__`, so `nums += [3]` extends the one list that both names share:
   `[1, 2, 3]`.
4. `str` has no `__iadd__`, so `word += "c"` builds a new string and rebinds only `word`;
   `same` still refers to `"ab"`.
5. `[[]]` is a list containing one (empty) list: its length is 1, and a non-empty list is
   true, so `1 True`.
:::
:::

:::summary
- Every value is an **object** with an **identity** (`id`, compared by `is`), a **type** (`type(x)`) and a **value** (compared by `==`). Functions, classes and modules are objects too.
- Names are labels: assignment binds a name to an object and never copies. **Mutable** objects can change in place; "changing" an **immutable** object builds a new one.
- `x += y` tries `__iadd__` (in place) and falls back to `x = x + y`, then always assigns back; that explains the tuple-with-a-list puzzle.
- Attribute lookup checks the instance `__dict__`, then the class and its bases (the MRO), then `__getattr__`; assignment stores on the instance. `getattr`, `setattr`, `hasattr` and `vars` work with names as strings.
- Syntax and built-ins call **special methods on the type**: `len` calls `__len__`, `x[i]` calls `__getitem__`, `f()` calls `__call__`, `if x:` uses `__bool__` then `__len__`.
- Fallbacks such as iteration through `__getitem__` and `__radd__` after `NotImplemented` let a few methods give a class rich behaviour. Judging objects by their methods, not their class, is **duck typing**.
:::
