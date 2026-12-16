---
title: "Stacks and queues"
minutes: 70
objectives:
  - "Distinguish an abstract data type from its implementation, and state the stack and queue interfaces"
  - "Implement stacks on dynamic arrays and linked lists, and queues on linked lists and circular buffers"
  - "Solve problems with stacks: bracket matching, postfix evaluation and undo"
  - "Use `collections.deque` and explain why `list.pop(0)` is the wrong queue"
---

Your code editor highlights a missing `)` the instant you type, even in a 10,000-line file.
A printer serves jobs in the order they arrived, and a web server answers requests the same
way. Your browser's Back button returns you to the page you saw most recently. These four
behaviours rest on two tiny data structures with only a handful of operations each: the
**stack** and the **queue**. They are so simple that it is easy to underrate them, yet they
power expression evaluation, recursion, undo systems, task scheduling and graph search. In
this lesson you will implement both in more than one way, see why the obvious Python queue is
a trap, and use them to solve real problems.

## Abstract data types

So far each structure has been one concrete layout in memory. A stack is a different kind of
thing: it is defined by **what you can do with it**, not by how it is stored.

An **abstract data type** (ADT) is a set of operations together with rules for how they
behave. An **implementation** is a concrete structure that provides those operations. One ADT
can have many implementations with different costs, and code that only uses the operations
does not care which one it gets. This separation of **interface** and **implementation** is one
of the central ideas of software design.

A **stack** is a collection where the last item added is the first one removed: **LIFO**, last
in, first out. Think of a stack of plates.

| Operation | Meaning |
|---|---|
| `push(x)` | put `x` on top |
| `pop()` | remove and return the top item (error if empty) |
| `peek()` | return the top item without removing it (error if empty) |
| `is_empty()`, `len(s)` | how many items there are |

A **queue** is a collection where the first item added is the first one removed: **FIFO**,
first in, first out, like a line at a ticket office.

| Operation | Meaning |
|---|---|
| `enqueue(x)` | add `x` at the **back** |
| `dequeue()` | remove and return the item at the **front** (error if empty) |
| `peek()` | return the front item without removing it |
| `is_empty()`, `len(q)` | how many items there are |

```text
 stack (LIFO)                 queue (FIFO)
   push/pop here                 dequeue here          enqueue here
      |  ^                          ^                       |
      v  |                          |                       v
    +-----+                     +-----+-----+-----+-----+
    |  c  |  <- top              |  a  |  b  |  c  |  d  |
    |  b  |                      +-----+-----+-----+-----+
    |  a  |                      front               back
    +-----+
```

Both ADTs deliberately **forbid** things: no indexing, no inserting in the middle. Those
restrictions are what let every operation run in $O(1)$.

## Stacks on arrays and on linked lists

A dynamic array makes an excellent stack if the **top is the end** of the array: `append` is
push and `pop()` is pop, both $O(1)$ amortised (lesson 1). Putting the top at the front would
make every operation $O(n)$.

```python run
class Stack:
    """A stack on a Python list (a dynamic array). The top is the END of the list."""
    def __init__(self):
        self._items = []

    def push(self, x):
        self._items.append(x)            # O(1) amortised

    def pop(self):
        if not self._items:
            raise IndexError("pop from empty stack")
        return self._items.pop()         # O(1) amortised

    def peek(self):
        if not self._items:
            raise IndexError("peek at empty stack")
        return self._items[-1]

    def is_empty(self):
        return not self._items

    def __len__(self):
        return len(self._items)

s = Stack()
for page in ["home", "news", "article"]:
    s.push(page)                          # visiting pages
print("back to:", s.pop(), "->", s.peek())
print(len(s), s.is_empty())
```

A singly linked list is an equally good stack if the **top is the head**: `push_front` and
`pop_front` are both $O(1)$ in the worst case, not just amortised, at the price of one node
per item. In everyday Python you use a plain list as a stack; the class above only gives the
operations names and error messages.

:::example Do the brackets match?
**Problem.** Decide whether every bracket in a string is properly matched and nested:
`"f(a[i], {k: 2})"` is fine, `"(]"` and `"(()"` are not.

**Plan.** Each closing bracket must match the **most recent** unmatched opening bracket. "Most
recent" is exactly what a stack gives: push opening brackets; on a closing bracket, pop and
compare.

