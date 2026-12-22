---
title: "Recognition with deep networks"
minutes: 120
objectives:
  - "Explain recognition as learning features that are invariant to nuisance factors but sensitive to category"
  - "Train a small convolutional recogniser in NumPy and use data augmentation to build in an invariance"
  - "Explain why VGG-style stacks, residual connections and normalisation made very deep networks trainable"
  - "Use transfer learning, and describe vision transformers as attention over image patches"
  - "Compute contrastive (CLIP-style) losses and use a shared image–text embedding for zero-shot classification"
---

Show a three-year-old two pictures of a giraffe and they will recognise giraffes for life: in silhouette, in a cartoon,
lying down, half hidden behind a tree. For a computer, those pictures share almost no pixel values. Changing the
lighting, the viewpoint, the background or the pose changes nearly every number in the image while leaving the answer,
"giraffe", unchanged; meanwhile a cat and a fox in the same pose share most of their numbers and need different answers.
**Recognition** is the problem of building a function that ignores the first kind of change and notices the second. For
decades it was done with hand-designed features such as SIFT (lesson 2); since 2012 it has been done with features
learned by deep networks. This lesson shows why that works, how the architectures evolved, and how modern systems learn
from images paired with text instead of hand-made labels.

You built and trained convolutional networks from scratch in ai-300 and met attention there too. Here we use them for
vision and look at what changes when the task is seeing.

## The recognition problem

**Image classification** assigns one label from a fixed set to a whole image. Its relatives are **detection** (where are
the objects?) and **segmentation** (which pixels belong to what?), the subject of lesson 5. The things that change the
image but not the label are called **nuisance factors**: viewpoint, scale, illumination, deformation, occlusion,
background clutter and variation within the class (a chihuahua and a great dane are both dogs). A good representation is
**invariant** to the nuisances and **discriminative** for the categories, two goals in tension: the most invariant
function is a constant, which discriminates nothing.

