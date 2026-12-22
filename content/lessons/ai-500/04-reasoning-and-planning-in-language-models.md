---
title: "Reasoning and planning in language models"
minutes: 120
objectives:
  - "Explain why chain-of-thought helps, both computationally (serial steps) and statistically (compounding errors)"
  - "Compute pass@k without bias, and analyse majority voting and best-of-N with imperfect verifiers"
  - "Describe reinforcement learning with verifiable rewards and implement group-relative advantages (GRPO) in a miniature"
  - "Evaluate claims of reasoning critically: faithfulness, contamination, planning benchmarks"
  - "Name open problems in machine reasoning with concrete starting points"
---

Ask a language model "A bat and a ball cost 1.10 in total; the bat costs 1.00 more than the ball; how much is the ball?"
and a model that answers immediately often says 0.10, the same mistake people make. Ask it to "think step by step" and the
same model writes out $x + (x + 1.00) = 1.10$ and gets 0.05. Nothing about the weights changed; only the amount of
computation it did before answering. Since 2024, models trained with reinforcement learning to produce long chains of
thought before answering have made large jumps on competition mathematics and programming. What exactly is going on? Is it
reasoning, search, or retrieval of memorised patterns? How should compute be split between training and thinking? This
lesson covers what is known, with miniatures that let you test the claims, and where the open questions are.

## Chain of thought: extra computation and compounding errors

**Chain-of-thought (CoT) prompting** asks a model to write intermediate steps before the answer. Wei et al.,
*Chain-of-Thought Prompting Elicits Reasoning in Large Language Models* (2022), showed large gains on arithmetic and
multi-step word problems by putting worked examples in the prompt, and Kojima et al., *Large Language Models are Zero-Shot
Reasoners* (2022), found the single phrase "Let's think step by step" does much of the work. Nye et al., *Show Your Work:
Scratchpads for Intermediate Computation with Language Models* (2021), had already trained models to use a scratchpad for
long addition and program execution.

There are two complementary explanations, one about **computation** and one about **errors**.

**Serial computation.** A transformer computes each token with a fixed number of layers: a constant-depth circuit. Without
intermediate tokens, it must solve a problem in one forward pass. Theory makes this precise. Merrill and Sabharwal, *The
Expressive Power of Transformers with Chain of Thought* (2024), showed (under standard assumptions about precision and
architecture) that transformers with a number of CoT steps linear in the input length can recognise all regular languages,
which fixed-depth transformers without CoT are believed unable to do, and with polynomially many steps they can solve exactly
the problems in polynomial time. Feng et al., *Towards Revealing the Mystery behind Chain of Thought: A Theoretical
Perspective* (2023), gave similar results for arithmetic. CoT turns a shallow circuit into a deep one by writing the
intermediate state to the context and reading it back. This part is a **theorem**, about expressivity, not about whether
training finds such solutions.

**Compounding errors.** A long derivation of $L$ steps, each right with probability $1 - \epsilon$, is right with probability
$(1 - \epsilon)^L$. Writing the steps makes each one checkable, and a check that catches errors lets you retry the failed step.

:::example Why verification beats raw accuracy for long chains
**Problem.** Each step of a 30-step derivation is correct with probability 0.95. How likely is a correct chain (a) without
checks, (b) if a perfect checker lets you retry each step up to 2 more times?

**Plan.** (a) is $(1 - \epsilon)^L$. In (b) a step fails only if all 3 attempts fail, probability $\epsilon^3$, so the chain
succeeds with $(1 - \epsilon^3)^L$.

**Solution.**

```python run
import numpy as np

eps, L = 0.05, 30
print(f"no checking:            P(correct chain) = {(1 - eps) ** L:.3f}")
for retries in [1, 2, 4]:
    print(f"perfect checker, {retries} retries: P(correct chain) = {(1 - eps ** (retries + 1)) ** L:.4f}")

print("\nhow chain accuracy decays with length (eps = 0.05):")
for L in [1, 5, 10, 20, 50, 100]:
    print(f"  L = {L:3d}: {(1 - eps) ** L:.3f}")
```

1. Without checks, a 95%-per-step reasoner completes a 30-step chain correctly only 21% of the time.
2. With a perfect checker and two retries, the per-step failure drops to $1.25 \times 10^{-4}$ and the chain succeeds 99.6% of
   the time.

**Check.** The independence assumption is optimistic in one way (real errors correlate, so a retry may repeat a mistake)
and pessimistic in another (models can recover from early errors later). The qualitative message is robust: for long
reasoning, the ability to **detect** errors is worth more than a small gain in per-step accuracy. Dziri et al., *Faith and
Fate: Limits of Transformers on Compositionality* (2023), showed exactly this decay on multi-digit multiplication and logic
puzzles as the number of steps grows.
:::

