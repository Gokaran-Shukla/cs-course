---
title: "Sequence models"
minutes: 100
objectives:
  - "Explain why sequences need models that share parameters over time and carry a state"
  - "Write the forward pass of a recurrent neural network and derive backpropagation through time"
  - "Explain vanishing and exploding gradients in recurrent networks and use gradient clipping"
  - "Describe how LSTM and GRU gates create paths along which gradients survive"
  - "Train a character-level language model in NumPy and generate text from it"
---

"The film was not bad at all" and "The film was bad, not at all good" use almost the same words and mean opposite things.
Text, speech, music, prices and DNA are **sequences**: their meaning is in the order, they come in every length, and something
early (a "not", a key signature, an opening bracket) can decide what something much later means. An MLP takes a fixed-size
input and has no notion of order; a convolution sees only a local window. This lesson builds the classic answer, the
**recurrent neural network**, which reads a sequence one element at a time while carrying a memory forward. You will derive
how it learns (backpropagation through time), see why plain recurrent networks forget, learn how the LSTM and GRU repair
that, and train a small language model that writes text, all in NumPy.

## A network with a memory

A sequence is $\mathbf{x}_1, \mathbf{x}_2, \dots, \mathbf{x}_T$, each $\mathbf{x}_t$ a vector (for text, the **one-hot** vector of
a character or word, or a learned **embedding**). A **recurrent neural network** (**RNN**, in its simplest "Elman" form) keeps a
**hidden state** $\mathbf{h}_t$ that summarises everything read so far, and updates it with the *same* weights at every step:

$$
\mathbf{h}_t = \tanh(\mathbf{x}_t W_{xh} + \mathbf{h}_{t-1}W_{hh} + \mathbf{b}_h),\qquad \mathbf{z}_t = \mathbf{h}_tW_{hy} + \mathbf{b}_y,\qquad \mathbf{h}_0 = \mathbf{0}.
$$

(As before, vectors are rows and a batch stacks them.) The outputs $\mathbf{z}_t$ are logits, for example for the next character.
Sharing weights across time does for sequences what weight sharing across space did for images: the parameter count does
not depend on the length, and a pattern learned at one position applies at every position.

**Unrolling** the loop over time turns the RNN into a deep feed-forward network with one layer per time step, all layers
sharing their weights:

```text
        z1          z2          z3                 zT
        ^           ^           ^                  ^
 h0 --> [h1] -----> [h2] -----> [h3] --> ... ---> [hT]      every arrow h -> h uses W_hh,
        ^           ^           ^                  ^        every arrow x -> h uses W_xh
        x1          x2          x3                 xT
```

The same cell supports several shapes of task. **Many-to-one**: read a review, classify its sentiment from $\mathbf{h}_T$.
**Many-to-many, aligned**: tag every word, or predict the next character at every step (a **language model**). **Sequence to
sequence**: an **encoder** RNN reads a sentence into its final state, and a **decoder** RNN generates the translation from it.

## Backpropagation through time

Training the unrolled network is ordinary backpropagation, called **backpropagation through time** (**BPTT**). Let
$\mathbf{a}_t$ be the pre-activation, so $\mathbf{h}_t = \tanh(\mathbf{a}_t)$. The loss is a sum over time steps, and $\mathbf{h}_t$
affects the loss in two ways: through its own output $\mathbf{z}_t$, and through the next state $\mathbf{h}_{t+1}$. Collecting
both paths, from $t = T$ down to $1$, with $\bar{\mathbf{a}}_{T+1} = \mathbf{0}$:

$$
\bar{\mathbf{h}}_t = \bar{\mathbf{z}}_tW_{hy}^\top + \bar{\mathbf{a}}_{t+1}W_{hh}^\top,\qquad
\bar{\mathbf{a}}_t = \bar{\mathbf{h}}_t \odot (1 - \mathbf{h}_t^2).
$$

Because the weights are shared, their gradients **sum over time** (each use of a weight contributes, lesson 2's rule):

$$
\bar W_{hh} = \sum_t \mathbf{h}_{t-1}^\top\bar{\mathbf{a}}_t,\qquad \bar W_{xh} = \sum_t \mathbf{x}_t^\top\bar{\mathbf{a}}_t,\qquad
\bar{\mathbf{b}}_h = \sum_t\bar{\mathbf{a}}_t,\qquad \bar W_{hy} = \sum_t \mathbf{h}_t^\top\bar{\mathbf{z}}_t .
$$

For long sequences (a book is millions of characters) the full unroll is too long to store. **Truncated BPTT** cuts the sequence
into chunks of, say, 25 to 200 steps, backpropagates only within each chunk, and carries the hidden state's *value* (but not its
gradient) from one chunk to the next. With one-hot inputs, $\mathbf{x}_tW_{xh}$ is just a row lookup, `Wxh[index]`, and its
gradient adds $\bar{\mathbf{a}}_t$ to that row; this is exactly what an **embedding layer** is.

:::example BPTT, checked
**Problem.** Implement the forward and backward passes of a character RNN with a softmax cross-entropy loss at every step, for
a batch of index sequences, and gradient-check every parameter.

**Plan.** Forward: loop over time, storing every $\mathbf{h}_t$ and every softmax. Backward: loop over time in reverse, carrying
$\bar{\mathbf{a}}_{t+1}W_{hh}^\top$ as `dh_next`. Use `np.add.at` for the embedding gradient, because a batch may look up the same
row twice (a plain `+=` with repeated indices would count it once).

**Solution.**

