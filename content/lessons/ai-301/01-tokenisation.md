---
title: "Tokenisation"
minutes: 90
objectives:
  - "Explain why language models read subword tokens rather than characters or words, and what the trade-off costs"
  - "Work with text as Unicode code points and UTF-8 bytes"
  - "Implement byte-level byte-pair encoding (training, encoding and decoding) from scratch"
  - "Compare BPE with WordPiece and the unigram model, and segment a word with the Viterbi algorithm"
  - "Predict how a tokeniser shapes a model's cost and its strange failures with spelling, numbers and other languages"
---

Ask a large language model how many times the letter *r* appears in "strawberry" and, for years, many models confidently
said two. They were not bad at counting; they never saw the letters. Before a model reads a single word, a program called
a **tokeniser** chops the text into pieces from a fixed vocabulary, and "strawberry" typically arrives as two or three chunks
such as `str` + `aw` + `berry`, each just an integer. The same program decides that "1234" may be one token and "1235" two,
that a sentence in Hindi costs several times as many tokens as its English translation, and therefore how much every
request costs and how much text fits in the model's context. This lesson builds a tokeniser from scratch, the same
algorithm (byte-pair encoding) that most current models use, so that you know exactly what the model sees.

## Characters, words or something in between?

A language model is a function from a sequence of integers to a probability distribution over the next integer. Something
must turn text into integers. There are three obvious choices, and the trade-off between them is the whole story.

| Unit | Vocabulary size | Tokens for a typical English sentence of 15 words | Unknown inputs? |
|---|---|---|---|
| Characters (or bytes) | about 100 (256 bytes) | about 80 | never |
| Words | hundreds of thousands, still incomplete | 15 to 18 | yes: new names, typos, code |
| Subwords | 30,000 to 250,000 | about 18 to 22 | never, with a byte fallback |

**Characters** give a tiny vocabulary and can spell anything, but sequences are long. Attention costs grow with the square
of the length, so a character model sees four or five times less text in the same context and spends most of its layers
reassembling words. **Words** give short sequences, but the vocabulary is enormous (every inflection, number and name is
a separate entry), and any word not seen in training becomes a single `<unk>` symbol, losing it entirely.

**Subword tokenisation** sits in between: frequent words become single tokens (`the`, ` model`), rare words are built from
reusable pieces (`un` + `token` + `isable`), and in the worst case a word falls back to individual bytes. Nothing is ever
unknown, and common text is short. The vocabulary of subword pieces is learned from data, which is the subject of this lesson.

Two numbers describe a tokeniser in practice. Its **vocabulary size** $V$ sets the size of the model's embedding table and
output layer: both are $V \times d$ matrices, so with $V = 100{,}000$ and $d = 4096$ they hold 0.4 billion parameters each.
Its **compression** (bytes or characters per token, on some reference text) sets how much text fits in the context and how
many forward passes generation takes. English text with a modern tokeniser averages about four characters per token,
roughly three quarters of a word.

## Text is bytes

Before splitting text we must agree what text *is*. Python strings are sequences of Unicode **code points**: integers from 0 to
1,114,111, one per character, so there are far too many to use as a base vocabulary. Files and networks store text as
**UTF-8**, which encodes each code point as 1 to 4 bytes: ASCII characters take one byte, accented Latin letters two,
most Chinese, Japanese and Hindi characters three, and emoji four.

```python run
text = "naïve café: 日本 😀"
print(len(text), "code points")
data = text.encode("utf-8")
print(len(data), "bytes")
for ch in ["a", "é", "日", "😀"]:
    print(f"{ch!r}: code point {ord(ch):6d} -> UTF-8 bytes {list(ch.encode('utf-8'))}")
print("decoded back:", data.decode("utf-8"))
print("half an emoji is not valid UTF-8:", data[-2:].decode("utf-8", errors="replace"))
```

Starting from the 256 possible byte values gives a **byte-level** tokeniser: a base vocabulary of exactly 256 symbols that
can represent any string in any language (and any binary file). Merges learned on top of those bytes then build up longer
units. The last line above shows the one subtlety: a token boundary can fall in the middle of a multi-byte character, so a
single token need not be valid UTF-8 on its own. Decoding must join the bytes of all tokens first and only then turn bytes
into text.

## Byte-pair encoding

**Byte-pair encoding** (BPE) began as a data-compression trick (Philip Gage, 1994) and was adapted to machine translation by
Sennrich, Haddow and Birch in 2016. GPT-2 (2019) applied it to bytes, and most large language models since use a variant. The
training algorithm is short:

1. Write the training text as a sequence of base symbols (bytes).
2. Count every pair of adjacent symbols.
3. Take the most frequent pair, say `(e, s)`, create a new symbol `es`, and replace every occurrence of the pair by it.
4. Record the **merge** `(e, s) -> es` and repeat from step 2 until the vocabulary reaches the size you want.

