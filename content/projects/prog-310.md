---
title: "Project: rgrep, a parallel grep"
lead: "Build a multi-threaded command-line search tool in Rust, using only the standard library: walk a directory tree, search every file on all your cores, and print results in the same order every time."
---

`grep` is one of the oldest Unix tools, and still one of the most used. Its modern
descendants, such as **ripgrep** (written in Rust by Andrew Gallant), search a large source
tree several times faster, partly through clever string algorithms and partly by searching
many files at once. In this project you build your own: **rgrep**, a recursive, parallel,
fixed-string search tool. It uses nearly everything in this module: ownership of buffers,
borrowing slices of bytes, enums for results, traits (`Write`, `Display`, `Error`), error
handling without a single `unwrap` on user input, and threads that share work safely.

The rule for this project: **the standard library only**, no crates. Plan for several
evenings and keep `cargo test` passing at the end of each one. A reference solution is folded
away at the end.

## What you'll build

A Cargo project:

```text
rgrep/
  Cargo.toml
  src/lib.rs        argument parsing, searching, the directory walk, the parallel driver
  src/main.rs       a thin main: parse, run, choose the exit code
  tests/cli.rs      integration tests that run the real binary
```

When you are done, a session looks like this:

```text
$ rgrep thread .
Binary file ./logo.png matches
./notes/rust.txt:3:A thread may own data.
./src/main.rs:2:    let t = std::thread::spawn(|| 1);
$ echo $?
0
$ rgrep -i -c thread notes
notes/README:1
notes/rust.txt:1
$ rgrep -l -i own .
./notes/rust.txt
$ rgrep zebra .
$ echo $?
1
$ rgrep thread nowhere
rgrep: nowhere: No such file or directory (os error 2)
$ echo $?
2
$ rgrep -q x
rgrep: unknown option '-q'
usage: rgrep [-i] [-c | -l] [-j N] PATTERN [PATH...]
```