**Solution.**

1. Scan the characters left to right; ignore anything that is not a bracket.
2. On `(`, `[` or `{`, push it.
3. On `)`, `]` or `}`: if the stack is empty, there is nothing to match, so fail. Otherwise pop
   and check that the popped bracket is the partner of this one.
4. At the end, the stack must be empty; leftovers are unclosed brackets.

```python run
PAIRS = {")": "(", "]": "[", "}": "{"}

def balanced(text):
    stack = []
    for i, ch in enumerate(text):
        if ch in "([{":
            stack.append((ch, i))               # remember where it opened
        elif ch in PAIRS:
            if not stack:
                return f"unexpected {ch!r} at position {i}"
            opener, j = stack.pop()
            if opener != PAIRS[ch]:
                return f"{opener!r} at {j} closed by {ch!r} at {i}"
    if stack:
        opener, j = stack[-1]
        return f"{opener!r} at position {j} is never closed"
    return "balanced"

for t in ["f(a[i], {k: 2})", "(]", "(()", "())", "print('done')"]:
    print(f"{t:18} {balanced(t)}")
```

**Check.** `"(()"` leaves one `(` on the stack: never closed. `"())"` pops twice and then meets a
`)` with an empty stack. Each character is pushed and popped at most once, so the check is
$O(n)$. Real editors and compilers also skip brackets inside strings and comments; this version
does not, which is one of the exercises' traps.
:::

## Stacks in evaluation and in recursion

People write `3 + 4 * 2` in **infix** notation, with operators between operands, and need
precedence rules and parentheses to say what it means. In **postfix** notation (also called
**reverse Polish notation**, RPN), each operator comes **after** its operands: `3 4 2 * +`.
Postfix needs no parentheses and no precedence rules, and a stack evaluates it in one pass:
push numbers; on an operator, pop two operands, apply it, push the result.

:::example Evaluating postfix
**Problem.** Evaluate `5 1 2 + 4 * + 3 -`.

**Solution.** Trace the stack (top on the right):

| Token | Action | Stack |
|---|---|---|
| `5` | push | `5` |
| `1` | push | `5 1` |
| `2` | push | `5 1 2` |
| `+` | pop 2 and 1, push 3 | `5 3` |
| `4` | push | `5 3 4` |
| `*` | pop 4 and 3, push 12 | `5 12` |
| `+` | pop 12 and 5, push 17 | `17` |
| `3` | push | `17 3` |
| `-` | pop 3 and 17, push 14 | `14` |

The answer is the single item left: 14. In infix this is `5 + (1 + 2) * 4 - 3`.

```python run
import operator
OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}

def eval_postfix(expr):
    stack = []
    for tok in expr.split():
        if tok in OPS:
            if len(stack) < 2:
                raise ValueError(f"not enough operands for {tok!r}")
            right = stack.pop()          # popped FIRST: the right operand
            left = stack.pop()
            stack.append(OPS[tok](left, right))
        else:
            stack.append(float(tok))
    if len(stack) != 1:
        raise ValueError("malformed expression")
    return stack[0]

print(eval_postfix("5 1 2 + 4 * + 3 -"))   # 14.0
print(eval_postfix("10 4 -"))              # 6.0, not -6.0: order matters
```

**Check.** The order of the two pops matters for `-` and `/`: the first item popped is the
**right** operand. Getting this backwards gives `4 - 10 = -6` for the second line. Postfix
evaluation is how many calculators, the Java virtual machine and Python's own bytecode
interpreter work: Python compiles `a + b * c` into instructions that push `a`, `b` and `c` and
then apply the operators to the top of a stack. An exercise asks you to convert infix to postfix
first.
:::

The most important stack of all is one you use constantly without seeing it: the **call
stack**. When a function is called, Python pushes a **frame** holding its local variables and
where to return to; when it returns, the frame is popped. Recursion works because each call
gets its own frame. That also means any recursive algorithm can be made iterative by managing
an explicit stack yourself, which avoids Python's recursion limit (about 1000 frames by
default):

