---
title: "Arrays and strings"
minutes: 75
objectives:
  - "Declare, initialise and loop over C arrays, and compute their length with `sizeof`"
  - "Explain why `a[i]` means `*(a + i)` and why an array passed to a function becomes a pointer"
  - "Lay out two-dimensional arrays in row-major order and compute element addresses"
  - "Work with C strings as NUL-terminated `char` arrays using `<string.h>` and `snprintf` safely"
  - "Recognise buffer overflows and catch them with compiler warnings and AddressSanitizer"
---

In 1988 a program called the Morris worm spread across a large part of the young internet in
a day. One of its tricks was to send the `fingerd` server a line of text longer than the 512
bytes the server had set aside for it. The server copied the line with a C function that
never checks lengths, the extra bytes overwrote memory beyond the end of the array, and the
worm took control. Buffer overflows like this one are still among the most common serious
security bugs today. They happen because a C array is just a run of bytes with no length
attached, and a C string is just an array that ends with a zero. This lesson shows exactly
how arrays and strings sit in memory, and how to use them without walking off the end.

## Arrays: a fixed row of elements

An **array** is a fixed number of elements of one type, stored next to each other in
memory. Its size is part of its type and never changes.

```c
#include <stdio.h>

int main(void)
{
    int scores[5] = {90, 72, 85};          /* the rest become 0 */
    size_t n = sizeof scores / sizeof scores[0];

    printf("sizeof scores = %zu bytes, %zu elements\n", sizeof scores, n);
    for (size_t i = 0; i < n; i++) {
        printf("scores[%zu] = %d at %p\n", i, scores[i], (void *)&scores[i]);
    }
    printf("*(scores + 2) = %d, scores[2] = %d\n", *(scores + 2), scores[2]);
    printf("scores == &scores[0]? %d\n", scores == &scores[0]);
    return 0;
}
```

```text
sizeof scores = 20 bytes, 5 elements
scores[0] = 90 at 0x7ffd2834a190
scores[1] = 72 at 0x7ffd2834a194
scores[2] = 85 at 0x7ffd2834a198
scores[3] = 0 at 0x7ffd2834a19c
scores[4] = 0 at 0x7ffd2834a1a0
*(scores + 2) = 85, scores[2] = 85
scores == &scores[0]? 1
```

What the output shows:

* An initialiser list with fewer values than the array fills the rest with zeros. (An array
  with **no** initialiser, declared inside a function, holds leftover garbage.)
* The elements sit 4 bytes apart, with no gaps and no header. There is nowhere for a length
  to be stored.
* `sizeof scores / sizeof scores[0]` is the standard idiom for the number of elements.
* In most expressions, the array's name turns into a pointer to its first element. This is
  called **array decay**, and it is why `scores == &scores[0]` is true.
* `scores[2]` and `*(scores + 2)` are the same. In fact the C standard *defines* `a[i]` as
  `*(a + i)`: indexing is pointer arithmetic from lesson 3.

So element `i` of an array that starts at address `base` lives at
`base + i * sizeof(element)`. Nothing checks that `i` is in range. C trusts you.

## Passing arrays to functions

Because the array name decays to a pointer, a function never receives an array, only the
address of its first element. The parameter `const int a[]` is just another way to write
`const int *a`. The function cannot find out how long the array is, so the caller must pass
the length:

```c
#include <stdio.h>

double average(const int a[], size_t n)
{
    printf("inside average: sizeof a = %zu\n", sizeof a);
    long total = 0;
    for (size_t i = 0; i < n; i++) {
        total += a[i];
    }
    return (double)total / n;
}

int main(void)
{
    int data[6] = {4, 8, 15, 16, 23, 42};
    printf("in main: sizeof data = %zu\n", sizeof data);
    printf("average = %.2f\n", average(data, sizeof data / sizeof data[0]));
    return 0;
}
```

```text
decay.c:5:55: warning: 'sizeof' on array function parameter 'a' will return size of 'const int *' [-Wsizeof-array-argument]
in main: sizeof data = 24
inside average: sizeof a = 8
average = 18.00
```

Inside `average`, `sizeof a` is 8, the size of a pointer. The `sizeof` idiom only works where
the array itself is in scope. Passing a pointer plus a length is the universal C convention,
and you will see `(const T *data, size_t n)` parameter pairs everywhere. Since the function
gets an address, it can also *change* the caller's array, which is why `const` is used when it
only reads.