Each merge shortens the text and adds one entry to the vocabulary, so the final vocabulary size is 256 plus the number of
merges. The ordered list of merges *is* the tokeniser.

:::example BPE by hand
**Problem.** A corpus contains the word *low* 5 times, *lower* twice, *newest* 6 times and *widest* 3 times (the example of
Sennrich and colleagues). Treat each word separately, starting from its letters, and perform the first six merges.

**Plan.** Because the same word always splits the same way, we only need to keep each distinct word with its count: a pair
inside *newest* counts 6 times.

**Solution.**

1. Count pairs. `l o` and `o w` appear in *low* and *lower*: $5 + 2 = 7$. `w e` appears in *lower* and *newest*: $2 + 6 = 8$.
   `e s` and `s t` appear in *newest* and *widest*: $6 + 3 = 9$. The rest (`e r` 2, `n e` 6, `e w` 6, `w i`, `i d`, `d e` 3) are smaller.
2. The largest count is 9, a tie between `e s` and `s t`; break ties by first occurrence and merge `e s -> es`.
   Now *newest* is `n e w es t` and *widest* is `w i d es t`.
3. Recount: `es t` has count 9, the new maximum. Merge `es t -> est`.
4. `l o` (7) merges to `lo`, then `lo w` (7) to `low`: the whole word *low* is now one token, and *lower* is `low e r`.
5. `n e` (6) merges to `ne`, then `ne w` (6) to `new`: *newest* is `new est`.

After six merges the four words are `low`, `low e r`, `new est` and `w i d est`.

```python run
from collections import Counter

corpus = {tuple("low"): 5, tuple("lower"): 2, tuple("newest"): 6, tuple("widest"): 3}

def merge_word(symbols, pair):
    out, i = [], 0
    while i < len(symbols):
        if i < len(symbols) - 1 and (symbols[i], symbols[i + 1]) == pair:
            out.append(symbols[i] + symbols[i + 1]); i += 2
        else:
            out.append(symbols[i]); i += 1
    return tuple(out)

for step in range(1, 7):
    counts = Counter()
    for symbols, c in corpus.items():
        for pair in zip(symbols, symbols[1:]):
            counts[pair] += c
    best = max(counts, key=counts.get)          # ties: the first pair counted wins
    corpus = {merge_word(s, best): c for s, c in corpus.items()}
    print(f"merge {step}: {best[0]!r} + {best[1]!r} (count {counts[best]})  ->", [" ".join(s) for s in corpus])
```

**Check.** The suffix *est* became a token because it is shared by two frequent words, which is exactly the behaviour we
want: a new word such as *lowest* would now be encoded as `low est`, two meaningful pieces, although it was never seen.
:::

Now the real thing, on bytes. The functions below are a complete byte-level BPE tokeniser in about thirty lines: training,
encoding and decoding.

```python run
from collections import Counter

def pair_counts(ids):
    return Counter(zip(ids, ids[1:]))

def merge(ids, pair, new_id):
    """Replace every occurrence of pair in ids by new_id, scanning left to right."""
    out, i = [], 0
    while i < len(ids):
        if i < len(ids) - 1 and (ids[i], ids[i + 1]) == pair:
            out.append(new_id); i += 2
        else:
            out.append(ids[i]); i += 1
    return out

def train_bpe(text, num_merges):
    ids = list(text.encode("utf-8"))
    merges = {}                                  # (a, b) -> new id, in the order learned
    vocab = {i: bytes([i]) for i in range(256)}  # id -> the bytes it stands for
    for k in range(num_merges):
        counts = pair_counts(ids)
        if not counts:
            break
        pair = max(counts, key=counts.get)
        new_id = 256 + k
        ids = merge(ids, pair, new_id)
        merges[pair] = new_id
        vocab[new_id] = vocab[pair[0]] + vocab[pair[1]]
    return merges, vocab

text = ("the cat sat on the mat. the dog sat on the log. the cat and the dog are friends. "
        "a tokeniser turns the text into tokens, and the model reads the tokens. ") * 4
merges, vocab = train_bpe(text, 30)
print("training text:", len(text.encode()), "bytes")
for (a, b), new in list(merges.items())[:12]:
    print(f"{new}: {vocab[a]!r} + {vocab[b]!r} -> {vocab[new]!r}")
print("...longest tokens learned:", sorted(vocab.values(), key=len)[-5:])
```