```python run
import sys
print("recursion limit:", sys.getrecursionlimit())

def total_nested(data):
    """Sum all numbers in arbitrarily nested lists, without recursion."""
    total, stack = 0, [data]
    while stack:
        item = stack.pop()
        if isinstance(item, list):
            stack.extend(item)           # 'call' on each element later
        else:
            total += item
    return total

deep = 1
for _ in range(5000):                    # 5000 levels: too deep for plain recursion
    deep = [deep, 1]
print(total_nested([1, [2, 3], [[4], 5]]), total_nested(deep))
```

## Queues: why `list.pop(0)` is a trap

The tempting queue in Python is a list with `append` to enqueue and `pop(0)` to dequeue. It
gives correct answers, but `pop(0)` shifts every remaining item (lesson 1), so a queue of
$n$ items costs $\Theta(n)$ per dequeue and draining it costs $\Theta(n^2)$.

There are two good implementations:

1. **A linked list with head and tail references.** Enqueue at the tail, dequeue at the head:
   both $O(1)$ worst case.
2. **A circular buffer** (or **ring buffer**). Use a fixed array, an index `front` for the first
   item and a count `size`. The back is at `(front + size) % capacity`. When an index runs off
   the end, the modulo wraps it round to the start, so the occupied part can wrap past the end
   of the array. Nothing ever shifts.

```text
capacity 8, front = 6, size = 4:

 index:   0     1     2     3     4     5     6     7
        +-----+-----+-----+-----+-----+-----+-----+-----+
        |  c  |  d  |     |     |     |     |  a  |  b  |
        +-----+-----+-----+-----+-----+-----+-----+-----+
                       ^                       ^
                       back = (6+4) % 8 = 2    front = 6
```

When the buffer is full, double the array as in lesson 1, copying the items **in queue order**
to the start of the new array. Enqueue is then $O(1)$ amortised and dequeue $O(1)$.

```python run
class RingQueue:
    def __init__(self, capacity=4):
        self._a = [None] * capacity
        self._front = 0
        self._size = 0

    def __len__(self):
        return self._size

    def enqueue(self, x):
        if self._size == len(self._a):
            self._grow()
        back = (self._front + self._size) % len(self._a)
        self._a[back] = x
        self._size += 1

    def dequeue(self):
        if self._size == 0:
            raise IndexError("dequeue from empty queue")
        x = self._a[self._front]
        self._a[self._front] = None                  # avoid loitering
        self._front = (self._front + 1) % len(self._a)
        self._size -= 1
        return x

    def peek(self):
        if self._size == 0:
            raise IndexError("peek at empty queue")
        return self._a[self._front]

    def _grow(self):
        old, cap = self._a, len(self._a)
        self._a = [None] * (2 * cap)
        for k in range(self._size):                  # unwrap into queue order
            self._a[k] = old[(self._front + k) % cap]
        self._front = 0

q = RingQueue(4)
for job in "abcd":
    q.enqueue(job)
print(q.dequeue(), q.dequeue())       # a b
for job in "efg":                     # wraps round, then grows
    q.enqueue(job)
print([q.dequeue() for _ in range(len(q))])   # c d e f g
```

Ring buffers are everywhere in systems: keyboard input buffers, audio and network packet
buffers, and logging systems that keep "the last 1,000 messages" all use a fixed-size ring
that overwrites the oldest entry.

## Deques and Python's tools

A **deque** (double-ended queue, pronounced "deck") allows adding and removing at **both**
ends. It can serve as a stack or a queue. Python provides one in `collections.deque`, built as
a doubly linked list of blocks of 64 items, so `append`, `appendleft`, `pop` and `popleft` are
all $O(1)$, with good memory locality. Indexing into the middle of a deque, however, is $O(n)$.

```python run
from collections import deque
import time

def drain_list(n):
    q = list(range(n))
    while q:
        q.pop(0)

def drain_deque(n):
    q = deque(range(n))
    while q:
        q.popleft()

for n in [25_000, 50_000, 100_000]:
    t = time.perf_counter(); drain_list(n); t1 = time.perf_counter() - t
    t = time.perf_counter(); drain_deque(n); t2 = time.perf_counter() - t
    print(f"n = {n:>7,}: list.pop(0) {t1*1000:8.1f} ms   deque.popleft() {t2*1000:6.1f} ms")

recent = deque(maxlen=3)                # a bounded deque is a ring buffer
for event in ["login", "view", "edit", "save", "logout"]:
    recent.append(event)
print(list(recent))                    # only the last three survive
```

