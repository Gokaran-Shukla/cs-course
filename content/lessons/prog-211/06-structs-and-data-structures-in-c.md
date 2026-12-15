---
title: "Structs and data structures in C"
minutes: 80
objectives:
  - "Define structs, initialise them, and access members with `.` and `->`"
  - "Explain how alignment and padding decide a struct's size, and order members to reduce it"
  - "Sort and process arrays of structs, using `qsort` with a comparison function"
  - "Build, traverse and free a linked list of heap-allocated nodes"
  - "Use enums and tagged unions to store one of several kinds of value"
---

In Python you would describe a student as an object, or a dictionary such as
`{"name": "Ada", "year": 3, "mark": 88.0}`, and a list of students as a list of those. C
has no classes and no dictionaries. It has one tool for grouping values, the **struct**, and
from structs, pointers and `malloc` you build every data structure you have ever used:
lists, stacks, trees, hash maps, and the objects inside Python itself (every Python object
is a C struct called `PyObject` underneath). This lesson shows how structs are laid out in
memory, why `sizeof` a struct is often bigger than the sum of its parts, and how to link
structs together into a data structure that grows and shrinks.

## Grouping values with struct

A **struct** is a type made of named **members** (also called fields), stored one after
another in memory. You define the type once and then declare variables of it:

```c
#include <stdio.h>
#include <math.h>

struct point {
    double x;
    double y;
};

double distance(struct point a, struct point b)
{
    double dx = a.x - b.x, dy = a.y - b.y;
    return sqrt(dx * dx + dy * dy);
}

void move_by(struct point *p, double dx, double dy)
{
    p->x += dx;          /* p->x means (*p).x */
    p->y += dy;
}

int main(void)
{
    struct point origin = {0.0, 0.0};
    struct point q = {.x = 3.0, .y = 4.0};   /* designated initialiser */
    printf("distance = %.1f\n", distance(origin, q));

    struct point r = q;                       /* copies both fields */
    move_by(&r, 1.0, 1.0);
    printf("q = (%.1f, %.1f), r = (%.1f, %.1f)\n", q.x, q.y, r.x, r.y);
    printf("sizeof(struct point) = %zu\n", sizeof(struct point));
    return 0;
}
```

```text
distance = 5.0
q = (3.0, 4.0), r = (4.0, 5.0)
sizeof(struct point) = 16
```

(Compile with `gcc -std=c11 -Wall -Wextra point.c -lm`; the `-lm` links the maths library
that provides `sqrt`, which lesson 7 explains.) Points to notice:

* The type's name is `struct point`, both words. The `.` operator selects a member: `q.x`.
* An initialiser lists members in order, `{0.0, 0.0}`, or by name with a **designated
  initialiser**, `{.x = 3.0, .y = 4.0}`. Members you leave out are set to zero.
* Structs, unlike arrays, can be **assigned and passed by value**: `r = q` copies all the
  bytes, and `distance` receives copies. Changing `r` did not change `q`. This is very
  different from Python, where `r = q` makes two names for one object.
* To let a function change a struct, pass a pointer to it, as lesson 3 taught. The member of
  a struct you reach through a pointer is `(*p).x`, and that is so common that C has the
  **arrow operator**: `p->x` means exactly `(*p).x`.

Rule of thumb: `.` when you have the struct, `->` when you have a pointer to it.

**typedef** gives a type a second name. `typedef struct point Point;` lets you write `Point`
instead of `struct point`, and you can combine it with the definition:

```c
typedef struct {
    char name[16];
    int year;
    double mark;
} Student;
```

Passing a struct by value copies all of it, which is fine for a 16-byte point but wasteful
for a large struct. The usual habit is to pass `const Student *` to functions that only read
and `Student *` to functions that modify; both cost one 8-byte pointer.

## Alignment and padding

Processors read memory fastest, and some can only read it at all, when a value of size $k$
sits at an address that is a multiple of $k$. A type's required address multiple is its
**alignment**: 1 for `char`, 4 for `int`, 8 for `double` and pointers on x86-64. To honour
every member's alignment, the compiler inserts unused **padding** bytes inside and at the end
of a struct. `offsetof` from `<stddef.h>` reveals where each member really is:

