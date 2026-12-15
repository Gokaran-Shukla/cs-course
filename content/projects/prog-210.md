---
title: "Project: logstream, a typed library for streaming large log files"
---

A busy web server writes millions of log lines a day, and somebody always needs answers from
them: which pages fail most often, how many errors there were per minute during last night's
outage, which addresses hammered the login page. The files are too big to load into memory,
and they arrive as a mixture of plain and compressed files. In this project you will build
**logstream**, a small Python library that answers such questions by streaming: it reads,
parses, filters and summarises any amount of log data **one line at a time, in constant
memory**, and every line of it passes a strict static type check. It uses every lesson of this
module: the data model (a record type), iterators and generators (the whole pipeline),
closures and decorators (configurable stages and instrumentation), context managers (files that
are always closed) and type hints (`mypy --strict`). Build it yourself first; a reference
design is folded away at the end.

## What you'll build

A package `logstream` that you can use as a library:

```python
from logstream import read_lines, parse_lines, status_between, count_by, ParseStats

stats = ParseStats()
records = parse_lines(read_lines(["access.log", "access.log.1.gz"]), stats)
errors = status_between(records, 500, 599)
print(count_by(errors, key=lambda r: r.path).most_common(5))
print(f"{stats.bad} malformed lines skipped")
```

and from the command line:

```text
$ python -m logstream top-paths --status 500-599 -n 3 access.log access.log.1.gz
  4041  /index.html
  4011  /api/orders
  3993  /static/app.js
399189 lines parsed, 811 malformed lines skipped, 0.73 MB peak memory
```

The input is the **Common Log Format** used by the Apache and nginx web servers, one request per
line:

```text
10.0.1.17 - - [15/Dec/2026:10:00:01 +0000] "GET /api/users HTTP/1.1" 503 0
```

The fields are the client's address, two placeholder fields (`-`), the time in square brackets,
the request line in quotes (method, path, protocol), the status code, and the response size in
bytes (`-` when there was no body).

## Specification

Your library must:

1. **Represent a record** as an immutable, typed object `LogRecord` with fields `ip: str`,
   `time: datetime` (time-zone aware), `method: str`, `path: str`, `status: int`, `size: int`.
2. **Parse leniently**: `parse_line(line) -> LogRecord | None` returns `None` for a malformed line
   instead of raising. `parse_lines(lines, stats=None)` is a generator that skips bad lines and,
   if given a `ParseStats` object, counts good and bad lines and keeps the first five bad ones as
   examples.
3. **Read lazily from many files**: `read_lines(paths)` yields the lines of each file in turn,
   opening `.gz` files with `gzip` transparently, and **closes every file** it opens, including
   when the consumer stops early or an exception is raised.
4. **Provide composable stages**, each a generator function taking and returning an iterator:
   at least `where(records, keep)`, `status_between(records, low, high)`,
   `in_window(records, start, end)` and `take(items, n)`.
5. **Aggregate in one pass**: `count_by(records, key)` returning a `Counter`, `per_minute(records)`
   yielding `(minute, count)` pairs for a time-ordered stream, and a `RunningStats` class that
   keeps the count, mean and variance of a stream of numbers without storing them.
6. **Instrument** pipelines: a decorator that counts how many items a stage yields without
   changing them, and a context manager `timed(label)` that reports how long a block took.
7. **Use constant memory**: processing a 1,000,000-line file must not use noticeably more memory
   than processing a 1,000-line file. Nothing may build a list of all lines or all records.
8. **Pass `mypy --strict`** with no errors and no `# type: ignore` comments.
9. **Offer a command-line interface** (`python -m logstream`) with at least the commands
   `top-paths`, `status-counts` and `errors-per-minute`, options for a status range and a count,
   and any number of input files.

## Leads

Build the library in small steps and keep every step working, as in prog-115. The leads below
follow a sensible order.

### Lead 1: make test data first

You cannot test a log library without logs, and real logs are private. Write a generator that
produces realistic synthetic lines, with a seed so that every run gives the same data. Generating
lazily means you can make a file of any size without holding it in memory.

