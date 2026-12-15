---
title: "Modules and packages"
minutes: 65
objectives:
  - "Explain what happens when Python imports a module, and use the different forms of `import`"
  - "Describe how Python finds a module, and avoid shadowing the standard library"
  - "Write files that work both as importable modules and as scripts, using `__name__`"
  - "Organise a program as a package with `__init__.py`, relative imports and `__main__.py`"
  - "Choose module boundaries with high cohesion and low coupling, and break circular imports"
---

Your to-do program started as forty lines. Now it is four hundred: a dataclass, a dozen
functions for the commands, the code that reads and writes the save file, the main loop and
a help text, all in one file. To change how the list is printed you scroll past the JSON
code; to find the save function you search for it; a helper called `load` in one part
quietly clashes with another `load` further down. Every program that grows meets this
moment. The answer is the same in every language: split the program into separate files
with clear jobs, and let each file use the others through a small, well-defined front door.
In Python those files are **modules**, and folders of them are **packages**.

:::note Files on this page
Real projects keep modules as files on disk. So that every example on this page runs in your
browser, each block first writes its files into a fresh temporary folder with a small helper,
`make_project`, and then imports them exactly as you would on your own computer. The helper
also makes Python forget modules of the same name from earlier runs. On your own machine you
would simply create the files in your editor.
:::

## Why split a program?

Splitting is not about making files smaller; it is about making each part *understandable on
its own*. A good split gives you:

* **Separation of concerns**: storage code knows about files, display code knows about
  text, and neither knows about the other's details.
* **Namespaces**: a `load` in `storage` and a `load` in `settings` no longer clash, because
  you write `storage.load` and `settings.load`.
* **Reuse**: a module that knows nothing about to-do lists can go into your next project.
* **Testing in isolation**: you can test the storage module without typing a single command.

John Ousterhout's *A Philosophy of Software Design* (chapter 4, "Modules should be deep")
gives the key test of a good module. Every module has an **interface** (what a user of it
must know: its function names, parameters and promises) and an **implementation** (the
code inside). A **deep module** has a small, simple interface hiding a lot of useful work;
think of `json.dumps`, one function that hides hundreds of lines. A **shallow module** has
an interface almost as complicated as its implementation, so it adds things to learn without
saving any effort. Aim for deep.

## Modules: one file, one namespace

A **module** is a file of Python code whose name ends in `.py`. The statement
`import geometry` finds the file `geometry.py`, *runs it from top to bottom*, and binds the
name `geometry` to the resulting **module object**. Everything the file defined (functions,
classes, variables) becomes an **attribute** of that object, reached with a dot. The set of
names a module defines is its **namespace**.

```python run
import sys, tempfile, importlib
from pathlib import Path

def make_project(files):
    """Write {path: source} into a new temporary folder and let Python import from it."""
    root = Path(tempfile.mkdtemp())
    for name, source in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(source)
    tops = {Path(name).parts[0].removesuffix(".py") for name in files}
    for mod in list(sys.modules):          # forget modules from earlier runs
        if mod.split(".")[0] in tops:
            del sys.modules[mod]
    sys.path.insert(0, str(root))
    importlib.invalidate_caches()
    return root

make_project({"geometry.py": '''
"""Areas of simple shapes."""
import math
print("  (geometry.py is running)")

PI = math.pi

def circle_area(r):
    return PI * r * r

def square_area(side):
    return side * side
'''})

import geometry                  # runs geometry.py: you see its print
import geometry                  # already imported: nothing runs again
print(geometry.circle_area(2))
print(geometry.__doc__)
print([name for name in dir(geometry) if not name.startswith("_")])
```

Three facts to notice:

1. The module's code ran **once**, at the first import. Python keeps imported modules in a
   dictionary, `sys.modules`, and a second `import` just looks the module up there.
2. The module's docstring (its first string) is its `__doc__`, just as for functions.
3. `math` appears in `dir(geometry)`: names that a module imports become part of its
   namespace too.

There are several forms of `import`. They all run the module once; they differ in which
names they create in *your* file:

