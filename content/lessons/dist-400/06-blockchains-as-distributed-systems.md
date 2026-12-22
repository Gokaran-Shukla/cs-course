---
title: "Blockchains as distributed systems"
minutes: 125
objectives:
  - "Describe a blockchain as a replicated state machine with hash-chained, Merkle-committed blocks"
  - "Explain why open membership needs Sybil resistance, and how proof of work and proof of stake provide it"
  - "Analyse Nakamoto consensus: simulate forks under network delay, state the backbone properties, and compute double-spend probabilities"
  - "Simulate selfish mining and derive when it pays"
  - "Compare Nakamoto-style and BFT-style (Tendermint, HotStuff) blockchains through FLP, CAP and the 3f+1 bound"
---

In 2008 a pseudonymous author calling themselves Satoshi Nakamoto posted a nine-page paper describing a
payment system with no bank, no server and no membership list: anyone with a computer could join, leave,
or lie, and yet everyone would agree on who owns which coin. Every protocol in this module so far starts
from a fixed set of $n$ known nodes, and counts votes. Nakamoto's protocol cannot count votes, because
anyone can create a million identities for free. How can a system reach agreement when it does not even
know how many participants it has, and what exactly does "agreement" mean there? This lesson treats
blockchains as what they are underneath the hype: replicated state machines with an unusual consensus
protocol, whose guarantees you can state, simulate and prove with the tools of lessons 1 to 5.

## A replicated state machine with hash pointers

Strip away the money and a blockchain is the **replicated log** of dist-301: an ordered sequence of
**transactions**, applied by every node to a deterministic **state transition function**, so that every
node holding the same log computes the same state. Two details make the log tamper-evident.

* Blocks are **hash-chained**: each block header contains the cryptographic hash of the previous
  block's header. Changing any old block changes its hash, which breaks the link from its successor,
  and so on up to the tip.
* Each header commits to its transactions through a **Merkle tree**: leaves are transaction hashes,
  each internal node hashes the concatenation of its two children, and the header stores the root. A
  node can prove that a transaction is in a block with $\lceil \log_2 n \rceil$ hashes, the basis of
  **light clients** that do not download full blocks.

```python run
import hashlib

def H(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()   # double SHA-256, as in Bitcoin

def merkle_root(txs):
    level = [H(t.encode()) for t in txs]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])          # odd count: duplicate the last hash
        level = [H(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]

def merkle_proof(txs, idx):
    level, proof = [H(t.encode()) for t in txs], []
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        sib = idx ^ 1
        proof.append((level[sib], sib < idx))   # (sibling hash, sibling is on the left?)
        level = [H(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
        idx //= 2
    return proof

def verify(tx, proof, root):
    h = H(tx.encode())
    for sib, left in proof:
        h = H(sib + h) if left else H(h + sib)
    return h == root

txs = [f"alice pays bob {i}" for i in range(11)]
root = merkle_root(txs)
proof = merkle_proof(txs, 6)
print("root:", root.hex()[:16], "...  proof length:", len(proof), "hashes for", len(txs), "transactions")
print("tx 6 verifies:", verify(txs[6], proof, root))
print("forged tx verifies:", verify("alice pays mallory 6", proof, root))
```

The state transition function decides which logs are *valid*. In Bitcoin's **UTXO** model the state is
the set of unspent transaction outputs; a transaction is valid if it spends only existing unspent
outputs, carries valid signatures from their owners, and creates outputs worth no more than it spends.
In Ethereum's **account** model the state maps accounts to balances and contract storage, and a
transaction runs a deterministic program. Either way, every honest node validates every block itself:
*validity is checked locally, and consensus is needed only for order.* That division is the same as in
Calvin (lesson 4): agree on the order of inputs, execute deterministically.

Determinism has a sharp consequence for smart contracts: the program must give the same answer on
every node, so it cannot read the clock, the network or a random source. And since the halting problem
means nobody can tell in advance whether a program terminates, Ethereum charges **gas** for every
instruction and aborts a transaction when its gas runs out, a practical bypass of an undecidable
question.

## Open membership and Sybil resistance

Classical consensus counts: a quorum is $2f+1$ of $3f+1$ *known* nodes. In an open network an attacker
can create unlimited identities, a **Sybil attack** (named after a book about a woman with many
personalities), and outvote everyone. The fix is to make influence proportional to a resource that
cannot be multiplied for free.

* **Proof of work** (PoW): to propose a block, find a nonce such that the block header's hash is below
  a **target**. Hash outputs are unpredictable, so the only strategy is trying nonces; each try succeeds
  independently with probability $p = \text{target}/2^{256}$. Influence is proportional to hash rate.
* **Proof of stake** (PoS): validators lock up (stake) the system's own currency; the right to propose
  and the weight of a vote are proportional to stake, and provable misbehaviour (signing two conflicting
  blocks) destroys the stake, called **slashing**.