And it is fast. On a test machine with 4 cores, searching 2,000 generated text files
(219 MB, already in the operating system's file cache) took 0.66 s with one thread, 0.34 s
with two and 0.27 s with four, with byte-for-byte identical output each time. Your numbers
will differ; the shape of the curve is what matters.

## Specification

**Command line.** `rgrep [-i] [-c | -l] [-j N] PATTERN [PATH...]`

1. `PATTERN` is a fixed string (no regular expressions), matched against each line as bytes.
   An empty pattern matches every line.
2. Options come before the pattern. `-i` ignores ASCII case; `-c` prints `path:count` for
   every file searched (including counts of 0); `-l` prints only the names of files with a
   match; `-j N` uses `N` worker threads (a positive integer; default: the number of CPUs from
   `std::thread::available_parallelism`, or 4 if unknown). `--` ends the options, so
   `rgrep -- -i` searches for the text `-i`. Everything after the pattern is a path.
3. With no paths, search `.`.
4. A bad option, a missing pattern or a bad `-j` value prints an error and the usage line to
   standard error and exits with status 2.

**Searching.**

5. Each path is either a file, searched directly, or a directory, searched recursively.
   Symbolic links are not followed. Within a directory, entries are visited in sorted order.
6. A file whose first 8 KiB contain a NUL byte is **binary**: instead of lines, print
   `Binary file PATH matches` if the pattern occurs anywhere in it (with `-l`, just the path;
   with `-c`, nothing).
7. Every matching line is printed as `PATH:LINE:TEXT`, where `LINE` counts from 1 and `TEXT`
   is the line without its line ending (`\n` or `\r\n`). Text that is not valid UTF-8 is
   written out unchanged, byte for byte.
8. A file that cannot be read produces `rgrep: PATH: REASON` on standard error and the search
   continues.

**Concurrency and output.**

9. Files are searched by a pool of worker threads; each file is searched by exactly one.
10. **Output is deterministic:** files appear in the order of the walk and a file's lines are
    never interleaved with another's, whatever `-j` is. `-j 1` and `-j 64` print identical
    output.
11. Output is streamed: a result is printed as soon as every file before it has been printed,
    not only at the very end.
12. Exit status: 2 if any error occurred, otherwise 0 if anything matched, otherwise 1 (the
    same convention as `grep`). Writing into a closed pipe, as in `rgrep x . | head -1`, ends
    the program quietly without a panic.

**Code quality.**

13. No `unsafe`, no `unwrap` or `expect` on anything that depends on user input or the file
    system, and no warnings from `cargo build` or `cargo clippy`.
14. Unit tests for parsing and searching, and integration tests that run the binary.

## Leads

Work in milestones. Each one ends with something that runs and a test that proves it.

### Milestone 1: parse the arguments

Write `Config::parse`, taking an iterator of `String`s (the program name already skipped) and
returning `Result<Config, ArgError>`. Making it a pure function of its input means you can
unit-test it without running the program.

:::hint
A `while let Some(arg) = it.next()` loop lets you pull an extra item for `-j`. Match on
`arg.as_str()` with guards such as `"-i" if pattern.is_none()`, so that flags are only
recognised before the pattern. Give `ArgError` a variant per mistake and implement `Display`
(lesson 6), so `main` can print it with `{e}`.
:::

### Milestone 2: search one buffer

Write `search(text: &[u8], pattern: &[u8], ignore_case: bool) -> Vec<Match>`. Work with bytes,
not `String`: files need not be UTF-8, and slicing bytes never panics on a character boundary.

:::hint
`text.split(|&b| b == b'\n')` yields the lines as slices borrowed from `text`, without copying.
A trailing newline produces one extra empty piece at the end: strip it first with
`strip_suffix(b"\n")`. For the substring test, `haystack.windows(n).any(|w| w == needle)` is
correct and simple; you will make it faster in a stretch goal. For `-i`, lower-case the
pattern once and each line into a reused buffer with `to_ascii_lowercase`.
:::

### Milestone 3: walk the tree

Write `walk(root, &mut files, &mut errors)` collecting every regular file, and make the
program work end to end with one thread.

:::hint
`fs::symlink_metadata` (not `fs::metadata`) tells you whether a path is a file, a directory
or a link without following the link. Collect a directory's entries into a `Vec<PathBuf>` and
sort it before recursing, so the order is the same on every system. Push errors as strings
and carry on: one unreadable directory must not stop the search.
:::

### Milestone 4: the worker pool

Search the files on `N` threads. The simplest correct design shares the list of files and an
`AtomicUsize` "next index" counter among scoped threads (lesson 7): each worker claims the
next index with `fetch_add`, searches that file and sends the result down a channel.

:::hint
`std::thread::scope` lets workers borrow `files`, `cfg` and the pattern directly, without
`Arc`. Give each worker a clone of the channel's `Sender` and **drop the original** in the
main thread, or the receiving loop will wait forever for a sender that never sends. Why is
`Ordering::Relaxed` enough for the counter? Each index only needs to be handed out once;
the counter guards no other data.
:::

### Milestone 5: deterministic, streamed output

Results arrive in whatever order the workers finish. Print them in file order without waiting
for the end.

:::hint
Send `(index, result)` pairs. In the receiving thread keep a `BTreeMap` of results that
arrived early, and a counter `want` of the next index to print. After each arrival, print and
remove `want`, `want + 1`, ... for as long as they are present. This is a **reorder buffer**,
the same idea a CPU uses to retire instructions in program order after executing them out of
order.
:::

### Milestone 6: errors, binary files and exit codes

Add binary detection, `-c` and `-l`, error messages and the exit status. Make `main` return
`std::process::ExitCode`.

:::hint
An enum `FileResult { Matches(Vec<Match>), Binary(bool), Error(String) }` keeps every case in
one value that a worker can send. Count errors and matches in a small `Outcome` struct
returned by `run`, and let `main` turn it into the exit code. A closed pipe shows up as an
`io::Error` whose `kind()` is `ErrorKind::BrokenPipe`. Note that `println!` *panics* on a
failed write, which is one reason to write through a `BufWriter` with `write!` and `?`.
:::

### Milestone 7: prove it

Write integration tests in `tests/cli.rs` that build a small directory tree in a temporary
directory and run the real binary on it.

:::hint
Cargo sets the environment variable `CARGO_BIN_EXE_rgrep` at compile time for integration
tests, so `Command::new(env!("CARGO_BIN_EXE_rgrep"))` runs your binary. Give each test its
own directory (include the test name and `std::process::id()` in it), because Cargo runs tests
in parallel. The most valuable test creates a few hundred files and checks that `-j 1`,
`-j 8` and `-j 64` produce identical output.
:::

## How to test

Run `cargo test` after every change, and `cargo clippy` before you call a milestone finished.
Your tests should cover at least these behaviours:

| Test | Expected |
|---|---|
| `rgrep` with no arguments, or only `-i` | exit status 2, usage on standard error |
| `-j 0`, `-j many`, an unknown flag | exit status 2 |
| `rgrep -- -i` | searches for the text `-i` |
| text with and without a final newline | same line numbers; no phantom empty last line |
| `\r\n` line endings | the `\r` is not printed |
| empty pattern | every line matches |
| `-i` | matches `Rust`, `RUST` and `rust` |
| a file containing a NUL byte | `Binary file ... matches`, no lines printed |
| a missing path among good ones | error for it, results for the others, exit status 2 |
| no match anywhere | no output, exit status 1 |
| 200+ files with `-j 1`, `-j 8`, `-j 64` | identical output |
| `rgrep "" big-dir \| head -1` | one line, no panic message |
| invalid UTF-8 in a matching line | written out byte for byte |

To see why the reorder buffer streams output instead of waiting for the end, here is a model
of it in Python: results arrive in a random order, and each is printed as soon as everything
before it has been.

```python run
import random

random.seed(7)
n = 8
arrivals = list(range(n))
random.shuffle(arrivals)          # the order the workers happen to finish in

pending, want = {}, 0
for t, i in enumerate(arrivals):
    pending[i] = f"result of file {i}"
    printed = []
    while want in pending:        # print everything that is now in order
        printed.append(pending.pop(want))
        want += 1
    print(f"t={t}: file {i} arrives; held back {sorted(pending)}; printed {len(printed)}")
print("all printed in order:", want == n)
```

How many results the buffer holds back depends on how unequal the files are: one huge file
early in the order holds back everything behind it. That is the price of deterministic output.

To measure speed, generate a corpus (a short Python script writing a few thousand files of
random words is enough), build with `cargo build --release`, run it once to warm the file
cache, and time `-j 1`, `-j 2`, `-j 4` and so on with the shell's `time`. Stop adding threads
when the time stops falling, and ask yourself why it stops: the disk, memory bandwidth, the
single printing thread or the walk, which is still sequential?

## Stretch goals

* **A faster substring search.** `windows(n).any(...)` compares up to `n` bytes at every
  position. Scan instead for the pattern's first (or rarest) byte with `iter().position`,
  and compare the rest only there; then try the Boyer-Moore-Horspool algorithm, which skips
  ahead using a 256-entry table. Measure each on your corpus.
* **Context lines.** Add `-A N`, `-B N` and `-C N` (lines after, before and around each
  match), with `--` between groups that do not touch, as `grep` does.
* **Parallel walk.** On a tree of many small files the sequential walk becomes the
  bottleneck. Let workers push the subdirectories they find back onto a shared queue
  (a `Mutex<Vec<PathBuf>>` and a `Condvar`), and work out how a worker knows that the whole
  walk is finished, not just the queue momentarily empty.
* **Ignore files.** Skip hidden files and directories by default, and anything named in a
  `.gitignore` (start with plain names and `*.ext` patterns).
* **Bounded memory.** Reading whole files is simple but holds the largest file in memory, and
  the reorder buffer can grow without bound. Read in 64 KiB chunks (careful: a match can span
  two chunks, and so can a line), and use `mpsc::sync_channel(k)` so that workers wait when
  the printer falls behind.
* **A file hasher.** Add a second binary, `rhash`, that prints a 64-bit FNV-1a hash of every
  file in parallel, reusing the walk and the worker pool. Factor the pool into a generic
  function `par_map(files, threads, f) -> impl Iterator` and use it in both tools.

:::challenge Build your own
These directions lead from your tool towards current practice and research in systems
programming. Each has a concrete first step.

1. **Regular expressions.** Fixed strings are only the start. Russ Cox's article series
   *Regular Expression Matching Can Be Simple And Fast* explains Thompson's construction, which
   compiles a regular expression to an NFA and simulates it in time linear in the input, with
   no backtracking blow-up. *Lead:* support `.`, `*`, `|`, `(`, `)` and character classes;
   parse to a syntax tree (an enum, lesson 4), compile to NFA states, and simulate with a set
   of current states. *First milestone:* a pattern such as `(a|aa)*b` against a line of 40
   `a`s, fast; compare with a naive backtracking matcher, which takes exponential time on it.
   Then read the documentation of the Rust `regex` crate, which explains how it guarantees
   linear time.
2. **SIMD string search.** ripgrep's speed comes largely from the `memchr` crate, which finds
   bytes 16 or 32 at a time with SIMD instructions. Wojciech Muła's write-up *SIMD-friendly
   algorithms for substring searching* describes the "generic SIMD" method: compare the first
   and last byte of the needle at 16 positions at once, and check fully only where both
   match. *Lead:* implement it with `std::arch::x86_64` intrinsics (`_mm_set1_epi8`,
   `_mm_cmpeq_epi8`, `_mm_movemask_epi8`) inside an `unsafe` function, wrapped in a safe one
   (lesson 8), with the plain version as a fallback. *First milestone:* a benchmark on your
   corpus against your scalar search, and a test that both agree on a million random
   haystacks.
3. **Work stealing.** A shared counter hands out work fairly only when files are similar in
   size. The **Chase-Lev deque** (David Chase and Yossi Lev, *Dynamic Circular Work-Stealing
   Deque*, SPAA 2005) gives each worker its own queue and lets idle workers steal from others;
   the Rust crates `rayon` and `crossbeam-deque` are built on it. *Lead:* read the `rayon`
   documentation for `par_iter`, rewrite your pool as `files.par_iter().map(...)` in a
   separate branch, and compare speed and code size. *First milestone:* a corpus with one 1 GB
   file and 10,000 small ones, timed under both designs.
4. **Testing concurrent code.** Tests exercise only the interleavings that happen to occur.
   **loom**, a Rust crate from the Tokio project, runs a concurrent test under every possible
   interleaving of its atomic operations and locks, as the model checker in lesson 7 did.
   *Lead:* extract your reorder buffer and work counter into a small module, and write a loom
   test with two workers and three items. *First milestone:* loom passing on your code, then
   failing when you deliberately introduce a bug, such as checking the queue and taking from
   it in two separate locked steps.
5. **Asynchronous I/O.** Threads block while the kernel reads a file. Linux's **io_uring**
   interface submits many reads at once through shared ring buffers and collects the
   completions later. *Lead:* read Jens Axboe's document *Efficient IO with io_uring*, then use
   the `io-uring` crate to read files in batches of 64 on a single thread. *First milestone:* a
   comparison of your threaded and io_uring versions on a cold cache (drop the cache between
   runs with `echo 3 > /proc/sys/vm/drop_caches` as root, on a machine of your own).
6. **Content-defined chunking.** Backup tools such as restic and borg split files at positions
   chosen by a rolling hash of the content, so an insertion early in a file changes only one
   chunk rather than all of them, and identical chunks are stored once. *Lead:* read the
   *FastCDC* paper (Wen Xia and others, USENIX ATC 2016), implement the Gear rolling hash, and
   turn `rhash` into a tool that reports how many unique chunks a directory has. *First
   milestone:* insert one byte at the start of a large file and show that almost every chunk
   is unchanged.
:::

## Reference solution

Only open this after your own version passes your own tests. Compare the design (who owns
each buffer, how work is shared, how errors flow back to `main`) rather than the exact code.
It was built and tested with Rust 1.97 and the 2024 edition; `cargo test` runs 6 unit tests
and 4 integration tests.

:::solution Show a reference solution
`Cargo.toml`:

```toml
[package]
name = "rgrep"
version = "0.1.0"
edition = "2024"

[dependencies]

[profile.release]
debug = false
```

`src/lib.rs`:

```rust
//! rgrep: a small parallel grep, using only the standard library.

use std::collections::BTreeMap;
use std::fmt;
use std::fs;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc;
use std::thread;

/// Everything the command line can ask for.
#[derive(Debug, Clone, PartialEq)]
pub struct Config {
    pub pattern: String,
    pub paths: Vec<PathBuf>,
    pub ignore_case: bool,
    pub count_only: bool,
    pub files_only: bool,
    pub threads: usize,
}

#[derive(Debug, PartialEq)]
pub enum ArgError {
    MissingPattern,
    UnknownFlag(String),
    BadThreads(String),
}

impl fmt::Display for ArgError {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self {
            ArgError::MissingPattern => write!(f, "no pattern given"),
            ArgError::UnknownFlag(s) => write!(f, "unknown option '{s}'"),
            ArgError::BadThreads(s) => write!(f, "-j needs a positive number, got '{s}'"),
        }
    }
}

impl std::error::Error for ArgError {}

pub const USAGE: &str = "usage: rgrep [-i] [-c | -l] [-j N] PATTERN [PATH...]";

impl Config {
    /// Parses the arguments after the program name.
    pub fn parse<I: IntoIterator<Item = String>>(args: I) -> Result<Config, ArgError> {
        let mut it = args.into_iter();
        let mut cfg = Config {
            pattern: String::new(),
            paths: Vec::new(),
            ignore_case: false,
            count_only: false,
            files_only: false,
            threads: thread::available_parallelism().map(|n| n.get()).unwrap_or(4),
        };
        let mut pattern = None;
        while let Some(arg) = it.next() {
            match arg.as_str() {
                "-i" if pattern.is_none() => cfg.ignore_case = true,
                "-c" if pattern.is_none() => cfg.count_only = true,
                "-l" if pattern.is_none() => cfg.files_only = true,
                "-j" if pattern.is_none() => {
                    let n = it.next().unwrap_or_default();
                    cfg.threads = match n.parse::<usize>() {
                        Ok(k) if k > 0 => k,
                        _ => return Err(ArgError::BadThreads(n)),
                    };
                }
                "--" if pattern.is_none() => {
                    pattern = it.next();
                    if pattern.is_none() {
                        return Err(ArgError::MissingPattern);
                    }
                }
                s if s.starts_with('-') && s.len() > 1 && pattern.is_none() => {
                    return Err(ArgError::UnknownFlag(arg));
                }
                _ if pattern.is_none() => pattern = Some(arg),
                _ => cfg.paths.push(PathBuf::from(arg)),
            }
        }
        cfg.pattern = pattern.ok_or(ArgError::MissingPattern)?;
        if cfg.paths.is_empty() {
            cfg.paths.push(PathBuf::from("."));
        }
        Ok(cfg)
    }
}

/// One matching line: its 1-based number and its bytes (without the newline).
#[derive(Debug, PartialEq)]
pub struct Match {
    pub line_no: usize,
    pub line: Vec<u8>,
}

/// Returns true if `needle` occurs in `haystack`. An empty needle matches everything.
pub fn contains(haystack: &[u8], needle: &[u8]) -> bool {
    needle.is_empty() || haystack.windows(needle.len()).any(|w| w == needle)
}

/// Finds every line of `text` containing `pattern`. With `ignore_case`, the
/// pattern must already be lower-cased; ASCII letters in the text are folded.
pub fn search(text: &[u8], pattern: &[u8], ignore_case: bool) -> Vec<Match> {
    let mut out = Vec::new();
    let mut folded = Vec::new();
    let body = text.strip_suffix(b"\n").unwrap_or(text);
    if text.is_empty() {
        return out;
    }
    for (i, line) in body.split(|&b| b == b'\n').enumerate() {
        let line = line.strip_suffix(b"\r").unwrap_or(line);
        let hit = if ignore_case {
            folded.clear();
            folded.extend(line.iter().map(u8::to_ascii_lowercase));
            contains(&folded, pattern)
        } else {
            contains(line, pattern)
        };
        if hit {
            out.push(Match { line_no: i + 1, line: line.to_vec() });
        }
    }
    out
}

/// A file looks binary if its first 8 KiB contain a NUL byte.
pub fn looks_binary(bytes: &[u8]) -> bool {
    bytes[..bytes.len().min(8192)].contains(&0)
}

/// Collects every regular file under `root` (or `root` itself if it is a file).
/// Errors are recorded, not fatal. Symbolic links are not followed.
pub fn walk(root: &Path, files: &mut Vec<PathBuf>, errors: &mut Vec<String>) {
    let meta = match fs::symlink_metadata(root) {
        Ok(m) => m,
        Err(e) => return errors.push(format!("{}: {e}", root.display())),
    };
    if meta.is_file() {
        files.push(root.to_path_buf());
    } else if meta.is_dir() {
        let entries = match fs::read_dir(root) {
            Ok(rd) => rd,
            Err(e) => return errors.push(format!("{}: {e}", root.display())),
        };
        let mut children: Vec<PathBuf> = entries.filter_map(|e| e.ok()).map(|e| e.path()).collect();
        children.sort();
        for child in children {
            walk(&child, files, errors);
        }
    }
}

/// The result of searching one file.
pub enum FileResult {
    Matches(Vec<Match>),
    Binary(bool),
    Error(String),
}

pub fn search_file(path: &Path, cfg: &Config, pattern: &[u8]) -> FileResult {
    match fs::read(path) {
        Err(e) => FileResult::Error(format!("{}: {e}", path.display())),
        Ok(bytes) if looks_binary(&bytes) => FileResult::Binary(contains(
            &if cfg.ignore_case { bytes.to_ascii_lowercase() } else { bytes },
            pattern,
        )),
        Ok(bytes) => FileResult::Matches(search(&bytes, pattern, cfg.ignore_case)),
    }
}

/// Summary of a run, used for the exit code.
#[derive(Debug, Default, PartialEq)]
pub struct Outcome {
    pub matched: bool,
    pub errors: usize,
}

/// Searches every file in parallel and writes results to `out` in path order.
pub fn run(cfg: &Config, out: &mut dyn Write, err: &mut dyn Write) -> io::Result<Outcome> {
    let mut files = Vec::new();
    let mut walk_errors = Vec::new();
    for p in &cfg.paths {
        walk(p, &mut files, &mut walk_errors);
    }
    let mut outcome = Outcome { matched: false, errors: walk_errors.len() };
    for e in &walk_errors {
        writeln!(err, "rgrep: {e}")?;
    }

    let pattern: Vec<u8> = if cfg.ignore_case {
        cfg.pattern.to_ascii_lowercase().into_bytes()
    } else {
        cfg.pattern.clone().into_bytes()
    };
    let next = AtomicUsize::new(0);
    let (tx, rx) = mpsc::channel::<(usize, FileResult)>();
    let workers = cfg.threads.min(files.len()).max(1);

    thread::scope(|s| -> io::Result<()> {
        for _ in 0..workers {
            let tx = tx.clone();
            let (files, next, pattern) = (&files, &next, &pattern);
            s.spawn(move || {
                loop {
                    let i = next.fetch_add(1, Ordering::Relaxed);
                    let Some(path) = files.get(i) else { break };
                    if tx.send((i, search_file(path, cfg, pattern))).is_err() {
                        break; // the printer has gone; stop quietly
                    }
                }
            });
        }
        drop(tx); // so the loop below ends when every worker has finished

        // Results arrive in any order; print them in file order.
        let mut pending = BTreeMap::new();
        let mut want = 0;
        for (i, result) in rx {
            pending.insert(i, result);
            while let Some(result) = pending.remove(&want) {
                report(&files[want], result, cfg, out, err, &mut outcome)?;
                want += 1;
            }
        }
        Ok(())
    })?;
    out.flush()?;
    Ok(outcome)
}

fn report(
    path: &Path,
    result: FileResult,
    cfg: &Config,
    out: &mut dyn Write,
    err: &mut dyn Write,
    outcome: &mut Outcome,
) -> io::Result<()> {
    let name = path.display();
    match result {
        FileResult::Error(e) => {
            outcome.errors += 1;
            writeln!(err, "rgrep: {e}")?;
        }
        FileResult::Binary(hit) => {
            if hit {
                outcome.matched = true;
                if cfg.files_only {
                    writeln!(out, "{name}")?;
                } else if !cfg.count_only {
                    writeln!(out, "Binary file {name} matches")?;
                }
            }
        }
        FileResult::Matches(ms) => {
            if !ms.is_empty() {
                outcome.matched = true;
            }
            if cfg.count_only {
                writeln!(out, "{name}:{}", ms.len())?;
            } else if cfg.files_only {
                if !ms.is_empty() {
                    writeln!(out, "{name}")?;
                }
            } else {
                for m in ms {
                    write!(out, "{name}:{}:", m.line_no)?;
                    out.write_all(&m.line)?;
                    out.write_all(b"\n")?;
                }
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn args(s: &str) -> Vec<String> {
        s.split_whitespace().map(String::from).collect()
    }

    #[test]
    fn parses_flags_and_paths() {
        let c = Config::parse(args("-i -j 3 needle a b")).unwrap();
        assert!(c.ignore_case && !c.count_only);
        assert_eq!(c.threads, 3);
        assert_eq!(c.pattern, "needle");
        assert_eq!(c.paths, vec![PathBuf::from("a"), PathBuf::from("b")]);
    }

    #[test]
    fn defaults_and_errors() {
        assert_eq!(Config::parse(args("x")).unwrap().paths, vec![PathBuf::from(".")]);
        assert_eq!(Config::parse(args("-i")), Err(ArgError::MissingPattern));
        assert_eq!(Config::parse(args("-z x")), Err(ArgError::UnknownFlag("-z".into())));
        assert_eq!(Config::parse(args("-j 0 x")), Err(ArgError::BadThreads("0".into())));
        assert_eq!(Config::parse(args("-- -i")).unwrap().pattern, "-i");
        // after the pattern, anything is a path
        assert_eq!(Config::parse(args("x -i")).unwrap().paths, vec![PathBuf::from("-i")]);
    }

    #[test]
    fn substring_search() {
        assert!(contains(b"hello world", b"o w"));
        assert!(!contains(b"hello", b"hello!"));
        assert!(contains(b"", b""));
    }

    #[test]
    fn line_numbers_and_edges() {
        let ms = search(b"one\ntwo\nthree\n", b"t", false);
        let nums: Vec<usize> = ms.iter().map(|m| m.line_no).collect();
        assert_eq!(nums, vec![2, 3]);
        assert_eq!(search(b"", b"", false), vec![]);
        assert_eq!(search(b"no newline at end", b"end", false)[0].line_no, 1);
        assert_eq!(search(b"a\r\nb\r\n", b"a", false)[0].line, b"a".to_vec());
        assert_eq!(search(b"\n\n", b"", false).len(), 2);
    }

    #[test]
    fn ignore_case_is_ascii_only() {
        assert_eq!(search(b"Hello\nHELLO\nhelp", b"hello", true).len(), 2);
        assert_eq!(search(b"Hello", b"hello", false).len(), 0);
    }

    #[test]
    fn binary_detection() {
        assert!(looks_binary(b"ab\0cd"));
        assert!(!looks_binary(b"plain text"));
    }
}
```

`src/main.rs`:

```rust
use std::io::{self, BufWriter};
use std::process::ExitCode;

use rgrep::{Config, USAGE, run};

fn main() -> ExitCode {
    let cfg = match Config::parse(std::env::args().skip(1)) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("rgrep: {e}\n{USAGE}");
            return ExitCode::from(2);
        }
    };
    let stdout = io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    let mut err = io::stderr();
    match run(&cfg, &mut out, &mut err) {
        Ok(o) if o.errors > 0 => ExitCode::from(2),
        Ok(o) if o.matched => ExitCode::SUCCESS,
        Ok(_) => ExitCode::from(1),
        // A closed pipe (for example `rgrep x | head -1`) is not an error worth reporting.
        Err(e) if e.kind() == io::ErrorKind::BrokenPipe => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("rgrep: {e}");
            ExitCode::from(2)
        }
    }
}
```

`tests/cli.rs`:

```rust
use std::fs;
use std::path::PathBuf;
use std::process::Command;

/// A fresh directory with a few files, unique to each test.
fn fixture(name: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("rgrep-test-{name}-{}", std::process::id()));
    let _ = fs::remove_dir_all(&dir);
    fs::create_dir_all(dir.join("sub")).unwrap();
    fs::write(dir.join("a.txt"), "alpha\nbeta\ngamma alpha\n").unwrap();
    fs::write(dir.join("sub/b.txt"), "ALPHA\nnothing here\n").unwrap();
    fs::write(dir.join("sub/c.bin"), b"alpha\0\x01\x02").unwrap();
    dir
}

fn rgrep(args: &[&str], dir: &PathBuf) -> (String, String, i32) {
    let out = Command::new(env!("CARGO_BIN_EXE_rgrep"))
        .args(args)
        .current_dir(dir)
        .output()
        .unwrap();
    (
        String::from_utf8(out.stdout).unwrap(),
        String::from_utf8(out.stderr).unwrap(),
        out.status.code().unwrap(),
    )
}

#[test]
fn finds_lines_in_path_order() {
    let d = fixture("order");
    let (out, _, code) = rgrep(&["alpha", "."], &d);
    assert_eq!(out, "./a.txt:1:alpha\n./a.txt:3:gamma alpha\nBinary file ./sub/c.bin matches\n");
    assert_eq!(code, 0);
}

#[test]
fn ignore_case_and_count() {
    let d = fixture("count");
    let (out, _, _) = rgrep(&["-i", "-c", "alpha", "a.txt", "sub/b.txt"], &d);
    assert_eq!(out, "a.txt:2\nsub/b.txt:1\n");
}

#[test]
fn no_match_and_missing_file() {
    let d = fixture("codes");
    assert_eq!(rgrep(&["zebra", "."], &d).2, 1);
    let (_, err, code) = rgrep(&["alpha", "missing.txt"], &d);
    assert!(err.starts_with("rgrep: missing.txt:"), "{err}");
    assert_eq!(code, 2);
    assert_eq!(rgrep(&[], &d).2, 2);
}

#[test]
fn same_output_with_any_thread_count() {
    let d = fixture("threads");
    for i in 0..200 {
        fs::write(d.join(format!("sub/f{i:03}.txt")), format!("line {i}\nalpha {i}\n")).unwrap();
    }
    let one = rgrep(&["-j", "1", "alpha", "."], &d).0;
    for j in ["2", "8", "64"] {
        assert_eq!(rgrep(&["-j", j, "alpha", "."], &d).0, one);
    }
    assert_eq!(one.lines().count(), 2 + 1 + 200);
}
```

Design notes:

1. **Ownership.** The list of files, the configuration and the pattern are owned by `run` and
   only *borrowed* by the workers, which `thread::scope` makes possible: the scope guarantees
   every worker has finished before `run` returns, so the borrows cannot outlive the data.
   Each worker reads a file into a `Vec<u8>` it owns, and the matches it finds are moved
   through the channel to the printing thread; nothing is shared mutably, so there is no
   `Mutex` at all.
2. **Work sharing.** The `AtomicUsize` counter is the whole scheduler. It hands every index
   out exactly once, and `Relaxed` ordering suffices because the counter protects no other
   memory: the files list is read-only, and results travel through the channel, which does
   its own synchronisation.
3. **Ending.** The main thread drops its own `Sender` before receiving, so the `for` loop over
   the receiver ends exactly when the last worker finishes and drops its clone.
4. **Errors.** Per-file problems are values (`FileResult::Error`) sent like any other result;
   only failures to write output end the run, through `?`. `main` is the one place that turns
   outcomes into exit codes.
5. **Limits.** Whole files are read into memory, the reorder buffer is unbounded, and the walk
   is sequential: the stretch goals *Parallel walk* and *Bounded memory* remove these limits.
:::
