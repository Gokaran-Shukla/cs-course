---
title: "Compiling, linking and debugging"
minutes: 85
objectives:
  - "Name the four stages of the build pipeline (preprocess, compile, assemble, link) and see each one's output"
  - "Write macros, include guards and conditional compilation, and avoid the classic macro traps"
  - "Split a program into headers and source files, and diagnose 'undefined reference' and 'multiple definition' errors"
  - "Automate builds with a Makefile and turn on the warnings that catch bugs early"
  - "Find crashes with gdb, and memory errors with sanitizers and Valgrind"
---

You type `gcc main.c stats.c -o stats` and, a moment later, you have a program. Then one day
you get an error that is not about your C at all: `undefined reference to 'sqrt'`, even
though you included `<math.h>` and spelled it correctly. Another day your program prints
`7` where `SQUARE(n + 1)` should be 16. Another day it dies with `Segmentation fault` and no
other clue. Each of these comes from a different stage of turning C into a running program,
and each has a tool that makes it obvious. This lesson opens up the `gcc` command into its
stages, shows how real C programs are split across files, and teaches you to debug with
`gdb`, sanitizers and Valgrind instead of sprinkling `printf`s and guessing.

## Four stages behind one command

`gcc` is a **driver**: it runs four separate programs in turn, and you can stop it after any
of them to look at the result.

```text
 hello.c ──► preprocessor ──► hello.i ──► compiler ──► hello.s ──► assembler ──► hello.o ──► linker ──► hello
 (source)     (cpp, -E)      (pure C)     (cc1, -S)   (assembly)    (as, -c)    (object)     (ld)    (executable)
```

Take this file:

```c
#include <stdio.h>

#define GREETING "Hello"

int main(void)
{
    printf("%s, world!\n", GREETING);
    return 0;
}
```

**1. Preprocessing** (`gcc -E hello.c -o hello.i`) handles every line starting with `#`. It
pastes in the contents of `<stdio.h>` (and of every header *it* includes), replaces macro
names with their definitions and removes comments. The result is plain C, and much longer:

```text
$ wc -l hello.i
822 hello.i
$ tail -6 hello.i
# 5 "hello.c"
int main(void)
{
    printf("%s, world!\n", "Hello");
    return 0;
}
```

The 800-odd lines above `main` are declarations from `stdio.h`, including
`extern int printf (const char *__restrict __format, ...);`. `GREETING` has been replaced by
`"Hello"`. The `# 5 "hello.c"` line tells the compiler which source line comes next, so its
error messages point at your file, not at `hello.i`.

**2. Compiling** (`gcc -S`) translates C into **assembly language**, the human-readable form
of machine instructions. Here is `main` for x86-64, without optimisation (and with two flags,
`-fno-asynchronous-unwind-tables -fcf-protection=none`, that remove clutter):

```text
main:
	pushq	%rbp
	movq	%rsp, %rbp
	leaq	.LC0(%rip), %rax        # address of "Hello"
	movq	%rax, %rsi              # second argument
	leaq	.LC1(%rip), %rax        # address of the format string
	movq	%rax, %rdi              # first argument
	movl	$0, %eax
	call	printf@PLT
	movl	$0, %eax                # return value 0
	popq	%rbp
	ret
```

(The `#` comments are ours.) You can read the calling convention straight off it: the first
two arguments go in registers `rdi` and `rsi`, and the return value in `eax`. The sys-240
module studies assembly properly.

**3. Assembling** (`gcc -c`) turns assembly into an **object file** of machine code: a
`.o` file. It is not yet runnable, because it still contains holes: `main` calls `printf`,
but `printf`'s code is not in this file. The `nm` tool lists an object file's **symbols**,
the names it defines and the names it needs:

```text
$ gcc -c hello.c -o hello.o
$ nm hello.o
0000000000000000 T main
                 U printf
```

`T` means "defined here, in the text (code) section"; `U` means "undefined: used here,
defined somewhere else".

**4. Linking** (`gcc hello.o -o hello`) runs the **linker**, which combines object files and
libraries into one executable and fills every hole with the address of the matching
definition. `printf` lives in the C standard library, `libc`, which `gcc` links
automatically. Most errors you have met so far came from stage 2. Errors that mention `ld`
come from stage 4, and they mean something different: your code compiled fine, but a name
has no definition, or more than one.

## The preprocessor: includes, macros and conditions

The preprocessor is a text processor that knows almost nothing about C. That makes it
powerful and dangerous.

**`#include "file.h"`** pastes the file in. Angle brackets (`<stdio.h>`) search the system's
directories; quotes search your project's directory first.