```python run
import random
from datetime import datetime, timedelta, timezone

def synthetic_log(n, seed=1, start=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)):
    rng = random.Random(seed)                      # a private, seeded generator
    paths = ["/", "/index.html", "/api/users", "/api/orders", "/login", "/static/app.js"]
    when = start
    for _ in range(n):
        when += timedelta(milliseconds=rng.randint(1, 400))
        if rng.random() < 0.002:                   # a few malformed lines, on purpose
            yield "garbage line\n"
            continue
        status = rng.choices([200, 304, 404, 500, 503], weights=[80, 8, 6, 4, 2])[0]
        size = rng.randint(100, 50_000) if status == 200 else 0
        stamp = when.strftime("%d/%b/%Y:%H:%M:%S %z")
        method = rng.choice(["GET", "GET", "GET", "POST"])
        yield (f'10.0.{rng.randint(0, 3)}.{rng.randint(1, 254)} - - [{stamp}] '
               f'"{method} {rng.choice(paths)} HTTP/1.1" {status} {size}\n')

for line in synthetic_log(3):
    print(line, end="")
print(sum(1 for _ in synthetic_log(100_000)), "lines generated without storing them")
```

:::hint
Write a small script, `make_logs.py`, that writes `synthetic_log(1_000_000)` to `big.log` with
`f.writelines(...)` (which consumes a generator), and a compressed copy with
`gzip.open("big.log.gz", "wt")`. Keep a tiny hand-written file too, with one line of every awkward
kind: a `-` size, a missing quote, an impossible date such as `31/Feb/2026`, a blank line, and a
line with extra spaces in the path. Those lines become your parser tests.
:::

### Lead 2: the record and the parser

Start with `LogRecord` and `parse_line`, and test them on single lines before anything is
streamed. A regular expression with named groups reads the fields; `datetime.strptime` with the
format `%d/%b/%Y:%H:%M:%S %z` turns the time into an aware `datetime`.

:::hint
`@dataclass(frozen=True, slots=True)` (lesson 5) gives you `__init__`, `__repr__`, `__eq__`,
immutability and hashability, and `slots=True` makes each of millions of records smaller.
For the pattern, start from `(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<method>[A-Z]+) (?P<path>\S+) [^"]*" (?P<status>\d{3}) (?P<size>\d+|-)`
and test it on your awkward lines. Return `None` both when the pattern does not match and when
`strptime` raises `ValueError` (the impossible date). The type `LogRecord | None` then forces every
caller to deal with failure (lesson 7).
:::

### Lead 3: sources that always close their files

`read_lines(paths)` is a generator that opens one file at a time and yields its lines. Put the
choice between `open` and `gzip.open` in a small `@contextmanager` function, `open_log(path)`, so
that the generator can say `with open_log(path) as f: yield from f`.

:::hint
Open gzip files in text mode, `gzip.open(path, "rt", encoding="utf-8", errors="replace")`;
`errors="replace"` stops one corrupt byte from crashing a long run. Recall from lesson 3 that a
generator that is closed early (say, by `take` followed by the consumer discarding it) gets a
`GeneratorExit` at its paused `yield`, which runs the `with` block's cleanup. Write a test that
reads two lines through `take`, calls `close()` on the generator, and asserts that the file
object is closed. With `mypy --strict`, the context manager's return type is
`Iterator[IO[str]]` (`IO` comes from `typing`). Annotating the variable that holds the file,
`f: IO[str]`, before the `if` documents that either branch gives a text file.
:::

### Lead 4: stages and pipelines

Each stage takes an iterable and returns an iterator, so stages snap together in any order. Keep
each one to a few lines and give it a precise type.

:::hint
`where(records: Iterable[LogRecord], keep: Callable[[LogRecord], bool]) -> Iterator[LogRecord]`
can be a single generator expression. Build the others from it with closures:
`status_between` is `where(records, lambda r: low <= r.status <= high)`. `take` should be generic
(`Iterable[T] -> Iterator[T]`) and is just `itertools.islice`. To prove the pipeline is lazy,
write a test whose source raises an exception after its tenth item, and check that
`list(take(pipeline(source), 3))` succeeds.
:::

### Lead 5: aggregation in one pass

Most questions end in a summary: a count per key, a count per minute, an average size. Each must
look at every record once and keep only small running totals.

:::hint
`collections.Counter(key(r) for r in records)` counts in one pass; type it with a key type
variable bound to `Hashable` so that `count_by(records, lambda r: r.path)` is a `Counter[str]`. For
`per_minute`, round each time down with `r.time.replace(second=0, microsecond=0)` and use
`itertools.groupby`, which groups **consecutive** equal keys (lesson 2), so it needs a
time-ordered stream and uses no memory for past minutes. For the mean and variance, read about
**Welford's online algorithm**: it updates the count, the mean and a sum of squared differences
for each new value, and avoids the rounding errors of the "sum of squares minus square of sum"
formula.
:::