## Out of bounds

Writing past the end of an array is not caught at run time. The write simply lands on
whatever lives at that address. Here is the classic off-by-one loop:

```c
int a[3] = {1, 2, 3};
for (int i = 0; i <= 3; i++) {     /* bug: <= should be < */
    a[i] = 10 * i;
}
printf("%d %d %d\n", a[0], a[1], a[2]);
```

Compiled with plain `gcc -Wall -Wextra`, it printed nothing useful at all:

```text
*** stack smashing detected ***: terminated
Aborted
```

The write to `a[3]` overwrote a hidden guard value (a **stack canary**) that GCC places next
to arrays on the stack; on return, `main` found it damaged and aborted. That defence exists
precisely because of attacks like the Morris worm. With optimisation (`-O2`) GCC analysed the
loop and warned at compile time, then printed `0 10 20` as if nothing were wrong:

```text
oob.c:7:14: warning: iteration 3 invokes undefined behavior [-Waggressive-loop-optimizations]
oob.c:7:10: warning: array subscript 3 is above array bounds of 'int[3]' [-Warray-bounds=]
```

Two builds, two different behaviours, neither of them an honest error message. The reliable
tool is **AddressSanitizer** (ASan), a compiler option that adds checks to every memory access:

```text
$ gcc -g -fsanitize=address -o oob_asan oob.c
$ ./oob_asan
==11678==ERROR: AddressSanitizer: stack-buffer-overflow on address 0x7f749f30002c ...
WRITE of size 4 at 0x7f749f30002c thread T0
    #0 0x563882afa3e9 in main /tmp/c211/l4/oob.c:7
```

It names the kind of bug, the size of the bad write and the exact source line. Use
`-fsanitize=address` whenever you test C code that handles arrays; lesson 7 covers it in
detail.

## Two-dimensional arrays

`int m[3][4]` is an array of 3 rows, each an array of 4 `int`s. C stores it in **row-major
order**: all of row 0, then all of row 1, and so on, in one contiguous block.

```text
 m[0][0] m[0][1] m[0][2] m[0][3] m[1][0] m[1][1] ... m[2][3]
 └────────── row 0 ──────────┘ └────────── row 1 ─── ...
 offset: 0       1       2       3       4       5   ...  11   (in ints)
```

Element `m[r][c]` is at element offset `r * COLS + c` from the start, so its byte address is
`base + (r * COLS + c) * sizeof(int)`.

```c
#include <stdio.h>

#define ROWS 3
#define COLS 4

int main(void)
{
    int m[ROWS][COLS] = {
        {1, 2, 3, 4},
        {5, 6, 7, 8},
        {9, 10, 11, 12},
    };
    for (int r = 0; r < ROWS; r++) {
        int sum = 0;
        for (int c = 0; c < COLS; c++) {
            sum += m[r][c];
        }
        printf("row %d sum = %d\n", r, sum);
    }
    int *flat = &m[0][0];
    printf("m[1][2] = %d, flat[1 * COLS + 2] = %d\n", m[1][2], flat[1 * COLS + 2]);
    printf("&m[1][0] - &m[0][0] = %td ints\n", &m[1][0] - &m[0][0]);
    printf("sizeof m = %zu, sizeof m[0] = %zu\n", sizeof m, sizeof m[0]);
    return 0;
}
```

```text
row 0 sum = 10
row 1 sum = 26
row 2 sum = 42
m[1][2] = 7, flat[1 * COLS + 2] = 7
&m[1][0] - &m[0][0] = 4 ints
sizeof m = 48, sizeof m[0] = 16
```

(`#define ROWS 3` makes `ROWS` a name for 3, substituted by the preprocessor before
compiling; lesson 7 explains it.) Row-major order matters for speed: looping over `c` in the
inner loop walks memory in order, which the processor's cache rewards. Swap the loops and a
large matrix can become several times slower. NumPy uses the same layout by default, which
it calls "C order".