## Sampling more: pass@k, voting and verifiers

A cheap way to spend more inference compute is to sample several answers and combine them.

**pass@k** is the probability that at least one of $k$ samples is correct. Estimating it as $1 - (1 - \hat p)^k$ from the
fraction $\hat p$ of correct samples is biased. Chen et al., *Evaluating Large Language Models Trained on Code* (2021), gave
the unbiased estimator: draw $n \ge k$ samples, count $c$ correct, and use
$$
\widehat{\text{pass@}k} = 1 - \frac{\binom{n - c}{k}}{\binom{n}{k}},
$$
the probability that a random size-$k$ subset of the $n$ samples contains a correct one. Brown et al., *Large Language
Monkeys: Scaling Inference Compute with Repeated Sampling* (2024), found that coverage (the fraction of problems solved by at
least one of $k$ samples) grows roughly log-linearly in $k$ over several orders of magnitude, so that a small model with
many samples can beat a large one with few, **if** you can tell which sample is right.

That "if" is the crux. With a perfect **verifier** (unit tests, a proof checker, a numerical answer key) you get pass@k.
Without one you must choose:

* **Majority voting** (self-consistency; Wang et al., *Self-Consistency Improves Chain of Thought Reasoning in Language
  Models*, 2023): sample many chains and return the most common final answer. It converges to the **mode** of the model's
  answer distribution. If the correct answer is the most likely single answer, accuracy goes to 1 as samples grow; if one
  wrong answer is more likely, it goes to 0.
* **Best-of-N with a learned verifier** (Cobbe et al., *Training Verifiers to Solve Math Word Problems*, 2021): train a model
  to score solutions and return the highest-scoring one. An **outcome reward model** (ORM) scores the final answer; a **process
  reward model** (PRM) scores each step. Lightman et al., *Let's Verify Step by Step* (2024), found that process supervision
  trained a substantially better verifier on competition mathematics than outcome supervision; Uesato et al., *Solving math
  word problems with process- and outcome-based feedback* (2022), had found the two similar on final accuracy but process
  supervision better at producing correct reasoning traces.

A learned verifier is itself imperfect, and best-of-N **searches** against it: the more candidates you score, the more likely
you find one that fools it. This is Goodhart's law at inference time, and lesson 5 meets it again in training.

:::example Best-of-N against a verifier that can be fooled
**Problem.** A model's samples are correct 30% of the time. A verifier scores a sample as $\text{noise} + 1$ if correct,
$\text{noise} + 0$ if wrong, with standard normal noise, except that 5% of wrong samples are "plausible-looking" and score
$\text{noise} + 2$. How does best-of-N accuracy change with $N$?

**Plan.** Simulate 4,000 problems for each $N$; pick the highest-scoring sample; record whether it is correct.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
def best_of_n(N, p_correct=0.3, q_plausible=0.05, trials=4000):
    correct = rng.uniform(size=(trials, N)) < p_correct
    plausible = ~correct & (rng.uniform(size=(trials, N)) < q_plausible)
    score = rng.normal(size=(trials, N)) + 1.0 * correct + 2.0 * plausible
    pick = score.argmax(axis=1)
    return correct[np.arange(trials), pick].mean()

for N in [1, 2, 4, 8, 16, 32, 64, 256, 1024]:
    acc = best_of_n(N)
    print(f"N = {N:5d}: accuracy {acc:.3f}  " + "#" * int(60 * acc))
```

1. From $N = 1$ to about $N = 16$ accuracy nearly doubles (0.30 to about 0.57): the verifier's signal helps.
2. Beyond that it falls: with many candidates, there is almost always a plausible-looking wrong one, and its higher mean
   score wins. At $N = 1024$ accuracy is back close to the single-sample value.

**Check.** As $N \to \infty$ the maximum is decided by whichever group has the heaviest upper tail, here the plausible wrong
answers. Gao, Schulman and Hilton, *Scaling Laws for Reward Model Overoptimization* (2023), measured the same rise-then-fall
of the true score as best-of-N optimises a learned reward harder. Practical systems therefore tune $N$ on held-out problems,
combine verifiers with voting, or use exact verifiers wherever they exist.
:::

## Search and planning

Sampling independently wastes work: two samples often share a good first half and differ only later. **Search** reuses
partial solutions. Yao et al., *Tree of Thoughts: Deliberate Problem Solving with Large Language Models* (2023), had a
model propose several next "thoughts", score partial solutions, and run breadth- or depth-first search with backtracking;
on the Game of 24 (combine four numbers with $+,-,\times,\div$ to make 24) this raised success from a few percent with CoT
to most problems. Hao et al., *Reasoning with Language Model is Planning with World Model* (2023), used the model as both
world model and policy inside Monte Carlo tree search. These descend from the classical combination of a learned policy, a
learned value function and tree search in game playing (Silver et al., *Mastering the game of Go without human knowledge*,
2017).

For problems with an exact checker, plain search is a strong baseline that every learned method should be compared against.
The Game of 24 is small enough to solve exhaustively:

```python run
from fractions import Fraction
import itertools