The classical pipeline engineered the invariances: SIFT descriptors (invariant to rotation, scale and brightness),
quantised into a **bag of visual words** histogram (invariant to position), fed to a support vector machine. The ImageNet
challenge (1.28 million training images in 1,000 classes, organised by Fei-Fei Li's team) became the benchmark; in 2012
the convolutional network of Alex Krizhevsky, Ilya Sutskever and Geoffrey Hinton, AlexNet, cut the top-5 error from about
26% to about 15%, and learned features replaced engineered ones within a few years.

Two accuracy measures are standard. **Top-1 accuracy** counts the predictions whose highest-scoring class is right;
**top-5 accuracy** counts those where the right class is among the five highest, a fairer measure when classes overlap
(is that a "laptop" or a "notebook"?).

The convolutional network bakes in two invariances by design (ai-300): weight sharing gives **translation
equivariance**, and pooling, especially **global average pooling** of the last feature maps, turns it into approximate
**translation invariance**. Everything else, rotation, colour, scale, pose, must be learned from data, and the main tool
for teaching it is **data augmentation**: train on randomly transformed copies of each image (crops, flips, colour
jitter, scale changes), so that the network sees each nuisance and learns to ignore it.

## A recogniser in NumPy, and what augmentation buys

:::example Teaching a network to ignore polarity
**Problem.** Classify $16 \times 16$ images as square, disc or triangle, with random size, position, brightness and noise.
All training images show a bright shape on a dark background. Will the network recognise dark shapes on a bright
background? If not, fix it.

**Plan.** A one-layer convolutional network: eight $5 \times 5$ filters (computed with **im2col**, which turns
convolution into one matrix product), ReLU, global average pooling, and a linear layer with softmax. Train it with Adam
on full batches. Test it on bright and dark shapes. Then train again with **augmentation**: invert half of the training
images at random.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(0)
S, k, F = 16, 5, 8
O = S - k + 1                                   # 12 x 12 output per filter ("valid" convolution)
yy, xx = np.mgrid[:S, :S]
NAMES = ["square", "disc", "triangle"]

def shape_img(kind, bright_on_dark=True):
    r = rng.uniform(3.0, 5.5)
    cy, cx = rng.uniform(r + 1, S - r - 1, 2)
    if kind == 0:
        mask = (np.abs(yy - cy) < r) & (np.abs(xx - cx) < r)
    elif kind == 1:
        mask = (yy - cy) ** 2 + (xx - cx) ** 2 < r ** 2
    else:
        mask = (np.abs(yy - cy) < r) & (np.abs(xx - cx) < (yy - cy + r) / 2)
    img = np.where(mask, rng.uniform(0.6, 1.0), rng.uniform(0.0, 0.3)) + rng.normal(0, 0.05, (S, S))
    return img if bright_on_dark else 1 - img

def dataset(n, bright_on_dark):
    y = rng.integers(0, 3, n)
    return np.array([shape_img(c, bright_on_dark) for c in y]), y

def im2col(X):                                  # (N, S, S) -> (N * O * O, k * k)
    return np.lib.stride_tricks.sliding_window_view(X, (k, k), axis=(1, 2)).reshape(-1, k * k)

def forward(params, cols, N):
    W, b, V, c = params
    z = cols @ W + b                            # every 5 x 5 patch times every filter
    a = np.maximum(z, 0)
    g = a.reshape(N, O * O, F).mean(axis=1)     # global average pooling
    return z, g, g @ V + c

def train(X, y, epochs=200, lr=0.03):
    r = np.random.default_rng(1)
    params = [r.normal(0, 0.3, (k * k, F)), np.zeros(F), r.normal(0, 0.3, (F, 3)), np.zeros(3)]
    m1 = [np.zeros_like(p) for p in params]; m2 = [np.zeros_like(p) for p in params]
    cols, N = im2col(X - 0.5), len(X)
    for step in range(1, epochs + 1):
        z, g, logits = forward(params, cols, N)
        p = np.exp(logits - logits.max(1, keepdims=True)); p /= p.sum(1, keepdims=True)
        dl = p.copy(); dl[np.arange(N), y] -= 1; dl /= N          # softmax cross-entropy gradient
        dV, dc, dg = g.T @ dl, dl.sum(0), dl @ params[2].T
        dz = (np.repeat(dg, O * O, axis=0) / (O * O)) * (z > 0)   # back through pooling and ReLU
        grads = [cols.T @ dz, dz.sum(0), dV, dc]
        for i, (prm, gr) in enumerate(zip(params, grads)):        # Adam
            m1[i] = 0.9 * m1[i] + 0.1 * gr; m2[i] = 0.999 * m2[i] + 0.001 * gr ** 2
            prm -= lr * (m1[i] / (1 - 0.9 ** step)) / (np.sqrt(m2[i] / (1 - 0.999 ** step)) + 1e-8)
    return params

def predict(params, X):
    return forward(params, im2col(X - 0.5), len(X))[2].argmax(1)

Xtr, ytr = dataset(400, True)
Xb, yb = dataset(300, True)
Xd, yd = dataset(300, False)

plain = train(Xtr, ytr)
print(f"trained on bright shapes:  bright test {np.mean(predict(plain, Xb) == yb):.1%},"
      f"  dark test {np.mean(predict(plain, Xd) == yd):.1%}")
conf = np.zeros((3, 3), int)
np.add.at(conf, (yd, predict(plain, Xd)), 1)
print("confusion on dark shapes (rows: true, columns: predicted)\n", conf)

flip = rng.random(400) < 0.5                    # augmentation: invert half the training images
augmented = train(np.where(flip[:, None, None], 1 - Xtr, Xtr), ytr)
print(f"trained with inversion:    bright test {np.mean(predict(augmented, Xb) == yb):.1%},"
      f"  dark test {np.mean(predict(augmented, Xd) == yd):.1%}")

fig, ax = plt.subplots(1, F, figsize=(10, 1.6))
for i in range(F):
    ax[i].imshow(augmented[0][:, i].reshape(k, k), cmap="RdBu"); ax[i].axis("off")
fig.suptitle("Learned 5 x 5 filters (augmented model)")
plt.show()
```

1. **im2col** lists every $5 \times 5$ patch as a row, so the convolution with all eight filters is one product
   `cols @ W`, and its weight gradient is `cols.T @ dz`.
2. **Global average pooling** makes the features a summary of "how much of each filter's pattern appears anywhere": a
   histogram of local edge orientations, which is what distinguishes the three shapes.
3. Trained on bright shapes, the network scores about 98% on bright test images but under 60% on dark ones (chance is
   33%): an edge detector tuned to "dark to bright" fires on the wrong side of an inverted edge.
4. With inverted copies in training, it scores about 99% on both.

**Check.** The confusion matrix shows the failure is systematic, not random: every dark triangle and a third of the dark
squares are called discs. The learned filters are oriented edge and corner detectors, the same structures Harris and SIFT were built from
by hand in lesson 2. Augmentation did not change the architecture; it changed what the network was asked to ignore.
:::

The general lesson matters more than the toy. A network learns the invariances present in its training data and no
others. Real failures of deployed recognisers, from medical classifiers that keyed on hospital scanner labels to animal
classifiers that keyed on snowy backgrounds, are this effect at scale: **shortcut learning**, where a feature that
happens to correlate with the label in training stands in for the real cue.

## Going deep: VGG, residual networks and normalisation

Accuracy on ImageNet rose with depth, but depth was hard to train. Three ideas made it work.

**Small filters, stacked.** The VGG networks (Karen Simonyan and Andrew Zisserman, 2014) used only $3 \times 3$
convolutions. Two stacked $3 \times 3$ layers see a $5 \times 5$ region with $2 \cdot 9 C^2 = 18C^2$ weights (for $C$
channels in and out) instead of $25C^2$, and with an extra nonlinearity; three see $7 \times 7$ for $27C^2$ instead of
$49C^2$. The **receptive field** grows by $k - 1$ per layer, multiplied by the product of the earlier strides, so
downsampling layers make later ones see much more of the image.

**Residual connections.** Kaiming He and colleagues (2015) found that plain networks of more than about 20 layers
trained *worse* than shallower ones, even on the training set: an optimisation problem, not overfitting. Their **residual
block** computes $\mathbf{y} = \mathbf{x} + F(\mathbf{x})$, so each block learns a correction to the identity. The
Jacobian becomes $I + \partial F/\partial\mathbf{x}$, and gradients flow back through the identity path undiminished
however deep the network. ResNets with 152 layers won ImageNet in 2015; residual connections are now in nearly every deep
network, transformers included.

**Normalisation.** **Batch normalisation** (Sergey Ioffe and Christian Szegedy, 2015) standardises each channel over the
batch and then rescales it with learned parameters, keeping activations in a healthy range and allowing much larger
learning rates (ai-300). **Layer normalisation** does the same per example and is used in transformers.

```python run
import numpy as np

rng = np.random.default_rng(0)
d, depth = 64, 50
Ws = [rng.normal(0, 1 / np.sqrt(d), (d, d)) for _ in range(depth)]

def input_gradient_norm(residual, alpha=0.2):
    """Run a random input forward through 50 tanh layers, then backpropagate a random output gradient."""
    x, saved = rng.normal(size=d), []
    for W in Ws:
        z = W @ x
        saved.append(z)
        x = x + alpha * np.tanh(z) if residual else np.tanh(z)
    g = rng.normal(size=d)
    g0 = np.linalg.norm(g)
    for W, z in zip(Ws[::-1], saved[::-1]):
        local = W.T @ ((1 - np.tanh(z) ** 2) * g)
        g = g + alpha * local if residual else local
    return np.linalg.norm(g) / g0

print(f"plain 50-layer stack:    |grad at input| / |grad at output| = {input_gradient_norm(False):.2e}")
print(f"residual 50-layer stack: |grad at input| / |grad at output| = {input_gradient_norm(True):.2e}")
for n_layers in (1, 2, 3):
    print(f"{n_layers} stacked 3x3 layers: receptive field {1 + 2 * n_layers}x{1 + 2 * n_layers}, "
          f"weights {9 * n_layers}C^2 vs {(1 + 2 * n_layers) ** 2}C^2 for one big filter")
```

The plain stack loses most of its gradient on the way back to the input; the residual stack keeps it of order one.

| Network | Year | Parameters | Key idea |
|---|---|---|---|
| AlexNet | 2012 | about 61 M | ReLU, dropout, GPUs, data augmentation |
| VGG-16 | 2014 | about 138 M | stacks of $3 \times 3$ convolutions |
| ResNet-50 | 2015 | about 26 M | residual blocks, bottlenecks, batch norm |
| ViT-B/16 | 2020 | about 86 M | self-attention over $16 \times 16$ patches |

Fewer parameters did not mean worse: ResNet-50 is far more accurate than VGG-16 with a fifth of the weights, because most
of VGG's parameters sat in its huge fully connected layers, which global average pooling removed.

## Transfer learning

Training a large network from scratch needs millions of labelled images. Most projects have thousands. **Transfer
learning** starts from a network trained on a large dataset and adapts it. Early layers learn general features (edges,
textures, the filters you just saw), later ones more task-specific parts, so the learned representation transfers well.
Two recipes:

* **Linear probe** (feature extraction): freeze the network, compute its penultimate features for your images and train
  only a new linear classifier. Fast and hard to overfit.
* **Fine-tuning**: replace the last layer and continue training everything with a small learning rate (often smaller
  still for early layers). Usually more accurate, if you have enough data.

In PyTorch, fine-tuning a pretrained ResNet-18 on a small dataset of 37 pet breeds looks like this (not runnable in the
browser):

```python
import torch
from torch import nn
from torchvision import datasets, models, transforms

weights = models.ResNet18_Weights.DEFAULT
normalise = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])   # the pretraining statistics
train_tf = transforms.Compose([transforms.RandomResizedCrop(224), transforms.RandomHorizontalFlip(),
                               transforms.ColorJitter(0.2, 0.2, 0.2), transforms.ToTensor(), normalise])