The first merges are the most common pairs of this text (` t`, `he`), and they combine at once into the word `b' the'` with
its leading space. Notice that the space travels *with* the following word: in GPT-style tokenisers ` cat` and `cat` are
different tokens. Look also at the longest tokens: because our 612-byte text repeats the same sentences, BPE happily learns
`sat on the mat. the dog` as a single token. That is overfitting to a tiny corpus, and it is also the reason real tokenisers
stop merges at word and punctuation boundaries, as the next section explains.

## Encoding new text and decoding

To **encode** new text, start from its bytes and apply the learned merges in the order they were learned. The safe way is to
look, at every step, for the adjacent pair whose merge has the lowest rank (was learned earliest), merge all its occurrences,
and repeat until no learned pair remains. This reproduces exactly what training would have done to that text. **Decoding** is
a lookup: concatenate the bytes of each id and decode the joined bytes as UTF-8.

```python run
from collections import Counter

def merge(ids, pair, new_id):
    out, i = [], 0
    while i < len(ids):
        if i < len(ids) - 1 and (ids[i], ids[i + 1]) == pair:
            out.append(new_id); i += 2
        else:
            out.append(ids[i]); i += 1
    return out

def train_bpe(text, num_merges):
    ids, merges, vocab = list(text.encode("utf-8")), {}, {i: bytes([i]) for i in range(256)}
    for k in range(num_merges):
        counts = Counter(zip(ids, ids[1:]))
        if not counts:
            break
        pair = max(counts, key=counts.get)
        ids = merge(ids, pair, 256 + k)
        merges[pair] = 256 + k
        vocab[256 + k] = vocab[pair[0]] + vocab[pair[1]]
    return merges, vocab

def encode(text, merges):
    ids = list(text.encode("utf-8"))
    while len(ids) >= 2:
        pairs = set(zip(ids, ids[1:]))
        pair = min(pairs, key=lambda p: merges.get(p, float("inf")))   # earliest-learned merge
        if pair not in merges:
            break
        ids = merge(ids, pair, merges[pair])
    return ids

def decode(ids, vocab):
    return b"".join(vocab[i] for i in ids).decode("utf-8", errors="replace")

text = ("the cat sat on the mat. the dog sat on the log. the cat and the dog are friends. "
        "a tokeniser turns the text into tokens, and the model reads the tokens. ") * 4
merges, vocab = train_bpe(text, 40)

for s in ["the cat sat on the log.", "the zebra ate the tokens", "café 日本"]:
    ids = encode(s, merges)
    pieces = [vocab[i].decode("utf-8", errors="replace") for i in ids]
    print(f"{len(s.encode()):3d} bytes -> {len(ids):3d} tokens:", pieces)
    assert decode(ids, vocab) == s, "round trip must be lossless"
print("round trips all exact")
```

Familiar text compresses well (here even `sat on the ` is one token, an artefact of the repetitive training text); the
unseen word *zebra* falls apart into single letters; the Japanese characters stay as
raw bytes (shown as replacement characters, since single bytes of a three-byte character are not text on their own). Yet
every round trip is exact. That is the guarantee byte-level BPE buys: nothing is ever unknown or lost.

Real tokenisers add three refinements.

* **Pre-tokenisation.** Before BPE runs, a regular expression splits text into chunks (words with their leading space,
  runs of digits, punctuation) and merges never cross a chunk boundary. Without it you would learn tokens like `dog.` and
  `. the`, wasting vocabulary on accidental combinations. GPT-2's pattern separates letters, digits and punctuation; later
  tokenisers also split numbers into groups of at most three digits.
* **Special tokens.** Ids reserved for control symbols such as `<|endoftext|>` (marks document boundaries in pretraining) or
  the role markers of a chat format. They are matched before BPE and can never be produced by ordinary text, which matters for
  security: a user should not be able to type a string that the model reads as a system instruction.
* **Fast training.** Our trainer rescans the whole text for every merge: $O(\text{merges} \times \text{text length})$. Real
  trainers pre-tokenise, count each distinct chunk once (as in the *low/lower* example), and update pair counts incrementally,
  which makes training on gigabytes feasible.

```python run
import re

# A simplified GPT-2-style pre-tokeniser (the real one uses Unicode letter classes, which Python's re lacks).
PATTERN = re.compile(r"'s|'t|'re|'ve|'m|'ll|'d| ?[A-Za-z]+| ?[0-9]{1,3}| ?[^\sA-Za-z0-9]+|\s+(?!\S)|\s+")
for s in ["The model's loss fell to 2.71828 after 12345 steps!", "  two  spaces"]:
    print(PATTERN.findall(s))
```

## Other ways to learn a vocabulary

BPE is not the only subword algorithm. Two others are common, and comparing them sharpens what BPE actually optimises.