The rule for Python is short:

* **Stack:** use a `list` with `append` and `pop()`.
* **Queue or deque:** use `collections.deque` with `append` and `popleft()`.
* **Last $k$ items:** use `deque(maxlen=k)`.
* **Priority queue** (always remove the smallest): use `heapq`, the subject of lesson 5.

(The standard library also has `queue.Queue`, a queue designed for passing work safely
between threads. For single-threaded code, `deque` is simpler and faster.)

:::warning Common mistakes
1. **Popping from an empty stack or queue.** Check `if stack:` first, or catch `IndexError`.
   Many bugs in bracket matchers come from a closing bracket arriving with an empty stack.
2. **Swapping operands.** In postfix evaluation the first item popped is the **right** operand:
   `a b -` means `a - b`.
3. **Using `list.pop(0)` or `list.insert(0, x)` as a queue.** Correct but $\Theta(n)$ per operation.
   Use `deque`.
4. **Putting the stack's top at the front of a list.** `insert(0, x)` and `pop(0)` make every
   operation $O(n)$; the top belongs at the end.
5. **Ring buffer index slips.** The back is `(front + size) % capacity`; forgetting the modulo
   writes past the end, and growing without "unwrapping" the items scrambles their order.
6. **Forgetting what is left at the end.** A bracket check that never inspects the stack after
   the loop accepts `"(("`.
:::

:::quiz Quick check
- q: "Starting from an empty stack, you push 1, 2, 3, pop, push 4, pop, pop. What is popped, in order?"
  options: ["`3, 4, 2`", "`1, 2, 3`", "`3, 2, 4`", "`4, 3, 2`"]
  answer: A
  solution: |
    1. After pushing 1, 2, 3 the stack is `1 2 3` (top on the right). Pop gives **3**.
    2. Push 4: `1 2 4`. Pop gives **4**.
    3. Pop gives **2**, leaving `1`.
    4. So the order is 3, 4, 2: **A**. B is queue (FIFO) order for the first three pushes.
- q: "What is the value of the postfix expression `8 2 3 * -`?"
  options: ["`18`", "`2`", "`-2`", "`30`"]
  answer: B
  solution: |
    1. Push 8, 2, 3. On `*`, pop 3 then 2, push $2 \times 3 = 6$: stack `8 6`.
    2. On `-`, pop 6 (right) then 8 (left), push $8 - 6 = 2$.
    3. The result is **2** (B). C comes from swapping the operands: $6 - 8$.
- q: "Which are good $O(1)$ (possibly amortised) ways to implement a queue? Select all that apply."
  type: multi
  options: ["A Python list with `append` and `pop(0)`", "A singly linked list with head and tail references, enqueue at the tail", "A circular buffer that doubles when full", "`collections.deque` with `append` and `popleft`", "A singly linked list with only a head reference, enqueue at the tail"]
  answer: [B, C, D]
  solution: |
    1. A is correct but `pop(0)` shifts every item: $O(n)$ per dequeue.
    2. B: enqueue at the tail and dequeue at the head are both $O(1)$.
    3. C: indices wrap with modulo, nothing shifts; doubling makes enqueue $O(1)$ amortised.
    4. D: deque's ends are both $O(1)$.
    5. E: without a tail reference, finding the back takes $O(n)$.
- q: "A ring buffer has capacity 8, `front = 5` and `size = 6`. At which index does the next enqueued item go?"
  options: ["11", "3", "6", "0"]
  answer: B
  solution: |
    1. The back index is `(front + size) % capacity = (5 + 6) % 8 = 11 % 8 = 3`.
    2. So the item goes at index **3** (B). A forgets the modulo, which would index past the end of the array.
:::

## Exercises

:::exercise [easy] Reverse with a stack
Write `reverse_words(sentence)` that returns the words of a sentence in reverse order, using a
list **only** as a stack (`append` and `pop()`, no slicing or `reversed`).

```python starter
def reverse_words(sentence):
    pass
```