```python run
ROWS, COLS, SIZEOF_INT = 3, 4, 4
base = 1000                                     # pretend address of m[0][0]

def addr(r, c):
    return base + (r * COLS + c) * SIZEOF_INT

for r in range(ROWS):
    print(" ".join("%d" % addr(r, c) for c in range(COLS)))

import numpy as np
m = np.arange(1, 13, dtype=np.int32).reshape(ROWS, COLS)
print("NumPy row sums:", m.sum(axis=1), " strides (bytes per step):", m.strides)
```

NumPy's `strides` say the same thing as our formula: moving one row skips 16 bytes, moving
one column skips 4.

## Strings: arrays of char ending in zero

C has no string type. A **string** is an array of `char` holding the characters followed by
a **terminating null character**, `'\0'`, the byte with value 0. Every string function finds
the end of the string by scanning for that zero. A string literal such as `"cat"` therefore
takes 4 bytes.

```c
char word[] = "cat";
printf("sizeof word = %zu, strlen(word) = %zu\n", sizeof word, strlen(word));
for (size_t i = 0; i < sizeof word; i++) {
    printf("word[%zu] = '%c' = %d\n", i, word[i] ? word[i] : '0', word[i]);
}
word[0] = 'b';
printf("%s\n", word);
```

```text
sizeof word = 4, strlen(word) = 3
word[0] = 'c' = 99
word[1] = 'a' = 97
word[2] = 't' = 116
word[3] = '0' = 0
bat
```

(The `'0'` in the last row is a printable stand-in for the invisible zero byte.) `strlen`
counts characters *before* the zero, so it is always one less than the space needed. It has
to walk the whole string to find the end, so it takes time proportional to the length,
unlike Python's `len`, which is instant.

The `<string.h>` header provides the standard tools. They all trust that their arguments
are properly terminated and that destinations are big enough:

| Function | Does | Danger |
|---|---|---|
| `strlen(s)` | length, not counting `'\0'` | runs off the end if there is no `'\0'` |
| `strcpy(dst, src)` | copy `src` including its `'\0'` | overflows `dst` if it is too small |
| `strcat(dst, src)` | append `src` to the end of `dst` | the same |
| `strcmp(a, b)` | negative, 0 or positive, like comparing words in a dictionary | |
| `strchr(s, c)` | pointer to the first `c` in `s`, or `NULL` | |
| `snprintf(dst, size, fmt, ...)` | `printf` into a buffer, never writing more than `size` bytes | the safe choice |

```c
char buf[20];
strcpy(buf, "black");
strcat(buf, word);
printf("buf = \"%s\", length %zu\n", buf, strlen(buf));

char a[] = "apple", b[] = "apple";
printf("a == b: %d   strcmp(a, b): %d\n", a == b, strcmp(a, b));
printf("strcmp(\"apple\", \"apricot\") < 0: %d\n", strcmp("apple", "apricot") < 0);
char *dot = strchr("report.pdf", '.');
printf("extension: %s\n", dot + 1);
```

```text
strings.c:20:49: warning: comparison between two arrays [-Warray-compare]
buf = "blackbat", length 8
a == b: 0   strcmp(a, b): 0
strcmp("apple", "apricot") < 0: 1
extension: pdf
```

`a == b` compares two *addresses*, which differ, so it is 0 even though the text is equal.
Compare string contents with `strcmp(a, b) == 0`. And `dot + 1` is a pointer into the middle
of the literal, which is itself a perfectly good string: `"pdf"`.

**Safe formatting.** `snprintf` writes at most `size` bytes including the terminator, and
returns the length the full output *would* have had. If that is `>= size`, the result was
cut short:

```c
char small[8];
int needed = snprintf(small, sizeof small, "user-%d", 123456);
printf("wrote \"%s\", needed %d chars\n", small, needed);
if (needed >= (int)sizeof small) {
    printf("output was truncated\n");
}
```

```text
snp.c:6:54: warning: '%d' directive output truncated writing 6 bytes into a region of size 3 [-Wformat-truncation=]
wrote "user-12", needed 11 chars
output was truncated
```

The buffer is never overrun, the result is always terminated, and you can detect the
truncation. Prefer `snprintf` to `strcpy`, `strcat` and `sprintf` whenever the length is not
obviously safe.

**Literals are read-only.** `char arr[] = "hello";` makes an array and *copies* the text into
it, so you may change it. `char *ptr = "hello";` makes a pointer to the literal itself, which
lives in read-only memory. Writing through it is undefined behaviour, and on Linux it crashes:

