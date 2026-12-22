---
title: "Deep learning in practice with PyTorch"
minutes: 100
objectives:
  - "Map the autograd engine, layers and optimisers you built onto PyTorch's tensors, modules and optimisers"
  - "Write a correct PyTorch training and evaluation loop, including train and eval modes"
  - "Regularise networks with weight decay (and know why AdamW decouples it), dropout, early stopping and data augmentation"
  - "Follow a systematic recipe to debug training, and recognise the classic PyTorch bugs"
  - "Use pretrained models, GPUs, mixed precision and checkpoints sensibly"
---

You have now written, by hand, everything a deep-learning library does: an autograd engine, layers with backward passes,
initialisation, normalisation, optimisers, convolutions, recurrent cells and attention. Each new model cost you a hundred careful
lines and a gradient check. Professionals do not work that way; they write the forward pass and let a library do the rest,
on a GPU, with tested implementations of every layer. The most widely used such library in research is **PyTorch** (first
released in 2016). This lesson maps what you built onto PyTorch, so nothing in it is magic, and then turns to what separates a
model that works from one that almost works: regularisation, a disciplined debugging recipe, and the practical details of
running real experiments. PyTorch cannot run inside this page, so its code appears in plain boxes with output from a real
run; every runnable box re-creates the same idea in NumPy, so you can experiment.

## Tensors and autograd: your engine, industrial strength

A PyTorch **tensor** is a NumPy-like array that can live on a GPU and can record the operations applied to it. Mark a tensor
with `requires_grad=True` and PyTorch builds the computational graph as you compute, exactly like your `Value` and `Tensor`
classes; `loss.backward()` runs reverse mode and fills each leaf's `.grad`. Here is lesson 2's hand-worked neuron:

```python
import torch

x = torch.tensor([1.0, 2.0])
w = torch.tensor([0.5, -1.0], requires_grad=True)
b = torch.tensor(0.5, requires_grad=True)
L = (torch.tanh(w @ x + b) - 1.0) ** 2
L.backward()
print(L)
print(w.grad, b.grad)
```

```text
tensor(3.1032, grad_fn=<PowBackward0>)
tensor([-1.4797, -2.9593]) tensor(-1.4797)
```

The same numbers as your hand computation and your engine. The correspondence is direct:

| You built | PyTorch |
|---|---|
| `Value`, `Tensor` with `_backward` closures | `torch.Tensor` with `requires_grad=True`; `grad_fn` is the closure |
| `loss.backward()` with a topological sort | `loss.backward()` |
| `p.grad = 0` before each step | `optimizer.zero_grad()` (gradients accumulate, just like yours) |
| a gradient-free forward pass | `with torch.no_grad():` (no graph is recorded: faster, less memory) |
| cutting the graph in truncated BPTT | `h = h.detach()` |
| your gradient checker | `torch.autograd.gradcheck` (in float64, as you learnt) |

Two habits follow. Wrap evaluation in `torch.no_grad()`, so that no graph is built. And when you log a loss, store
`loss.item()` (a Python number), not `loss` itself, which drags its whole graph along and slowly fills memory.

## Modules, losses, optimisers and the training loop

A layer in PyTorch is an `nn.Module`: an object that owns parameters and defines `forward`. You never write `backward`; autograd
derives it. Modules nest, so a model is a module of modules, and `model.parameters()` collects every parameter for the
optimiser. The essential pieces are the ones you built: `nn.Linear` (He-style initialisation by default), `nn.Conv2d`,
`nn.LSTM`, `nn.MultiheadAttention`, `nn.BatchNorm1d`, `nn.LayerNorm`, `nn.Dropout`, and the optimisers in `torch.optim`
(`SGD` with `momentum=`, `Adam`, `AdamW`) with schedules in `torch.optim.lr_scheduler`.

One loss deserves a warning. `nn.CrossEntropyLoss` takes **raw logits** and integer labels, and applies log-softmax internally
with the log-sum-exp trick, exactly like your fused softmax cross-entropy. Feeding it probabilities (a softmax applied first) is
one of the most common bugs in PyTorch code: it still trains, badly.

Data arrive through a `Dataset` (indexable examples) and a `DataLoader` (batching, shuffling, parallel loading). Here is a complete
script that trains an MLP on **MNIST**, the classic data set of 70,000 handwritten digits of $28 \times 28$ pixels (60,000 for
training, 10,000 for testing), using the `torchvision` package to download it:

```python
import torch
from torch import nn
from torch.utils.data import DataLoader
from torchvision import datasets, transforms

torch.manual_seed(0)
device = "cuda" if torch.cuda.is_available() else "cpu"
train = datasets.MNIST("data", train=True, download=True, transform=transforms.ToTensor())
test = datasets.MNIST("data", train=False, download=True, transform=transforms.ToTensor())
train_dl = DataLoader(train, batch_size=64, shuffle=True)
test_dl = DataLoader(test, batch_size=1000)

model = nn.Sequential(nn.Flatten(), nn.Linear(784, 256), nn.ReLU(), nn.Dropout(0.2),
                      nn.Linear(256, 10)).to(device)
loss_fn = nn.CrossEntropyLoss()                      # expects logits
opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-2)

for epoch in range(3):
    model.train()                                    # dropout on
    total = 0.0
    for X, y in train_dl:
        X, y = X.to(device), y.to(device)
        opt.zero_grad()                              # 1. clear old gradients
        loss = loss_fn(model(X), y)                  # 2. forward
        loss.backward()                              # 3. backward
        opt.step()                                   # 4. update
        total += loss.item() * len(y)
    model.eval()                                     # dropout off, batch norm uses running statistics
    correct = 0
    with torch.no_grad():
        for X, y in test_dl:
            correct += (model(X.to(device)).argmax(1) == y.to(device)).sum().item()
    print(f"epoch {epoch + 1}: train loss {total / len(train):.4f}  test accuracy {correct / len(test):.4f}")
```

```text
epoch 1: train loss 0.2904  test accuracy 0.9581
epoch 2: train loss 0.1322  test accuracy 0.9697
epoch 3: train loss 0.0955  test accuracy 0.9738
```

(Typical output; exact figures vary with the random seed, library version and hardware.) Read the loop as the four steps of
lesson 2, plus two mode switches: `model.train()` before training and `model.eval()` before evaluating, because dropout and batch
norm behave differently in the two modes (lesson 3).