test_tf = transforms.Compose([transforms.Resize(256), transforms.CenterCrop(224), transforms.ToTensor(), normalise])
train = datasets.OxfordIIITPet("data", split="trainval", download=True, transform=train_tf)
test = datasets.OxfordIIITPet("data", split="test", download=True, transform=test_tf)
train_dl = torch.utils.data.DataLoader(train, batch_size=64, shuffle=True)
test_dl = torch.utils.data.DataLoader(test, batch_size=256)

model = models.resnet18(weights=weights)
model.fc = nn.Linear(model.fc.in_features, 37)           # a new head for 37 classes
opt = torch.optim.AdamW([{"params": model.fc.parameters(), "lr": 1e-3},
                         {"params": [p for n, p in model.named_parameters() if not n.startswith("fc")],
                          "lr": 1e-4}], weight_decay=1e-2)
loss_fn = nn.CrossEntropyLoss(label_smoothing=0.1)
for epoch in range(5):
    model.train()
    for X, y in train_dl:
        opt.zero_grad()
        loss_fn(model(X), y).backward()
        opt.step()
    model.eval()
    with torch.no_grad():
        correct = sum((model(X).argmax(1) == y).sum().item() for X, y in test_dl)
    print(f"epoch {epoch + 1}: test accuracy {correct / len(test):.3f}")