```c
char arr[] = "hello";       /* an array: a writable copy */
char *ptr = "hello";        /* a pointer to a read-only literal */
arr[0] = 'j';
printf("%s\n", arr);
fflush(stdout);
ptr[0] = 'j';               /* undefined behaviour: writes to read-only memory */
```

```text
jello
Segmentation fault
```

Declare such pointers as `const char *ptr = "hello";` and the compiler will refuse the write.

Here is the string model in Python: a `bytearray` as memory, and `strlen` written the way the
C library writes it, by scanning for the zero:

```python run
mem = bytearray(32)
def put_string(addr, text):            # like strcpy from a Python string
    data = text.encode("ascii") + b"\0"
    mem[addr:addr + len(data)] = data

def c_strlen(addr):
    n = 0
    while mem[addr + n] != 0:
        n += 1
    return n

put_string(4, "cat")
put_string(10, "concatenate")
print("memory:", mem.hex(" "))
print("strlen at 4:", c_strlen(4), "  strlen at 10:", c_strlen(10))
mem[7] = ord("s")                      # overwrite the terminator of "cat"
print("after losing the '\\0', strlen at 4:", c_strlen(4), "(it ran into the next bytes)")
```

:::example Reversing a string in place with two pointers
**Problem.** Write `void reverse(char *s)` that reverses a string inside its own array:
`"stressed"` becomes `"desserts"`. It must handle the empty string.

**Plan.** Put one pointer on the first character and one on the last (just before the
`'\0'`). Swap the two characters, move the pointers towards each other, and stop when they
meet. The terminator stays where it is.

**Solution.**

1. If the string is empty, return at once: otherwise `s + strlen(s) - 1` would point *before*
   the array, which is not allowed.
2. Set `left = s` and `right = s + strlen(s) - 1`.
3. While `left < right`, swap `*left` and `*right`, then `left++` and `right--`.

```c
#include <stdio.h>
#include <string.h>

void reverse(char *s)
{
    if (*s == '\0') {          /* empty string: nothing to do */
        return;
    }
    char *left = s;
    char *right = s + strlen(s) - 1;
    while (left < right) {
        char tmp = *left;
        *left = *right;
        *right = tmp;
        left++;
        right--;
    }
}

int main(void)
{
    char words[][10] = {"stressed", "level", "a", ""};
    for (int i = 0; i < 4; i++) {
        reverse(words[i]);
        printf("[%s]\n", words[i]);
    }
    return 0;
}
```

```text
[desserts]
[level]
[a]
[]
```

**Check.** The program also ran cleanly under `-fsanitize=address,undefined`, so no access
strayed outside an array. `words` is a 2D array of `char`: four rows of 10 bytes, each row a
writable string. Comparing `left < right` is allowed because both point into the same array.
For an odd length the middle character meets itself and is left alone, as "level" shows.
:::

:::example Will it fit?
**Problem.** A program stores a user's full name in `char name[16]` with
`snprintf(name, sizeof name, "%s %s", first, last)`. Which names fit, and what is stored for
"Bartholomew Montgomery"?

**Plan.** The output needs `strlen(first) + 1 + strlen(last)` characters plus 1 for `'\0'`. It
fits when that total is at most 16, so the visible text can be at most 15 characters.
Otherwise `snprintf` stores the first 15 characters and a terminator.

**Solution.** Model it in Python:

```python run
SIZE = 16
def store_name(first, last):
    full = first + " " + last
    needed = len(full)                       # what snprintf returns
    stored = full[:SIZE - 1]                 # at most SIZE - 1 chars, then '\0'
    return stored, needed, needed >= SIZE

for first, last in [("Ada", "Lovelace"), ("Grace", "Hopper"),
                    ("Bartholomew", "Montgomery"), ("Abcdefg", "Hijklmn")]:
    stored, needed, cut = store_name(first, last)
    print("%-24r needs %2d, stores %-17r truncated=%s" % (first + " " + last, needed, stored, cut))
```

**Check.** "Abcdefg Hijklmn" is exactly 15 characters: with the terminator that is 16 bytes,
which fits exactly, so `needed >= SIZE` is false. "Bartholomew Montgomery" needs 22, so only
"Bartholomew Mon" (15 characters) is kept. With `strcpy` and `strcat` instead, the extra 7
bytes would have been written past the end of `name`.
:::