:::example The same loop, in NumPy
**Problem.** Build a miniature PyTorch-style API in NumPy, with `Linear`, `ReLU` and `Sequential` modules that have `forward` and
`backward`, an `AdamW` optimiser over `(parameter, gradient)` pairs, and a training loop of the same shape as the PyTorch one,
and train it on the three-armed spiral.

**Plan.** Each module stores what its backward pass needs during `forward`. `Sequential.backward` calls the layers in reverse.
The loss function returns both the loss and its gradient with respect to the logits.

**Solution.**

```python run
import numpy as np

class Linear:
    def __init__(self, n_in, n_out, rng):
        self.params = [rng.normal(0, np.sqrt(2 / n_in), (n_in, n_out)), np.zeros(n_out)]
        self.grads = [np.zeros((n_in, n_out)), np.zeros(n_out)]
    def forward(self, X, train=True):
        self.X = X
        return X @ self.params[0] + self.params[1]
    def backward(self, dY):
        self.grads[0][...] = self.X.T @ dY            # assign (our loop needs no zero_grad)
        self.grads[1][...] = dY.sum(0)
        return dY @ self.params[0].T

class ReLU:
    params, grads = [], []
    def forward(self, X, train=True):
        self.mask = X > 0
        return X * self.mask
    def backward(self, dY):
        return dY * self.mask

class Sequential:
    def __init__(self, *layers): self.layers = layers
    def forward(self, X, train=True):
        for layer in self.layers:
            X = layer.forward(X, train)
        return X
    def backward(self, d):
        for layer in reversed(self.layers):
            d = layer.backward(d)
    def parameters(self):
        return [(p, g) for layer in self.layers for p, g in zip(layer.params, layer.grads)]

def cross_entropy(Z, y):                              # takes logits, like nn.CrossEntropyLoss
    m = Z.max(1, keepdims=True); E = np.exp(Z - m); P = E / E.sum(1, keepdims=True); n = len(y)
    loss = np.mean(m[:, 0] + np.log(E.sum(1)) - Z[np.arange(n), y])
    P[np.arange(n), y] -= 1
    return loss, P / n

class AdamW:
    def __init__(self, params, lr=1e-3, weight_decay=0.0, b1=0.9, b2=0.999, eps=1e-8):
        self.pg, self.lr, self.wd, self.b1, self.b2, self.eps, self.t = params, lr, weight_decay, b1, b2, eps, 0
        self.m = [np.zeros_like(p) for p, _ in params]; self.v = [np.zeros_like(p) for p, _ in params]
    def step(self):
        self.t += 1
        for (p, g), m, v in zip(self.pg, self.m, self.v):
            m *= self.b1; m += (1 - self.b1) * g
            v *= self.b2; v += (1 - self.b2) * g * g
            m_hat, v_hat = m / (1 - self.b1 ** self.t), v / (1 - self.b2 ** self.t)
            p -= self.lr * (m_hat / (np.sqrt(v_hat) + self.eps) + self.wd * p)   # decoupled decay

def spiral(n_per, seed, K=3, noise=0.2):
    rng = np.random.default_rng(seed); X, y = [], []
    for k in range(K):
        r = np.linspace(0.05, 1, n_per); t = np.linspace(4 * k, 4 * (k + 1), n_per) + rng.normal(0, noise, n_per)
        X.append(np.column_stack([r * np.sin(t), r * np.cos(t)])); y += [k] * n_per
    return np.vstack(X), np.array(y)

Xtr, ytr = spiral(100, seed=0); Xte, yte = spiral(100, seed=1)
rng = np.random.default_rng(0)
model = Sequential(Linear(2, 64, rng), ReLU(), Linear(64, 64, rng), ReLU(), Linear(64, 3, rng))
opt = AdamW(model.parameters(), lr=1e-2, weight_decay=1e-4)
for epoch in range(1, 41):
    perm = rng.permutation(len(ytr)); total = 0.0
    for s in range(0, len(ytr), 32):
        idx = perm[s:s + 32]
        loss, dlogits = cross_entropy(model.forward(Xtr[idx], train=True), ytr[idx])   # forward
        model.backward(dlogits)                                                       # backward
        opt.step()                                                                    # update
        total += loss * len(idx)
    if epoch % 10 == 0:
        acc = np.mean(model.forward(Xte, train=False).argmax(1) == yte)
        print(f"epoch {epoch}: train loss {total / len(ytr):.4f}  test accuracy {acc:.3f}")
```

1. `Linear.backward` is lesson 2's three formulas; `ReLU` caches its mask; `Sequential` chains them in reverse.
2. The loop has the same four steps as the PyTorch one. Our layers *assign* their gradients, so no `zero_grad` is needed;
   PyTorch *accumulates*, which is why it is.

**Check.** The spiral is learned in a fraction of a second, as in lesson 2. If you can write this, you understand what every line
of the PyTorch script does; the library adds GPUs, hundreds of tested layers and automatic backward passes.
:::

## Regularisation

A network with more parameters than training examples can memorise its training set, labels noise and all. ai-201's lesson on
generalisation applies with full force, and deep learning has its own toolkit.

**Weight decay.** Adding $\frac\lambda2\lVert\boldsymbol\theta\rVert^2$ to the loss (an **L2 penalty**) adds $\lambda\boldsymbol\theta$ to
the gradient, so plain SGD shrinks every weight by a factor $1 - \eta\lambda$ per step: **weight decay**. With Adam the two are no
longer the same. The penalty's gradient $\lambda\boldsymbol\theta$ is divided by $\sqrt{\hat{\mathbf{v}}}$ like any other gradient, so
weights with large gradients are barely decayed and weights with tiny gradients are decayed enormously. **AdamW** (Loshchilov and
Hutter, 2019) **decouples** the decay from the adaptive step: $\boldsymbol\theta \leftarrow \boldsymbol\theta - \eta\big(\hat{\mathbf{m}}/(\sqrt{\hat{\mathbf{v}}} + \epsilon) + \lambda\boldsymbol\theta\big)$,
which is what `AdamW` above does and what you should use with Adam-style optimisers.

**Dropout** (Srivastava, Hinton and colleagues, 2014) sets each hidden activation to zero with probability $p$ during training, a
fresh random choice for every example and step. A unit cannot rely on any particular other unit being present, which discourages
fragile co-adaptations; training effectively averages an exponential number of thinned networks that share weights. To keep the
expected activation unchanged, the surviving activations are divided by $1 - p$ (**inverted dropout**), so at test time the layer
does nothing at all. Typical rates are 0.1 to 0.5.