```python run
import numpy as np

def rnn_loss_and_grads(p, inp, tgt):
    B, T = inp.shape; H = p["Whh"].shape[0]
    hs, Ps, loss = [np.zeros((B, H))], [], 0.0
    for t in range(T):
        hs.append(np.tanh(p["Wxh"][inp[:, t]] + hs[-1] @ p["Whh"] + p["bh"]))
        z = hs[-1] @ p["Why"] + p["by"]; z = z - z.max(1, keepdims=True)
        P = np.exp(z); P /= P.sum(1, keepdims=True); Ps.append(P)
        loss -= np.log(P[np.arange(B), tgt[:, t]]).sum()
    N = B * T
    g = {k: np.zeros_like(v) for k, v in p.items()}
    dh_next = np.zeros((B, H))
    for t in reversed(range(T)):
        dz = Ps[t].copy(); dz[np.arange(B), tgt[:, t]] -= 1; dz /= N
        g["Why"] += hs[t + 1].T @ dz; g["by"] += dz.sum(0)
        da = (dz @ p["Why"].T + dh_next) * (1 - hs[t + 1] ** 2)
        np.add.at(g["Wxh"], inp[:, t], da)              # embedding rows, repeated indices add up
        g["Whh"] += hs[t].T @ da; g["bh"] += da.sum(0)
        dh_next = da @ p["Whh"].T
    return loss / N, g

rng = np.random.default_rng(0)
V, H = 5, 6
p = {"Wxh": rng.normal(0, 0.5, (V, H)), "Whh": rng.normal(0, 0.5, (H, H)), "bh": rng.normal(0, 0.1, H),
     "Why": rng.normal(0, 0.5, (H, V)), "by": np.zeros(V)}
inp, tgt = rng.integers(0, V, (3, 7)), rng.integers(0, V, (3, 7))
loss, g = rnn_loss_and_grads(p, inp, tgt)
print("loss:", round(loss, 4), "  log V =", round(np.log(V), 4))
for k, A in p.items():
    worst = 0.0
    for idx in np.ndindex(A.shape):
        old = A[idx]
        A[idx] = old + 1e-5; up = rnn_loss_and_grads(p, inp, tgt)[0]
        A[idx] = old - 1e-5; dn = rnn_loss_and_grads(p, inp, tgt)[0]
        A[idx] = old
        num = (up - dn) / 2e-5
        worst = max(worst, abs(num - g[k][idx]) / max(abs(num), abs(g[k][idx]), 1e-12))
    print(f"{k:4s} max relative error {worst:.1e}")
```

1. The forward loop stores `hs[t + 1]` $= \mathbf{h}_{t+1}$ (index 0 holds $\mathbf{h}_0$), because the backward pass needs both
   $\mathbf{h}_t$ and $\mathbf{h}_{t-1}$.
2. `dh_next` is the gradient arriving at $\mathbf{h}_t$ from the future; adding it to the output's contribution is the
   "two paths" sum.

**Check.** Every relative error is around $10^{-8}$ or smaller. The loss, $1.95$, is above $\log 5 \approx 1.61$ because these
test weights were drawn deliberately large; with small initial weights it would start close to $\log V$.
:::

## Vanishing and exploding gradients

How much does the state at time $t$ influence the state $k$ steps later? By the chain rule (with row vectors),

$$
\frac{\partial\mathbf{h}_{t+k}}{\partial\mathbf{h}_t} = \prod_{s=t+1}^{t+k} W_{hh}\,\operatorname{diag}\big(1 - \mathbf{h}_s^2\big),
$$

a product of $k$ matrices. Products of many matrices behave like powers: if the **spectral radius** (largest absolute
eigenvalue) of $W_{hh}$ is below 1, the product shrinks geometrically; above 1, it can grow geometrically; and the tanh factors,
all at most 1, only shrink it further. The gradient that tells step $t$ how to help the loss at step $t + k$ is multiplied by
exactly this product.

```python run
import numpy as np

rng = np.random.default_rng(0)
H = 32
A = rng.normal(size=(H, H)); A /= np.max(np.abs(np.linalg.eigvals(A)))    # spectral radius exactly 1
xs = rng.normal(size=(51, H))
print("spectral radius | size of d h_k / d h_0 for k = 1, 10, 25, 50")
for rho in [0.5, 0.9, 1.0, 1.5, 3.0]:
    W, h, J, row = rho * A, np.zeros(H), np.eye(H), []
    for k in range(1, 51):
        h = np.tanh(0.5 * xs[k] + h @ W)
        J = J @ (W * (1 - h ** 2))                    # multiply by W diag(1 - h^2)
        if k in (1, 10, 25, 50):
            row.append(f"{np.linalg.norm(J, 2):8.1e}")
    print(f"      {rho:3.1f}       |", "  ".join(row))
```

For small recurrent weights the influence of step 0 on step 50 is $10^{-20}$: the network cannot learn that something 50 steps
back mattered, because no gradient says so. This is the **vanishing gradient problem**, analysed by Hochreiter (1991) and
Bengio, Simard and Frasconi (1994). For large weights the gradient **explodes**, and one update can throw the weights into a
useless region. In practice a plain RNN learns dependencies over roughly 10 to 20 steps and struggles beyond.

Exploding gradients have a cheap fix, **gradient clipping** by global norm (Pascanu, Mikolov and Bengio, 2013): if the norm of
all gradients together exceeds a threshold $c$, rescale them to norm $c$. The direction is kept and only the step is shortened.
Vanishing gradients need a change of architecture.

## Gated cells: LSTM and GRU