:::warning Common mistakes with arrays and strings
1. **Off-by-one loops.** `for (i = 0; i <= n; i++)` touches `a[n]`, one past the end. Valid
   indices are `0` to `n - 1`.
2. **Forgetting room for `'\0'`.** A string of length 5 needs `char s[6]`. `strlen` never
   counts the terminator; your buffer sizes must.
3. **`sizeof` on a parameter.** Inside a function an array parameter is a pointer, so
   `sizeof a` is 8. Pass the length separately.
4. **Comparing strings with `==`.** That compares addresses. Use `strcmp(a, b) == 0`.
5. **Assigning arrays.** `char s[10]; s = "hi";` does not compile: arrays cannot be assigned.
   Use `strcpy` or `snprintf` to copy into them.
6. **Writing to a string literal** through a `char *`. Use `const char *` for literals.
7. **Unbounded copies.** `strcpy`, `strcat`, `sprintf` and the long-removed `gets` write as
   much as they are given. Use `snprintf`, and check its return value.
8. **Uninitialised local arrays.** `int a[100];` inside a function holds garbage; write
   `int a[100] = {0};` to zero it.
:::

:::quiz Quick check
- q: "After `char s[] = \"hello\";`, what are `sizeof s` and `strlen(s)`?"
  options: ["5 and 5", "6 and 5", "5 and 6", "8 and 5"]
  answer: B
  solution: |
    1. The array holds the 5 letters plus the terminating `'\\0'`, so `sizeof s` is 6.
    2. `strlen` counts the characters before the terminator: 5.
    3. So **6 and 5**. A forgets the terminator; C swaps them; D is the size of a *pointer*, which `s` is not here because it is declared as an array.
- q: "`int m[4][5];` starts at address 2000, and `int` is 4 bytes. What is the address of `m[2][3]`?"
  options: ["2052", "2013", "2026", "2060"]
  answer: A
  solution: |
    1. Row-major: the element offset is `r * COLS + c = 2 * 5 + 3 = 13` ints.
    2. In bytes: $13 \times 4 = 52$.
    3. The address is $2000 + 52 =$ **2052**. B forgets to multiply by the element size; C uses `2 * 5 + 3` as bytes times 2; D uses 4 columns instead of 5... no: $3 \times 5 \times 4 = 60$ treats `m[2][3]` as `m[3][0]`.
- q: "Which of these are true in C? Select all that apply."
  type: multi
  options: ["`a[i]` and `*(a + i)` mean the same thing", "An array passed to a function is copied, like a struct", "Writing `a[10]` to a 10-element array is always reported as an error at run time", "`strcmp(x, y) == 0` tests whether two strings have the same contents"]
  answer: [A, D]
  solution: |
    1. A is true: the standard defines indexing as pointer arithmetic plus dereference.
    2. B is false: the array decays to a pointer to its first element; only the address is copied, so the function can change the caller's array.
    3. C is false: nothing checks bounds; the write corrupts memory, and the program may carry on, crash later or be stopped by a canary. Tools like AddressSanitizer report it.
    4. D is true: `strcmp` returns 0 for equal contents.
- q: "`char buf[10]; int n = snprintf(buf, sizeof buf, \"%d\", 1234567890);` What are `n` and `buf`?"
  options: ["`n` is 10 and `buf` is `\"123456789\"`", "`n` is 9 and `buf` is `\"123456789\"`", "`n` is 10 and `buf` is `\"1234567890\"`", "The call overflows `buf`"]
  answer: A
  solution: |
    1. The full output `1234567890` has 10 characters, and `snprintf` returns that full length: `n` is 10.
    2. It may write at most 10 bytes including the terminator, so it stores 9 characters and `'\\0'`: `"123456789"`.
    3. So **A**. B gives the stored length instead of the needed one; C would need 11 bytes; D is exactly what `snprintf` prevents. Since `n >= sizeof buf`, the caller can tell that the output was truncated.
:::

## Exercises

