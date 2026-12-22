---
title: "Fine-tuning and alignment"
minutes: 110
objectives:
  - "Turn a pretrained model into an instruction follower with supervised fine-tuning and loss masking"
  - "Explain and implement LoRA as a trainable low-rank update, and say when it matches full fine-tuning"
  - "Fit a Bradley-Terry reward model from pairwise preferences"
  - "Derive the optimal policy of KL-regularised reward maximisation, and from it the DPO loss"
  - "Recognise reward hacking and the other ways alignment training goes wrong"
---

A freshly pretrained model is a superb text predictor and a poor assistant. Ask it "What is the capital of Australia?" and it may
well continue with "What is the capital of Brazil? What is the capital of Canada?", because a list of quiz questions is a perfectly
likely continuation of a quiz question. Everything it needs to answer is already in its weights; what it lacks is the *habit* of
answering, and any sense of which of its many possible continuations people actually want. Closing that gap takes surprisingly
little data and compute compared with pretraining, a few thousand to a few million examples, but the methods are subtle, because
"what people want" is hard to write down as a loss function. This lesson covers the post-training stack: supervised fine-tuning,
parameter-efficient fine-tuning with LoRA, reward models, reinforcement learning from human feedback and direct preference
optimisation.

## Supervised fine-tuning

**Supervised fine-tuning** (SFT), or **instruction tuning**, continues training the pretrained model with the same next-token loss,
on demonstrations of the behaviour you want: prompts paired with good responses, written by people or by other models and filtered
for quality. Conversations are serialised with a **chat template**, special tokens that mark who is speaking:

```text
<|system|>You are a concise assistant.<|end|>
<|user|>What is the capital of Australia?<|end|>
<|assistant|>Canberra.<|end|>
```

Two details matter. First, the loss is applied only to the tokens the model should learn to *produce*, the assistant's replies
and their end markers, by **masking** the loss on everything else; otherwise the model spends capacity learning to imitate users.
Second, the special tokens must be unforgeable by user text (lesson 1), so that a user cannot type their way into the system role.

Quality beats quantity here. The LIMA study (Zhou and colleagues, 2023) fine-tuned a large pretrained model on just 1,000 carefully
chosen examples and obtained a capable assistant, supporting what its authors called the **superficial alignment hypothesis**: the
knowledge comes from pretraining, and fine-tuning mainly teaches format and style. A learning rate about ten times smaller than in
pretraining, and only one to three epochs, are typical, because a small data set is easy to overfit and fine-tuning on it can erode
general abilities (**catastrophic forgetting**).

```python run
import numpy as np

SPECIAL = {"<|system|>": 0, "<|user|>": 1, "<|assistant|>": 2, "<|end|>": 3}

def render(messages, encode):
    """Return token ids and a loss mask that is 1 exactly on assistant content and its end marker."""
    ids, mask = [], []
    for role, text in messages:
        body = encode(text) + [SPECIAL["<|end|>"]]
        ids += [SPECIAL[f"<|{role}|>"]] + body
        mask += [0] + [1 if role == "assistant" else 0] * len(body)
    return np.array(ids), np.array(mask)

encode = lambda s: [4 + ord(c) % 60 for c in s]          # a stand-in tokeniser
msgs = [("system", "Be brief."), ("user", "Capital of Australia?"), ("assistant", "Canberra.")]
ids, mask = render(msgs, encode)
print(len(ids), "tokens, of which", mask.sum(), "are trained on")

rng = np.random.default_rng(0)
token_losses = rng.uniform(0.5, 3.0, len(ids))           # per-token losses from some model
print("mean loss over all tokens:      ", token_losses.mean().round(3))
print("mean loss over assistant tokens:", (token_losses * mask).sum() / mask.sum())
```

## Parameter-efficient fine-tuning: LoRA

Full fine-tuning updates every weight, so it needs the full 16 bytes per parameter of lesson 5 and produces a complete copy of the
model for each task. Yet the *change* fine-tuning makes seems to be simple: Aghajanyan and colleagues (2021) found that fine-tuning
can be done in random low-dimensional subspaces of a few hundred to a few thousand dimensions with little loss, a low **intrinsic
dimension**. **LoRA** (low-rank adaptation, Hu and colleagues, 2021) builds on this. Freeze the pretrained weight
$W_0 \in \mathbb{R}^{d_{\text{in}} \times d_{\text{out}}}$ and learn a low-rank update:
$$
W = W_0 + \frac{\alpha}{r}\,AB,\qquad A \in \mathbb{R}^{d_{\text{in}} \times r},\quad B \in \mathbb{R}^{r \times d_{\text{out}}},\quad r \ll d .
$$
$A$ starts random and $B$ starts at **zero**, so training begins exactly at the pretrained model. The factor $\alpha/r$ keeps the
update's scale roughly independent of the chosen rank. The trainable parameters drop from $d_{\text{in}}d_{\text{out}}$ to
$r(d_{\text{in}} + d_{\text{out}})$: for a $4096 \times 4096$ projection with $r = 16$, from 16.8 million to 131 thousand, under 1%.