The **long short-term memory** (**LSTM**, Hochreiter and Schmidhuber, 1997; the forget gate was added by Gers and colleagues in
2000) adds a second state, the **cell** $\mathbf{c}_t$, that is updated by *addition* rather than by repeated multiplication
through a squashing function. Small sigmoid networks called **gates**, with values in $(0, 1)$, decide what to forget, what to
write and what to reveal:

$$
\begin{aligned}
\mathbf{i}_t &= \sigma(\mathbf{x}_tW_{xi} + \mathbf{h}_{t-1}W_{hi} + \mathbf{b}_i) &&\text{input gate}\\
\mathbf{f}_t &= \sigma(\mathbf{x}_tW_{xf} + \mathbf{h}_{t-1}W_{hf} + \mathbf{b}_f) &&\text{forget gate}\\
\mathbf{o}_t &= \sigma(\mathbf{x}_tW_{xo} + \mathbf{h}_{t-1}W_{ho} + \mathbf{b}_o) &&\text{output gate}\\
\mathbf{g}_t &= \tanh(\mathbf{x}_tW_{xg} + \mathbf{h}_{t-1}W_{hg} + \mathbf{b}_g) &&\text{candidate}\\
\mathbf{c}_t &= \mathbf{f}_t\odot\mathbf{c}_{t-1} + \mathbf{i}_t\odot\mathbf{g}_t, \qquad \mathbf{h}_t = \mathbf{o}_t\odot\tanh(\mathbf{c}_t).
\end{aligned}
$$

The key is the cell update. Along the cell path, $\partial\mathbf{c}_t/\partial\mathbf{c}_{t-1} = \operatorname{diag}(\mathbf{f}_t)$, with no
weight matrix and no tanh derivative. When the network sets a forget gate near 1, information and gradient pass through
that unit essentially unchanged for hundreds of steps; when the gate is near 0, the cell is wiped. The network *learns* when to
remember. A standard trick is to initialise the forget-gate bias to 1 or 2, so that remembering is the default at the start of
training. The four gates are computed together as one matrix product with $4H$ output columns, so an LSTM has four times the
parameters of a plain RNN of the same width.

The **gated recurrent unit** (**GRU**, Cho and colleagues, 2014) is a simpler variant with no separate cell and two gates:

$$
\mathbf{u}_t = \sigma(\mathbf{x}_tW_{xu} + \mathbf{h}_{t-1}W_{hu} + \mathbf{b}_u),\quad
\mathbf{r}_t = \sigma(\mathbf{x}_tW_{xr} + \mathbf{h}_{t-1}W_{hr} + \mathbf{b}_r),
$$
$$
\tilde{\mathbf{h}}_t = \tanh\big(\mathbf{x}_tW_{xn} + (\mathbf{r}_t\odot\mathbf{h}_{t-1})W_{hn} + \mathbf{b}_n\big),\qquad
\mathbf{h}_t = (1 - \mathbf{u}_t)\odot\mathbf{h}_{t-1} + \mathbf{u}_t\odot\tilde{\mathbf{h}}_t .
$$

The **update gate** $\mathbf{u}_t$ interpolates between keeping the old state and writing a new one, which again gives an
additive path; the **reset gate** $\mathbf{r}_t$ lets the candidate ignore the old state. (Libraries differ on whether $\mathbf{u}$
or $1 - \mathbf{u}$ multiplies the old state; PyTorch writes $\mathbf{h}_t = (1 - \mathbf{u}_t)\odot\tilde{\mathbf{h}}_t + \mathbf{u}_t\odot\mathbf{h}_{t-1}$.
It is the same model with the gate relabelled.) GRUs have three times the parameters of a plain RNN and perform about as well
as LSTMs on most tasks.

| Cell | State | Parameters for input size $D$, hidden size $H$ |
|---|---|---|
| plain RNN | $\mathbf{h}$ | $DH + H^2 + H$ |
| GRU | $\mathbf{h}$ | $3(DH + H^2 + H)$ |
| LSTM | $\mathbf{h}$, $\mathbf{c}$ | $4(DH + H^2 + H)$ |

## A character-level language model

A **language model** assigns probabilities to sequences by predicting each element from the ones before it:
$P(x_1, \dots, x_T) = \prod_t P(x_t \mid x_1, \dots, x_{t-1})$. Trained with cross-entropy on next-character prediction, it can
then **generate** text by **sampling**: feed a seed, sample a character from the predicted distribution, feed it back in, repeat.
Dividing the logits by a **temperature** $\tau$ before the softmax controls the randomness: $\tau < 1$ sharpens the distribution
(safer, more repetitive), $\tau > 1$ flattens it (more surprising, more errors).

:::example Teaching an RNN a tiny language
**Problem.** Train a 64-unit RNN on a 204-character text built from a vocabulary of 18 characters, then generate text.

**Plan.** Each training step samples 16 random windows of 20 characters (inputs) and the same windows shifted by one (targets),
computes the loss and gradients with the BPTT code above, clips the global gradient norm at 5, and takes an Adam step.

**Solution.**