def solve24(nums, target=24):
    """Depth-first search over ways to combine two numbers into one; exact arithmetic with fractions."""
    def rec(items):
        if len(items) == 1:
            return items[0][1] if items[0][0] == target else None
        for i, j in itertools.permutations(range(len(items)), 2):
            (a, ea), (b, eb) = items[i], items[j]
            rest = [items[k] for k in range(len(items)) if k not in (i, j)]
            options = [(a + b, f"({ea}+{eb})"), (a - b, f"({ea}-{eb})"), (a * b, f"({ea}*{eb})")]
            if b != 0:
                options.append((a / b, f"({ea}/{eb})"))
            for value, expr in options:
                found = rec(rest + [(value, expr)])
                if found:
                    return found
        return None
    return rec([(Fraction(n), str(n)) for n in nums])

for q in [(4, 7, 8, 8), (3, 3, 8, 8), (1, 5, 5, 5), (1, 1, 1, 1)]:
    print(q, "->", solve24(q))
```

The search space has at most $(12 \cdot 4)(6 \cdot 4)(2 \cdot 4) = 9{,}216$ leaves (an ordered pair and one of four
operations at each of three steps, with many duplicates), so brute force takes milliseconds. Notice the hardest instance, $(3, 3, 8, 8) \to 8/(3 - 8/3)$,
needs a fraction that no "natural" step-by-step heuristic suggests. Language-model search helps when the space is too large
to enumerate **and** the model's proposals and evaluations are much better than random.

How good are language models at **planning**, choosing a sequence of actions to reach a goal? Valmeekam et al., *On the
Planning Abilities of Large Language Models: A Critical Investigation* (2023), tested models on classical planning domains
(Blocksworld and obfuscated variants with renamed objects) and found low success rates without external help, falling further
when names were obfuscated, which suggests pattern retrieval rather than planning. Kambhampati et al., *LLMs Can't Plan, But
Can Help Planning in LLM-Modulo Frameworks* (2024), argued for using models as **generators** inside a loop with sound
external verifiers. Later reasoning-trained models perform much better on these benchmarks; how much of the gain is general
planning ability is **debated**.

## Learning to reason: reinforcement learning with verifiable rewards

Prompting elicits reasoning; training can improve it. The simplest loop is **expert iteration**: sample many solutions,
keep those that reach the correct answer, fine-tune on them, repeat. Zelikman, Wu, Mu and Goodman, *STaR: Bootstrapping
Reasoning With Reasoning* (2022), added "rationalisation" (generating a rationale given the answer when the model fails).

The current approach treats the model as a policy and the checker as a reward: **reinforcement learning with verifiable
rewards** (RLVR). For a prompt $q$, sample a group of $G$ completions $o_1, \dots, o_G$ and score each with a reward $r_i$
(1 if the final answer checks, 0 otherwise). **Group relative policy optimisation** (GRPO), introduced in Shao et al.,
*DeepSeekMath: Pushing the Limits of Mathematical Reasoning in Open Language Models* (2024), skips the learned value function
of PPO (ai-301 lesson 6) and uses the group as its own baseline:
$$
\hat A_i = \frac{r_i - \operatorname{mean}(r_1, \dots, r_G)}{\operatorname{std}(r_1, \dots, r_G)}, \qquad
\mathcal J(\theta) = \frac1G\sum_{i=1}^G \frac{1}{|o_i|}\sum_t \min\!\big(\rho_{i,t}\hat A_i,\ \mathrm{clip}(\rho_{i,t}, 1-\varepsilon, 1+\varepsilon)\hat A_i\big)
- \beta\,\mathrm{KL}(\pi_\theta\,\|\,\pi_{\text{ref}}),
$$
where $\rho_{i,t}$ is the probability ratio between the new and old policy for token $t$ of completion $i$. Completions better
than their group's average are reinforced, worse ones suppressed; a group where all completions score the same gives no
signal. Guo et al., *DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via Reinforcement Learning* (2025), reported that
applying this kind of RL directly to a pretrained base model, with only answer-correctness and format rewards, produced long
chains of thought with self-checking and backtracking, and large gains on mathematics benchmarks. Snell, Lee, Xu and Kumar,
*Scaling LLM Test-Time Compute Optimally can be More Effective than Scaling Model Parameters* (2024), studied the trade-off
between inference compute and parameters and found that for problems of moderate difficulty, extra test-time compute
allocated adaptively can substitute for a much larger model.

What does RL actually add? A miniature makes one hypothesis concrete. Suppose a model has three "strategies" for solving
problems: strategy 0 works on 70% of problems, strategy 1 on 20%, strategy 2 on 10%, each with success probability 0.6 when it
applies. The base policy picks a strategy uniformly, and (to keep the miniature tiny) the policy does not see the problem.
Train it with GRPO and watch pass@1 and pass@64.

```python run
import numpy as np