| Statement | Names you get | Use it as |
|---|---|---|
| `import geometry` | `geometry` | `geometry.circle_area(2)` |
| `import geometry as geo` | `geo` | `geo.circle_area(2)` |
| `from geometry import circle_area` | `circle_area` | `circle_area(2)` |
| `from geometry import circle_area as ca` | `ca` | `ca(2)` |
| `from geometry import *` | every public name | avoid: you can't see where names come from |

The plain `import geometry` form is the clearest in a larger program: every use says where
the name comes from. `from ... import` is handy for one or two names you use constantly.

## How Python finds a module

When you write `import name`, Python looks in `sys.modules` first. If the module isn't
there, it searches the folders listed in `sys.path`, **in order**, for `name.py` (or a
package folder called `name`). The first match wins. `sys.path` starts with the folder of
the script you ran (or the current folder), followed by the folders of the **standard
library**, the modules that come with Python such as `math`, `json` and `random`, and then
installed third-party packages.

```python run
import sys
for folder in sys.path[:5]:
    print(folder or "(the current folder)")
```

"The first match wins" has a famous consequence. Name your own file `random.py`, and
`import random` anywhere in your program (or in a library you use!) finds *your* file
instead of the standard one. This is called **shadowing**:

```python run
import sys, tempfile, importlib
from pathlib import Path

root = Path(tempfile.mkdtemp())
(root / "statistics.py").write_text('print("  this is MY statistics.py")\n')
saved = sys.modules.pop("statistics", None)      # forget the real one for this demo
sys.path.insert(0, str(root))
importlib.invalidate_caches()

import statistics
print("has mean?", hasattr(statistics, "mean"))   # False: wrong module!
print("found at:", statistics.__file__)

# tidy up so the rest of the page is not affected
sys.path.remove(str(root))
del sys.modules["statistics"]
if saved is not None:
    sys.modules["statistics"] = saved
```

The symptom is baffling: `AttributeError: module 'statistics' has no attribute 'mean'`
for a function you *know* exists. When you see an error like that, print the module's
`__file__` to see which file was really imported, and never name your own files after
standard modules (`random.py`, `math.py`, `json.py`, `test.py`, `string.py`).

## Scripts and modules: `__name__`

Every module has a variable `__name__`. When the file is imported, `__name__` is the
module's name, such as `"geometry"`. When the file is run directly as a program
(`python geometry.py`), Python sets `__name__` to the special string `"__main__"`. This
lets one file be both a library and a program:

```python
def circle_area(r):
    ...

if __name__ == "__main__":      # only when run as a program
    print(circle_area(2))      # a quick demo or a command-line interface
```

Without the check, the demo would also run every time another module imported the file,
printing things nobody asked for. The standard module `runpy` can run a file "as a
program", which lets us see both behaviours here:

```python run
import sys, tempfile, importlib, runpy
from pathlib import Path

root = Path(tempfile.mkdtemp())
(root / "shout.py").write_text('''
def shout(text):
    return text.upper() + "!"

print("  __name__ is", repr(__name__))
if __name__ == "__main__":
    print("  demo:", shout("hello"))
''')
sys.modules.pop("shout", None)
sys.path.insert(0, str(root))
importlib.invalidate_caches()

print("Importing it:")
import shout
print("Running it as a program:")
runpy.run_path(str(root / "shout.py"), run_name="__main__")
```

The guard is the standard way to give a module a "main" entry point. In a finished program
the guarded part is usually a single line: `main()`.

## Packages: folders of modules

When a program has more than a handful of modules, group them in a **package**: a folder
containing modules and a file called `__init__.py`. You import its modules with dotted
names, `import todo.storage`, and the package's `__init__.py` runs first (it is often empty,
or holds the package's docstring and a few convenient imports).

Inside a package, modules import each other with **relative imports**: `from . import
model` means "the module `model` in *this* package", and `from .model import Task` means
"the name `Task` from this package's `model`". A leading dot means "this package"; two dots
mean "the package above". Relative imports keep working if you rename or move the package.

A package can also have a `__main__.py`. Then `python -m todo` runs it, which is the
standard way to start a program that is a package.

:::example Splitting the to-do program into a package
**Problem.** The to-do program lives in one file. Split it into a package `todo` with
separate modules for the data model, the saving and loading, and the program's entry
point, and check that it still works.