```

```text
epoch 1: test accuracy 0.842
epoch 2: test accuracy 0.869
epoch 3: test accuracy 0.878
epoch 4: test accuracy 0.884
epoch 5: test accuracy 0.887
```

(Typical output; exact figures depend on the seed, the library version and the hardware.) Note the augmentation in the
training transform only, the separate learning rates for the new head and the pretrained body, and `model.eval()` for
testing, which switches batch normalisation to its stored statistics.

## Vision transformers

The **vision transformer** (**ViT**; Alexey Dosovitskiy and colleagues, 2020) asks what happens if you drop convolutions
altogether. Cut the image into $P \times P$ patches, flatten each into a vector, map it linearly to a $d$-dimensional
**token**, add a learned **position embedding** (attention itself ignores order), prepend a learned **class token**, and
run a standard transformer encoder (ai-300): layers of multi-head self-attention and MLPs, with residual connections and
layer normalisation. The class token's final state is the image representation.

Every token can attend to every other from the first layer, so a ViT has a global receptive field at once, but it lacks
the convolution's built-in locality and translation equivariance. That weaker **inductive bias** costs data: ViTs trained
on ImageNet alone underperformed ResNets, and outperformed them only after pretraining on hundreds of millions of images,
or with heavy augmentation and distillation (as in DeiT). Attention cost grows with the square of the number of tokens,
so doubling the image side multiplies it by 16; hierarchical designs such as the Swin transformer restrict attention to
local windows to control this, and convolutional networks modernised in the same spirit (ConvNeXt) match them.

:::example The shapes and the cost of a ViT-B/16
**Problem.** For a $224 \times 224$ RGB image and a ViT-B/16 (patch size 16, width $d = 768$, 12 layers, 12 heads, MLP
width $4d$), compute the tokens, run one attention head on random weights to check the shapes, and count the parameters.

**Plan.** Patchify with reshapes, verify against a loop, then add up the weights layer by layer.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
H = W = 224; P = 16; C = 3; d = 768; L = 12; heads = 12; classes = 1000
img = rng.random((H, W, C))

# (224, 224, 3) -> (14, 16, 14, 16, 3) -> (14, 14, 16, 16, 3) -> (196, 768)
patches = img.reshape(H // P, P, W // P, P, C).transpose(0, 2, 1, 3, 4).reshape(-1, P * P * C)
print("patches:", patches.shape)
assert np.allclose(patches[15], img[16:32, 16:32].ravel()), "patch 15 is row 1, column 1 of the grid"

E = rng.normal(0, 0.02, (P * P * C, d))                 # the patch embedding (a linear map)
tokens = np.vstack([np.zeros(d), patches @ E]) + rng.normal(0, 0.02, (197, d))   # class token + positions
dh = d // heads
Wq, Wk, Wv = (rng.normal(0, d ** -0.5, (d, dh)) for _ in range(3))
Q, K, V = tokens @ Wq, tokens @ Wk, tokens @ Wv
A = Q @ K.T / np.sqrt(dh)
A = np.exp(A - A.max(1, keepdims=True)); A /= A.sum(1, keepdims=True)
print("one head: attention matrix", A.shape, "| output", (A @ V).shape, "| rows sum to 1:", np.allclose(A.sum(1), 1))

attn = 4 * d * d + 4 * d                                # Q, K, V and output projections with biases
mlp = d * 4 * d + 4 * d + 4 * d * d + d                 # two linear layers
norms = 2 * 2 * d                                       # two layer norms (scale and shift)
block = attn + mlp + norms
total = (P * P * C * d + d) + d + 197 * d + L * block + 2 * d + (d * classes + classes)
print(f"per block: {block:,}   total: {total:,} parameters")
print(f"attention scores per head per layer: {197 ** 2:,}; at 448 x 448 input: {(1 + (448 // P) ** 2) ** 2:,}")
```

1. The reshape-transpose-reshape cuts the image into 196 patches of 768 numbers each; the assertion checks one patch
   against plain slicing.
2. One head maps 197 tokens to 197 outputs through a $197 \times 197$ matrix of attention weights whose rows sum to 1.
3. Each block has about 7.1 million parameters, $12d^2$ to leading order; twelve of them plus embeddings and the head
   give 86.6 million.

**Check.** 86.6 M matches the published size of ViT-B/16. Doubling the resolution quadruples the tokens and multiplies the
attention scores by about 16, the quadratic cost that hierarchical designs try to avoid.
:::

## Learning without labels: contrastive and language-supervised models

Labels are expensive; images are not. **Self-supervised learning** trains on a task that needs no labels. In
**contrastive learning** (SimCLR, MoCo), two random augmentations of the same image form a **positive pair** and all other
images in the batch are **negatives**; the network learns embeddings where positives are close and negatives far apart.
With embeddings normalised to unit length and similarity $s_{ij} = \mathbf{u}_i^\top\mathbf{v}_j$, the **InfoNCE** loss for
anchor $i$ is a softmax cross-entropy whose correct class is its own partner:

$$
\ell_i = -\log\frac{\exp(s_{ii}/\tau)}{\sum_j \exp(s_{ij}/\tau)},
$$

with a **temperature** $\tau$ (around 0.07 to 0.1) that sharpens the softmax. The augmentations decide which invariances
are learned, exactly as in the polarity example.