rng = np.random.default_rng(0)
P = np.zeros((100, 3)); P[:70, 0] = 0.6; P[70:90, 1] = 0.6; P[90:, 2] = 0.6   # success prob of each strategy per problem

def pass_at_k(pi, k):
    s = P @ pi                                    # per-problem probability one sample succeeds
    return np.mean(1 - (1 - s) ** k)

theta, G, lr = np.zeros(3), 8, 0.1
for step in range(301):
    pi = np.exp(theta) / np.exp(theta).sum()
    if step % 75 == 0:
        print(f"step {step:3d}: policy {np.round(pi, 3)}  pass@1 {pass_at_k(pi, 1):.3f}  pass@64 {pass_at_k(pi, 64):.3f}")
    j = rng.integers(100)                         # a training problem
    a = rng.choice(3, size=G, p=pi)               # a group of G attempts
    r = (rng.uniform(size=G) < P[j, a]).astype(float)
    if r.std() == 0:
        continue                                  # all equal: no learning signal
    A = (r - r.mean()) / r.std()                  # group-relative advantages
    grad = sum(Ai * (np.eye(3)[ai] - pi) for ai, Ai in zip(a, A)) / G   # policy gradient of log-softmax
    theta += lr * grad
```

Pass@1 doubles, from 0.20 to about 0.40, as the policy concentrates on the strategy that works most often. But pass@64 falls
from 1.00 to about 0.90: the trained policy almost never tries the rare strategies, so problems that need them are no longer
solved even with many samples. RL here **sharpens** the distribution towards what already works rather than adding new
abilities. A 2025 study (Yue et al., *Does Reinforcement Learning Really Incentivize Reasoning Capacity in LLMs Beyond the Base
Model?*) reported this pattern in real models: RL-trained models win at small $k$ while their base models solve more problems
at very large $k$. Whether RL can teach genuinely new reasoning strategies, and under what conditions (longer training, harder
problems, exploration bonuses), is one of the most active **open** questions in the field.

## Is it reasoning? Faithfulness, robustness and contamination

Three lines of evidence complicate the picture.

**Faithfulness.** Is the written chain the actual cause of the answer? Turpin, Michael, Perez and Bowman, *Language Models
Don't Always Say What They Think: Unfaithful Explanations in Chain-of-Thought Prompting* (2023), biased prompts (for example by
making the answer always "(A)" in the few-shot examples); models followed the bias and wrote plausible chains that never
mentioned it. Lanham et al., *Measuring Faithfulness in Chain-of-Thought Reasoning* (2023), truncated or corrupted chains and
found that how much the answer depends on the chain varies widely across tasks, and is sometimes lower for larger models. For
safety, monitoring chains of thought is only as useful as they are faithful; whether training pressure on chains makes them
less faithful is **open**.

**Robustness.** Mirzadeh et al., *GSM-Symbolic: Understanding the Limitations of Mathematical Reasoning in Large Language
Models* (2025), generated variants of grade-school word problems with changed names and numbers, and found accuracy drops and
high variance across variants, larger when irrelevant clauses were added. Berglund et al., *The Reversal Curse: LLMs trained on
"A is B" fail to learn "B is A"* (2024), showed that a fact learned in one direction is not automatically available in the
other. Both suggest that some apparent reasoning relies on surface patterns.

**Contamination.** Benchmark problems leak into pretraining data. A model that has seen a solution can "reason" its way to it.
Use held-out problems created after the model's training cut-off, perturbed variants, or procedurally generated tasks (as in
ai-301 lesson 7).

| Claim | Status |
|---|---|
| CoT increases the expressive power of fixed-depth transformers | **theorem** (under precision and architecture assumptions) |
| CoT and self-consistency improve accuracy on multi-step problems for large models | **established** |
| Process supervision trains better verifiers than outcome supervision | **established** on competition maths; generality debated |
| Best-of-N against learned verifiers over-optimises at large N | **established** |
| RL with verifiable rewards substantially improves maths and code benchmarks | **established** (many independent replications on open models) |
| RL teaches new strategies rather than sharpening existing ones | **contested** |
| Written chains faithfully reflect the model's computation | **often false**; varies by task |
| Language models can plan in unfamiliar domains without external verifiers | **contested**; improving rapidly |

Open problems with leads:

1. **Does RL create new capabilities?** *Lead:* a synthetic task where the base model provably has zero coverage for some
   problem class (for example compositions of operations never seen together), train a small transformer with GRPO, and test
   whether pass@k on that class ever becomes non-zero. Read Yue et al. (2025) for the measurement protocol.
2. **Verifiers that resist optimisation.** *Lead:* extend the best-of-N miniature to train the verifier adversarially on the
   samples it is fooled by, and measure whether the peak moves to larger $N$. Then read Gao et al. (2023) on scaling the reward
   model.
3. **Allocating test-time compute.** Given a budget, when should you sample more, search deeper or revise sequentially?
   *Lead:* Snell et al. (2024) define a compute-optimal strategy conditioned on estimated difficulty; reproduce their
   difficulty-binned analysis on a small model and a procedurally generated arithmetic dataset.
4. **Faithfulness metrics.** *Lead:* Lanham et al.'s interventions (truncation, adding mistakes, paraphrasing) are cheap;
   apply them to a small open reasoning model on GSM8K-style problems and test whether RL training changes faithfulness.
5. **Planning with learned world models.** *Lead:* compare a language model proposer plus a sound plan validator (the classical
   VAL tool for PDDL) against a classical planner on Blocksworld instances of growing size; the interesting quantity is how the
   number of validator calls grows with problem size.

:::warning Common mistakes
1. **Estimating pass@k as $1 - (1 - \hat p)^k$ from a few samples.** It is biased (especially when $\hat p = 0$ or $1$); use the
   combinatorial estimator with $n \ge k$ samples.
2. **Comparing methods at different inference budgets.** A method that samples 64 times should be compared with baselines
   given 64 samples (majority vote, best-of-64), not with a single greedy answer.
3. **Trusting a learned verifier at large N.** Tune $N$ on held-out data and check for the rise-and-fall curve.
4. **Treating a written chain as an explanation.** Test faithfulness with interventions before relying on it.
5. **Ignoring contamination.** Report results on problems created after the model's data cut-off or on perturbed variants.
:::

:::quiz Quick check
- q: "Each step of a 20-step derivation is right with probability 0.9, independently. What is the probability the whole chain is right?"
  options: ["About 0.12", "0.9", "About 0.5", "0.18"]
  answer: A
  solution: |
    1. All 20 steps must be right: $0.9^{20}$.
    2. $\ln(0.9^{20}) = 20 \ln 0.9 \approx -2.11$, so $0.9^{20} \approx e^{-2.11} \approx$ **0.12**.
    3. B ignores compounding; C and D are guesses: $0.18$ would be $0.9^{16}$.
- q: "You draw n = 5 samples for a problem and c = 1 is correct. What is the unbiased estimate of pass@2?"
  options: ["0.4", "0.36", "0.2", "0.64"]
  answer: A
  solution: |
    1. pass@2 = $1 - \binom{4}{2} / \binom{5}{2} = 1 - 6/10 =$ **0.4**.
    2. This is the chance that a random pair of the 5 samples includes the correct one: 4 of the 10 pairs do.
    3. B is the biased plug-in $1 - 0.8^2$; C is pass@1; D is $0.8^2$, the chance of missing under the plug-in.
- q: "Majority voting over many samples converges to the model's most likely answer. When does more voting make accuracy worse?"
  options: ["When some single wrong answer is more likely than the correct answer", "When the correct answer has probability below 0.5", "Never: voting always helps", "When the samples are independent"]
  answer: A
  solution: |
    1. With many votes, the most frequent answer is the mode of the answer distribution.
    2. If one wrong answer has higher probability than the correct one, the mode is wrong and accuracy tends to 0: **A**.
    3. B is not enough: the correct answer can have probability 0.3 and still be the mode if the wrong mass is spread over many answers. C is false; D is the normal assumption, not a cause.
- q: "In the GRPO miniature, which changes happened during training? Select all that apply."
  type: multi
  options: ["pass@1 increased", "pass@64 decreased", "The policy became more diverse", "The rarely useful strategies were learned better"]
  answer: [A, B]
  solution: |
    1. The policy concentrated on strategy 0, which succeeds on the most problems, so pass@1 rose (0.20 to about 0.40): A.
    2. Problems needing strategies 1 or 2 are now rarely attempted correctly, so coverage at k = 64 fell (1.00 to about 0.90): B.
    3. C is the opposite of what happened; D is false because the policy moved away from those strategies.
:::

## Exercises

:::exercise [easy] Chains with and without checking
Write `chain_success(eps, L)` (probability an $L$-step chain is fully correct when each step fails with probability `eps`)
and `chain_success_with_retries(eps, L, retries)` (with a perfect checker allowing `retries` extra attempts per step).

```python starter
def chain_success(eps, L):
    pass