**Plan.** Group code by what it is *about*: the data and the operations on it (`model`),
the file format (`storage`), and starting the program (`__main__`). Storage needs `Task`, so
it imports from `model`; `model` imports nothing of ours. Dependencies point one way.

**Solution.**

```python run
import sys, tempfile, importlib, runpy
from pathlib import Path

def make_project(files):
    """Write {path: source} into a new temporary folder and let Python import from it."""
    root = Path(tempfile.mkdtemp())
    for name, source in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(source)
    tops = {Path(name).parts[0].removesuffix(".py") for name in files}
    for mod in list(sys.modules):
        if mod.split(".")[0] in tops:
            del sys.modules[mod]
    sys.path.insert(0, str(root))
    importlib.invalidate_caches()
    return root

make_project({
"todo/__init__.py": '''
"""A small to-do list manager."""
__version__ = "1.0"
''',
"todo/model.py": '''
"""Tasks and the operations on a list of tasks."""
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def add_task(tasks, text):
    tasks.append(Task(text))
    return len(tasks)

def complete_task(tasks, n):
    tasks[n - 1].done = True
''',
"todo/storage.py": '''
"""Save tasks to, and load them from, a JSON file."""
import json
from dataclasses import asdict
from .model import Task

def save_tasks(tasks, path):
    with open(path, "w") as f:
        json.dump([asdict(t) for t in tasks], f)

def load_tasks(path):
    with open(path) as f:
        return [Task(**d) for d in json.load(f)]
''',
"todo/__main__.py": '''
import tempfile, os
from . import model, storage

tasks = []
model.add_task(tasks, "Buy milk")
model.add_task(tasks, "Call Sam")
model.complete_task(tasks, 1)
path = os.path.join(tempfile.mkdtemp(), "todo.json")
storage.save_tasks(tasks, path)
print("Saved and reloaded:", storage.load_tasks(path))
''',
})

import todo
print("todo version", todo.__version__, "-", todo.__doc__.strip())
runpy.run_module("todo", run_name="__main__")      # what `python -m todo` does
```

The project now looks like this on disk:

```text
todo/
    __init__.py      package docstring, version
    __main__.py      entry point: python -m todo
    model.py         Task, add_task, complete_task   (imports nothing of ours)
    storage.py       save_tasks, load_tasks           (imports .model)
```

**Check.** The saved and reloaded list equals the original: `Buy milk` is done,
`Call Sam` is not. Each module has a one-line docstring saying what it is about. If you
can't write that line, the module's job isn't clear yet.
:::

## Drawing the boundaries

Where should one module end and the next begin? Two words guide the choice:

* **Cohesion**: how closely the things *inside* a module belong together. High cohesion
  is good: everything in `storage` is about the save file.
* **Coupling**: how much modules depend on each other's details. Low coupling is good: the
  display code shouldn't break because the JSON layout changed.

A reliable shape for small programs is a stack of **layers**, where each layer may import
only the layers below it:

```text
   __main__ / cli      reads input, prints output        (the only layer that talks to the user)
        |
     commands          turns a command line into a change and a reply
        |
   model   storage     tasks and their rules  |  the save file
```

When dependencies only point downwards, you can test the bottom layers on their own, and
you can replace the top layer (say, with a web page) without touching the rest.

When two modules import *each other*, you have a **circular import**, and Python can trip
over it. Remember that an import *runs* the module. If `a` starts running, imports `b`, and
`b` immediately asks `a` for a name that `a` hasn't defined yet (because `a` is still on its
first line), the name doesn't exist yet. Python reports a **partially initialised module**:

```python run
import sys, tempfile, importlib
from pathlib import Path

root = Path(tempfile.mkdtemp())
(root / "ping.py").write_text("from pong import PONG\nPING = 'ping'\n")
(root / "pong.py").write_text("from ping import PING\nPONG = 'pong'\n")
for m in ("ping", "pong"):
    sys.modules.pop(m, None)
sys.path.insert(0, str(root))
importlib.invalidate_caches()

try:
    import ping
except ImportError as e:
    print("ImportError:", e)
```