**CLIP** (Alec Radford and colleagues, 2021) applied the same loss to 400 million images paired with their captions: an
image encoder and a text encoder are trained so that each image's embedding is closest to its own caption's, with the
loss applied in both directions (image to text and text to image). The result is a shared embedding space for pictures
and language, which gives **zero-shot classification**: embed the prompts "a photo of a {class}" for every class name,
embed the image, and pick the class whose prompt is most similar. No training images for those classes are needed.
Other routes to label-free features include **self-distillation** (DINO, where a student network matches a slowly
updated teacher) and **masked autoencoders** (MAE, which hide 75% of the patches and reconstruct them).

```python run
import numpy as np

rng = np.random.default_rng(0)
N, d = 8, 32

def normalise(Z):
    return Z / np.linalg.norm(Z, axis=1, keepdims=True)

def info_nce(U, V, tau):
    S = normalise(U) @ normalise(V).T / tau            # S[i, j]: anchor i against candidate j
    S = S - S.max(axis=1, keepdims=True)
    log_p = S - np.log(np.exp(S).sum(axis=1, keepdims=True))
    return -np.mean(np.diag(log_p))

img = rng.normal(size=(N, d))
for noise in (0.1, 1.0, 3.0):
    txt = img + noise * rng.normal(size=(N, d))       # partners that are more or less aligned
    print(f"partner noise {noise}: InfoNCE = {info_nce(img, txt, 0.1):.3f}")
print(f"unrelated partners: InfoNCE = {info_nce(img, rng.normal(size=(N, d)), 0.1):.3f}   (log N = {np.log(N):.3f})")

# Zero-shot classification: compare an image embedding with one embedding per class prompt
class_txt = normalise(rng.normal(size=(5, d)))         # stand-ins for "a photo of a cat", "... dog", ...
true_class = rng.integers(0, 5, 20)
images = normalise(class_txt[true_class] + 0.15 * rng.normal(size=(20, d)))   # images near their class's text
pred = (images @ class_txt.T).argmax(axis=1)
print("zero-shot accuracy on 20 synthetic images:", np.mean(pred == true_class))
```

Well-aligned pairs give a loss near zero, and it rises as the partners drift apart. Unrelated partners give a loss of
the order of $\log N$, the loss of guessing uniformly among the batch (above it if, by chance, a wrong candidate scores
higher than the true one). The embeddings here are synthetic stand-ins, but the zero-shot rule, an argmax of cosine similarities, is exactly
the one used with real CLIP embeddings.

:::warning Common mistakes
1. **Augmenting the test set by accident.** Random crops and flips belong in the training transform only; test with a
   fixed resize and centre crop (or average over deliberate test-time augmentations).
2. **Augmentations that change the label.** Flipping a "6" makes a "9"-like digit; rotating a chest X-ray by
   $180^\circ$ makes an impossible one. Every augmentation asserts an invariance; make sure it holds.
3. **Forgetting `model.eval()`.** Batch norm and dropout behave differently in training; evaluating in training mode gives
   noisy, batch-dependent predictions.
4. **Mismatched preprocessing for a pretrained model.** A network trained on images normalised with particular channel
   means and standard deviations sees garbage if you skip that step or use a different colour order.
5. **Trusting accuracy alone.** Check the confusion matrix, and test on data from a different source: high accuracy can
   come from shortcuts (backgrounds, watermarks, scanner labels) that fail in deployment.
6. **Leaking test images into pretraining.** Web-scale datasets often contain benchmark images; "zero-shot" results are
   only meaningful if the evaluation set was not in the training data.
:::

:::quiz Quick check
- q: 'A 10-class classifier scores 62% top-1 and 91% top-5 accuracy. Which statement is right?'
  options: ['For 91% of test images the true class is among the five highest-scoring classes', 'The network is right 91% of the time', 'The top-5 score is meaningless because there are only 10 classes', 'Top-5 accuracy can be lower than top-1 accuracy']
  answer: A
  solution: |
    1. Top-5 accuracy counts an image as correct if the true class is anywhere in the five highest scores: **A**.
    2. B confuses top-5 with top-1, which is 62%.
    3. C overstates it: with 10 classes top-5 is lenient, but it still measures something (chance would be 50%).
    4. D is impossible: if the top-1 class is right, it is also within the top five, so top-5 is always at least top-1.
- q: 'Why do residual connections help train very deep networks?'
  options: ['Each block''s Jacobian is the identity plus a correction, so gradients reach early layers without shrinking through every layer', 'They reduce the number of parameters', 'They make the network linear', 'They replace batch normalisation']
  answer: A
  solution: |
    1. With $\mathbf{y} = \mathbf{x} + F(\mathbf{x})$, the Jacobian is $I + \partial F/\partial \mathbf{x}$.
    2. The product of many such factors keeps an identity path, so the gradient need not decay geometrically with depth: **A** (the plain-versus-residual experiment in the lesson shows this).
    3. B is false (the identity adds no weights but removes none); C is false ($F$ is nonlinear); D is false (ResNets use batch norm inside the blocks).