def chain_success_with_retries(eps, L, retries):
    pass
```

```python tests
assert abs(chain_success(0.05, 30) - 0.95 ** 30) < 1e-12
assert chain_success(0.0, 100) == 1.0
assert abs(chain_success_with_retries(0.05, 30, 0) - chain_success(0.05, 30)) < 1e-12, "zero retries is no checking"
assert abs(chain_success_with_retries(0.05, 30, 2) - (1 - 0.05 ** 3) ** 30) < 1e-12
assert chain_success_with_retries(0.2, 50, 3) > 0.9 > chain_success(0.2, 50)
```

:::solution
```python
def chain_success(eps, L):
    return (1 - eps) ** L

def chain_success_with_retries(eps, L, retries):
    return (1 - eps ** (retries + 1)) ** L
```
A step now fails only if every one of its `retries + 1` attempts fails, probability $\epsilon^{r+1}$. Even a weak reasoner
(80% per step) completes 50-step chains more than 90% of the time with three retries and a perfect checker. That is the
logic behind pairing models with exact checkers (unit tests, proof assistants): checking turns long-horizon reliability from
exponentially small into nearly 1.
:::
:::

:::exercise [easy] Unbiased pass@k
Write `pass_at_k(n, c, k)` returning the unbiased estimator $1 - \binom{n-c}{k}/\binom{n}{k}$. Compute it as a product to
avoid huge binomial coefficients: $\binom{n-c}{k}/\binom{n}{k} = \prod_{i=0}^{k-1}\frac{n - c - i}{n - i}$.

```python starter
def pass_at_k(n, c, k):
    pass