:::example Breaking a circular import
**Problem.** In a shop program, `orders.py` needs `customers.discount` to price an order,
and `customers.py` needs `orders.ORDERS` to count a customer's orders. They import each
other, and the program crashes at start-up. Fix the design.

**Plan.** A cycle usually means some piece of data or logic is in the wrong place. Find what
both modules need and give it a home of its own, lower down, so that dependencies point one
way again.

**Solution.**

1. Draw the arrows: `orders -> customers` (for `discount`) and `customers -> orders` (for
   `ORDERS`). A cycle.
2. What is shared? The list of orders is *data*; both modules depend on it.
3. Move the data into a new bottom module, `data.py`, that imports nothing.
4. Now `customers -> data` and `orders -> customers, data`. No cycle.

```python run
import sys, tempfile, importlib
from pathlib import Path

root = Path(tempfile.mkdtemp())
files = {
"data.py": '''
ORDERS = [("ana", 30), ("ben", 50), ("ana", 20)]
''',
"customers.py": '''
from data import ORDERS

def order_count(name):
    return sum(1 for who, _ in ORDERS if who == name)

def discount(name):
    """Loyal customers (2 or more orders) get 10% off."""
    return 0.10 if order_count(name) >= 2 else 0.0
''',
"orders.py": '''
from data import ORDERS
from customers import discount

def price(name, amount):
    return round(amount * (1 - discount(name)), 2)
''',
}
for name, src in files.items():
    (root / name).write_text(src)
    sys.modules.pop(name[:-3], None)
sys.path.insert(0, str(root))
importlib.invalidate_caches()

import orders
print(orders.price("ana", 100))    # ana has 2 orders: 10% off
print(orders.price("ben", 100))
```

**Check.** It imports cleanly and prices correctly: 90.0 for a loyal customer, 100.0
otherwise. Moving an `import` inside a function also silences the error, but it hides the
real problem; a new bottom module removes it.
:::

Two smaller conventions help keep interfaces small. A name starting with an underscore,
like `_parse_line`, is **private** by convention: "used inside this module, don't rely on
it from outside". Python doesn't enforce this, but every Python programmer respects it, and
`from module import *` skips such names. A module can also list its public names in a
variable `__all__ = ["save_tasks", "load_tasks"]`.

:::warning Common mistakes
1. **Naming a file after a standard module.** `random.py`, `json.py`, `math.py`, `test.py`
   shadow the real ones. Check `module.__file__` when a well-known function seems missing.
2. **Code at the top level that should be guarded.** A module that prints, asks for input or
   starts the program when merely imported. Put it under `if __name__ == "__main__":`.
3. **Expecting a module to re-run.** A second `import` does nothing. If you edit a module
   while experimenting, restart Python (or use `importlib.reload`, with care).
4. **Running a package's module directly.** `python todo/storage.py` fails on
   `from .model import Task` with "attempted relative import with no known parent package".
   Run packages with `python -m todo` from the folder *containing* `todo`.
5. **Circular imports.** Two modules importing each other, especially with
   `from x import name`. Redraw the boundaries so dependencies point one way.
6. **Splitting too finely.** Ten modules of five lines each are shallow: more names, more
   imports, no less complexity. Split by *job*, not by line count.
:::

:::quiz Quick check
- q: "A file `tools.py` contains `print(\"hi\")` at the top level. A program runs `import tools` twice. How many times is `hi` printed?"
  options: ["0", "1", "2", "It depends on `__name__`"]
  answer: B
  solution: |
    1. The first `import tools` runs the whole file once, printing `hi`, and stores the module in `sys.modules`.
    2. The second `import tools` finds it in `sys.modules` and runs nothing.
    3. So `hi` is printed once. `__name__` only decides what a guarded block does; this `print` is not guarded.
- q: "Inside the file `report.py`, what is `__name__` when you run `python report.py`?"
  options: ["`\"report\"`", "`\"report.py\"`", "`\"__main__\"`", "`None`"]
  answer: C
  solution: |
    1. When a file is run directly as a program, Python sets its `__name__` to `"__main__"`.
    2. Only when the file is imported is `__name__` the module's name, `"report"`.
    3. That difference is what `if __name__ == "__main__":` tests.