- q: 'A ViT uses $16 \times 16$ patches. How many patch tokens does a $384 \times 384$ image give?'
  options: ['576', '24', '196', '1,152']
  answer: A
  solution: |
    1. Each side holds $384 / 16 = 24$ patches.
    2. The grid has $24 \times 24 = 576$ patches, so 576 tokens (577 with a class token): **A**.
    3. B counts one side only; C is the count for $224 \times 224$; D doubles instead of squaring.
- q: 'Which of these build an invariance into a recognition model? Select all that apply.'
  type: multi
  options: ['Random horizontal flips during training', 'Global average pooling over the last feature maps', 'Increasing the learning rate', 'Contrastive learning with colour-jittered positive pairs']
  answer: [A, B, D]
  solution: |
    1. Flips teach left-right invariance from data: A.
    2. Global average pooling discards position, giving approximate translation invariance by design: B.
    3. Contrastive learning pulls embeddings of differently coloured copies together, teaching colour invariance: D.
    4. The learning rate affects optimisation, not which changes the model ignores: C is wrong.
:::

## Exercises

:::exercise [easy] Top-k accuracy
Write `top_k_accuracy(logits, labels, k)` returning the fraction of rows of `logits` (N x C) whose true label is among
the `k` largest scores.

```python starter
import numpy as np

def top_k_accuracy(logits, labels, k):
    pass
```

```python tests
import numpy as np
logits = np.array([[0.1, 0.5, 0.4], [3.0, 1.0, 2.0], [0.0, 0.2, 0.1], [5.0, 4.0, 6.0]])
labels = np.array([1, 2, 0, 0])
assert np.isclose(top_k_accuracy(logits, labels, 1), 0.25)
assert np.isclose(top_k_accuracy(logits, labels, 2), 0.75)
assert np.isclose(top_k_accuracy(logits, labels, 3), 1.0)
rng = np.random.default_rng(0)
L = rng.normal(size=(500, 10)); y = rng.integers(0, 10, 500)
assert top_k_accuracy(L, y, 5) >= top_k_accuracy(L, y, 1), "top-5 is never below top-1"
```

:::solution
```python
import numpy as np

def top_k_accuracy(logits, labels, k):
    top = np.argsort(-logits, axis=1)[:, :k]
    return float(np.mean((top == labels[:, None]).any(axis=1)))
```
Sorting each row in decreasing order and keeping the first `k` columns gives the `k` best classes; comparing with the
label broadcast across those columns and taking `any` per row marks the hits. (`np.argpartition` avoids the full sort for
large `C`.)
:::
:::

:::exercise [easy] Counting tokens and patch-embedding weights
Write `vit_patch_stats(img_size, patch, channels, dim)` returning `(tokens, params)`: the number of patch tokens (no
class token) for a square image, and the number of parameters of the patch embedding (a linear map from a flattened
patch to `dim`, with bias). Raise `ValueError` if the image size is not divisible by the patch size.

```python starter
def vit_patch_stats(img_size, patch, channels, dim):
    pass
```

```python tests
assert vit_patch_stats(224, 16, 3, 768) == (196, 590592)
assert vit_patch_stats(384, 16, 3, 768) == (576, 590592), "the embedding does not depend on image size"
assert vit_patch_stats(224, 14, 3, 1024) == (256, 603136)
try:
    vit_patch_stats(225, 16, 3, 768)
    assert False, "225 is not divisible by 16"
except ValueError:
    pass
```

:::solution
```python
def vit_patch_stats(img_size, patch, channels, dim):
    if img_size % patch:
        raise ValueError("image size must be a multiple of the patch size")
    tokens = (img_size // patch) ** 2
    params = patch * patch * channels * dim + dim
    return tokens, params
```
A patch flattens to $P^2C$ numbers ($16^2 \cdot 3 = 768$), mapped to $d$ dimensions by a $P^2C \times d$ matrix plus a
bias. The weights are shared by every patch, so the parameter count does not depend on the image size; the number of
tokens, and with it the compute, does. (The learned position embeddings do depend on the token count, which is why
running a ViT at a new resolution requires interpolating them.)
:::
:::

:::exercise [medium] Convolution by im2col, with channels
Write `conv2d(X, Wt, b)` for one image `X` of shape (C, H, W), filters `Wt` of shape (F, C, k, k) and biases `b`
(length F), returning the "valid" cross-correlation of shape (F, H - k + 1, W - k + 1). Use one matrix product, not
loops over pixels.

```python starter
import numpy as np

def conv2d(X, Wt, b):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
X = rng.normal(size=(3, 9, 11)); Wt = rng.normal(size=(4, 3, 3, 3)); b = rng.normal(size=4)
Y = conv2d(X, Wt, b)
assert Y.shape == (4, 7, 9)
ref = np.zeros((4, 7, 9))
for f in range(4):
    for i in range(7):
        for j in range(9):
            ref[f, i, j] = (Wt[f] * X[:, i:i + 3, j:j + 3]).sum() + b[f]
assert np.allclose(Y, ref), "must match the direct definition"
X2 = rng.normal(size=(1, 5, 5)); W2 = np.zeros((1, 1, 5, 5)); W2[0, 0, 2, 2] = 1.0
assert np.allclose(conv2d(X2, W2, np.zeros(1)), X2[0, 2, 2])
```