**WordPiece** (used by BERT) also merges pairs greedily, but chooses the pair that most increases the likelihood of the training
data under a unigram model, which amounts to the score
$$
\text{score}(a, b) = \frac{\operatorname{count}(ab)}{\operatorname{count}(a)\,\operatorname{count}(b)} .
$$
It prefers pairs whose parts rarely appear apart, rather than pairs that are merely frequent. BERT's tokens mark word-internal
pieces with `##`, as in `token ##isation`.

The **unigram language model** tokeniser (Kudo, 2018, implemented in the SentencePiece library) works the other way round. It
starts from a large vocabulary of candidate pieces, each with a probability $p(x)$, and models a word as a sequence of
independent pieces. Training alternates between fitting the probabilities and pruning the pieces whose removal costs the
least likelihood. To encode a word it picks the most probable segmentation,
$$
\hat{\mathbf{x}} = \arg\max_{x_1 x_2 \cdots x_m = w}\ \sum_{i=1}^m \log p(x_i),
$$
found by dynamic programming over the positions of the word: the **Viterbi algorithm**. Let $\text{best}[j]$ be the highest
log-probability of any segmentation of the first $j$ characters. Then
$$
\text{best}[0] = 0,\qquad \text{best}[j] = \max_{i < j,\ w[i{:}j] \in V}\Big(\text{best}[i] + \log p\big(w[i{:}j]\big)\Big),
$$
and following back-pointers from $\text{best}[n]$ recovers the pieces. Because it has probabilities, the unigram model can
also *sample* segmentations, a regularisation trick called **subword regularisation**: the model sees `token isation` one
time and `tok en isation` the next, and becomes robust to segmentation noise.

:::example Viterbi segmentation
**Problem.** A unigram vocabulary contains these pieces with log-probabilities: `un` $-3$, `related` $-6$, `relate` $-5$,
`d` $-4$, `rel` $-5$, `ated` $-5$, and every single letter $-8$. Find the best segmentation of *unrelated*.

**Plan.** Fill $\text{best}[j]$ for $j = 0, \dots, 9$ and trace back.

**Solution.**

1. $\text{best}[2] = -3$ via `un` (two single letters would cost $-16$).
2. From position 2 the candidates covering the rest are `related` ($-3 - 6 = -9$), `relate` then `d`
   ($-3 - 5 - 4 = -12$) and `rel` then `ated` ($-3 - 5 - 5 = -13$).
3. The best is `un` + `related` with total $-9$.

```python run
import math

logp = {"un": -3, "related": -6, "relate": -5, "d": -4, "rel": -5, "ated": -5}
logp.update({c: -8 for c in "abcdefghijklmnopqrstuvwxyz" if c not in logp})

def viterbi(word, logp):
    n = len(word)
    best = [0.0] + [-math.inf] * n
    back = [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(max(0, j - 10), j):           # pieces of up to 10 characters
            piece = word[i:j]
            if piece in logp and best[i] + logp[piece] > best[j]:
                best[j], back[j] = best[i] + logp[piece], i
    pieces, j = [], n
    while j > 0:
        pieces.append(word[back[j]:j]); j = back[j]
    return pieces[::-1], best[n]

print(viterbi("unrelated", logp))
print(viterbi("relaxed", logp))
```

**Check.** Greedy longest-match from the left would also find `un related` here, but on *relaxed* the only known multi-letter
piece is `rel`, and Viterbi correctly prefers `rel` + four single pieces ($-5 - 8 - 8 - 8 - 4 = -33$) to seven single letters ($-52$). Dynamic programming always
finds the optimum; greedy matching can be fooled when a long first piece leaves an expensive remainder.
:::

## How tokenisation shapes a model

The tokeniser is fixed before pretraining and never changes, so its quirks are baked into everything the model learns.

* **Spelling and counting.** The model sees ` strawberry` as two or three opaque ids. It can learn which letters each
  token contains, but only indirectly, from text that happens to spell words out, so letter-level tasks are surprisingly hard.
* **Arithmetic.** If `1234` is one token and `1235` is two, digits do not line up in columns, and addition must be learned
  separately for every way numbers split. Splitting digits into single digits or fixed groups of three makes arithmetic
  noticeably easier to learn.
* **Unequal languages.** A tokeniser trained mostly on English compresses English well and other scripts poorly. The same
  sentence can cost several times more tokens in Hindi, Amharic or Burmese, which means higher prices, less text in the
  context and less training signal per sentence for speakers of those languages. Larger vocabularies with multilingual
  training data reduce the gap.
* **Under-trained tokens.** A token that was frequent in the tokeniser's training text but almost absent from the model's
  training data keeps a near-random embedding. The famous example, ` SolidGoldMagikarp` (a forum username), made GPT-3-era models
  behave bizarrely when asked to repeat it.