### Lead 6: instrumentation with decorators and context managers

You will want to know how many records each stage let through, and how long a run took, without
cluttering the stages themselves.

:::hint
A decorator for generator functions can wrap the *iteration*: the wrapper is itself a generator
that does `for item in func(*args, **kwargs): count += 1; yield item`. Keep the counts in an
object (a `StageCounter` with a `Counter` attribute and a `stage` method used as
`@counter.stage`), so that two pipelines do not share counts. Type it with `ParamSpec` and a type
variable, `Callable[P, Iterator[T]] -> Callable[P, Iterator[T]]` (lesson 7), so decorated stages
keep their signatures. `timed(label)` is a three-line `@contextmanager` with
`time.perf_counter()` and a `finally`.
:::

### Lead 7: strict typing, and the command line

Run `mypy --strict logstream/` early and often, not at the end: fixing three errors after each
step is easy, fixing ninety at the end is not. Then add `__main__.py` with an `argparse` command
line that builds a pipeline from the options.

:::hint
The errors you are most likely to meet: a regex `match` that may be `None` (narrow it with
`if match is None: return None`), a missing return type on a generator (it is
`Iterator[...]`), an empty list or `Counter()` that needs an annotation, and lambdas passed where a
typed `Callable` is expected (usually fine; mypy infers their types from the parameter). For the
command line, `argparse` sub-commands (`add_subparsers`) map neatly onto a dispatch table of
functions (lesson 4), and `--status 500-599` can be parsed by a small function passed as
`type=` to `add_argument`.
:::

## How to test

Use `pytest` (prog-115) and keep the tests next to the package. Aim for these checks:

| Test | What it shows |
|---|---|
| Each awkward line gives `None`; each good line gives the expected `LogRecord` | the parser is lenient and correct |
| `ParseStats` counts match a file with a known number of bad lines | nothing is silently lost |
| A source that raises after 10 items, with `take(..., 3)` | the pipeline is lazy |
| `close()` on a part-consumed `read_lines` generator closes the file | context managers clean up |
| The same answers from `big.log` and `big.log.gz` | gzip handling is transparent |
| `tracemalloc` peak memory for 1,000 lines versus 1,000,000 lines | memory is constant |
| `RunningStats` against `statistics.mean` and `statistics.variance` on random data | the one-pass maths is right |
| `mypy --strict logstream/` reports no issues | the types are consistent |

For the memory test, `tracemalloc.start()`, run the pipeline, then read
`tracemalloc.get_traced_memory()`, which returns the current and **peak** sizes in bytes. A
streaming pipeline's peak should stay well under a megabyte however large the file is, while a
version that calls `list(...)` on the records grows by hundreds of bytes per line. (Tracing makes
the program several times slower, so keep it out of the timing tests.) To measure speed, use
`python -m cProfile -s tottime`; in the reference design, `datetime.strptime` takes roughly three
quarters of the parsing time, which tells you where to optimise first.

## Stretch goals

* **Merge by time.** Several servers each write a time-ordered log. Write
  `merged_records(paths)` that yields one time-ordered stream from all of them, holding only one
  record per file in memory. `heapq.merge(..., key=...)` does the merging lazily, and an
  `ExitStack` (lesson 6) keeps a variable number of files open and closes them all.
* **Faster parsing.** Replace `strptime` with hand-written parsing of the fixed-width time field
  (a dictionary from month names to numbers), and cache the parsed time when consecutive lines
  share the same second. Measure the speed-up with `cProfile`, and keep the tests passing.
* **Follow mode.** Like `tail -f`: a generator that yields new lines as they are appended to a
  file, sleeping briefly when there are none, and that can be stopped cleanly with `close()`.
* **Percentiles in a stream.** Report the median and 99th percentile response size without storing
  every size. Start with **reservoir sampling** (keep a fixed-size random sample), then compare it
  with an exact answer on a million lines.
* **Output formats.** Add `--format json` to the command line, writing JSON Lines (one JSON object
  per line) so other tools can consume your summaries.
* **A plug-in registry.** Let users add their own commands with a registration decorator
  (`@command("slow-pages")`, lesson 5), discovered when the module is imported.

:::challenge Build your own
Logs are a rich field of real research and engineering. Here are open directions at this
level, each with a lead to start from.

