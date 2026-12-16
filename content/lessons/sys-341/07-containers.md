---
title: "Containers"
minutes: 100
objectives:
  - "Explain how a container differs from a virtual machine, and which kernel features build one"
  - "Use namespaces to give processes a private view of PIDs, host names, mounts and networks, and translate PIDs across nested namespaces"
  - "Limit a group of processes' CPU, memory and process count with cgroups, and predict CPU throttling"
  - "Explain how container images use layered overlay file systems with whiteouts and copy-up"
  - "Assess container isolation: capabilities, seccomp, user namespaces, and when a VM is the safer choice"
---

Run `docker run --rm alpine ps` and, in well under a second, you see a process list in which `ps`
itself is PID 1, alone in its own little world, with its own host name and its own root
directory full of Alpine Linux files. Now run `docker run --rm alpine uname -r`: it prints the
version of *your* kernel. There is no second kernel, no virtual CPU, no emulated disk. A
container is a set of ordinary processes, scheduled by the same kernel as everything else, which
the kernel has been told to lie to: about which other processes exist, what the file system looks
like, which network interfaces there are, and how much CPU and memory there is. This lesson takes
those lies apart one by one, and at the end you will be able to build a container in about forty
lines of C.

## A container is a process with a restricted view

A virtual machine (lesson 6) virtualises the **hardware**: each guest runs its own kernel. A
**container** virtualises the **operating system**: all containers on a host share one kernel,
and the kernel gives each group of processes a private view of its resources. Four families of
Linux kernel features do the work:

| Feature | Controls | Example |
|---|---|---|
| **Namespaces** | what a process can *see* | its own PID 1, host name, mount table, network stack |
| **Control groups** (cgroups) | how much it can *use* | at most half a CPU and 512 MiB of memory |
| **Root file system** (`pivot_root`, overlay mounts) | which *files* it has | an Alpine or Ubuntu image instead of the host's `/` |
| **Security policy** (capabilities, seccomp, LSMs) | what it may *do* | no loading kernel modules, no `reboot` |

| | Virtual machine | Container |
|---|---|---|
| Kernel | one per VM | shared with the host |
| Start-up | seconds (boot a kernel) | milliseconds (fork and exec) |
| Memory overhead | a whole guest OS | almost none |
| Guest OS | any (Linux on Windows, xv6 on Linux) | same kernel as the host |
| Isolation boundary | the hypervisor, a small interface | the whole system-call interface of the kernel |

The last row is the important trade-off, and we return to it at the end.

## Namespaces: private views

A **namespace** wraps one global resource so that processes inside it see their own isolated
instance. Linux has eight kinds, each added over a decade:

| Namespace | Flag | Isolates | Since |
|---|---|---|---|
| Mount | `CLONE_NEWNS` | the mount table (what is mounted where) | 2002 |
| UTS | `CLONE_NEWUTS` | host name and domain name | 2006 |
| IPC | `CLONE_NEWIPC` | System V IPC objects and POSIX message queues | 2006 |
| PID | `CLONE_NEWPID` | process IDs | 2008 |
| Network | `CLONE_NEWNET` | interfaces, routing tables, ports, firewall rules | 2009 |
| User | `CLONE_NEWUSER` | user and group IDs, and capabilities | 2013 |
| Cgroup | `CLONE_NEWCGROUP` | the view of the cgroup hierarchy | 2016 |
| Time | `CLONE_NEWTIME` | the boot-time and monotonic clocks | 2020 |

Three system calls use them. `clone(fn, stack, flags, arg)` creates a child process (it is the
general form of `fork`); each `CLONE_NEW*` flag puts the child in a *new* namespace of that kind.
`unshare(flags)` moves the caller into new namespaces. `setns(fd, type)` joins an existing one,
named by a file in `/proc/<pid>/ns/`; this is how `docker exec` runs a command inside a running
container. A namespace lives as long as some process (or open file) refers to it.

The command-line tool `unshare` makes this easy to try (root needed, on any Linux machine):

```text
$ sudo unshare --pid --fork --mount-proc --uts bash
# hostname box1
# hostname
box1
# ps -o pid,comm
    PID COMMAND
      1 bash
      8 ps
# exit
$ hostname
mylaptop
```

Inside, `bash` is PID 1 and the host name change stays inside the UTS namespace. `--fork` is
needed because a process never changes its *own* PID namespace: `unshare` creates the namespace,
and its *next child* becomes PID 1 there. `--mount-proc` mounts a fresh `/proc` in a new mount
namespace, because `ps` reads `/proc`, and the host's `/proc` would show every process on the
machine.

### PID namespaces nest

PID namespaces form a tree. A process has a PID in its own namespace **and in every ancestor**, so
the host can still see and manage every container's processes, while a container sees only its
own descendants. The first process in a new PID namespace gets PID 1 there and inherits the duties
of `init` (sys-241): orphans in the namespace are re-parented to it, and if it exits, the kernel
kills every other process in the namespace. A process whose parent is outside its namespace sees
its parent's PID as 0.

```python run
class PidNS:
    def __init__(self, parent=None):
        self.parent, self.next_pid = parent, 1

    def chain(self):                      # this namespace and all its ancestors
        ns, out = self, []
        while ns:
            out.append(ns); ns = ns.parent
        return out

class Proc:
    def __init__(self, name, ns):
        self.name, self.ns = name, ns
        self.pids = {}                    # namespace -> pid in that namespace
        for n in ns.chain():              # allocate a PID at every level
            self.pids[n] = n.next_pid; n.next_pid += 1

    def pid_seen_from(self, viewer_ns):
        return self.pids.get(viewer_ns)   # None: invisible from there

host = PidNS(); host.next_pid = 4240     # pretend the host has been up a while
c1 = PidNS(host)
nested = PidNS(c1)                        # a container inside a container
procs = [Proc("container init", c1), Proc("nginx worker", c1),
         Proc("inner init", nested), Proc("host sshd", host)]
for p in procs:
    view = {name: p.pid_seen_from(ns) for name, ns in
            [("host", host), ("c1", c1), ("nested", nested)]}
    print(f"{p.name:15} " + "  ".join(f"{k}={v}" for k, v in view.items()))
```