* **Whitespace and boundaries.** `" Hello"` and `"Hello"` are different tokens; ending a prompt with a trailing space forces the
  model to continue from an unusual token boundary, and its outputs get worse. This is called the **token healing** problem.
* **Cost accounting.** Prices, context limits and the scaling laws of lesson 4 are all measured in tokens. When comparing models
  with different tokenisers, compare losses per byte, not per token (lesson 7).

:::example Who pays more?
**Problem.** Train a small BPE tokeniser on English only and measure its compression on English, Spanish and numbers.

**Plan.** Compression = bytes of text divided by number of tokens; higher means cheaper.

**Solution.**

```python run
from collections import Counter

def merge(ids, pair, new_id):
    out, i = [], 0
    while i < len(ids):
        if i < len(ids) - 1 and (ids[i], ids[i + 1]) == pair:
            out.append(new_id); i += 2
        else:
            out.append(ids[i]); i += 1
    return out

def train_bpe(text, num_merges):
    ids, merges = list(text.encode("utf-8")), {}
    for k in range(num_merges):
        counts = Counter(zip(ids, ids[1:]))
        pair = max(counts, key=counts.get)
        ids = merge(ids, pair, 256 + k)
        merges[pair] = 256 + k
    return merges

def encode(text, merges):
    ids = list(text.encode("utf-8"))
    while len(ids) >= 2:
        pair = min(set(zip(ids, ids[1:])), key=lambda p: merges.get(p, float("inf")))
        if pair not in merges:
            break
        ids = merge(ids, pair, merges[pair])
    return ids

english = ("the weather was cold and the river was frozen, so the children walked across the ice to "
           "the other side of the village where their friends were waiting for them with warm bread. ") * 3
merges = train_bpe(english, 60)
tests = {
    "English": "the children were waiting on the other side of the frozen river",
    "Spanish": "los niños esperaban al otro lado del río helado con pan caliente",
    "numbers": "3141592653 2718281828 1414213562 1732050807",
}
for name, s in tests.items():
    n_bytes, n_tok = len(s.encode()), len(encode(s, merges))
    print(f"{name:8s}: {n_bytes:3d} bytes, {n_tok:3d} tokens, {n_bytes / n_tok:.2f} bytes per token")
```

1. English, the training language, compresses best: whole words like ` the` and ` other` are single tokens.
2. Spanish shares the Latin alphabet but few of the merged words, so it compresses less, and accented letters cost two bytes.
3. Random digits barely compress at all.

**Check.** The ordering English > Spanish > digits is what we expected. A real tokeniser trained on billions of words of
many languages narrows these gaps but rarely closes them.
:::

:::warning Common mistakes
1. **Decoding token by token.** Turning each token's bytes into a string separately breaks multi-byte characters into
   replacement symbols. Join all the bytes first, then decode once.
2. **Applying merges in the wrong order.** Encoding must apply merges by their learned rank, not in order of position or
   frequency in the new text; otherwise the same text can tokenise differently from how the model was trained.
3. **Ignoring the leading space.** ` cat` and `cat` are different tokens. Prompts that end in a space, or few-shot examples
   that differ only in spacing, change the model's behaviour.
4. **Comparing perplexities across tokenisers.** A model with longer tokens has fewer, harder predictions per text. Compare
   bits per byte instead.
5. **Counting characters as tokens.** Budgets and prices are in tokens, about four English characters each but many fewer
   for other scripts. Measure with the real tokeniser.
6. **Letting user text produce special tokens.** If your encoder turns the literal string `<|endoftext|>` typed by a user into
   the special id, users can inject control tokens. Encode user text with special tokens disabled.
:::

:::quiz Quick check
- q: "A byte-level BPE tokeniser has 256 base tokens and learns 49,744 merges. How large is its vocabulary, ignoring special tokens?"
  options: ["50,000", "49,744", "256", "It depends on the training text"]
  answer: A
  solution: |
    1. Each merge adds exactly one new token to the vocabulary.
    2. So the vocabulary is $256 + 49{,}744 = 50{,}000$: **A**.
    3. B forgets the 256 byte tokens. C counts only the base. D is wrong: the training text decides *which* tokens are learned, not how many.
- q: "Why does a byte-level tokeniser never need an `<unk>` token?"
  options: ["Every string is a sequence of bytes, and every byte is in the base vocabulary", "Its vocabulary contains every word of every language", "It maps unknown words to the nearest known word", "It deletes characters it does not know"]
  answer: A
  solution: |
    1. UTF-8 turns any text into bytes 0 to 255, and all 256 are base tokens.
    2. In the worst case a string is encoded byte by byte, so nothing is unknown: **A**.
    3. B is impossible; C and D would lose information, which byte-level BPE never does.