:::hint
`np.lib.stride_tricks.sliding_window_view(X, (k, k), axis=(1, 2))` has shape (C, H', W', k, k). Move the channel axis
next to the window axes so that each output position becomes one row of length $Ck^2$, in the same order as
`Wt.reshape(F, -1)`.
:::

:::solution
```python
import numpy as np

def conv2d(X, Wt, b):
    F, C, k, _ = Wt.shape
    win = np.lib.stride_tricks.sliding_window_view(X, (k, k), axis=(1, 2))   # (C, H', W', k, k)
    Ho, Wo = win.shape[1], win.shape[2]
    cols = win.transpose(1, 2, 0, 3, 4).reshape(Ho * Wo, C * k * k)            # one row per output pixel
    out = cols @ Wt.reshape(F, -1).T + b                                       # (H'W', F)
    return out.T.reshape(F, Ho, Wo)
```
The key is ordering: each row of `cols` must list the window's values channel by channel, row by row, exactly as
`Wt.reshape(F, -1)` lists the filter weights, so that the dot product pairs each weight with its pixel. GPUs implement
convolution this way (or with equivalent tiled algorithms) because one large matrix product is far faster than many small
loops.
:::
:::

:::exercise [medium] Softmax cross-entropy, stably
Write `softmax_xent(logits, labels)` returning `(loss, grad)`: the mean cross-entropy over the batch and its gradient
with respect to `logits`. It must not overflow for logits of size 1000.

```python starter
import numpy as np

def softmax_xent(logits, labels):
    pass
```

```python tests
import numpy as np
loss, g = softmax_xent(np.zeros((2, 4)), np.array([0, 3]))
assert np.isclose(loss, np.log(4)) and np.allclose(g.sum(axis=1), 0)
big = np.array([[1000.0, 0.0, -1000.0]])
loss, g = softmax_xent(big, np.array([0]))
assert np.isfinite(loss) and loss < 1e-12, "no overflow, and a confident right answer costs nothing"
rng = np.random.default_rng(1)
Z = rng.normal(size=(5, 3)); y = rng.integers(0, 3, 5)
loss, g = softmax_xent(Z, y)
num = np.zeros_like(Z); eps = 1e-6
for i in range(5):
    for j in range(3):
        Zp, Zm = Z.copy(), Z.copy(); Zp[i, j] += eps; Zm[i, j] -= eps
        num[i, j] = (softmax_xent(Zp, y)[0] - softmax_xent(Zm, y)[0]) / (2 * eps)
assert np.allclose(g, num, atol=1e-7), "gradient check"
```

:::solution
```python
import numpy as np

def softmax_xent(logits, labels):
    N = len(logits)
    Z = logits - logits.max(axis=1, keepdims=True)          # shift: softmax is unchanged
    log_p = Z - np.log(np.exp(Z).sum(axis=1, keepdims=True))
    loss = -log_p[np.arange(N), labels].mean()
    grad = np.exp(log_p)
    grad[np.arange(N), labels] -= 1
    return loss, grad / N
```
Subtracting the row maximum leaves the softmax unchanged (it cancels in the ratio) but makes the largest exponent
$e^0 = 1$, so nothing overflows; working with log-probabilities avoids $\log 0$. The gradient $p - \text{onehot}(y)$,
divided by $N$ for the mean, is the one used in the NumPy recogniser above.
:::
:::

:::exercise [hard] The CLIP loss and zero-shot prediction
Write `clip_loss(I, T, tau)` returning the symmetric contrastive loss for a batch of image embeddings `I` and text
embeddings `T` (both N x d, row `i` of each forms a pair): L2-normalise the rows, compute the $N \times N$ similarity
matrix divided by `tau`, and average the cross-entropy over rows (image to text) and over columns (text to image). Also
write `zero_shot(I, class_T)` returning, for each image, the index of the most similar class embedding by cosine
similarity.

```python starter
import numpy as np

def clip_loss(I, T, tau):
    pass

def zero_shot(I, class_T):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
I = rng.normal(size=(6, 16))
assert clip_loss(I, 3 * I, 0.01) < 1e-6, "identical directions, sharp softmax: loss near zero"
T = rng.normal(size=(6, 16))
p = rng.permutation(6)
assert np.isclose(clip_loss(I, T, 0.1), clip_loss(I[p], T[p], 0.1)), "order of pairs does not matter"
E = np.eye(2)
s = 1 / 0.5
expected = np.log(1 + np.exp(-s))      # each row: -log(e^s / (e^s + e^0))
assert np.isclose(clip_loss(E, E, 0.5), expected)
A = np.array([[1.0, 0.0], [0.0, 1.0]]); B = np.array([[1.0, 1.0], [0.0, 1.0]])
assert np.isclose(clip_loss(A, B, 1.0), clip_loss(B, A, 1.0)), "the loss is symmetric"
classes = rng.normal(size=(4, 16))
imgs = classes[[2, 0, 3, 3, 1]] * rng.uniform(0.5, 4, (5, 1))
assert list(zero_shot(imgs, classes)) == [2, 0, 3, 3, 1], "cosine similarity ignores length"
```