:::exercise [easy] strlen on raw memory
Write `c_strlen(mem, addr)`, which returns the length of the NUL-terminated string starting
at `addr` in the `bytearray` `mem`, exactly as C's `strlen` does. If no zero byte is found
before the end of `mem`, raise `IndexError` (a real `strlen` would keep reading past the
end of the buffer).

```python starter
def c_strlen(mem, addr):
    pass
```

```python tests
m = bytearray(b"cat\0dog\0\0xyz")
assert c_strlen(m, 0) == 3
assert c_strlen(m, 4) == 3
assert c_strlen(m, 1) == 2, "a pointer into the middle is a string too"
assert c_strlen(m, 8) == 0, "the empty string"
try:
    c_strlen(m, 9)
    assert False, "no terminator: should raise"
except IndexError:
    pass
```

:::solution
```python
def c_strlen(mem, addr):
    n = 0
    while mem[addr + n] != 0:
        n += 1
    return n
```
The loop counts bytes until it meets a zero. Python raises `IndexError` by itself when
`addr + n` runs past the end of the `bytearray`; C has no such check, so a missing
terminator makes `strlen` read whatever lies beyond, until it happens to find a zero byte or
crashes.
:::
:::

:::exercise [easy] Row-major addresses
Write `elem_addr(base, r, c, ncols, size)` returning the byte address of `m[r][c]` in a
row-major 2D array starting at `base` with `ncols` columns of `size`-byte elements, and
`elem_index(offset_bytes, ncols, size)` returning `(r, c)` for a given byte offset from the
start.

```python starter
def elem_addr(base, r, c, ncols, size):
    pass

def elem_index(offset_bytes, ncols, size):
    pass
```

```python tests
assert elem_addr(2000, 2, 3, 5, 4) == 2052
assert elem_addr(0, 0, 0, 7, 8) == 0
assert elem_addr(100, 1, 0, 4, 4) == 116, "the start of row 1 follows row 0's 4 ints"
assert elem_index(52, 5, 4) == (2, 3)
assert elem_index(16, 4, 4) == (1, 0)
for r in range(3):
    for c in range(6):
        assert elem_index(elem_addr(0, r, c, 6, 8), 6, 8) == (r, c)
```

:::solution
```python
def elem_addr(base, r, c, ncols, size):
    return base + (r * ncols + c) * size

def elem_index(offset_bytes, ncols, size):
    return divmod(offset_bytes // size, ncols)
```
Rows are stored one after another, so `r` whole rows (`r * ncols` elements) come before row
`r`, and then `c` more elements. Going backwards, dividing the byte offset by the element size
gives the element number, and `divmod` by the row length splits it into row and column.
:::
:::

:::exercise [medium] strcmp
Write `c_strcmp(mem, a, b)` returning a negative number, zero or a positive number like C's
`strcmp`: compare the strings at addresses `a` and `b` byte by byte (as unsigned values);
at the first difference return the difference of the two bytes; if both end together,
return 0. A shorter string that is a prefix of a longer one is smaller.

```python starter
def c_strcmp(mem, a, b):
    pass
```

```python tests
def mk(*words):
    m, addrs = bytearray(), []
    for w in words:
        addrs.append(len(m))
        m += w + b"\0"
    return m, addrs

m, (apple, apricot, apple2, app, empty, Apple) = mk(b"apple", b"apricot", b"apple", b"app", b"", b"Apple")
assert c_strcmp(m, apple, apple2) == 0
assert c_strcmp(m, apple, apricot) < 0
assert c_strcmp(m, apricot, apple) > 0
assert c_strcmp(m, app, apple) < 0, "a prefix is smaller"
assert c_strcmp(m, apple, app) > 0
assert c_strcmp(m, empty, empty) == 0 and c_strcmp(m, empty, app) < 0
assert c_strcmp(m, Apple, apple) < 0, "'A' (65) comes before 'a' (97)"
m2, (hi, lo) = mk(b"\xe9", b"z")
assert c_strcmp(m2, hi, lo) > 0, "bytes compare as unsigned"
```

:::hint
Walk an index `i` forward while the two bytes are equal and not zero. When you stop, return
`mem[a + i] - mem[b + i]`. If one string ended first, its byte is the 0 terminator, which
makes the prefix case come out right automatically.
:::