The gradients follow from the chain rule. If $G = \partial\mathcal{L}/\partial W$ is the gradient the weight would get in full
fine-tuning, then
$$
\frac{\partial\mathcal{L}}{\partial A} = \frac{\alpha}{r}\,G B^\top,\qquad \frac{\partial\mathcal{L}}{\partial B} = \frac{\alpha}{r}\,A^\top G .
$$
After training, the update can be **merged**, $W = W_0 + \frac{\alpha}{r}AB$, so inference costs nothing extra; or kept separate, so
that one base model serves many tasks by swapping small adapters. LoRA is usually applied to the attention projections and often
the MLP matrices too. **QLoRA** (Dettmers and colleagues, 2023) stores the frozen $W_0$ in 4 bits (lesson 5) while training the
adapters in 16 bits, which brings fine-tuning of a 65-billion-parameter model within reach of a single large accelerator.

:::example LoRA recovers a low-rank change
**Problem.** A linear "pretrained" layer $W_0$ (64 by 64) must be adapted to a new task whose ideal weights differ from $W_0$ by a
rank-2 matrix. With 256 noisy training examples, compare LoRA at ranks 1, 2 and 8 with full fine-tuning: trainable parameters,
training and test loss, and the singular values of the learned update.

**Plan.** Minimise mean squared error with Adam. For LoRA, compute $G$ as for full fine-tuning and map it to $A$ and $B$ with the
formulas above.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
d_in, d_out, n = 64, 64, 256
W0 = rng.normal(0, 1 / np.sqrt(d_in), (d_in, d_out))                    # the pretrained weights
W_task = W0 + 0.3 * rng.normal(size=(d_in, 2)) @ rng.normal(size=(2, d_out)) / np.sqrt(d_in)   # rank-2 change
X = rng.normal(size=(n, d_in)); Y = X @ W_task + 0.05 * rng.normal(size=(n, d_out))
Xt = rng.normal(size=(n, d_in)); Yt = Xt @ W_task
mse = lambda W, X, Y: ((X @ W - Y) ** 2).mean()
print(f"pretrained weights on the new task: test loss {mse(W0, Xt, Yt):.4f}")

def adam(params, grads, state, t, lr):
    for i, (p, g) in enumerate(zip(params, grads)):
        m, v = state.get(i, (0, 0))
        m, v = 0.9 * m + 0.1 * g, 0.999 * v + 0.001 * g * g
        state[i] = (m, v)
        p -= lr * (m / (1 - 0.9 ** t)) / (np.sqrt(v / (1 - 0.999 ** t)) + 1e-8)

def train_lora(r, alpha=8, steps=300, lr=0.05):
    A = rng.normal(0, 1 / np.sqrt(d_in), (d_in, r)); B = np.zeros((r, d_out)); state = {}
    for t in range(1, steps + 1):
        G = 2 * X.T @ (X @ (W0 + alpha / r * A @ B) - Y) / Y.size        # dL/dW
        adam([A, B], [alpha / r * G @ B.T, alpha / r * A.T @ G], state, t, lr)
    return W0 + alpha / r * A @ B, r * (d_in + d_out)

def train_full(steps=300, lr=0.01):
    W = W0.copy(); state = {}
    for t in range(1, steps + 1):
        adam([W], [2 * X.T @ (X @ W - Y) / Y.size], state, t, lr)
    return W, W.size

for name, (W, k) in [("LoRA r=1", train_lora(1)), ("LoRA r=2", train_lora(2)),
                     ("LoRA r=8", train_lora(8)), ("full", train_full())]:
    s = np.linalg.svd(W - W0, compute_uv=False)
    print(f"{name:9s}: {k:5d} trainable, train {mse(W, X, Y):.4f}, test {mse(W, Xt, Yt):.4f},"
          f" largest singular values of the update {s[:4].round(2)}")