:::hint
After normalising, `S = I @ T.T / tau`. The image-to-text loss is cross-entropy over each row of `S` with the diagonal as
the right answer; the text-to-image loss is the same on `S.T`. Use the max-shift trick from the previous exercise.
:::

:::solution
```python
import numpy as np

def _unit(Z):
    Z = np.asarray(Z, float)
    return Z / np.linalg.norm(Z, axis=1, keepdims=True)

def _xent_diag(S):
    S = S - S.max(axis=1, keepdims=True)
    log_p = S - np.log(np.exp(S).sum(axis=1, keepdims=True))
    return -np.mean(np.diag(log_p))

def clip_loss(I, T, tau):
    S = _unit(I) @ _unit(T).T / tau
    return 0.5 * (_xent_diag(S) + _xent_diag(S.T))

def zero_shot(I, class_T):
    return (_unit(I) @ _unit(class_T).T).argmax(axis=1)
```
Normalising makes the similarity a cosine, bounded in $[-1, 1]$, so the temperature alone sets how peaked the softmax is.
Each image must pick out its own caption from the batch and each caption its own image; the other $N - 1$ items are the
negatives, which is why contrastive methods benefit from very large batches (CLIP used 32,768). Zero-shot prediction is
the same similarity, with class prompts in place of captions.
:::
:::

:::exercise [hard] Multi-head self-attention over patch tokens
Write `mhsa(X, Wq, Wk, Wv, Wo, heads)` for tokens `X` (N x d) and weight matrices of shape (d, d): project to queries,
keys and values, split the last dimension into `heads` heads of size `d // heads`, apply scaled dot-product attention in
each head, concatenate the heads and multiply by `Wo`. Use no loop over tokens.

```python starter
import numpy as np

def mhsa(X, Wq, Wk, Wv, Wo, heads):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
N, d, h = 7, 12, 3
X = rng.normal(size=(N, d))
Wq, Wk, Wv, Wo = (rng.normal(0, d ** -0.5, (d, d)) for _ in range(4))
Y = mhsa(X, Wq, Wk, Wv, Wo, h)
assert Y.shape == (N, d)
dh = d // h
outs = []
for i in range(h):
    sl = slice(i * dh, (i + 1) * dh)
    Q, K, V = X @ Wq[:, sl], X @ Wk[:, sl], X @ Wv[:, sl]
    A = Q @ K.T / np.sqrt(dh)
    A = np.exp(A - A.max(1, keepdims=True)); A /= A.sum(1, keepdims=True)
    outs.append(A @ V)
assert np.allclose(Y, np.hstack(outs) @ Wo), "must match a per-head reference"
p = rng.permutation(N)
assert np.allclose(mhsa(X[p], Wq, Wk, Wv, Wo, h), Y[p]), "self-attention is permutation-equivariant"
```

:::hint
Reshape `X @ Wq` from (N, d) to (N, heads, dh) and transpose to (heads, N, dh); then `Q @ K.transpose(0, 2, 1)` gives all
heads' score matrices at once, shape (heads, N, N). Softmax over the last axis, multiply by `V`, transpose back and
reshape to (N, d).
:::

:::solution
```python
import numpy as np

def mhsa(X, Wq, Wk, Wv, Wo, heads):
    N, d = X.shape
    dh = d // heads
    split = lambda M: (X @ M).reshape(N, heads, dh).transpose(1, 0, 2)    # (heads, N, dh)
    Q, K, V = split(Wq), split(Wk), split(Wv)
    S = Q @ K.transpose(0, 2, 1) / np.sqrt(dh)                            # (heads, N, N)
    S = np.exp(S - S.max(axis=-1, keepdims=True))
    A = S / S.sum(axis=-1, keepdims=True)
    out = (A @ V).transpose(1, 0, 2).reshape(N, d)                        # concatenate heads
    return out @ Wo
```
Splitting the projected features into contiguous blocks of `dh` columns is exactly what the per-head reference does with
its slices. Self-attention treats the tokens as a set: permuting the input permutes the output the same way, which is why
ViTs need position embeddings to know where each patch came from. Dividing by $\sqrt{d_h}$ keeps the scores' variance
near 1 so the softmax does not saturate at initialisation.
:::
:::

:::summary
- Recognition needs features **invariant** to nuisance factors (viewpoint, lighting, pose, background) yet **discriminative** for categories; measure it with top-1 and top-5 accuracy and the confusion matrix.
- Convolutions give translation equivariance and global average pooling approximate invariance; every other invariance comes from data, so **data augmentation** decides what a network learns to ignore.
- Depth became trainable through small stacked filters (VGG), **residual connections** (ResNet: the identity path keeps gradients alive) and normalisation.
- **Transfer learning** reuses pretrained features: a linear probe or fine-tuning with a small learning rate.
- **Vision transformers** treat $16 \times 16$ patches as tokens with position embeddings; they have weaker inductive bias, need more data, and their attention cost grows with the square of the token count.
- **Contrastive learning** (InfoNCE) and **CLIP** learn from unlabelled pairs; a shared image–text space allows **zero-shot classification** by cosine similarity to class prompts.
:::