:::example Translating PIDs
**Problem.** Using the output above: an administrator on the host runs `kill 4242`. Which process
dies? And if inner init was started by the nginx worker in `c1`, what does `getppid()` return
inside inner init?

**Plan.** The host sees every process by its host PID; a parent outside the caller's namespace
appears as 0.

**Solution.**

1. Host PIDs were handed out from 4240: container init 4240, nginx worker 4241, inner init 4242,
   host sshd 4243. So `kill 4242` sends the signal to **inner init**, which inside its own
   namespace is PID 1 and inside `c1` is PID 3.
2. Inner init's parent is a process of `c1`, which is not in the namespace `nested`, so inside
   `nested` it cannot be named: `getppid()` returns **0**.

**Check.** The host can name every process (that is how `docker stop` signals a container's
init), but `c1` cannot see `host sshd` at all, and `nested` can see only its own process. Each
namespace sees a subtree, which is exactly what makes it safe to give a container its own PID 1.
And when inner init (PID 1 in `nested`) exits, every other process in `nested` is killed, so
container runtimes make sure the container's init reaps zombies and passes signals on; small
programs such as `tini` exist just to do that.
:::

The **network** namespace deserves a sentence: a new one contains only a loopback interface, down.
Runtimes create a **veth pair** (a virtual cable with one end in each namespace), connect the host
end to a software bridge, and give the container end an address; port publishing (`-p 8080:80`)
is a NAT rule on the host. The **user** namespace maps user IDs: inside, a process can be root
(UID 0) with all capabilities over the namespace's resources, while outside it is an unprivileged
UID such as 100000. That mapping, written to `/proc/<pid>/uid_map` as lines such as
`0 100000 65536`, is what lets "rootless" containers run without any real root privilege.

## Control groups: how much a container may use

Namespaces hide things; they do not stop a container from using every CPU, all the memory, or
creating a million processes. **Control groups** (**cgroups**) do. In cgroup version 2, the
current version, the groups form a single tree of directories under `/sys/fs/cgroup`. Every
process belongs to exactly one cgroup (listed in its `cgroup.procs` file), and **controllers**
enforce limits written in files:

| File | Meaning |
|---|---|
| `cpu.max` | `"quota period"` in microseconds: at most `quota` CPU time per `period`, e.g. `50000 100000` is half a CPU; `max` means no limit |
| `cpu.weight` | relative share (1–10000, default 100) when CPUs are contended |
| `memory.max` | hard memory limit; beyond it the kernel reclaims, then kills a process (OOM) |
| `memory.high` | soft limit: above it the group is throttled and reclaimed aggressively |
| `pids.max` | maximum number of processes (stops fork bombs) |
| `io.max` | bandwidth and operations-per-second limits per block device |

Limits apply to a group *and everything below it*: a child cgroup can never use more than its
parent allows. A controller must be enabled for a subtree by writing to the parent's
`cgroup.subtree_control` (for example `+cpu +memory`).

```text
$ sudo mkdir /sys/fs/cgroup/demo
$ echo "50000 100000" | sudo tee /sys/fs/cgroup/demo/cpu.max
$ echo 100M | sudo tee /sys/fs/cgroup/demo/memory.max
$ echo $$ | sudo tee /sys/fs/cgroup/demo/cgroup.procs      # move this shell in
$ timeout 3 sh -c 'while :; do :; done'                     # spin for 3 seconds
$ cat /sys/fs/cgroup/demo/cpu.stat
usage_usec 1503217
user_usec 1502640
system_usec 577
nr_periods 30
nr_throttled 30
throttled_usec 1491870
```

In 3 seconds of wall time the busy loop received 1.5 seconds of CPU: it was **throttled** in all
30 periods, for about 50 ms each. The CPU controller enforces `cpu.max` as a budget per period:
the group may run until it has used `quota` microseconds *in total, across all its threads and
CPUs*, and is then taken off the CPU until the next period starts and the budget refills. This is
a scheduler policy just like those in lesson 3, applied to a group instead of a process.

:::example Why a half-CPU container can feel slow on a big machine
**Problem.** A container with `cpu.max = 50000 100000` (half a CPU) runs a server whose 3 worker
threads are busy with background work, on a machine with many idle CPUs. A request that needs
10 ms of CPU arrives 10 ms into a period and gets a thread of its own. When does it finish?

**Plan.** Track the group's 50 ms budget through the period: how much the busy threads have
used when the request arrives, and how fast 4 threads use the rest.

**Solution.**

1. From 0 to 10 ms, 3 busy threads use 3 ms of budget per millisecond: 30 ms used, **20 ms** left.
2. From 10 ms, 4 threads run in parallel and use 4 ms of budget per millisecond, so the remaining
   20 ms lasts only **5 ms** of wall time. The request has had 5 ms of CPU.
3. At 15 ms the budget is gone and the *whole group* is throttled until the period ends at 100 ms.
4. At 100 ms the budget refills; the request needs 5 ms more and finishes at **105 ms**: a latency
   of 95 ms for 10 ms of work, although CPUs sat idle the whole time.