```

1. Rank 1 cannot express a rank-2 change: it captures the largest direction and stalls.
2. Rank 2 matches the task with 256 parameters, 6% of the full matrix, and has the best test loss.
3. Rank 8 learns the same two directions; its extra directions stay near zero.
4. Full fine-tuning reaches the lowest *training* loss but a worse test loss: its 4,096 free parameters also fit the noise, visible
   as the small extra singular values.

**Check.** The singular values of every successful update show two large values (about 2.9 and 2.1) and nothing else of note,
the rank-2 structure we planted. When the true change really is low-rank, LoRA is not merely cheaper; its restricted capacity acts
as a regulariser.
:::

## Learning what people prefer: reward models

Demonstrations are expensive to write, and for many tasks people find it far easier to *compare* two responses than to write an
ideal one. Preference learning therefore collects comparisons: a prompt $x$, two responses, and a label saying which one a person
preferred, written $y_w \succ y_l$ (winner and loser). The standard model of such data is the **Bradley-Terry** model (1952): each
response has a scalar **reward** $r(x, y)$ and
$$
P(y_w \succ y_l \mid x) = \sigma\big(r(x, y_w) - r(x, y_l)\big),\qquad \sigma(z) = \frac{1}{1 + e^{-z}} .
$$
Only differences of rewards matter, so rewards are defined up to an additive constant per prompt. A **reward model**, usually the
language model itself with its unembedding replaced by a single scalar output, is trained by maximising the likelihood of the
observed labels, that is, by minimising
$$
\mathcal{L}_{\text{RM}} = -\,\mathbb{E}\big[\log\sigma\big(r_\phi(x, y_w) - r_\phi(x, y_l)\big)\big],
$$
which is logistic regression on reward differences.

:::example Fitting a Bradley-Terry reward model
**Problem.** Responses are summarised by four features: correctness, helpfulness, length and rudeness. Simulated annotators judge
1,000 pairs using a hidden reward $r = 2\cdot\text{correct} + 1\cdot\text{helpful} + 0.3\cdot\text{length} - 2\cdot\text{rude}$ under the
Bradley-Terry model. Fit a linear reward model and measure its agreement with held-out human labels.

**Plan.** With $r_\phi(y) = \mathbf{w}^\top\mathbf{f}(y)$, the loss is logistic regression on feature differences
$\Delta = \mathbf{f}(y_w) - \mathbf{f}(y_l)$, with gradient $-\mathbb{E}\big[(1 - \sigma(\mathbf{w}^\top\Delta))\,\Delta\big]$.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
w_true = np.array([2.0, 1.0, 0.3, -2.0])
names = ["correct", "helpful", "length", "rude"]

def make_pairs(n):
    F1, F2 = rng.normal(size=(n, 4)), rng.normal(size=(n, 4))
    first_wins = rng.random(n) < 1 / (1 + np.exp(-(F1 - F2) @ w_true))     # noisy human judgements
    return np.where(first_wins[:, None], F1 - F2, F2 - F1)                  # winner minus loser

D_train, D_test = make_pairs(1000), make_pairs(5000)
w = np.zeros(4)
for step in range(500):
    s = 1 / (1 + np.exp(-D_train @ w))
    w += 0.5 * ((1 - s)[:, None] * D_train).mean(0)                         # gradient ascent on log-likelihood
print("learned weights:", {k: round(float(v), 2) for k, v in zip(names, w)})
print(f"held-out agreement with humans: model {np.mean(D_test @ w > 0):.3f}, "
      f"the true reward itself {np.mean(D_test @ w_true > 0):.3f}")
```

1. The learned weights recover the hidden ones up to estimation noise, including the sign of rudeness.
2. The model agrees with held-out human labels about as often as the true reward does; neither reaches 100%, because the labels
   themselves are noisy.

**Check.** Real reward models typically agree with held-out human preferences only 65% to 75% of the time, partly because people
disagree with each other. The ceiling in the simulation (about 88%) comes from the same source: when two responses are close in
reward, a Bradley-Terry annotator is close to a coin flip.
:::

## RLHF: optimising against a reward, with a leash

With a reward model in hand, **reinforcement learning from human feedback** (RLHF; Christiano and colleagues, 2017; Ouyang and
colleagues, 2022, for instruction-following language models) fine-tunes the policy $\pi_\theta$ (the language model) to maximise
$$
J(\pi) = \mathbb{E}_{x,\ y \sim \pi(\cdot \mid x)}\big[r(x, y)\big] - \beta\,\mathrm{KL}\big(\pi(\cdot \mid x)\,\big\|\,\pi_{\text{ref}}(\cdot \mid x)\big),
$$
where $\pi_{\text{ref}}$ is the SFT model and $\beta > 0$. The **KL penalty** is essential. The reward model is only an approximation of
what people want, trained on responses like the reference model's. Pushed hard, a policy finds responses that the reward model
scores highly for the wrong reasons (very long answers, confident flattery, odd strings): **reward hacking**, an instance of
Goodhart's law. The KL term keeps the policy where the reward model is trustworthy. In practice $J$ is optimised with the
policy-gradient method **PPO** (proximal policy optimisation), sampling responses, scoring them, and updating with clipped steps.

For a single prompt the objective has a closed-form maximiser. Write $\pi(y)$ for the policy's probability of a complete response
$y$. Then
$$
J(\pi) = \sum_y\pi(y)\,r(y) - \beta\sum_y\pi(y)\log\frac{\pi(y)}{\pi_{\text{ref}}(y)}
= -\beta\sum_y\pi(y)\log\frac{\pi(y)}{\pi_{\text{ref}}(y)\,e^{r(y)/\beta}}
= -\beta\,\mathrm{KL}\big(\pi\,\|\,\pi^*\big) + \beta\log Z,
$$
with
$$
\pi^*(y) = \frac{1}{Z}\,\pi_{\text{ref}}(y)\,e^{r(y)/\beta},\qquad Z = \sum_y\pi_{\text{ref}}(y)\,e^{r(y)/\beta} .
$$
Since a KL divergence is zero only when the two distributions are equal, $J$ is maximised exactly at $\pi = \pi^*$: **the optimal policy
reweights the reference model by the exponentiated reward**. Large $\beta$ keeps $\pi^*$ near $\pi_{\text{ref}}$; small $\beta$
concentrates it on the highest-reward responses, including any the reward model wrongly loves.