```python run
import numpy as np

text = ("the cat sat on the mat. the dog sat on the log. the cat saw the dog. "
        "the dog saw the cat. a bird sat on the dog. the cat ran to the mat. "
        "the dog ran to the log. a bird saw the cat and the cat saw a bird. ")
chars = sorted(set(text)); V = len(chars); ix = {c: i for i, c in enumerate(chars)}
data = np.array([ix[c] for c in text])

def rnn_loss_and_grads(p, inp, tgt):
    B, T = inp.shape; H = p["Whh"].shape[0]
    hs, Ps, loss = [np.zeros((B, H))], [], 0.0
    for t in range(T):
        hs.append(np.tanh(p["Wxh"][inp[:, t]] + hs[-1] @ p["Whh"] + p["bh"]))
        z = hs[-1] @ p["Why"] + p["by"]; z = z - z.max(1, keepdims=True)
        P = np.exp(z); P /= P.sum(1, keepdims=True); Ps.append(P)
        loss -= np.log(P[np.arange(B), tgt[:, t]]).sum()
    N = B * T
    g = {k: np.zeros_like(v) for k, v in p.items()}
    dh_next = np.zeros((B, H))
    for t in reversed(range(T)):
        dz = Ps[t].copy(); dz[np.arange(B), tgt[:, t]] -= 1; dz /= N
        g["Why"] += hs[t + 1].T @ dz; g["by"] += dz.sum(0)
        da = (dz @ p["Why"].T + dh_next) * (1 - hs[t + 1] ** 2)
        np.add.at(g["Wxh"], inp[:, t], da)
        g["Whh"] += hs[t].T @ da; g["bh"] += da.sum(0)
        dh_next = da @ p["Whh"].T
    return loss / N, g

def sample(p, seed, n, rng, temperature=1.0):
    h, out = np.zeros(p["Whh"].shape[0]), seed
    for c in seed:
        h = np.tanh(p["Wxh"][ix[c]] + h @ p["Whh"] + p["bh"])
    for _ in range(n):
        z = (h @ p["Why"] + p["by"]) / temperature
        P = np.exp(z - z.max()); P /= P.sum()
        c = rng.choice(V, p=P); out += chars[c]
        h = np.tanh(p["Wxh"][c] + h @ p["Whh"] + p["bh"])
    return out

rng = np.random.default_rng(0)
H, T, B = 64, 20, 16
p = {"Wxh": rng.normal(0, 0.1, (V, H)), "Whh": rng.normal(0, 1 / np.sqrt(H), (H, H)), "bh": np.zeros(H),
     "Why": rng.normal(0, 1 / np.sqrt(H), (H, V)), "by": np.zeros(V)}
m = {k: np.zeros_like(a) for k, a in p.items()}; v = {k: np.zeros_like(a) for k, a in p.items()}
print("before training:", repr(sample(p, "the ", 40, np.random.default_rng(1))))
for step in range(1, 601):
    starts = rng.integers(0, len(data) - T - 1, B)
    inp = np.stack([data[s:s + T] for s in starts]); tgt = np.stack([data[s + 1:s + T + 1] for s in starts])
    loss, g = rnn_loss_and_grads(p, inp, tgt)
    norm = np.sqrt(sum(np.sum(a ** 2) for a in g.values()))
    if norm > 5.0:                                           # clip by global norm
        g = {k: a * 5.0 / norm for k, a in g.items()}
    for k in p:                                              # Adam
        m[k] = 0.9 * m[k] + 0.1 * g[k]; v[k] = 0.999 * v[k] + 0.001 * g[k] ** 2
        p[k] -= 0.01 * (m[k] / (1 - 0.9 ** step)) / (np.sqrt(v[k] / (1 - 0.999 ** step)) + 1e-8)
    if step % 150 == 0:
        print(f"step {step}: loss {loss:.3f} nats per character")
print("temperature 1.0:", sample(p, "the ", 120, np.random.default_rng(1)))
print("temperature 0.5:", sample(p, "a bird ", 120, np.random.default_rng(2), temperature=0.5))
```

1. Before training the samples are random characters; the loss starts near $\log 18 \approx 2.89$ nats.
2. After 600 steps (about a second) the loss is around $0.16$ to $0.17$ nats per character and the samples are sentences of
   the little language, recombined in new orders.

**Check.** A loss of $0.17$ nats means the model gives the correct next character a probability of about $e^{-0.17} \approx 0.84$
(a geometric average). The remaining uncertainty is genuine: after "the " the next word really could be "cat", "dog", "mat" or "log". One flaw is visible: after "a bird." the model writes "saw" with no space.
That sentence ends the corpus, and the random windows never reach its final space (the last possible target is the full
stop), so the model never saw what follows "a bird." there. That is a bug in the data pipeline, not in the model, and a typical one. The
model has essentially memorised a tiny corpus; trained on a few megabytes of real text, the same code learns spelling,
punctuation and the rhythm of sentences, which Andrej Karpathy's 2015 essay "The Unreasonable Effectiveness of Recurrent
Neural Networks" made famous.
:::

## Beyond the plain RNN

A few variations complete the picture.

* **Stacked RNNs** feed the hidden states of one recurrent layer as the inputs of the next, two to four layers deep.
* **Bidirectional RNNs** run one RNN forwards and another backwards and concatenate their states, so each position sees its
  whole context. They suit tagging and classification, not generation (which cannot look at the future).
* **Encoder-decoder** (sequence-to-sequence) models (Sutskever, Vinyals and Le, 2014) translate by compressing the whole source
  sentence into the encoder's final state, then decoding from it. That single fixed-size vector is a **bottleneck**: quality fell
  sharply for long sentences, however large the state.
* **Causal 1D convolutions**, where each output sees only current and past inputs, process all time steps in parallel;
  **dilated** stacks (as in WaveNet, 2016) reach thousands of steps back.

The RNN's deepest limitation is that it is *sequential*: step $t$ cannot be computed before step $t - 1$, so training cannot be
parallelised along the sequence, and information from far back must survive many squeezes through the state. The fix for the
encoder-decoder bottleneck, letting the decoder look back at *all* the encoder states and choose which to use, is called
**attention**. It is the subject of the next lesson, and it ended up replacing recurrence altogether.

:::warning Common mistakes
1. **Using a fresh weight matrix per time step.** The whole point is sharing: one $W_{hh}$ used at every step, with gradients
   summed over time.