**`#define NAME text`** makes an **object-like macro**: every later `NAME` token is replaced
by `text`. Use it for constants such as array sizes (lesson 4's `#define COLS 4`). Modern C
often prefers `enum { COLS = 4 };` or `static const` variables, which have types and obey
scope.

**`#define NAME(params) text`** makes a **function-like macro**. Its arguments are
substituted as *text*, before any C rules apply, and that is the trap:

```c
#include <stdio.h>

#define SQUARE_BAD(x)  x * x
#define SQUARE(x)      ((x) * (x))
#define MAX(a, b)      ((a) > (b) ? (a) : (b))

int main(void)
{
    int n = 3;
    printf("SQUARE_BAD(n + 1)   = %d\n", SQUARE_BAD(n + 1));
    printf("SQUARE(n + 1)       = %d\n", SQUARE(n + 1));
    printf("100 / SQUARE_BAD(5) = %d\n", 100 / SQUARE_BAD(5));
    printf("100 / SQUARE(5)     = %d\n", 100 / SQUARE(5));
    int i = 5;
    int m = MAX(i++, 0);
    printf("MAX(i++, 0) = %d, and now i = %d\n", m, i);
    return 0;
}
```

```text
SQUARE_BAD(n + 1)   = 7
SQUARE(n + 1)       = 16
100 / SQUARE_BAD(5) = 100
100 / SQUARE(5)     = 4
MAX(i++, 0) = 6, and now i = 7
```

`gcc -E` shows why:

```text
    printf("SQUARE_BAD(n + 1)   = %d\n", n + 1 * n + 1);
    ...
    int m = ((i++) > (0) ? (i++) : (0));
```

`n + 1 * n + 1` is $3 + 3 + 1 = 7$, because `*` binds tighter than `+`. `100 / 5 * 5` is
$(100/5) \times 5 = 100$. The fix is to put brackets around every parameter *and* around the
whole body. But no amount of brackets fixes `MAX(i++, 0)`: the argument `i++` is pasted in
twice, so `i` is incremented twice. Rule: never pass an argument with a side effect to a
macro, and prefer a real function (`static inline int max_int(int a, int b)`) whenever one
will do. Functions check types and evaluate each argument exactly once, and an optimising
compiler makes them just as fast.

**Conditional compilation** keeps or drops lines depending on macros. `#ifdef NAME` keeps
the lines up to `#endif` only if `NAME` is defined, and `gcc -DNAME` defines it from the
command line. A common use is debugging output that costs nothing in normal builds:

```c
#include <stdio.h>

#ifdef DEBUG
#define LOG(...) fprintf(stderr, "[%s:%d] ", __FILE__, __LINE__), fprintf(stderr, __VA_ARGS__)
#else
#define LOG(...) ((void)0)
#endif

int main(void)
{
    int total = 0;
    for (int i = 1; i <= 3; i++) {
        total += i * i;
        LOG("i=%d total=%d\n", i, total);
    }
    printf("total = %d\n", total);
    return 0;
}
```

```text
$ gcc -std=c11 -Wall -Wextra -o debug debug.c && ./debug
total = 14
$ gcc -std=c11 -Wall -Wextra -DDEBUG -o debug debug.c && ./debug
[debug.c:14] i=1 total=1
[debug.c:14] i=2 total=5
[debug.c:14] i=3 total=14
total = 14
```

`__FILE__` and `__LINE__` are predefined macros giving the current file and line, and `...`
with `__VA_ARGS__` passes any number of arguments through. The standard `assert` macro from
`<assert.h>` works the same way: `assert(n > 0);` stops the program with a message naming the
file, line and failed condition, unless the program is compiled with `-DNDEBUG`, which turns
every `assert` into nothing.

## Programs in several files

Real programs are split into **translation units**: each `.c` file, after preprocessing, is
compiled on its own, knowing nothing about the others. They share information through
**header files** that contain **declarations**: a function's prototype, a type, an `extern`
variable. Each function or variable must have exactly one **definition** (the actual code
or storage) in the whole program. This is the **one-definition rule**.

| In a header (`.h`) | In one source file (`.c`) |
|---|---|
| prototypes: `double mean(const double *xs, size_t n);` | function bodies |
| type definitions: `typedef struct {...} IntVec;` | global variables: `int calls = 0;` |
| `extern int calls;` (a declaration) | `static` helpers used only in that file |
| macros and constants | |

Two keywords control which names the linker sees. A function or global defined `static` has
**internal linkage**: it is private to its file and invisible to the linker, so two files
may each have their own `static int helper(void)`. Without `static`, names have **external
linkage** and are shared program-wide. `extern` on a variable declaration says "this exists,
defined elsewhere".

:::example Splitting a statistics program into files
**Problem.** Put `mean` and `variance` in a reusable module, use it from `main`, and build
the program, explaining each error along the way.

**Plan.** `stats.h` declares the interface, `stats.c` implements it and includes its own
header (so the compiler checks that the prototypes and definitions agree), and `main.c`
includes the header to call the functions.

**Solution.**

1. The header, with an **include guard**: if it is included twice in one translation unit
   (directly or through other headers), the second copy is skipped, avoiding duplicate type
   definitions.

```c
#ifndef STATS_H
#define STATS_H

#include <stddef.h>

/* Mean of n values; n must be at least 1. */
double mean(const double *xs, size_t n);

/* Sample variance of n values; n must be at least 2. */
double variance(const double *xs, size_t n);

#endif
```

2. The implementation, with a private helper:

```c
#include "stats.h"

static double square(double x)       /* private to this file */
{
    return x * x;
}

double mean(const double *xs, size_t n)
{
    double sum = 0;
    for (size_t i = 0; i < n; i++) {
        sum += xs[i];
    }
    return sum / n;
}

double variance(const double *xs, size_t n)
{
    double m = mean(xs, n), ss = 0;
    for (size_t i = 0; i < n; i++) {
        ss += square(xs[i] - m);
    }
    return ss / (n - 1);
}
```

3. The program:

```c
#include <stdio.h>
#include <math.h>
#include "stats.h"

int main(void)
{
    double data[] = {2, 4, 4, 4, 5, 5, 7, 9};
    size_t n = sizeof data / sizeof data[0];
    double v = variance(data, n);
    printf("mean %.3f, variance %.3f, sd %.3f\n", mean(data, n), v, sqrt(v));
    return 0;
}
```

4. Compile each file separately, and inspect the symbols:

```text
$ gcc -std=c11 -Wall -Wextra -c stats.c
$ gcc -std=c11 -Wall -Wextra -c main.c
$ nm stats.o
0000000000000018 T mean
0000000000000000 t square
00000000000000ab T variance
$ nm main.o
                 U __stack_chk_fail
0000000000000000 T main
                 U mean
                 U printf
                 U sqrt
                 U variance
```

The lower-case `t` marks `square` as local (it is `static`). `main.o` needs five names.
(`__stack_chk_fail` is the stack-canary check from lesson 4, which Ubuntu's GCC adds by
default.)

5. Forget `stats.o` when linking, and the linker cannot fill two holes:

```text
$ gcc main.o -o stats -lm
/usr/bin/ld: main.o: in function `main':
main.c:(.text+0x9b): undefined reference to `variance'
/usr/bin/ld: main.c:(.text+0xca): undefined reference to `mean'
collect2: error: ld returned 1 exit status
```

6. Forget `-lm`, and `sqrt` is missing. The maths functions live in a separate library,
   `libm`, which must be named on the command line (`-lm` means "link `libm`"; put it after
   the object files that need it):

```text
$ gcc main.o stats.o -o stats
/usr/bin/ld: main.o: in function `main':
main.c:(.text+0xb2): undefined reference to `sqrt'
collect2: error: ld returned 1 exit status
```

7. With everything present, it links and runs:

```text
$ gcc main.o stats.o -o stats -lm
$ ./stats
mean 5.000, variance 4.571, sd 2.138
```

**Check.** The values sum to 40, so the mean is 5; the squared deviations sum to 32, and
$32/7 \approx 4.571$. An **undefined reference** always means "declared and used, but no
definition was linked in": a missing `.o` file, a missing `-l` library, or a misspelt name.
The header made the program *compile*; only the definition makes it *link*.
:::

The opposite error comes from putting a *definition* in a header. If `counter.h` contains
`int calls = 0;` and two `.c` files include it, each object file defines `calls`:

```text
/usr/bin/ld: /tmp/ccBQLzWo.o:(.bss+0x0): multiple definition of `calls'; /tmp/ccn2BaDZ.o:(.bss+0x0): first defined here
collect2: error: ld returned 1 exit status
```

The fix is to declare in the header (`extern int calls;`) and define in exactly one `.c` file
(`int calls = 0;`). Include guards do not help here: they stop a header being pasted twice
into *one* file, not into two different files.

A Python model of the linker makes the rules concrete: collect every definition, complain
about duplicates, then check that every use has a definition.

```python run
objects = {
    "main.o":  {"defines": {"main"},             "uses": {"mean", "variance", "printf", "sqrt"}},
    "stats.o": {"defines": {"mean", "variance"}, "uses": set()},
}
libraries = {"libc": {"printf", "malloc", "free"}, "libm": {"sqrt", "sin", "cos"}}

def link(object_names, lib_names):
    defined = {}                                   # symbol -> where its definition is
    for name in object_names:
        for sym in objects[name]["defines"]:
            if sym in defined:
                return f"multiple definition of `{sym}' ({name} and {defined[sym]})"
            defined[sym] = name
    for lib in lib_names:
        for sym in libraries[lib]:
            defined.setdefault(sym, lib)
    resolved = []
    for name in object_names:
        for sym in sorted(objects[name]["uses"]):
            if sym not in defined:
                return f"{name}: undefined reference to `{sym}'"
            resolved.append(f"{sym} -> {defined[sym]}")
    return "linked OK: " + ", ".join(resolved)

print(link(["main.o"], ["libc", "libm"]))
print(link(["main.o", "stats.o"], ["libc"]))
print(link(["main.o", "stats.o"], ["libc", "libm"]))
print(link(["main.o", "stats.o", "stats.o"], ["libc", "libm"]))
```

(The real linker reports *every* missing symbol at once, and only takes from a library the
pieces that are needed, but the idea is the same.)

## Building with make and compiler flags

Typing compile commands gets old quickly, and recompiling every file after each change is
slow for big programs. **make** reads a `Makefile` of **rules**: a **target**, the files it
depends on (its **prerequisites**), and the commands that build it (each command line starts
with a tab character, not spaces):

```text
CC      = gcc
CFLAGS  = -std=c11 -Wall -Wextra -g
LDLIBS  = -lm

stats: main.o stats.o
	$(CC) $(CFLAGS) -o stats main.o stats.o $(LDLIBS)

main.o: main.c stats.h
	$(CC) $(CFLAGS) -c main.c

stats.o: stats.c stats.h
	$(CC) $(CFLAGS) -c stats.c

clean:
	rm -f stats *.o
```

make rebuilds a target only if it is missing or **older than any prerequisite**, judging by
the files' modification times, and it works through the prerequisites first:

```text
$ make
gcc -std=c11 -Wall -Wextra -g -c main.c
gcc -std=c11 -Wall -Wextra -g -c stats.c
gcc -std=c11 -Wall -Wextra -g -o stats main.o stats.o -lm
$ make
make: 'stats' is up to date.
$ touch stats.c && make
gcc -std=c11 -Wall -Wextra -g -c stats.c
gcc -std=c11 -Wall -Wextra -g -o stats main.o stats.o -lm
$ touch stats.h && make
gcc -std=c11 -Wall -Wextra -g -c main.c
gcc -std=c11 -Wall -Wextra -g -c stats.c
gcc -std=c11 -Wall -Wextra -g -o stats main.o stats.o -lm
```

Changing `stats.c` recompiled only `stats.o`; changing the header recompiled both files that
include it. Listing headers as prerequisites matters: forget one and make will happily link
an object file compiled against the old version. (Large projects generate these lists
automatically with `gcc -MMD`, or use a build generator such as CMake or Meson.)

**Flags worth always using.** The compiler's warnings are free bug reports. This program
compiles without complaint by default apart from one format warning, and runs wrongly:

```c
#include <stdio.h>

int sign(int x)
{
    if (x > 0) {
        return 1;
    } else if (x < 0) {
        return -1;
    }
}

int main(void)
{
    int count = 3;
    unsigned int limit = 2;
    if (count = 0) {
        printf("empty\n");
    }
    if (-1 < limit) {
        printf("as expected\n");
    }
    printf("sign: %d, count: %ld\n", sign(-4), count);
    return 0;
}
```

```text
$ gcc -std=c11 -Wall -Wextra -o warn warn.c
warn.c:16:9: warning: suggest parentheses around assignment used as truth value [-Wparentheses]
warn.c:19:12: warning: comparison of integer expressions of different signedness: 'int' and 'unsigned int' [-Wsign-compare]
warn.c:22:32: warning: format '%ld' expects argument of type 'long int', but argument 3 has type 'int' [-Wformat=]
warn.c:10:1: warning: control reaches end of non-void function [-Wreturn-type]
$ ./warn
sign: -1, count: 0
```

Four warnings, four real bugs: `=` instead of `==` (which also wiped `count`), a comparison
in which `-1` is converted to the huge unsigned value 4,294,967,295 so "as expected" never
prints, a format that does not match its argument, and `sign(0)` falling off the end of the
function. A good everyday command line is:

| Flag | Meaning |
|---|---|
| `-std=c11` | compile standard C11, not GNU's dialect |
| `-Wall -Wextra` | turn on the most useful warnings |
| `-Werror` | treat warnings as errors (good in a project's build) |
| `-g` | include **debug information**: source lines and variable names for gdb and sanitizers |
| `-O0` / `-O2` | no optimisation (easiest to debug) / full optimisation (for release) |
| `-fsanitize=address,undefined` | add run-time checks for memory errors and undefined behaviour |

## Debugging with gdb

A **debugger** runs your program under its control: it can stop at a **breakpoint**, execute
one line at a time, print any variable, and, most usefully, show exactly where and why a
crash happened. **gdb**, the GNU debugger, is the standard on Linux (`lldb` is its
equivalent on macOS). Compile with `-g -O0` so that every source line and variable is
visible.

| Command | Short | Does |
|---|---|---|
| `run` | `r` | start the program (add arguments after it) |
| `break f` / `break file.c:17` | `b` | stop when `f` is called / when line 17 is reached |
| `next` | `n` | run one line, stepping *over* calls |
| `step` | `s` | run one line, stepping *into* calls |
| `finish` | | run until the current function returns, and show its value |
| `continue` | `c` | run until the next breakpoint |
| `print expr` | `p` | evaluate and print any C expression |
| `backtrace` | `bt` | list the chain of calls that led here |
| `up` / `down` | | move between the frames of the backtrace |
| `info locals` | | print all local variables of the current frame |
| `watch expr` | | stop whenever `expr` changes |

:::example Finding a crash with gdb
**Problem.** This program counts the vowels in some names, looked up by id, and crashes.

```c
#include <stdio.h>
#include <string.h>

const char *names[] = {"ada", "grace", "alan"};

const char *lookup(int id)
{
    if (id >= 0 && id < 3) {
        return names[id];
    }
    return NULL;                          /* unknown id */
}

int count_vowels(const char *s)
{
    int n = 0;
    for (size_t i = 0; s[i] != '\0'; i++) {
        if (strchr("aeiou", s[i]) != NULL) {
            n++;
        }
    }
    return n;
}

int main(void)
{
    int ids[] = {0, 2, 3, 1};
    int total = 0;
    for (int k = 0; k < 4; k++) {
        total += count_vowels(lookup(ids[k]));
    }
    printf("total vowels: %d\n", total);
    return 0;
}
```

```text
$ ./vowels
Segmentation fault
```

**Plan.** Run it under gdb, let it crash, then ask: where (`bt`), with what values
(`print`), and called from where (`up`)?

**Solution.**

1. `gcc -std=c11 -Wall -Wextra -g -O0 -o vowels vowels.c`, then `gdb ./vowels` and `run`:

```text
(gdb) run
Program received signal SIGSEGV, Segmentation fault.
0x000055555555521d in count_vowels (s=0x0) at vowels.c:17
17	    for (size_t i = 0; s[i] != '\0'; i++) {
```

   gdb names the function, the arguments and the line. `s=0x0` is already the answer to
   "why": the loop reads `s[0]` through a null pointer.

2. Who passed `NULL`? The backtrace shows the call chain, innermost first:

```text
(gdb) bt
#0  0x000055555555521d in count_vowels (s=0x0) at vowels.c:17
#1  0x0000555555555288 in main () at vowels.c:30
(gdb) print s
$1 = 0x0
```

3. Move up to `main`'s frame and inspect it:

```text
(gdb) up
#1  0x0000555555555288 in main () at vowels.c:30
30	        total += count_vowels(lookup(ids[k]));
(gdb) print k
$2 = 2
(gdb) print ids[k]
$3 = 3
(gdb) info locals
k = 2
ids = {0, 2, 3, 1}
total = 4
```

4. Diagnosis: on the third iteration the id is 3, which `lookup` does not know, so it
   returned `NULL`, and `main` passed that straight on. `total` is 4 because "ada" and "alan"
   have two vowels each. The fix belongs in `main`: check `lookup`'s result before using it
   (and perhaps report the unknown id), since `NULL` is part of `lookup`'s contract.

**Check.** Breakpoints let you watch the program work before it fails. Stopping at
`count_vowels` and stepping through the first call:

```text
(gdb) break count_vowels
Breakpoint 1 at 0x11d1: file vowels.c, line 16.
(gdb) run
Breakpoint 1, count_vowels (s=0x555555556004 "ada") at vowels.c:16
16	    int n = 0;
(gdb) print s
$1 = 0x555555556004 "ada"
(gdb) next
17	    for (size_t i = 0; s[i] != '\0'; i++) {
(gdb) next
18	        if (strchr("aeiou", s[i]) != NULL) {
(gdb) next
19	            n++;
(gdb) print n
$2 = 0
(gdb) finish
Run till exit from #0  count_vowels (s=0x555555556004 "ada") at vowels.c:19
0x0000555555555288 in main () at vowels.c:30
30	        total += count_vowels(lookup(ids[k]));
Value returned is $3 = 2
(gdb) continue
Breakpoint 1, count_vowels (s=0x55555555600e "alan") at vowels.c:16
```

The first call returned 2 for "ada", as expected; the next call is for "alan" (id 2), and
the one after would be the null pointer. A crash in a library function, such as `strlen` or
`free`, is investigated the same way: `bt`, then `up` until you reach *your* code.
:::

## Sanitizers and Valgrind

gdb tells you where a program crashed. Many memory bugs do not crash, or crash far from the
real mistake. For those, use tools that check every access as the program runs:

| Tool | How to use | Finds | Cost |
|---|---|---|---|
| **AddressSanitizer** (ASan) | compile and link with `-fsanitize=address -g` | out-of-bounds on stack, heap and globals; use after free; double free; leaks (via LeakSanitizer) | about 2× slower, more memory |
| **UndefinedBehaviorSanitizer** (UBSan) | `-fsanitize=undefined -g` | signed overflow, bad shifts, misaligned or null pointer use, and more (lesson 8) | small |
| **Valgrind** (Memcheck) | `valgrind --leak-check=full ./prog` on an ordinary `-g` build | heap errors, leaks, reads of uninitialised memory | 10 to 50× slower, no recompiling |
| **gdb** | `gdb ./prog` | where a crash happens; the program's state | interactive |

ASan and UBSan can be combined (`-fsanitize=address,undefined`), but ASan and Valgrind cannot
be used on the same run. A sound habit: build and run all your tests with sanitizers during
development, run Valgrind before a release, and use gdb when something crashes or behaves
oddly. Every report these tools print is a real bug, even if the program's output looked
fine. The project for this module asks for exactly this discipline.

:::warning Common mistakes with building and debugging
1. **Macro arguments without brackets**, and side effects in macro arguments (`MAX(i++, j)`).
   Bracket every parameter and the whole body, or use a `static inline` function.
2. **Definitions in headers.** A global variable or a non-`static` function body in a header
   that two files include gives "multiple definition". Headers declare; one `.c` file
   defines.
3. **Forgetting a file or library when linking.** "undefined reference" means no definition
   was linked in, not that a header is missing. Add the `.o` file or the `-l` option; put `-l`
   options after the files that need them.
4. **No include guard**, so a header included twice redefines its types.
5. **Debugging an optimised build.** At `-O2`, variables are kept in registers or removed and
   lines are reordered, so gdb shows `<optimized out>` and jumps around. Debug at `-O0 -g`.
6. **Ignoring warnings.** Compile with `-Wall -Wextra` and fix every warning; most are bugs.
7. **Missing prerequisites in a Makefile**, especially headers, so changes are not rebuilt.
   When in doubt, `make clean && make`.
:::

:::quiz Quick check
- q: "`gcc main.c` fails with `undefined reference to 'parse_args'`. Which is the most likely cause?"
  options: ["`main.c` does not include the header that declares `parse_args`", "The file that defines `parse_args` was not compiled and linked in", "`parse_args` has a syntax error", "The program crashed when calling `parse_args`"]
  answer: B
  solution: |
    1. "undefined reference" comes from the linker (stage 4): the code compiled, so the name was known (declared).
    2. The linker found no *definition* of `parse_args` in any object file or library: **B**, typically a missing `other.c` on the command line.
    3. A would give a compile-time warning or error about an implicit declaration, C would be a compile error, and D happens at run time, after linking.
- q: "With `#define DOUBLE(x) x + x`, what is `3 * DOUBLE(2)`?"
  options: ["12", "8", "10", "An error"]
  answer: B
  solution: |
    1. The preprocessor pastes text: `3 * DOUBLE(2)` becomes `3 * 2 + 2`.
    2. Multiplication first: `6 + 2 = 8`, so **B**.
    3. 12 is what a function would give; `#define DOUBLE(x) ((x) + (x))` fixes it.
- q: "Which belong in a header file shared by several `.c` files? Select all that apply."
  type: multi
  options: ["`double mean(const double *xs, size_t n);`", "`int counter = 0;`", "`extern int counter;`", "`typedef struct { int *data; size_t len, cap; } IntVec;`"]
  answer: [A, C, D]
  solution: |
    1. A is a prototype, a declaration: fine to repeat in every file.
    2. B is a *definition* with storage; in a header included by two files it causes "multiple definition".
    3. C declares the variable without defining it: correct for a header, with `int counter = 0;` in one `.c` file.
    4. D defines a type, which is not a linker symbol; with an include guard it is fine in a header.
- q: "gdb stops with `count_vowels (s=0x0) at vowels.c:17`. Which command shows which function called `count_vowels`?"
  options: ["`next`", "`backtrace`", "`print s`", "`finish`"]
  answer: B
  solution: |
    1. `backtrace` (`bt`) lists the chain of active calls, innermost first, so frame #1 is the caller: **B**.
    2. `next` would try to run the faulting line again; `print s` shows only the argument; `finish` runs to the end of the function, which cannot happen after a crash.
:::

## Exercises

:::exercise [easy] Which stage complains?
For each message, say which stage produced it (preprocessor, compiler, linker, or the
running program) and what it most likely means.

1. `fatal error: stat.h: No such file or directory`
2. `error: expected ';' before 'return'`
3. `undefined reference to 'vec_push'`
4. `Segmentation fault (core dumped)`
5. `multiple definition of 'table_size'`
6. `warning: implicit declaration of function 'strdup'`
7. `free(): double free detected in tcache 2`

:::solution
1. **Preprocessor**: the `#include`d file does not exist (here, probably a typo for
   `stats.h`), or its directory is not on the search path (add `-I dir`).
2. **Compiler**: a syntax error; the previous statement is missing its semicolon.
3. **Linker**: `vec_push` was declared and called, but no object file or library defining it
   was linked in, or its name is misspelt in the definition.
4. **Running program**: it accessed memory it may not (often a null or dangling pointer).
   Run it under gdb or with `-fsanitize=address`.
5. **Linker**: two object files both define `table_size`, usually because a header contains
   a definition instead of an `extern` declaration.
6. **Compiler**: the function was called with no prototype in sight. Here `strdup` is a
   POSIX function, and under `-std=c11` `<string.h>` does not declare it unless you define
   `_POSIX_C_SOURCE 200809L` before including it (C23 added `strdup` to the standard).
7. **Running program**, detected by the C library's allocator: a block was freed twice.
:::
:::

:::exercise [easy] Does make rebuild it?
make rebuilds a target if it does not exist or if any prerequisite is newer than it. Write
`needs_rebuild(target, prereqs, mtime)`, where `mtime` is a dictionary from file name to
modification time (a number); a file missing from the dictionary does not exist.

```python starter
def needs_rebuild(target, prereqs, mtime):
    pass
```

```python tests
m = {"main.c": 10, "stats.h": 5, "main.o": 12}
assert needs_rebuild("main.o", ["main.c", "stats.h"], m) is False
m["stats.h"] = 15
assert needs_rebuild("main.o", ["main.c", "stats.h"], m) is True, "header is newer"
assert needs_rebuild("stats", ["main.o"], m) is True, "target missing"
assert needs_rebuild("main.o", [], {"main.o": 1}) is False
m2 = {"a.c": 7, "a.o": 7}
assert needs_rebuild("a.o", ["a.c"], m2) is False, "equal times: up to date"
```

:::solution
```python
def needs_rebuild(target, prereqs, mtime):
    if target not in mtime:
        return True
    return any(mtime.get(p, float("inf")) > mtime[target] for p in prereqs)
```
This is the heart of make: compare timestamps. A missing prerequisite is treated as
"infinitely new" here; real make would first try to build it from another rule, and stop
with "No rule to make target" if it cannot. Because make relies only on times, copying files
around in ways that change times, or a clock that goes backwards, can confuse it; `make
clean` is the cure.
:::
:::

:::exercise [medium] A model linker
Write `link(objects, libraries)`. `objects` is a list of `(name, defines, uses)` tuples,
where `defines` and `uses` are sets of symbol names. `libraries` is a list of sets of symbols
each library defines. Return a dictionary mapping each symbol defined in an object file to
the object's name. Raise `ValueError` with a message containing:

* ``"multiple definition of `X'"`` if two object files define the same symbol `X`
  (check objects in order and report the first duplicate found);
* ``"undefined reference to `X'"`` if some object uses `X` and neither an object file nor a
  library defines it (report the alphabetically first such symbol).

A symbol defined in both an object file and a library is fine: the object file wins.

```python starter
def link(objects, libraries):
    pass
```

```python tests
main = ("main.o", {"main"}, {"mean", "variance", "printf", "sqrt"})
stats = ("stats.o", {"mean", "variance"}, set())
libc, libm = {"printf", "malloc"}, {"sqrt"}
assert link([main, stats], [libc, libm]) == {"main": "main.o", "mean": "stats.o", "variance": "stats.o"}
try:
    link([main], [libc, libm]); assert False
except ValueError as e:
    assert "undefined reference to `mean'" in str(e), str(e)
try:
    link([main, stats], [libc]); assert False
except ValueError as e:
    assert "undefined reference to `sqrt'" in str(e)
try:
    link([main, stats, ("extra.o", {"mean"}, set())], [libc, libm]); assert False
except ValueError as e:
    assert "multiple definition of `mean'" in str(e)
mine = ("mymalloc.o", {"malloc"}, set())
assert link([mine], [libc])["malloc"] == "mymalloc.o", "objects override libraries"
```

:::hint
First loop over the objects, building the dictionary and raising on a repeat. Then form the
set of every symbol available (objects plus all libraries) and compare it with the union of
all `uses`; `sorted` gives you the first missing name.
:::

:::solution
```python
def link(objects, libraries):
    owner = {}
    for name, defines, uses in objects:
        for sym in sorted(defines):
            if sym in owner:
                raise ValueError(f"{name}: multiple definition of `{sym}'; first defined in {owner[sym]}")
            owner[sym] = name
    available = set(owner)
    for lib in libraries:
        available |= lib
    needed = set()
    for name, defines, uses in objects:
        needed |= uses
    missing = sorted(needed - available)
    if missing:
        raise ValueError(f"undefined reference to `{missing[0]}'")
    return owner
```
The two phases mirror the real linker's work: collect every definition into a symbol table,
then resolve each use against it. Objects overriding libraries is real too, and is how tools
replace `malloc` with a debugging version (Valgrind does something similar at run time). The
real linker then **relocates**: it decides where each section goes in memory and patches every
call and address in the machine code, which our model skips.
:::
:::

:::exercise [medium] Expanding object-like macros
Write `expand(text, macros)`, which replaces every identifier in `text` that names a macro
(a key of the dictionary `macros`) by its body, then **rescans** the result for more macros,
as the C preprocessor does. To prevent infinite loops, a macro is never expanded again inside
its own expansion. Identifiers are maximal runs matching `[A-Za-z_][A-Za-z0-9_]*`; leave
everything else, including spaces, unchanged. (Ignore string literals.)

```python starter
import re

def expand(text, macros):
    pass
```

```python tests
m = {"N": "10", "SIZE": "(N * 4)", "AREA": "SIZE * SIZE"}
assert expand("int a[N];", m) == "int a[10];"
assert expand("x = SIZE + NN;", m) == "x = (10 * 4) + NN;", "NN is a different identifier"
assert expand("AREA", m) == "(10 * 4) * (10 * 4)"
assert expand("foo(N)", {"N": "N + 1"}) == "foo(N + 1)", "no self-expansion"
assert expand("A", {"A": "B", "B": "A"}) == "A", "A -> B -> A stops"
assert expand("count_N = N_count;", m) == "count_N = N_count;"
```

:::hint
Use `re.sub` with a function as the replacement. Write a recursive helper
`expand_with(text, active)`, where `active` is the set of macros currently being expanded: an
identifier that is a macro *not* in `active` is replaced by `expand_with(body, active | {name})`.
:::

:::solution
```python
import re

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

def expand(text, macros):
    def expand_with(text, active):
        def replace(match):
            name = match.group(0)
            if name in macros and name not in active:
                return expand_with(macros[name], active | {name})
            return name
        return IDENT.sub(replace, text)
    return expand_with(text, frozenset())
```
Matching whole identifiers is why `NN` and `N_count` are untouched: the preprocessor works on
**tokens**, not on characters. Rescanning lets one macro use another (`AREA` uses `SIZE`, which
uses `N`), and the "no re-expansion inside itself" rule, from the C standard, is what makes
`#define N N + 1` harmless rather than an infinite loop. Notice how `AREA` became
`(10 * 4) * (10 * 4)`: macros are pure text, computed by the compiler later, which is why the
brackets in `SIZE` matter.
:::
:::

:::exercise [hard] Function-like macros
Write `expand_call(text, name, params, body)`, which expands every call `name(...)` in
`text` of a single function-like macro. Arguments are separated by top-level commas, and an
argument may itself contain brackets and commas inside them (`MAX(f(a, b), c)` has two
arguments). Strip spaces around each argument, then replace each parameter identifier in the
body by its argument text. Do not rescan the result. Use it to show how `SQUARE_BAD` goes
wrong.

```python starter
import re

def expand_call(text, name, params, body):
    pass
```

```python tests
SQ_BAD = ("SQUARE_BAD", ["x"], "x * x")
SQ = ("SQUARE", ["x"], "((x) * (x))")
MAX = ("MAX", ["a", "b"], "((a) > (b) ? (a) : (b))")
assert expand_call("y = SQUARE_BAD(n + 1);", *SQ_BAD) == "y = n + 1 * n + 1;"
assert expand_call("y = SQUARE(n + 1);", *SQ) == "y = ((n + 1) * (n + 1));"
assert expand_call("100 / SQUARE_BAD(5)", *SQ_BAD) == "100 / 5 * 5"
assert expand_call("m = MAX(i++, 0);", *MAX) == "m = ((i++) > (0) ? (i++) : (0));"
assert expand_call("MAX(f(a, b), c)", *MAX) == "((f(a, b)) > (c) ? (f(a, b)) : (c))"
assert expand_call("MAX( x , y ) + MAX(1,2)", *MAX) == "((x) > (y) ? (x) : (y)) + ((1) > (2) ? (1) : (2))"
assert expand_call("SQUARES(3) and SQUARE", *SQ) == "SQUARES(3) and SQUARE", "only whole-name calls"
assert eval(expand_call("SQUARE_BAD(3 + 1)", *SQ_BAD)) == 7 and eval(expand_call("SQUARE(3 + 1)", *SQ)) == 16
```

:::hint
Scan with an index. When you find `name` as a whole identifier followed by `(` (after
optional spaces), walk forward counting bracket depth: a `,` at depth 1 ends an argument, and
the `)` that brings depth back to 0 ends the call. Then substitute parameters into the body
with `re.sub` on identifiers.
:::

:::solution
```python
import re

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

def expand_call(text, name, params, body):
    out, i = [], 0
    while True:
        m = IDENT.search(text, i)
        if m is None:
            out.append(text[i:])
            return "".join(out)
        j = m.end()
        while j < len(text) and text[j] == " ":
            j += 1
        if m.group(0) != name or j >= len(text) or text[j] != "(":
            out.append(text[i:m.end()])            # not a call: copy and move on
            i = m.end()
            continue
        args, depth, start, k = [], 0, j + 1, j     # split arguments at top-level commas
        while True:
            c = text[k]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    args.append(text[start:k].strip())
                    break
            elif c == "," and depth == 1:
                args.append(text[start:k].strip())
                start = k + 1
            k += 1
        binding = dict(zip(params, args))
        out.append(text[i:m.start()])
        out.append(IDENT.sub(lambda p: binding.get(p.group(0), p.group(0)), body))
        i = k + 1
```
Counting bracket depth is exactly what the real preprocessor does to find a macro's
arguments, which is why `MAX(f(a, b), c)` has two arguments, not three. (One quirk: a comma
inside *square* or *curly* brackets is not protected, so `MAX(a[1,2], b)` would split. The
real preprocessor has the same rule.) The substitution is pure text: `x * x` with
`x = n + 1` gives `n + 1 * n + 1`, which Python's `eval` confirms is 7, not 16. And `MAX`'s
body mentions `a` twice, so `i++` appears twice. This is why C programmers bracket every
parameter and the whole body, and why the course recommends functions.
:::
:::

:::exercise [hard] What would make do?
Write `build_order(rules, mtime)`. `rules` maps each target to its list of prerequisites;
files with no rule are source files. Starting from the first target in `rules` (the default
goal), work out which targets make would rebuild, in the order it would rebuild them: first
bring each prerequisite up to date (in the order listed, depth first), then rebuild the target
if it is missing, older than a prerequisite, or if any prerequisite was itself rebuilt. Assume
each rebuild sets the target's time to `max(all times) + 1`, updating `mtime`. Return the list
of rebuilt targets.

```python starter
def build_order(rules, mtime):
    pass
```

```python tests
rules = {
    "stats":   ["main.o", "stats.o"],
    "main.o":  ["main.c", "stats.h"],
    "stats.o": ["stats.c", "stats.h"],
}
fresh = {"main.c": 1, "stats.c": 1, "stats.h": 1}
assert build_order(rules, dict(fresh)) == ["main.o", "stats.o", "stats"]
done = {"main.c": 1, "stats.c": 1, "stats.h": 1, "main.o": 2, "stats.o": 2, "stats": 3}
assert build_order(rules, dict(done)) == []
assert build_order(rules, dict(done, **{"stats.c": 5})) == ["stats.o", "stats"]
assert build_order(rules, dict(done, **{"stats.h": 5})) == ["main.o", "stats.o", "stats"]
chain = {"app": ["lib.a"], "lib.a": ["x.o"], "x.o": ["x.c"]}
assert build_order(chain, {"x.c": 9, "x.o": 1, "lib.a": 10, "app": 11}) == ["x.o", "lib.a", "app"]
```

:::hint
Write a recursive `make(target)` that returns whether it rebuilt the target. Keep a set of
targets already visited, because `stats.h` (or a shared object file) can be reached along
several paths and must only be considered once.
:::

:::solution
```python
def build_order(rules, mtime):
    rebuilt, visited = [], set()

    def make(target):
        if target in visited:
            return target in rebuilt
        visited.add(target)
        if target not in rules:                      # a source file
            return False
        changed = False
        for p in rules[target]:
            changed |= make(p)                        # depth first
        stale = target not in mtime or any(mtime.get(p, 0) > mtime[target] for p in rules[target])
        if changed or stale:
            mtime[target] = max(mtime.values(), default=0) + 1
            rebuilt.append(target)
            return True
        return False

    make(next(iter(rules)))
    return rebuilt
```
The prerequisites form a **directed acyclic graph**, and make visits it depth first, which
produces a **topological order**: everything is built after the things it depends on. The
last test shows why a rebuilt prerequisite forces a rebuild even when timestamps look fine:
`lib.a` (time 10) was newer than the old `x.o` (time 1), but `x.o` was rebuilt from the newer
`x.c`, so `lib.a` must be too. In real make, the rebuilt file simply gets a newer time and the
timestamp rule catches it; our explicit `changed` flag gives the same result. Real make can
also run independent rebuilds in parallel (`make -j8`), since `main.o` and `stats.o` do not
depend on each other.
:::
:::

:::summary
- `gcc` runs four stages: **preprocess** (`-E`: includes, macros), **compile** (`-S`: C to assembly), **assemble** (`-c`: object files with symbols, seen with `nm`) and **link** (combine objects and libraries, resolving every symbol).
- Macros are text substitution: bracket every parameter and the whole body, never pass side effects, and prefer `static inline` functions and `enum` constants. `#ifdef` and `-D` compile code in or out.
- Headers hold declarations (prototypes, types, `extern` variables) and an **include guard**; exactly one `.c` file holds each definition. `static` makes a name private to its file.
- **"undefined reference"** = no definition linked in (missing `.o`, `-l` library or misspelling); **"multiple definition"** = defined in more than one object file.
- make rebuilds targets older than their prerequisites; list headers as prerequisites. Always compile with `-std=c11 -Wall -Wextra -g` and fix every warning.
- gdb: `run`, `bt`, `up`, `print`, `break`, `next`, `step`, `finish`. Debug at `-O0 -g`.
- AddressSanitizer, UBSan and Valgrind find memory errors and undefined behaviour that never crash; run your tests under them.
:::
