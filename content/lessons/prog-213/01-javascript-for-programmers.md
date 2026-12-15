---
title: "JavaScript for programmers"
minutes: 75
objectives:
  - "Translate Python ideas you already know (variables, functions, lists, dictionaries, classes, exceptions) into modern JavaScript"
  - "Predict JavaScript's behaviour with types: `===` versus `==`, `null` versus `undefined`, truthiness and the single number type"
  - "Write functions as values: arrow functions, closures, and the array methods `map`, `filter` and `reduce`"
  - "Use objects, arrays, destructuring, spread and JSON to shape data"
  - "Spot the classic JavaScript traps before they bite"
---

Open any web page, press a button, and some code runs inside your browser to decide what
happens next. That code is almost certainly **JavaScript**: it is the only programming
language that every browser runs natively, on every phone, tablet and laptop in the world.
You already know how to program in Python, so you do not need to learn programming again.
You need to learn a new *accent*: which ideas carry straight over, which look different but
mean the same, and which few behave in surprising ways. Here is one function in both
languages. By the end of this lesson every character of the JavaScript version will make
sense to you, and you will know the three lines of JavaScript that most often fool Python
programmers.

```python
def average(numbers):
    if not numbers:
        return None
    return sum(numbers) / len(numbers)
```

```javascript run
function average(numbers) {
  if (numbers.length === 0) {
    return null;
  }
  return numbers.reduce((total, x) => total + x, 0) / numbers.length;
}

console.log(average([4, 8, 15, 16, 23, 42]));
console.log(average([]));
```

:::note How the JavaScript on this page runs
Boxes marked **JavaScript** run in your browser's own JavaScript engine when you press
**Run**: nothing to download. `console.log(...)` is JavaScript's `print`; in these boxes,
objects and arrays are shown in a compact form such as `[1,2,3]`. The boxes have no web page
attached to them, so code that touches the page itself appears in plain grey boxes and you
will try it in your own files from lesson 2 on. Outside the browser, the same language runs
in **Node.js**, a program you can install to run JavaScript files from a terminal with
`node file.js`.
:::

## The same ideas, a different spelling

JavaScript was designed in 1995 to make web pages interactive, and it has grown enormously
since. The language is standardised under the name **ECMAScript**, with a new edition every
year; "modern JavaScript" means the language since the 2015 edition (ES2015, often called
ES6), which added most of what you will use here. Much of the syntax comes from the C family
of languages: **curly braces** `{ }` mark blocks instead of indentation, conditions sit in
round brackets, and statements usually end with a **semicolon**.

| Idea | Python | JavaScript |
|---|---|---|
| Print | `print("hi", x)` | `console.log("hi", x)` |
| New variable | `x = 5` | `let x = 5;` or `const x = 5;` |
| Comment | `# note` | `// note` or `/* note */` |
| Block | indentation after `:` | `{ ... }` |
| If | `if x > 0:` ... `elif` ... `else:` | `if (x > 0) { } else if (...) { } else { }` |
| While | `while x > 0:` | `while (x > 0) { }` |
| Loop over items | `for item in items:` | `for (const item of items) { }` |
| Counting loop | `for i in range(5):` | `for (let i = 0; i < 5; i++) { }` |
| Logic | `and`, `or`, `not` | `&&`, `\|\|`, `!` |
| Equality | `==` | `===` (see below) |
| No value | `None` | `null` and `undefined` |
| True / false | `True`, `False` | `true`, `false` |
| f-string | `f"Hi {name}"` | `` `Hi ${name}` `` |
| Length | `len(xs)` | `xs.length` |

Variables are declared with **`let`** (a variable you will reassign) or **`const`** (a
variable you will not reassign). Prefer `const` and reach for `let` only when you need it:
a reader then knows at a glance which names change. You will also meet **`var`**, the old way
from before 2015. It has confusing scoping rules (it ignores block boundaries), so do not use
it in new code.

Strings can use `"double"` or `'single'` quotes, just as in Python. The third kind,
`` `backticks` ``, makes a **template literal**: the JavaScript f-string, where `${...}`
holds any expression.

```javascript run
const name = "Ada";
let count = 3;
count = count + 1;         // fine: count was declared with let
console.log(`Hello, ${name}! You have ${count} new messages.`);
console.log(`Two plus two is ${2 + 2}.`);

for (let i = 0; i < 3; i++) {   // start; keep going while; after each pass
  console.log("pass", i);
}

const fruits = ["apple", "banana", "cherry"];
for (const fruit of fruits) {
  console.log(fruit.toUpperCase());
}
```

The counting loop has three parts inside its brackets: where to start (`let i = 0`), the
condition to keep going (`i < 3`), and what to do after each pass (`i++`, short for
`i = i + 1`). `for...of` is the direct equivalent of Python's `for item in items`.