```c
#include <stdio.h>
#include <stddef.h>

struct bad {
    char tag;        /* 1 byte  */
    double value;    /* 8 bytes */
    char flag;       /* 1 byte  */
};

struct good {
    double value;
    char tag;
    char flag;
};

int main(void)
{
    printf("struct bad:  size %2zu, tag at %zu, value at %zu, flag at %zu\n",
           sizeof(struct bad), offsetof(struct bad, tag),
           offsetof(struct bad, value), offsetof(struct bad, flag));
    printf("struct good: size %2zu, value at %zu, tag at %zu, flag at %zu\n",
           sizeof(struct good), offsetof(struct good, value),
           offsetof(struct good, tag), offsetof(struct good, flag));
    printf("_Alignof(char) = %zu, _Alignof(int) = %zu, _Alignof(double) = %zu\n",
           _Alignof(char), _Alignof(int), _Alignof(double));
    return 0;
}
```

```text
struct bad:  size 24, tag at 0, value at 8, flag at 16
struct good: size 16, value at 0, tag at 8, flag at 9
_Alignof(char) = 1, _Alignof(int) = 4, _Alignof(double) = 8
```

The same three members take 24 bytes in one order and 16 in the other:

```text
struct bad   0    1                   8                       16   17                  24
            ┌────┬───────────────────┬───────────────────────┬────┬───────────────────┐
            │tag │ padding (7)       │ value (8)             │flag│ padding (7)       │
            └────┴───────────────────┴───────────────────────┴────┴───────────────────┘
struct good  0                       8    9    10                  16
            ┌───────────────────────┬────┬────┬───────────────────┐
            │ value (8)             │tag │flag│ padding (6)       │
            └───────────────────────┴────┴────┴───────────────────┘
```

The rules the compiler follows (on all mainstream platforms) are:

1. Place each member at the next offset that is a multiple of its alignment.
2. The struct's own alignment is the largest alignment of its members.
3. Round the total size up to a multiple of the struct's alignment, so that in an *array* of
   structs every element's members are aligned too. That is the padding at the end.

C never reorders members for you: they stay in the order you wrote them. Ordering members
from largest alignment to smallest minimises the padding. It matters when you store millions
of structs, and it explains surprises such as `sizeof(Student)` above being 32, not
$16 + 4 + 8 = 28$: four bytes of padding after `year` put `mark` at offset 24.

Python's `struct` module computes native C layouts too (`"@"` means native alignment, and a
trailing `"0d"` asks for padding to a `double` boundary):

```python run
import struct

print("struct bad :", struct.calcsize("@cdc0d"), "bytes")   # char, double, char
print("struct good:", struct.calcsize("@dcc0d"), "bytes")   # double, char, char
print("Student    :", struct.calcsize("@16sid0d"), "bytes") # char[16], int, double
```

## Arrays of structs

An array of structs stores whole structs one after another, which makes it the standard way
to keep a table of records in C. The standard library's `qsort` can sort any array, because
you tell it the element size and give it a **comparison function**: a function that receives
pointers to two elements (as `const void *`) and returns a negative number, zero or a
positive number. It plays the role of the `__lt__` special method from prog-114, except that one call answers "less, equal or greater".

:::example Sorting a table of students
**Problem.** Sort students by mark, highest first, breaking ties alphabetically, and print
the table with the average.

**Plan.** Keep the students in an array of `Student`. Write a comparison function that
converts its `void *` arguments back to `const Student *` and compares marks, then names.
Pass the array, the count, the element size and the function to `qsort`.

**Solution.**

1. The comparison returns 1 when `a` should come *after* `b` (its mark is lower), -1 when
   before, and falls back to `strcmp` on the names for equal marks.
2. `qsort(cohort, n, sizeof cohort[0], by_mark_desc)` sorts in place. Passing a function's
   name passes a **function pointer**: `qsort` calls our function whenever it needs to
   compare two elements.
3. Loop over the sorted array, printing and summing.

```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char name[16];
    int year;
    double mark;
} Student;

/* qsort comparison: negative, zero or positive, like Python's old cmp functions */
static int by_mark_desc(const void *pa, const void *pb)
{
    const Student *a = pa, *b = pb;
    if (a->mark < b->mark) return 1;
    if (a->mark > b->mark) return -1;
    return strcmp(a->name, b->name);      /* tie: alphabetical */
}

int main(void)
{
    Student cohort[] = {
        {"Grace", 2, 71.5},
        {"Alan", 1, 64.0},
        {"Ada", 3, 88.0},
        {"Edsger", 2, 71.5},
    };
    size_t n = sizeof cohort / sizeof cohort[0];

    qsort(cohort, n, sizeof cohort[0], by_mark_desc);

    double total = 0;
    for (size_t i = 0; i < n; i++) {
        printf("%zu. %-7s year %d  %5.1f\n", i + 1, cohort[i].name, cohort[i].year, cohort[i].mark);
        total += cohort[i].mark;
    }
    printf("average %.2f; sizeof(Student) = %zu, whole array %zu bytes\n",
           total / n, sizeof(Student), sizeof cohort);
    return 0;
}
```