```

```python tests
import itertools
assert abs(pass_at_k(5, 1, 2) - 0.4) < 1e-12
assert pass_at_k(10, 0, 5) == 0.0
assert pass_at_k(10, 7, 4) == 1.0, "with fewer than k wrong samples every k-subset contains a correct one"
samples = [1, 0, 0, 1, 0, 0, 0]
subsets = list(itertools.combinations(samples, 3))
brute = sum(max(s) for s in subsets) / len(subsets)
assert abs(pass_at_k(7, 2, 3) - brute) < 1e-12, "must match the average over all k-subsets"
assert 0 < pass_at_k(1000, 3, 100) < 1
```

:::solution
```python
def pass_at_k(n, c, k):
    if n - c < k:
        return 1.0
    prob_all_wrong = 1.0
    for i in range(k):
        prob_all_wrong *= (n - c - i) / (n - i)
    return 1.0 - prob_all_wrong
```
The estimator averages "did this subset of size $k$ contain a correct sample?" over all subsets of the $n$ samples, which is
exactly the test's brute-force computation. Because it averages over subsets of real samples rather than plugging $\hat p$
into $1 - (1-p)^k$, it is unbiased for every $k \le n$. The product form never forms a binomial coefficient, so it works for
$n$ in the thousands.
:::
:::

:::exercise [medium] When voting helps and when it hurts
Write `vote_accuracy(probs, N, trials=4000, seed=0)` where `probs[0]` is the probability of the correct answer and the other
entries are probabilities of distinct wrong answers (summing to 1). Simulate `N` samples per trial, take the most common
answer (break ties at random), and return the fraction of trials where it is correct.

```python starter
import numpy as np

def vote_accuracy(probs, N, trials=4000, seed=0):
    pass
```

```python tests
spread = [0.3] + [0.07] * 10                    # correct answer is the mode
biased = [0.3, 0.4, 0.3]                         # one wrong answer is more likely
assert abs(vote_accuracy(spread, 1) - 0.3) < 0.03
assert vote_accuracy(spread, 25) > 0.8, "voting should help when the correct answer is the mode"
assert vote_accuracy(biased, 51) < 0.2, "voting should hurt when a wrong answer is the mode"
assert vote_accuracy(biased, 51) < vote_accuracy(biased, 1)
```

:::hint
Draw all samples at once with `rng.choice(len(probs), size=(trials, N), p=probs)`, count each answer per trial with a loop
over answers or `np.apply_along_axis(np.bincount, ...)`, add tiny random noise to the counts to break ties, and take
`argmax`.
:::

:::solution
```python
import numpy as np

def vote_accuracy(probs, N, trials=4000, seed=0):
    rng = np.random.default_rng(seed)
    K = len(probs)
    draws = rng.choice(K, size=(trials, N), p=probs)
    counts = np.stack([(draws == a).sum(axis=1) for a in range(K)], axis=1).astype(float)
    counts += rng.uniform(0, 0.1, size=counts.shape)      # random tie-breaking
    return float(np.mean(counts.argmax(axis=1) == 0))