:::solution
```python
def c_strcmp(mem, a, b):
    i = 0
    while mem[a + i] == mem[b + i] and mem[a + i] != 0:
        i += 1
    return mem[a + i] - mem[b + i]
```
The loop stops at the first position where the strings differ or where both end. Because the
terminator is 0, the smallest possible byte, a string that ends first compares as smaller,
which is dictionary order. Python's `bytearray` elements are already 0 to 255, matching C's
rule that `strcmp` compares as `unsigned char`. The exact non-zero value returned is not
specified by the C standard; only its sign is meaningful, so never test `strcmp(a, b) == -1`.
:::
:::

:::exercise [medium] A bounded copy
Write `bounded_copy(mem, dst, size, src)` modelling the safe C idiom
`snprintf(dst, size, "%s", src)`: copy the bytes object `src` into `mem` at `dst`, writing at
most `size` bytes **including** a terminating zero, and return `len(src)`. If `size` is 0,
write nothing. The caller detects truncation with `result >= size`.

```python starter
def bounded_copy(mem, dst, size, src):
    pass
```

```python tests
m = bytearray(b"#" * 12)
assert bounded_copy(m, 0, 8, b"hello") == 5
assert m == bytearray(b"hello\0######"), m
m = bytearray(b"#" * 12)
n = bounded_copy(m, 2, 6, b"overflowing")
assert n == 11 and n >= 6, "the return value reveals truncation"
assert m == bytearray(b"##overf\0####"), m
m = bytearray(b"#" * 4)
assert bounded_copy(m, 0, 0, b"abc") == 3 and m == bytearray(b"####"), "size 0 writes nothing"
m = bytearray(b"#" * 4)
assert bounded_copy(m, 0, 4, b"abc") == 3 and m == bytearray(b"abc\0"), "exact fit"
```

:::hint
The number of characters you can copy is `min(len(src), size - 1)`. Write those, then a 0
right after them. Handle `size == 0` first.
:::

:::solution
```python
def bounded_copy(mem, dst, size, src):
    if size > 0:
        k = min(len(src), size - 1)
        mem[dst:dst + k] = src[:k]
        mem[dst + k] = 0
    return len(src)
```
Reserving one byte for the terminator guarantees that the result is always a valid string and
that nothing beyond `dst + size - 1` is touched, which is the whole point. Returning the full
source length instead of the number copied is what makes truncation detectable; BSD's
`strlcpy`, also adopted by recent glibc, uses the same convention.
:::
:::

:::exercise [hard] strcpy versus strncpy
A struct-like region of memory holds `char name[8]` at address 0 and a little-endian 4-byte
`int balance` at address 8. Write two functions:

* `c_strcpy(mem, dst, src)`: C's `strcpy`, copying every byte of `src` and then a 0, with no
  bounds check;
* `c_strncpy(mem, dst, src, n)`: C's `strncpy`, which writes **exactly** `n` bytes: the first
  `n` bytes of `src`, padded with zeros if `src` is shorter. If `src` has `n` or more
  characters, **no terminator** is written.

The tests show what each does to `balance`.

```python starter
def c_strcpy(mem, dst, src):
    pass

def c_strncpy(mem, dst, src, n):
    pass
```

```python tests
import struct
def fresh():
    m = bytearray(12)
    struct.pack_into("<i", m, 8, 1000)       # balance = 1000
    return m
m = fresh()
c_strcpy(m, 0, b"Ada")
assert m[:4] == b"Ada\0" and struct.unpack_from("<i", m, 8)[0] == 1000
m = fresh()
c_strcpy(m, 0, b"Alexandra")                  # 9 chars + '\0' = 10 bytes into name[8]
assert struct.unpack_from("<i", m, 8)[0] == 97, "bytes 'a', 0 landed on balance"
m = fresh()
c_strncpy(m, 0, b"Ada", 8)
assert m[:8] == b"Ada\0\0\0\0\0", "short source: padded with zeros"
m = fresh()
c_strncpy(m, 0, b"Alexandra", 8)
assert m[:8] == b"Alexandr" and struct.unpack_from("<i", m, 8)[0] == 1000
assert 0 not in m[:8], "strncpy left name without a terminator"
```

:::hint
For `strcpy`, write `src + b"\0"` starting at `dst` (Python will happily let you write past
the 8 bytes of `name`, just like C). For `strncpy`, build the `n` bytes to write:
`src[:n]` followed by `n - len(src[:n])` zero bytes.
:::