**Early stopping.** Training loss keeps falling while validation loss eventually turns up. Evaluate on the validation set every
epoch, keep a copy of the weights with the best validation score, and stop when it has not improved for a number of epochs
(the **patience**). It costs nothing and is almost always worth doing.

**Data augmentation** creates new training examples by transformations that keep the label: random crops, flips, small rotations
and colour changes for images; noise and time shifts for audio. It encodes invariances you know about, and for vision it is often
the single most effective regulariser. Apply it only to the training set. Related tricks include **label smoothing** (training
against targets of $1 - \varepsilon$ for the true class and $\varepsilon/K$ spread over all classes, which discourages overconfident
logits) and the normalisation layers of lesson 3, which regularise mildly as a side effect.

:::example Taming an overfitting network
**Problem.** Eighty noisy training points from two interleaved half-moons, with 10% of labels flipped, are fitted by a
$2$-$100$-$100$-$2$ ReLU network, a model with over 10,000 parameters. Compare no regularisation, AdamW weight decay, dropout
with $p = 0.5$, and early stopping (on a separate validation set of 500 points), each for 600 full-batch steps, and measure accuracy
on 2,000 fresh test points.

**Plan.** Reuse the mini-framework, adding a `Dropout` module whose `forward` draws a mask in training mode and does nothing in
evaluation mode. For early stopping, evaluate every 10 steps and keep a copy of the best weights.

**Solution.**

```python run
import numpy as np

class Linear:
    def __init__(self, n_in, n_out, rng):
        self.params = [rng.normal(0, np.sqrt(2 / n_in), (n_in, n_out)), np.zeros(n_out)]
        self.grads = [np.zeros((n_in, n_out)), np.zeros(n_out)]
    def forward(self, X, train): self.X = X; return X @ self.params[0] + self.params[1]
    def backward(self, dY):
        self.grads[0][...] = self.X.T @ dY; self.grads[1][...] = dY.sum(0); return dY @ self.params[0].T

class ReLU:
    params, grads = [], []
    def forward(self, X, train): self.mask = X > 0; return X * self.mask
    def backward(self, dY): return dY * self.mask

class Dropout:
    params, grads = [], []
    def __init__(self, p, rng): self.p, self.rng = p, rng
    def forward(self, X, train):
        if not train or self.p == 0:
            self.mask = 1.0; return X
        self.mask = (self.rng.random(X.shape) >= self.p) / (1 - self.p)     # inverted dropout
        return X * self.mask
    def backward(self, dY): return dY * self.mask

class Sequential:
    def __init__(self, *layers): self.layers = layers
    def forward(self, X, train=True):
        for layer in self.layers: X = layer.forward(X, train)
        return X
    def backward(self, d):
        for layer in reversed(self.layers): d = layer.backward(d)
    def parameters(self): return [(p, g) for l in self.layers for p, g in zip(l.params, l.grads)]

def cross_entropy(Z, y):
    m = Z.max(1, keepdims=True); E = np.exp(Z - m); P = E / E.sum(1, keepdims=True); n = len(y)
    loss = np.mean(m[:, 0] + np.log(E.sum(1)) - Z[np.arange(n), y]); P[np.arange(n), y] -= 1
    return loss, P / n

class AdamW:
    def __init__(self, params, lr, weight_decay=0.0):
        self.pg, self.lr, self.wd, self.t = params, lr, weight_decay, 0
        self.m = [np.zeros_like(p) for p, _ in params]; self.v = [np.zeros_like(p) for p, _ in params]
    def step(self):
        self.t += 1
        for (p, g), m, v in zip(self.pg, self.m, self.v):
            m *= 0.9; m += 0.1 * g; v *= 0.999; v += 0.001 * g * g
            p -= self.lr * ((m / (1 - 0.9 ** self.t)) / (np.sqrt(v / (1 - 0.999 ** self.t)) + 1e-8) + self.wd * p)

def moons(n, rng, noise=0.25, flip=0.1):
    y = rng.integers(0, 2, n); t = rng.uniform(0, np.pi, n)
    X = np.where(y[:, None] == 0, np.c_[np.cos(t), np.sin(t)], np.c_[1 - np.cos(t), 0.5 - np.sin(t)])
    X = X + rng.normal(0, noise, (n, 2))
    return X, np.where(rng.random(n) < flip, 1 - y, y)              # 10% of labels flipped

rng = np.random.default_rng(0)
Xtr, ytr = moons(80, rng); Xva, yva = moons(500, rng); Xte, yte = moons(2000, rng)
accuracy = lambda model, X, y: np.mean(model.forward(X, train=False).argmax(1) == y)

for name, p_drop, wd, early in [("no regularisation", 0.0, 0.0, False), ("weight decay 3.0", 0.0, 3.0, False),
                                ("dropout 0.5", 0.5, 0.0, False), ("early stopping", 0.0, 0.0, True)]:
    r = np.random.default_rng(1)                                         # same initialisation for all four
    model = Sequential(Linear(2, 100, r), ReLU(), Dropout(p_drop, r),
                       Linear(100, 100, r), ReLU(), Dropout(p_drop, r), Linear(100, 2, r))
    opt = AdamW(model.parameters(), lr=3e-3, weight_decay=wd)
    best_acc, best_step, best_weights = -1, None, None
    for step in range(1, 601):
        loss, d = cross_entropy(model.forward(Xtr, train=True), ytr)
        model.backward(d); opt.step()
        if early and step % 10 == 0:
            va = accuracy(model, Xva, yva)
            if va > best_acc:
                best_acc, best_step, best_weights = va, step, [p.copy() for p, _ in model.parameters()]
    if early:                                                            # restore the best checkpoint
        for (p, _), saved in zip(model.parameters(), best_weights):
            p[...] = saved
    note = f"  (best step {best_step})" if early else ""
    print(f"{name:18s} train {accuracy(model, Xtr, ytr):.3f}   test {accuracy(model, Xte, yte):.3f}{note}")
```

1. Without regularisation the network reaches 100% training accuracy, which means it has fitted the flipped labels too.
2. Each regulariser gives up training accuracy and gains test accuracy; early stopping finds that the best validation score came
   very early, after about 60 steps.