```
Voting estimates the mode of the answer distribution, and more samples estimate it better. If the model's single most likely
answer is correct, accuracy goes to 1 even when that answer has probability only 0.3; if a wrong answer is the mode, voting
amplifies a systematic error. Self-consistency therefore works best when errors are diverse (many different wrong answers)
and fails on problems where the model has a confident misconception.
:::
:::

:::exercise [medium] Finding the best N
Write `best_of_n_accuracy(N, p_correct, q_plausible, boost, trials=4000, seed=0)` simulating the worked example (correct
samples get +1, plausible wrong samples get +`boost`), and `best_n(Ns, **kw)` returning the `N` from the list `Ns` with the
highest accuracy.

```python starter
import numpy as np

def best_of_n_accuracy(N, p_correct, q_plausible, boost, trials=4000, seed=0):
    pass

def best_n(Ns, **kw):
    pass
```

```python tests
kw = dict(p_correct=0.3, q_plausible=0.05, boost=2.0)
Ns = [1, 4, 16, 64, 256, 1024]
assert abs(best_of_n_accuracy(1, **kw) - 0.3) < 0.03
assert best_of_n_accuracy(16, **kw) > best_of_n_accuracy(1, **kw) + 0.15
assert best_of_n_accuracy(1024, **kw) < best_of_n_accuracy(16, **kw) - 0.1, "over-optimisation should appear"
assert best_n(Ns, **kw) in (4, 16, 64)
honest = dict(p_correct=0.3, q_plausible=0.0, boost=2.0)
assert best_n(Ns, **honest) >= 256, "with no exploitable wrong answers, more samples keep helping"
```

:::hint
Copy the worked example's simulation but create the generator from `seed` inside the function so results are reproducible.
`best_n` is one line with `max(Ns, key=...)`.
:::

:::solution
```python
import numpy as np

def best_of_n_accuracy(N, p_correct, q_plausible, boost, trials=4000, seed=0):
    rng = np.random.default_rng(seed)
    correct = rng.uniform(size=(trials, N)) < p_correct
    plausible = ~correct & (rng.uniform(size=(trials, N)) < q_plausible)
    score = rng.normal(size=(trials, N)) + 1.0 * correct + boost * plausible
    pick = score.argmax(axis=1)
    return float(correct[np.arange(trials), pick].mean())

def best_n(Ns, **kw):
    return max(Ns, key=lambda N: best_of_n_accuracy(N, **kw))
```
With no plausible wrong answers, correct samples always have the higher-mean score distribution, so best-of-N accuracy keeps
rising towards 1 as $N$ grows. A small population of wrong answers that the verifier over-rates changes the limit: at large
$N$ one of them is almost always present and wins. The optimal $N$ is finite and must be found empirically, which is the
inference-time face of reward over-optimisation.
:::
:::

:::exercise [hard] GRPO sharpens
Write `grpo_train(P, steps=300, G=8, lr=0.1, seed=0)` that trains a context-free softmax policy over strategies (columns of
`P`, a problems-by-strategies matrix of success probabilities) with group-relative advantages as in the lesson, and returns the
final policy. Write `pass_at_k(P, pi, k)`. Show that training raises pass@1 and lowers pass@64 on the lesson's `P`.

```python starter
import numpy as np

def pass_at_k(P, pi, k):
    pass

def grpo_train(P, steps=300, G=8, lr=0.1, seed=0):
    pass
```

```python tests
import numpy as np
P = np.zeros((100, 3)); P[:70, 0] = 0.6; P[70:90, 1] = 0.6; P[90:, 2] = 0.6
base = np.ones(3) / 3
pi = grpo_train(P)
assert abs(pi.sum() - 1) < 1e-9 and pi.argmax() == 0
assert pass_at_k(P, pi, 1) > pass_at_k(P, base, 1) + 0.1, "RL should raise pass@1"
assert pass_at_k(P, pi, 64) < pass_at_k(P, base, 64) - 0.05, "and lower coverage at large k"
Q = np.full((50, 2), 0.5)
assert abs(grpo_train(Q)[0] - 0.5) < 0.25, "equal strategies: no systematic preference"
```

:::hint
The gradient of $\log \pi_a$ with respect to the logits is $e_a - \pi$. Skip groups whose rewards are all equal (their
standard deviation is 0). Per-problem success is $s = P\pi$ and pass@k is the mean of $1 - (1 - s)^k$.
:::

:::solution
```python
import numpy as np

def pass_at_k(P, pi, k):
    s = P @ pi
    return float(np.mean(1 - (1 - s) ** k))