- q: "In BPE training, which pair is merged at each step?"
  options: ["The most frequent adjacent pair in the current tokenised text", "The pair with the highest count(ab)/(count(a) count(b))", "The longest pair", "A random pair, weighted by frequency"]
  answer: A
  solution: |
    1. BPE is greedy on raw frequency: count adjacent pairs, merge the most frequent: **A**.
    2. B is WordPiece's score. C and D are not used by any standard algorithm.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["Encoding new text must apply merges in the order they were learned", "Decoding should join all tokens' bytes before converting to text", "A larger vocabulary always makes the model cheaper to run", "The unigram tokeniser finds the most probable segmentation with dynamic programming"]
  answer: [A, B, D]
  solution: |
    1. A is true: applying merges by rank reproduces what training did.
    2. B is true: a token may hold part of a multi-byte character.
    3. C is false: a larger vocabulary shortens sequences but enlarges the embedding and output layers (each $V \times d$), and the output softmax over $V$ classes costs more per token.
    4. D is true: the Viterbi algorithm.
:::

## Exercises

:::exercise [easy] Counting pairs
Write `pair_counts(ids)` returning a dictionary that maps each adjacent pair `(ids[i], ids[i+1])` to the number of times it
occurs. Overlapping pairs count separately: `[1, 1, 1]` has the pair `(1, 1)` twice.

```python starter
def pair_counts(ids):
    pass
```

```python tests
assert pair_counts([1, 2, 3, 1, 2]) == {(1, 2): 2, (2, 3): 1, (3, 1): 1}
assert pair_counts([1, 1, 1]) == {(1, 1): 2}, "overlapping pairs count separately"
assert pair_counts([7]) == {} and pair_counts([]) == {}
assert dict(pair_counts(list(b"aaab"))) == {(97, 97): 2, (97, 98): 1}
```

:::solution
```python
def pair_counts(ids):
    counts = {}
    for pair in zip(ids, ids[1:]):
        counts[pair] = counts.get(pair, 0) + 1
    return counts
```
`zip(ids, ids[1:])` walks through neighbouring elements: position 0 with 1, 1 with 2, and so on, so overlapping pairs are
counted naturally. `collections.Counter(zip(ids, ids[1:]))` does the same in one line.
:::
:::

:::exercise [easy] Applying one merge
Write `merge(ids, pair, new_id)` that scans left to right and replaces each non-overlapping occurrence of `pair` by `new_id`.
After a replacement, continue scanning *after* the pair, so `[5, 5, 5]` with pair `(5, 5)` becomes `[new, 5]`.

```python starter
def merge(ids, pair, new_id):
    pass
```

```python tests
assert merge([1, 2, 3, 1, 2], (1, 2), 9) == [9, 3, 9]
assert merge([5, 5, 5], (5, 5), 7) == [7, 5], "left to right, no overlaps"
assert merge([5, 5, 5, 5], (5, 5), 7) == [7, 7]
assert merge([1, 2], (2, 1), 9) == [1, 2], "a pair that does not occur changes nothing"
assert merge([], (1, 2), 9) == []
```

:::solution
```python
def merge(ids, pair, new_id):
    out, i = [], 0
    while i < len(ids):
        if i < len(ids) - 1 and (ids[i], ids[i + 1]) == pair:
            out.append(new_id)
            i += 2
        else:
            out.append(ids[i])
            i += 1
    return out
```
A `while` loop lets us jump by 2 after a match, which is what makes the scan non-overlapping. The test `i < len(ids) - 1`
stops us reading past the end when looking at `ids[i + 1]`.
:::
:::

:::exercise [medium] The vocabulary from the merges
Given `merges`, a dictionary from pairs of ids to new ids (inserted in the order they were learned, so each new id is built
only from earlier ones), write `build_vocab(merges)` returning a dictionary from every id (0 to 255 and all new ids) to the
`bytes` it stands for. Then write `decode(ids, vocab)` returning the text, with invalid UTF-8 replaced (use
`errors="replace"`).

```python starter
def build_vocab(merges):
    pass

def decode(ids, vocab):
    pass
```

```python tests
merges = {(104, 101): 256, (256, 108): 257, (257, 108): 258, (258, 111): 259}
v = build_vocab(merges)
assert v[65] == b"A" and v[256] == b"he" and v[259] == b"hello"
assert len(v) == 260
assert decode([259, 32, 119, 111, 114, 108, 100], v) == "hello world"
caf = list("café".encode("utf-8"))
assert decode(caf, v) == "café", "join bytes before decoding"
assert decode(caf[:-1], v) == "caf\ufffd", "an incomplete character becomes the replacement character"
```

:::hint
Start from `{i: bytes([i]) for i in range(256)}` and, for each `(a, b), new` in `merges.items()`, set
`vocab[new] = vocab[a] + vocab[b]`. For decoding, `b"".join(...)` then `.decode("utf-8", errors="replace")`.
:::