- q: "In the package `todo`, the module `storage.py` contains `from .model import Task`. What does the leading dot mean?"
  options: ["The current folder of the terminal.", "The package that contains `storage`, that is `todo`.", "The standard library.", "A hidden file."]
  answer: B
  solution: |
    1. A relative import with one dot means 'this package': the package that the importing module belongs to.
    2. `storage` belongs to `todo`, so `.model` is `todo.model`.
    3. It has nothing to do with the terminal's folder, the standard library or hidden files.
- q: "Which of these are signs of a good module boundary? Select all that apply."
  type: multi
  options: ["Everything in the module is about one job (high cohesion).", "Other modules use only a few of its functions and none of its internal details (low coupling).", "It imports the module that imports it.", "Its interface is much simpler than the work it does (a deep module)."]
  answer: [A, B, D]
  solution: |
    1. A: high cohesion means the module's contents belong together. Good.
    2. B: low coupling means changes inside it don't ripple outwards. Good.
    3. C describes a circular import, a sign that the boundaries are in the wrong place. Bad.
    4. D is Ousterhout's deep module: a simple interface hiding a lot of work. Good.
:::

## Exercises

The exercises describe a whole project as a dictionary `FILES` that maps each file's path to
its source code, exactly like the `make_project` examples above. The tests write your files
to a temporary folder and import them for real.

:::exercise [easy] A module that is also a script
Fill in `FILES` with one module, `greet.py`, containing a function `hello(name)` that
returns `"Hello, NAME!"` (for example `hello("Ada")` returns `"Hello, Ada!"`). When the
file is **run as a program** it must print `Hello, world!`; when it is **imported** it must
print nothing.

```python starter
FILES = {
"greet.py": '''
def hello(name):
    pass
''',
}
```

```python tests
import sys, tempfile, importlib, runpy, io, contextlib
from pathlib import Path
_root = Path(tempfile.mkdtemp())
for _n, _s in FILES.items():
    (_root / _n).write_text(_s)
sys.modules.pop("greet", None)
sys.path.insert(0, str(_root))
importlib.invalidate_caches()
_out = io.StringIO()
with contextlib.redirect_stdout(_out):
    greet = importlib.import_module("greet")
assert _out.getvalue() == "", "importing greet should print nothing; guard the demo"
assert greet.hello("Ada") == "Hello, Ada!", "hello should return, not print"
_out = io.StringIO()
with contextlib.redirect_stdout(_out):
    runpy.run_path(str(_root / "greet.py"), run_name="__main__")
assert _out.getvalue().strip() == "Hello, world!", "running greet.py should print Hello, world!"
```

:::solution
```python
FILES = {
"greet.py": '''
def hello(name):
    return f"Hello, {name}!"

if __name__ == "__main__":
    print(hello("world"))
''',
}
```
`hello` returns its greeting so that other code can use it. The `print` sits under the
`__name__` guard, so it runs only when the file is the program being run.
:::
:::

:::exercise [easy] What does a module offer?
Write `public_names(module)`, which returns a sorted list of the names in a module's
namespace that do **not** start with an underscore. (This is roughly what
`from module import *` imports when the module has no `__all__`.)

```python starter
def public_names(module):
    # your code here
    pass
```

```python tests
import types
_m = types.ModuleType("demo")
exec("import math\nPI = 3.14\ndef area(r): return PI * r * r\ndef _helper(): pass\n_cache = {}\n", _m.__dict__)
assert public_names(_m) == ["PI", "area", "math"], f"got {public_names(_m)}"
import json
assert "dumps" in public_names(json) and "loads" in public_names(json)
assert all(not n.startswith("_") for n in public_names(json))
assert public_names(json) == sorted(public_names(json)), "return the names sorted"
```

:::hint
`dir(module)` lists every name in a module's namespace.
:::

:::solution
```python
def public_names(module):
    return sorted(name for name in dir(module) if not name.startswith("_"))
```
`dir` returns every attribute name, including private ones like `_helper` and special ones
like `__name__` and `__doc__`; the condition drops everything starting with `_`. Notice that
`math` is "public" in the demo module simply because it was imported there, one reason why
`import *` is discouraged: it drags in more names than you expect.
:::
:::