```text
1. Ada     year 3   88.0
2. Edsger  year 2   71.5
3. Grace   year 2   71.5
4. Alan    year 1   64.0
average 73.75; sizeof(Student) = 32, whole array 128 bytes
```

**Check.** The two 71.5 marks are ordered Edsger, Grace, alphabetically. The average is
$(88 + 71.5 + 71.5 + 64) / 4 = 73.75$. Do not write the comparison as
`return (int)(b->mark - a->mark);`: the difference 0.5 truncates to 0, so 71.5 and 71.0 would
compare as equal. For integers, `a - b` can overflow; compare with `<` and `>` instead.
(`static` before the function makes its name private to this file; lesson 7 explains.)
:::

## Linked lists: structs that point to structs

A struct may contain a pointer to its own type. That one feature gives you **linked data
structures**, where each element, called a **node**, is a separate heap block that records
where the next one is:

```text
 list ──► ┌────┬───┐    ┌────┬───┐    ┌────┬────┐
          │ 30 │ ●─┼──► │ 20 │ ●─┼──► │ 10 │NULL│
          └────┴───┘    └────┴───┘    └────┴────┘
          value next
```

A **singly linked list** is a pointer to the first node (the **head**); the empty list is
`NULL`. Compared with a dynamic array, inserting or removing at the front, or next to a node
you already hold, costs $O(1)$ with no copying, and nodes never move, so pointers to them stay
valid. The price is $O(n)$ access to the $i$-th element, 8 extra bytes per node for the
pointer, and a separate allocation per node scattered around the heap, which the cache
dislikes.

:::example A linked list of ints
**Problem.** Implement a list with `push_front`, `print_list`, `remove_value` and
`free_list`, and check it under Valgrind.

