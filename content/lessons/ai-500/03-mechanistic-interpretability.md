---
title: "Mechanistic interpretability"
minutes: 130
objectives:
  - "Explain features, superposition and the linear representation hypothesis, and reproduce superposition in a toy model"
  - "Train a sparse autoencoder that recovers a planted dictionary, and evaluate it with standard metrics"
  - "Build an induction-head circuit by hand and verify it with ablation"
  - "Run and interpret activation-patching experiments, avoiding the common pitfalls"
  - "Distinguish what interpretability has established from what is still open"
---

A language model completes "The Eiffel Tower is in the city of" with "Paris". Where, inside its billions of numbers, is
that fact? Which components read the words "Eiffel Tower", which retrieve the city, and which write "Paris" into the output?
If you could answer such questions in general, you could check a model's reasoning rather than trust its outputs, find
the parts responsible for a bad behaviour and remove them, and learn what a model has discovered that you have not.
**Mechanistic interpretability** is the attempt to reverse-engineer trained networks into human-understandable
algorithms, the way you might decompile a binary. This lesson gives you its core tools, each reproduced in a numpy
miniature you can run in seconds, and an honest map of what works and what does not yet.

## Features, neurons and the linear representation hypothesis

The basic unit of analysis is a **feature**: a property of the input that the network represents, such as "this token is
inside a quotation", "this image contains a curve" or "the subject of the sentence is a city". The working assumption of
the field is the **linear representation hypothesis**: features are represented as **directions** in activation space, so
that an activation vector is approximately a sum $a \approx \sum_i c_i\,d_i$ of feature directions $d_i$ weighted by
feature intensities $c_i \ge 0$. The old observation that word vectors satisfy $v_{\text{king}} - v_{\text{man}} +
v_{\text{woman}} \approx v_{\text{queen}}$ (Mikolov, Yih and Zweig, *Linguistic Regularities in Continuous Space Word
Representations*, 2013) is the classic example. Park, Choe and Veitch, *The Linear Representation Hypothesis and the
Geometry of Large Language Models* (2024), made the hypothesis precise and found the right inner product to compare
directions with.

If features were directions aligned with individual neurons, interpretation would be easy: read off each neuron. Often
it is not. Many neurons are **polysemantic**: one neuron in an image model fires for cat faces, car fronts and cat legs
(Olah et al., *Zoom In: An Introduction to Circuits*, 2020). The leading explanation is superposition.

:::definition Superposition
A layer with $m$ dimensions can represent $n > m$ features as **nearly orthogonal** directions, provided the features are
**sparse** (rarely active at the same time). Each feature then suffers a little **interference** from the others, which a
following nonlinearity can filter out. Because $n > m$, the feature directions cannot all line up with neurons, so neurons
become polysemantic.
:::

Why would a network do this? In $m$ dimensions there are only $m$ orthogonal directions, but exponentially many
directions with pairwise cosine below any fixed $\epsilon$ (the Johnson-Lindenstrauss phenomenon from math-420). If features
are rarely active together, the cost of interference is paid rarely, and the benefit of representing more features wins.

## Superposition in a toy model

Elhage et al., *Toy Models of Superposition* (2022), studied the smallest model that shows it. Take $n = 5$ features
$x \in [0, 1]^5$; each is zero with probability $S$ (the **sparsity**) and uniform otherwise. Compress to $m = 2$ dimensions
and reconstruct:
$$
h = Wx \in \mathbb R^2, \qquad \hat x = \mathrm{ReLU}(W^\top h + b), \qquad
\mathcal L = \mathbb E\sum_i I_i\,(x_i - \hat x_i)^2,
$$
with **importances** $I_i = 0.9^i$ so that features are not interchangeable. Column $W_{:,i}$ is feature $i$'s direction in
the hidden space; its length says whether the feature is represented at all.

:::example Superposition appears as features get sparser
**Problem.** Train the toy model for several sparsities and count how many of the 5 features are represented in the 2
hidden dimensions.

**Plan.** Gradients by hand (with $H = XW^\top$ and $Z = HW + b$ for a batch $X$, the parameter $W$ appears twice, so its
gradient has two terms), Adam, 4,000 steps; count columns with norm above 0.5.

**Solution.**

```python run
import numpy as np

def train_toy(S, n=5, m=2, steps=4000, B=512, lr=0.01, seed=0):
    rng = np.random.default_rng(seed)
    W = rng.normal(0, 0.3, (m, n)); b = np.zeros(n)
    imp = 0.9 ** np.arange(n)
    state = [[np.zeros_like(W), np.zeros_like(W)], [np.zeros_like(b), np.zeros_like(b)]]
    for t in range(1, steps + 1):
        X = rng.uniform(0, 1, (B, n)) * (rng.uniform(size=(B, n)) > S)
        H = X @ W.T; Z = H @ W + b; Y = np.maximum(Z, 0)
        dZ = 2 * imp * (Y - X) / B * (Z > 0)
        grads = [H.T @ dZ + (dZ @ W.T).T @ X, dZ.sum(0)]   # W appears in both layers
        for p, g, (mo, ve) in zip([W, b], grads, state):    # Adam
            mo *= 0.9; mo += 0.1 * g; ve *= 0.999; ve += 0.001 * g * g
            p -= lr * (mo / (1 - 0.9 ** t)) / (np.sqrt(ve / (1 - 0.999 ** t)) + 1e-8)
    return W, b

for S in [0.0, 0.8, 0.95]:
    W, b = train_toy(S)
    norms = np.linalg.norm(W, axis=0)
    G = (W / np.maximum(norms, 1e-9)).T @ (W / np.maximum(norms, 1e-9))
    rep = norms > 0.5
    off = np.abs(G[np.ix_(rep, rep)] - np.eye(rep.sum())).max()
    print(f"sparsity {S:4.2f}: column norms {np.round(norms, 2)}  represented {rep.sum()}  max |cos| between them {off:.2f}")
```