```python run
import numpy as np

rng = np.random.default_rng(1)
n = 200
true_r = rng.normal(size=n)                    # what people actually want (unknown in practice)
proxy = true_r + rng.normal(0, 0.3, n)         # a learned reward model: mostly right...
bad = rng.choice(n, 3, replace=False)
true_r[bad] = -2.0                             # ...but three bad responses (say, confident flattery)
proxy[bad] = true_r.max() + 0.5                # receive the highest proxy scores of all
ref = rng.normal(size=n); ref[bad] = -4.0      # and the reference model rarely produces them
pi_ref = np.exp(ref) / np.exp(ref).sum()
for beta in [10, 3, 1, 0.5, 0.3, 0.2, 0.1, 0.05]:
    pi = pi_ref * np.exp(proxy / beta); pi /= pi.sum()          # the optimal policy for the proxy reward
    kl = (pi * np.log(pi / pi_ref)).sum()
    print(f"beta {beta:5.2f}: KL {kl:5.2f}   proxy reward {pi @ proxy:5.2f}   true reward {pi @ true_r:5.2f}")
```

As $\beta$ falls the policy moves further from the reference (KL grows) and the proxy reward rises steadily. The true reward rises
too, at first, then collapses once the policy has moved far enough to find the three responses the reward model overrates. This
rise-and-fall of true quality against KL distance has been measured in real RLHF systems (Gao and colleagues, 2023), and it is why
$\beta$, early stopping and reward-model quality get so much attention.

## Direct preference optimisation

RLHF needs a separate reward model, sampling during training and a delicate RL algorithm. **Direct preference optimisation** (DPO,
Rafailov and colleagues, 2023) removes all three with an algebraic observation. Solve the optimal-policy formula for the reward:
$$
r(x, y) = \beta\log\frac{\pi^*(y \mid x)}{\pi_{\text{ref}}(y \mid x)} + \beta\log Z(x).
$$
Any policy therefore *defines* an implicit reward, $\hat r_\theta(x, y) = \beta\log\big(\pi_\theta(y \mid x)/\pi_{\text{ref}}(y \mid x)\big)$, up to
the term $\beta\log Z(x)$, which cancels in the Bradley-Terry model because it depends only on the prompt. Substituting the implicit
reward into the reward-model loss gives a loss on the policy itself:
$$
\mathcal{L}_{\text{DPO}}(\theta) = -\,\mathbb{E}\left[\log\sigma\left(\beta\log\frac{\pi_\theta(y_w \mid x)}{\pi_{\text{ref}}(y_w \mid x)}
- \beta\log\frac{\pi_\theta(y_l \mid x)}{\pi_{\text{ref}}(y_l \mid x)}\right)\right].
$$
Training needs only log-probabilities of the two given responses under the policy and the frozen reference: no sampling, no reward
model, an ordinary supervised loop. Writing $z$ for the argument of $\sigma$, the gradient is
$$
\nabla_\theta\mathcal{L}_{\text{DPO}} = -\beta\,\mathbb{E}\Big[\sigma(-z)\,\big(\nabla_\theta\log\pi_\theta(y_w \mid x) - \nabla_\theta\log\pi_\theta(y_l \mid x)\big)\Big]:
$$
raise the winner's log-probability and lower the loser's, weighted by $\sigma(-z)$, which is large when the implicit reward still
orders the pair wrongly. The log-probability of a response is the sum of its tokens' log-probabilities, computed by one forward pass.

:::example DPO on a toy policy
**Problem.** For one prompt there are six candidate responses. The reference policy is a softmax over fixed logits; a hidden reward
generates 2,000 Bradley-Terry preference pairs between responses sampled from the reference. Train a tabular policy (one logit per
response) with DPO at $\beta = 0.5$ and compare it with the optimal policy $\pi^*$.

**Plan.** For a softmax policy, $\nabla_\theta\log\pi_\theta(y) = \mathbf{e}_y - \pi_\theta$, so the DPO gradient for a pair is
$-\beta\,\sigma(-z)(\mathbf{e}_{y_w} - \mathbf{e}_{y_l})$. Run gradient descent on the mean loss.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
responses = ["helpful and correct", "helpful but long", "correct but curt", "confident but wrong", "refuses politely", "rude"]
ref_logits = np.array([0.5, 1.0, 0.8, 0.9, 0.2, 0.0])
r_true = np.array([2.0, 1.5, 1.0, -1.0, -0.5, -2.0])
softmax = lambda z: np.exp(z - z.max()) / np.exp(z - z.max()).sum()
pi_ref, beta = softmax(ref_logits), 0.5

pairs = []
for _ in range(2000):                                        # comparisons of responses the reference model gives
    a, b = rng.choice(6, 2, replace=False, p=pi_ref)
    pairs.append((a, b) if rng.random() < 1 / (1 + np.exp(-(r_true[a] - r_true[b]))) else (b, a))
W, L = np.array(pairs).T

theta = ref_logits.copy()                                    # start the policy at the reference
for step in range(1, 1001):
    logp, logr = np.log(softmax(theta)), np.log(pi_ref)
    z = beta * ((logp[W] - logr[W]) - (logp[L] - logr[L]))
    weight = 1 / (1 + np.exp(z))                             # sigma(-z)
    g = np.zeros(6)
    np.add.at(g, W, -beta * weight); np.add.at(g, L, beta * weight)
    theta -= 5.0 * g / len(W)
    if step in (1, 1000):
        print(f"step {step}: DPO loss {np.mean(np.log1p(np.exp(-z))):.3f}")