Because each hash attempt is an independent trial, the time to find a block is (nearly) exponentially
distributed: block discovery across the network is a **Poisson process**, the fact every analysis below
rests on. The network retunes the target so that blocks arrive every $T$ on average (Bitcoin: 10
minutes).

```python run
import hashlib, statistics

def mine(header: str, zeros: int, start=0):
    """Find a nonce whose SHA-256 has `zeros` leading hex zeros. Returns (nonce, attempts)."""
    nonce = start
    while True:
        h = hashlib.sha256(f"{header}|{nonce}".encode()).hexdigest()
        if h.startswith("0" * zeros):
            return nonce, nonce - start + 1
        nonce += 1

for zeros in (1, 2, 3):
    tries = [mine(f"block {i}", zeros)[1] for i in range(40)]
    print(f"{zeros} leading zeros: mean attempts {statistics.mean(tries):8.0f} "
          f"(expected {16 ** zeros}), stdev {statistics.pstdev(tries):8.0f}")
```

The standard deviation is close to the mean, the signature of a geometric (memoryless) distribution:
having already tried a million nonces does not bring the next success any closer. This memorylessness
is why a miner with 10% of the hash power wins about 10% of blocks, and why there is no "progress" to
steal.

## Nakamoto consensus

Nakamoto's rule is almost embarrassingly short: **every node extends, and considers authoritative, the
valid chain with the most cumulative work** (informally, the longest chain). A transaction is
considered settled when it is buried under $k$ blocks, called $k$ **confirmations**.

Forks happen naturally. If two miners find blocks within the network delay $\Delta$ of each other, some
nodes see one first and others the other; the tie lasts until the next block extends one side, and the
other block becomes **stale** (orphaned). The faster blocks come relative to $\Delta$, the more work is
wasted on forks and the weaker the protocol becomes. Here is a deterministic discrete-event simulation:
10 miners with equal power, blocks every $T = 600$ seconds on average, and a fixed delay $d$ for every
block to reach every other miner.

```python run
import heapq, random, math

def nakamoto(n_miners=10, T=600.0, d=10.0, blocks=5000, seed=1):
    rng = random.Random(seed)
    parent, height = {0: None}, {0: 0}
    tip = [0] * n_miners                         # each miner's current chain tip
    arrivals, t, max_reorg = [], 0.0, 0
    for bid in range(1, blocks + 1):
        t += rng.expovariate(1 / T)              # the network finds the next block
        while arrivals and arrivals[0][0] <= t:  # deliver blocks that have arrived
            _, m, b = heapq.heappop(arrivals)
            if height[b] > height[tip[m]]:       # longest chain rule (first seen wins ties)
                a, c, depth = tip[m], b, 0
                while height[c] > height[a]:
                    c = parent[c]
                while a != c:
                    a, c, depth = parent[a], parent[c], depth + 1
                max_reorg = max(max_reorg, depth)
                tip[m] = b
        m = rng.randrange(n_miners)              # who found it (equal hash power)
        parent[bid], height[bid] = tip[m], height[tip[m]] + 1
        tip[m] = bid
        for o in range(n_miners):
            if o != m:
                heapq.heappush(arrivals, (t + d, o, bid))
    best = max(height, key=lambda b: (height[b], -b))
    main = height[best]
    return 1 - main / blocks, max_reorg

print(" delay d | stale fraction | rough estimate 1-exp(-d/T) | deepest reorg")
for d in (2, 10, 60, 300, 600):
    stale, reorg = nakamoto(d=d)
    print(f" {d:6}s | {stale:14.4f} | {1 - math.exp(-d / 600):26.4f} | {reorg}")
```

With $d \ll T$ forks are rare and shallow. As $d$ approaches $T$, almost half the work is wasted and
reorganisations several blocks deep appear even with no attacker at all. This is why Bitcoin's 10-minute
interval is so long, and why protocols that want faster blocks must change the fork-choice rule (the
**GHOST** rule, which counts the work in whole subtrees including stale blocks, is one answer; you will
implement it in the exercises).

### What Nakamoto consensus guarantees

Garay, Kiayias and Leonardos (2015) analysed the "Bitcoin backbone" in a synchronous model with
honest hash fraction $p$ and adversarial fraction $q = 1 - p < 1/2$ (with a margin depending on how many
blocks are found per delay period). They proved three properties.

:::definition Backbone properties
* **Common prefix** with parameter $k$: for any two honest nodes at any two times, removing the last $k$
  blocks from the earlier node's chain leaves a prefix of the other node's chain.
* **Chain quality** with parameter $\mu$: in any long enough segment of an honest node's chain, at
  least a $\mu$ fraction of blocks were mined by honest nodes.
* **Chain growth** with parameter $\tau$: honest chains grow by at least $\tau$ blocks per round over
  long enough periods.
:::

Common prefix is **agreement with a $k$-block delay**, and it holds only *with high probability*: the
probability that it fails decays exponentially in $k$. Chain growth and chain quality together give
**liveness**: honest transactions enter the chain. This is consensus of a new kind: **probabilistic
finality** in place of a decision that can never be undone.