```python tests
assert reverse_words("the quick brown fox") == "fox brown quick the"
assert reverse_words("hello") == "hello"
assert reverse_words("") == ""
assert reverse_words("  a   b  ") == "b a", "split() without arguments ignores extra spaces"
```

:::solution
```python
def reverse_words(sentence):
    stack = []
    for word in sentence.split():
        stack.append(word)
    out = []
    while stack:
        out.append(stack.pop())
    return " ".join(out)
```
Pushing then popping reverses order: that is LIFO in one sentence. The same idea reverses any
sequence, and it is why depth-first processes (like the call stack) handle the most recent
item first.
:::
:::

:::exercise [easy] A stack that knows its minimum
Write a class `MinStack` with `push(x)`, `pop()`, `peek()` and `min()`, where **all four** run in
$O(1)$. `min()` returns the smallest item currently on the stack. Raise `IndexError` on an empty
stack.

```python starter
class MinStack:
    def __init__(self):
        pass
    def push(self, x):
        pass
    def pop(self):
        pass
    def peek(self):
        pass
    def min(self):
        pass
```

```python tests
s = MinStack()
for x in [5, 3, 7, 3, 1]:
    s.push(x)
assert s.min() == 1 and s.peek() == 1
assert s.pop() == 1 and s.min() == 3
assert s.pop() == 3 and s.min() == 3, "the other 3 is still there"
assert s.pop() == 7 and s.min() == 3
assert s.pop() == 3 and s.min() == 5
assert s.pop() == 5
for method in (s.pop, s.peek, s.min):
    try:
        method()
        assert False, "empty stack should raise IndexError"
    except IndexError:
        pass
```

:::hint
Store pairs: with each item, also store the minimum of everything at or below it. The minimum
of the stack is then just the second half of the top pair.
:::

:::solution
```python
class MinStack:
    def __init__(self):
        self._items = []                  # pairs (value, min so far)

    def push(self, x):
        current_min = x if not self._items else min(x, self._items[-1][1])
        self._items.append((x, current_min))

    def pop(self):
        if not self._items:
            raise IndexError("pop from empty stack")
        return self._items.pop()[0]

    def peek(self):
        if not self._items:
            raise IndexError("peek at empty stack")
        return self._items[-1][0]

    def min(self):
        if not self._items:
            raise IndexError("min of empty stack")
        return self._items[-1][1]
```
A stack only ever changes at the top, so "the minimum of the items below me" never changes while
an item is on the stack. Recording it at push time makes `min` a lookup. This is a general
technique: **augment** each element with a summary of the part of the structure it sits on.
:::
:::

:::exercise [medium] A queue from two stacks
Implement `TwoStackQueue` with `enqueue`, `dequeue` and `__len__`, using two Python lists as
stacks (only `append`, `pop()`, and checking emptiness). Each operation should be $O(1)$
amortised.

```python starter
class TwoStackQueue:
    def __init__(self):
        self._in = []
        self._out = []
    def enqueue(self, x):
        pass
    def dequeue(self):
        pass
    def __len__(self):
        pass
```

```python tests
q = TwoStackQueue()
for x in [1, 2, 3]:
    q.enqueue(x)
assert q.dequeue() == 1
q.enqueue(4)
assert [q.dequeue() for _ in range(3)] == [2, 3, 4], "FIFO order across both stacks"
assert len(q) == 0
try:
    q.dequeue()
    assert False, "empty queue should raise IndexError"
except IndexError:
    pass
from collections import deque
import random
ref, t = deque(), TwoStackQueue()
for _ in range(2000):
    if ref and random.random() < 0.45:
        assert t.dequeue() == ref.popleft()
    else:
        v = random.random(); ref.append(v); t.enqueue(v)
    assert len(t) == len(ref)
```

:::hint
Enqueue onto `_in`. To dequeue, take from `_out`; only when `_out` is empty, pour **all** of
`_in` into `_out` (pop from one, push onto the other), which reverses their order. For the
amortised bound, ask: how many times can a single item be moved?
:::