**Plan.** `push_front` mallocs a node whose `next` is the old head and returns the new head.
To remove a node from the middle, we must change the `next` member of the node *before* it,
or the head itself if it is the first node. A neat way to handle both cases with one loop is a
pointer to the link we may need to change: a `Node **` (lesson 3's pointer to a pointer).

**Solution.**

1. `typedef struct Node {...} Node;`: the struct needs a tag name (`struct Node`) so that it
   can mention its own type inside.
2. `remove_value` walks `link` along the chain: first it points at the caller's head pointer,
   then at each node's `next` member. When `*link` is the node to delete, `*link = dead->next`
   unhooks it, whichever link that was.
3. `free_list` must read `head->next` **before** freeing `head`: afterwards it would be a use
   after free.

```c
#include <stdio.h>
#include <stdlib.h>

typedef struct Node {
    int value;
    struct Node *next;           /* the struct refers to its own type */
} Node;

/* Put a new node at the front. Returns the new head, or NULL if out of memory
   (in which case the old list is unchanged). */
Node *push_front(Node *head, int value)
{
    Node *n = malloc(sizeof *n);
    if (n == NULL) {
        return NULL;
    }
    n->value = value;
    n->next = head;
    return n;
}

void print_list(const Node *head)
{
    for (const Node *p = head; p != NULL; p = p->next) {
        printf("%d -> ", p->value);
    }
    printf("NULL\n");
}

/* Remove the first node holding value; returns 1 if one was removed. */
int remove_value(Node **link, int value)
{
    while (*link != NULL) {
        if ((*link)->value == value) {
            Node *dead = *link;
            *link = dead->next;          /* unhook it from the chain */
            free(dead);
            return 1;
        }
        link = &(*link)->next;           /* step to the next link */
    }
    return 0;
}

void free_list(Node *head)
{
    while (head != NULL) {
        Node *next = head->next;         /* read next BEFORE freeing */
        free(head);
        head = next;
    }
}

int main(void)
{
    Node *list = NULL;                   /* the empty list */
    for (int i = 1; i <= 4; i++) {
        Node *h = push_front(list, i * 10);
        if (h == NULL) {
            free_list(list);
            return 1;
        }
        list = h;
    }
    print_list(list);
    remove_value(&list, 40);             /* the head */
    remove_value(&list, 20);             /* a middle node */
    print_list(list);
    printf("sizeof(Node) = %zu\n", sizeof(Node));
    free_list(list);
    return 0;
}
```

```text
40 -> 30 -> 20 -> 10 -> NULL
30 -> 10 -> NULL
sizeof(Node) = 16
```

**Check.** Pushing 10, 20, 30, 40 at the front gives them in reverse order. Removing 40
changed `list` itself (through `&list`), and removing 20 changed the `next` of the 30-node.
A `Node` is 16 bytes: a 4-byte `int`, 4 bytes of padding, an 8-byte pointer. Valgrind:
`total heap usage: 5 allocs, 5 frees` (four nodes and `printf`'s buffer), "All heap blocks
were freed". Python's `collections.deque` is built from linked blocks of this kind, while
`list` is a dynamic array.
:::

**Data structures as modules.** In real C code a data structure comes with a family of
functions that are the only code allowed to touch its members, the C version of a class's
methods. A dynamic array, for instance, is a struct holding the pointer, the length and the
capacity from lesson 5:

```c
typedef struct {
    int *data;
    size_t len;
    size_t cap;
} IntVec;

void vec_init(IntVec *v);              /* empty vector, no allocation yet     */
int  vec_push(IntVec *v, int x);       /* 0 on success, -1 if out of memory   */
void vec_free(IntVec *v);              /* release data; v can be reused        */
```

Each function takes a pointer to the struct, so it can update `len` and `cap`. The naming
pattern (`vec_init`, `vec_push`, `vec_free`) stands in for the namespaces C lacks. This is
the shape of this module's project.

## Enums and tagged unions

An **enum** defines named integer constants, which makes code that deals with a fixed set of
cases readable:

```c
enum kind { KIND_INT, KIND_REAL, KIND_TEXT };   /* 0, 1, 2 */
```

A **union** looks like a struct, but all its members share the *same* memory, so it is as big
as its largest member and holds only one of them at a time. Combined with an enum that
records which member is currently valid, it makes a **tagged union**: a value that can be
one of several kinds. This is how a dynamically typed language, such as Python, stores its
values in C, and how JSON libraries represent "a number, a string, or ...".

```c
#include <stdio.h>

enum kind { KIND_INT, KIND_REAL, KIND_TEXT };

struct value {
    enum kind kind;              /* the tag: which union member is valid */
    union {
        long i;
        double r;
        const char *s;
    } as;                        /* all three members share the same 8 bytes */
};

void print_value(struct value v)
{
    switch (v.kind) {
    case KIND_INT:  printf("int %ld\n", v.as.i);    break;
    case KIND_REAL: printf("real %g\n", v.as.r);    break;
    case KIND_TEXT: printf("text \"%s\"\n", v.as.s); break;
    }
}

int main(void)
{
    struct value row[] = {
        {KIND_INT,  {.i = 42}},
        {KIND_REAL, {.r = 2.5}},
        {KIND_TEXT, {.s = "hi"}},
    };
    for (int i = 0; i < 3; i++) {
        print_value(row[i]);
    }
    printf("sizeof(struct value) = %zu, sizeof row[0].as = %zu\n",
           sizeof(struct value), sizeof row[0].as);
    printf("KIND_INT=%d KIND_REAL=%d KIND_TEXT=%d\n", KIND_INT, KIND_REAL, KIND_TEXT);
    return 0;
}
```

```text
int 42
real 2.5
text "hi"
sizeof(struct value) = 16, sizeof row[0].as = 8
KIND_INT=0 KIND_REAL=1 KIND_TEXT=2
```

The union costs 8 bytes rather than the 24 that three separate members would need. The price
is discipline: nothing stops you writing `v.as.r` when `kind` says `KIND_INT`, which would
reinterpret the integer's bytes as a `double`. Always check the tag, and keep the `switch`
complete: with `-Wall`, GCC warns when a `switch` on an enum misses one of its values.

:::warning Common mistakes with structs
1. **`.` on a pointer, or `->` on a struct.** `p.x` where `p` is a `Point *` is a compile
   error (GCC helpfully says "'p' is a pointer; did you mean to use '->'?"); so is `q->x` for
   a struct `q` ("invalid type argument of '->'"). Use `->` exactly when the left side is a
   pointer.
2. **Expecting a struct parameter to be shared.** `void grow(Point p)` changes a copy. Pass
   `Point *`.
3. **Forgetting the semicolon after a struct definition.** `struct point { ... }` must end
   with `};`. The error is often reported on the *next* line.
4. **Assuming `sizeof` is the sum of the members.** Padding makes it larger; use `sizeof`
   and `offsetof`, never hand-computed sizes, and never `memcmp` two structs (the padding
   bytes may differ even when every member is equal).
5. **Comparing structs with `==`.** C does not allow it; compare member by member.
6. **Freeing a node and then reading its `next`.** Save `next` first.
7. **Shallow copies.** Assigning a struct that contains a pointer copies the *pointer*, not
   what it points to. Two structs then share one heap block, and freeing both is a double
   free.
:::

:::quiz Quick check
- q: "Given `Point a = {1, 2}; Point *p = &a;`, which expressions are the `y` member of `a`? Select all that apply."
  type: multi
  options: ["`a.y`", "`p->y`", "`(*p).y`", "`*p.y`"]
  answer: [A, B, C]
  solution: |
    1. A selects the member directly from the struct.
    2. B and C are the same thing: `p->y` is defined as `(*p).y`.
    3. D parses as `*(p.y)`, because `.` binds tighter than `*`; `p` is a pointer, so `p.y` is an error.
- q: "On x86-64, what is `sizeof(struct s)` for `struct s { char c; int i; char d; };`?"
  options: ["6", "9", "12", "16"]
  answer: C
  solution: |
    1. `c` at offset 0. `i` needs a multiple of 4, so 3 bytes of padding and `i` at 4 to 7.
    2. `d` at 8. The struct's alignment is 4 (from `int`), so the size rounds up from 9 to **12**.
    3. 6 ignores padding; 9 forgets the final rounding; 16 assumes 8-byte alignment, which no member needs.
- q: "Why does `free_list` save `head->next` in a variable before `free(head)`?"
  options: ["`free` sets `head->next` to NULL", "After `free(head)`, reading `head->next` is a use after free", "To make the loop run in O(1)", "`free` needs the next pointer as an argument"]
  answer: B
  solution: |
    1. Once a block is freed, it no longer belongs to the program; reading any member of it is undefined.
    2. The allocator may already have overwritten those bytes with its own bookkeeping, so the "next" value could be garbage: **B**.
    3. A is false (`free` does not promise anything about the contents); C and D are not how `free` works.
- q: "A `union { long i; double r; char s[12]; }` has which size on x86-64?"
  options: ["12", "16", "28", "8"]
  answer: B
  solution: |
    1. A union is as large as its largest member, here `s` with 12 bytes.
    2. Its alignment is the largest member alignment, 8, so the size rounds up to **16**.
    3. 28 would be a struct (sum of members, plus padding it would actually be 32); 12 forgets the rounding; 8 ignores `s`.
:::

## Exercises

:::exercise [easy] Compute a struct's layout
Write `layout(fields)`, where `fields` is a list of `(name, size, align)` tuples in
declaration order. Return `(offsets, size)`: a dictionary from member name to offset, and
the struct's total size, following the three rules in the lesson.

```python starter
def layout(fields):
    pass
```

```python tests
C, I, D, P = 1, 4, 8, 8   # sizes (= alignments) of char, int, double, pointer
off, size = layout([("tag", C, C), ("value", D, D), ("flag", C, C)])
assert off == {"tag": 0, "value": 8, "flag": 16} and size == 24, (off, size)
off, size = layout([("value", D, D), ("tag", C, C), ("flag", C, C)])
assert off == {"value": 0, "tag": 8, "flag": 9} and size == 16
off, size = layout([("name", 16, 1), ("year", I, I), ("mark", D, D)])
assert off["mark"] == 24 and size == 32, "the Student struct"
off, size = layout([("c", C, C), ("i", I, I), ("d", C, C)])
assert size == 12
assert layout([("a", C, C), ("b", C, C), ("c", C, C)]) == ({"a": 0, "b": 1, "c": 2}, 3)
off, size = layout([("value", I, I), ("next", P, P)])
assert off == {"value": 0, "next": 8} and size == 16, "a linked-list Node"
```

:::solution
```python
def layout(fields):
    offsets, pos, struct_align = {}, 0, 1
    for name, size, align in fields:
        pos = (pos + align - 1) // align * align      # rule 1: align this member
        offsets[name] = pos
        pos += size
        struct_align = max(struct_align, align)       # rule 2
    total = (pos + struct_align - 1) // struct_align * struct_align   # rule 3
    return offsets, total
```
`(pos + a - 1) // a * a` rounds `pos` up to the next multiple of `a`. The final rounding
makes the size a multiple of the strictest member's alignment, so that in an array of these
structs the second element starts at an aligned address too. Three `char`s need no padding
at all, because their alignment is 1.
:::
:::

:::exercise [easy] Dot, arrow and copies
This program has two compile errors. Fix them, and then predict what the fixed program
prints.

```c
#include <stdio.h>

typedef struct {
    int hp;
    int level;
} Hero;

void heal(Hero h)      { h.hp += 10; }
void level_up(Hero *h) { h.level++; h.hp += 5; }

int main(void)
{
    Hero a = {50, 1};
    Hero b = a;
    Hero *p = &a;
    heal(a);
    level_up(&b);
    p->hp = 99;
    level_up(p);
    printf("a: hp=%d level=%d\n", a.hp, a.level);
    printf("b: hp=%d level=%d\n", b.hp, p.level);
    return 0;
}
```

:::solution
The errors are `h.level++` and `h.hp` in `level_up`, where `h` is a pointer (write
`h->level++; h->hp += 5;`), and `p.level` in the last `printf`, where `p` is a pointer (it
was meant to be `b.level`). GCC reports each one as "'h' is a pointer; did you mean to use
'->'?" (and the same for `p`). Fixed,
the program prints:

```text
a: hp=104 level=2
b: hp=55 level=2
```

1. `b = a` copies: `b` is an independent `{50, 1}`.
2. `heal(a)` changes a copy; `a` stays at 50.
3. `level_up(&b)` changes `b` through the pointer: level 2, hp 55.
4. `p->hp = 99` sets `a.hp` to 99, then `level_up(p)` makes `a` level 2 with hp 104.
:::
:::

:::exercise [medium] Reorder to save space
Write `best_order(fields)`, returning the fields in an order that gives the smallest
possible struct size (use `layout` from the previous exercise, included in the starter).
Among equally small orders, keep members of equal alignment in their original order.

```python starter
def layout(fields):
    offsets, pos, struct_align = {}, 0, 1
    for name, size, align in fields:
        pos = (pos + align - 1) // align * align
        offsets[name] = pos
        pos += size
        struct_align = max(struct_align, align)
    return offsets, (pos + struct_align - 1) // struct_align * struct_align

def best_order(fields):
    pass
```

```python tests
from itertools import permutations
f = [("a", 1, 1), ("b", 8, 8), ("c", 1, 1), ("d", 4, 4), ("e", 2, 2)]
best = best_order(f)
assert sorted(best) == sorted(f), "same members"
assert layout(best)[1] == min(layout(list(p))[1] for p in permutations(f)), "must be minimal"
assert layout(best)[1] == 16 and layout(f)[1] == 32
assert [n for n, _, _ in best] == ["b", "d", "e", "a", "c"]
g = [("x", 1, 1), ("y", 4, 4), ("z", 1, 1), ("w", 4, 4)]
assert [n for n, _, _ in best_order(g)] == ["y", "w", "x", "z"]
assert layout(best_order(g))[1] == 12
```

:::hint
Sort by alignment, largest first. Python's `sorted` is stable, so members with equal
alignment keep their relative order.
:::

:::solution
```python
def layout(fields):
    offsets, pos, struct_align = {}, 0, 1
    for name, size, align in fields:
        pos = (pos + align - 1) // align * align
        offsets[name] = pos
        pos += size
        struct_align = max(struct_align, align)
    return offsets, (pos + struct_align - 1) // struct_align * struct_align

def best_order(fields):
    return sorted(fields, key=lambda f: -f[2])
```
Why does largest-alignment-first work? Alignments are powers of two, and with the usual
types each member's size is a multiple of its alignment. If every member placed so far has
alignment at least $a$, the running offset is a multiple of $a$, so the next member (with
alignment at most $a$) needs no padding before it. The only padding left is at the end, which
no order can avoid. (In C every type's size is a multiple of its alignment, so the condition
always holds for real members.) The tests confirm minimality by brute force over all $5! = 120$ orders.
:::
:::

:::exercise [medium] Linked-list surgery
Model the heap as a dictionary `nodes` from address to a two-element list `[value, next]`,
with `0` standing for `NULL`. Write:

* `to_list(nodes, head)`: the values in order, as a Python list.
* `reverse(nodes, head)`: reverse the list **in place** by changing `next` fields only (no
  new nodes), and return the new head.
* `remove_all(nodes, head, value)`: unlink every node holding `value`, delete it from `nodes`
  (that is the `free`), and return the new head.

```python starter
def to_list(nodes, head):
    pass

def reverse(nodes, head):
    pass

def remove_all(nodes, head, value):
    pass
```

```python tests
def build(values):
    nodes, head = {}, 0
    for i, v in enumerate(reversed(values)):
        addr = 100 + 16 * i
        nodes[addr] = [v, head]
        head = addr
    return nodes, head

nodes, head = build([1, 2, 3, 4])
assert to_list(nodes, head) == [1, 2, 3, 4]
ids_before = {id(n) for n in nodes.values()}
head = reverse(nodes, head)
assert to_list(nodes, head) == [4, 3, 2, 1]
assert {id(n) for n in nodes.values()} == ids_before, "reuse the same nodes"
assert reverse({}, 0) == 0
nodes, head = build([5, 1, 5, 5, 2, 5])
head = remove_all(nodes, head, 5)
assert to_list(nodes, head) == [1, 2]
assert len(nodes) == 2, "removed nodes must be freed"
nodes, head = build([7, 7])
assert remove_all(nodes, head, 7) == 0 and nodes == {}
```

:::hint
For `reverse`, walk the list with three variables, `prev`, `cur` and `nxt`: save
`nxt = nodes[cur][1]`, point `cur` back at `prev`, then advance. For `remove_all`, first skip
matching nodes at the head, then walk with a `prev` pointer and unlink matches after it.
:::

:::solution
```python
def to_list(nodes, head):
    out = []
    while head != 0:
        value, head = nodes[head]
        out.append(value)
    return out

def reverse(nodes, head):
    prev, cur = 0, head
    while cur != 0:
        nxt = nodes[cur][1]       # save the rest of the list
        nodes[cur][1] = prev      # point this node backwards
        prev, cur = cur, nxt
    return prev

def remove_all(nodes, head, value):
    while head != 0 and nodes[head][0] == value:   # matches at the front
        nxt = nodes[head][1]
        del nodes[head]
        head = nxt
    prev = head
    while prev != 0:
        cur = nodes[prev][1]
        if cur != 0 and nodes[cur][0] == value:
            nodes[prev][1] = nodes[cur][1]          # unlink cur
            del nodes[cur]                          # free it
        else:
            prev = cur
    return head
```
Reversal is the classic three-pointer dance: at each step the list is split into a reversed
part starting at `prev` and an untouched part starting at `cur`, and one node moves from the
second to the first. It is $O(n)$ time and $O(1)$ extra space. In `remove_all`, note that
after unlinking we do *not* advance `prev`: its new successor might also need removing.
The C version is the same code with `->` and `free`, or the shorter `Node **link` version
from the worked example.
:::
:::

:::exercise [hard] Bytes of an array of structs
A C program defines `struct rec { int32_t id; double score; char grade; };`, fills an array
of two records (zeroing the padding first) and prints its 48 bytes in hex:

```text
07 00 00 00 00 00 00 00 00 00 00 00 00 00 f8 3f 41 00 00 00 00 00 00 00
ff ff ff ff 00 00 00 00 00 00 00 00 00 00 d0 3f 42 00 00 00 00 00 00 00
```

Write `pack_recs(recs)`, which turns a list of `(id, score, grade)` tuples (with `grade` a
one-character string) into exactly the bytes C would store, padding as zeros, and
`unpack_recs(data)`, which reverses it. Use explicit little-endian formats with `x` pad
bytes so the result does not depend on the machine running Python.

```python starter
import struct

def pack_recs(recs):
    pass

def unpack_recs(data):
    pass
```

```python tests
c_bytes = bytes.fromhex(
    "07 00 00 00 00 00 00 00 00 00 00 00 00 00 f8 3f 41 00 00 00 00 00 00 00"
    "ff ff ff ff 00 00 00 00 00 00 00 00 00 00 d0 3f 42 00 00 00 00 00 00 00")
recs = [(7, 1.5, "A"), (-1, 0.25, "B")]
assert pack_recs(recs) == c_bytes, pack_recs(recs).hex(" ")
assert unpack_recs(c_bytes) == recs
assert len(pack_recs([(1, 2.0, "x")] * 10)) == 240, "24 bytes per record"
assert unpack_recs(pack_recs([])) == []
```

:::hint
Lay the struct out by hand: `id` at 0 (4 bytes), 4 bytes of padding, `score` at 8, `grade`
at 16, then 7 bytes of padding to reach a multiple of 8. As a format string that is
`"<i4xdc7x"`. `struct.iter_unpack` walks a buffer one record at a time.
:::

:::solution
```python
import struct

REC = struct.Struct("<i4xdc7x")        # int32, pad 4, double, char, pad 7 -> 24 bytes

def pack_recs(recs):
    return b"".join(REC.pack(i, s, g.encode("ascii")) for i, s, g in recs)

def unpack_recs(data):
    return [(i, s, g.decode("ascii")) for i, s, g in REC.iter_unpack(data)]
```
The `<` prefix means little-endian with **no** automatic alignment, so every padding byte
must be written explicitly with `x`; that makes the format portable and matches the C layout
exactly. In the hex dump, `f8 3f` are the top two bytes of the `double` 1.5
(`0x3FF8000000000000`), and `ff ff ff ff` is -1 in two's complement. This is how binary file
formats and network protocols are read in Python, and it shows the danger of writing a C
struct straight to a file: the bytes depend on padding, byte order and type sizes, so a file
written on one platform may not read back on another. Portable formats serialise member by
member.
:::
:::

:::exercise [hard] A pool of nodes
Allocating every list node with `malloc` costs at least 32 bytes and a function call per
node. A **pool** preallocates an array of nodes and threads the unused ones into a
**free list** through their own `next` fields, so allocation and release are a few
instructions. Write a class `Pool(capacity)` using two Python lists, `value` and `next`, of
length `capacity`, where index `-1` plays the role of `NULL`:

* Initially every slot is free, and the free list is `0 -> 1 -> ... -> capacity-1`.
* `alloc(v)`: take the first slot from the free list, store `v`, set its `next` to `-1`, and
  return its index; return `-1` if the pool is exhausted.
* `release(i)`: push slot `i` onto the **front** of the free list.
* `free_count()`: the number of free slots, found by walking the free list.

```python starter
class Pool:
    def __init__(self, capacity):
        pass

    def alloc(self, v):
        pass

    def release(self, i):
        pass

    def free_count(self):
        pass
```

```python tests
p = Pool(3)
assert p.free_count() == 3
a, b, c = p.alloc("a"), p.alloc("b"), p.alloc("c")
assert (a, b, c) == (0, 1, 2)
assert p.alloc("d") == -1, "pool exhausted"
assert p.value[b] == "b" and p.next[a] == -1
p.release(b)
p.release(a)
assert p.free_count() == 2
assert p.alloc("x") == a, "the most recently released slot is reused first"
assert p.alloc("y") == b
assert p.free_count() == 0
# use the pool for a linked list 30 -> 20 -> 10
q = Pool(8)
head = -1
for v in (10, 20, 30):
    n = q.alloc(v)
    q.next[n] = head
    head = n
out = []
while head != -1:
    out.append(q.value[head]); head = q.next[head]
assert out == [30, 20, 10]
assert q.free_count() == 5
```

:::hint
Keep one extra attribute, `self.free_head`, the index of the first free slot. In `alloc`,
the new `free_head` is the old one's `next`. In `release`, set `next[i]` to the current
`free_head`, then make `i` the head.
:::

:::solution
```python
class Pool:
    def __init__(self, capacity):
        self.value = [None] * capacity
        self.next = [i + 1 for i in range(capacity)]
        if capacity:
            self.next[-1] = -1
        self.free_head = 0 if capacity else -1

    def alloc(self, v):
        i = self.free_head
        if i == -1:
            return -1
        self.free_head = self.next[i]     # unlink from the free list
        self.value[i] = v
        self.next[i] = -1
        return i

    def release(self, i):
        self.next[i] = self.free_head     # push onto the free list
        self.free_head = i

    def free_count(self):
        count, i = 0, self.free_head
        while i != -1:
            count += 1
            i = self.next[i]
        return count
```
The free list reuses the `next` field that a free node does not otherwise need, so the pool
costs nothing beyond the nodes themselves. `alloc` and `release` are $O(1)$ and touch one
contiguous array, which is far friendlier to the cache than nodes scattered by `malloc`.
Using indices rather than pointers has a bonus: the whole pool can be grown with `realloc`
or saved to a file without invalidating any links. Game engines, kernels (the Linux slab
allocator) and databases use pools like this for objects that are created and destroyed
constantly. The cost: the pool cannot catch a double release, so the bugs from lesson 5 are
still possible, just harder to detect.
:::
:::

:::summary
- A **struct** groups named members; use `.` on a struct and `->` on a pointer to one (`p->x` is `(*p).x`). Structs are copied by assignment and passed by value; pass pointers to share or to save copying.
- **Designated initialisers** (`{.x = 3}`) name members; omitted members become zero. `typedef` gives a struct a one-word name.
- Members are placed at multiples of their **alignment**, with **padding** inside and at the end; `sizeof` and `offsetof` tell the truth. Ordering members by decreasing alignment minimises padding.
- Arrays of structs are C's tables; `qsort` sorts them with a **comparison function** passed as a function pointer.
- A struct containing a pointer to its own type builds **linked** structures: $O(1)$ insertion and removal at a known place, $O(n)$ indexing, one allocation per node. Free nodes after reading their `next`.
- An **enum** names integer constants; a **union** overlays its members in one block; a **tagged union** pairs them to store one of several kinds of value safely.
:::