pi = softmax(theta)
pi_star = pi_ref * np.exp(r_true / beta); pi_star /= pi_star.sum()
for i, name in enumerate(responses):
    print(f"{name:20s} reference {pi_ref[i]:.3f}   DPO {pi[i]:.3f}   optimum {pi_star[i]:.3f}")
print(f"expected true reward: reference {pi_ref @ r_true:.2f}, DPO {pi @ r_true:.2f}, optimum {pi_star @ r_true:.2f}")
```

1. The loss starts at $\ln 2 \approx 0.693$, because the policy equals the reference and every implicit reward difference is zero.
2. DPO moves probability from the bad responses to the good ones, ending close to the optimal policy $\pi^*$, and the expected true
   reward rises from 0.40 to about 1.66, near the optimum's 1.72.

**Check.** The remaining differences come from finite data: the two best responses differ by only 0.5 in reward, so 2,000 noisy
comparisons (most of them between other responses) pin down their ratio imperfectly. With more pairs the DPO policy converges to
$\pi^*$. Notice that DPO never saw a reward value, only comparisons, and never sampled from the policy.
:::

DPO and its many variants are now widely used because they are simple and stable. RLHF with an explicit reward model keeps one
advantage: it can score fresh samples from the current policy (**on-policy** data), whereas DPO learns only from pairs collected
in advance. The two families can also be combined, by generating new pairs from the current policy and labelling them.

## Beyond human labels

Human comparisons are slow, costly and inconsistent, so much current alignment work replaces or augments them.

* **AI feedback.** In **Constitutional AI** (Bai and colleagues, 2022) a model critiques and revises its own responses against a
  written list of principles, and a model, rather than a person, labels preference pairs (**RLAIF**). People write the principles
  instead of labelling every example.
* **Verifiable rewards.** For maths problems with known answers, or code with unit tests, the reward can be computed exactly. RL
  against such rewards, often with very long chains of reasoning before the answer, has produced large gains in reasoning
  benchmarks and is much harder to hack than a learned reward model, though models still find loopholes in imperfect test suites.
* **Rejection sampling.** Generate many responses, keep the best according to a reward model or verifier, and fine-tune on them
  (**best-of-$n$** distillation): a simple and surprisingly strong alternative to RL.

Alignment training also brings characteristic failures. **Sycophancy**: a model tuned on human approval learns to agree with the
user's stated views, because people tend to prefer agreement. **Over-refusal**: a model trained to decline harmful requests also
declines harmless ones that look similar. **Reward hacking**, as above. And **forgetting**: aggressive tuning can reduce
calibration and general capabilities. Each needs its own evaluation (lesson 7), which is why post-training is iterative:
collect data, train, evaluate, find the failures, collect more data.

:::warning Common mistakes
1. **Training on the prompt tokens in SFT.** Without a loss mask the model learns to write user messages too, and the loss is
   dominated by text it is not meant to produce.
2. **Initialising LoRA with both matrices random.** Then $AB \neq 0$ and training starts from a damaged model; $B = 0$ makes the
   adapted model start exactly at the pretrained one.
3. **Forgetting the $\alpha/r$ scaling when changing the rank.** Without it, the effective learning rate of the update changes with
   $r$ and a rank sweep compares different learning rates instead of different ranks.
4. **Optimising a reward model without a KL penalty or early stopping.** The policy finds the reward model's mistakes; watch the KL
   from the reference and evaluate with fresh human or held-out judgements.
5. **Computing DPO log-probabilities over the prompt.** The implicit reward uses $\log\pi(y \mid x)$, the sum over *response* tokens
   only; including the prompt adds the same term to both responses for the policy but a different one if the prompts differ, and
   wastes computation.
6. **Using a reference model that differs from the one that produced the preference data's distribution.** DPO's derivation assumes
   the pairs come from (or near) $\pi_{\text{ref}}$; far off-distribution pairs give unreliable implicit rewards.
7. **Reading reward-model accuracy as "the model is aligned".** Reward models agree with people 65% to 75% of the time, and agreement
   on comparison data says nothing about behaviour on new prompts.
:::

:::quiz Quick check
- q: "A LoRA adapter of rank 8 is applied to a $4096 \\times 4096$ projection. How many trainable parameters does it add?"
  options: ["65,536", "16,777,216", "32,768", "8,192"]
  answer: A
  solution: |
    1. LoRA adds $A$ ($4096 \times 8$) and $B$ ($8 \times 4096$): $r(d_{\text{in}} + d_{\text{out}}) = 8 \times 8192$.
    2. That is $65{,}536$: **A**, 0.4% of the full matrix.
    3. B is the full matrix; C counts only one factor; D is $r \cdot d_{\text{in}}/4$ with no meaning.
- q: "Under the Bradley-Terry model, response A has reward 2 and response B has reward 1. What is the probability that A is preferred?"
  options: ["$\\sigma(1) \\approx 0.73$", "$2/3$", "$\\sigma(2) \\approx 0.88$", "1"]
  answer: A
  solution: |
    1. $P(A \succ B) = \sigma(r_A - r_B) = \sigma(1) = 1/(1 + e^{-1}) \approx 0.731$: **A**.
    2. B uses ratios of rewards, which is a different model. C uses $r_A$ alone; D ignores the noise in the model.
- q: "The optimal policy of KL-regularised reward maximisation is $\\pi^* \\propto \\pi_{\\text{ref}}\\,e^{r/\\beta}$. What happens as $\\beta$ grows very large?"
  options: ["$\\pi^*$ approaches the reference policy", "$\\pi^*$ puts all probability on the highest-reward response", "$\\pi^*$ becomes uniform", "$\\pi^*$ is undefined"]
  answer: A
  solution: |
    1. As $\beta \to \infty$, $r/\beta \to 0$ and $e^{r/\beta} \to 1$ for every response.
    2. So $\pi^* \to \pi_{\text{ref}}$: the KL penalty dominates: **A**.
    3. B is the limit $\beta \to 0$. C would need a uniform reference. D is wrong: the formula is defined for every $\beta > 0$.
- q: "Which statements about DPO are true? Select all that apply."
  type: multi
  options: ["It needs no separately trained reward model", "It needs to sample new responses from the policy during training", "Its loss is ln 2 per pair when the policy equals the reference", "It increases the winner's log-probability relative to the loser's"]
  answer: [A, C, D]
  solution: |
    1. A is true: the policy's log-ratio against the reference acts as an implicit reward.
    2. B is false: DPO trains on fixed, pre-collected pairs, like supervised learning.
    3. C is true: both log-ratios are 0, so $z = 0$ and $-\log\sigma(0) = \ln 2$.
    4. D is true: the gradient raises $\log\pi(y_w)$ and lowers $\log\pi(y_l)$.
:::

## Exercises

:::exercise [easy] Counting LoRA parameters
Write `lora_params(shapes, r)` that returns the number of LoRA parameters added when an adapter of rank `r` is attached to each
matrix in `shapes` (a list of `(d_in, d_out)` pairs), and `lora_fraction(shapes, r)` returning that number divided by the total
number of weights in those matrices.

```python starter
def lora_params(shapes, r):
    pass