2. **Forgetting the gradient from the future.** $\bar{\mathbf{h}}_t$ has two terms, from the output at $t$ and from
   $\mathbf{h}_{t+1}$. Dropping `dh_next` turns BPTT into training $T$ separate one-step models.
3. **Adding embedding gradients with `+=` on repeated indices.** `G[idx] += D` with repeated entries in `idx` adds only once;
   use `np.add.at(G, idx, D)` (PyTorch handles this for you).
4. **No gradient clipping.** RNN training is prone to rare huge gradients; one of them can wreck a run. Clip by global norm.
5. **Carrying the hidden state across chunks with its gradient.** In truncated BPTT keep the value of $\mathbf{h}$ but cut the
   graph (in PyTorch, `h = h.detach()`); otherwise the backward pass reaches back through the whole history and memory grows
   without bound.
6. **Expecting a plain RNN to remember 100 steps back.** Use an LSTM or GRU (or attention) for long dependencies.
:::

:::quiz Quick check
- q: "An RNN reads sequences of length 50. Compared with length 10, how many parameters does it have?"
  options: ["The same number", "Five times as many", "25 times as many", "It depends on the batch size"]
  answer: A
  solution: |
    1. The same $W_{xh}$, $W_{hh}$, $W_{hy}$ and biases are used at every time step.
    2. So the parameter count does not depend on the sequence length: **A**.
    3. B and C would hold for a model with separate weights per position, which is exactly what weight sharing avoids. D is wrong: batch size never changes the parameter count.
- q: "In BPTT for $\\mathbf{h}_t = \\tanh(\\mathbf{a}_t)$, what is $\\bar{\\mathbf{h}}_t$?"
  options: ["$\\bar{\\mathbf{z}}_tW_{hy}^\\top + \\bar{\\mathbf{a}}_{t+1}W_{hh}^\\top$", "$\\bar{\\mathbf{z}}_tW_{hy}^\\top$ only", "$\\bar{\\mathbf{a}}_{t+1}W_{hh}^\\top$ only", "$\\bar{\\mathbf{a}}_{t-1}W_{hh}^\\top$"]
  answer: A
  solution: |
    1. $\mathbf{h}_t$ is used twice: to compute the output $\mathbf{z}_t$ and to compute the next pre-activation $\mathbf{a}_{t+1}$.
    2. By the multivariable chain rule the two contributions add: **A**.
    3. B ignores the future, C ignores the current output, and D points the wrong way in time ($\mathbf{h}_t$ does not affect $\mathbf{a}_{t-1}$).
- q: "Which statements about vanishing and exploding gradients in RNNs are true? Select all that apply."
  type: multi
  options: ["The gradient between distant steps is a product of one Jacobian per step", "Gradient clipping fixes exploding gradients but not vanishing ones", "The LSTM's cell path has derivative $\\operatorname{diag}(\\mathbf{f}_t)$ per step, with no weight matrix", "Using ReLU instead of tanh removes the problem entirely"]
  answer: [A, B, C]
  solution: |
    1. A: $\partial\mathbf{h}_{t+k}/\partial\mathbf{h}_t$ is a product of $k$ factors $W_{hh}\operatorname{diag}(1 - \mathbf{h}_s^2)$. True.
    2. B: clipping shortens large steps; it cannot create gradient signal that has already shrunk to nothing. True.
    3. C: $\mathbf{c}_t = \mathbf{f}_t\odot\mathbf{c}_{t-1} + \dots$, so along the cell the factor is just the forget gate. True.
    4. D is false: with ReLU the products of $W_{hh}$ still shrink or grow geometrically, and they explode more easily because ReLU is unbounded.
- q: "A character model is sampled at temperature $\\tau = 0.2$. What do you expect?"
  options: ["Safe, repetitive text that mostly picks the most likely character", "Very random text with many spelling errors", "Exactly the same text as at $\\tau = 1$", "An error, because temperatures must be at least 1"]
  answer: A
  solution: |
    1. Dividing logits by $\tau = 0.2$ multiplies their differences by 5, so the softmax becomes much sharper.
    2. Sampling then nearly always picks the top character: safe and repetitive: **A**.
    3. B describes $\tau > 1$. C is wrong because the distribution changes. D is wrong: any positive temperature is allowed.
:::

## Exercises

:::exercise [easy] One RNN step
Write `rnn_step(x, h, Wxh, Whh, b)` returning $\tanh(\mathbf{x}W_{xh} + \mathbf{h}W_{hh} + \mathbf{b})$ for a batch (rows are
examples).

```python starter
import numpy as np

def rnn_step(x, h, Wxh, Whh, b):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
x, h = rng.normal(size=(4, 3)), rng.normal(size=(4, 5))
Wxh, Whh, b = rng.normal(size=(3, 5)), rng.normal(size=(5, 5)), rng.normal(size=5)
out = rnn_step(x, h, Wxh, Whh, b)
assert out.shape == (4, 5)
assert np.allclose(out, np.tanh(x @ Wxh + h @ Whh + b))
assert np.all(np.abs(out) < 1), "tanh keeps the state in (-1, 1)"
assert np.allclose(rnn_step(np.zeros((1, 3)), np.zeros((1, 5)), Wxh, Whh, np.zeros(5)), 0)
```

:::solution
```python
import numpy as np

def rnn_step(x, h, Wxh, Whh, b):
    return np.tanh(x @ Wxh + h @ Whh + b)
```
The new state mixes the new input and the old state through two matrices and squashes the result into $(-1, 1)$. Calling this
in a loop, with the output fed back as `h`, is the whole forward pass of an RNN.
:::
:::