:::exercise [medium] A package with a tidy front door
Fill in `FILES` to make a package `shapes` with:

* `shapes/circle.py` with `area(r)` returning $\pi r^2$ (use `math.pi`);
* `shapes/square.py` with `area(side)` returning `side * side`;
* `shapes/__init__.py` that uses **relative imports** so that users can write
  `shapes.circle_area(1)` and `shapes.square_area(3)` without knowing about the submodules.

```python starter
FILES = {
"shapes/__init__.py": '''
''',
"shapes/circle.py": '''
''',
"shapes/square.py": '''
''',
}
```

```python tests
import sys, tempfile, importlib, math
from pathlib import Path
_root = Path(tempfile.mkdtemp())
for _n, _s in FILES.items():
    (_root / _n).parent.mkdir(parents=True, exist_ok=True)
    (_root / _n).write_text(_s)
for _m in list(sys.modules):
    if _m.split(".")[0] == "shapes":
        del sys.modules[_m]
sys.path.insert(0, str(_root))
importlib.invalidate_caches()
shapes = importlib.import_module("shapes")
assert abs(shapes.circle_area(1) - math.pi) < 1e-12
assert shapes.square_area(3) == 9
assert abs(shapes.circle.area(2) - 4 * math.pi) < 1e-12, "shapes.circle.area should exist"
assert shapes.square.area(5) == 25
assert "from ." in FILES["shapes/__init__.py"], "use relative imports in __init__.py"
```

:::hint
In `__init__.py`, `from .circle import area as circle_area` imports `circle.area` under a
new name. Importing a submodule this way also makes `shapes.circle` available.
:::

:::solution
```python
FILES = {
"shapes/__init__.py": '''
"""Areas of shapes."""
from .circle import area as circle_area
from .square import area as square_area
''',
"shapes/circle.py": '''
import math

def area(r):
    return math.pi * r * r
''',
"shapes/square.py": '''
def area(side):
    return side * side
''',
}
```
Both submodules call their function `area`, which is fine because each lives in its own
namespace. `__init__.py` re-exports them under distinct names, giving users one simple
front door (`shapes.circle_area`) while the internals stay organised. Renaming with `as`
avoids the clash that two plain `from ... import area` lines would cause.
:::
:::

:::exercise [medium] Break the cycle
These two modules import each other and crash on import. Change `FILES` (you may add a
module) so that `import orders` and `import customers` both work, and so that
`orders.receipt("ana")` returns `"ana: 2 orders, 10% off"` and `customers.discount("ben")`
returns `0`. Keep `receipt` in `orders` and `discount` in `customers`.

```python starter
FILES = {
"orders.py": '''
from customers import discount

ORDERS = [("ana", 30), ("ben", 50), ("ana", 20)]

def count(name):
    return sum(1 for who, _ in ORDERS if who == name)

def receipt(name):
    return f"{name}: {count(name)} orders, {discount(name)}% off"
''',
"customers.py": '''
from orders import count

def discount(name):
    return 10 if count(name) >= 2 else 0
''',
}
```

```python tests
import sys, tempfile, importlib
from pathlib import Path
_root = Path(tempfile.mkdtemp())
for _n, _s in FILES.items():
    (_root / _n).write_text(_s)
for _n in FILES:
    sys.modules.pop(_n[:-3], None)
sys.path.insert(0, str(_root))
importlib.invalidate_caches()
orders = importlib.import_module("orders")
customers = importlib.import_module("customers")
assert orders.receipt("ana") == "ana: 2 orders, 10% off", orders.receipt("ana")
assert orders.receipt("ben") == "ben: 1 orders, 0% off"
assert customers.discount("ben") == 0
assert customers.discount("ana") == 10
assert hasattr(orders, "receipt") and hasattr(customers, "discount")
```

:::hint
What do both modules really need? The list of orders and the counting. Give those a module
of their own that imports nothing, then have the other two import it.
:::