:::solution
```python
def build_vocab(merges):
    vocab = {i: bytes([i]) for i in range(256)}
    for (a, b), new in merges.items():
        vocab[new] = vocab[a] + vocab[b]
    return vocab

def decode(ids, vocab):
    return b"".join(vocab[i] for i in ids).decode("utf-8", errors="replace")
```
Because dictionaries keep insertion order and every merge only uses ids that exist already, one pass in order builds the whole
table. Decoding the joined bytes, not each token separately, keeps the two bytes of `é` together.
:::
:::

:::exercise [medium] Encoding with learned merges
Write `encode(text, merges)` that turns `text` into token ids: start from its UTF-8 bytes and repeatedly merge the adjacent pair
with the lowest merge id (the earliest learned) until no adjacent pair is in `merges`. A `merge(ids, pair, new_id)` helper is
provided in the starter.

```python starter
def merge(ids, pair, new_id):
    out, i = [], 0
    while i < len(ids):
        if i < len(ids) - 1 and (ids[i], ids[i + 1]) == pair:
            out.append(new_id); i += 2
        else:
            out.append(ids[i]); i += 1
    return out

def encode(text, merges):
    pass
```

```python tests
merges = {(104, 101): 256, (256, 108): 257, (108, 111): 258, (257, 258): 259}
assert encode("hello", merges) == [259], "he -> hel -> lo -> hello"
assert encode("hell", merges) == [257, 108]
assert encode("lo", merges) == [258]
assert encode("", merges) == [] and encode("x", merges) == [120]
assert encode("olleh", merges) == list(b"olleh")
m2 = {(97, 98): 256, (98, 99): 257}
assert encode("abc", m2) == [256, 99], "the earlier merge (a, b) wins over (b, c)"
```

:::hint
In a loop: collect the set of adjacent pairs, pick `min(pairs, key=lambda p: merges.get(p, float("inf")))`, stop if that pair
is not in `merges`, otherwise apply `merge`. Guard against texts of fewer than two tokens.
:::

:::solution
```python
def merge(ids, pair, new_id):
    out, i = [], 0
    while i < len(ids):
        if i < len(ids) - 1 and (ids[i], ids[i + 1]) == pair:
            out.append(new_id); i += 2
        else:
            out.append(ids[i]); i += 1
    return out

def encode(text, merges):
    ids = list(text.encode("utf-8"))
    while len(ids) >= 2:
        pairs = set(zip(ids, ids[1:]))
        pair = min(pairs, key=lambda p: merges.get(p, float("inf")))
        if pair not in merges:
            break
        ids = merge(ids, pair, merges[pair])
    return ids
```
The last test shows why rank matters. In `abc`, both `(a, b)` and `(b, c)` are mergeable, but they overlap; training learned
`(a, b)` first, so in the training text `ab` had already been merged before `bc` was ever counted, and encoding must make the same
choice. Each loop iteration removes at least one token, so the loop ends.
:::
:::

:::exercise [hard] Fast training on word counts
Real trainers pre-tokenise and work with a dictionary of distinct words and their counts. Write
`train_bpe_words(word_counts, num_merges)` where `word_counts` maps strings to counts. Represent each word as a tuple of
single-character strings; at each step count adjacent pairs weighted by word counts, merge the most frequent pair (ties broken
by the pair that comes first in the order you counted them, scanning words in dictionary order and positions left to right),
and stop early if no pairs remain. Return the list of merged pairs as tuples of strings, such as `[("e", "s"), ("es", "t")]`.

```python starter
def train_bpe_words(word_counts, num_merges):
    pass
```

```python tests
words = {"low": 5, "lower": 2, "newest": 6, "widest": 3}
assert train_bpe_words(words, 6) == [("e", "s"), ("es", "t"), ("l", "o"), ("lo", "w"), ("n", "e"), ("ne", "w")]
assert train_bpe_words({"aaaa": 1}, 5) == [("a", "a"), ("aa", "aa")], "stops when each word is one symbol"
assert train_bpe_words({"ab": 3, "bc": 5}, 1) == [("b", "c")]
assert train_bpe_words({"x": 10}, 3) == []
```

:::hint
Keep `corpus = {tuple(w): c for w, c in word_counts.items()}`. A plain `dict` (or `Counter`) remembers insertion order, and
`max(counts, key=counts.get)` returns the first key with the largest count, which gives the required tie-breaking. To merge a
pair inside a tuple, scan with a `while` loop exactly as in the byte version, appending `a + b` (string concatenation) on a match.
:::