:::exercise [easy] Counting recurrent parameters
Write `rnn_params(D, H)`, `gru_params(D, H)` and `lstm_params(D, H)` returning the number of parameters of one recurrent layer
with input size $D$ and hidden size $H$ (one bias vector per gate or candidate, no output layer).

```python starter
def rnn_params(D, H):
    pass

def gru_params(D, H):
    pass

def lstm_params(D, H):
    pass
```

```python tests
assert rnn_params(10, 20) == 10 * 20 + 20 * 20 + 20
assert gru_params(10, 20) == 3 * rnn_params(10, 20)
assert lstm_params(10, 20) == 4 * rnn_params(10, 20)
assert lstm_params(256, 512) == 4 * (256 * 512 + 512 * 512 + 512)
```

:::solution
```python
def rnn_params(D, H):
    return D * H + H * H + H

def gru_params(D, H):
    return 3 * rnn_params(D, H)

def lstm_params(D, H):
    return 4 * rnn_params(D, H)
```
Each gate or candidate is a small RNN-like layer of its own: an input matrix, a recurrent matrix and a bias. The GRU has three
(update, reset, candidate), the LSTM four (input, forget, output, candidate). PyTorch's LSTM stores two bias vectors per gate
for compatibility with a GPU library, so its count has an extra $4H$; the models are equivalent.
:::
:::

:::exercise [medium] Clipping by global norm
Write `clip_global(grads, max_norm)` taking a dictionary of gradient arrays and returning `(clipped, norm)`: `norm` is
$\sqrt{\sum_k\lVert G_k\rVert^2}$ over all arrays, and if it exceeds `max_norm` every array is multiplied by `max_norm / norm`
(otherwise they are returned unchanged). Do not modify the input arrays.

```python starter
import numpy as np

def clip_global(grads, max_norm):
    pass
```

```python tests
import numpy as np
g = {"a": np.array([3.0, 0.0]), "b": np.array([[0.0, 4.0]])}
c, n = clip_global(g, 1.0)
assert np.isclose(n, 5.0), "global norm of (3, 4) is 5"
assert np.allclose(c["a"], [0.6, 0]) and np.allclose(c["b"], [[0, 0.8]]), "scaled to norm 1, direction kept"
assert np.array_equal(g["a"], [3.0, 0.0]), "inputs unchanged"
c2, n2 = clip_global(g, 10.0)
assert np.allclose(c2["a"], g["a"]) and np.allclose(c2["b"], g["b"]), "below the threshold nothing changes"
total = np.sqrt(sum(np.sum(v ** 2) for v in c.values()))
assert np.isclose(total, 1.0)
```

:::solution
```python
import numpy as np

def clip_global(grads, max_norm):
    norm = np.sqrt(sum(np.sum(g ** 2) for g in grads.values()))
    if norm > max_norm:
        scale = max_norm / norm
        return {k: g * scale for k, g in grads.items()}, norm
    return {k: g.copy() for k, g in grads.items()}, norm
```
Scaling every array by the same factor keeps the direction of the whole gradient vector, so the step is still downhill, just
shorter. Clipping each array separately would change the direction. Returning the norm is useful for logging: a run whose
norm is clipped at almost every step has too high a learning rate.
:::
:::

:::exercise [medium] A GRU step
Write `gru_step(x, h, p)` implementing the lesson's GRU equations, where `p` holds `Wxu, Whu, bu, Wxr, Whr, br, Wxn, Whn, bn`.
The tests check the behaviour of the gates in extreme settings.

```python starter
import numpy as np

def gru_step(x, h, p):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
D, H = 3, 4
p = {k: rng.normal(size=(D, H)) for k in ["Wxu", "Wxr", "Wxn"]}
p.update({k: rng.normal(size=(H, H)) for k in ["Whu", "Whr", "Whn"]})
p.update({k: np.zeros(H) for k in ["bu", "br", "bn"]})
x, h = rng.normal(size=(2, D)), rng.uniform(-1, 1, size=(2, H))
out = gru_step(x, h, p)
assert out.shape == (2, H)
q = dict(p, bu=np.full(H, -50.0))
assert np.allclose(gru_step(x, h, q), h, atol=1e-12), "update gate shut: the state is kept"
q = dict(p, bu=np.full(H, 50.0), br=np.full(H, -50.0))
assert np.allclose(gru_step(x, h, q), np.tanh(x @ p["Wxn"]), atol=1e-12), "gate open, reset closed: only the input counts"
q = dict(p, bu=np.full(H, 50.0), br=np.full(H, 50.0))
assert np.allclose(gru_step(x, h, q), np.tanh(x @ p["Wxn"] + h @ p["Whn"]), atol=1e-12)
```

:::hint
`sig = lambda z: 1 / (1 + np.exp(-z))`. Compute `u` and `r` from `x` and `h`, then the candidate
`n = tanh(x @ Wxn + (r * h) @ Whn + bn)`, then `(1 - u) * h + u * n`.
:::

:::solution
```python
import numpy as np

def gru_step(x, h, p):
    sig = lambda z: 1 / (1 + np.exp(-z))
    u = sig(x @ p["Wxu"] + h @ p["Whu"] + p["bu"])
    r = sig(x @ p["Wxr"] + h @ p["Whr"] + p["br"])
    n = np.tanh(x @ p["Wxn"] + (r * h) @ p["Whn"] + p["bn"])
    return (1 - u) * h + u * n
```
With the update gate at 0 the GRU copies its state forward unchanged, the additive path that lets gradients survive. With the
reset gate at 0 the candidate ignores the old state, so the unit can start afresh, for example at a sentence boundary. The
tests drive the gates to these extremes with huge biases; a trained network learns intermediate settings that depend on the
input.
:::
:::