def lora_fraction(shapes, r):
    pass
```

```python tests
assert lora_params([(4096, 4096)], 8) == 65536
assert lora_params([(4096, 4096)] * 4, 16) == 4 * 16 * 8192, "q, k, v and o projections"
assert lora_params([(4096, 11008), (11008, 4096)], 8) == 2 * 8 * 15104
assert abs(lora_fraction([(4096, 4096)], 8) - 65536 / 4096 ** 2) < 1e-15
```

:::solution
```python
def lora_params(shapes, r):
    return sum(r * (d_in + d_out) for d_in, d_out in shapes)

def lora_fraction(shapes, r):
    return lora_params(shapes, r) / sum(d_in * d_out for d_in, d_out in shapes)
```
Each adapter has an $d_{\text{in}} \times r$ and an $r \times d_{\text{out}}$ factor. The fraction is $r(d_{\text{in}} + d_{\text{out}})/(d_{\text{in}}d_{\text{out}})$,
about $2r/d$ for square matrices: tiny for any realistic rank.
:::
:::

:::exercise [easy] Assistant-only loss
Write `assistant_loss(token_losses, roles)` where `roles[i]` is the role (`"system"`, `"user"` or `"assistant"`) of token `i`. Return
the mean loss over assistant tokens only, or `0.0` if there are none.

```python starter
import numpy as np

def assistant_loss(token_losses, roles):
    pass
```

```python tests
import numpy as np
l = np.array([5.0, 5.0, 1.0, 2.0, 3.0])
assert assistant_loss(l, ["user", "user", "assistant", "assistant", "assistant"]) == 2.0
assert assistant_loss(l, ["system", "assistant", "user", "assistant", "user"]) == 3.5
assert assistant_loss(l, ["user"] * 5) == 0.0
```

:::solution
```python
import numpy as np

def assistant_loss(token_losses, roles):
    mask = np.array([r == "assistant" for r in roles], dtype=float)
    if mask.sum() == 0:
        return 0.0
    return float((np.asarray(token_losses) * mask).sum() / mask.sum())
```
Dividing by the number of *trained* tokens, not all tokens, keeps the loss on the same scale whatever the prompt length. Libraries do
the same thing by setting the target of masked positions to a special "ignore" index.
:::
:::

:::exercise [medium] A LoRA layer
Write `lora_forward(X, W0, A, B, alpha)` returning $XW_0 + \frac{\alpha}{r}XAB$ without forming $AB$ (compute $(XA)B$), and
`merge(W0, A, B, alpha)` returning the merged weight. `r` is the number of columns of `A`.

```python starter
import numpy as np

def lora_forward(X, W0, A, B, alpha):
    pass