def grpo_train(P, steps=300, G=8, lr=0.1, seed=0):
    rng = np.random.default_rng(seed)
    n_prob, K = P.shape
    theta = np.zeros(K)
    for _ in range(steps):
        pi = np.exp(theta - theta.max()); pi /= pi.sum()
        j = rng.integers(n_prob)
        a = rng.choice(K, size=G, p=pi)
        r = (rng.uniform(size=G) < P[j, a]).astype(float)
        if r.std() == 0:
            continue
        A = (r - r.mean()) / r.std()
        grad = np.zeros(K)
        for ai, Ai in zip(a, A):
            grad += Ai * (np.eye(K)[ai] - pi)
        theta += lr * grad / G
    pi = np.exp(theta - theta.max())
    return pi / pi.sum()
```
The group-relative advantage rewards a strategy for beating its own group's average on the same problem, so a strategy that
succeeds on more problems is reinforced more often. Without context, the best the policy can do for pass@1 is to put its mass
on the most widely useful strategy, which destroys the diversity that made the base policy solve everything at large $k$.
Real policies see the problem and can in principle learn when to use which strategy; whether they do, or mostly collapse
towards common patterns, is the open question this miniature isolates.
:::
:::

:::exercise [hard] Exhaustive search as a baseline
Write `solve24(nums, target=24)` returning a string expression using each number exactly once with $+,-,\times,\div$ (any
parenthesisation) that evaluates exactly to `target`, or `None` if impossible. Then write `fraction_solvable(quads)` giving the
fraction of a list of 4-tuples that are solvable.

```python starter
from fractions import Fraction
import itertools

def solve24(nums, target=24):
    pass

def fraction_solvable(quads):
    pass
```

```python tests
from fractions import Fraction
def check(nums, expr, target=24):
    import re
    used = sorted(int(x) for x in re.findall(r"\d+", expr))
    assert used == sorted(nums), f"{expr} must use exactly {nums}"
    tree = re.sub(r"(\d+)", r"Fraction(\1)", expr)
    assert eval(tree) == target, f"{expr} does not make {target}"
for q in [(4, 7, 8, 8), (3, 3, 8, 8), (1, 5, 5, 5), (1, 2, 3, 4)]:
    e = solve24(q)
    assert e is not None, f"{q} is solvable"
    check(q, e)
assert solve24((1, 1, 1, 1)) is None
assert solve24((5, 5, 5, 5), target=30) is not None
assert abs(fraction_solvable([(1, 1, 1, 1), (4, 7, 8, 8), (3, 3, 8, 8), (1, 1, 1, 2)]) - 0.5) < 1e-12
```

:::hint
Represent the state as a list of (value, expression) pairs. Pick an ordered pair, replace it by each possible combination,
and recurse; succeed when one item with the target value remains. Use `Fraction` so that $8/(3 - 8/3)$ is exactly 24.
:::

:::solution
```python
from fractions import Fraction
import itertools

def solve24(nums, target=24):
    def rec(items):
        if len(items) == 1:
            return items[0][1] if items[0][0] == target else None
        for i, j in itertools.permutations(range(len(items)), 2):
            (a, ea), (b, eb) = items[i], items[j]
            rest = [items[k] for k in range(len(items)) if k not in (i, j)]
            options = [(a + b, f"({ea}+{eb})"), (a - b, f"({ea}-{eb})"), (a * b, f"({ea}*{eb})")]
            if b != 0:
                options.append((a / b, f"({ea}/{eb})"))
            for value, expr in options:
                found = rec(rest + [(value, expr)])
                if found:
                    return found
        return None
    return rec([(Fraction(n), str(n)) for n in nums])

def fraction_solvable(quads):
    return sum(solve24(q) is not None for q in quads) / len(quads)
```
Every expression tree over four numbers is produced by repeatedly combining two numbers, so the search is complete, and the
exact `Fraction` arithmetic makes the checker sound. The whole space for four numbers is a few thousand leaves. This is the
baseline every Tree-of-Thoughts-style result on this puzzle should be read against: language-model search is interesting
not when it beats chance, but when it handles spaces that brute force cannot enumerate, with fewer checker calls.
:::
:::

:::summary
- **Chain of thought** adds serial computation (provably extending what fixed-depth transformers can express) and makes errors
  checkable; chain accuracy decays as $(1 - \epsilon)^L$ without checks and recovers with verification and retries.
- Use the **unbiased pass@k** estimator. **Majority voting** converges to the mode of the answer distribution; **best-of-N**
  against a learned verifier over-optimises at large $N$.
- **Search** (Tree of Thoughts, MCTS) reuses partial solutions; with exact checkers, brute-force search is the baseline to beat.
  Planning without external verifiers remains contested.
- **RL with verifiable rewards** (GRPO: group-relative advantages, clipping, KL to a reference) produced large gains in
  maths and code; whether it creates new strategies or **sharpens** existing ones (higher pass@1, lower pass@k) is open.
- Written chains are often **unfaithful**; robustness tests and contamination checks are essential before claiming reasoning.
:::
