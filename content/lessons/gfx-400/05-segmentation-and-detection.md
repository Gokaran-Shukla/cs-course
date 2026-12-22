---
title: "Segmentation and detection"
minutes: 120
objectives:
  - "Segment images classically with Otsu thresholding, connected components and seeded splitting"
  - "Explain dense prediction networks (fully convolutional, encoder–decoder, U-Net) and the transposed convolution"
  - "Detect objects with boxes: IoU, anchors and box regression, non-maximum suppression, one- and two-stage detectors"
  - "Evaluate detectors and segmenters with precision–recall, average precision, IoU and Dice"
  - "Describe set-prediction detectors (DETR) with bipartite matching, and promptable segmentation models"
---

A self-driving car's camera sees a street. "There is a pedestrian in this image" is useless; the car needs to know
*where* every pedestrian is, how far each extends, and which pixels are road. A pathologist counting cancer cells needs
each cell outlined separately, even where two cells touch. Classification (lesson 4) gives one label per image; this
lesson gives labels to regions. **Object detection** finds each object and draws a box around it; **semantic
segmentation** labels every pixel with a class; **instance segmentation** separates individual objects of the same
class; **panoptic segmentation** does both for everything in the scene. We start with classical tools that still solve
many real problems (microscopy, industrial inspection) and then build up the deep-learning systems and, just as
important, how to measure them.

## Classical segmentation: thresholds, components and seeds

When objects differ from the background in brightness, a **threshold** separates them. Nobuyuki Otsu's method (1979)
chooses it automatically: for each candidate threshold $t$, split the histogram into two classes with weights
$\omega_0, \omega_1$ and means $\mu_0, \mu_1$, and pick the $t$ that maximises the **between-class variance**

$$
\sigma_B^2(t) = \omega_0(t)\,\omega_1(t)\,\big(\mu_0(t) - \mu_1(t)\big)^2,
$$

which is the same as minimising the variance within the two classes, since the total variance is fixed. Cumulative sums
make every candidate cost $O(1)$ after one pass over the histogram.

The thresholded mask is then split into **connected components**: maximal groups of foreground pixels linked through
neighbours (4- or 8-connectivity), found by a flood fill or a union-find pass (`scipy.ndimage.label`). **Morphological
operations** clean the mask first: an **opening** (erosion then dilation) removes specks smaller than the structuring
element; a **closing** fills small holes.