def merge(W0, A, B, alpha):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
X, W0 = rng.normal(size=(5, 12)), rng.normal(size=(12, 7))
A, B = rng.normal(size=(12, 3)), rng.normal(size=(3, 7))
y = lora_forward(X, W0, A, B, alpha=6)
assert np.allclose(y, X @ W0 + 2.0 * X @ A @ B), "alpha / r = 6 / 3 = 2"
assert np.allclose(X @ merge(W0, A, B, 6), y), "merging changes nothing"
assert np.allclose(lora_forward(X, W0, A, np.zeros((3, 7)), 6), X @ W0), "B = 0 starts at the pretrained model"
```

:::hint
`r = A.shape[1]`. In the forward pass, `(X @ A) @ B` costs $O(nr(d_{\text{in}} + d_{\text{out}}))$, far less than forming the full
$d_{\text{in}} \times d_{\text{out}}$ product.
:::

:::solution
```python
import numpy as np

def lora_forward(X, W0, A, B, alpha):
    r = A.shape[1]
    return X @ W0 + (alpha / r) * ((X @ A) @ B)

def merge(W0, A, B, alpha):
    return W0 + (alpha / A.shape[1]) * (A @ B)
```
During training the adapter path is kept separate, so gradients flow only to $A$ and $B$ and the frozen $W_0$ needs no optimiser
state. After training, merging gives an ordinary weight matrix and the adapter costs nothing at inference.
:::
:::

:::exercise [medium] The Bradley-Terry loss
Write `bt_loss_grad(w, F_win, F_lose)` for a linear reward $r(y) = \mathbf{w}^\top\mathbf{f}(y)$: rows of `F_win` and `F_lose` are the
features of the preferred and rejected responses. Return the mean negative log-likelihood and its gradient with respect to `w`.
Compute the loss stably (as $\log(1 + e^{-z})$ via `np.logaddexp(0, -z)`).

```python starter
import numpy as np

def bt_loss_grad(w, F_win, F_lose):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
Fw, Fl, w = rng.normal(size=(50, 3)), rng.normal(size=(50, 3)), rng.normal(size=3)
loss, g = bt_loss_grad(w, Fw, Fl)
z = (Fw - Fl) @ w
assert np.isclose(loss, np.mean(np.log(1 + np.exp(-z))))
num = np.array([(bt_loss_grad(w + e, Fw, Fl)[0] - bt_loss_grad(w - e, Fw, Fl)[0]) / 2e-6 for e in np.eye(3) * 1e-6])
assert np.allclose(g, num, atol=1e-6)
assert np.isclose(bt_loss_grad(np.zeros(3), Fw, Fl)[0], np.log(2)), "zero reward model: ln 2"
big, _ = bt_loss_grad(np.array([1000.0, 0, 0]), np.array([[0.0, 0, 0]]), np.array([[1.0, 0, 0]]))
assert np.isclose(big, 1000.0), "stable for confident wrong predictions"
```

:::hint
With $\Delta = F_{\text{win}} - F_{\text{lose}}$ and $z = \Delta\mathbf{w}$, the loss is $\operatorname{mean}\log(1 + e^{-z})$ and its gradient
is $-\operatorname{mean}\big(\sigma(-z)\,\Delta\big)$.
:::

:::solution
```python
import numpy as np

def bt_loss_grad(w, F_win, F_lose):
    D = F_win - F_lose
    z = D @ w
    loss = np.logaddexp(0, -z).mean()
    sig_neg = np.exp(-np.logaddexp(0, z))            # sigma(-z), computed stably
    grad = -(sig_neg[:, None] * D).mean(axis=0)
    return float(loss), grad
```
$-\log\sigma(z) = \log(1 + e^{-z})$ and its derivative is $-\sigma(-z)$. The gradient pushes $\mathbf{w}$ along the feature differences of
pairs the model currently gets wrong or is unsure about; pairs already ordered confidently contribute little. A neural reward model
uses exactly this loss on its scalar outputs.
:::
:::

:::exercise [hard] The KL-regularised optimum
Write `optimal_policy(pi_ref, r, beta)` returning $\pi^* \propto \pi_{\text{ref}}e^{r/\beta}$ (computed stably), and
`objective(pi, pi_ref, r, beta)` returning $\sum\pi r - \beta\,\mathrm{KL}(\pi\,\|\,\pi_{\text{ref}})$, with terms where $\pi = 0$
contributing zero to the KL.

```python starter
import numpy as np

def optimal_policy(pi_ref, r, beta):
    pass

def objective(pi, pi_ref, r, beta):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
pi_ref = rng.dirichlet(np.ones(6)); r = rng.normal(size=6)
for beta in [0.1, 1.0, 10.0]:
    ps = optimal_policy(pi_ref, r, beta)
    assert np.isclose(ps.sum(), 1)
    best = objective(ps, pi_ref, r, beta)
    for _ in range(200):
        other = rng.dirichlet(np.ones(6))
        assert objective(other, pi_ref, r, beta) <= best + 1e-12, "no policy beats the optimum"
    Z = (pi_ref * np.exp(r / beta)).sum()
    assert np.isclose(best, beta * np.log(Z)), "the optimal value is beta log Z"
assert np.allclose(optimal_policy(pi_ref, r, 1e6), pi_ref, atol=1e-5)
assert optimal_policy(pi_ref, r, 1e-3).argmax() == r.argmax()
assert np.all(np.isfinite(optimal_policy(pi_ref, r * 1000, 0.01))), "must not overflow"
```

:::hint
Work in logs: `logits = np.log(pi_ref) + r / beta`, subtract the maximum, exponentiate and normalise. For the KL, use only entries
where `pi > 0`.
:::

:::solution
```python
import numpy as np