:::solution
```python
class TwoStackQueue:
    def __init__(self):
        self._in = []
        self._out = []

    def enqueue(self, x):
        self._in.append(x)

    def dequeue(self):
        if not self._out:
            while self._in:                  # pour: reverses the order
                self._out.append(self._in.pop())
        if not self._out:
            raise IndexError("dequeue from empty queue")
        return self._out.pop()

    def __len__(self):
        return len(self._in) + len(self._out)
```
Pouring reverses `_in`, so the oldest item ends up on top of `_out`. A single dequeue may pour
$n$ items, but each item is pushed onto `_in` once, moved to `_out` once and popped once: at most
3 stack operations per item over its whole life, so $O(1)$ amortised by the aggregate method.
Pouring only when `_out` is empty is essential; pouring on every dequeue would break the FIFO
order and the bound.
:::
:::

:::exercise [medium] Brackets, strings and comments
Extend the bracket checker: write `balanced(code)` returning `True` or `False` for a line of
Python-like code, where brackets inside string literals (between matching `'` or `"`) and after
a `#` comment marker (outside strings) are ignored. You may assume strings contain no escape
characters and are always closed.

```python starter
def balanced(code):
    pass
```

```python tests
assert balanced("f(a[i], {k: 2})")
assert not balanced("(]")
assert not balanced("((")
assert balanced("print(')')"), "a bracket inside a string is ignored"
assert balanced('x = "[[["'), "brackets in a double-quoted string"
assert balanced("f(x)  # ) unmatched in a comment is fine")
assert not balanced("f(x  # comment hides nothing: ( still open")
assert balanced("s = '#' + str(len(a))"), "a # inside a string is not a comment"
assert balanced("")
```

:::hint
Keep one extra variable, `in_string`, holding the quote character that opened the current
string (or `None`). While inside a string, look only for the matching closing quote. Outside a
string, a quote opens a string, `#` ends the scan, and brackets use the stack as before.
:::

:::solution
```python
def balanced(code):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    in_string = None                 # the quote character, while inside a string
    for ch in code:
        if in_string:
            if ch == in_string:
                in_string = None     # string closed
        elif ch in "'\"":
            in_string = ch
        elif ch == "#":
            break                    # the rest of the line is a comment
        elif ch in "([{":
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
    return not stack
```
The scanner is now a small **state machine**: "inside a string" and "outside a string" are two
states, and the same character means different things in each. Real tokenisers are larger state
machines of the same kind, and a stack on top of them is how parsers check nesting.
:::
:::

:::exercise [hard] Infix to postfix
Write `to_postfix(expr)` converting a space-separated infix expression with `+ - * /`, numbers and
parentheses into postfix, using Dijkstra's **shunting-yard algorithm**. `*` and `/` bind tighter
than `+` and `-`, and operators of equal precedence group from the left (`8 - 3 - 2` means
`(8 - 3) - 2`). Return a space-separated string.

```python starter
def to_postfix(expr):
    pass
```

```python tests
assert to_postfix("3 + 4 * 2") == "3 4 2 * +"
assert to_postfix("( 3 + 4 ) * 2") == "3 4 + 2 *"
assert to_postfix("8 - 3 - 2") == "8 3 - 2 -", "left-associative"
assert to_postfix("1 + 2 * 3 - 4 / 2") == "1 2 3 * + 4 2 / -"
assert to_postfix("( ( 1 + 2 ) * ( 3 + 4 ) )") == "1 2 + 3 4 + *"
assert to_postfix("7") == "7"
import operator
OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
def ev(p):
    st = []
    for t in p.split():
        if t in OPS:
            b, a = st.pop(), st.pop(); st.append(OPS[t](a, b))
        else:
            st.append(float(t))
    return st[0]
for e in ["2 * ( 3 + 4 ) - 5 / ( 1 + 1 )", "10 / 4 / 5", "1 - ( 2 - ( 3 - 4 ) )"]:
    assert abs(ev(to_postfix(e)) - eval(e)) < 1e-9, f"wrong value for {e}"
```

:::hint
Keep an output list and an operator stack. A number goes straight to the output. For an
operator, first pop to the output every operator on the stack with precedence **greater than or
equal to** its own (stop at a `(`), then push it. `(` is pushed; `)` pops operators to the output
until the matching `(`, which is discarded. At the end, pop everything left.
:::