1. **Dense features** ($S = 0$): the model represents the 2 most important features on orthogonal directions and drops the
   rest. This is what PCA would do: the classical answer.
2. **Fairly sparse** ($S = 0.8$): 4 features share 2 dimensions, arranged as two **antipodal pairs** ($d$ and $-d$), which
   the ReLU and a bias can separate because both are rarely active at once.
3. **Very sparse** ($S = 0.95$): all 5 features are represented, as a regular **pentagon**: neighbours are $72^\circ$
   apart (cosine 0.31) and the printed maximum, about 0.8, is for directions two apart at $144^\circ$. The biases turn negative
   to filter out that interference.

**Check.** Five unit vectors at $72^\circ$ apart in the plane are the most orthogonal arrangement possible for 5
directions in 2D. The model has discovered the geometry of an optimal code. Elhage et al. go further: the transition between
regimes is a phase change, and in higher dimensions features form tetrahedra, square antiprisms and other polytopes.
:::

This toy is **established** as a phenomenon. That real networks use superposition extensively is **strongly supported**
(polysemantic neurons everywhere, and the success of the dictionary-learning methods below), but how much of a real
network's computation happens in superposition, and in what geometry, is **open**.

## Sparse autoencoders: undoing superposition

If activations are sparse combinations of more feature directions than dimensions, $a = \sum_i c_i d_i$ with most $c_i = 0$,
then recovering the $d_i$ is **sparse dictionary learning**, an old problem in signal processing (Olshausen and Field,
*Emergence of simple-cell receptive field properties by learning a sparse code for natural images*, 1996). The current
workhorse is the **sparse autoencoder** (SAE): with $k > m$ latents,
$$
f(a) = \mathrm{ReLU}\big(W_e(a - b_d) + b_e\big) \in \mathbb R^k, \qquad
\hat a = W_d f(a) + b_d, \qquad
\mathcal L = \|a - \hat a\|^2 + \lambda\,\|f(a)\|_1,
$$
where the columns of the decoder $W_d$ (one per latent, kept at unit norm) are the candidate feature directions. The $\ell_1$
penalty trades reconstruction for sparsity. Bricken et al., *Towards Monosemanticity: Decomposing Language Models With
Dictionary Learning* (2023), and Cunningham, Ewart, Riggs, Huben and Sharkey, *Sparse Autoencoders Find Highly Interpretable
Features in Language Models* (2023), showed that SAE latents on transformer activations are far more interpretable than
neurons. Templeton et al., *Scaling Monosemanticity* (2024), scaled SAEs to millions of latents on a production-size model
and found abstract features (for example for code vulnerabilities, or for sycophantic praise) that could be used to steer
the model. Gao et al., *Scaling and evaluating sparse autoencoders* (2024), replaced the $\ell_1$ penalty with a **TopK**
activation (keep only the $K$ largest pre-activations) and studied scaling laws for SAEs.

On real models you never know the true features, which makes evaluation hard. In a miniature you can plant them.

```python run
import numpy as np

def make_data(n_feat=32, d=16, N=20000, p=0.05, seed=0):
    rng = np.random.default_rng(seed)
    D = rng.normal(size=(n_feat, d)); D /= np.linalg.norm(D, axis=1, keepdims=True)   # true feature directions
    C = rng.uniform(0.5, 1.5, (N, n_feat)) * (rng.uniform(size=(N, n_feat)) < p)    # sparse intensities
    return C @ D, D

def mmcs(D_true, D_learn):
    """Mean over true features of the best |cosine| with any learned direction."""
    a = D_true / np.linalg.norm(D_true, axis=1, keepdims=True)
    b = D_learn / np.linalg.norm(D_learn, axis=1, keepdims=True)
    return np.abs(a @ b.T).max(axis=1).mean()

def train_sae(A, k=48, l1=0.3, steps=3000, B=256, lr=3e-3, seed=1):
    rng = np.random.default_rng(seed); N, d = A.shape
    We = rng.normal(0, 0.3, (d, k)); be = np.zeros(k)
    Wd = We.T / np.linalg.norm(We.T, axis=1, keepdims=True); bd = np.zeros(d)
    params = [We, be, Wd, bd]
    mom = [np.zeros_like(p) for p in params]; var = [np.zeros_like(p) for p in params]
    for s in range(1, steps + 1):
        X = A[rng.integers(0, N, B)]
        Zp = (X - bd) @ We + be; F = np.maximum(Zp, 0); R = F @ Wd + bd - X
        dXh = 2 * R / B
        dZ = (dXh @ Wd.T + l1 * (F > 0) / B) * (Zp > 0)
        grads = [(X - bd).T @ dZ, dZ.sum(0), F.T @ dXh, dXh.sum(0) - (dZ @ We.T).sum(0)]
        for i, (p, g) in enumerate(zip(params, grads)):
            mom[i] = 0.9 * mom[i] + 0.1 * g; var[i] = 0.999 * var[i] + 0.001 * g * g
            p -= lr * (mom[i] / (1 - 0.9 ** s)) / (np.sqrt(var[i] / (1 - 0.999 ** s)) + 1e-8)
        Wd /= np.linalg.norm(Wd, axis=1, keepdims=True)                              # unit-norm decoder rows
    F = np.maximum((A - bd) @ We + be, 0)
    fvu = np.mean((F @ Wd + bd - A) ** 2) / np.mean(A ** 2)
    return Wd, fvu, (F > 0).sum(axis=1).mean()

A, D = make_data()
print(f"true features active per sample: {32 * 0.05:.1f};  PCA directions give MMCS {mmcs(D, np.linalg.svd(A, full_matrices=False)[2]):.2f}")
for l1 in [0.0, 0.1, 0.3]:
    Wd, fvu, L0 = train_sae(A, l1=l1)
    print(f"l1 = {l1:3.1f}: MMCS {mmcs(D, Wd):.3f}   unexplained variance {fvu:.4f}   latents active (L0) {L0:5.1f}")
```