**Check.** The best achievable test accuracy here is below 90%, because 10% of test labels are flipped too, so a regularised
85% would be close to perfect. Our improvements are 1 to 3 points on 2,000 test points, where one standard error is about
$\sqrt{0.8 \cdot 0.2/2000} \approx 0.009$: real, but modest, and from a single seed. Rerun with other seeds before trusting the
ordering of the regularisers (ai-201's lesson on honest evaluation). The weight-decay value looks large because we take only 600
steps; what matters is the product $\eta\lambda$ times the number of steps.
:::

## A recipe for training, and the classic bugs

Neural-network bugs rarely crash. A wrong sign or a missing mode switch gives a model that trains to 92% instead of 98%, and
nothing tells you. The defence is a slow, staged process, popularised by Andrej Karpathy's 2019 essay "A Recipe for Training
Neural Networks":

1. **Look at the data.** Print and plot examples with their labels; check the label distribution, duplicates and leakage
   between splits.
2. **Set up the evaluation and a dumb baseline first** (majority class, logistic regression), and fix all random seeds.
3. **Check the initial loss** (about $\log K$ for $K$ balanced classes) and that the untrained predictions are sensible.
4. **Overfit one small batch** to nearly zero loss. If you cannot, there is a bug in the model, loss or loop.
5. **Then train the real model**, starting from a known-good architecture and optimiser (AdamW, $\eta \approx 3 \times 10^{-4}$ to
   $10^{-3}$), and look at the training and validation curves together.
6. **Regularise** only once you can overfit: more data or augmentation first, then weight decay, dropout and early stopping.
7. **Tune** the learning rate (and schedule) above all; then width, depth and batch size. Use random search over log-scaled
   ranges rather than grids.

The bugs that this process catches most often in PyTorch code:

| Bug | Symptom | Fix |
|---|---|---|
| no `opt.zero_grad()` | gradients grow across steps; erratic training | zero before each `backward()` |
| softmax before `nn.CrossEntropyLoss` | trains slowly, plateaus | pass raw logits |
| forgetting `model.eval()` | test accuracy varies between runs or with batch size | `model.eval()` and `torch.no_grad()` for evaluation, `model.train()` after |
| `history.append(loss)` | memory grows every step | `loss.item()` |
| target shape `(N, 1)` with `nn.MSELoss` on output `(N,)` | silently broadcasts to `(N, N)` | make shapes equal; print them |
| labels as floats for `CrossEntropyLoss` | an error, or a different loss (class probabilities) | `y.long()` for class indices |
| tensors on different devices | a runtime error | move model and every batch with `.to(device)` |
| augmentation applied to validation data | noisy, pessimistic validation scores | separate transforms per split |

## Running real experiments

A few practical facts complete the picture.

* **GPUs.** Deep learning is dominated by large matrix products, which GPUs execute tens of times faster than CPUs. In PyTorch,
  `model.to("cuda")` and `X.to("cuda")` move work there; everything in one operation must be on the same device.
* **Mixed precision.** Computing in 16-bit floats (`float16` or `bfloat16`) roughly halves memory and speeds up modern GPUs.
  `torch.autocast` chooses the precision per operation. `float16` has a narrow range (smallest normal number about
  $6 \times 10^{-5}$, largest 65,504), so small gradients underflow to zero; **loss scaling** multiplies the loss by a large factor
  before `backward()` and divides the gradients afterwards. `bfloat16` has the range of `float32` and usually needs no scaling.
* **Reproducibility.** Seed every random generator (`torch.manual_seed`, NumPy, Python), record versions and hyperparameters,
  and expect small differences on GPUs anyway, where some operations are not deterministic.
* **Checkpoints.** Save `model.state_dict()` and `optimizer.state_dict()` (Adam's moment estimates are part of the training
  state) so that a long run can resume and the best model can be restored.
* **Gradient accumulation.** When a batch does not fit in memory, run several smaller micro-batches, add up their gradients,
  and step once: the same update as the large batch, if you weight the pieces correctly (an exercise).
* **Transfer learning.** Rarely train from scratch. A network pretrained on a large data set (a ResNet trained on ImageNet from
  `torchvision.models`, a language model from the Hugging Face Transformers library) already computes excellent general
  features. Replace its final layer with one for your classes and train that (**linear probing**), or train everything with a
  small learning rate (**fine-tuning**). With a few hundred labelled images this usually beats any network trained from scratch.

```python
from torchvision import models

model = models.resnet18(weights="IMAGENET1K_V1")      # pretrained on ImageNet
for p in model.parameters():
    p.requires_grad = False                           # freeze the backbone
model.fc = nn.Linear(model.fc.in_features, 5)         # a new head for 5 classes (trainable)
opt = torch.optim.AdamW(model.fc.parameters(), lr=1e-3)
```

:::warning Common mistakes
1. **Trusting a single number.** One run, one seed and one test score is an anecdote. Report validation curves and, for
   comparisons, several seeds.
2. **Tuning on the test set.** Every decision (architecture, epochs, early-stopping point) is made on validation data; the
   test set is used once.
3. **Regularising before you can overfit.** If the model cannot fit the training set, regularisation makes things worse. Get
   training loss down first.
4. **Using `Adam` with `weight_decay=` and expecting decoupled decay.** In PyTorch, `Adam(weight_decay=...)` adds an L2 term to
   the gradient; `AdamW` decouples it. They are different algorithms.
5. **Dropout at test time** (forgetting `model.eval()`), or dividing by $1 - p$ at test time as well as in training.
6. **Changing many things at once.** When a run goes wrong after five changes you cannot tell which one did it. Change one
   thing, compare, keep notes.
:::

:::quiz Quick check
- q: "Which line must come before `loss.backward()` in each iteration of a standard PyTorch training loop?"
  options: ["`opt.zero_grad()`", "`opt.step()`", "`model.eval()`", "`torch.no_grad()`"]
  answer: A
  solution: |
    1. `backward()` adds into `.grad`, so gradients from the previous step must be cleared first: `opt.zero_grad()`: **A**.
    2. B comes *after* `backward()`, to use the gradients.
    3. C switches dropout and batch norm to evaluation behaviour, wrong during training.
    4. D turns off graph recording, so `backward()` would fail.
- q: "Dropout with $p = 0.25$ is implemented as inverted dropout. A unit's activation is 2.0 and it survives. What value is passed on during training, and what at test time?"
  options: ["$2.0/0.75 \\approx 2.67$ in training, 2.0 at test time", "2.0 in training, $2.0 \\times 0.75 = 1.5$ at test time", "$2.0/0.25 = 8$ in training, 2.0 at test time", "2.0 in both"]
  answer: A
  solution: |
    1. Inverted dropout divides survivors by the keep probability $1 - p = 0.75$, so the expected activation stays 2.0: $2.0/0.75 \approx 2.67$.
    2. At test time the layer does nothing: 2.0. So **A**.
    3. B is the older, non-inverted convention (scale at test time instead); it is equivalent in expectation but is not what was described. C divides by $p$ instead of $1 - p$. D forgets the rescaling, which would make training and test activations differ in scale.
- q: "Why does AdamW apply weight decay separately from the adaptive step, instead of adding $\\lambda\\boldsymbol\\theta$ to the gradient?"
  options: ["Because with Adam a penalty gradient gets divided by $\\sqrt{\\hat{\\mathbf{v}}}$, so weights with large gradients are barely decayed", "Because L2 penalties do not work with neural networks", "To make Adam's first step equal to the learning rate", "Because Adam cannot compute the gradient of a penalty"]
  answer: A
  solution: |
    1. Folding $\lambda\boldsymbol\theta$ into the gradient sends it through Adam's per-parameter normalisation, so the decay a weight receives depends on its gradient history: little for weights with large gradients, a lot for weights with tiny ones.
    2. Decoupling applies the same relative decay $\eta\lambda$ to every weight, as weight decay does in SGD: **A**.
    3. B is false (L2 works fine with SGD). C is unrelated. D is false: the gradient of a penalty is trivial.
- q: "Which of these are sound practices when a new model is not learning? Select all that apply."
  type: multi
  options: ["Check that the initial loss is close to $\\log K$", "Try to overfit a single small batch", "Add dropout and weight decay straight away", "Visualise some inputs with their labels"]
  answer: [A, B, D]
  solution: |
    1. A catches initialisation and loss bugs before any training.
    2. B separates bugs in the model and loop (cannot overfit) from problems of data or capacity.
    3. D catches broken data pipelines, wrong labels and bad preprocessing, the most common cause of all.
    4. C is backwards: regularisation makes fitting harder, so it is for after the model can overfit, not for a model that cannot learn.
:::

## Exercises

:::exercise [easy] Inverted dropout
Write `dropout(X, p, train, rng)` returning `(out, mask)`. In training mode, `mask` holds $0$ for dropped entries and
$1/(1 - p)$ for kept ones (an entry is kept when `rng.random(X.shape) >= p`), and `out = X * mask`. In evaluation mode, or when
`p == 0`, return `X` unchanged and a mask of ones.

```python starter
import numpy as np

def dropout(X, p, train, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
X = np.ones((1000, 100))
out, mask = dropout(X, 0.3, True, rng)
assert abs((out == 0).mean() - 0.3) < 0.01, "about 30% of entries dropped"
assert np.allclose(out[out != 0], 1 / 0.7), "survivors scaled by 1/(1-p)"
assert abs(out.mean() - 1.0) < 0.01, "the expected activation is unchanged"
o2, m2 = dropout(X, 0.3, False, rng)
assert np.array_equal(o2, X) and np.all(m2 == 1), "evaluation mode does nothing"
o3, _ = dropout(X, 0.0, True, rng)
assert np.array_equal(o3, X)
```

:::solution
```python
import numpy as np

def dropout(X, p, train, rng):
    if not train or p == 0:
        return X, np.ones_like(X)
    mask = (rng.random(X.shape) >= p) / (1 - p)
    return X * mask, mask
```
The backward pass is `dY * mask`, reusing the same mask, so the mask must be returned (or stored by the layer). Scaling during
training rather than at test time means the deployed model needs no special case at all.
:::
:::

:::exercise [easy] Label smoothing
Write `smooth_targets(y, K, eps)` returning an `(n, K)` array of target distributions: $1 - \varepsilon + \varepsilon/K$ on the true
class and $\varepsilon/K$ on every other class. Then write `smoothed_cross_entropy(Z, y, eps)`, the mean over rows of
$-\sum_k T_{ik}\log\operatorname{softmax}(\mathbf{z}_i)_k$, computed stably.

```python starter
import numpy as np

def smooth_targets(y, K, eps):
    pass

def smoothed_cross_entropy(Z, y, eps):
    pass
```

```python tests
import numpy as np
T = smooth_targets(np.array([0, 2]), 4, 0.1)
assert np.allclose(T, [[0.925, 0.025, 0.025, 0.025], [0.025, 0.025, 0.925, 0.025]])
assert np.allclose(T.sum(1), 1)
Z = np.array([[2.0, 0.5, -1.0], [1e4, 0.0, 0.0]])
plain = np.mean(np.log(np.exp(Z[:1] - Z[:1].max()).sum()) + Z[:1].max() - Z[0, 0])
assert np.isclose(smoothed_cross_entropy(Z[:1], np.array([0]), 0.0), plain), "eps = 0 is ordinary cross-entropy"
assert np.isfinite(smoothed_cross_entropy(Z, np.array([0, 0]), 0.1))
big = np.array([[50.0, 0.0, 0.0]]); small = np.array([[3.0, 0.0, 0.0]])
assert smoothed_cross_entropy(big, np.array([0]), 0.1) > smoothed_cross_entropy(small, np.array([0]), 0.1), "smoothing penalises overconfidence"
```

:::hint
`np.eye(K)[y]` gives one-hot rows. For the loss, compute log-softmax as `Z - logsumexp(Z)` row by row with the max trick, then
`-(T * logp).sum(1).mean()`.
:::

:::solution
```python
import numpy as np

def smooth_targets(y, K, eps):
    return (1 - eps) * np.eye(K)[y] + eps / K

def smoothed_cross_entropy(Z, y, eps):
    m = Z.max(axis=1, keepdims=True)
    logp = Z - (m + np.log(np.exp(Z - m).sum(axis=1, keepdims=True)))
    T = smooth_targets(y, Z.shape[1], eps)
    return -(T * logp).sum(axis=1).mean()
```
With hard targets the loss keeps falling as the correct logit grows without bound; with smoothed targets the optimum has finite
logits, because the small target mass on the other classes punishes giving them near-zero probability. The last test shows it:
a logit gap of 50 now costs more than a gap of 3.
:::
:::

:::exercise [medium] AdamW versus Adam with an L2 penalty
Write `adam_l2_step(w, g, m, v, t, lr, lam)` (add `lam * w` to the gradient, then a standard Adam step) and
`adamw_step(w, g, m, v, t, lr, lam)` (a standard Adam step on `g`, then subtract `lr * lam * w` using the old `w`). Both return
`(w, m, v)` and use $\beta_1 = 0.9$, $\beta_2 = 0.999$, $\epsilon = 10^{-8}$.

```python starter
import numpy as np

def adam_l2_step(w, g, m, v, t, lr, lam):
    pass

def adamw_step(w, g, m, v, t, lr, lam):
    pass
```

```python tests
import numpy as np
w0 = np.array([10.0, 0.001])
z = np.zeros(2)
w1, _, _ = adamw_step(w0, z, z, z, 1, 0.01, 0.1)
assert np.allclose(w1, w0 * (1 - 0.01 * 0.1)), "with zero gradient AdamW shrinks every weight by the same factor"
w2, _, _ = adam_l2_step(w0, z, z, z, 1, 0.01, 0.1)
assert np.allclose(w2, w0 - 0.01, atol=1e-6), "with Adam + L2 each weight moves by about lr, whatever its size"
g = np.array([0.5, -2.0]); m = np.array([0.1, 0.2]); v = np.array([0.01, 0.3])
wa, ma, va = adamw_step(w0, g, m, v, 5, 0.01, 0.0)
wb, mb, vb = adam_l2_step(w0, g, m, v, 5, 0.01, 0.0)
assert np.allclose(wa, wb) and np.allclose(ma, mb) and np.allclose(va, vb), "with lam = 0 both are plain Adam"
```

:::hint
Write a helper `adam(w, g, m, v, t, lr)` returning `(w_new, m, v)`. Then `adam_l2_step` calls it with `g + lam * w`, and
`adamw_step` calls it with `g` and subtracts `lr * lam * w` from the result.
:::

:::solution
```python
import numpy as np

def _adam(w, g, m, v, t, lr, b1=0.9, b2=0.999, eps=1e-8):
    m = b1 * m + (1 - b1) * g
    v = b2 * v + (1 - b2) * g ** 2
    step = (m / (1 - b1 ** t)) / (np.sqrt(v / (1 - b2 ** t)) + eps)
    return w - lr * step, m, v

def adam_l2_step(w, g, m, v, t, lr, lam):
    return _adam(w, g + lam * w, m, v, t, lr)

def adamw_step(w, g, m, v, t, lr, lam):
    w_new, m, v = _adam(w, g, m, v, t, lr)
    return w_new - lr * lam * w, m, v
```
The first two tests expose the difference. AdamW shrinks the weight of size 10 and the weight of size 0.001 by the same
relative amount, which is what decay is meant to do. Adam with an L2 term normalises the penalty's gradient like any gradient,
so on the first step both weights move by about `lr`: the tiny weight is driven through zero while the large one is barely
touched.
:::
:::

:::exercise [medium] Gradient accumulation
`grad_fn(Xb, yb)` returns the gradient of the **mean** loss over a micro-batch. Write `accumulated_grad(grad_fn, X, y, micro)`
that splits the batch into consecutive micro-batches of size `micro` (the last may be smaller) and returns the gradient of the
mean loss over the *whole* batch, without ever calling `grad_fn` on more than `micro` examples.

```python starter
import numpy as np

def accumulated_grad(grad_fn, X, y, micro):
    pass
```

```python tests
import numpy as np
from scipy.special import expit
rng = np.random.default_rng(0)
X, w = rng.normal(size=(10, 3)), rng.normal(size=3)
y = (rng.random(10) < 0.5).astype(float)
calls = []
def grad_fn(Xb, yb):
    calls.append(len(yb))
    return Xb.T @ (expit(Xb @ w) - yb) / len(yb)
full = X.T @ (expit(X @ w) - y) / 10
g = accumulated_grad(grad_fn, X, y, 4)
assert calls == [4, 4, 2], f"micro-batches of 4, 4 and 2 expected, got {calls}"
assert np.allclose(g, full), "must equal the full-batch gradient even though the last piece is smaller"
calls.clear(); assert np.allclose(accumulated_grad(grad_fn, X, y, 10), full) and calls == [10]
calls.clear(); assert np.allclose(accumulated_grad(grad_fn, X, y, 1), full) and len(calls) == 10
```

:::hint
Each micro-batch's gradient is a mean over its own examples. Multiply it by the micro-batch's size to get a sum, add the sums,
and divide by the total number of examples at the end. Dividing by the number of micro-batches is only correct when they all
have the same size.
:::

:::solution
```python
import numpy as np

def accumulated_grad(grad_fn, X, y, micro):
    total = None
    for s in range(0, len(y), micro):
        Xb, yb = X[s:s + micro], y[s:s + micro]
        g = grad_fn(Xb, yb) * len(yb)            # mean -> sum over the micro-batch
        total = g if total is None else total + g
    return total / len(y)
```
In PyTorch the same thing is done by calling `backward()` on each micro-batch's loss scaled by `len(yb) / len(y)` without zeroing
the gradients in between (they accumulate), then stepping once. The common shortcut of dividing every micro-batch loss by the
number of micro-batches over-weights the examples in a smaller final micro-batch, a small but real bias.
:::
:::

:::exercise [medium] Spot the bugs
This PyTorch training script runs without errors but trains poorly and gives unreliable validation numbers. Find four bugs, say
what each one does, and write the corrected loop.

```python
model = Net()
opt = torch.optim.Adam(model.parameters(), lr=1e-3)
loss_fn = nn.CrossEntropyLoss()
history = []
for epoch in range(20):
    for X, y in train_dl:
        logits = model(X)
        loss = loss_fn(torch.softmax(logits, dim=1), y)
        loss.backward()
        opt.step()
        history.append(loss)
    val_acc = evaluate(model, val_dl)          # evaluate runs the model on every validation batch
    print(epoch, val_acc)
```

:::hint
Look for: something that accumulates when it should be cleared, something applied twice, something that keeps memory alive,
and a mode that never changes even though the model may contain dropout or batch norm.
:::

:::solution
1. **No `opt.zero_grad()`.** Gradients accumulate across steps, so each update uses the sum of all previous gradients: huge,
   stale steps.
2. **Softmax before `CrossEntropyLoss`.** The loss applies log-softmax itself; applying softmax first squashes the logits into
   $(0, 1)$, so the loss can never get close to 0 and the gradients become tiny. Pass the logits.
3. **`history.append(loss)`.** Each stored loss keeps its computation graph alive, so memory grows every step. Store
   `loss.item()`.
4. **No `model.eval()` / `torch.no_grad()` during validation, and no `model.train()` afterwards.** Dropout stays active and batch
   norm uses batch statistics (and even updates its running averages) on validation data, so validation numbers are noisy and
   pessimistic; and building graphs during evaluation wastes memory.

```python
for epoch in range(20):
    model.train()
    for X, y in train_dl:
        opt.zero_grad()
        loss = loss_fn(model(X), y)
        loss.backward()
        opt.step()
        history.append(loss.item())
    model.eval()
    with torch.no_grad():
        val_acc = evaluate(model, val_dl)
    print(epoch, val_acc)
```
Every one of these bugs leaves a model that still learns something, which is why they survive. The single-batch overfitting test
catches the first two immediately: with either bug, the loss on one batch will not go to zero.
:::
:::

:::exercise [hard] Early stopping with checkpoints
Using the mini-framework below (given in the starter), write `fit(model, opt, Xtr, ytr, Xva, yva, max_epochs, patience)` that
trains full-batch for up to `max_epochs` epochs (one forward, backward and `opt.step()` per epoch), computes the validation loss
after every epoch, keeps a copy of the parameters with the lowest validation loss so far, stops when the validation loss has not
improved for `patience` consecutive epochs, restores the best parameters, and returns the list of validation losses (one per
epoch run).

```python starter
import numpy as np

class Linear:
    def __init__(self, n_in, n_out, rng):
        self.params = [rng.normal(0, np.sqrt(2 / n_in), (n_in, n_out)), np.zeros(n_out)]
        self.grads = [np.zeros((n_in, n_out)), np.zeros(n_out)]
    def forward(self, X, train): self.X = X; return X @ self.params[0] + self.params[1]
    def backward(self, dY):
        self.grads[0][...] = self.X.T @ dY; self.grads[1][...] = dY.sum(0); return dY @ self.params[0].T

class ReLU:
    params, grads = [], []
    def forward(self, X, train): self.mask = X > 0; return X * self.mask
    def backward(self, dY): return dY * self.mask

class Sequential:
    def __init__(self, *layers): self.layers = layers
    def forward(self, X, train=True):
        for l in self.layers: X = l.forward(X, train)
        return X
    def backward(self, d):
        for l in reversed(self.layers): d = l.backward(d)
    def parameters(self): return [(p, g) for l in self.layers for p, g in zip(l.params, l.grads)]

def cross_entropy(Z, y):
    m = Z.max(1, keepdims=True); E = np.exp(Z - m); P = E / E.sum(1, keepdims=True); n = len(y)
    loss = np.mean(m[:, 0] + np.log(E.sum(1)) - Z[np.arange(n), y]); P[np.arange(n), y] -= 1
    return loss, P / n

class Adam:
    def __init__(self, params, lr):
        self.pg, self.lr, self.t = params, lr, 0
        self.m = [np.zeros_like(p) for p, _ in params]; self.v = [np.zeros_like(p) for p, _ in params]
    def step(self):
        self.t += 1
        for (p, g), m, v in zip(self.pg, self.m, self.v):
            m *= 0.9; m += 0.1 * g; v *= 0.999; v += 0.001 * g * g
            p -= self.lr * (m / (1 - 0.9 ** self.t)) / (np.sqrt(v / (1 - 0.999 ** self.t)) + 1e-8)

def fit(model, opt, Xtr, ytr, Xva, yva, max_epochs, patience):
    pass
```

```python tests
import numpy as np
def moons(n, rng, noise=0.3, flip=0.15):
    y = rng.integers(0, 2, n); t = rng.uniform(0, np.pi, n)
    X = np.where(y[:, None] == 0, np.c_[np.cos(t), np.sin(t)], np.c_[1 - np.cos(t), 0.5 - np.sin(t)]) + rng.normal(0, noise, (n, 2))
    return X, np.where(rng.random(n) < flip, 1 - y, y)
rng = np.random.default_rng(0)
Xtr, ytr = moons(60, rng); Xva, yva = moons(300, rng)
r = np.random.default_rng(1)
model = Sequential(Linear(2, 64, r), ReLU(), Linear(64, 64, r), ReLU(), Linear(64, 2, r))
hist = fit(model, Adam(model.parameters(), 1e-2), Xtr, ytr, Xva, yva, 1000, 20)
best = int(np.argmin(hist))
assert len(hist) < 1000, "the noisy data should make validation loss turn up and stop training early"
assert len(hist) == best + 1 + 20, f"should stop exactly {20} epochs after the best one: best {best}, ran {len(hist)}"
final = cross_entropy(model.forward(Xva, train=False), yva)[0]
assert np.isclose(final, min(hist)), "the best parameters must be restored"
r = np.random.default_rng(1)
m2 = Sequential(Linear(2, 8, r), ReLU(), Linear(8, 2, r))
h2 = fit(m2, Adam(m2.parameters(), 1e-3), Xtr, ytr, Xva, yva, 15, 100)
assert len(h2) == 15, "with large patience, training runs to max_epochs"
```

:::hint
Keep `best_loss = inf`, `best_params = None`, `since_best = 0`. After each epoch's step, compute
`cross_entropy(model.forward(Xva, train=False), yva)[0]`; if it is lower, store `[p.copy() for p, _ in model.parameters()]` and
reset the counter, otherwise increment it and `break` when it reaches `patience`. Restore with `p[...] = saved` (in place, so the
optimiser and the layers still hold the same arrays).
:::

:::solution
```python
import numpy as np

class Linear:
    def __init__(self, n_in, n_out, rng):
        self.params = [rng.normal(0, np.sqrt(2 / n_in), (n_in, n_out)), np.zeros(n_out)]
        self.grads = [np.zeros((n_in, n_out)), np.zeros(n_out)]
    def forward(self, X, train): self.X = X; return X @ self.params[0] + self.params[1]
    def backward(self, dY):
        self.grads[0][...] = self.X.T @ dY; self.grads[1][...] = dY.sum(0); return dY @ self.params[0].T

class ReLU:
    params, grads = [], []
    def forward(self, X, train): self.mask = X > 0; return X * self.mask
    def backward(self, dY): return dY * self.mask

class Sequential:
    def __init__(self, *layers): self.layers = layers
    def forward(self, X, train=True):
        for l in self.layers: X = l.forward(X, train)
        return X
    def backward(self, d):
        for l in reversed(self.layers): d = l.backward(d)
    def parameters(self): return [(p, g) for l in self.layers for p, g in zip(l.params, l.grads)]

def cross_entropy(Z, y):
    m = Z.max(1, keepdims=True); E = np.exp(Z - m); P = E / E.sum(1, keepdims=True); n = len(y)
    loss = np.mean(m[:, 0] + np.log(E.sum(1)) - Z[np.arange(n), y]); P[np.arange(n), y] -= 1
    return loss, P / n

class Adam:
    def __init__(self, params, lr):
        self.pg, self.lr, self.t = params, lr, 0
        self.m = [np.zeros_like(p) for p, _ in params]; self.v = [np.zeros_like(p) for p, _ in params]
    def step(self):
        self.t += 1
        for (p, g), m, v in zip(self.pg, self.m, self.v):
            m *= 0.9; m += 0.1 * g; v *= 0.999; v += 0.001 * g * g
            p -= self.lr * (m / (1 - 0.9 ** self.t)) / (np.sqrt(v / (1 - 0.999 ** self.t)) + 1e-8)

def fit(model, opt, Xtr, ytr, Xva, yva, max_epochs, patience):
    history, best_loss, best_params, since_best = [], np.inf, None, 0
    for epoch in range(max_epochs):
        _, d = cross_entropy(model.forward(Xtr, train=True), ytr)
        model.backward(d)
        opt.step()
        val = cross_entropy(model.forward(Xva, train=False), yva)[0]
        history.append(val)
        if val < best_loss:
            best_loss, since_best = val, 0
            best_params = [p.copy() for p, _ in model.parameters()]
        else:
            since_best += 1
            if since_best >= patience:
                break
    for (p, _), saved in zip(model.parameters(), best_params):
        p[...] = saved
    return history
```
Two details matter. The checkpoint must be a *copy*: storing references to the parameter arrays would just store the current,
later weights. And the restore writes *into* the existing arrays with `p[...] = saved`, because the layers and the optimiser hold
references to those arrays; rebinding a name to a new array would leave the model unchanged. In PyTorch the same roles are
played by `copy.deepcopy(model.state_dict())` and `model.load_state_dict(best)`.
:::
:::

:::exercise [hard] Dynamic loss scaling for float16
NumPy's `float16` has the same format as GPU half precision. Write a class `LossScaler` with `__init__(self, scale=2.0**16, growth_interval=3)`,
a provided method `backward(self, true_grads)` that simulates computing the gradients of the *scaled* loss in float16, and a
method `unscale(self, grads16)` that returns the true gradients as float32 by dividing by the scale, or returns `None` if any
entry is infinite or NaN. On overflow it must also halve the scale (the step is skipped); after `growth_interval` consecutive
successful unscales it doubles the scale (and restarts the count).

```python starter
import numpy as np

class LossScaler:
    def __init__(self, scale=2.0 ** 16, growth_interval=3):
        self.scale = scale
        self.growth_interval = growth_interval
        # your bookkeeping here

    def backward(self, true_grads):
        """What a float16 backward pass of (loss * scale) would produce."""
        return (np.asarray(true_grads, dtype=np.float32) * np.float32(self.scale)).astype(np.float16)

    def unscale(self, grads16):
        pass
```

```python tests
import numpy as np
tiny = np.array([1e-8, -2e-8, 2.5e-8], dtype=np.float32)
assert np.all(tiny.astype(np.float16) == 0), "without scaling these gradients underflow to zero in float16"
s = LossScaler(scale=2.0 ** 16)
g = s.unscale(s.backward(tiny))
assert g is not None and g.dtype == np.float32
assert np.allclose(g, tiny, rtol=0.01), "loss scaling recovers tiny gradients"
s = LossScaler(scale=2.0 ** 16)
assert s.unscale(s.backward(np.array([2.0, 1.0]))) is None, "2 * 65536 overflows float16"
assert s.scale == 2.0 ** 15, "overflow halves the scale"
assert s.unscale(s.backward(np.array([2.0, 1.0]))) is None and s.scale == 2.0 ** 14
out = s.unscale(s.backward(np.array([2.0, 1.0])))
assert out is not None and np.allclose(out, [2.0, 1.0]) and s.scale == 2.0 ** 14
s.unscale(s.backward(np.array([0.5]))); assert s.scale == 2.0 ** 14
s.unscale(s.backward(np.array([0.5]))); assert s.scale == 2.0 ** 15, "three good steps in a row double the scale"
```

:::hint
Convert with `grads16.astype(np.float32)` before dividing, so the division itself does not underflow. Check
`np.all(np.isfinite(g))`. Keep a counter of good steps: reset it to 0 on overflow and after each doubling.
:::

:::solution
```python
import numpy as np

class LossScaler:
    def __init__(self, scale=2.0 ** 16, growth_interval=3):
        self.scale = scale
        self.growth_interval = growth_interval
        self.good_steps = 0

    def backward(self, true_grads):
        """What a float16 backward pass of (loss * scale) would produce."""
        return (np.asarray(true_grads, dtype=np.float32) * np.float32(self.scale)).astype(np.float16)

    def unscale(self, grads16):
        g = grads16.astype(np.float32)
        if not np.all(np.isfinite(g)):
            self.scale /= 2
            self.good_steps = 0
            return None
        g = g / np.float32(self.scale)
        self.good_steps += 1
        if self.good_steps == self.growth_interval:
            self.scale *= 2
            self.good_steps = 0
        return g
```
Multiplying the loss by $S$ multiplies every gradient by $S$ (backpropagation is linear in the output gradient), which lifts
tiny gradients out of float16's underflow region; dividing by $S$ in float32 afterwards recovers them exactly up to rounding. The
risk is the other end of the range, 65,504: so the scale is lowered whenever an overflow appears (and that step is skipped)
and raised again after a run of good steps, keeping it as large as the gradients allow. PyTorch's `torch.cuda.amp.GradScaler`
implements exactly this policy, with a default growth interval of 2,000 steps.
:::
:::

:::summary
- PyTorch is your engine at scale: tensors with `requires_grad` record a graph, `backward()` fills `.grad` (accumulating), and
  `nn.Module`s, losses and `torch.optim` optimisers mirror the pieces you built.
- The loop is `zero_grad`, forward, loss, `backward`, `step`, with `model.train()` for training and `model.eval()` plus
  `torch.no_grad()` for evaluation. `nn.CrossEntropyLoss` takes raw logits.
- Regularise with **AdamW** weight decay (decoupled from Adam's normalisation), **dropout** (inverted, off at test time), **early
  stopping** with checkpoints, **data augmentation** and label smoothing, once the model can overfit.
- Debug with a recipe: look at the data, baseline, initial loss $\approx\log K$, overfit one batch, then train, regularise and
  tune the learning rate, changing one thing at a time.
- In practice: GPUs, mixed precision with loss scaling, seeds and checkpoints, gradient accumulation weighted by micro-batch
  size, and **transfer learning** from pretrained models whenever one exists.
:::