```python run
def run(threads, quota, period, ncpus=64):
    """threads: list of (arrival_ms, work_ms). Returns each thread's finish time."""
    left = [w for _, w in threads]
    finish, t, budget = {}, 0, 0
    while len(finish) < len(threads):
        if t % period == 0:                              # a new period: refill the budget
            budget = quota if quota is not None else float("inf")
        runnable = [i for i, (a, _) in enumerate(threads) if a <= t and left[i] > 0][:ncpus]
        allowed = runnable[:int(min(len(runnable), budget))]
        for i in allowed:
            left[i] -= 1
            if left[i] == 0:
                finish[i] = t + 1
        budget -= len(allowed)
        t += 1
    return [finish[i] for i in range(len(threads))]

request = (10, 10)                                       # arrives at 10 ms, needs 10 ms
busy = [(0, 300)] * 3
for label, threads, quota in [("alone, no limit", [request], None),
                              ("alone, half a CPU", [request], 50),
                              ("3 busy threads, no limit", busy + [request], None),
                              ("3 busy threads, half a CPU", busy + [request], 50)]:
    done = run(threads, quota, 100)[-1]
    print(f"{label:27}: request finishes at {done:3} ms, latency {done - request[0]} ms")
```

**Check.** Alone, the request fits easily within the budget either way (latency 10 ms). With busy
neighbours in the same cgroup, the same 10 ms of work takes 95 ms. This is a well-known
production problem: CPU limits that look generous on average cause long tail latencies for
multi-threaded programs. Teams often prefer `cpu.weight` (a share, which never leaves idle CPUs
unused), or a shorter period so that a throttled group waits less.
:::

## Images and overlay file systems

A container also needs its own root file system: the Alpine or Ubuntu files it expects. The
runtime mounts the container's files at some directory and then calls **`pivot_root`**, which
swaps the mount namespace's root to that directory and lets the old root be unmounted, so the
host's files become unreachable. (The older `chroot` changes only one process's idea of `/`, and a
privileged process can escape it; `pivot_root` in a private mount namespace removes the old root
entirely.)

Copying a 100 MB image for every container would be slow and wasteful, so images are built from
read-only **layers**, and each container gets a thin writable layer on top, combined by the
**overlay** file system:

```text
$ sudo mount -t overlay overlay \
      -o lowerdir=/img/app:/img/base,upperdir=/c1/upper,workdir=/c1/work /c1/merged
```

`lowerdir` lists read-only layers, **leftmost on top**; `upperdir` is the writable layer; the
merged view appears at `/c1/merged`. The rules:

* **Lookup:** a path is taken from the topmost layer that has it.
* **Directories merge:** listing a directory shows the union of that directory in all layers.
* **Copy-up:** writing to a file that exists only in a lower layer first copies the whole file
  into the upper layer, then writes there; lower layers never change. (Hence the cost of the first
  write to a large file in a container.)
* **Whiteouts:** deleting a file that exists in a lower layer creates a **whiteout** in the upper
  layer, a special character device with device number 0/0, which hides the lower file.
* **Opaque directories:** removing a directory and creating a new one with the same name marks the
  upper directory **opaque** (extended attribute `trusted.overlay.opaque` set to `y`), so the lower
  layers' contents of that directory are hidden.

Each layer of an image is a tarball identified by the SHA-256 hash of its contents, so identical
layers are stored and downloaded once and shared by every image and container that uses them. The
**Open Container Initiative** (OCI) standardises the image format and the runtime interface: a
**runtime** such as `runc` takes a root file system and a JSON configuration (namespaces, cgroup
limits, mounts, security settings) and creates the container; higher layers such as containerd,
Docker and Kubernetes manage images and fleets on top.

```python run
WHITEOUT = object()

layers = [                                    # top (writable) first
    {"/etc/motd": "welcome to c1", "/app/tmp.log": WHITEOUT},
    {"/app/server.py": "print('v2')", "/app/tmp.log": "old log"},
    {"/etc/motd": "base image", "/etc/passwd": "root:x:0:0", "/app/server.py": "print('v1')"},
]

def lookup(path):
    for depth, layer in enumerate(layers):
        if path in layer:
            v = layer[path]
            return None if v is WHITEOUT else (v, depth)
    return None

def listdir(d):
    seen, out = set(), []
    for layer in layers:
        for p, v in layer.items():
            if p.rsplit("/", 1)[0] == d and p not in seen:
                seen.add(p)
                if v is not WHITEOUT:
                    out.append(p.rsplit("/", 1)[1])
    return sorted(out)

def write(path, data):
    if lookup(path) and lookup(path)[1] > 0:
        print(f"  copy-up {path} from layer {lookup(path)[1]}")
    layers[0][path] = data

for p in ["/etc/motd", "/etc/passwd", "/app/server.py", "/app/tmp.log"]:
    print(f"{p:16} -> {lookup(p)}")
print("ls /app:", listdir("/app"), "  ls /etc:", listdir("/etc"))
write("/etc/passwd", "root:x:0:0\nweb:x:33:33")
print("/etc/passwd now from layer", lookup("/etc/passwd")[1], "; base layer unchanged:",
      layers[2]["/etc/passwd"] == "root:x:0:0")
```

## Isolation and its limits

Because every container shares the host's kernel, **the container boundary is the system-call
interface**: about 450 system calls, file systems, drivers and network protocols, any of which may
have a bug. A process that is root inside a container without a user namespace is root as far as
the kernel is concerned. Runtimes therefore stack several defences:

* **Capabilities.** Linux splits root's power into about 40 **capabilities**, such as
  `CAP_NET_ADMIN` (configure networking), `CAP_SYS_ADMIN` (mount and much more) and
  `CAP_SYS_MODULE` (load kernel modules). Containers get a small subset by default.