Three numbers are the standard report: **reconstruction** (fraction of variance unexplained), **sparsity** ($L_0$, the
average number of active latents) and, when ground truth exists, the **mean max cosine similarity** (MMCS) between true and
learned directions. Without the penalty the SAE reconstructs perfectly but its directions are no better than PCA's. With
$\lambda = 0.3$ it recovers the 32 planted directions almost exactly (MMCS about 0.98) at the cost of 8% unexplained
variance. That trade-off is the central tension of SAEs in practice.

:::warning What goes wrong with SAEs
- **Dead latents** that never fire, and **dense latents** that fire on everything. Monitor firing frequencies.
- **Feature splitting**: larger dictionaries split one feature into finer ones ("bird" into many kinds of bird), so "the
  features of a model" depends on dictionary size.
- **Absorption**: a general feature ("starts with S") fails to fire where a more specific latent ("the word snake") has
  absorbed it, so a latent that looks interpretable has holes (Chanin et al., *A is for Absorption: Studying Feature
  Absorption in Sparse Autoencoders*, 2024).
- **Reconstruction is not faithfulness.** Splicing an SAE's reconstruction back into a model usually raises the language
  model's loss noticeably; the SAE misses part of what the model uses.
- **Usefulness is contested.** Several 2024 and 2025 studies report that on downstream tasks such as probing for a concept,
  SAE latents often do not beat simple linear probes on raw activations. Whether SAEs find "the" features or a useful
  basis is an **open** question.
:::

## Circuits: an induction head built by hand