Touching objects merge into one component. The standard fix is **seeded splitting**: compute the **distance
transform** (each foreground pixel's distance to the background), whose maxima sit at object centres; use them as seeds;
then assign every pixel to a seed. The **watershed transform** does this assignment by flooding the inverted distance
map from the seeds, so that regions meet along the "ridges"; for round objects, simply assigning each pixel to its
nearest seed gives nearly the same result.

:::example Counting cells that touch
**Problem.** A microscope image shows 18 round cells on a background that gets brighter to the right, with noise. Two
pairs of cells touch. Count the cells.

**Plan.** Otsu threshold, opening, connected components; then seeds from the maxima of the distance transform and a
nearest-seed split.

**Solution.**

```python run
import numpy as np
from scipy import ndimage as ndi
import matplotlib.pyplot as plt

rng = np.random.default_rng(3)
n = 128
yy, xx = np.mgrid[:n, :n]
grid = np.array([(r, c) for r in (19, 49, 79, 109) for c in (19, 49, 79, 109)], float)
centres = grid + rng.uniform(-3, 3, grid.shape)
centres = np.vstack([centres, centres[5] + [0, 13], centres[10] + [12, 5]])   # two cells touching a neighbour
cells = np.zeros((n, n))
for cy, cx in centres:
    cells = np.maximum(cells, ((yy - cy) ** 2 + (xx - cx) ** 2 < 7.5 ** 2) * 1.0)
img = 0.25 + 0.5 * ndi.gaussian_filter(cells, 1.0) + 0.1 * xx / n + rng.normal(0, 0.05, (n, n))

def otsu(img, bins=256):
    hist, edges = np.histogram(img, bins=bins)
    p = hist / hist.sum()
    mids = (edges[:-1] + edges[1:]) / 2
    w0, m0 = np.cumsum(p), np.cumsum(p * mids)          # weight and first moment of the dark class
    w1, total = 1 - w0, m0[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (total * w0 - m0) ** 2 / (w0 * w1)    # = w0 w1 (mu0 - mu1)^2
    return mids[np.nanargmax(np.where(np.isfinite(between), between, np.nan))]

t = otsu(img)
mask = ndi.binary_opening(img > t)
_, n_components = ndi.label(mask)
dist = ndi.gaussian_filter(ndi.distance_transform_edt(mask), 1.0)
seeds = (dist == ndi.maximum_filter(dist, size=9)) & (dist > 3)
markers, n_seeds = ndi.label(seeds)
_, (ri, ci) = ndi.distance_transform_edt(markers == 0, return_indices=True)   # nearest seed for every pixel
cells_found = np.where(mask, markers[ri, ci], 0)
sizes = np.bincount(cells_found.ravel())[1:]
print(f"Otsu threshold {t:.3f}")
print("connected components:", n_components, "| after seeded splitting:", n_seeds, "| true count:", len(centres))
print("cell areas (pixels):", sizes.min(), "to", sizes.max(), "| a disc of radius 7.5 has", round(np.pi * 7.5 ** 2))
fig, ax = plt.subplots(1, 2, figsize=(8, 4))
ax[0].imshow(img, cmap="gray"); ax[0].set_title("image")
ax[1].imshow(cells_found, cmap="tab20", interpolation="nearest"); ax[1].set_title("cells")
for a in ax: a.axis("off")
plt.show()
```

1. Otsu's threshold falls between the background (about 0.25 to 0.35) and the cells (about 0.75 to 0.85), despite the
   brightness gradient.
2. Connected components finds 16 objects: each touching pair counts as one.
3. The distance transform has one maximum per cell, so seeded splitting finds all 18, and every cell's area is close to
   the true $\pi r^2 \approx 177$ pixels.

**Check.** The count is right and the areas are consistent, which you should always check: a seed split that cuts one
cell in two shows up as two half-sized areas. A stronger illumination gradient would defeat a single global threshold;
then subtract a heavily blurred copy of the image first, or use a locally adaptive threshold.
:::

Other classical methods partition by similarity rather than brightness: **k-means** on colour and position (the basis of
**superpixels** such as SLIC), **mean shift**, and **graph cuts**, which minimise an energy with a data term per pixel and
a smoothness term per neighbouring pair exactly, by a minimum cut (the Boykov–Kolmogorov algorithm). Graph-cut ideas
survive as post-processing for neural outputs.

## Dense prediction with fully convolutional networks

A **fully convolutional network** (FCN; Jonathan Long, Evan Shelhamer and Trevor Darrell, 2015) replaces a classifier's
final fully connected layers by convolutions, so it outputs a map of class scores instead of a single vector, and trains
with a **per-pixel cross-entropy**. The difficulty is resolution: the encoder downsamples by 32 to gain context, but
labels are needed at full resolution. Three ideas address it.

* **Upsampling with transposed convolutions.** A strided convolution maps a long input to a short output with a matrix
  $A$; a **transposed convolution** applies $A^\top$, mapping short to long. It is implemented by spreading each input
  value, weighted by the kernel, onto the output with stride $s$ (and is the backward pass of the strided convolution,
  which is why it is sometimes misleadingly called "deconvolution").
* **Skip connections.** The **U-Net** (Olaf Ronneberger, Philipp Fischer and Thomas Brox, 2015, for biomedical images)
  pairs each decoder stage with the encoder stage of the same resolution and concatenates their features, so fine
  detail from early layers reaches the output while context comes from deep ones.
* **Dilated (atrous) convolutions** spread a kernel's taps apart, growing the receptive field without downsampling, as
  in the DeepLab family.

```python run
import numpy as np

def conv1d_stride(x, w, s):
    """'Valid' strided correlation: out[i] = sum_j w[j] x[s*i + j]."""
    k = len(w)
    return np.array([w @ x[s * i:s * i + k] for i in range((len(x) - k) // s + 1)])

def conv1d_transpose(y, w, s, n):
    """The transpose: scatter each y[i], weighted by w, back onto positions s*i .. s*i + k - 1."""
    x = np.zeros(n)
    for i, v in enumerate(y):
        x[s * i:s * i + len(w)] += v * w
    return x

rng = np.random.default_rng(0)
w = rng.normal(size=3); n = 11
x, y = rng.normal(size=n), rng.normal(size=5)
lhs = conv1d_stride(x, w, 2) @ y                # <A x, y>
rhs = x @ conv1d_transpose(y, w, 2, n)          # <x, A^T y>
print(f"<Ax, y> = {lhs:.6f}   <x, A^T y> = {rhs:.6f}   (equal: the transposed convolution is A^T)")

coarse = np.array([0.0, 1.0, 4.0, 9.0, 16.0])
print("upsampled with kernel [0.5, 1, 0.5]:", conv1d_transpose(coarse, np.array([0.5, 1.0, 0.5]), 2, 11)[:9])
```

With the kernel $[\tfrac12, 1, \tfrac12]$ and stride 2, the transposed convolution reproduces the coarse values at the odd
positions and puts the average of neighbouring values at the even positions between them: linear interpolation. A learned kernel can do better than interpolation,
but transposed convolutions with kernel size not divisible by the stride produce **checkerboard artefacts** (uneven
overlap of the scattered kernels), which is why many networks upsample by interpolation and then convolve.

Segmentation is measured per class by the **intersection over union** (**IoU**, or Jaccard index) of predicted and true
masks, $|P \cap G| / |P \cup G|$, averaged over classes as **mIoU**. The **Dice coefficient** $2|P \cap G| / (|P| +
|G|)$ is common in medical imaging; it is a monotonic function of IoU, $D = 2J/(1 + J)$. Both are also used as losses
(**soft Dice**) when the foreground is a tiny fraction of the image, where plain cross-entropy is dominated by the easy
background pixels.

## Object detection

A detector outputs a set of **boxes**, each with a class and a confidence score. Boxes are usually stored as corners
$(x_1, y_1, x_2, y_2)$ or as centre and size $(c_x, c_y, w, h)$. Two boxes are compared by their IoU, and a detection
counts as correct if its IoU with an unclaimed ground-truth box exceeds a threshold, traditionally 0.5.

The oldest approach slides a classifier over every position and scale. The deep-learning lineage started there and made
it efficient:

* **Two-stage detectors.** R-CNN (Ross Girshick and colleagues, 2014) classified about 2,000 **region proposals** per
  image with a CNN. Fast R-CNN shared one feature map and cropped each proposal from it (**RoI pooling**). Faster R-CNN
  (Shaoqing Ren and colleagues, 2015) generated the proposals with a **region proposal network** that scores a fixed set
  of **anchor** boxes, of several sizes and aspect ratios, at every feature-map position.
* **One-stage detectors** (YOLO, SSD, RetinaNet) predict classes and boxes for every anchor directly, in one pass. Most
  anchors are background, and RetinaNet's **focal loss** $-(1 - p_t)^\gamma\log p_t$ down-weights the many easy
  negatives so they do not swamp the few objects.
* **Box regression.** Rather than predicting coordinates directly, the network predicts offsets relative to an anchor
  $(x_a, y_a, w_a, h_a)$: $t_x = (x - x_a)/w_a$, $t_y = (y - y_a)/h_a$, $t_w = \log(w/w_a)$, $t_h = \log(h/h_a)$. These
  are scale-invariant and roughly zero-mean, which makes them easy targets.
* **Non-maximum suppression** (**NMS**). An object fires many overlapping anchors or windows. NMS sorts detections by
  score, keeps the best, deletes all others overlapping it by more than an IoU threshold (often 0.5), and repeats.
* **Feature pyramids.** Small objects are found on high-resolution feature maps and large ones on coarse maps; a
  **feature pyramid network** combines them top-down so every level has strong features.

## Measuring a detector: precision, recall and average precision

Sort all detections by score. Walking down the list, each is a **true positive** (it matches an unclaimed ground-truth
box with IoU at least the threshold) or a **false positive** (no match, or a duplicate of an already-claimed object).
After the first $k$ detections, **precision** is the fraction of them that are true and **recall** the fraction of all
ground-truth objects found. Plotting precision against recall gives the **precision–recall curve**. **Average precision**
(**AP**) summarises it: make the curve monotonic by replacing each precision with the maximum precision at any higher
recall, then take the area under it. **mAP** averages AP over classes; the COCO benchmark also averages over IoU
thresholds from 0.5 to 0.95 in steps of 0.05, which rewards accurate boxes, not just roughly placed ones.

:::example A template detector, from raw scores to AP
**Problem.** An image contains ten crosses of varying contrast, plus five "T" shapes and five squares as distractors,
all in heavy noise. Build a detector for crosses, remove duplicate detections, and measure its AP at IoU 0.5.

**Plan.** Score every position by **normalised cross-correlation** with a cross template (lesson 2's normalised patch
matching, computed with filters). Keep all positions above 0.4 as raw boxes. Apply NMS. Match to the ground truth in
score order and compute the PR curve and AP.

**Solution.**

```python run
import numpy as np
from scipy import ndimage as ndi

rng = np.random.default_rng(7)
n, k = 160, 13
img = np.zeros((n, n))
cross = np.zeros((k, k)); cross[5:8, :] = 1; cross[:, 5:8] = 1
tee = np.zeros((k, k)); tee[0:3, :] = 1; tee[:, 5:8] = 1
square = np.zeros((k, k)); square[2:11, 2:11] = 1
slots = [(r, c) for r in range(10, 140, 26) for c in range(10, 140, 26)]
rng.shuffle(slots)
gt = []
for i, (r, c) in enumerate(slots[:20]):
    r += rng.integers(-3, 4); c += rng.integers(-3, 4)
    shape = cross if i < 10 else (tee if i < 15 else square)
    img[r:r + k, c:c + k] += rng.uniform(0.3, 1.0) * shape
    if i < 10:
        gt.append([c, r, c + k, r + k])                     # boxes as (x1, y1, x2, y2)
img += rng.normal(0, 0.25, img.shape)
gt = np.array(gt, float)

# Normalised cross-correlation at every position, using filters for the local sums
t = cross - cross.mean(); t /= np.linalg.norm(t)
num = ndi.correlate(img, t, mode="constant")
mean = ndi.uniform_filter(img, k, mode="constant")
energy = k * k * (ndi.uniform_filter(img ** 2, k, mode="constant") - mean ** 2)
ncc = num / np.sqrt(np.maximum(energy, 1e-12))

h = k // 2
ys, xs = np.nonzero(ncc > 0.4)
boxes = np.column_stack([xs - h, ys - h, xs + h + 1, ys + h + 1]).astype(float)
scores = ncc[ys, xs]

def iou(a, B):
    x1, y1 = np.maximum(a[0], B[:, 0]), np.maximum(a[1], B[:, 1])
    x2, y2 = np.minimum(a[2], B[:, 2]), np.minimum(a[3], B[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda b: (b[..., 2] - b[..., 0]) * (b[..., 3] - b[..., 1])
    return inter / (area(a) + area(B) - inter)

def nms(boxes, scores, thr=0.3):
    order, keep = np.argsort(-scores), []
    while len(order):
        i = order[0]
        keep.append(i)
        order = order[1:][iou(boxes[i], boxes[order[1:]]) < thr]
    return np.array(keep)

keep = nms(boxes, scores)
print("raw detections above 0.4:", len(boxes), "| after NMS:", len(keep))

b, s = boxes[keep], scores[keep]
b, s = b[np.argsort(-s)], np.sort(s)[::-1]
claimed, tp = np.zeros(len(gt), bool), []
for box in b:
    ov = iou(box, gt); j = int(np.argmax(ov))
    hit = ov[j] >= 0.5 and not claimed[j]
    claimed[j] |= hit
    tp.append(int(hit))
tp = np.array(tp)
recall = np.cumsum(tp) / len(gt)
precision = np.cumsum(tp) / np.arange(1, len(tp) + 1)
print("true/false positives in score order:", tp)
r = np.concatenate([[0], recall, [1]]); p = np.concatenate([[0], precision, [0]])
p = np.maximum.accumulate(p[::-1])[::-1]                    # monotone envelope
ap = np.sum((r[1:] - r[:-1]) * p[1:])
print(f"final recall {recall[-1]:.2f}, AP@0.5 = {ap:.3f}")
```

1. About 90 positions score above 0.4, because each cross is matched at several neighbouring offsets.
2. NMS reduces them to 18 detections, roughly one per shape: the crosses plus some T shapes and squares that partly
   resemble a cross.
3. In score order, the first few detections are all true; then true and false alternate as low-contrast crosses compete
   with distractors.
4. Recall reaches 1.0, every cross is found eventually, but AP is only about 0.82.

**Check.** AP is well below 1 even though recall reaches 1, because the faint crosses score below several distractors:
false positives are interleaved with true ones, and each one lowers the precision of everything after it. To improve it you would need features that separate crosses from T shapes better: exactly the role of learned
features in a modern detector.
:::

## Detection as set prediction

Anchors, box encodings and NMS are hand-designed machinery around the network. **DETR** (Nicolas Carion and colleagues,
2020) removed them: a transformer decoder takes a fixed number of learned **object queries** (say 100) and outputs 100
predictions, each a class (including "no object") and a box. Training needs to know which prediction should match which
ground-truth object, so DETR finds the **minimum-cost bipartite matching** with the **Hungarian algorithm**, using a cost
that combines the predicted class probability, the L1 distance between boxes and a generalised IoU. Unmatched predictions
are trained to say "no object". Because each object has exactly one matched prediction, duplicates are penalised and NMS
is unnecessary. Later variants (Deformable DETR, DINO-DETR) fixed DETR's slow training and weakness on small objects.

```python run
import numpy as np
from scipy.optimize import linear_sum_assignment

# 4 predictions (class probabilities over [cat, dog, no-object] and boxes as cx, cy, w, h) and 2 objects
probs = np.array([[0.7, 0.2, 0.1], [0.1, 0.1, 0.8], [0.2, 0.7, 0.1], [0.6, 0.3, 0.1]])
pred_box = np.array([[0.30, 0.40, 0.20, 0.30], [0.50, 0.50, 0.90, 0.90],
                     [0.72, 0.60, 0.25, 0.30], [0.33, 0.38, 0.22, 0.28]])
gt_label = np.array([0, 1])                        # a cat and a dog
gt_box = np.array([[0.32, 0.39, 0.21, 0.29], [0.70, 0.62, 0.24, 0.31]])

cost = -probs[:, gt_label] + 5.0 * np.abs(pred_box[:, None, :] - gt_box[None, :, :]).sum(-1)
rows, cols = linear_sum_assignment(cost)
print("cost matrix (predictions x objects):\n", np.round(cost, 3))
for r, c in zip(rows, cols):
    print(f"prediction {r} -> object {c} ({['cat', 'dog'][gt_label[c]]})")
print("unmatched predictions, trained to output no-object:", sorted(set(range(4)) - set(rows)))
```

Predictions 0 and 3 both look like the cat. The matching gives the cat to prediction 0, whose class probability is
higher and whose box is almost as close, and trains prediction 3, the near-duplicate, to say "no object" (along with
prediction 1, a vague box covering everything): this is how DETR learns not to produce duplicates.

## Instances, panoptic segmentation and promptable models

**Mask R-CNN** (Kaiming He and colleagues, 2017) adds a small fully convolutional mask head to Faster R-CNN: for each
detected box it predicts a $28 \times 28$ binary mask, giving **instance segmentation**. It introduced **RoIAlign**, which
samples features at exact fractional positions instead of rounding, since rounding misaligns masks by up to half a
feature-map cell. **Panoptic segmentation** (Alexander Kirillov and colleagues) unifies countable **things** (people,
cars), which get instance masks, with amorphous **stuff** (sky, road), which gets semantic labels, so that every pixel has
exactly one label; unified architectures such as Mask2Former handle semantic, instance and panoptic tasks with one design
of mask-predicting queries.

The most recent shift is towards **promptable foundation models**. The **Segment Anything Model** (SAM; Alexander
Kirillov and colleagues, 2023) was trained on over a billion masks and outputs a mask for whatever a prompt indicates, a
click, a box or rough mask, for objects of any category; it has no notion of class. Paired with an open-vocabulary
detector that turns text into boxes (in the spirit of CLIP, lesson 4), it segments "the red mug on the left" without
training on mugs. Typical use of a pretrained instance segmenter in PyTorch (not runnable in the browser):

```python
import torch
from torchvision.io import read_image
from torchvision.models.detection import maskrcnn_resnet50_fpn_v2, MaskRCNN_ResNet50_FPN_V2_Weights

weights = MaskRCNN_ResNet50_FPN_V2_Weights.DEFAULT
model = maskrcnn_resnet50_fpn_v2(weights=weights).eval()
img = read_image("street.jpg")
with torch.no_grad():
    out = model([weights.transforms()(img)])[0]
names = weights.meta["categories"]
for label, score, box in zip(out["labels"], out["scores"], out["boxes"]):
    if score > 0.7:
        print(f"{names[label]:>8s} {score:.2f} {[round(v) for v in box.tolist()]}")
print("masks:", tuple(out["masks"].shape))
```

```text
  person 1.00 [412, 188, 498, 455]
  person 0.99 [127, 201, 186, 430]
 bicycle 0.97 [395, 300, 530, 470]
     car 0.93 [620, 240, 799, 360]
masks: (11, 1, 480, 800)
```

(Typical output for a street photo; detections and scores depend on the image and the library version. The masks are
soft, one per detection including low-scoring ones, and are thresholded at 0.5.)

:::warning Common mistakes
1. **Mixing box formats.** Corners $(x_1, y_1, x_2, y_2)$, corner plus size $(x, y, w, h)$ and centre plus size
   $(c_x, c_y, w, h)$ are all common, as are $(row, col)$ versus $(x, y)$ orders. A wrong guess gives IoUs near zero and a
   detector that "never works". Convert at the boundary and test with one hand-checked box.
2. **Off-by-one areas.** Some code bases treat boxes as inclusive pixel ranges and add 1 to widths; mixing conventions
   shifts IoU slightly and changes AP in the third digit, enough to confuse comparisons.
3. **Counting duplicates as true positives.** Each ground-truth object can be claimed once; a second detection of it is
   a false positive.
4. **Comparing AP numbers computed differently.** PASCAL VOC's 11-point AP, all-point AP and COCO's 101-point AP averaged
   over IoU 0.5 to 0.95 give different numbers for the same detector. Report which.
5. **A single NMS threshold for crowded scenes.** Aggressive NMS deletes real objects that overlap (people in a crowd);
   too lenient leaves duplicates. Tune it, or use a set-prediction detector.
6. **Judging segmentation by pixel accuracy.** If 95% of pixels are background, predicting "background" everywhere
   scores 95%. Use IoU or Dice per class.
:::

:::quiz Quick check
- q: 'Box A is $(0, 0, 4, 4)$ and box B is $(2, 2, 6, 6)$ in $(x_1, y_1, x_2, y_2)$ form. What is their IoU?'
  options: ['$1/7$', '$1/4$', '$1/8$', '$1/2$']
  answer: A
  solution: |
    1. The intersection is $(2, 2, 4, 4)$, area $2 \times 2 = 4$.
    2. Each box has area 16, so the union is $16 + 16 - 4 = 28$.
    3. IoU $= 4 / 28 = 1/7 \approx 0.14$: **A**.
    4. B divides by one box's area (16); C divides by the sum of areas (32) without removing the overlap; D has no basis.
- q: 'A predicted mask has IoU 0.6 with the true mask. What is its Dice coefficient?'
  options: ['0.75', '0.6', '0.3', '0.36']
  answer: A
  solution: |
    1. Dice and IoU are related by $D = 2J/(1 + J)$.
    2. $D = 1.2 / 1.6 = 0.75$: **A**.
    3. Dice is never smaller than IoU (B equates them, C and D are smaller): it counts the intersection twice in the numerator.
- q: 'What does non-maximum suppression do?'
  options: ['Keeps the highest-scoring box and removes other boxes that overlap it strongly, repeatedly', 'Removes all boxes below a score threshold', 'Merges overlapping boxes into their average', 'Keeps only the single best box in the image']
  answer: A
  solution: |
    1. NMS walks down the list sorted by score; each kept box suppresses lower-scoring boxes whose IoU with it exceeds a threshold: **A**.
    2. B is score thresholding, a separate step; C describes box voting, a variant; D would make it impossible to detect two objects.
- q: 'Which statements about DETR-style detectors are true? Select all that apply.'
  type: multi
  options: ['Each ground-truth object is matched to exactly one prediction during training', 'They need non-maximum suppression to remove duplicates', 'The matching is a minimum-cost bipartite matching', 'Predictions that are not matched are trained to output no object']
  answer: [A, C, D]
  solution: |
    1. The Hungarian algorithm finds a one-to-one, minimum-cost assignment between predictions and objects: A and C.
    2. Unmatched predictions get the "no object" class as their target: D.
    3. Because duplicates of a matched object are pushed to "no object", NMS is unnecessary: B is false.
:::

## Exercises

:::exercise [easy] Box IoU
Write `box_iou(a, b)` for two boxes in $(x_1, y_1, x_2, y_2)$ form (with $x_2 > x_1$, $y_2 > y_1$), returning their
intersection over union.

```python starter
def box_iou(a, b):
    pass
```

```python tests
assert abs(box_iou((0, 0, 4, 4), (2, 2, 6, 6)) - 1 / 7) < 1e-12
assert box_iou((0, 0, 1, 1), (2, 2, 3, 3)) == 0, "disjoint boxes"
assert box_iou((0, 0, 2, 2), (2, 0, 4, 2)) == 0, "boxes that only touch"
assert abs(box_iou((1, 1, 3, 3), (1, 1, 3, 3)) - 1) < 1e-12
assert abs(box_iou((0, 0, 4, 2), (1, -1, 2, 5)) - 2 / 12) < 1e-12, "a cross-shaped overlap"
```

:::solution
```python
def box_iou(a, b):
    iw = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    ih = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = iw * ih
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)
```
The intersection of two axis-aligned boxes is a box whose left edge is the larger left edge and right edge the smaller
right edge; clamping the width and height at zero handles disjoint and touching boxes. In the last test the overlap is
$1 \times 2 = 2$ and the union $8 + 6 - 2 = 12$.
:::
:::

:::exercise [easy] IoU and Dice for masks
Write `mask_scores(pred, true)` for two boolean arrays of the same shape, returning `(iou, dice)`. If both masks are
empty, return `(1.0, 1.0)`.

```python starter
import numpy as np

def mask_scores(pred, true):
    pass
```

```python tests
import numpy as np
a = np.zeros((4, 4), bool); a[:2, :2] = True
b = np.zeros((4, 4), bool); b[:2, 1:3] = True
iou, dice = mask_scores(a, b)
assert np.isclose(iou, 2 / 6) and np.isclose(dice, 4 / 8)
assert mask_scores(np.zeros((3, 3), bool), np.zeros((3, 3), bool)) == (1.0, 1.0)
rng = np.random.default_rng(0)
p, t = rng.random((20, 20)) > 0.5, rng.random((20, 20)) > 0.5
i, d = mask_scores(p, t)
assert np.isclose(d, 2 * i / (1 + i)), "Dice = 2 IoU / (1 + IoU)"
```

:::solution
```python
import numpy as np

def mask_scores(pred, true):
    pred, true = np.asarray(pred, bool), np.asarray(true, bool)
    inter = np.logical_and(pred, true).sum()
    union = np.logical_or(pred, true).sum()
    total = pred.sum() + true.sum()
    if union == 0:
        return (1.0, 1.0)
    return (inter / union, 2 * inter / total)
```
With $I$ the intersection and $U$ the union, $|P| + |G| = U + I$, so $D = 2I/(U + I) = 2J/(1 + J)$ with $J = I/U$. The
empty-masks convention matters in practice: an image with no tumour, correctly predicted empty, should score perfectly,
not divide by zero.
:::
:::

:::exercise [medium] Non-maximum suppression
Write `nms(boxes, scores, thr)` that returns the indices of the kept boxes (in decreasing score order). `boxes` is
N x 4 in $(x_1, y_1, x_2, y_2)$ form. A box is suppressed if its IoU with an already kept box is greater than `thr`.

```python starter
import numpy as np

def nms(boxes, scores, thr):
    pass
```

```python tests
import numpy as np
boxes = np.array([[0, 0, 10, 10], [1, 1, 11, 11], [20, 20, 30, 30], [0, 0, 10, 9], [21, 19, 31, 29]], float)
scores = np.array([0.9, 0.8, 0.7, 0.95, 0.6])
assert list(nms(boxes, scores, 0.5)) == [3, 2], list(nms(boxes, scores, 0.5))
assert list(nms(boxes, scores, 0.99)) == [3, 0, 1, 2, 4], "a high threshold keeps everything"
assert list(nms(np.zeros((0, 4)), np.zeros(0), 0.5)) == []
```

:::hint
Sort indices by decreasing score. Take the first, keep it, compute its IoU with all the remaining ones (vectorised), and
keep only those with IoU at most `thr` for the next round.
:::

:::solution
```python
import numpy as np

def _iou_one_to_many(a, B):
    x1, y1 = np.maximum(a[0], B[:, 0]), np.maximum(a[1], B[:, 1])
    x2, y2 = np.minimum(a[2], B[:, 2]), np.minimum(a[3], B[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_B = (B[:, 2] - B[:, 0]) * (B[:, 3] - B[:, 1])
    return inter / (area_a + area_B - inter)

def nms(boxes, scores, thr):
    order = list(np.argsort(-np.asarray(scores)))
    keep = []
    while order:
        i = order.pop(0)
        keep.append(int(i))
        if order:
            ious = _iou_one_to_many(boxes[i], boxes[order])
            order = [j for j, o in zip(order, ious) if o <= thr]
    return keep
```
Box 3 (score 0.95) suppresses boxes 0 and 1, which overlap it heavily; box 2 survives and suppresses box 4. The greedy
algorithm is $O(N^2)$ in the worst case; libraries run it per class, on the GPU, after discarding low scores.
:::
:::

:::exercise [medium] Otsu's threshold
Write `otsu(values, bins=256)` returning the threshold (a bin centre) that maximises the between-class variance of the
histogram of `values`. Use cumulative sums, not a loop over thresholds.

```python starter
import numpy as np

def otsu(values, bins=256):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
v = np.concatenate([rng.normal(0.2, 0.05, 5000), rng.normal(0.8, 0.05, 5000)])
t = otsu(v)
assert 0.35 < t < 0.65, f"threshold in the gap between the two modes, got {t}"
v2 = np.concatenate([rng.normal(0.2, 0.05, 9000), rng.normal(0.8, 0.05, 1000)])
assert 0.3 < otsu(v2) < 0.7, "unequal classes still separate"
def brute(v, bins=256):
    hist, edges = np.histogram(v, bins=bins); mids = (edges[:-1] + edges[1:]) / 2
    best, bt = -1, None
    for i in range(bins - 1):
        a, b = hist[:i + 1], hist[i + 1:]
        if a.sum() == 0 or b.sum() == 0: continue
        w0, w1 = a.sum() / hist.sum(), b.sum() / hist.sum()
        m0, m1 = (a * mids[:i + 1]).sum() / a.sum(), (b * mids[i + 1:]).sum() / b.sum()
        s = w0 * w1 * (m0 - m1) ** 2
        if s > best: best, bt = s, mids[i]
    return bt
x = rng.random(3000) ** 2
assert np.isclose(otsu(x, 64), brute(x, 64)), "must match the definition"
```

:::hint
With $p_i$ the bin probabilities and $m_i$ the bin centres, $\omega_0(t) = \sum_{i \le t} p_i$ and $\mu_{0,\text{sum}}(t)
= \sum_{i \le t} p_i m_i$ are cumulative sums. If $\mu_T$ is the total mean, then
$\sigma_B^2 = (\mu_T\omega_0 - \mu_{0,\text{sum}})^2 / (\omega_0(1 - \omega_0))$. Ignore thresholds where a class is empty.
:::

:::solution
```python
import numpy as np

def otsu(values, bins=256):
    hist, edges = np.histogram(values, bins=bins)
    p = hist / hist.sum()
    mids = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(p)
    m0 = np.cumsum(p * mids)
    total = m0[-1]
    w1 = 1 - w0
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (total * w0 - m0) ** 2 / (w0 * w1)
    between[(w0 <= 1e-12) | (w1 <= 1e-12)] = -1
    return mids[np.argmax(between)]
```
Why the formula: $\mu_0 = m_0/\omega_0$, $\mu_1 = (\mu_T - m_0)/\omega_1$, so $\mu_0 - \mu_1 = (\mu_T\omega_0 - m_0)/(\omega_0
\omega_1)$ and $\omega_0\omega_1(\mu_0 - \mu_1)^2$ simplifies to the expression above. The threshold $t$ includes bin
$t$ in the dark class, matching the brute-force definition in the tests.
:::
:::

:::exercise [hard] Average precision
Write `average_precision(scores, is_tp, n_gt)`: given the score of every detection, whether each is a true positive
(already decided by matching), and the number of ground-truth objects, return the all-point interpolated AP: sort by
decreasing score, compute precision and recall after each detection, replace each precision by the maximum precision at
equal or higher recall, and sum precision times the recall increments.

```python starter
import numpy as np

def average_precision(scores, is_tp, n_gt):
    pass
```

```python tests
import numpy as np
assert np.isclose(average_precision([0.9, 0.8, 0.7], [1, 1, 1], 3), 1.0), "perfect detector"
assert np.isclose(average_precision([0.9, 0.8], [1, 1], 4), 0.5), "half the objects found, no false positives"
# order: TP, FP, TP with 2 objects: precision 1, 0.5, 0.667; recall 0.5, 0.5, 1
assert np.isclose(average_precision([0.9, 0.8, 0.7], [1, 0, 1], 2), 0.5 * 1 + 0.5 * (2 / 3))
assert np.isclose(average_precision([0.7, 0.9, 0.8], [1, 1, 0], 2), 0.5 * 1 + 0.5 * (2 / 3)), "sort by score first"
assert np.isclose(average_precision([0.5, 0.4], [0, 0], 3), 0.0)
```

:::hint
After sorting, `cumsum(is_tp)` counts true positives so far. Prepend recall 0 and append nothing at the end; make
precision monotone by a reverse running maximum (`np.maximum.accumulate` on the reversed array); then add up
`(recall[k] - recall[k-1]) * precision[k]`.
:::

:::solution
```python
import numpy as np

def average_precision(scores, is_tp, n_gt):
    order = np.argsort(-np.asarray(scores, float), kind="stable")
    tp = np.asarray(is_tp, float)[order]
    ctp = np.cumsum(tp)
    recall = ctp / n_gt
    precision = ctp / np.arange(1, len(tp) + 1)
    precision = np.maximum.accumulate(precision[::-1])[::-1]     # best precision at this recall or beyond
    recall = np.concatenate([[0.0], recall])
    return float(np.sum((recall[1:] - recall[:-1]) * precision))
```
A false positive leaves recall unchanged, so it contributes no area directly; it lowers the precision of every later
point, which is what costs AP. The monotone envelope reflects the fact that a user could always choose the score threshold
that gives the best precision for at least that recall. Missed objects (recall never reaching 1) simply leave area
uncovered.
:::
:::

:::exercise [hard] Hungarian matching for a set-prediction detector
Write `match(probs, pred_boxes, gt_labels, gt_boxes, w_box=5.0)` that returns a list of `(prediction, object)` pairs,
sorted by object index, minimising the total cost $-p_{\text{pred}}(\text{label}) + w_{\text{box}}\,\lVert\mathbf{b}_
{\text{pred}} - \mathbf{b}_{\text{obj}}\rVert_1$, with each object matched to exactly one distinct prediction. There are
at least as many predictions as objects. Use `scipy.optimize.linear_sum_assignment`.

```python starter
import numpy as np
from scipy.optimize import linear_sum_assignment

def match(probs, pred_boxes, gt_labels, gt_boxes, w_box=5.0):
    pass
```

```python tests
import numpy as np
from itertools import permutations
rng = np.random.default_rng(0)
for trial in range(20):
    P, G, C = 6, 3, 4
    probs = rng.dirichlet(np.ones(C), P)
    pb, gb = rng.random((P, 4)), rng.random((G, 4))
    gl = rng.integers(0, C, G)
    pairs = match(probs, pb, gl, gb)
    assert [o for _, o in pairs] == list(range(G)), "one pair per object, sorted by object"
    assert len({p for p, _ in pairs}) == G, "distinct predictions"
    cost = lambda p, o: -probs[p, gl[o]] + 5.0 * np.abs(pb[p] - gb[o]).sum()
    total = sum(cost(p, o) for p, o in pairs)
    best = min(sum(cost(p, o) for o, p in enumerate(perm)) for perm in permutations(range(P), G))
    assert np.isclose(total, best), "must be the minimum-cost assignment"
```

:::hint
Build the cost matrix `C[p, o]` with fancy indexing (`probs[:, gt_labels]`) and broadcasting for the L1 distances. The
assignment function returns row and column indices of the optimal matching for a rectangular matrix.
:::

:::solution
```python
import numpy as np
from scipy.optimize import linear_sum_assignment

def match(probs, pred_boxes, gt_labels, gt_boxes, w_box=5.0):
    cls_cost = -probs[:, gt_labels]                                          # (P, G)
    box_cost = np.abs(pred_boxes[:, None, :] - gt_boxes[None, :, :]).sum(-1) # (P, G)
    rows, cols = linear_sum_assignment(cls_cost + w_box * box_cost)
    return sorted(((int(r), int(c)) for r, c in zip(rows, cols)), key=lambda rc: rc[1])
```
`probs[:, gt_labels]` picks, for every prediction, the probability it gives to each object's class. The Hungarian
algorithm solves the assignment in $O(n^3)$ time; brute force over permutations, as in the test, grows factorially. DETR
adds a generalised-IoU term to the cost, and computes the loss only through the matched pairs plus the "no object" class
for the rest.
:::
:::

:::summary
- **Otsu's threshold** maximises between-class variance; **connected components** count objects; distance-transform **seeds** split touching objects (the idea of the **watershed**).
- **Fully convolutional networks** predict per pixel; **transposed convolutions** ($A^\top$ of a strided convolution) and **U-Net** skip connections restore resolution; measure with per-class **IoU**/mIoU or **Dice** $= 2J/(1+J)$.
- Detectors predict boxes from **anchors** with log-scale offsets, in two stages (proposals, then classification: Faster R-CNN) or one (YOLO, SSD, RetinaNet with focal loss), and remove duplicates with **NMS**.
- **Average precision** is the area under the monotone precision–recall curve; COCO averages it over IoU thresholds from 0.5 to 0.95.
- **DETR** predicts a set: **Hungarian matching** assigns one prediction per object, so duplicates are trained away and NMS disappears.
- **Instance**, **semantic** and **panoptic** segmentation differ in whether objects are separated and whether every pixel is labelled; promptable models like **SAM** segment anything a click or box points at.
:::