:::solution
```python
FILES = {
"order_data.py": '''
ORDERS = [("ana", 30), ("ben", 50), ("ana", 20)]

def count(name):
    return sum(1 for who, _ in ORDERS if who == name)
''',
"customers.py": '''
from order_data import count

def discount(name):
    return 10 if count(name) >= 2 else 0
''',
"orders.py": '''
from order_data import count
from customers import discount

def receipt(name):
    return f"{name}: {count(name)} orders, {discount(name)}% off"
''',
}
```
The arrows are now `customers -> order_data` and `orders -> order_data, customers`: all
pointing one way, so there is no cycle. The data and the counting were the shared
dependency, so they get a home at the bottom of the stack.
:::
:::

:::exercise [hard] A package you can run
Build a package `textstats` that counts words, with:

* `textstats/words.py`: `words(text)` returns the list of words in `text`, lower-cased,
  splitting on whitespace and stripping these characters from both ends of each word:
  `.,;:!?"'()`. Empty results are dropped.
* `textstats/counting.py`: `top_words(text, n)` returns the `n` most common words as a list
  of `(word, count)` tuples, most common first, ties in alphabetical order. It must use
  `words` through a relative import.
* `textstats/__init__.py`: makes `textstats.words` and `textstats.top_words` the two
  functions.
* `textstats/__main__.py`: when the package is run (`python -m textstats`), prints the top
  3 words of the text `"The cat and the hat. And THE bat!"`, one per line as `word count`.

```python starter
FILES = {
"textstats/__init__.py": '''
''',
"textstats/words.py": '''
''',
"textstats/counting.py": '''
''',
"textstats/__main__.py": '''
''',
}
```

```python tests
import sys, tempfile, importlib, runpy, io, contextlib
from pathlib import Path
_root = Path(tempfile.mkdtemp())
for _n, _s in FILES.items():
    (_root / _n).parent.mkdir(parents=True, exist_ok=True)
    (_root / _n).write_text(_s)
for _m in list(sys.modules):
    if _m.split(".")[0] == "textstats":
        del sys.modules[_m]
sys.path.insert(0, str(_root))
importlib.invalidate_caches()
ts = importlib.import_module("textstats")
assert ts.words("Hello, world! (Hello)") == ["hello", "world", "hello"], ts.words("Hello, world! (Hello)")
assert ts.words(" -- ") == ["--"]
assert ts.words("... !!") == [], "words made only of stripped characters are dropped"
assert ts.top_words("b a b c a b", 2) == [("b", 3), ("a", 2)]
assert ts.top_words("z y x", 3) == [("x", 1), ("y", 1), ("z", 1)], "ties go alphabetically"
assert "from ." in FILES["textstats/counting.py"], "counting should use a relative import"
_out = io.StringIO()
with contextlib.redirect_stdout(_out):
    runpy.run_module("textstats", run_name="__main__")
assert _out.getvalue().split("\n")[:3] == ["the 3", "and 2", "bat 1"], _out.getvalue()
```

:::hint
For sorting with ties, sort by a key that puts the count first (negated, so bigger comes
first) and the word second: `sorted(counts.items(), key=lambda wc: (-wc[1], wc[0]))`. In
`__main__.py`, use `from .counting import top_words`.
:::

:::solution
```python
FILES = {
"textstats/__init__.py": '''
"""Simple word statistics."""
from .words import words
from .counting import top_words
''',
"textstats/words.py": '''
PUNCTUATION = ".,;:!?\\"'()"

def words(text):
    """Return the lower-case words of text, without surrounding punctuation."""
    result = []
    for raw in text.split():
        word = raw.strip(PUNCTUATION).lower()
        if word:
            result.append(word)
    return result
''',
"textstats/counting.py": '''
from .words import words

def top_words(text, n):
    """Return the n most common (word, count) pairs, ties alphabetically."""
    counts = {}
    for w in words(text):
        counts[w] = counts.get(w, 0) + 1
    ranked = sorted(counts.items(), key=lambda wc: (-wc[1], wc[0]))
    return ranked[:n]
''',
"textstats/__main__.py": '''
from .counting import top_words

for word, count in top_words("The cat and the hat. And THE bat!", 3):
    print(word, count)
''',
}
```
Each module has one job: `words` knows about punctuation, `counting` knows about ranking,
`__main__` knows about printing. The sample text has `the` three times, `and` twice, and
`bat`, `cat` and `hat` once each; the alphabetical tie-break picks `bat`. (In the solution,
`\\"` inside the outer string becomes `\"` in the written file, an escaped quote.)
:::
:::