1. **Log template mining.** Real application logs are free text (`Connection to 10.2.3.4 timed
   out after 30s`). Parsers recover the **templates** behind them (`Connection to <*> timed out
   after <*>`). *Lead:* read "Drain: An Online Log Parsing Approach with Fixed Depth Tree" (Pinjia He
   and others, ICWS 2017), then implement it as a streaming stage over your pipeline. Test it on the
   2,000-line samples of the **Loghub** collection (from the LogPAI project), which come with
   ground-truth templates, and report the fraction of lines you assign the right template. First
   milestone: the HDFS sample, grouping lines by their token count and first token.
2. **Anomaly detection on log streams.** *Lead:* start from the classic "Detecting Large-Scale
   System Problems by Mining Console Logs" (Wei Xu and others, SOSP 2009): count templates per
   session, then flag unusual count vectors with principal component analysis (`numpy` is enough).
   Loghub's HDFS data has labelled anomalous blocks, so you can measure precision and recall. Then
   read "DeepLog" (Min Du and others, CCS 2017), which models a log as a sequence with a recurrent
   neural network, and compare.
3. **Sketches: answers in tiny memory.** Count distinct client addresses with **HyperLogLog**
   (Flajolet, Fusy, Gandouet and Meunier, 2007), find the heaviest hitters with the **Count-Min
   sketch** (Cormode and Muthukrishnan, 2005), and estimate latency percentiles with Ted Dunning's
   **t-digest**. *Lead:* implement HyperLogLog first (about 40 lines with `hashlib`), run it on a
   million synthetic lines, and plot its error against the exact `len(set(...))` for different
   register counts.
4. **Columnar analytics.** *Lead:* turn your record stream into **Apache Arrow** record batches of
   100,000 rows with `pyarrow`, write them to **Parquet** files, and query them with **DuckDB** or
   **Polars** lazy frames. Compare the run time and memory of `top-paths` with your pure-generator
   version on ten million lines, and explain the difference (columnar storage, vectorised
   execution).
5. **Compiled typed Python.** Your library is fully annotated, which is exactly what **mypyc**
   (shipped with mypy) needs to compile Python modules to C extensions. *Lead:* compile
   `logstream`'s parser with mypyc, measure the speed-up with your profiling benchmark, and find out
   which constructs it speeds up most. Then check the same code with **pyright** in strict mode and
   compare what the two checkers report.
:::

## Reference design

Only open this after you have a working library of your own. It is one module rather than a
package, to keep it short; a real package would split it into `records.py`, `parse.py`,
`sources.py`, `stages.py`, `aggregate.py` and `instrument.py`, plus `__main__.py` for the command
line. It passes `mypy --strict`.