How deep is deep enough? Nakamoto's paper answers with a random walk. Let the attacker hold fraction
$q$ of the hash power and the honest network $p = 1 - q$. Each new block extends the attacker's private
chain with probability $q$ and the honest chain with probability $p$.

:::theorem Catching up (gambler's ruin)
If the attacker is $z$ blocks behind, the probability that it ever catches up is
$$a_z = \begin{cases} 1 & q \ge p, \\ (q/p)^{z} & q < p. \end{cases}$$
:::

:::proof
Catching up from $z$ behind requires catching up by one block $z$ times in succession, and the walk is
memoryless, so $a_z = a_1^z$. Condition on the next block: with probability $q$ the attacker gains one
and is level (it has caught up by one), and with probability $p$ it falls two behind. Hence
$a_1 = q + p\,a_1^2$, whose roots are $a_1 = 1$ and $a_1 = q/p$. For $q < p$ the walk drifts away from
the attacker and the probability is the smaller root $q/p$ (the minimal non-negative solution, by the
standard argument for hitting probabilities of random walks). For $q \ge p$ the walk is recurrent or
drifts towards the attacker, and $a_1 = 1$. $\square$
:::

A merchant waits for $z$ confirmations. Meanwhile the attacker, mining in secret, has found a number of
blocks that is approximately Poisson with mean $\lambda = z q / p$. If it has $k$ blocks, it is $z - k$
behind and catches up with probability $(q/p)^{z-k}$ (or 1 if $k > z$). Summing:
$$P(z) = 1 - \sum_{k=0}^{z} \frac{\lambda^k e^{-\lambda}}{k!}\left(1 - (q/p)^{z-k}\right).$$

```python run
import math

def attacker_success(q, z):
    p = 1 - q
    if q >= p:
        return 1.0
    lam = z * q / p
    s = 1.0
    for k in range(z + 1):
        s -= math.exp(-lam) * lam ** k / math.factorial(k) * (1 - (q / p) ** (z - k))
    return s

for q in (0.1, 0.3):
    print(f"q = {q}:", "  ".join(f"z={z}: {attacker_success(q, z):.7f}" for z in (0, 1, 2, 5, 10)))
```

The values reproduce the tables in Nakamoto's paper, for example $P = 0.0009137$ for $q = 0.1$ and
$z = 5$. Two facts stand out: the probability falls exponentially in $z$, and it is 1 for $q \ge 1/2$,
the famous **51% attack**. (Later analyses refined this formula; the attacker's progress is more
precisely a negative binomial, which gives somewhat larger probabilities. The exponential shape and the
51% threshold stand.)

:::example How many confirmations?
**Problem.** An exchange credits deposits after the transaction is buried deep enough that an attacker
controlling 25% of the hash power succeeds with probability below 0.1%. How many confirmations, and how
long is that at 10 minutes per block? What if the attacker had 40%?

**Plan.** Search for the smallest $z$ with $P(z) < 0.001$ using Nakamoto's formula.

**Solution.**

```python run
import math

def attacker_success(q, z):
    p = 1 - q
    lam = z * q / p
    return 1 - sum(math.exp(-lam) * lam ** k / math.factorial(k) * (1 - (q / p) ** (z - k))
                   for k in range(z + 1))

def confirmations(q, eps):
    z = 0
    while attacker_success(q, z) >= eps:
        z += 1
    return z

for q in (0.1, 0.25, 0.4):
    z = confirmations(q, 0.001)
    print(f"q = {q:4}: {z:3} confirmations, about {z * 10 / 60:.1f} hours "
          f"(P = {attacker_success(q, z):.6f})")
```

1. For $q = 0.25$ the search returns 15 confirmations, about two and a half hours.
2. For $q = 0.4$ it needs 89, about 15 hours: as $q \to 1/2$ the required depth blows up.

**Check.** The values decrease monotonically in $z$, and the $q = 0.1$ case gives 5 confirmations,
matching Nakamoto's table ($P(5) = 0.0009137 < 0.001$ while $P(4) = 0.0034552$). The familiar "wait for 6
confirmations" is a rule of thumb for small attackers, not a law.
:::

## Incentives: selfish mining

The 51% bound assumes honest miners follow the protocol. Miners are paid per block, so the right
question is whether following the protocol is the most profitable strategy. Ittay Eyal and Emin Gün
Sirer showed in 2014 that it is not. A **selfish miner** with fraction $\alpha$ of the power keeps the
blocks it finds private and publishes them strategically, so that honest miners waste work on blocks
that will be orphaned:

* if it is ahead by 1 and the honest network finds a block, it publishes its block and a **race**
  starts; a fraction $\gamma$ of honest miners (those who saw the selfish block first) mine on it;
* if it is ahead by 2 and the honest network finds a block, it publishes both and wins outright;
* if it is ahead by more, it publishes one block for each honest block, staying ahead.

```python run
import random

def selfish_share(alpha, gamma, blocks=200_000, seed=1):
    rng = random.Random(seed)
    lead, race, pool, honest = 0, False, 0, 0
    for _ in range(blocks):
        if rng.random() < alpha:                        # the selfish pool finds a block
            if race:
                pool += 2; race = False                 # wins the race with two blocks
            else:
                lead += 1
        else:                                           # the honest network finds a block
            if race:
                if rng.random() < gamma:
                    pool += 1; honest += 1              # honest block built on the pool's block
                else:
                    honest += 2
                race = False
            elif lead == 0:
                honest += 1
            elif lead == 1:
                race, lead = True, 0                    # publish: one against one
            elif lead == 2:
                pool += 2; lead = 0                     # publish both, override
            else:
                pool += 1; lead -= 1                    # publish one, stay ahead
    return pool / (pool + honest)

def eyal_sirer(a, g):
    return (a * (1 - a) ** 2 * (4 * a + g * (1 - 2 * a)) - a ** 3) / (1 - a * (1 + (2 - a) * a))

print(" alpha | gamma=0: sim  formula | gamma=0.5: sim  formula")
for a in (0.1, 0.2, 0.25, 0.3, 0.35, 0.4):
    print(f" {a:5} |        {selfish_share(a, 0):.3f}  {eyal_sirer(a, 0):.3f}  |"
          f"          {selfish_share(a, 0.5):.3f}  {eyal_sirer(a, 0.5):.3f}")
```

The simulation matches Eyal and Sirer's closed form. With $\gamma = 0$ selfish mining beats honest
mining (share above $\alpha$) once $\alpha > 1/3$; with $\gamma = 1/2$ already above $1/4$. Their
threshold is $\alpha > \frac{1 - \gamma}{3 - 2\gamma}$. So **Nakamoto consensus is not incentive-
compatible** below 50%: a rational pool with a third of the power profits by deviating, and once it
does, others join it. Chain quality degrades exactly as the backbone theorem's parameter $\mu$ predicts
it can.

:::example When does selfish mining pay?
**Problem.** Derive the threshold for $\gamma = 0$ from the closed form, and check it with the
simulation.

**Plan.** Solve $R(\alpha, 0) = \alpha$, where $R$ is the selfish pool's share, numerically by
bisection, then compare with $(1-\gamma)/(3 - 2\gamma) = 1/3$.

**Solution.**

1. $R(\alpha, 0) - \alpha$ is negative for small $\alpha$ (selfish mining loses blocks in races) and
   positive for large $\alpha$.
2. Bisection on $[0, 0.49]$ finds the root.

```python run
def R(a, g):
    return (a * (1 - a) ** 2 * (4 * a + g * (1 - 2 * a)) - a ** 3) / (1 - a * (1 + (2 - a) * a))

def threshold(g):
    lo, hi = 0.0, 0.49
    for _ in range(60):
        mid = (lo + hi) / 2
        if R(mid, g) - mid < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

for g in (0, 0.25, 0.5, 0.75, 1):
    print(f"gamma = {g:4}: bisection {threshold(g):.4f}, formula {(1 - g) / (3 - 2 * g):.4f}")
```

**Check.** The bisection agrees with $(1-\gamma)/(3-2\gamma)$ to four decimals for every $\gamma$:
$1/3$ at $\gamma = 0$, $1/4$ at $\gamma = 1/2$, and $0$ at $\gamma = 1$ (a pool that always wins races
profits at any size). Network position ($\gamma$) is as important as hash power.
:::

## BFT blockchains, finality, and the impossibility results

The other family of blockchains uses the BFT protocols of lesson 2, with a validator set chosen by
stake. **Tendermint** (used by the Cosmos ecosystem) runs, for each height, rounds of *propose*,
*prevote* and *precommit*; a block is final when $2/3$ of the voting power precommits it, and a
validator that precommitted a block is **locked** on it and only unlocks on seeing a $2/3$ prevote for
something else in a later round, the same safety mechanism as PBFT's prepared certificates. HotStuff
(lesson 2) is the basis of several newer chains. Ethereum combines both worlds: a fork-choice rule
(LMD-GHOST) keeps the chain growing like Nakamoto consensus, and a finality gadget (Casper FFG) has
validators vote to **finalise** checkpoints with $2/3$ of the stake.

Lessons 1 and 2 now explain the trade-offs precisely:

| | Nakamoto (PoW longest chain) | BFT (Tendermint, HotStuff) |
|---|---|---|
| Membership | open, weighted by hash power | known validator set, weighted by stake |
| Fault bound | adversary below $1/2$ of power (below about $1/3$ with selfish mining) | below $1/3$ of stake ($n \ge 3f + 1$) |
| Finality | probabilistic, grows with depth $k$ | absolute once $2/3$ precommit |
| During a partition (CAP) | both sides keep producing blocks: **available**, forks reconcile later | the side without $2/3$ halts: **consistent** |
| Timing assumption (FLP) | needs bounded delay for security; security degrades as delay grows | safe under asynchrony, live after GST |
| Messages per block | one broadcast | $O(n^2)$ (PBFT, Tendermint) or $O(n)$ (HotStuff) |

Nakamoto consensus sidesteps FLP by being probabilistic *and* synchronous: Pass, Seeman and shelat showed
in 2017 that its security requires the delay $\Delta$ to be small relative to the block interval, which
our fork simulation made visible. BFT chains sidestep FLP the way Paxos does. Under a partition, a
Nakamoto chain behaves like a Dynamo-style AP system and reconciles by discarding the shorter side's
blocks, which is exactly a double-spend opportunity; a BFT chain behaves like a CP system and stops. And
the "ebb-and-flow" protocols of Neu, Tas and Tse (2021) formalise what Ethereum does: an available,
dynamically growing chain together with a finalised prefix that is safe under partitions.

:::warning Common mistakes
1. **"The blockchain is immutable."** Recent blocks are routinely replaced by reorganisations; finality
   in Nakamoto consensus is probabilistic and grows with depth. Only BFT-style finality is absolute,
   and only while fewer than a third of validators are faulty.
2. **Counting identities instead of resources.** Any open-membership protocol that votes per node is
   Sybil-attackable; weight must come from a scarce resource (work or stake).
3. **Assuming 51% is the only threshold.** Selfish mining profits from about a third of the power, or
   less with good network position, and network delay lowers the safe threshold further.
4. **Ignoring network delay in fork analysis.** Faster blocks or bigger blocks (slower propagation)
   raise the stale rate and weaken security; block time is a security parameter, not just a
   throughput knob.
5. **Believing smart contracts can do anything a program can.** They must be deterministic and
   bounded: no clock, no network, no randomness without an external protocol, and gas limits on every
   computation.
6. **Using "consensus" loosely.** BFT consensus decides once; Nakamoto consensus gives common prefix
   with a $k$-block lag and a failure probability. Comparisons that ignore the difference compare unlike
   guarantees.
:::

:::quiz Quick check
- q: "Why can an open-membership blockchain not simply use PBFT with one vote per node?"
  options: ["An attacker can create unlimited identities, so vote counts mean nothing (a Sybil attack)", "PBFT cannot order transactions", "PBFT needs more than one block per round", "Hash chains are incompatible with PBFT"]
  answer: A
  solution: |
    1. PBFT's guarantees rest on fewer than a third of the n known nodes being faulty.
    2. With free identities an attacker can be most of the nodes, so quorums of nodes mean nothing; weight must come from a scarce resource, as in proof of work or proof of stake.
    3. B, C and D are false: PBFT orders requests, has no notion of blocks per round, and works fine with hash-chained blocks (BFT chains do exactly that).
- q: "An attacker with 10% of the hash power is 3 blocks behind. Using the gambler's ruin formula, what is the probability it ever catches up?"
  options: ["(1/9)^3, about 0.00137", "0.1^3 = 0.001", "1/3", "0, because it is behind"]
  answer: A
  solution: |
    1. q = 0.1 and p = 0.9, so q/p = 1/9.
    2. The probability of catching up from z = 3 behind is (q/p)^3 = 1/729, about 0.00137.
    3. B uses q instead of q/p; C has no basis; D ignores that a random walk can still catch up.
- q: "Which statements about the CAP behaviour of blockchains are correct? Select all that apply."
  type: multi
  options: ["A proof-of-work chain keeps producing blocks on both sides of a partition", "A BFT chain halts on a side that holds less than two thirds of the voting power", "A BFT chain gives up safety during a partition to stay available", "When a partition heals, a proof-of-work chain discards the blocks of the side with less cumulative work"]
  answer: [A, B, D]
  solution: |
    1. A: miners on each side extend their own longest chain, so both sides stay available.
    2. B: without 2/3 of the votes no block can be finalised, so the minority side stops: it chooses consistency.
    3. C is false: BFT protocols are designed never to violate safety, which is exactly why they halt.
    4. D: after healing, the heavier chain wins and the other side's blocks become stale, which is how partitions enable double spends.
- q: "With gamma = 0, above which fraction of hash power does selfish mining earn more than honest mining?"
  options: ["1/3", "1/2", "1/4", "Never: honest mining is always optimal"]
  answer: A
  solution: |
    1. Eyal and Sirer's threshold is (1 - gamma) / (3 - 2 gamma), which is 1/3 at gamma = 0.
    2. B is the threshold for outright control (the 51% attack); C is the threshold at gamma = 1/2.
    3. D is the belief their paper refuted.
:::

## Exercises

:::exercise [easy] Merkle roots
Write `merkle_root(leaves, h)` where `leaves` is a list of byte strings and `h` a hash function on
bytes. Hash each leaf, then repeatedly hash pairs of concatenated hashes; when a level has an odd number
of hashes, pair the last one with itself. An empty list has root `h(b"")`.

```python starter
def merkle_root(leaves, h):
    pass
```

```python tests
import hashlib
sha = lambda b: hashlib.sha256(b).digest()
a, b, c = sha(b"a"), sha(b"b"), sha(b"c")
assert merkle_root([b"a"], sha) == a
assert merkle_root([b"a", b"b"], sha) == sha(a + b)
assert merkle_root([b"a", b"b", b"c"], sha) == sha(sha(a + b) + sha(c + c))
assert merkle_root([], sha) == sha(b"")
r = merkle_root([b"tx%d" % i for i in range(10)], sha)
assert r != merkle_root([b"tx%d" % i for i in range(9)] + [b"txX"], sha), "changing a leaf changes the root"
assert merkle_root([b"x", b"y"], sha) != merkle_root([b"y", b"x"], sha), "order matters"
```

:::solution
```python
def merkle_root(leaves, h):
    if not leaves:
        return h(b"")
    level = [h(x) for x in leaves]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [h(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]
```
Each level halves the number of hashes, so the tree has $\lceil \log_2 n \rceil$ levels and an inclusion
proof needs one sibling hash per level. Duplicating the last hash is Bitcoin's convention; it has a known
quirk (two different leaf lists can have the same root when the last leaves repeat), which is why newer
designs use distinct domain-separated hashes for leaves and internal nodes.
:::
:::

:::exercise [easy] The heaviest chain
Blocks are given as a dict `parent` (block to its parent, the genesis block maps to `None`) and a dict
`work` (block to the work of that block alone). Write `chain_work(b, parent, work)`, the total work from
the genesis block to `b` inclusive, and `best_tip(parent, work)`, the block with the greatest chain work,
breaking ties by the smallest block name.

```python starter
def chain_work(b, parent, work):
    pass

def best_tip(parent, work):
    pass
```

```python tests
parent = {"g": None, "a": "g", "b": "a", "c": "b", "x": "a", "y": "x"}
work = {"g": 1, "a": 1, "b": 1, "c": 1, "x": 3, "y": 1}
assert chain_work("c", parent, work) == 4
assert chain_work("y", parent, work) == 6
assert best_tip(parent, work) == "y", "most work, not most blocks"
work2 = dict.fromkeys(parent, 1)
assert best_tip(parent, work2) == "c"
assert best_tip({"g": None, "p": "g", "q": "g"}, {"g": 1, "p": 1, "q": 1}) == "p"
```

:::solution
```python
def chain_work(b, parent, work):
    total = 0
    while b is not None:
        total += work[b]
        b = parent[b]
    return total

def best_tip(parent, work):
    return min(parent, key=lambda b: (-chain_work(b, parent, work), b))
```
"Longest chain" really means "most cumulative work": after a difficulty change, a shorter chain of
harder blocks can carry more work, and counting blocks would let an attacker produce many cheap blocks
at low difficulty. In practice nodes cache each block's chain work instead of walking to genesis.
:::
:::

:::exercise [medium] Nakamoto's double-spend probability
Write `catch_up(q, z)`, the gambler's-ruin probability that an attacker with hash fraction `q` ever
catches up from `z` blocks behind, and `attacker_success(q, z)`, Nakamoto's probability that the
attack succeeds after the merchant waits `z` confirmations. Both return 1.0 when `q >= 0.5`.

```python starter
import math

def catch_up(q, z):
    pass

def attacker_success(q, z):
    pass
```

```python tests
assert catch_up(0.1, 0) == 1.0 and abs(catch_up(0.1, 3) - (1 / 9) ** 3) < 1e-12
assert catch_up(0.5, 10) == 1.0 and catch_up(0.6, 1) == 1.0
expect = {(0.1, 1): 0.2045873, (0.1, 5): 0.0009137, (0.1, 10): 0.0000012,
          (0.3, 5): 0.1773523, (0.3, 10): 0.0416605, (0.3, 50): 0.0000006}
for (q, z), v in expect.items():
    assert abs(attacker_success(q, z) - v) < 5e-7, (q, z, attacker_success(q, z))
assert attacker_success(0.5, 100) == 1.0
assert all(attacker_success(0.2, z) > attacker_success(0.2, z + 1) for z in range(1, 30))
```

:::hint
`attacker_success` sums over $k = 0, \dots, z$ the Poisson probability of $k$ attacker blocks
(mean $\lambda = zq/p$) times the probability of *failing* to catch up from $z - k$ behind, and
subtracts from 1.
:::

:::solution
```python
import math

def catch_up(q, z):
    p = 1 - q
    return 1.0 if q >= p else (q / p) ** z

def attacker_success(q, z):
    p = 1 - q
    if q >= p:
        return 1.0
    lam = z * q / p
    s = 1.0
    for k in range(z + 1):
        poisson = math.exp(-lam) * lam ** k / math.factorial(k)
        s -= poisson * (1 - catch_up(q, z - k))
    return s
```
The attacker's lead while the merchant waits is random, so the formula averages the gambler's-ruin
probability over it. Terms with $k > z$ (the attacker already ahead) succeed with probability 1, which
is why the sum subtracts only the failing cases for $k \le z$. The test values are the ones printed in
Nakamoto's paper.
:::
:::

:::exercise [medium] A block validator
Write `apply_block(utxos, block)` for a toy UTXO ledger. `utxos` is a dict from output id to
`(owner, amount)`. A block is a list of transactions; a transaction is a dict with `"id"`, `"inputs"`
(output ids it spends), `"signer"` (who signs it; must own every input), and `"outputs"` (a list of
`(owner, amount)`). Outputs created by a transaction get ids `f"{id}:{i}"`. A block is valid if each
transaction, applied in order, spends only currently unspent outputs, all owned by its signer, spends at
least one input, and creates outputs with positive amounts totalling no more than its inputs. Return the
new UTXO dict (without modifying the argument), or `None` if the block is invalid.

```python starter
def apply_block(utxos, block):
    pass
```

```python tests
u0 = {"gen:0": ("alice", 50)}
tx1 = {"id": "t1", "inputs": ["gen:0"], "signer": "alice", "outputs": [("bob", 20), ("alice", 29)]}
u1 = apply_block(u0, [tx1])
assert u1 == {"t1:0": ("bob", 20), "t1:1": ("alice", 29)} and u0 == {"gen:0": ("alice", 50)}
tx2 = {"id": "t2", "inputs": ["t1:0"], "signer": "bob", "outputs": [("carol", 20)]}
assert apply_block(u0, [tx1, tx2]) == {"t1:1": ("alice", 29), "t2:0": ("carol", 20)}, "chained in one block"
double = {"id": "t3", "inputs": ["gen:0"], "signer": "alice", "outputs": [("mallory", 50)]}
assert apply_block(u0, [tx1, double]) is None, "double spend"
theft = {"id": "t4", "inputs": ["gen:0"], "signer": "bob", "outputs": [("bob", 50)]}
assert apply_block(u0, [theft]) is None
inflate = {"id": "t5", "inputs": ["gen:0"], "signer": "alice", "outputs": [("alice", 51)]}
assert apply_block(u0, [inflate]) is None
assert apply_block(u0, [{"id": "t6", "inputs": [], "signer": "x", "outputs": [("x", 1)]}]) is None
assert apply_block(u0, [{"id": "t7", "inputs": ["gen:0", "gen:0"], "signer": "alice", "outputs": [("a", 99)]}]) is None
```

:::hint
Copy the dict, then for each transaction check: inputs non-empty and distinct, each present in the
current copy and owned by the signer, outputs positive and their sum at most the input sum. Then delete
the inputs and add the new outputs before checking the next transaction.
:::

:::solution
```python
def apply_block(utxos, block):
    u = dict(utxos)
    for tx in block:
        ins = tx["inputs"]
        if not ins or len(set(ins)) != len(ins):
            return None
        if any(i not in u or u[i][0] != tx["signer"] for i in ins):
            return None
        total_in = sum(u[i][1] for i in ins)
        outs = tx["outputs"]
        if any(a <= 0 for _, a in outs) or sum(a for _, a in outs) > total_in:
            return None
        for i in ins:
            del u[i]
        for k, (owner, amt) in enumerate(outs):
            u[f"{tx['id']}:{k}"] = (owner, amt)
    return u
```
This is the state transition function: deterministic, local and complete. Every honest node runs it on
every block, so a block that double spends is rejected whatever its proof of work. Consensus only
decides *which* valid block comes next. (The difference between inputs and outputs, 1 coin in `tx1`, is
the transaction fee collected by the miner.)
:::
:::

:::exercise [hard] Selfish mining
Implement `selfish_share(alpha, gamma, blocks, seed)` as described in the lesson: simulate `blocks`
block discoveries with `random.Random(seed)`; each is the pool's with probability `alpha`. Track the
pool's private lead and whether a 1-against-1 race is on, and count blocks that end up in the main chain
for the pool and for honest miners. Return the pool's share. Use one random number to decide who finds
each block and, only during a race won by an honest block, one more to decide whether it was built on the
pool's block (probability `gamma`).

```python starter
import random

def selfish_share(alpha, gamma, blocks=100_000, seed=0):
    pass
```

```python tests
def R(a, g):
    return (a * (1 - a) ** 2 * (4 * a + g * (1 - 2 * a)) - a ** 3) / (1 - a * (1 + (2 - a) * a))
for a, g in ((0.1, 0.0), (0.25, 0.5), (0.3, 0.0), (0.4, 0.0), (0.35, 1.0)):
    s = selfish_share(a, g, 200_000, 3)
    assert abs(s - R(a, g)) < 0.01, (a, g, s, R(a, g))
assert selfish_share(0.2, 0.0, 200_000, 1) < 0.2, "below the threshold selfish mining loses"
assert selfish_share(0.4, 0.0, 200_000, 1) > 0.4, "above it, it wins"
```

:::hint
Keep `lead`, `race`, `pool`, `honest`. A pool block during a race wins it (+2 for the pool); otherwise it
increases `lead`. An honest block: during a race, +1/+1 with probability `gamma`, else +2 honest; with
lead 0, +1 honest; lead 1, start a race; lead 2, +2 pool and reset; larger leads, +1 pool and lead − 1.
:::

:::solution
```python
import random

def selfish_share(alpha, gamma, blocks=100_000, seed=0):
    rng = random.Random(seed)
    lead, race, pool, honest = 0, False, 0, 0
    for _ in range(blocks):
        if rng.random() < alpha:
            if race:
                pool += 2
                race = False
            else:
                lead += 1
        else:
            if race:
                if rng.random() < gamma:
                    pool += 1
                    honest += 1
                else:
                    honest += 2
                race = False
            elif lead == 0:
                honest += 1
            elif lead == 1:
                race, lead = True, 0
            elif lead == 2:
                pool += 2
                lead = 0
            else:
                pool += 1
                lead -= 1
    return pool / (pool + honest)
```
The model is a Markov chain on the pool's lead, and Eyal and Sirer's closed form is its stationary
revenue. The gain comes from honest work wasted on blocks that get orphaned: the pool loses some races,
but it makes the honest network lose more. Counting only blocks that end up in the main chain is
essential, because block rewards are paid only for those.
:::
:::

:::exercise [hard] GHOST fork choice
The **GHOST** rule (Sompolinsky and Zohar, 2015) picks a chain by starting at the genesis block and
repeatedly moving to the child whose **subtree** contains the most blocks (stale blocks count too),
breaking ties by the smallest block name, until reaching a leaf. Given `parent` (genesis maps to
`None`), write `ghost_tip(parent)` and `longest_tip(parent)` (the deepest block, ties by smallest name),
and find in the tests a tree where they differ.

```python starter
def ghost_tip(parent):
    pass

def longest_tip(parent):
    pass
```

```python tests
#            g
#          /   \
#         a     x
#        / \    |
#       b   c   y
#               |
#               z
tree = {"g": None, "a": "g", "x": "g", "b": "a", "c": "a", "y": "x", "z": "y"}
assert longest_tip(tree) == "z"
assert ghost_tip(tree) == "b", "the a-subtree has 3 blocks, the x-subtree 3; tie -> 'a'; then b"
tree2 = dict(tree, d="a", e="b")
assert ghost_tip(tree2) == "e" and longest_tip(tree2) == "e"
tree3 = {"g": None, "a": "g", "a1": "a", "a2": "a", "a3": "a", "x": "g", "x1": "x", "x2": "x1"}
assert ghost_tip(tree3) == "a1" and longest_tip(tree3) == "x2", "GHOST counts the stale siblings"
assert ghost_tip({"g": None}) == "g" == longest_tip({"g": None})
```

:::hint
Build a `children` map, compute subtree sizes recursively (or by processing blocks from deepest to
shallowest), then walk down from the root. For `longest_tip`, compute each block's depth by following
parents.
:::

:::solution
```python
def ghost_tip(parent):
    children = {b: [] for b in parent}
    root = None
    for b, p in parent.items():
        if p is None:
            root = b
        else:
            children[p].append(b)
    size = {}
    def subtree(b):
        if b not in size:
            size[b] = 1 + sum(subtree(c) for c in children[b])
        return size[b]
    b = root
    while children[b]:
        b = min(children[b], key=lambda c: (-subtree(c), c))
    return b

def longest_tip(parent):
    def depth(b):
        d = 0
        while parent[b] is not None:
            b = parent[b]
            d += 1
        return d
    return min(parent, key=lambda b: (-depth(b), b))
```
With slow propagation, honest miners produce many stale siblings. The longest-chain rule ignores them, so
an attacker mining a single private chain competes against only *part* of the honest work. GHOST counts
every honest block in a subtree as support for that subtree, so wasted work still defends the chain,
which is why GHOST tolerates faster blocks. In `tree3` the honest network's three forked blocks under `a`
outweigh the two-block private chain under `x`, although `x2` is deeper.
:::
:::

:::summary
- A blockchain is a **replicated state machine**: a hash-chained log of transaction blocks, each
  committing to its transactions with a **Merkle root**, applied by a deterministic, locally checked
  state transition function. Consensus decides only the order.
- Open membership needs **Sybil resistance**: influence weighted by **work** or **stake**. PoW block
  discovery is a memoryless Poisson process.
- **Nakamoto consensus** follows the most-work chain. Forks grow with the ratio of network delay to block
  interval; finality is **probabilistic**, formalised by **common prefix, chain quality and chain growth**.
- An attacker with fraction $q < 1/2$ catches up from $z$ behind with probability $(q/p)^z$; Nakamoto's
  formula turns this into a confirmation depth.
- **Selfish mining** pays above $\frac{1-\gamma}{3-2\gamma}$ of the hash power: the protocol is not
  incentive-compatible.
- **BFT chains** (Tendermint, HotStuff, Ethereum's finality gadget) give absolute finality with below
  $1/3$ faulty stake and halt under partition; Nakamoto chains stay available and fork. FLP, CAP and the
  $3f+1$ bound describe both precisely.
:::