:::exercise [hard] Find an import cycle
Write `find_cycle(files)`. `files` maps module names (without `.py`) to their source code.
Find which of these modules import which others (count both `import x` and
`from x import y`, at any position in the file; ignore imports of modules not in `files`).
If there is a cycle, return it as a list of module names that starts and ends with the same
module, such as `["a", "b", "a"]`; otherwise return `None`. Any one cycle will do.

```python starter
import ast

def find_cycle(files):
    # your code here
    pass
```

```python tests
def _is_cycle(c, files):
    if c is None or len(c) < 2 or c[0] != c[-1]:
        return False
    for x, y in zip(c, c[1:]):
        src = files[x]
        if not (f"import {y}" in src or f"from {y} import" in src):
            return False
    return True

f1 = {"a": "import b\n", "b": "from c import f\n", "c": "def f(): pass\n"}
assert find_cycle(f1) is None, "a -> b -> c has no cycle"
f2 = {"a": "import b\n", "b": "import a\n"}
assert _is_cycle(find_cycle(f2), f2), find_cycle(f2)
f3 = {"main": "import ui\n", "ui": "import model\nimport json\n", "model": "import storage\n",
      "storage": "from model import Task\n"}
c3 = find_cycle(f3)
assert _is_cycle(c3, f3) and set(c3) == {"model", "storage"}, c3
f4 = {"x": "import math\nimport os\n", "y": "import x\n"}
assert find_cycle(f4) is None, "imports of outside modules do not count"
f5 = {"p": "def g():\n    import q\n", "q": "import r\n", "r": "from p import g\n"}
assert _is_cycle(find_cycle(f5), f5), "imports inside functions count too"
f6 = {"solo": "import solo\n"}
assert find_cycle(f6) == ["solo", "solo"]
```

:::hint
Build a graph first: `ast.parse(source)` gives a tree, and `ast.walk(tree)` visits every
node. An `ast.Import` node has `.names`, each with a `.name`; an `ast.ImportFrom` node has
`.module`. Then do a depth-first search that keeps the current **path**: if you reach a
module that is already on the path, the cycle is the part of the path from that module
onwards, plus the module again.
:::

:::solution
```python
import ast

def find_cycle(files):
    graph = {}
    for name, source in files.items():
        deps = []
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                deps += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                deps.append(node.module)
        graph[name] = [d for d in deps if d in files]

    finished = set()            # modules fully explored: no cycle through them

    def visit(node, path):
        if node in path:
            start = path.index(node)
            return path[start:] + [node]
        if node in finished:
            return None
        for dep in graph[node]:
            cycle = visit(dep, path + [node])
            if cycle:
                return cycle
        finished.add(node)
        return None

    for start in files:
        cycle = visit(start, [])
        if cycle:
            return cycle
    return None
```
First we turn source code into a **dependency graph** with the `ast` module, which parses
Python into a tree, so an `import` inside a function or a string containing the word
"import" is handled correctly. Then a depth-first search walks the graph carrying the path
so far. Meeting a module already on the path means we have gone round in a circle; the
`finished` set stops us re-exploring modules already known to be cycle-free. Tools such as
`pydeps` and `import-linter` do this for real projects, and the networkx function
`find_cycle` does the graph part.
:::
:::

:::summary
- A **module** is a `.py` file; `import` runs it **once**, caches it in `sys.modules`, and gives you a **module object** whose attributes are the file's names (its **namespace**).
- `import m`, `import m as x`, `from m import name` differ only in which names they create in your file; prefer the explicit forms over `import *`.
- Python searches `sys.path` in order and the first match wins, so a file named like a standard module **shadows** it. Check `module.__file__`.
- `__name__` is `"__main__"` when a file is run as a program; put demos and `main()` under `if __name__ == "__main__":`.
- A **package** is a folder with `__init__.py`; inside it, use **relative imports** (`from .model import Task`); `__main__.py` makes `python -m package` work.
- Split by job: aim for **high cohesion**, **low coupling**, **deep modules** and dependencies that point one way. A **circular import** means a boundary is in the wrong place.
:::