:::solution
```python
def train_bpe_words(word_counts, num_merges):
    corpus = {tuple(w): c for w, c in word_counts.items()}
    merges = []
    for _ in range(num_merges):
        counts = {}
        for symbols, c in corpus.items():
            for pair in zip(symbols, symbols[1:]):
                counts[pair] = counts.get(pair, 0) + c
        if not counts:
            break
        best = max(counts, key=counts.get)
        merges.append(best)
        new_corpus = {}
        for symbols, c in corpus.items():
            out, i = [], 0
            while i < len(symbols):
                if i < len(symbols) - 1 and (symbols[i], symbols[i + 1]) == best:
                    out.append(symbols[i] + symbols[i + 1]); i += 2
                else:
                    out.append(symbols[i]); i += 1
            new_corpus[tuple(out)] = new_corpus.get(tuple(out), 0) + c
        corpus = new_corpus
    return merges
```
Working with distinct words is what makes BPE training scale: a web corpus has billions of word occurrences but only millions of
distinct pre-tokenised chunks, and each chunk's pairs are counted once and multiplied by its frequency. Production trainers go one
step further and update only the pair counts touched by each merge instead of recounting everything.
:::
:::

:::exercise [hard] Viterbi segmentation
Write `viterbi(word, logp, max_len=10)` that returns `(pieces, score)`: the segmentation of `word` into pieces from the
dictionary `logp` (piece to log-probability) that maximises the sum of log-probabilities, and that sum. Consider pieces of at
most `max_len` characters. If no segmentation exists, return `(None, -math.inf)`.

```python starter
import math

def viterbi(word, logp, max_len=10):
    pass
```

```python tests
import math
lp = {"un": -3, "related": -6, "relate": -5, "d": -4, "rel": -5, "ated": -5}
lp.update({c: -8 for c in "abcdefghijklmnopqrstuvwxyz" if c not in lp})
assert viterbi("unrelated", lp) == (["un", "related"], -9)
p, s = viterbi("relaxed", lp)
assert p == ["rel", "a", "x", "e", "d"] and s == -5 - 8 - 8 - 8 - 4
assert viterbi("abc", {"a": -1, "b": -1}) == (None, -math.inf), "c cannot be produced"
lp2 = {"ab": -1, "abc": -10, "c": -1, "a": -5, "bc": -1}
assert viterbi("abc", lp2) == (["ab", "c"], -2), "greedy longest match would pick abc"
assert viterbi("", lp2) == ([], 0)
```

:::hint
Use arrays `best` (length `n + 1`, `best[0] = 0`, the rest `-inf`) and `back`. For each end `j` and each start `i` in
`range(max(0, j - max_len), j)`, try the piece `word[i:j]`. At the end, if `best[n]` is `-inf` return `(None, -inf)`; otherwise
follow `back` from `n` to `0` and reverse.
:::

:::solution
```python
import math

def viterbi(word, logp, max_len=10):
    n = len(word)
    best = [0.0] + [-math.inf] * n
    back = [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(max(0, j - max_len), j):
            piece = word[i:j]
            if piece in logp and best[i] + logp[piece] > best[j]:
                best[j], back[j] = best[i] + logp[piece], i
    if best[n] == -math.inf:
        return None, -math.inf
    pieces, j = [], n
    while j > 0:
        pieces.append(word[back[j]:j])
        j = back[j]
    return pieces[::-1], best[n]
```
The table entry `best[j]` depends only on earlier entries, so filling it left to right is correct, and the work is
$O(n \cdot \text{max\_len})$ dictionary lookups. The fourth test shows the difference from greedy matching: taking the long
piece `abc` first costs $-10$, while `ab` + `c` costs $-2$. (In the second test, `rel` + `a x e d` scores $-33$, which beats
seven single letters at $-52$.)
:::
:::

:::summary
- A **tokeniser** turns text into integer ids from a fixed vocabulary; it is fixed before training, so its choices shape cost,
  context length and some odd failures.
- Characters give long sequences, words give unknown tokens; **subword** units balance vocabulary size against sequence length.
- **Byte-level** tokenisers start from the 256 UTF-8 byte values, so any text can be encoded and decoded losslessly.
- **BPE** training repeatedly merges the most frequent adjacent pair; the ordered merge list is the tokeniser. Encoding applies
  merges in learned order; decoding joins bytes, then decodes UTF-8.
- Real tokenisers add **pre-tokenisation** (merges never cross word, digit or punctuation boundaries) and **special tokens**.
- **WordPiece** merges by a likelihood score; the **unigram** model keeps piece probabilities and segments with the **Viterbi**
  algorithm, which also allows sampling segmentations.
- Tokenisation explains weak spelling and arithmetic, unequal costs across languages and under-trained "glitch" tokens; compare
  models across tokenisers in bits per byte.
:::