* **seccomp.** A **seccomp** filter, a small BPF program attached to a process, inspects every
  system call's number and arguments and allows it, fails it with an error, or kills the process.
  Docker's default profile blocks a few dozen rarely needed, risky calls (for example `kexec_load`,
  `reboot`, `mount` for unprivileged containers).
* **Linux Security Modules** such as AppArmor and SELinux add mandatory access-control rules.
* **User namespaces** make "root in the container" an unprivileged user outside.
* **No new privileges**, read-only root file systems, and dropping set-user-ID programs further
  shrink what an attacker can do.

Even so, container escapes happen: a kernel bug reachable through an allowed system call, or a
runtime bug (in 2019, a flaw in `runc` let a malicious container overwrite the host's `runc` binary
and gain root on the host). Where tenants do not trust each other, such as a public cloud running
strangers' code, the industry puts a **hypervisor boundary** back: **gVisor** (Google) runs each
container on a user-space kernel written in Go that implements the Linux system-call interface
itself and makes only a small set of calls to the real kernel; **Kata Containers** and **Firecracker**
(lesson 6) run each container or function in its own lightweight VM. These keep the container
workflow (images, fast start, orchestration) with VM-grade isolation.

Here is a container built from first principles, in C. Prepare a root file system first, for
example by exporting the files of an Alpine image into `/tmp/rootfs`.

```c
#define _GNU_SOURCE
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <sys/mount.h>
#include <sys/wait.h>
#include <unistd.h>

static char stack[1 << 20];                         /* the child's stack */

static int child(void *arg) {
    char **argv = arg;
    sethostname("box", 3);                          /* private: CLONE_NEWUTS */
    mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL);   /* don't leak mounts to the host */
    if (chroot("/tmp/rootfs") != 0 || chdir("/") != 0) { perror("chroot"); return 1; }
    mount("proc", "/proc", "proc", 0, NULL);        /* a /proc for the new PID namespace */
    execv(argv[0], argv);
    perror("execv");
    return 127;
}

int main(int argc, char *argv[]) {
    int flags = CLONE_NEWPID | CLONE_NEWUTS | CLONE_NEWNS | CLONE_NEWIPC | CLONE_NEWNET | SIGCHLD;
    pid_t pid = clone(child, stack + sizeof stack, flags, argv + 1);
    if (pid < 0) { perror("clone"); return 1; }
    printf("host sees the container's init as PID %d\n", (int)pid);
    waitpid(pid, NULL, 0);
    return 0;
}
```

```text
$ gcc -Wall -o minibox minibox.c
$ sudo ./minibox /bin/sh
host sees the container's init as PID 51234
/ # hostname
box
/ # ps
PID   USER     TIME  COMMAND
    1 root      0:00 /bin/sh
    2 root      0:00 ps
/ # ip link
1: lo: <LOOPBACK> mtu 65536 qdisc noop state DOWN qlen 1000
    link/loopback 00:00:00:00:00:00 brd 00:00:00:00:00:00
/ # exit
```