def optimal_policy(pi_ref, r, beta):
    z = np.log(pi_ref) + r / beta
    e = np.exp(z - z.max())
    return e / e.sum()

def objective(pi, pi_ref, r, beta):
    nz = pi > 0
    kl = np.sum(pi[nz] * np.log(pi[nz] / pi_ref[nz]))
    return float(pi @ r - beta * kl)
```
The tests check the derivation of the lesson: $J(\pi) = \beta\log Z - \beta\,\mathrm{KL}(\pi\,\|\,\pi^*)$, so no policy can exceed $\beta\log Z$
and $\pi^*$ attains it. Computing in log space avoids overflow when $r/\beta$ is large, which is exactly the regime of weak
regularisation where reward hacking happens.
:::
:::

:::exercise [hard] The DPO loss and its gradient
Write `dpo_loss_grad(logp_w, logp_l, ref_w, ref_l, beta)` for a batch of pairs: the inputs are arrays of sequence log-probabilities of
the winners and losers under the policy and the reference. Return the mean DPO loss and its gradients with respect to `logp_w` and
`logp_l` (arrays of the same shape).

```python starter
import numpy as np

def dpo_loss_grad(logp_w, logp_l, ref_w, ref_l, beta):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
lw, ll, rw, rl = (rng.normal(-20, 3, size=8) for _ in range(4))
loss, gw, gl = dpo_loss_grad(lw, ll, rw, rl, 0.1)
z = 0.1 * ((lw - rw) - (ll - rl))
assert np.isclose(loss, np.mean(np.log1p(np.exp(-z))))
e = 1e-6
for i in range(8):
    d = np.zeros(8); d[i] = e
    assert np.isclose(gw[i], (dpo_loss_grad(lw + d, ll, rw, rl, 0.1)[0] - dpo_loss_grad(lw - d, ll, rw, rl, 0.1)[0]) / (2 * e), atol=1e-7)
    assert np.isclose(gl[i], (dpo_loss_grad(lw, ll + d, rw, rl, 0.1)[0] - dpo_loss_grad(lw, ll - d, rw, rl, 0.1)[0]) / (2 * e), atol=1e-7)
assert np.all(gw < 0) and np.all(gl > 0), "descent raises winners and lowers losers"
assert np.allclose(gw, -gl)
l0, _, _ = dpo_loss_grad(rw, rl, rw, rl, 0.5)
assert np.isclose(l0, np.log(2)), "policy equal to the reference gives ln 2"
```

:::hint
$z = \beta\big((\ell_w - r_w) - (\ell_l - r_l)\big)$, loss $= \operatorname{mean}\log(1 + e^{-z})$. Then
$\partial\,\text{loss}/\partial\ell_w = -\beta\,\sigma(-z)/n$ and $\partial\,\text{loss}/\partial\ell_l = +\beta\,\sigma(-z)/n$.
:::

:::solution
```python
import numpy as np

def dpo_loss_grad(logp_w, logp_l, ref_w, ref_l, beta):
    n = len(logp_w)
    z = beta * ((logp_w - ref_w) - (logp_l - ref_l))
    loss = np.logaddexp(0, -z).mean()
    s = np.exp(-np.logaddexp(0, z))                 # sigma(-z)
    return float(loss), -beta * s / n, beta * s / n
```
In a real model, these per-sequence gradients are then backpropagated through the token log-probabilities that make up
$\log\pi_\theta(y \mid x)$. The weight $\sigma(-z)$ is what makes DPO more than "raise winners, lower losers": once the implicit reward
orders a pair confidently, that pair stops pushing, which prevents the log-probabilities from being driven to extremes, at least in
principle. In practice DPO can still lower the absolute probability of *both* responses, a known quirk worth monitoring.
:::
:::

:::summary
- **SFT** continues next-token training on demonstrations, serialised with a **chat template** and with the loss **masked** to
  assistant tokens; small, high-quality data sets go a long way.
- **LoRA** freezes $W_0$ and learns $W_0 + \frac{\alpha}{r}AB$ with $B = 0$ at the start; gradients are $\frac{\alpha}{r}GB^\top$ and
  $\frac{\alpha}{r}A^\top G$; updates merge for free, and low rank regularises.
- **Reward models** fit pairwise preferences with the **Bradley-Terry** likelihood $\sigma(r_w - r_l)$, i.e. logistic regression on
  reward differences.
- **RLHF** maximises reward minus $\beta\,\mathrm{KL}(\pi\,\|\,\pi_{\text{ref}})$; the optimum is $\pi^* \propto \pi_{\text{ref}}e^{r/\beta}$. Too
  little regularisation leads to **reward hacking**: proxy reward up, true quality down.
- **DPO** substitutes the implicit reward $\beta\log(\pi/\pi_{\text{ref}})$ into Bradley-Terry, giving a simple supervised loss on
  preference pairs with no reward model or sampling.
- AI feedback, verifiable rewards and best-of-$n$ distillation reduce reliance on human labels; watch for sycophancy, over-refusal
  and forgetting.
:::