:::solution Show the reference design
```python
"""logstream: stream, filter and summarise large web-server logs in constant memory."""
from __future__ import annotations

import gzip
import heapq
import re
import time
from collections import Counter
from collections.abc import Callable, Hashable, Iterable, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from functools import wraps
from itertools import groupby, islice
from pathlib import Path
from typing import IO, ParamSpec, TypeVar

P = ParamSpec("P")
T = TypeVar("T")
K = TypeVar("K", bound=Hashable)

# ---------- records and parsing ----------

@dataclass(frozen=True, slots=True)
class LogRecord:
    ip: str
    time: datetime
    method: str
    path: str
    status: int
    size: int


LINE = re.compile(
    r'(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] '
    r'"(?P<method>[A-Z]+) (?P<path>\S+) [^"]*" (?P<status>\d{3}) (?P<size>\d+|-)'
)
TIME_FORMAT = "%d/%b/%Y:%H:%M:%S %z"


@dataclass
class ParseStats:
    good: int = 0
    bad: int = 0
    examples: list[str] = field(default_factory=list)


def parse_line(line: str) -> LogRecord | None:
    match = LINE.match(line)
    if match is None:
        return None
    try:
        when = datetime.strptime(match["time"], TIME_FORMAT)
    except ValueError:
        return None
    size = match["size"]
    return LogRecord(match["ip"], when, match["method"], match["path"],
                     int(match["status"]), 0 if size == "-" else int(size))


def parse_lines(lines: Iterable[str], stats: ParseStats | None = None) -> Iterator[LogRecord]:
    for line in lines:
        record = parse_line(line)
        if record is None:
            if stats is not None:
                stats.bad += 1
                if len(stats.examples) < 5:
                    stats.examples.append(line.rstrip("\n"))
            continue
        if stats is not None:
            stats.good += 1
        yield record

# ---------- sources ----------

@contextmanager
def open_log(path: str | Path) -> Iterator[IO[str]]:
    path = Path(path)
    f: IO[str]
    if path.suffix == ".gz":
        f = gzip.open(path, "rt", encoding="utf-8", errors="replace")
    else:
        f = open(path, encoding="utf-8", errors="replace")
    try:
        yield f
    finally:
        f.close()


def read_lines(paths: Iterable[str | Path]) -> Iterator[str]:
    for path in paths:
        with open_log(path) as f:
            yield from f


def merged_records(paths: Iterable[str | Path],
                   stats: ParseStats | None = None) -> Iterator[LogRecord]:
    """Merge several files, each already in time order, into one time-ordered stream."""
    with ExitStack() as stack:
        streams = [parse_lines(stack.enter_context(open_log(p)), stats) for p in paths]
        yield from heapq.merge(*streams, key=lambda r: r.time)

# ---------- stages ----------

def where(records: Iterable[LogRecord],
          keep: Callable[[LogRecord], bool]) -> Iterator[LogRecord]:
    return (r for r in records if keep(r))


def status_between(records: Iterable[LogRecord], low: int, high: int) -> Iterator[LogRecord]:
    return where(records, lambda r: low <= r.status <= high)


def in_window(records: Iterable[LogRecord], start: datetime, end: datetime) -> Iterator[LogRecord]:
    return where(records, lambda r: start <= r.time < end)


def take(items: Iterable[T], n: int) -> Iterator[T]:
    return islice(items, n)

# ---------- aggregation (one pass, constant memory per key) ----------

def count_by(records: Iterable[LogRecord], key: Callable[[LogRecord], K]) -> Counter[K]:
    return Counter(key(r) for r in records)


def per_minute(records: Iterable[LogRecord]) -> Iterator[tuple[datetime, int]]:
    """Counts per minute, for a time-ordered stream (groupby sees consecutive runs only)."""
    def minute(r: LogRecord) -> datetime:
        return r.time.replace(second=0, microsecond=0)
    for when, group in groupby(records, key=minute):
        yield when, sum(1 for _ in group)


@dataclass
class RunningStats:
    """Count, mean and variance in one pass (Welford's algorithm)."""
    n: int = 0
    mean: float = 0.0
    _m2: float = 0.0

    def add(self, x: float) -> None:
        self.n += 1
        delta = x - self.mean
        self.mean += delta / self.n
        self._m2 += delta * (x - self.mean)

    @property
    def variance(self) -> float:
        return self._m2 / (self.n - 1) if self.n > 1 else 0.0

# ---------- instrumentation ----------

@dataclass
class StageCounter:
    counts: Counter[str] = field(default_factory=Counter)

    def stage(self, func: Callable[P, Iterator[T]]) -> Callable[P, Iterator[T]]:
        """Decorator: count the items a stage yields, without changing them."""
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> Iterator[T]:
            for item in func(*args, **kwargs):
                self.counts[func.__name__] += 1
                yield item
        return wrapper


@contextmanager
def timed(label: str, sink: Callable[[str], None] = print) -> Iterator[None]:
    start = time.perf_counter()
    try:
        yield
    finally:
        sink(f"{label}: {time.perf_counter() - start:.3f} s")
```

How it fits together:

* **Records** are frozen dataclasses with slots: immutable, hashable, compact, and fully typed.
  Parsing returns `LogRecord | None`, so the type checker makes every caller handle bad lines.
* **Sources** put all file handling in one context manager, `open_log`. Because `read_lines` uses
  it inside a `with` block, a file is closed when it is used up, when an exception passes through,
  and when the consumer abandons the generator (which raises `GeneratorExit` at the `yield from`).
  `merged_records` uses an `ExitStack` for a number of files known only at run time, and
  `heapq.merge` holds just one record per file.
* **Stages** are generator functions over `Iterable` inputs returning `Iterator` outputs, so they
  compose in any order and nothing happens until a consumer pulls. `take` is generic, so it works
  on lines, records or tuples alike.
* **Aggregators** keep only running totals: a `Counter` (memory grows with the number of distinct
  keys, not the number of lines), `groupby` over consecutive minutes, and Welford's update for
  the mean and variance.
* **Instrumentation** is kept out of the stages: `StageCounter.stage` is a decorator whose wrapper
  is itself a generator, typed with `ParamSpec` so decorated stages keep their signatures, and
  `timed` is a generator-based context manager that reports even if the block fails.
* A short pipeline from the specification:
  `count_by(status_between(parse_lines(read_lines(paths), stats), 500, 599), key=lambda r: r.path)`
  processed 400,000 synthetic lines, one plain and one gzip file, with a peak of under one
  megabyte of traced memory.
:::