The shell is PID 1 with its own host name, its own `/`, and a network namespace containing only a
loopback interface that is down. Missing for a real container: cgroup limits (write the child's
PID into a cgroup's `cgroup.procs`), `pivot_root` instead of `chroot`, an overlay root, dropped
capabilities, a seccomp filter and a user namespace. Each is a few more system calls, and the
project's stretch goals walk through them.

:::warning Common mistakes
1. **Calling a container a lightweight VM.** It has no kernel of its own; it cannot run a
   different operating system, and a kernel bug affects every container on the host.
2. **Expecting `unshare(CLONE_NEWPID)` to change the caller's PID.** Only children created after it
   enter the new PID namespace.
3. **Forgetting `/proc`.** Tools such as `ps` read `/proc`; without remounting it in the new mount
   namespace they show the host's processes.
4. **Treating `chroot` as a security boundary.** A privileged process can escape it; use
   `pivot_root` in a private mount namespace, and drop privileges.
5. **Reading `cpu.max` as a share.** It is a hard budget per period across all threads; a
   multi-threaded program can exhaust it early in the period and stall for the rest.
6. **Running as root in a container without a user namespace**, and assuming it is harmless.
7. **Writing large files into a container's image layers.** The first write copies the whole file
   up into the writable layer; put data in volumes (bind mounts) instead.
:::

:::quiz Quick check
- q: "Which statements about containers are true? Select all that apply."
  type: multi
  options: ["All containers on a host share the host's kernel", "`uname -r` in a container shows the host's kernel version", "A Linux host can run a Windows container natively on its own kernel", "A container's processes are visible from the host's PID namespace"]
  answer: [A, B, D]
  solution: |
    1. A and B: a container is processes on the host kernel, so the kernel version it reports is the host's.
    2. D: PID namespaces nest, and the host's (root) namespace sees every process, with its host PID.
    3. C is false: Windows programs need a Windows kernel, which requires a VM on a Linux host.
- q: "A cgroup has `cpu.max` set to `25000 100000`. On an otherwise idle 8-CPU machine, at most how much CPU time can its processes use per second?"
  options: ["0.25 seconds", "2 seconds", "8 seconds", "25 seconds"]
  answer: A
  solution: |
    1. The quota is 25,000 µs per 100,000 µs period, in total across all threads and CPUs.
    2. A second has 10 periods, so at most 10 × 25 ms = 250 ms = **0.25 s** (A), however many CPUs are idle.
    3. B multiplies by the number of CPUs, which `cpu.max` does not do; C ignores the limit entirely; D confuses microseconds and milliseconds.
- q: "In an overlay mount with `lowerdir=/img/app:/img/base`, a file `/etc/motd` exists in `/img/base` only. A process in the container deletes it. What happens?"
  options: ["The file is deleted from `/img/base`", "A whiteout for `/etc/motd` is created in the upper layer, hiding the lower file", "The deletion fails because lower layers are read-only", "The file is moved to `/img/app`"]
  answer: B
  solution: |
    1. Lower layers are never modified (A and D are wrong), but deletion must still appear to work (C is wrong).
    2. Overlayfs records the deletion in the writable upper layer as a whiteout (a 0/0 character device), which hides the lower file in the merged view: **B**.
    3. The image layer stays intact and can be shared by other containers.
- q: "Why does `unshare --pid` need `--fork` to give you a shell that is PID 1?"
  options: ["Because `fork` is faster than `clone`", "Because a process never moves into a new PID namespace itself; only its children created afterwards do", "Because PID 1 must be a child of `init`", "Because `--fork` mounts `/proc`"]
  answer: B
  solution: |
    1. A process's PID is fixed for its lifetime, so `unshare(CLONE_NEWPID)` cannot give the caller a new PID.
    2. It arranges for the caller's *next* child to be the first process, PID 1, of the new namespace; `--fork` creates that child to run the shell. So **B**.
    3. D describes `--mount-proc`; A and C are not reasons.
:::

## Exercises

:::exercise [easy] Read and write `cpu.max`
Write `cpus(cpu_max)` returning the number of CPUs a `cpu.max` string allows (`quota / period` as a
float), or `None` for `"max ..."`; and `make_cpu_max(n, period=100000)` returning the string for
`n` CPUs (an integer quota in microseconds), or `"max <period>"` when `n` is `None`.

```python starter
def cpus(cpu_max):
    pass

def make_cpu_max(n, period=100000):
    pass
```

```python tests
assert cpus("50000 100000") == 0.5
assert cpus("200000 100000") == 2.0, "a quota may exceed the period: two CPUs' worth"
assert cpus("max 100000") is None
assert cpus("25000 50000") == 0.5
assert make_cpu_max(0.5) == "50000 100000"
assert make_cpu_max(1.5, period=200000) == "300000 200000"
assert make_cpu_max(None) == "max 100000"
assert cpus(make_cpu_max(0.25)) == 0.25
```

:::solution
```python
def cpus(cpu_max):
    quota, period = cpu_max.split()
    if quota == "max":
        return None
    return int(quota) / int(period)

def make_cpu_max(n, period=100000):
    if n is None:
        return f"max {period}"
    return f"{round(n * period)} {period}"
```
Container tools hide this file behind options such as Docker's `--cpus=1.5`, which writes
`150000 100000`. A quota larger than the period is allowed and means several CPUs' worth of time
per period, which a multi-threaded group can use in parallel.
:::
:::

:::exercise [easy] Decode clone flags
Using the flag values below, write `namespaces(flags)` returning the sorted list of namespace names
whose bits are set (ignore other bits), and `flags_for(names)` returning the OR of their flags.

```python starter
NS_FLAGS = {"time": 0x00000080, "mnt": 0x00020000, "cgroup": 0x02000000, "uts": 0x04000000,
            "ipc": 0x08000000, "user": 0x10000000, "pid": 0x20000000, "net": 0x40000000}

def namespaces(flags):
    pass

def flags_for(names):
    pass
```

```python tests
assert namespaces(0x20000000 | 0x04000000) == ["pid", "uts"]
assert namespaces(0) == []
assert namespaces(0x11 | 0x40000000) == ["net"], "SIGCHLD (17) and other bits are not namespaces"
assert flags_for(["pid", "uts", "mnt", "ipc", "net"]) == 0x6C020000
assert flags_for([]) == 0
assert namespaces(flags_for(list(NS_FLAGS))) == sorted(NS_FLAGS)
```

:::solution
```python
NS_FLAGS = {"time": 0x00000080, "mnt": 0x00020000, "cgroup": 0x02000000, "uts": 0x04000000,
            "ipc": 0x08000000, "user": 0x10000000, "pid": 0x20000000, "net": 0x40000000}

def namespaces(flags):
    return sorted(n for n, bit in NS_FLAGS.items() if flags & bit)

def flags_for(names):
    out = 0
    for n in names:
        out |= NS_FLAGS[n]
    return out
```
These are the real values from Linux's `<linux/sched.h>`. The low byte of `clone`'s flags holds the
signal sent to the parent when the child exits (`SIGCHLD`, 17 = `0x11`, makes it behave like a
`fork` child). `CLONE_NEWTIME` had to squeeze into a low bit (`0x80`) because the high bits had all
been used by the time it arrived in 2020.
:::
:::

:::exercise [medium] Nested PID namespaces
Implement `PidSpace` with: `new_ns(parent_ns)` returning a new namespace id (namespace 0 is the
root, created automatically); `spawn(ns, parent_proc)` creating a process in namespace `ns` whose
parent is the process `parent_proc` (or `None`), allocating the next PID (starting at 1) in `ns`
and in every ancestor namespace, and returning a process id (any unique handle); `pid(proc, ns)`
returning the process's PID as seen from `ns` (or `None` if it is not visible there); and
`getppid(proc)` returning the parent's PID as seen from the process's own namespace (0 if the
parent is not visible there, or there is no parent).

```python starter
class PidSpace:
    def __init__(self):
        pass

    def new_ns(self, parent_ns):
        pass

    def spawn(self, ns, parent_proc):
        pass

    def pid(self, proc, ns):
        pass

    def getppid(self, proc):
        pass
```

```python tests
s = PidSpace()
init = s.spawn(0, None)
sh = s.spawn(0, init)
c = s.new_ns(0)
cinit = s.spawn(c, sh)
app = s.spawn(c, cinit)
assert s.pid(init, 0) == 1 and s.pid(sh, 0) == 2
assert s.pid(cinit, c) == 1 and s.pid(cinit, 0) == 3
assert s.pid(app, c) == 2 and s.pid(app, 0) == 4
assert s.pid(sh, c) is None, "the container cannot see the host shell"
assert s.getppid(app) == 1
assert s.getppid(cinit) == 0, "its parent is outside the container"
assert s.getppid(sh) == 1 and s.getppid(init) == 0
inner = s.new_ns(c)
x = s.spawn(inner, app)
assert (s.pid(x, inner), s.pid(x, c), s.pid(x, 0)) == (1, 3, 5)
assert s.pid(app, inner) is None
other = s.new_ns(0)
y = s.spawn(other, init)
assert s.pid(y, other) == 1 and s.pid(y, c) is None and s.pid(y, 0) == 6
```

:::hint
Store `ns_parent[ns]`, `next_pid[ns]`, and for each process a dict `pids[proc] = {ns: pid}` plus
`home[proc]` and `parent[proc]`. To spawn, walk from `ns` up through `ns_parent` to the root,
allocating at each level.
:::

:::solution
```python
class PidSpace:
    def __init__(self):
        self.ns_parent = {0: None}
        self.next_pid = {0: 1}
        self.pids, self.home, self.parent = {}, {}, {}
        self.count = 0

    def new_ns(self, parent_ns):
        ns = len(self.ns_parent)
        self.ns_parent[ns] = parent_ns
        self.next_pid[ns] = 1
        return ns

    def spawn(self, ns, parent_proc):
        proc = self.count
        self.count += 1
        self.pids[proc] = {}
        n = ns
        while n is not None:
            self.pids[proc][n] = self.next_pid[n]
            self.next_pid[n] += 1
            n = self.ns_parent[n]
        self.home[proc], self.parent[proc] = ns, parent_proc
        return proc

    def pid(self, proc, ns):
        return self.pids[proc].get(ns)

    def getppid(self, proc):
        par = self.parent[proc]
        if par is None:
            return 0
        return self.pids[par].get(self.home[proc]) or 0
```
In the kernel, each `struct pid` holds an array of `(namespace, number)` pairs, one per level,
which is this dict. Allocating at every ancestor level is what keeps a container's processes
manageable from the host, and the visibility rule ("only your namespace and its descendants") is
simply "does the process have an entry for my namespace?".
:::
:::

:::exercise [medium] An overlay file system
Implement `Overlay(lowers)` where `lowers` is a list of read-only layers, **top first**, each a
dict from path to file contents (strings). Paths are absolute, like `"/etc/motd"`; a directory is
implied by the files under it, but a layer may also contain the key `("opaque", "/dir")` set to
`True` to mark that directory opaque. The overlay has its own writable `upper` dict. Implement
`read(path)` (contents or `None`), `write(path, data)` (always into `upper`), `delete(path)`
(record a whiteout in `upper` if any lower layer has the file, otherwise just remove it from
`upper`), `rmdir_mkdir(d)` (make `d` an empty opaque directory in `upper`: remove everything under
it from `upper` and mark it opaque) and `listdir(d)` (sorted names of entries directly under `d`).

```python starter
WHITEOUT = "<whiteout>"

class Overlay:
    def __init__(self, lowers):
        pass

    def read(self, path):
        pass

    def write(self, path, data):
        pass

    def delete(self, path):
        pass

    def rmdir_mkdir(self, d):
        pass

    def listdir(self, d):
        pass
```

```python tests
base = {"/etc/motd": "base", "/etc/passwd": "root", "/var/log/a": "1", "/var/log/b": "2"}
app = {"/etc/motd": "app", "/srv/app.py": "v1"}
o = Overlay([app, base])
assert o.read("/etc/motd") == "app" and o.read("/etc/passwd") == "root"
assert o.listdir("/etc") == ["motd", "passwd"] and o.listdir("/") == ["etc", "srv", "var"]
o.write("/etc/passwd", "root\nweb")
assert o.read("/etc/passwd") == "root\nweb" and base["/etc/passwd"] == "root", "copy-up"
o.delete("/etc/motd")
assert o.read("/etc/motd") is None and o.listdir("/etc") == ["passwd"]
assert app["/etc/motd"] == "app", "lower layers never change"
o.write("/tmp/x", "1"); o.delete("/tmp/x")
assert o.read("/tmp/x") is None and "/tmp/x" not in o.upper, "no whiteout needed"
o.rmdir_mkdir("/var/log")
assert o.listdir("/var/log") == [] and o.read("/var/log/a") is None
o.write("/var/log/c", "3")
assert o.listdir("/var/log") == ["c"] and o.listdir("/var") == ["log"]
o.write("/etc/motd", "new")
assert o.read("/etc/motd") == "new", "writing over a whiteout recreates the file"
```

:::hint
Search the layers in order `[upper] + lowers`. For each layer, first check whether the path is
hidden by an opaque marker in that layer: if a layer marks some ancestor directory of the path
opaque, lower layers must not be consulted for it. A helper `layers_for(path)` that returns the
layers to search, stopping after the first one that has an opaque ancestor, keeps `read` and
`listdir` simple.
:::

:::solution
```python
WHITEOUT = "<whiteout>"

class Overlay:
    def __init__(self, lowers):
        self.lowers = lowers
        self.upper = {}

    def _ancestors(self, path):
        parts = path.strip("/").split("/")
        return ["/" + "/".join(parts[:i]) for i in range(1, len(parts))]

    def _layers_for(self, path):
        out = []
        for layer in [self.upper] + self.lowers:
            out.append(layer)
            if any(layer.get(("opaque", a)) for a in self._ancestors(path) + [path]):
                break
        return out

    def read(self, path):
        for layer in self._layers_for(path):
            if path in layer:
                v = layer[path]
                return None if v == WHITEOUT else v
        return None

    def write(self, path, data):
        self.upper[path] = data

    def delete(self, path):
        self.upper.pop(path, None)
        if any(path in layer for layer in self.lowers):
            self.upper[path] = WHITEOUT

    def rmdir_mkdir(self, d):
        for k in [k for k in self.upper if isinstance(k, str) and k.startswith(d + "/")]:
            del self.upper[k]
        self.upper[("opaque", d)] = True

    def listdir(self, d):
        prefix = d.rstrip("/") + "/"
        names = set()
        candidates = set()
        for layer in [self.upper] + self.lowers:
            candidates |= {k for k in layer if isinstance(k, str) and k.startswith(prefix)}
        for path in candidates:
            name = path[len(prefix):].split("/")[0]
            child = prefix + name
            if path == child:
                if self.read(child) is not None:
                    names.add(name)
            elif self.read(path) is not None:       # a file deeper down keeps the directory
                names.add(name)
        return sorted(names)
```
The real overlayfs does the same three things: it searches layers top-down, honours whiteouts, and
stops descending into lower layers at an opaque directory. Copy-up appears here as a simple write
into `upper`, because our files are whole strings; on disk, the first write to a 1 GB lower-layer
file really does copy 1 GB, which is why databases in containers keep their data in a volume.
:::
:::

:::exercise [hard] Memory limits in a cgroup tree
Model cgroup v2 memory control. `Cgroups()` starts with a root cgroup `"/"` with no limit.
Implement `mkdir(path, max_bytes=None)` (the parent must exist; `None` means no limit),
`add_proc(pid, path)`, `charge(pid, n)` and `uncharge(pid, n)`. Usage is counted per process and
summed up the tree: a cgroup's usage is the total of all processes in it and its descendants.
`charge` adds `n` bytes to the process. If that makes any cgroup on the path from the process's
cgroup to the root exceed its limit, the kernel runs the **OOM killer** in the *highest* such
cgroup (the one whose limit is broken that is closest to the root): it kills the process in that
cgroup's subtree with the largest usage (ties: the lowest PID), freeing all its memory, and repeats
until no limit on the path is exceeded. `charge` returns the list of killed PIDs (possibly
including the charging process itself). Add `usage(path)` and `alive(pid)`.

```python starter
class Cgroups:
    def __init__(self):
        pass

    def mkdir(self, path, max_bytes=None):
        pass

    def add_proc(self, pid, path):
        pass

    def charge(self, pid, n):
        pass

    def uncharge(self, pid, n):
        pass

    def usage(self, path):
        pass

    def alive(self, pid):
        pass
```

```python tests
c = Cgroups()
c.mkdir("/web", 100)
c.mkdir("/web/a", 80)
c.mkdir("/web/b")
c.mkdir("/db", None)
c.add_proc(1, "/web/a"); c.add_proc(2, "/web/a"); c.add_proc(3, "/web/b"); c.add_proc(4, "/db")
assert c.charge(1, 50) == [] and c.charge(2, 20) == [] and c.charge(3, 25) == []
assert c.usage("/web") == 95 and c.usage("/web/a") == 70 and c.usage("/") == 95
assert c.charge(2, 15) == [1], "/web/a at 85 > 80: kill its biggest process, pid 1"
assert not c.alive(1) and c.usage("/web/a") == 35 and c.usage("/web") == 60
assert c.charge(3, 50) == [3], "/web at 110 > 100: pid 3 (75) is the biggest in /web"
assert c.usage("/web") == 35
assert c.charge(4, 10**9) == [], "/db has no limit"
c.uncharge(4, 10**9 - 5)
assert c.usage("/db") == 5 and c.usage("/") == 40
try:
    c.mkdir("/nope/x")
    assert False, "the parent must exist"
except ValueError:
    pass
d = Cgroups()
d.mkdir("/x", 10)
d.add_proc(7, "/x"); d.add_proc(8, "/x")
d.charge(7, 5)
assert d.charge(8, 5) == [], "exactly at the limit is fine"
assert d.charge(8, 1) == [8], "8 now uses 6 > 5: it is the biggest, so it is killed"
```

:::hint
Keep `procs: pid -> (cgroup path, usage)`. `usage(path)` sums the usage of processes whose cgroup
is `path` or starts with `path + "/"` (the root `"/"` contains everything). In `charge`, after
adding, loop: compute the ancestors of the process's cgroup from the root down, find the first
whose usage exceeds its limit, and if there is none stop; otherwise kill the largest process in
that subtree.
:::

:::solution
```python
class Cgroups:
    def __init__(self):
        self.limit = {"/": None}
        self.procs = {}                          # pid -> [cgroup path, usage]

    def mkdir(self, path, max_bytes=None):
        parent = path.rsplit("/", 1)[0] or "/"
        if parent not in self.limit:
            raise ValueError("parent cgroup does not exist")
        self.limit[path] = max_bytes

    def add_proc(self, pid, path):
        self.procs[pid] = [path, 0]

    def _in(self, cg, path):
        return path == "/" or cg == path or cg.startswith(path + "/")

    def usage(self, path):
        return sum(u for cg, u in self.procs.values() if self._in(cg, path))

    def _chain(self, cg):                        # root first, then down to cg
        parts = cg.strip("/").split("/") if cg != "/" else []
        return ["/"] + ["/" + "/".join(parts[:i]) for i in range(1, len(parts) + 1)]

    def charge(self, pid, n):
        killed = []
        self.procs[pid][1] += n
        cg = self.procs[pid][0]
        while True:
            broken = [g for g in self._chain(cg)
                      if self.limit[g] is not None and self.usage(g) > self.limit[g]]
            if not broken:
                return killed
            g = broken[0]
            victims = [(-u, p) for p, (c, u) in self.procs.items() if self._in(c, g)]
            _, victim = min(victims)
            del self.procs[victim]
            killed.append(victim)

    def uncharge(self, pid, n):
        self.procs[pid][1] -= n

    def alive(self, pid):
        return pid in self.procs
```
The hierarchical rule is the essential point: a charge must fit within *every* limit up the tree,
so a parent's limit caps the total of all its children, and an OOM in `/web` may kill a process in
`/web/b` even though the charge came from `/web/a`. Real Linux first tries to **reclaim** memory
(drop clean page cache, swap) before killing, scores victims with `oom_score_adj` rather than raw
size, and can kill a whole cgroup at once when `memory.oom.group` is set, which container runtimes
use so that a container is never left half-dead.
:::
:::

:::exercise [hard] CPU bandwidth throttling
Simulate `cpu.max` in 1 ms steps. `simulate(work, quota, period, ncpus)` takes a list `work` of the
milliseconds of CPU each thread of a group needs (all threads start at time 0). In each millisecond,
the runnable threads are those with work left; at most `ncpus` of them run, chosen by lowest index,
and only as many as the remaining budget of the current period allows (each running thread uses
1 ms of budget). The budget is reset to `quota` at times 0, `period`, `2 × period`, ...; `quota`
of `None` means unlimited. Return `(finish, throttled)`: `finish` is the list of times (in ms, the
end of the millisecond in which each thread's last unit ran) and `throttled` is the number of
milliseconds in which some runnable thread could not run **because of the budget** (not because of
too few CPUs).

```python starter
def simulate(work, quota, period, ncpus):
    pass
```

```python tests
assert simulate([100], None, 100, 4) == ([100], 0)
assert simulate([100], 50, 100, 4) == ([150], 50)
assert simulate([30, 30], 50, 100, 1) == ([30, 110], 50), \
    "60 ms of work does not fit in one 50 ms budget, even on one CPU"
assert simulate([25, 25, 25, 25], 50, 100, 4) == ([112, 112, 113, 113], 88)
assert simulate([5, 5], 4, 10, 2) == ([21, 21], 16)
assert simulate([5, 5], 4, 10, 1) == ([11, 22], 12)
assert simulate([10, 10, 10], None, 100, 2) == ([10, 10, 20], 0), \
    "waiting for a CPU is not throttling"
assert simulate([], 50, 100, 4) == ([], 0)
```

:::hint
Loop over time `t = 0, 1, 2, ...` until every thread is done. At `t % period == 0` reset the
budget. Let `runnable` be the indices with work left, `on_cpu = runnable[:ncpus]`, and
`allowed = on_cpu[:budget]`. If `len(allowed) < len(on_cpu)`, count a throttled millisecond. Each
allowed thread does one unit; if it finishes, record `t + 1`.
:::

:::solution
```python
def simulate(work, quota, period, ncpus):
    left = list(work)
    finish = [None] * len(work)
    throttled, t = 0, 0
    budget = 0
    while any(w > 0 for w in left):
        if t % period == 0:
            budget = quota if quota is not None else float("inf")
        runnable = [i for i, w in enumerate(left) if w > 0]
        on_cpu = runnable[:ncpus]
        allowed = on_cpu[:int(min(len(on_cpu), budget))]
        if len(allowed) < len(on_cpu):
            throttled += 1
        for i in allowed:
            left[i] -= 1
            if left[i] == 0:
                finish[i] = t + 1
        budget -= len(allowed)
        t += 1
    return finish, throttled
```
Four threads needing 25 ms each (100 ms of CPU) under half a CPU take 113 ms of wall time, of
which 88 ms are spent throttled. The budget runs out after about 12.5 ms of wall time in each period:
the multi-threaded group burns its whole budget in a burst, then waits. This is exactly the
`nr_throttled` and `throttled_usec` you can read from `cpu.stat`, and it is why the Linux scheduler
later added `cpu.max.burst`, which lets a group bank unused budget from quiet periods to absorb
short bursts.
:::
:::

:::summary
- A **container** is a group of ordinary processes sharing the host kernel, given a restricted view by **namespaces**, limited by **cgroups**, given their own files by **`pivot_root`** and **overlay** mounts, and confined by **capabilities**, **seccomp** and security modules.
- Linux has eight namespace types (mount, UTS, IPC, PID, network, user, cgroup, time), created with `clone` or `unshare` and joined with `setns`. PID namespaces nest: a process has a PID at every level up to the root, and PID 1 of a namespace acts as its `init`.
- **cgroup v2** is a tree of directories under `/sys/fs/cgroup`; `cpu.max` grants a CPU-time budget per period across all threads (causing **throttling**), `cpu.weight` a relative share, `memory.max` a hard limit enforced by reclaim and the OOM killer, `pids.max` a process count. Every limit applies to the whole subtree.
- Images are stacks of read-only, content-addressed **layers**; **overlayfs** merges them with a writable upper layer using top-down lookup, **copy-up**, **whiteouts** and **opaque** directories. OCI standardises images and runtimes such as `runc`.
- The isolation boundary is the kernel's whole system-call interface, so containers are weaker than VMs; user namespaces, dropped capabilities and seccomp narrow it, and gVisor, Kata Containers and Firecracker bring back a VM-grade boundary when tenants do not trust each other.
:::