:::solution
```python
def to_postfix(expr):
    prec = {"+": 1, "-": 1, "*": 2, "/": 2}
    out, ops = [], []
    for tok in expr.split():
        if tok in prec:
            while ops and ops[-1] != "(" and prec[ops[-1]] >= prec[tok]:
                out.append(ops.pop())
            ops.append(tok)
        elif tok == "(":
            ops.append(tok)
        elif tok == ")":
            while ops[-1] != "(":
                out.append(ops.pop())
            ops.pop()                    # discard the "("
        else:
            out.append(tok)              # a number
    while ops:
        out.append(ops.pop())
    return " ".join(out)
```
The operator stack holds operators that are waiting for their right operand to be complete.
An incoming operator first releases every waiting operator that binds at least as tightly,
because those must be applied first. Using `>=` (not `>`) is what makes equal-precedence
operators group from the left; a right-associative operator such as `**` would use `>`. Each
token is pushed and popped at most once, so the algorithm is $O(n)$. Combined with postfix
evaluation, this is a complete calculator, and it is close to what compilers do with
expressions.
:::
:::

:::exercise [hard] Sliding window maximum
Write `window_max(values, k)` returning the list of maxima of every window of `k` consecutive
values: for `[1, 3, -1, -3, 5, 3, 6, 7]` and `k = 3` the answer is `[3, 3, 5, 5, 6, 7]`. It must
run in $O(n)$, not $O(nk)$.

```python starter
from collections import deque

def window_max(values, k):
    pass
```

```python tests
assert window_max([1, 3, -1, -3, 5, 3, 6, 7], 3) == [3, 3, 5, 5, 6, 7]
assert window_max([4, 2], 1) == [4, 2]
assert window_max([4, 2, 12, 3], 4) == [12]
assert window_max([5, 4, 3, 2, 1], 2) == [5, 4, 3, 2]
assert window_max([2, 2, 2], 2) == [2, 2]
import random
v = [random.randint(-50, 50) for _ in range(500)]
for k in [1, 2, 7, 50, 500]:
    assert window_max(v, k) == [max(v[i:i + k]) for i in range(len(v) - k + 1)], f"k = {k}"
import time
big = list(range(200_000))
t = time.perf_counter(); window_max(big, 10_000)
assert time.perf_counter() - t < 2, "too slow: aim for O(n)"
```

:::hint
Keep a deque of **indices** whose values are in decreasing order from front to back. When a new
value arrives, pop from the back every index whose value is not larger than it (those can never
be a maximum again: the new value is bigger and will stay in the window longer). Pop from the
front an index that has slid out of the window. The front is then the window's maximum.
:::

:::solution
```python
from collections import deque

def window_max(values, k):
    dq = deque()                         # indices, values decreasing front to back
    out = []
    for i, v in enumerate(values):
        while dq and values[dq[-1]] <= v:
            dq.pop()                     # dominated: older AND not larger
        dq.append(i)
        if dq[0] <= i - k:
            dq.popleft()                 # left the window
        if i >= k - 1:
            out.append(values[dq[0]])
    return out
```
This is a **monotonic deque**. An item is removed from the back as soon as a newer, larger item
arrives, because the newer one is both bigger and will outlive it in the window. So the deque's
values are always decreasing and its front is the maximum. Every index is appended once and
removed at most once, so the total work is $O(n)$ even though one step may pop many items: the
same amortised argument as the two-stack queue. The naive `max` of each slice is $O(nk)$, which
for the timing test is two billion comparisons.
:::
:::

:::summary
- An **abstract data type** fixes the operations and their behaviour; an **implementation** chooses the memory layout and so the costs.
- A **stack** is **LIFO** (`push`, `pop`, `peek`); a **queue** is **FIFO** (`enqueue`, `dequeue`, `peek`). Both have every operation in $O(1)$.
- Stacks: a dynamic array with the top at the **end**, or a linked list with the top at the **head**. In Python, a `list` with `append`/`pop()`.
- Stacks match brackets, evaluate **postfix** expressions (first pop is the right operand), implement undo, and are the **call stack** behind recursion.
- Queues: a linked list with a **tail**, or a **circular buffer** whose indices wrap with `% capacity`. Never `list.pop(0)`, which is $\Theta(n)$.
- `collections.deque` gives $O(1)$ operations at both ends; `deque(maxlen=k)` keeps the last $k$ items. A **monotonic deque** solves sliding-window problems in $O(n)$.
:::