:::solution
```python
def c_strcpy(mem, dst, src):
    data = src + b"\0"
    mem[dst:dst + len(data)] = data

def c_strncpy(mem, dst, src, n):
    data = src[:n]
    data = data + b"\0" * (n - len(data))
    mem[dst:dst + n] = data
```
`strcpy` copied 10 bytes into an 8-byte array, and the last two, `'a'` and `'\0'`, overwrote
the low bytes of `balance`: 1000 is `E8 03 00 00`, which became `61 00 00 00`, that is 97.
This is a buffer overflow in miniature, and with attacker-chosen bytes it is how the Morris
worm worked. `strncpy` never writes past `n` bytes, but it has its own trap: when the source
is long it leaves no terminator, so a later `strlen(name)` would run on into `balance`.
`strncpy` was designed for fixed-width fields in old Unix directory entries, not as a "safe
strcpy". Use `snprintf` instead.
:::
:::

:::exercise [hard] Splitting a string in place
C's `strtok` splits a string into **tokens** without allocating anything: it overwrites each
delimiter with `'\0'` and hands back pointers into the original buffer. Write
`split_inplace(mem, addr, delims)` that does the same to the NUL-terminated string at `addr`:
replace every byte that is in `delims` (a bytes object) with 0, and return the list of
start addresses of the non-empty tokens, in order.

```python starter
def split_inplace(mem, addr, delims):
    pass
```

```python tests
def read_str(m, a):
    end = m.index(0, a)
    return bytes(m[a:end])

m = bytearray(b"ls -l  /tmp\0")
starts = split_inplace(m, 0, b" ")
assert [read_str(m, a) for a in starts] == [b"ls", b"-l", b"/tmp"]
assert starts == [0, 3, 7]
assert m == bytearray(b"ls\0-l\0\0/tmp\0"), m

m = bytearray(b"xx,a;;b,\0yy")
starts = split_inplace(m, 2, b",;")
assert [read_str(m, a) for a in starts] == [b"a", b"b"]
assert m[9:] == b"yy", "nothing after the terminator is touched"

m = bytearray(b",,,\0")
assert split_inplace(m, 0, b",") == []
m = bytearray(b"\0")
assert split_inplace(m, 0, b" ") == []
```

:::hint
Walk `i` from `addr` until the terminator. Keep a flag `in_token`. When you see a delimiter,
write 0 there and set the flag to false. When you see any other byte and the flag is false,
you have found the start of a new token: record `i` and set the flag.
:::

:::solution
```python
def split_inplace(mem, addr, delims):
    starts = []
    in_token = False
    i = addr
    while mem[i] != 0:
        if mem[i] in delims:
            mem[i] = 0
            in_token = False
        elif not in_token:
            starts.append(i)
            in_token = True
        i += 1
    return starts
```
After the call, each recorded address is the start of a properly terminated string inside the
original buffer: no copies, no allocation. That makes it fast, but it destroys the input, so
it cannot be used on a string literal (read-only) or on text you still need. The real
`strtok` also keeps its position in a hidden static variable between calls, so it cannot be
used on two strings at once or from two threads; POSIX's `strtok_r` takes that position as an
extra pointer argument instead, which is the same design as our function returning all
tokens at once.
:::
:::

:::summary
- An **array** is a fixed number of elements stored contiguously with no length attached; `sizeof a / sizeof a[0]` gives the count where the array is in scope.
- `a[i]` *means* `*(a + i)`. An array's name **decays** to a pointer to its first element, so functions receive a pointer and need the length passed separately.
- Nothing checks array bounds. Out-of-bounds writes corrupt neighbouring memory; stack canaries, `-Warray-bounds` and especially **AddressSanitizer** help you find them.
- 2D arrays are **row-major**: `m[r][c]` is at element offset `r * COLS + c`.
- A **string** is a `char` array ending in `'\0'`. `strlen` does not count the terminator; buffers must. Compare with `strcmp`, not `==`.
- `strcpy`, `strcat` and `sprintf` do not check sizes; `snprintf(dst, size, ...)` never overflows and returns the length it needed, so truncation can be detected. `strncpy` may leave no terminator.
- String literals are read-only: point at them with `const char *`.
:::