:::exercise [medium] Running an RNN over a sequence
Write `rnn_forward(X, h0, Wxh, Whh, b)` where `X` has shape `(T, B, D)` (time first) and return all hidden states as an array
of shape `(T, B, H)`, using the RNN update at each step and starting from `h0`.

```python starter
import numpy as np

def rnn_forward(X, h0, Wxh, Whh, b):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
T, B, D, H = 6, 3, 2, 4
X, h0 = rng.normal(size=(T, B, D)), rng.normal(size=(B, H))
Wxh, Whh, b = rng.normal(size=(D, H)), rng.normal(size=(H, H)) * 0.5, rng.normal(size=H)
Hs = rnn_forward(X, h0, Wxh, Whh, b)
assert Hs.shape == (T, B, H)
assert np.allclose(Hs[0], np.tanh(X[0] @ Wxh + h0 @ Whh + b)), "first step uses h0"
assert np.allclose(Hs[3], np.tanh(X[3] @ Wxh + Hs[2] @ Whh + b)), "each step uses the previous state"
Hs2 = rnn_forward(X[:3], h0, Wxh, Whh, b)
assert np.allclose(Hs2, Hs[:3]), "a prefix of the input gives a prefix of the states (causality)"
```

:::solution
```python
import numpy as np

def rnn_forward(X, h0, Wxh, Whh, b):
    h, out = h0, []
    for x in X:                      # iterating over the first axis walks through time
        h = np.tanh(x @ Wxh + h @ Whh + b)
        out.append(h)
    return np.stack(out)
```
The loop is unavoidable: each state needs the previous one, which is the sequential bottleneck that attention (lesson 6)
removes. The last test checks **causality**: the state at time $t$ depends only on inputs up to $t$, which is what makes the model
usable for generation.
:::
:::

:::exercise [hard] Backpropagation through time
Write `rnn_backward(X, h0, Hs, dHs, Wxh, Whh)` for the RNN of the previous exercise. `Hs` are the stored states and `dHs`
(shape `(T, B, H)`) is the gradient of the loss with respect to each state *from the outputs only* (not including the path
through later states). Return `(dWxh, dWhh, db, dh0)`.

```python starter
import numpy as np

def rnn_backward(X, h0, Hs, dHs, Wxh, Whh):
    pass
```

```python tests
import numpy as np
def rnn_forward(X, h0, Wxh, Whh, b):
    h, out = h0, []
    for x in X:
        h = np.tanh(x @ Wxh + h @ Whh + b); out.append(h)
    return np.stack(out)
rng = np.random.default_rng(3)
T, B, D, H = 5, 2, 3, 4
X, h0 = rng.normal(size=(T, B, D)), rng.normal(size=(B, H))
Wxh, Whh, b = rng.normal(size=(D, H)), rng.normal(size=(H, H)) * 0.7, rng.normal(size=H)
C = rng.normal(size=(T, B, H))                      # L = sum(C * Hs), so dHs = C
Hs = rnn_forward(X, h0, Wxh, Whh, b)
dWxh, dWhh, db, dh0 = rnn_backward(X, h0, Hs, C, Wxh, Whh)
L = lambda: np.sum(C * rnn_forward(X, h0, Wxh, Whh, b))
for A, G in [(Wxh, dWxh), (Whh, dWhh), (b, db), (h0, dh0)]:
    assert G.shape == A.shape
    for idx in np.ndindex(A.shape):
        old = A[idx]; A[idx] = old + 1e-6; up = L(); A[idx] = old - 1e-6; dn = L(); A[idx] = old
        assert abs((up - dn) / 2e-6 - G[idx]) < 1e-6, f"entry {idx}: numeric {(up - dn) / 2e-6}, yours {G[idx]}"
```

:::hint
Loop `t` from `T - 1` down to 0 with `dh_next` starting at zero. At each step: `dh = dHs[t] + dh_next`,
`da = dh * (1 - Hs[t] ** 2)`, the previous state is `Hs[t - 1]` (or `h0` when `t == 0`), accumulate `dWxh += X[t].T @ da`,
`dWhh += h_prev.T @ da`, `db += da.sum(0)`, and set `dh_next = da @ Whh.T`. After the loop, `dh_next` is `dh0`.
:::

:::solution
```python
import numpy as np

def rnn_backward(X, h0, Hs, dHs, Wxh, Whh):
    T = X.shape[0]
    dWxh, dWhh = np.zeros_like(Wxh), np.zeros_like(Whh)
    db = np.zeros(Whh.shape[0])
    dh_next = np.zeros_like(h0)
    for t in reversed(range(T)):
        dh = dHs[t] + dh_next                       # from the output at t and from the future
        da = dh * (1 - Hs[t] ** 2)                  # through tanh
        h_prev = Hs[t - 1] if t > 0 else h0
        dWxh += X[t].T @ da
        dWhh += h_prev.T @ da
        db += da.sum(axis=0)
        dh_next = da @ Whh.T                        # to the previous state
    return dWxh, dWhh, db, dh_next
```
This is the lesson's BPTT written for a generic loss on the states. Shared weights accumulate their gradient over all time
steps, and `dh_next` carries the gradient back through the recurrence; after the last iteration it is the gradient with respect
to the initial state, which is what truncated BPTT would pass to the previous chunk if it did not cut the graph.
:::
:::