Features are the nouns; **circuits** are the verbs: subgraphs of the network that implement an algorithm. Elhage et al., *A
Mathematical Framework for Transformer Circuits* (2021), showed how to read attention-only transformers this way. Each
attention head reads from the **residual stream** (the running sum of the embedding and every layer's output) through its
query, key and value maps, and writes its output back into it. The **QK circuit** decides where a head attends; the **OV
circuit** decides what it copies.

The best-understood circuit is the **induction head** (Olsson et al., *In-context Learning and Induction Heads*, 2022). It
implements the rule: *if the current token is* `A`, *find an earlier* `A`, *and predict the token that followed it*. So
`... Harry Potter ... Harry` → `Potter`. It needs two heads in two layers:

```text
layer 1, previous-token head:  at each position j, copy the token at j-1 into a "previous token" subspace
layer 2, induction head:       at position i, query = current token A
                               key at position j  = "previous token" written by layer 1
                               -> attends to the j whose previous token is A, i.e. the token right after an earlier A
                               value = token at j  -> written to the output: predict it
```

Olsson et al. found that induction heads form in a sudden **phase change** early in training, at the same moment as a bump
in the loss curve and a jump in in-context learning ability, in models from 2 layers up to 13 billion parameters.

:::example Building and ablating an induction circuit
**Problem.** Set the weights of a two-layer, attention-only transformer by hand so that it predicts the second half of a
repeated random sequence perfectly. Then **ablate** (zero) the layer-1 head and measure the damage.

**Plan.** Give the residual stream four orthogonal subspaces: token one-hot, position one-hot, previous-token slot, output
slot. Make every map a block of identity matrices between subspaces. A large inverse temperature $\beta$ makes attention
nearly hard.

**Solution.**

```python run
import numpy as np

V, T = 16, 25                                   # vocabulary (token 15 = start marker) and max length
TOK, POS = slice(0, V), slice(V, V + T)
PREV, OUT = slice(V + T, 2 * V + T), slice(2 * V + T, 3 * V + T)
dm = 3 * V + T                                  # residual stream width

def embed(toks):
    X = np.zeros((len(toks), dm)); idx = np.arange(len(toks))
    X[idx, toks] = 1; X[idx, V + idx] = 1
    return X

def attend(Q, K, Vv, beta=20.0):
    S = beta * Q @ K.T
    S = np.where(np.tril(np.ones((len(Q), len(Q)))) > 0, S, -np.inf)   # causal mask
    A = np.exp(S - S.max(axis=1, keepdims=True)); A /= A.sum(axis=1, keepdims=True)
    return A @ Vv, A

WQ1 = np.zeros((dm, T)); WQ1[POS] = np.eye(T)              # query: my position i
WK1 = np.zeros((dm, T)); WK1[POS] = np.eye(T, k=1)         # key: position j presents itself as j+1
WV1 = np.zeros((dm, dm)); WV1[TOK, PREV] = np.eye(V)       # copy the token into the PREV slot
WQ2 = np.zeros((dm, V)); WQ2[TOK] = np.eye(V)              # query: my token
WK2 = np.zeros((dm, V)); WK2[PREV] = np.eye(V)             # key: the token before position j
WV2 = np.zeros((dm, dm)); WV2[TOK, OUT] = np.eye(V)        # copy the token at j to the output slot
WU = np.zeros((dm, V)); WU[OUT] = np.eye(V)                # unembed: read the output slot

def run(toks, ablate_layer1=False):
    X = embed(toks)
    o1, A1 = attend(X @ WQ1, X @ WK1, X @ WV1)
    X = X + (0 * o1 if ablate_layer1 else o1)
    o2, A2 = attend(X @ WQ2, X @ WK2, X @ WV2)
    return (X + o2) @ WU, A1, A2

rng = np.random.default_rng(0)
acc, acc_abl = [], []
for _ in range(200):
    half = rng.permutation(V - 1)[:12]
    toks = np.r_[V - 1, half, half]                           # start marker, then a random sequence twice
    for ablate, store in [(False, acc), (True, acc_abl)]:
        logits, A1, A2 = run(toks, ablate)
        store.append(np.mean(logits.argmax(1)[13:-1] == toks[14:]))
print(f"second-half next-token accuracy: intact {np.mean(acc):.2f},  layer-1 head ablated {np.mean(acc_abl):.2f}")
logits, A1, A2 = run(toks)
print("layer-2 head at position 20 attends to position", A2[20].argmax(), "(the token after the earlier copy of token", toks[20], ")")
```

1. The previous-token head's score is $\beta\,\mathbb 1[j = i - 1]$, so position $j$ receives the token from $j - 1$.
2. The induction head's score is $\beta\,\mathbb 1[\text{tok}_{j-1} = \text{tok}_i]$: it finds the token right after the earlier
   occurrence and copies it.
3. On the repeated half the circuit is perfect. Remove layer 1 and the induction head has nothing to match on; accuracy falls
   to zero.

**Check.** At position 20 the induction head attends to position 9. Position 20 holds the eighth token of the second
half; the same token sat at position 8 in the first half, and position 9 holds the one that followed it, which is exactly
the token to predict next. The start marker
matters: without it, position 0 has no previous token, attends to itself, and creates a spurious match (try removing it).
:::

In a trained model you do not get to set the weights. The research workflow runs the other way: find heads whose attention
pattern looks like this, then test causally that they matter, as the next section describes. The same "build by hand, then
look for it in trained models" method has been used for modular arithmetic: Nanda, Chan, Lieberum, Smith and Steinhardt,
*Progress measures for grokking via mechanistic interpretability* (2023), found that a transformer trained on addition modulo
113 computes it with discrete Fourier transforms and trigonometric identities, and that this circuit grows gradually during
the apparently sudden "grokking" transition (lesson 2).

## Causal interventions: ablation, patching and probes

Seeing a pattern is correlation. Interpretability claims are **causal**: "this component computes that". Three tools:

**Ablation** removes a component (sets its output to zero, to its mean over a dataset, or to its value on a random other
input) and measures the change in behaviour. Zero ablation can push the model off its training distribution and break
unrelated things, so **mean ablation** or **resample ablation** is usually preferred.

**Activation patching** (also called causal tracing or interchange intervention) uses two inputs that differ in one
controlled way, a **clean** one ("The Eiffel Tower is in the city of") and a **corrupted** one ("The Colosseum is in the city
of"). Run the corrupted input, but **patch in** one component's activation from the clean run, and see how much of the clean
behaviour returns. With a metric $m$ (for example the logit difference between "Paris" and "Rome"),
$$
\text{effect}(c) = \frac{m(\text{corrupt with } c \text{ patched from clean}) - m(\text{corrupt})}{m(\text{clean}) -
m(\text{corrupt})},
$$
so 1 means the component alone restores the behaviour and 0 means it does nothing. Meng, Bau, Andonian and Belinkov, *Locating
and Editing Factual Associations in GPT* (2022), used this to localise factual recall to middle-layer MLPs at the last token
of the subject. Wang, Variengien, Conmy, Shlegeris and Steinhardt, *Interpretability in the Wild: a Circuit for Indirect
Object Identification in GPT-2 small* (2023), used **path patching** (patching only along particular paths between
components) to map a circuit of 26 attention heads in 7 functional classes that completes "When Mary and John went to the
store, John gave a drink to" with "Mary". Heimersheim and Nanda, *How to use and interpret activation patching* (2024), is the
practical guide; read it before your first experiment.

**Probes** are classifiers trained to read a property from activations. A linear probe that decodes the property shows it
is linearly **available**, not that the model **uses** it. Hewitt and Liang, *Designing and Interpreting Probes with Control
Tasks* (2019), showed that expressive probes can learn the task themselves; compare against a **control task** with random
labels of the same structure. In Othello-playing transformers, Li et al., *Emergent World Representations: Exploring a
Sequence Model Trained on a Synthetic Task* (2023), decoded the board state with nonlinear probes, and Nanda, Lee and
Wattenberg, *Emergent Linear Representations in World Models of Self-Supervised Sequence Models* (2023), found it is linear
when encoded as "my piece or their piece" rather than "black or white", then **intervened** along the probe direction and
changed the model's moves accordingly. Probe plus intervention is the standard of evidence to aim for.

Two cautions from the literature. Hase, Bansal, Kim and Ghandeharioun, *Does Localization Inform Editing? Surprising
Differences in Causality-Based Localization vs. Knowledge Editing in Language Models* (2023), found that where causal tracing
localises a fact predicts poorly where editing it works best. And patching results depend on the corruption you choose:
different counterfactual inputs can implicate different components. **Causal abstraction** (Geiger, Lu, Icard and Potts,
*Causal Abstractions of Neural Networks*, 2021) gives a formal criterion for when a high-level algorithm faithfully describes
a network, and is the most principled framework available.

## The frontier: status and open problems

| Claim | Status |
|---|---|
| Toy models represent more features than dimensions when features are sparse | **established** |
| Real networks use superposition; many neurons are polysemantic | **strongly supported** |
| SAEs find many interpretable, causally relevant directions in large models | **established** for many latents |
| SAE latents are *the* features the model uses | **contested** (splitting, absorption, reconstruction gaps) |
| Induction heads exist and drive in-context copying | **established** in small and large models |
| Complete circuits explain specific behaviours in small models | **established** for a handful of tasks (IOI, modular addition, greater-than) |
| Fully automated circuit discovery that scales to frontier models | **open**; promising early tools |
| Interpretability can audit a model for hidden goals or deception | **speculative**; early demonstrations only |

Open problems with leads:

1. **Evaluating dictionaries without ground truth.** *Lead:* plant known features in a real model (fine-tune a small
   transformer on a synthetic task with known latent variables, as in Othello or board games) and measure recovery, then
   compare $\ell_1$, TopK and other SAE variants. Read Makelov, Lange and Nanda, *Towards Principled Evaluations of Sparse
   Autoencoders for Interpretability and Control* (2024).
2. **From features to circuits automatically.** *Lead:* Conmy et al., *Towards Automated Circuit Discovery for Mechanistic
   Interpretability* (2023), and Dunefsky, Chlenski and Nanda, *Transcoders Find Interpretable LLM Feature Circuits* (2024).
   Milestone: rediscover the induction circuit in a 2-layer attention-only model you train yourself, without looking at
   attention patterns.
3. **Nonlinear features.** Not everything is a direction: Engels et al., *Not All Language Model Features Are Linear* (2024),
   found circular representations of days of the week and months. *Lead:* look for circular or other low-dimensional
   manifolds in the residual stream of a small model on calendar arithmetic.
4. **Interpretability in training dynamics.** When and why do circuits form? *Lead:* save checkpoints of a small model on
   modular addition and track Nanda et al.'s progress measures; test whether a measure computed early predicts when
   generalisation arrives.
5. **Using interpretability for safety.** Can a probe or SAE latent detect a planted backdoor or deceptive behaviour that
   evaluations miss? *Lead:* lesson 5 and the "sleeper agent" setup; milestone: a linear probe that flags a backdoor trigger
   in a small model you train with one.

:::warning Common mistakes
1. **Treating attention patterns as explanations.** A head attending to a token does not mean the information it moves is
   used. Confirm with patching or ablation.
2. **Zero-ablating and concluding a component is essential.** Zero is often off-distribution; use mean or resample ablation
   and report which.
3. **Reading a probe's accuracy as evidence of use.** A probe shows information is decodable. Add a control task and an
   intervention along the probe direction.
4. **Interpreting an SAE latent from its top activations only.** The strongest activations look clean; the long tail of
   weak activations is where polysemanticity hides. Check random samples across the activation range.
5. **One counterfactual, one conclusion.** Patching results depend on the corrupted input; try several corruption schemes.
:::

:::quiz Quick check
- q: "In the toy model of superposition, what makes it worthwhile to represent 5 features in 2 dimensions?"
  options: ["The features are sparse, so they are rarely active together and interference is rarely paid for", "The features are dense and correlated", "The hidden layer has a ReLU", "The importances are all equal"]
  answer: A
  solution: |
    1. Packing 5 directions into 2D makes them non-orthogonal, so an active feature leaks into the others' read-outs.
    2. That leak only matters when two features are active together. With high sparsity this is rare, and the ReLU with negative bias filters small leaks: **A**.
    3. With dense features (B) the model keeps only 2 orthogonal features; there is no ReLU in the hidden layer (C), only at the output; equal importances (D) are not required.
- q: "An SAE has unexplained variance 0.001 and $L_0 = 22$ on data whose true features number 1.6 per sample. What is most likely?"
  options: ["The sparsity penalty is too weak: it reconstructs well but does not find the sparse features", "It has found the true features exactly", "The penalty is too strong", "The decoder is not normalised"]
  answer: A
  solution: |
    1. 22 active latents per sample, against about 1.6 true features, means the codes are dense.
    2. Near-perfect reconstruction with dense codes is what a too-weak penalty gives: essentially a change of basis, not a dictionary of features: **A**.
    3. B contradicts the dense codes; C would give sparse codes and worse reconstruction; D cannot be inferred from these numbers.
- q: "You patch component $c$ from the clean run into the corrupted run. The metric is 2.0 on clean, -1.0 on corrupted and 0.5 when patched. What is the normalised patching effect?"
  options: ["0.5", "0.25", "1.5", "0.75"]
  answer: A
  solution: |
    1. Effect = (patched - corrupt) / (clean - corrupt).
    2. = (0.5 - (-1.0)) / (2.0 - (-1.0)) = 1.5 / 3.0 = **0.5**: the component restores half the behaviour.
    3. C is the unnormalised numerator; B and D come from using the wrong baseline.
- q: "Which conclusions are justified? Select all that apply."
  type: multi
  options: ["A linear probe decoding 'is a city' at 95% accuracy shows the information is linearly available in that layer", "The same probe shows the model uses that direction to answer questions about cities", "If adding the probe direction changes the model's answers as predicted, that is evidence the model uses it", "A head attending to the subject token must be moving the subject's identity"]
  answer: [A, C]
  solution: |
    1. A: decodability shows availability, which is exactly what a probe measures.
    2. B overclaims: availability does not imply use.
    3. C: an intervention with the predicted effect is causal evidence of use.
    4. D overclaims: attention says where a head looks, not what it moves or whether it matters.
    5. So **A and C**.
:::

## Exercises

:::exercise [easy] Reading a superposition geometry
Write `represented(W, thresh=0.5)` returning a boolean array saying which features (columns of `W`) have norm above
`thresh`, and `max_interference(W, thresh=0.5)` returning the largest $|\cos|$ between two different **represented**
feature directions (0 if fewer than two are represented).

```python starter
import numpy as np

def represented(W, thresh=0.5):
    pass

def max_interference(W, thresh=0.5):
    pass
```

```python tests
import numpy as np
ang = 2 * np.pi * np.arange(5) / 5
pent = np.vstack([np.cos(ang), np.sin(ang)])
assert represented(pent).all()
assert abs(max_interference(pent) - abs(np.cos(4 * np.pi / 5))) < 1e-9, "directions two apart, at 144 degrees, interfere most"
W2 = np.array([[1.0, 0.0, 0.01], [0.0, 1.0, 0.02]])
assert list(represented(W2)) == [True, True, False]
assert max_interference(W2) < 1e-12, "the two represented features are orthogonal"
assert max_interference(np.array([[1.0, -1.0], [0.0, 0.0]])) == 1.0, "an antipodal pair has |cos| = 1"
```

:::solution
```python
import numpy as np

def represented(W, thresh=0.5):
    return np.linalg.norm(W, axis=0) > thresh

def max_interference(W, thresh=0.5):
    R = W[:, represented(W, thresh)]
    if R.shape[1] < 2:
        return 0.0
    U = R / np.linalg.norm(R, axis=0)
    G = np.abs(U.T @ U)
    np.fill_diagonal(G, 0.0)
    return float(G.max())
```
For the regular pentagon, neighbouring directions are $72^\circ$ apart (cosine 0.309) and the next ones $144^\circ$
(cosine $-0.809$), so the largest $|\cos|$ is 0.809. Antipodal pairs have $|\cos| = 1$ but cost nothing when the ReLU separates them, which is why
interference must be read together with sparsity: a large cosine is harmless if the two features never co-occur.
:::
:::

:::exercise [easy] Mean max cosine similarity
Write `mmcs(D_true, D_learned)`: for each true direction (row of `D_true`), the largest absolute cosine with any learned
direction (row of `D_learned`), averaged over true directions. Rows need not be normalised.

```python starter
import numpy as np

def mmcs(D_true, D_learned):
    pass
```

```python tests
import numpy as np
I = np.eye(3)
assert abs(mmcs(I, 2 * I) - 1.0) < 1e-12, "scale does not matter"
assert abs(mmcs(I, -I[::-1]) - 1.0) < 1e-12, "order and sign do not matter"
assert abs(mmcs(I, np.array([[1.0, 1.0, 0.0]])) - (2 / np.sqrt(2)) / 3) < 1e-12
assert abs(mmcs(I, np.vstack([I, [[1, 1, 1]]])) - 1.0) < 1e-12, "extra learned directions do not hurt"
```

:::solution
```python
import numpy as np

def mmcs(D_true, D_learned):
    a = D_true / np.linalg.norm(D_true, axis=1, keepdims=True)
    b = D_learned / np.linalg.norm(D_learned, axis=1, keepdims=True)
    return float(np.abs(a @ b.T).max(axis=1).mean())
```
MMCS asks, for each true feature, "did the dictionary find something pointing its way?", ignoring order, scale and sign,
which are arbitrary in dictionary learning. It does **not** penalise extra or duplicated latents, so report it alongside
reconstruction and $L_0$. On a real model there is no `D_true`, which is why SAE evaluation is an open problem.
:::
:::

:::exercise [medium] A previous-token head
Write `causal_attention(Q, K, beta)` returning the attention matrix $A = \mathrm{softmax}(\beta QK^\top)$ with a causal mask
(position $i$ attends only to $j \le i$). Then write `previous_token_pattern(T, beta=20.0)` that builds one-hot position
queries and shifted keys so that every position $i \ge 1$ attends to $i - 1$, and returns the attention matrix.

```python starter
import numpy as np

def causal_attention(Q, K, beta):
    pass

def previous_token_pattern(T, beta=20.0):
    pass
```

```python tests
import numpy as np
A = causal_attention(np.ones((3, 1)), np.ones((3, 1)), 1.0)
assert np.allclose(A, [[1, 0, 0], [0.5, 0.5, 0], [1/3, 1/3, 1/3]]), "equal scores give uniform attention over allowed positions"
P = previous_token_pattern(10)
assert P.shape == (10, 10) and np.allclose(P.sum(1), 1)
assert np.all(P[1:].argmax(1) == np.arange(9)), "position i should attend to i-1"
assert P[5, 4] > 0.99
assert np.allclose(np.triu(P, 1), 0), "no attention to the future"
```

:::hint
Set masked scores to `-np.inf` before the softmax and subtract the row maximum for stability. For the pattern, take
`Q = np.eye(T)` and `K = np.eye(T, k=1)`: row $j$ of `K` is the one-hot vector for position $j+1$.
:::

:::solution
```python
import numpy as np

def causal_attention(Q, K, beta):
    S = beta * Q @ K.T
    n = len(Q)
    S = np.where(np.tril(np.ones((n, n))) > 0, S, -np.inf)
    A = np.exp(S - S.max(axis=1, keepdims=True))
    return A / A.sum(axis=1, keepdims=True)

def previous_token_pattern(T, beta=20.0):
    return causal_attention(np.eye(T), np.eye(T, k=1), beta)
```
With `K = np.eye(T, k=1)`, key $j$ equals the one-hot of position $j + 1$, so query $i$ scores $\beta$ exactly at $j = i - 1$
and 0 elsewhere. Row 0 has no previous position and attends to itself, which is why the worked example adds a start marker.
In trained models previous-token heads use learned positional embeddings and are less sharp, but the QK logic is the same.
:::
:::

:::exercise [medium] Activation patching on a small network
A network has hidden layer $h = \mathrm{ReLU}(W_1x)$ and output $y = w_2^\top h$. Write `patch_effects(W1, w2, x_clean,
x_corrupt)` returning, for each hidden unit $j$, the normalised effect of patching $h_j$ from the clean run into the
corrupted run.

```python starter
import numpy as np

def patch_effects(W1, w2, x_clean, x_corrupt):
    pass
```

```python tests
import numpy as np
W1 = np.eye(3); w2 = np.array([1.0, 2.0, -1.0])
eff = patch_effects(W1, w2, np.array([1.0, 1.0, 1.0]), np.array([1.0, 0.0, 1.0]))
assert np.allclose(eff, [0, 1, 0]), f"only unit 1 differs, got {eff}"
r = np.random.default_rng(0)
W1 = r.normal(size=(6, 4)); w2 = r.normal(size=6)
xc, xr = r.normal(size=4), r.normal(size=4)
e = patch_effects(W1, w2, xc, xr)
assert e.shape == (6,)
assert abs(e.sum() - 1.0) < 1e-9, "with a linear read-out of h, single-unit effects add up to 1"
```

:::hint
Compute $h$ on both inputs once. For unit $j$, copy the corrupted $h$, overwrite entry $j$ with the clean value, apply the
read-out, and normalise by $y_{\text{clean}} - y_{\text{corrupt}}$.
:::

:::solution
```python
import numpy as np

def patch_effects(W1, w2, x_clean, x_corrupt):
    hc = np.maximum(W1 @ x_clean, 0)
    hr = np.maximum(W1 @ x_corrupt, 0)
    yc, yr = w2 @ hc, w2 @ hr
    eff = np.empty(len(hc))
    for j in range(len(hc)):
        h = hr.copy(); h[j] = hc[j]
        eff[j] = (w2 @ h - yr) / (yc - yr)
    return eff
```
Because the read-out after $h$ is linear, $y_{\text{patched}} - y_{\text{corrupt}} = w_{2,j}(h^c_j - h^r_j)$, and these terms
sum to $y_c - y_r$, so the normalised effects add to exactly 1. In a deeper network with nonlinearities after the patched
layer they do not: two components can each have effect 0 alone and 1 together (**redundancy**), or each have effect 1 alone
(**backup** mechanisms, found in the IOI circuit). This is why single-component patching can miss parts of a circuit.
:::
:::

:::exercise [hard] Superposition as a function of sparsity
Write `train_toy(S, steps=3000, seed=0)` for the toy model of superposition ($n = 5$, $m = 2$, importances $0.9^i$, batch 512,
Adam with learning rate 0.01) and `n_represented(W)` counting columns with norm above 0.5. The dense model must represent 2
features and the very sparse one all 5.

```python starter
import numpy as np

def train_toy(S, steps=3000, seed=0):
    rng = np.random.default_rng(seed)
    n, m, B, lr = 5, 2, 512, 0.01
    W = rng.normal(0, 0.3, (m, n)); b = np.zeros(n)
    imp = 0.9 ** np.arange(n)
    # your training loop here
    return W, b

def n_represented(W):
    pass
```

```python tests
import numpy as np
W, b = train_toy(0.0)
assert n_represented(W) == 2, f"dense features: expected 2, got {n_represented(W)}"
W, b = train_toy(0.95)
assert n_represented(W) == 5, f"very sparse features: expected 5, got {n_represented(W)}"
assert np.all(b < 0), "in superposition the biases go negative to filter interference"
```

:::hint
Forward: `H = X @ W.T`, `Z = H @ W + b`, `Y = relu(Z)`. Backward from `dZ = 2 * imp * (Y - X) / B * (Z > 0)`: the
gradient of $W$ has a decoder term `H.T @ dZ` and an encoder term `(dZ @ W.T).T @ X`; the bias gradient is `dZ.sum(0)`.
Use bias-corrected Adam as in the worked example.
:::

:::solution
```python
import numpy as np

def train_toy(S, steps=3000, seed=0):
    rng = np.random.default_rng(seed)
    n, m, B, lr = 5, 2, 512, 0.01
    W = rng.normal(0, 0.3, (m, n)); b = np.zeros(n)
    imp = 0.9 ** np.arange(n)
    mW, vW, mb, vb = np.zeros_like(W), np.zeros_like(W), np.zeros_like(b), np.zeros_like(b)
    for t in range(1, steps + 1):
        X = rng.uniform(0, 1, (B, n)) * (rng.uniform(size=(B, n)) > S)
        H = X @ W.T; Z = H @ W + b; Y = np.maximum(Z, 0)
        dZ = 2 * imp * (Y - X) / B * (Z > 0)
        gW = H.T @ dZ + (dZ @ W.T).T @ X
        gb = dZ.sum(0)
        mW = 0.9 * mW + 0.1 * gW; vW = 0.999 * vW + 0.001 * gW ** 2
        mb = 0.9 * mb + 0.1 * gb; vb = 0.999 * vb + 0.001 * gb ** 2
        W = W - lr * (mW / (1 - 0.9 ** t)) / (np.sqrt(vW / (1 - 0.999 ** t)) + 1e-8)
        b = b - lr * (mb / (1 - 0.9 ** t)) / (np.sqrt(vb / (1 - 0.999 ** t)) + 1e-8)
    return W, b

def n_represented(W):
    return int((np.linalg.norm(W, axis=0) > 0.5).sum())
```
Because $W$ is tied (used to encode and to decode), its gradient is the sum of two paths. With dense inputs any overlap
between features costs on almost every example, so the optimum is PCA-like: the 2 most important features, orthogonal. With
95% sparsity overlap is rarely paid, and the model packs all 5 into a pentagon with negative biases so that the small
positive leaks from other features are cut off by the ReLU. You have reproduced the central phenomenon of Elhage et al. (2022)
in about 20 lines.
:::
:::

:::exercise [hard] Recovering planted features with an SAE
Using `make_data` from the lesson (32 true features in 16 dimensions), write `fit_sae(A, l1, steps=3000)` returning the
decoder matrix (rows = learned directions) and `sae_report(A, D, l1)` returning `(mmcs, l0)`. Show that a strong penalty
recovers the dictionary while no penalty does not.

```python starter
import numpy as np

def make_data(n_feat=32, d=16, N=20000, p=0.05, seed=0):
    rng = np.random.default_rng(seed)
    D = rng.normal(size=(n_feat, d)); D /= np.linalg.norm(D, axis=1, keepdims=True)
    C = rng.uniform(0.5, 1.5, (N, n_feat)) * (rng.uniform(size=(N, n_feat)) < p)
    return C @ D, D

def fit_sae(A, l1, steps=3000, k=48, B=256, lr=3e-3, seed=1):
    pass

def sae_report(A, D, l1):
    pass
```

```python tests
import numpy as np
A, D = make_data()
m_strong, l0_strong = sae_report(A, D, 0.3)
m_none, l0_none = sae_report(A, D, 0.0)
assert m_strong > 0.9, f"a strong penalty should recover the features: MMCS {m_strong:.3f}"
assert m_none < 0.8, f"without a penalty the directions should not match: MMCS {m_none:.3f}"
assert l0_strong < l0_none, "the penalty makes codes sparser"
```

:::hint
Return the encoder and biases as well as the decoder from your training function, or recompute codes inside `fit_sae` and
store them. The encoder gradient is `(X - bd).T @ dZ` with `dZ = (dXh @ Wd.T + l1 * (F > 0) / B) * (Zp > 0)`; renormalise the
decoder rows after each step.
:::

:::solution
```python
import numpy as np

def make_data(n_feat=32, d=16, N=20000, p=0.05, seed=0):
    rng = np.random.default_rng(seed)
    D = rng.normal(size=(n_feat, d)); D /= np.linalg.norm(D, axis=1, keepdims=True)
    C = rng.uniform(0.5, 1.5, (N, n_feat)) * (rng.uniform(size=(N, n_feat)) < p)
    return C @ D, D

def _train(A, l1, steps, k, B, lr, seed):
    rng = np.random.default_rng(seed); N, d = A.shape
    We = rng.normal(0, 0.3, (d, k)); be = np.zeros(k)
    Wd = We.T / np.linalg.norm(We.T, axis=1, keepdims=True); bd = np.zeros(d)
    params = [We, be, Wd, bd]
    mom = [np.zeros_like(p) for p in params]; var = [np.zeros_like(p) for p in params]
    for s in range(1, steps + 1):
        X = A[rng.integers(0, N, B)]
        Zp = (X - bd) @ We + be; F = np.maximum(Zp, 0)
        dXh = 2 * (F @ Wd + bd - X) / B
        dZ = (dXh @ Wd.T + l1 * (F > 0) / B) * (Zp > 0)
        grads = [(X - bd).T @ dZ, dZ.sum(0), F.T @ dXh, dXh.sum(0) - (dZ @ We.T).sum(0)]
        for i, (p, g) in enumerate(zip(params, grads)):
            mom[i] = 0.9 * mom[i] + 0.1 * g; var[i] = 0.999 * var[i] + 0.001 * g * g
            p -= lr * (mom[i] / (1 - 0.9 ** s)) / (np.sqrt(var[i] / (1 - 0.999 ** s)) + 1e-8)
        Wd /= np.linalg.norm(Wd, axis=1, keepdims=True)
    return We, be, Wd, bd

def fit_sae(A, l1, steps=3000, k=48, B=256, lr=3e-3, seed=1):
    return _train(A, l1, steps, k, B, lr, seed)[2]

def sae_report(A, D, l1):
    We, be, Wd, bd = _train(A, l1, 3000, 48, 256, 3e-3, 1)
    F = np.maximum((A - bd) @ We + be, 0)
    a = D / np.linalg.norm(D, axis=1, keepdims=True)
    mm = float(np.abs(a @ Wd.T).max(axis=1).mean())
    return mm, float((F > 0).sum(axis=1).mean())
```
Without a penalty there are infinitely many perfect reconstructions (48 latents for 16 dimensions), and gradient descent
finds one with dense codes whose directions have nothing to do with the planted ones. The $\ell_1$ penalty selects the
sparsest explanation, and because the data really are sparse combinations of 32 directions, the sparsest explanation is the
true dictionary. On real models there is no guarantee that a sparse explanation exists or is unique, which is the deepest
reason SAE results need causal checks.
:::
:::

:::summary
- Mechanistic interpretability reverse-engineers networks into **features** (directions, by the **linear representation
  hypothesis**) and **circuits** (algorithms built from components).
- **Superposition**: sparse features are packed into fewer dimensions as nearly orthogonal directions (antipodal pairs,
  pentagons), making neurons **polysemantic**; reproduced exactly in the toy model.
- **Sparse autoencoders** recover feature dictionaries by trading reconstruction against sparsity; evaluate with
  reconstruction, $L_0$ and (with ground truth) MMCS. Splitting, absorption and the faithfulness gap are open issues.
- The **induction head** (previous-token head plus matching head) is the canonical circuit; it forms in a phase change and
  supports in-context copying.
- Claims must be **causal**: use mean or resample ablation, activation and path patching with a normalised metric, and
  probes with control tasks plus interventions.
- Established: toy superposition, induction heads, a few complete circuits. Open: evaluating dictionaries, automated circuit
  discovery at scale, nonlinear features, safety audits.
:::