:::tip Semicolons
JavaScript inserts missing semicolons automatically in most places, a rule called
**automatic semicolon insertion**. Many teams write them anyway, and so does this course,
because the few places where the automatic rule guesses wrong are hard to debug. Pick one
style and let a formatter such as Prettier keep it consistent.
:::

## Values and types: where JavaScript surprises you

JavaScript has a handful of **primitive** types, plus objects (which include arrays and
functions). The operator `typeof` tells you which one a value is:

| Type | Examples | Python cousin |
|---|---|---|
| number | `42`, `3.14`, `-0.5`, `NaN`, `Infinity` | `int` and `float` together |
| bigint | `12345678901234567890n` | Python's unlimited `int` |
| string | `"hi"`, `'hi'`, `` `hi` `` | `str` |
| boolean | `true`, `false` | `bool` |
| undefined | `undefined` | (no direct cousin) |
| null | `null` | `None` |
| object | `{a: 1}`, `[1, 2]`, functions, dates | `dict`, `list`, instances |

Three differences matter most.

**One number type.** Every ordinary number is a 64-bit floating-point value (the same
IEEE 754 doubles as Python's `float`). There is no separate integer type, so `7 / 2` is
`3.5`, and integers are exact only up to $2^{53} - 1 = 9{,}007{,}199{,}254{,}740{,}991$
(`Number.MAX_SAFE_INTEGER`). Beyond that, use **BigInt**, written with an `n` suffix.
The special value **`NaN`** ("not a number") is what you get from nonsense arithmetic such as
`0 / 0` or `Number("hello")`, and it is not even equal to itself.

**Two kinds of nothing.** **`undefined`** means "no value was ever given": a variable declared
without a value, a missing function argument, a property that does not exist. **`null`**
means "deliberately empty", and you set it yourself. Python has only `None`.

**Two kinds of equality.** `===` (**strict equality**) is true only when both values have the
same type and the same value. `==` (**loose equality**) first converts the values to a common
type using complicated rules, a process called **type coercion**. Always use `===` and `!==`.

```javascript run
console.log(typeof 42, typeof "42", typeof true, typeof undefined, typeof null);
console.log(7 / 2, Math.floor(7 / 2), 7 % 2, 2 ** 10);
console.log(0.1 + 0.2 === 0.3, 0.1 + 0.2);
console.log(Number.MAX_SAFE_INTEGER + 2);           // not exact any more!
console.log(String(9007199254740993n + 2n));        // BigInt stays exact
console.log(String(0 / 0), Number.isNaN(0 / 0), (0 / 0) === (0 / 0));

console.log("5" == 5, "5" === 5);       // loose versus strict
console.log("" == 0, null == undefined, null === undefined);
console.log("5" - 2, "5" + 2);          // - converts to number, + joins strings
```

The last line deserves a second look. `-` only works on numbers, so JavaScript converts `"5"`
to `5` and gives `3`. `+` also joins strings, and if either side is a string it wins, giving
`"52"`. Python would have raised a `TypeError` for both; JavaScript quietly guesses. To convert
on purpose, use `Number("5")`, `parseInt("42px", 10)` (reads digits until it hits a
non-digit) or `String(5)`.

`typeof null` printing `"object"` is a famous mistake from the first version of the language
that could never be fixed without breaking old web pages. Test for null with `x === null`.

### Truthiness

Like Python, JavaScript lets any value stand in a condition. The **falsy** values are
`false`, `0`, `-0`, `0n`, `""`, `null`, `undefined` and `NaN`. *Everything* else is truthy,
and this is where Python habits mislead you: **an empty array `[]` and an empty object `{}`
are truthy**, unlike Python's empty list and dict. Check `items.length === 0` instead.

Two operators build on truthiness. `a || b` gives `a` if it is truthy, otherwise `b`, which is
handy for defaults but treats `0` and `""` as missing. The newer **nullish coalescing**
operator `a ?? b` gives `b` only when `a` is `null` or `undefined`. **Optional chaining**
`a?.b` gives `undefined` instead of crashing when `a` is `null` or `undefined`.

```javascript run
const settings = { volume: 0, theme: null };
console.log(settings.volume || 50);   // 50: oops, 0 counted as "missing"
console.log(settings.volume ?? 50);   // 0: only null/undefined count as missing
console.log(settings.theme ?? "light");
console.log(String(settings.user?.name));   // no crash, just undefined
console.log(Boolean([]), Boolean({}), Boolean(""), Boolean("0"));
```

## Functions are values

JavaScript has several ways to write a function. The **function declaration** looks like
Python's `def`. The **arrow function** is a compact expression that is used everywhere,
especially for small functions passed to other functions:

```javascript run
function square(x) {            // declaration
  return x * x;
}
const cube = (x) => x * x * x;  // arrow function with an expression body
const hypot = (a, b) => {       // arrow function with a block body needs return
  return Math.sqrt(a * a + b * b);
};
const greet = (name = "friend") => `Hello, ${name}`;   // default parameter
const total = (...nums) => nums.reduce((s, n) => s + n, 0);  // rest parameter, like *args

console.log(square(5), cube(3), hypot(3, 4));
console.log(greet(), greet("Grace"));
console.log(total(1, 2, 3, 4));
console.log(square(5, "extra ignored"), String(square()));
```

The last line shows something Python would never allow: calling a function with the wrong
number of arguments is not an error. Extra arguments are ignored, and missing ones are
`undefined` (so `square()` computes `undefined * undefined`, which is `NaN`). Keep your
guard up.

Because functions are values, you can pass them to other functions. A function that takes or
returns a function is called a **higher-order function**. Arrays come with the three you will
use constantly, which replace most of Python's list comprehensions:

| JavaScript | Python equivalent | Result |
|---|---|---|
| `xs.map(f)` | `[f(x) for x in xs]` | a new array of transformed items |
| `xs.filter(p)` | `[x for x in xs if p(x)]` | a new array of the items that pass |
| `xs.reduce(f, start)` | a loop with an accumulator | one combined value |

```javascript run
const prices = [12.5, 3, 40, 7.25];
const withTax = prices.map((p) => p * 1.15);
const cheap = prices.filter((p) => p < 10);
const sum = prices.reduce((acc, p) => acc + p, 0);
console.log(withTax.map((p) => p.toFixed(2)));
console.log(cheap, sum);
console.log(prices.some((p) => p > 30), prices.every((p) => p > 0));
console.log(prices.find((p) => p > 10), prices.findIndex((p) => p > 10));
```

### Closures

A function remembers the variables that were in scope where it was created, even after that
outer function has returned. The function plus its remembered variables is called a
**closure**. Python has closures too (you met `nonlocal` in prog-111), but in JavaScript they
are everywhere, because event handlers and callbacks (lessons 3 and 4) rely on them.

```javascript run
function makeCounter() {
  let count = 0;                 // private: only the returned functions can see it
  return {
    increment: () => ++count,
    current: () => count,
  };
}
const a = makeCounter();
const b = makeCounter();
a.increment(); a.increment(); b.increment();
console.log(a.current(), b.current());   // each counter has its own count
```

:::example Porting a word counter from Python
**Problem.** You have this Python function from prog-112 and need the same behaviour in a web
page: count how often each word appears in a text, ignoring case and punctuation, and return
the `n` most common as `[word, count]` pairs, most common first (ties broken alphabetically).

```python
def top_words(text, n):
    counts = {}
    for word in re.findall(r"[a-z']+", text.lower()):
        counts[word] = counts.get(word, 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
```

**Plan.** Translate piece by piece: `re.findall` becomes the string method `match` with a
global (`g`) regular expression; the dictionary becomes a `Map` (JavaScript's general-purpose
dictionary, with `get`, `set` and `has`); `sorted` with a key becomes `sort` with a
**comparator**, a function that returns a negative number if `a` comes first, positive if `b`
does, and zero for a tie; slicing becomes `slice`.

**Solution.**

1. `text.toLowerCase().match(/[a-z']+/g)` returns an array of words, or `null` if there are
   none, so we write `?? []` to fall back to an empty array.
2. `counts.get(word) ?? 0` plays the part of Python's `counts.get(word, 0)`.
3. `[...counts.entries()]` turns the map into an array of `[word, count]` pairs (the `...`
   is **spread**, explained in the next section).
4. The comparator sorts by count descending (`b[1] - a[1]`), then by word with
   `localeCompare`, which compares strings alphabetically.

```javascript run
function topWords(text, n) {
  const counts = new Map();
  for (const word of text.toLowerCase().match(/[a-z']+/g) ?? []) {
    counts.set(word, (counts.get(word) ?? 0) + 1);
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, n);
}

const text = "The cat sat on the mat. The mat was flat; the cat was not!";
console.log(topWords(text, 3));
console.log(topWords("", 3));
```

**Check.** "the" appears 4 times, then "cat", "mat" and "was" twice each; alphabetically
"cat" comes before "mat", so the top three are `[["the",4],["cat",2],["mat",2]]`, as printed.
An empty text gives `[]` instead of crashing, thanks to `?? []`. In the comparator,
`b[1] - a[1] || ...` uses `||` on purpose: when the counts are equal the difference is `0`,
which is falsy, so the alphabetical comparison decides.
:::

## Objects, arrays and JSON

A JavaScript **object** is a collection of named **properties**, written with braces. It
plays the role of both Python's dictionary and a simple record:

```javascript run
const cafe = { name: "Sunrise Cafe", city: "Leeds", seats: 40 };
console.log(cafe.name, cafe["city"]);         // dot or bracket access
cafe.seats += 8;                              // const stops reassignment, not changes
cafe.open = true;                             // add a property
console.log(Object.keys(cafe));
for (const [key, value] of Object.entries(cafe)) {
  console.log(`${key}: ${value}`);
}
console.log("name" in cafe, String(cafe.owner));   // missing property: undefined, not an error
```

Note the comment on the third line. **`const` freezes the variable, not the value**: you cannot
make `cafe` point at a different object, but you can change the object's contents. This is
exactly Python's reference behaviour from prog-112's lesson on aliasing: objects and arrays
are passed and assigned by reference, so two names can share one object.

**Destructuring** unpacks arrays and objects into variables, like Python's tuple unpacking
but also by property name. **Spread** (`...`) copies the items of an array or the properties
of an object into a new one, like Python's `[*a, *b]` and `{**d, "k": v}`:

```javascript run
const point = { x: 3, y: 4 };
const { x, y } = point;                         // unpack by name
const [first, second, ...rest] = [10, 20, 30, 40];
console.log(x, y, first, second, rest);

const moved = { ...point, x: 10 };              // copy, then override x
const all = [...rest, 50, 60];                  // shallow copy plus extras
console.log(point, moved, all);

function describe({ name, age = "unknown" }) {  // destructure a parameter
  return `${name} (age ${age})`;
}
console.log(describe({ name: "Alan" }), describe({ name: "Ada", age: 36 }));
```

To swap two variables, write `[a, b] = [b, a];`, just like Python's `a, b = b, a`.

**JSON** (JavaScript Object Notation) is the text format you met in prog-113, and it is named
after JavaScript's object syntax. `JSON.stringify(value)` turns data into JSON text;
`JSON.parse(text)` turns text back into data. You will use these all the time when talking
to servers (lesson 5) and saving data in the browser (lesson 6).

```javascript run
const order = { id: 17, items: ["tea", "cake"], paid: false };
const text = JSON.stringify(order);
console.log(text, typeof text);
const back = JSON.parse(text);
console.log(back.items[1], back === order);     // equal content, different object
console.log(JSON.stringify(order, null, 2));    // pretty-printed with 2-space indents
```

### Arrays in more depth

Arrays work like Python lists: zero-based, growable, mixed types allowed. The method names
differ:

| Python | JavaScript | Note |
|---|---|---|
| `xs.append(v)` | `xs.push(v)` | changes `xs` |
| `xs.pop()` | `xs.pop()` | changes `xs` |
| `xs[1:3]` | `xs.slice(1, 3)` | new array |
| `xs[-1]` | `xs.at(-1)` | `xs[-1]` is `undefined` in JavaScript! |
| `v in xs` | `xs.includes(v)` | |
| `", ".join(xs)` | `xs.join(", ")` | the method is on the array |
| `sorted(xs)` | `[...xs].sort(cmp)` or `xs.toSorted(cmp)` | `sort` changes `xs` |
| `xs.reverse()` | `xs.reverse()` | changes `xs` |

The default `sort()` converts every item to a string and sorts alphabetically, so
`[10, 9, 1].sort()` gives `[1, 10, 9]`. To sort numbers, always pass a comparator:
`xs.sort((a, b) => a - b)`.

## Classes and errors

JavaScript's `class` syntax will feel familiar from prog-114. The differences: the
initialiser is called `constructor`, there is no explicit `self` parameter (inside methods the
current object is called **`this`**), you create objects with **`new`**, and fields whose names
start with `#` are truly private.

```javascript run
class BankAccount {
  #balance = 0;                       // private field: invisible outside the class

  constructor(owner) {
    this.owner = owner;
  }
  deposit(amount) {
    if (!(amount > 0)) throw new RangeError(`deposit must be positive, got ${amount}`);
    this.#balance += amount;
    return this;                      // returning this allows chaining
  }
  get balance() {                     // a getter: read it like a property
    return this.#balance;
  }
}

class SavingsAccount extends BankAccount {
  constructor(owner, rate) {
    super(owner);                     // like super().__init__(owner)
    this.rate = rate;
  }
  addInterest() {
    return this.deposit(this.balance * this.rate);
  }
}

const acct = new SavingsAccount("Lin", 0.05);
acct.deposit(100).deposit(100).addInterest();
console.log(acct.owner, acct.balance, acct instanceof BankAccount);

try {
  acct.deposit(-5);
} catch (err) {
  console.log(`${err.name}: ${err.message}`);
} finally {
  console.log("the finally block always runs");
}
```

Errors work like Python's exceptions with different keywords: `throw` instead of `raise`,
`try { } catch (err) { } finally { }` instead of `try/except/finally`. The built-in error
classes include `Error`, `TypeError`, `RangeError` and `SyntaxError`, and you can subclass
`Error` for your own. There is one important difference: `catch` catches *everything*, and
there is no `except ValueError:` filter, so test the type inside if you need to:
`if (err instanceof RangeError) { ... } else { throw err; }`.

:::aside Why `this` causes trouble
In Python, `obj.method` remembers `obj` (it is a "bound method"). In JavaScript, `this` is
decided by **how a function is called**, not where it was written. `acct.deposit(5)` sets
`this` to `acct`, but `const f = acct.deposit; f(5);` calls it with `this` set to
`undefined`, and the method crashes. This bites when you pass a method as a callback, as
you will in lesson 3. Two fixes: wrap it in an arrow function, `() => acct.deposit(5)`, or
bind it, `acct.deposit.bind(acct)`. Arrow functions do not have a `this` of their own; they
use the `this` of the code around them, which is usually what you want inside a method.
:::

### Modules

A real program is split into files, like Python's modules (prog-115). JavaScript's **ES
modules** use `export` to make names available and `import` to use them. These lines cannot
run in the boxes on this page, which hold a single piece of code each; you will use them in
lesson 6.

```javascript
// file: geometry.js
export const TAU = 2 * Math.PI;
export function circleArea(r) { return (TAU / 2) * r * r; }

// file: main.js
import { circleArea } from "./geometry.js";
console.log(circleArea(2));
```

:::example A grade report with destructuring and reduce
**Problem.** A teacher's app receives this data and must print each student's average (to one
decimal place) and the name of the top student.

```javascript
[{ name: "Amal", marks: [78, 85, 92] }, { name: "Bo", marks: [88, 91] },
 { name: "Chen", marks: [] }]
```

A student with no marks must be reported as "no marks", not as `NaN`.

**Plan.** `map` each student to a `{ name, avg }` record, using `null` for no marks. Then
`filter` out the `null` averages and `reduce` to find the best, the "best so far" pattern from
prog-110 written as a reduction.

**Solution.**

1. Destructure each record in the arrow function's parameter: `({ name, marks }) => ...`.
2. Compute the average with `reduce`, guarding the empty case first.
3. Print with `toFixed(1)`, which formats a number to one decimal place and returns a string.
4. Reduce the graded students, keeping whichever has the higher average.

```javascript run
const students = [
  { name: "Amal", marks: [78, 85, 92] },
  { name: "Bo", marks: [88, 91] },
  { name: "Chen", marks: [] },
];

const averages = students.map(({ name, marks }) => ({
  name,                                   // shorthand for name: name
  avg: marks.length === 0 ? null : marks.reduce((s, m) => s + m, 0) / marks.length,
}));

for (const { name, avg } of averages) {
  console.log(`${name}: ${avg === null ? "no marks" : avg.toFixed(1)}`);
}

const graded = averages.filter((s) => s.avg !== null);
const top = graded.reduce((best, s) => (s.avg > best.avg ? s : best));
console.log(`Top student: ${top.name}`);
```

**Check.** Amal: $(78+85+92)/3 = 85.0$; Bo: $(88+91)/2 = 89.5$; Chen has no marks. The top
student is Bo. Notice the brackets in `({ name, avg: ... })`: an arrow function whose body
starts with `{` would be read as a block, so an object literal must be wrapped in round
brackets. Also, `reduce` without a start value uses the first item as the start, which
throws a `TypeError` on an empty array; here `graded` has items, but a real app should check.
:::

:::warning Common mistakes
1. **Using `==`.** `"" == 0` and `"0" == false` are both `true`. Use `===` and `!==` always.
2. **Expecting empty arrays to be falsy.** `if (items)` is true for `[]`. Write
   `if (items.length > 0)`.
3. **Sorting numbers with plain `sort()`.** It sorts as strings. Pass `(a, b) => a - b`.
4. **Negative indexing.** `xs[-1]` is `undefined`, not the last item. Use `xs.at(-1)` or
   `xs[xs.length - 1]`.
5. **`for...in` on arrays.** `for (const i in xs)` loops over the *keys*, as strings `"0"`,
   `"1"`, ... Use `for...of` for items, or `xs.forEach((item, i) => ...)` for both.
6. **Thinking `const` makes data constant.** It stops reassignment only. To freeze an object,
   `Object.freeze(obj)` (shallow).
7. **Forgetting `return` in a braced arrow function.** `(x) => { x * 2 }` returns
   `undefined`. Either drop the braces, `(x) => x * 2`, or add `return`.
8. **Losing `this`.** Passing `obj.method` as a callback loses `obj`. Pass
   `() => obj.method()` instead.
:::

:::quiz Quick check
- q: "What does `console.log(\"3\" + 4, \"3\" - 4)` print?"
  options: ["`7 -1`", "`34 -1`", "`34 NaN`", "A `TypeError`"]
  answer: B
  solution: |
    1. With `+`, if either side is a string, JavaScript joins strings: `"3" + 4` is `"34"`.
    2. `-` only works on numbers, so `"3"` is converted to `3`, and `3 - 4` is `-1`.
    3. So the output is **34 -1**. Option A assumes `+` adds numbers; C assumes `-` cannot convert; D is what Python would do, but JavaScript coerces instead of raising.
- q: "Which of these conditions are true? Select all that apply."
  type: multi
  options: ["`Boolean([])`", "`Boolean(\"0\")`", "`Boolean(0)`", "`null === undefined`", "`null == undefined`"]
  answer: [A, B, E]
  solution: |
    1. An empty array is an object, and every object is truthy: A is true (unlike Python).
    2. `"0"` is a non-empty string, so it is truthy: B is true.
    3. `0` is one of the falsy values: C is false.
    4. Strict equality needs the same type; `null` and `undefined` are different types: D is false.
    5. Loose equality has a special rule that `null == undefined`: E is true.
- q: "What is `[1, 10, 2, 21].sort()`?"
  options: ["`[1, 2, 10, 21]`", "`[1, 10, 2, 21]`", "`[21, 10, 2, 1]`", "`[1, 10, 2]` with 21 removed"]
  answer: B
  solution: |
    1. With no comparator, `sort` converts items to strings: `"1"`, `"10"`, `"2"`, `"21"`.
    2. Strings compare character by character: `"1" < "10" < "2" < "21"`.
    3. So the result is **`[1, 10, 2, 21]`**, which happens to be the original order. To sort numerically you need `sort((a, b) => a - b)`, which gives option A.
- q: "After `const p = { x: 1 }; const q = p; q.x = 5;`, what is `p.x`?"
  options: ["`1`", "`5`", "An error, because `p` is `const`", "`undefined`"]
  answer: B
  solution: |
    1. `q = p` copies the reference, not the object, so `p` and `q` name the same object (aliasing).
    2. `q.x = 5` changes that shared object.
    3. `const` only forbids reassigning `p` itself, which never happens.
    4. So `p.x` is **5**.
:::

## Exercises

Exercises in JavaScript work like the Python ones: edit the starter, press **Run tests**, and
the tests (which call `assert(condition, message)`) run after your code.

:::exercise [easy] range in JavaScript
JavaScript has no `range`. Write `range(start, stop, step = 1)` that returns an array of the
numbers from `start` up to but not including `stop`, going up by `step` (assume `step` is a
positive number).

```javascript starter
function range(start, stop, step = 1) {
  // your code here
}
```

```javascript tests
{
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  assert(same(range(0, 5), [0, 1, 2, 3, 4]), "range(0, 5) should be [0, 1, 2, 3, 4]");
  assert(same(range(2, 11, 3), [2, 5, 8]), "range(2, 11, 3) should be [2, 5, 8]");
  assert(same(range(5, 5), []), "an empty range should be []");
  assert(same(range(5, 2), []), "start past stop should give []");
}
```

:::solution
```javascript
function range(start, stop, step = 1) {
  const result = [];
  for (let i = start; i < stop; i += step) {
    result.push(i);
  }
  return result;
}
```
The C-style `for` loop is exactly what a range needs: start at `start`, continue while
`i < stop`, add `step` each time. `let` (not `const`) is needed because `i` changes. The tests
compare arrays through `JSON.stringify`, because `===` on two arrays compares references, and
two different arrays are never `===` even with the same items.
:::
:::

:::exercise [easy] Strict truthiness
Write `isBlank(value)` that returns `true` when `value` is `null`, `undefined`, an empty or
whitespace-only string, or an empty array, and `false` for everything else, including `0`
and `false`.

```javascript starter
function isBlank(value) {
  // your code here
}
```

```javascript tests
{
  assert(isBlank(null) === true, "null is blank");
  assert(isBlank(undefined) === true, "undefined is blank");
  assert(isBlank("") === true && isBlank("   ") === true, "empty or spaces-only strings are blank");
  assert(isBlank([]) === true, "an empty array is blank");
  assert(isBlank(0) === false, "0 is a real value, not blank");
  assert(isBlank(false) === false, "false is a real value, not blank");
  assert(isBlank("hi") === false && isBlank([0]) === false, "non-empty values are not blank");
}
```

:::hint
Handle each case explicitly: `value === null || value === undefined` (or `value == null`,
the one accepted use of `==`), `typeof value === "string"`, and `Array.isArray(value)`.
:::

:::solution
```javascript
function isBlank(value) {
  if (value === null || value === undefined) return true;
  if (typeof value === "string") return value.trim() === "";
  if (Array.isArray(value)) return value.length === 0;
  return false;
}
```
We cannot rely on truthiness: `!value` would wrongly call `0` and `false` blank and would call
`[]` and `"   "` not blank. So we test each kind of value precisely. `Array.isArray` is the
reliable array test, because `typeof []` is `"object"`. `trim()` removes leading and
trailing whitespace, like Python's `strip()`.
:::
:::

:::exercise [medium] groupBy
Write `groupBy(items, keyFn)` that returns an object whose keys are the results of
`keyFn(item)` and whose values are arrays of the items with that key, in their original order.

For example, `groupBy(["apple", "avocado", "banana"], (w) => w[0])` gives
`{ a: ["apple", "avocado"], b: ["banana"] }`.

```javascript starter
function groupBy(items, keyFn) {
  // your code here
}
```

```javascript tests
{
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  assert(same(groupBy(["apple", "avocado", "banana"], (w) => w[0]),
              { a: ["apple", "avocado"], b: ["banana"] }), "group words by first letter");
  assert(same(groupBy([1, 2, 3, 4, 5, 6], (n) => (n % 2 === 0 ? "even" : "odd")),
              { odd: [1, 3, 5], even: [2, 4, 6] }), "group numbers by parity");
  assert(same(groupBy([], (x) => x), {}), "an empty list gives an empty object");
  const people = [{ n: "A", age: 30 }, { n: "B", age: 25 }, { n: "C", age: 30 }];
  const g = groupBy(people, (p) => p.age);
  assert(g[30].length === 2 && g[30][1].n === "C", "keeps original order inside a group");
}
```

:::hint
Start with `const groups = {};`. For each item compute the key; if `groups[key]` is
`undefined`, set it to `[]`; then `push` the item. The `??=` operator does the first part in
one go: `groups[key] ??= [];`.
:::

:::solution
```javascript
function groupBy(items, keyFn) {
  const groups = {};
  for (const item of items) {
    const key = keyFn(item);
    groups[key] ??= [];          // create the list the first time we see this key
    groups[key].push(item);
  }
  return groups;
}
```
This is Python's `setdefault` pattern from prog-112. `a ??= b` means "if `a` is null or
undefined, set it to `b`". Note that object keys are always strings, so the numeric age `30`
becomes the key `"30"`; `g[30]` still works because the number is converted when you look it
up. (Modern JavaScript also has a built-in `Object.groupBy` that does this.)
:::
:::

:::exercise [medium] Fix the leaderboard
This function should return the names of the top three scores, highest first. It has three
bugs that a Python programmer would easily write. Find and fix them.

```javascript starter
function podium(scores) {
  // scores looks like [{ name: "Ana", points: 9 }, ...]
  const sorted = scores.sort();
  const names = [];
  for (const i in sorted.slice(0, 3)) {
    names.push(sorted[i].name);
  }
  if (names) {
    return names;
  }
  return null;
}
```

```javascript tests
{
  const s = [{ name: "Ana", points: 9 }, { name: "Ben", points: 100 },
             { name: "Cy", points: 25 }, { name: "Di", points: 40 }];
  const r = podium(s);
  assert(JSON.stringify(r) === JSON.stringify(["Ben", "Di", "Cy"]), "expected Ben, Di, Cy but got " + JSON.stringify(r));
  assert(s[0].name === "Ana", "podium must not reorder the caller's array");
  assert(podium([]) === null, "no scores should give null");
}
```

:::hint
Bug 1: what does plain `sort()` do, and does it change the original array? Bug 2: what does
`for...in` loop over? Bug 3: is an empty array falsy?
:::

:::solution
```javascript
function podium(scores) {
  const sorted = [...scores].sort((a, b) => b.points - a.points);
  const names = [];
  for (const s of sorted.slice(0, 3)) {
    names.push(s.name);
  }
  if (names.length > 0) {
    return names;
  }
  return null;
}
```
1. `scores.sort()` compares the objects as strings (every object becomes
   `"[object Object]"`, so nothing useful happens) and **changes the caller's array**. Copy
   with spread, then sort with a comparator; `b.points - a.points` puts the highest first.
2. `for...in` gives string keys; it happened to work here, but `for...of` over the items is
   the correct tool and avoids indexing entirely.
3. `if (names)` is always true, even for `[]`; test `names.length`.
:::
:::

:::exercise [hard] memoize
Write `memoize(fn)` that returns a new function behaving like `fn` (which takes any number of
arguments that are numbers or strings) but remembers results: calling it again with the same
arguments returns the stored result without calling `fn`. Each memoized function needs its
own private cache. Use a closure.

```javascript starter
function memoize(fn) {
  // your code here
}
```

```javascript tests
{
  let calls = 0;
  const slowAdd = (a, b) => { calls++; return a + b; };
  const fastAdd = memoize(slowAdd);
  assert(fastAdd(2, 3) === 5 && fastAdd(2, 3) === 5, "should still compute 2 + 3 = 5");
  assert(calls === 1, "the second identical call should use the cache, but fn was called " + calls + " times");
  assert(fastAdd(3, 2) === 5 && calls === 2, "different arguments are a different cache entry");
  assert(fastAdd("2", 3) === "23" && calls === 3, "the string '2' and the number 2 must not share an entry");
  let other = 0;
  const twice = memoize((x) => { other++; return 2 * x; });
  twice(4); twice(4);
  assert(other === 1 && calls === 3, "each memoized function has its own cache");
  let fibCalls = 0;
  const fib = memoize((n) => { fibCalls++; return n < 2 ? n : fib(n - 1) + fib(n - 2); });
  assert(fib(50) === 12586269025, "fib(50) should be 12586269025");
  assert(fibCalls === 51, "recursive calls should go through the cache: expected 51 calls, got " + fibCalls);
}
```

:::hint
Keep a `Map` inside `memoize`, and return `(...args) => { ... }`. You need a key that tells
`"2"` from `2`: `JSON.stringify(args)` gives `'["2",3]'` versus `'[2,3]'`.
:::

:::solution
```javascript
function memoize(fn) {
  const cache = new Map();                  // private to this memoized function
  return (...args) => {
    const key = JSON.stringify(args);       // "2" and 2 give different keys
    if (!cache.has(key)) {
      cache.set(key, fn(...args));
    }
    return cache.get(key);
  };
}
```
Each call to `memoize` runs its body afresh, creating a new `Map`; the returned arrow function
closes over that `Map`, so caches are private and separate. Rest parameters (`...args`) collect
any number of arguments, and spread (`fn(...args)`) passes them on. A naive key such as
`args.join(",")` would make `"2"` and `2` collide. The `fib` test works because `fib`
refers to the *memoized* function, so every recursive call is cached and each `n` from 0 to 50
is computed once: 51 calls instead of billions. We test with `cache.has` rather than
`cache.get(key) !== undefined` so that a function that legitimately returns `undefined` is
still cached.
:::
:::

:::exercise [hard] Deep equality
`===` compares objects and arrays by reference. Write `deepEqual(a, b)` that returns `true`
when `a` and `b` have the same structure and values: primitives compared with `===`, arrays
with the same length and deeply equal items in order, plain objects with the same set of keys
and deeply equal values (key order does not matter). An array is never equal to a
non-array object.

```javascript starter
function deepEqual(a, b) {
  // your code here
}
```

```javascript tests
{
  assert(deepEqual(1, 1) && !deepEqual(1, "1"), "primitives compare strictly");
  assert(deepEqual(null, null) && !deepEqual(null, {}), "null is only equal to null");
  assert(deepEqual([1, [2, 3]], [1, [2, 3]]), "nested arrays");
  assert(!deepEqual([1, 2], [1, 2, 3]), "different lengths");
  assert(deepEqual({ a: 1, b: { c: [1] } }, { b: { c: [1] }, a: 1 }), "key order does not matter");
  assert(!deepEqual({ a: 1 }, { a: 1, b: undefined }), "different key sets");
  assert(!deepEqual([], {}), "an array is not a plain object");
  assert(!deepEqual({ 0: "x", length: 1 }, ["x"]), "an array-like object is not an array");
}
```

:::hint
Recursion (prog-111) does the work. Base cases: `a === b` is enough when it is true; if either
value is not an object, or is `null`, the answer is `false`. Then check
`Array.isArray(a) !== Array.isArray(b)`. For objects, compare `Object.keys(a).length` with
`Object.keys(b).length`, then check every key of `a` is in `b` and deeply equal.
:::

:::solution
```javascript
function deepEqual(a, b) {
  if (a === b) return true;
  if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) {
    return false;                               // different primitives, or one is null
  }
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  if (Array.isArray(a)) {
    return a.length === b.length && a.every((item, i) => deepEqual(item, b[i]));
  }
  const keysA = Object.keys(a);
  if (keysA.length !== Object.keys(b).length) return false;
  return keysA.every((k) => Object.hasOwn(b, k) && deepEqual(a[k], b[k]));
}
```
The order of the checks matters. `a === b` handles identical primitives and the same object.
Next, anything that is not a non-null object can only have been equal by `===`, so it is
`false` (note `typeof null === "object"`, hence the explicit `null` test). Arrays and plain
objects must agree on being arrays. Arrays then need equal lengths and pairwise-equal items;
objects need the same number of keys, and each key of `a` must exist in `b`
(`Object.hasOwn`, not `b[k] !== undefined`, because a key can hold `undefined`) with a deeply
equal value. `every` stops at the first failure, like Python's `all` over a generator. This
version does not handle cycles, `Map`, `Set` or `Date`; libraries such as Node's
`assert.deepStrictEqual` do.
:::
:::

:::summary
- JavaScript is the language of the browser; modern JavaScript (ES2015 and later) uses `const`
  and `let`, braces for blocks, template literals `` `${...}` `` and `for...of` loops.
- There is one number type (64-bit floats, exact integers up to $2^{53}-1$), plus BigInt;
  `NaN` is not equal to itself. `undefined` means "never set"; `null` means "deliberately empty".
- Always use `===`. JavaScript coerces types silently: `"5" - 2` is `3` and `"5" + 2` is
  `"52"`. Empty arrays and objects are truthy; use `??` and `?.` for missing values.
- Functions are values: arrow functions, default and rest parameters, closures, and the array
  methods `map`, `filter`, `reduce`, `find`, `some` and `every`.
- Objects are dictionaries and records; destructuring and spread unpack and copy them;
  `JSON.stringify` and `JSON.parse` convert to and from text. `const` does not freeze contents.
- Classes use `constructor`, `this`, `new`, `extends` and `#private` fields; errors use
  `throw`, `try`, `catch` and `finally`. `this` depends on how a function is called.
- Pass a comparator to `sort`, use `at(-1)` for the last item, and never `for...in` over arrays.
:::