:::exercise [hard] An LSTM step, forward and backward
Write `lstm_step(x, h, c, W, b)` and `lstm_step_backward(dh_new, dc_new, cache)`. The gates are computed together:
`A = np.concatenate([x, h], axis=1) @ W + b` with `W` of shape `(D + H, 4H)`, and the four column blocks of `A`, in order, are
the pre-activations of $\mathbf{i}, \mathbf{f}, \mathbf{o}, \mathbf{g}$. The forward returns `(h_new, c_new, cache)`; the backward
returns `(dx, dh, dc, dW, db)`.

```python starter
import numpy as np

def lstm_step(x, h, c, W, b):
    pass

def lstm_step_backward(dh_new, dc_new, cache):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
B, D, H = 3, 2, 4
x, h, c = rng.normal(size=(B, D)), rng.normal(size=(B, H)), rng.normal(size=(B, H))
W, b = rng.normal(size=(D + H, 4 * H)) * 0.5, rng.normal(size=4 * H) * 0.5
h1, c1, cache = lstm_step(x, h, c, W, b)
bf = b.copy(); bf[H:2 * H] = 50; bf[:H] = -50
_, c_keep, _ = lstm_step(x, h, c, W, bf)
assert np.allclose(c_keep, c, atol=1e-12), "forget gate open, input gate shut: the cell is kept"
Ch, Cc = rng.normal(size=(B, H)), rng.normal(size=(B, H))      # L = sum(Ch * h1) + sum(Cc * c1)
dx, dh, dc, dW, db = lstm_step_backward(Ch, Cc, cache)
def L(x, h, c, W, b):
    hn, cn, _ = lstm_step(x, h, c, W, b)
    return np.sum(Ch * hn) + np.sum(Cc * cn)
arrs = [x, h, c, W, b]
for i, G in enumerate([dx, dh, dc, dW, db]):
    A = arrs[i]
    assert G.shape == A.shape, f"gradient {i} has the wrong shape"
    for idx in np.ndindex(A.shape):
        old = A[idx]; A[idx] = old + 1e-6; up = L(*arrs); A[idx] = old - 1e-6; dn = L(*arrs); A[idx] = old
        assert abs((up - dn) / 2e-6 - G[idx]) < 1e-6, f"gradient {i}, entry {idx}"
```

:::hint
Cache `xh` (the concatenation), the gates `i, f, o, g`, `c` and `tc = tanh(c_new)`. Backward: `do = dh_new * tc`;
`dc_total = dc_new + dh_new * o * (1 - tc ** 2)`; `df = dc_total * c`, `di = dc_total * g`, `dg = dc_total * i`,
`dc = dc_total * f`. Then through the nonlinearities: a sigmoid gate `s` gives `ds * s * (1 - s)`, the tanh candidate gives
`dg * (1 - g ** 2)`. Concatenate the four pre-activation gradients into `dA`, then `dW = xh.T @ dA`, `db = dA.sum(0)`, and
`dxh = dA @ W.T`, split into `dx` and `dh`.
:::

:::solution
```python
import numpy as np

def lstm_step(x, h, c, W, b):
    sig = lambda z: 1 / (1 + np.exp(-z))
    H = h.shape[1]
    xh = np.concatenate([x, h], axis=1)
    A = xh @ W + b
    i, f, o = sig(A[:, :H]), sig(A[:, H:2 * H]), sig(A[:, 2 * H:3 * H])
    g = np.tanh(A[:, 3 * H:])
    c_new = f * c + i * g
    tc = np.tanh(c_new)
    h_new = o * tc
    return h_new, c_new, (xh, W, c, i, f, o, g, tc, x.shape[1])

def lstm_step_backward(dh_new, dc_new, cache):
    xh, W, c, i, f, o, g, tc, D = cache
    do = dh_new * tc
    dc_total = dc_new + dh_new * o * (1 - tc ** 2)    # c_new reaches the loss directly and through h_new
    di, df, dg = dc_total * g, dc_total * c, dc_total * i
    dc = dc_total * f                                  # the cell path: just the forget gate
    dA = np.concatenate([di * i * (1 - i), df * f * (1 - f), do * o * (1 - o), dg * (1 - g ** 2)], axis=1)
    dW = xh.T @ dA
    db = dA.sum(axis=0)
    dxh = dA @ W.T
    return dxh[:, :D], dxh[:, D:], dc, dW, db
```
The line `dc = dc_total * f` is the reason LSTMs remember: the gradient reaching the previous cell is the incoming one
multiplied element by element by the forget gate, with no weight matrix and no squashing derivative. Everything else is lesson 2
mechanics: product rule for $\mathbf{f}\odot\mathbf{c}$ and $\mathbf{i}\odot\mathbf{g}$, local derivatives of the sigmoids and tanh,
and one matrix-product backward for the fused gate computation.
:::
:::

:::summary
- An **RNN** carries a **hidden state** through a sequence, updating it with the same weights at every step; it handles any
  length and shares what it learns across positions.
- **Backpropagation through time** is backprop on the unrolled network: the gradient at $\mathbf{h}_t$ comes from its output
  and from the future, and shared weights sum their gradients over time. **Truncated BPTT** limits the unroll.
- Gradients between distant steps are products of Jacobians, so they **vanish** or **explode** geometrically. **Clipping by
  global norm** tames explosions.
- **LSTM** and **GRU** cells use sigmoid **gates** and an additive state update; the LSTM cell's per-step derivative is just the
  forget gate, so information and gradients can survive hundreds of steps.
- A **language model** predicts the next token; trained with cross-entropy, it generates text by sampling, with **temperature**
  controlling randomness.
- Encoder-decoder RNNs squeeze a whole input into one vector and are inherently sequential; **attention** (next lesson)
  removes both limits.
:::
