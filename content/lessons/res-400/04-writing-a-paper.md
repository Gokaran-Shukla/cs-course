---
title: "Writing a paper"
minutes: 90
objectives:
  - "Plan a paper around one key idea, with an introduction that states refutable contributions"
  - "Write an abstract that moves from context to gap to contribution to evidence"
  - "Revise sentences for clarity: actors as subjects, old before new, few nominalisations, consistent terms"
  - "Compute simple text statistics (sentence length, syllables, Flesch reading ease, passive candidates) and know their limits"
  - "Apply the norms of authorship and integrity in writing"
---

A reviewer has eleven papers to review this week and opens yours on a train. They will read
the title and the abstract, skim the introduction, glance at the main figure, and form an
opinion in about five minutes. The rest of the reading will mostly look for evidence for
that first opinion. If your key idea is not clear by the end of the first page, the most
brilliant result in Section 5 will be read by someone already looking for reasons to reject.
Writing is not the packaging around research; for most readers it *is* the research. This
lesson is about writing papers that are understood: how to structure them, how to write the
two parts everyone reads (the abstract and the introduction), and how to write sentences
that do not make the reader work.

## Write to think, around one idea

Simon Peyton Jones, in his widely watched talk *How to Write a Great Research Paper*, makes a
claim that surprises most students: **write the paper first**, or at least early, not after
the research is "finished". Writing forces you to say what the idea is, which exposes gaps in
the argument and tells you which experiments you actually need. A paper outline written in
week two is a research plan.

His second rule is that a paper should convey **one clear, sharp idea**. You may have done
many things; the paper is about the one that matters. A useful test: can you state your key
idea in one or two sentences, to a colleague in the corridor? If not, you are not ready to
write the introduction, and possibly not ready to run the final experiments.

The standard structure of an empirical computer science paper follows from that idea:

| Section | Job | Reader's question it answers |
|---|---|---|
| Title | name the idea or result | Is this for me? |
| Abstract | the whole paper in 150 to 250 words | What did they do, and does it work? |
| Introduction | problem, why it matters, why it is hard, what you did, contributions | Why should I keep reading? |
| Background / motivation | just enough context and a motivating example | What do I need to know? |
| Design / method | the idea in detail, example first | How does it work? |
| Evaluation | evidence for each claimed contribution | Does it really work, and when not? |
| Related work | how it differs from what exists | Is it new? |
| Conclusion | what we now know, limits, what next | What do I take away? |

Theory papers swap "evaluation" for theorems and proofs; systems papers often add an
"implementation" section. The principle is the same: every section serves the key idea.

Peyton Jones suggests placing related work *late*, after the reader understands your idea,
so that comparisons make sense, except when the reader needs prior work to understand the
problem at all. Many venues and fields have conventions; follow your venue's, but know why.

## The introduction: a contract with the reader

A strong introduction often has four moves, roughly one paragraph each:

1. **The problem**, and why it matters, concretely (with a number or an example).
2. **Why it is hard**, and why existing approaches fall short.
3. **Your idea**, at a level anyone in the field can follow.
4. **Contributions**, as a bulleted list, each pointing to the section that supports it.

The contribution list is the most important paragraph in the paper. Each bullet should be a
**refutable claim**: a statement that the evidence could prove false. "We study caching"
cannot be refuted; it claims nothing. "We show that online training reduces origin traffic
by 9 to 17% on three production traces (Section 5)" can be. Refutable claims tell the
reviewer exactly what to check, and a reviewer who finds them all supported has little
ground to reject.

:::example Turning activities into contributions
**Problem.** A draft lists its contributions like this:

* We look at cache admission in content delivery networks.
* We develop a new learning-based approach.
* We perform extensive experiments.

Rewrite them as refutable claims.

**Plan.** For each bullet ask: what exactly is new, what number or property shows it, and
where in the paper is the evidence?

**Solution.**

1. "We look at" describes an activity. What did the looking *find*? Suppose Section 2's trace
   study found that popularity shifts quickly. Claim: *We show, on traces from three content
   delivery networks, that the set of the 1% most requested objects changes by over half
   within an hour (Section 2), so policies trained offline go stale.*
2. "A new learning-based approach" gives no property. Claim: *We present Sieve, an admission
   policy that trains a gradient-boosted model online, needs no offline training, and adds
   under 2 µs per request (Section 3).*
3. "Extensive experiments" is a promise, not a result. Claim: *Sieve reduces bytes fetched
   from the origin by 9 to 17% compared with the best of five existing policies, and by up
   to 31% during flash crowds (Section 5).*

**Check.** Each new bullet could be false: the popularity shift could be smaller, the
overhead larger, the savings absent. Each names its section. A reviewer now knows what to
check, and so do you: if any claim is not supported by your data, you have found your next
experiment before submission rather than in the reviews.
:::

## The abstract

The abstract is read by perhaps a hundred times as many people as the paper. It has a
standard shape, a sequence of **moves**:

| Move | Purpose | Typical length |
|---|---|---|
| Context | the area and why it matters | 1 sentence |
| Gap | what is missing or wrong with current approaches | 1 to 2 sentences |
| Contribution | what you did (the key idea) | 1 to 2 sentences |
| Evidence | the main results, **with numbers** | 1 to 2 sentences |
| Implication | why it matters, what it enables | 1 sentence |

Two rules make abstracts much better. First, **numbers beat adjectives**: "reduces latency
by 38% at the 99th percentile" says more than "significantly improves performance". Second,
the abstract should be **self-contained**: no citations, no undefined acronyms, no "in this
paper we will discuss", which spends words saying nothing.

## Clear sentences

Most unclear technical prose is unclear for a few predictable reasons. George Gopen and
Judith Swan's article *The Science of Scientific Writing* (1990) explains them in terms of
what readers *expect* to find where:

* **Put the actor in the subject and the action in the verb.** "The model decides" rather
  than "The decision is made by the model" or "Decision-making is performed by the model".
* **Keep the subject close to its verb.** A long phrase between them makes the reader hold
  the subject in mind while waiting for the verb.
* **Old information first, new information last.** Start a sentence with what the reader
  already knows (linking back to the previous sentence) and end with what is new. The end of
  the sentence, the **stress position**, is where readers expect the important part.
* **Avoid nominalisations.** A **nominalisation** turns a verb into a noun: "perform an
  optimisation of" for "optimise", "make a determination" for "decide". They need extra
  verbs, hide who acts, and lengthen sentences.
* **Use one term for one concept.** In fiction, varying words is elegant. In technical writing,
  if you write "node" in one paragraph and "server" in the next, the reader assumes you mean
  two different things.
* **Give an example before the general rule.** Peyton Jones's advice: readers understand a
  concrete instance first and generalise from it.

The **passive voice** ("the data were collected") is not wrong. It is useful when the actor
is unknown or unimportant ("the packets are dropped"). But habitual passives hide who did
what, and in a method section that matters: "the threshold was chosen" leaves the reader
asking how, and by whom.

## Measuring prose (and the limits of measuring)

Some properties of prose can be counted. **Readability formulas** combine sentence length
and word length into one score. The best known, the **Flesch reading ease** (Rudolf Flesch,
1948), is

$$ \text{FRE} = 206.835 - 1.015\,\frac{\text{words}}{\text{sentences}}
                       - 84.6\,\frac{\text{syllables}}{\text{words}} . $$

Higher means easier: around 60 to 70 is plain English, below 30 is very hard. Technical
papers score low partly because technical terms are long, which no amount of editing can
fix. So use such scores to **compare drafts of the same text**, never to judge a paper
against a target number.

Counting syllables needs a rule. English spelling makes this hard, so we use a heuristic:
count groups of consecutive vowels (with *y* counting as a vowel), then subtract one for a
silent final *e* (but not *-le*, as in "table") and for a silent *-ed* (but not *-ted* or
*-ded*, as in "tested"), never going below one. It is wrong for some words ("algorithm"
gets 3 instead of 4), but its errors are similar across drafts.

```python run
import re

def syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("ed") and not w.endswith(("ted", "ded")) and n > 1:
        n -= 1                                   # silent -ed: "used", "learned"
    elif w.endswith("e") and not w.endswith("le") and n > 1:
        n -= 1                                   # silent -e: "code", "cache"
    return max(1, n)

def split_sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]

def words(text):
    return re.findall(r"[A-Za-z]+(?:['-][A-Za-z]+)*", text)

def flesch(text):
    s, w = split_sentences(text), words(text)
    syl = sum(syllables(x) for x in w)
    return 206.835 - 1.015 * len(w) / len(s) - 84.6 * syl / len(w)

for w in ["code", "table", "used", "tested", "cache", "queue", "system", "algorithm"]:
    print(f"{w:10s} {syllables(w)}")
print(split_sentences("We cache objects. Does it help? Yes! It does."))
```

A few other signals are worth flagging automatically, as *candidates* for a human to look
at: very long sentences, likely passives (a form of *be* followed by a past participle),
nominalisations, and vague intensifiers ("very", "clearly", "significantly" without a
statistical test).

```python run
import re

BE = r"(?:am|is|are|was|were|be|been|being)"
IRREGULAR = "shown given done known seen taken chosen written made found built kept held sent"
PASSIVE = re.compile(rf"\b{BE}\s+(?:\w+ly\s+)?(?:\w+ed|{'|'.join(IRREGULAR.split())})\b", re.I)
NOMINAL = re.compile(r"\b\w{4,}(?:tion|ment|ance|ence)s?\b", re.I)
VAGUE = re.compile(r"\b(?:very|quite|clearly|obviously|significant(?:ly)?|extremely|novel)\b", re.I)

def flags(text):
    return {"passive": PASSIVE.findall(text),
            "nominal": NOMINAL.findall(text),
            "vague": VAGUE.findall(text)}

draft = ("The utilisation of a learned model for the determination of admission decisions "
         "was found to result in a very significant reduction of the bytes that are "
         "required to be fetched from the origin.")
for kind, hits in flags(draft).items():
    print(f"{kind:8s} {hits}")
```

:::example Revising a paragraph, with numbers
**Problem.** Here is a sentence from a draft evaluation section. Revise it, and use the
text statistics to check that the revision is easier to read without losing content.

> *The utilisation of a learned model for the determination of admission decisions was found
> by us to result in a reduction of the quantity of bytes that are required to be fetched
> from the origin server, which is a significant improvement in terms of efficiency.*

**Plan.** Find the actor (we, or the model), the real verbs hidden in nominalisations
(*utilise*, *determine*, *reduce*), and the missing number ("significant" how?). Then
rewrite with the actor as subject and the number at the end, in the stress position.

**Solution.**

1. Nominalisations: *utilisation*, *determination*, *reduction*. The real actions are *use*,
   *decide*, *reduce*.
2. Passives: *was found*, *are required to be fetched*. The actor of *found* is "we", which is
   implied anyway.
3. "Significant improvement in terms of efficiency" is vague. The draft's own table says 12%.
4. Rewrite: *We use a learned model to decide which objects to admit. It cuts the bytes
   fetched from the origin by 12%.*

```python run
import re

def syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("ed") and not w.endswith(("ted", "ded")) and n > 1:
        n -= 1
    elif w.endswith("e") and not w.endswith("le") and n > 1:
        n -= 1
    return max(1, n)

def split_sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]

def words(text):
    return re.findall(r"[A-Za-z]+(?:['-][A-Za-z]+)*", text)

def stats(text):
    s, w = split_sentences(text), words(text)
    syl = sum(syllables(x) for x in w)
    fre = 206.835 - 1.015 * len(w) / len(s) - 84.6 * syl / len(w)
    return len(s), len(w), len(w) / len(s), fre

before = ("The utilisation of a learned model for the determination of admission decisions "
          "was found by us to result in a reduction of the quantity of bytes that are "
          "required to be fetched from the origin server, which is a significant improvement "
          "in terms of efficiency.")
after = ("We use a learned model to decide which objects to admit. "
         "It cuts the bytes fetched from the origin by 12%.")
for name, t in [("before", before), ("after", after)]:
    n_s, n_w, wps, fre = stats(t)
    print(f"{name}: {n_s} sentence(s), {n_w} words, {wps:.1f} words/sentence, Flesch {fre:.0f}")
```

**Check.** The revision says more (it adds the number) in less than half the words, and its
Flesch score rises from about 16 (very hard) to about 82 (easy). The score confirms what a
careful reader would feel; it did not do the revising. Note also what the revision keeps:
the technical terms *origin* and *admit* stay, because they are the field's precise words.
:::

## The writing process, authorship and integrity

**Revise in passes, like reading.** One pass for structure (does every section serve the
key idea?), one for paragraphs (does each have one point, stated in its first sentence?),
one for sentences, one for typos. A **reverse outline** helps with the first two: write
down the point of each paragraph in a few words, then read just that list. If the list does
not make an argument, neither does the paper.

**Get fresh eyes.** Ask someone outside your project to read the draft and tell you, in
their words, what the key idea and contributions are. Where their summary differs from
yours, the paper is unclear. Peyton Jones's advice is to treat each reader's confusion as a
bug in the paper, not in the reader, and to use each friendly reader only once, because a
second reading is no longer fresh.

**Authorship.** An **author** is someone who made a substantial intellectual contribution to
the work and who can take responsibility for (part of) it. Running a server or providing
funding alone usually earns an acknowledgement, not authorship. Many venues ask for a
statement of who did what, often using the **CRediT** taxonomy of 14 contributor roles
(conceptualisation, software, writing, and so on). Author **order** conventions differ:
in much of computer science the first author did most of the work and the last author led
the group, while theoretical computer science often lists authors alphabetically. Discuss
order early, and again if contributions change.

**Integrity in writing.** Three rules are non-negotiable:

* **No plagiarism**: never present others' words or ideas as yours. Paraphrasing a source
  closely without citing it is plagiarism too.
* **No duplicate submission or undisclosed self-reuse**: do not submit the same work to two
  venues at once, and disclose substantial overlap with your own earlier papers.
* **Disclose tool use as your venue requires**: many venues now set rules for AI writing
  assistants. Typically they cannot be authors, and you remain responsible for every word
  and every citation, including checking that each cited paper exists and says what you
  claim.

:::warning Common mistakes
1. **Writing last.** Leaving writing until the experiments are "done" means discovering
   too late that a key experiment is missing. Draft the introduction early.
2. **Several ideas, none sharp.** A paper that is about everything is remembered for
   nothing. Find the one idea and cut what does not serve it.
3. **Contributions that are activities.** "We study", "we explore", "we perform experiments"
   cannot be refuted. State results, with numbers and section pointers.
4. **Adjectives instead of numbers.** "Significantly faster" invites the question "how
   much, and is it statistically significant?". Give the number and its uncertainty.
5. **Synonyms for one concept.** Pick a term, define it, and keep it.
6. **Chasing a readability score.** Formulas count length, not clarity. Use them to compare
   your own drafts and to spot the worst sentences, not as a target.
:::

:::quiz Quick check
- q: "Which of these is a refutable contribution?"
  options: ["We investigate garbage collection pauses.", "We propose a novel and efficient collector.", "Our collector cuts 99th-percentile pause time by 40% on eight benchmarks (Section 5).", "We perform an extensive evaluation."]
  answer: C
  solution: |
    1. A refutable claim states something the evidence could show to be false.
    2. C names a quantity (99th-percentile pause), a size (40%), a setting (eight benchmarks) and where the evidence is: it could be false, so it is refutable.
    3. A and D describe activities, not results. B uses adjectives ("novel", "efficient") without any measurable property.
    4. So the answer is **C**.
- q: "Using the formula FRE = 206.835 − 1.015 × (words/sentences) − 84.6 × (syllables/words), which change raises (improves) the score? Select all that apply."
  type: multi
  options: ["Splitting long sentences into shorter ones", "Replacing short words with longer synonyms", "Replacing nominalisations like 'utilisation' with verbs like 'use'", "Adding more syllables per word"]
  answer: [A, C]
  solution: |
    1. Both terms are subtracted, so lowering words per sentence or syllables per word raises the score.
    2. A lowers words per sentence: raises the score.
    3. C replaces long words (5 syllables in "utilisation") with short ones ("use"): lowers syllables per word, raises the score.
    4. B and D raise syllables per word, which lowers the score.
- q: "According to Gopen and Swan, where in a sentence do readers expect the new, important information?"
  options: ["At the start, in the subject", "At the end, in the stress position", "In a parenthesis in the middle", "In a footnote"]
  answer: B
  solution: |
    1. Readers expect a sentence to start with familiar information that links back, and to end with what is new.
    2. The end of the sentence is the **stress position**: **B**.
    3. A is where the old, linking information goes; C and D bury information where readers give it least weight.
- q: "Which of these, on their own, usually justify authorship? Select all that apply."
  type: multi
  options: ["Designing the main algorithm", "Providing funding for the group", "Writing and running the evaluation and drafting that section", "Being the head of the department"]
  answer: [A, C]
  solution: |
    1. Authorship requires a substantial intellectual contribution and accountability for the work.
    2. A (designing the algorithm) and C (the evaluation and its write-up) are substantial intellectual contributions.
    3. B (funding) and D (a position) are not contributions to the work itself; they merit an acknowledgement at most.
:::

## Exercises

:::exercise [easy] Count syllables
Write `syllables(word)` using the lesson's rule: lower-case, keep only the letters a to z;
if nothing is left return 0. Count groups of consecutive vowels (`aeiouy`). Then, if the
word ends in `ed` but not `ted` or `ded`, and the count is above 1, subtract 1; otherwise,
if it ends in `e` but not `le`, and the count is above 1, subtract 1. Return at least 1.

```python starter
import re

def syllables(word):
    # your code here
    pass
```

```python tests
assert syllables("code") == 1
assert syllables("table") == 2, "-le is not silent"
assert syllables("used") == 1 and syllables("tested") == 2
assert syllables("queue") == 1
assert syllables("system") == 2, "y counts as a vowel"
assert syllables("the") == 1, "never below 1"
assert syllables("Cache,") == 1, "punctuation and capitals are ignored"
assert syllables("42") == 0
```

:::solution
```python
import re

def syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("ed") and not w.endswith(("ted", "ded")) and n > 1:
        n -= 1
    elif w.endswith("e") and not w.endswith("le") and n > 1:
        n -= 1
    return max(1, n)
```
`[aeiouy]+` matches a maximal run of vowels, so "queue" is one group. `str.endswith`
accepts a tuple, which tests both exceptions at once. The `n > 1` guard stops "the" (one
group, ends in *e*) from dropping to zero.
:::
:::

:::exercise [easy] Split into sentences
Write `split_sentences(text)` that splits after `.`, `!` or `?` when followed by whitespace,
strips each part and drops empty parts.

```python starter
import re

def split_sentences(text):
    # your code here
    pass
```

```python tests
assert split_sentences("We cache objects. Does it help? Yes! It does.") == \
    ["We cache objects.", "Does it help?", "Yes!", "It does."]
assert split_sentences("  One sentence only  ") == ["One sentence only"]
assert split_sentences("") == []
assert split_sentences("Speed is 2.5x higher. Good.") == ["Speed is 2.5x higher.", "Good."], "a dot inside a number is not a boundary"
```

:::solution
```python
import re

def split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]
```
The **lookbehind** `(?<=[.!?])` splits *after* the punctuation without removing it, and
requiring whitespace afterwards protects decimals like 2.5. Abbreviations such as "e.g. the"
would still be split wrongly; real tools use lists of abbreviations or trained models.
:::
:::

:::exercise [medium] Flesch reading ease
Write `flesch(text)` returning the Flesch reading ease rounded to one decimal place, using
your `syllables` and `split_sentences` and counting words with the pattern
`[A-Za-z]+(?:['-][A-Za-z]+)*`. Include all the helper functions in your answer.

```python starter
import re

def flesch(text):
    # your code here
    pass
```

```python tests
assert flesch("The cat sat on the mat.") == 116.1, "six one-syllable words in one sentence"
t = "We use a learned model to decide which objects to admit. It cuts the bytes fetched from the origin by 12%."
assert 75 < flesch(t) < 85, f"expected about 80, got {flesch(t)}"
long = ("The utilisation of a learned model for the determination of admission decisions was found "
        "by us to result in a reduction of the quantity of bytes that are required to be fetched.")
assert flesch(long) < flesch(t), "the long nominalised sentence must score lower"
```

:::hint
With 6 words, 1 sentence and 6 syllables: $206.835 - 1.015\times 6 - 84.6 \times 1 =
116.145$, which rounds to 116.1. Build the three helpers first and test each.
:::

:::solution
```python
import re

def syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("ed") and not w.endswith(("ted", "ded")) and n > 1:
        n -= 1
    elif w.endswith("e") and not w.endswith("le") and n > 1:
        n -= 1
    return max(1, n)

def split_sentences(text):
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()]

def flesch(text):
    sents = split_sentences(text)
    words = re.findall(r"[A-Za-z]+(?:['-][A-Za-z]+)*", text)
    syl = sum(syllables(w) for w in words)
    score = 206.835 - 1.015 * len(words) / len(sents) - 84.6 * syl / len(words)
    return round(score, 1)
```
The formula rewards short sentences and short words. Scores above 100 are possible for
very simple text, as the first test shows; the scale is not capped. Note that "12%" adds no
word under this pattern, a reminder that every such tool makes arbitrary choices.
:::
:::

:::exercise [medium] Rewrite the contributions
A draft's introduction ends: *"In this paper, we explore the use of graph neural networks
for detecting vulnerable code. We build a dataset and train a model, and we carry out
comprehensive experiments, achieving promising results."* Its evaluation section shows: a
new dataset of 18,000 functions from 40 open-source C projects with labelled
vulnerabilities; a model that reaches 0.71 F1, against 0.58 for the best previous model on
the same split; and an analysis showing most remaining errors are in functions longer than
200 lines. Rewrite the ending as a bulleted list of refutable contributions with section
pointers (invent sensible section numbers).

:::solution
A model answer:

> *This paper makes three contributions:*
>
> * *A dataset of 18,000 functions from 40 open-source C projects, each labelled as
>   vulnerable or not, with a project-level train/test split to prevent leakage between
>   training and test code (Section 3).*
> * *A graph neural network over program dependence graphs that reaches an F1 score of 0.71
>   on this dataset, against 0.58 for the best previous model on the same split
>   (Sections 4 and 5).*
> * *An error analysis showing that most remaining false negatives are in functions longer
>   than 200 lines, which suggests that long-range dependencies are the main open problem
>   (Section 6).*

What changed: every vague phrase ("explore", "comprehensive", "promising") became a measured
fact; the comparison names its baseline and the condition that makes it fair (same split);
and the third bullet turns a weakness into a contribution by explaining it. "Graph neural
network over program dependence graphs" is an assumption about the model, written to show
the level of specificity a contribution needs.
:::
:::

:::exercise [hard] Find candidate passives
Write `passive_candidates(text)` returning the list of matches, in order, of: a form of
*be* (`am is are was were be been being`, any capitalisation), optionally followed by one
word ending in `ly`, followed by either a word ending in `ed` or one of the irregular
participles `shown given done known seen taken chosen written made found built kept held
sent`. Return each match as the text it covers (for example `"are clearly shown"`).

```python starter
import re

def passive_candidates(text):
    # your code here
    pass
```

```python tests
t = "The data were collected by us. Results are clearly shown in Figure 2. It is being tested. We tested it."
assert passive_candidates(t) == ["were collected", "are clearly shown", "being tested"]
assert passive_candidates("We measured latency.") == []
assert passive_candidates("The threshold Was Chosen by hand.") == ["Was Chosen"]
assert passive_candidates("This is red. It was bed-ridden.") == ["is red", "was bed"], "a heuristic: it flags candidates, a human decides"
```

:::hint
Build one regular expression with `re.compile(..., re.I)`. Use `\b` word boundaries, a
non-capturing group `(?:...)` for the alternatives, and `(?:\w+ly\s+)?` for the optional
adverb. With no capturing groups, `re.findall` returns the whole matches.
:::

:::solution
```python
import re

BE = r"(?:am|is|are|was|were|be|been|being)"
IRREGULAR = "shown given done known seen taken chosen written made found built kept held sent"
PASSIVE = re.compile(
    rf"\b{BE}\s+(?:\w+ly\s+)?(?:\w+ed|{'|'.join(IRREGULAR.split())})\b", re.I)

def passive_candidates(text):
    return PASSIVE.findall(text)
```
Because every group is non-capturing, `findall` returns the full matched text. The last
test shows the heuristic's limits: "is red" matches because *red* ends in *ed*, and the `\b`
after *bed* matches at the hyphen. A real tool would use a part-of-speech tagger. This is why
such tools should *flag* sentences for a writer to look at, never rewrite them
automatically.
:::
:::

:::exercise [hard] Rewrite an abstract
Rewrite this abstract (about 110 words) so that it follows the five moves, contains the
numbers, and runs to 100 to 150 words.

> *In this paper we discuss the very important problem of flaky tests, which are a
> significant issue in modern software development. Flaky tests are tests that sometimes
> pass and sometimes fail. We performed a study. In our study, which was conducted on many
> projects, it was found that a large proportion of flakiness is caused by timing issues.
> We then developed a novel tool, called Steady, that can be used for the detection of
> timing-related flakiness. Steady was evaluated and the results are promising. We believe
> this work will be of interest to researchers and practitioners.*

Facts from the paper: 52 open-source Java projects; 1,340 flaky tests; 46% caused by
timing (sleeps, timeouts, thread scheduling); Steady reruns tests under controlled thread
schedules; it found 412 of 617 timing-flaky tests in a held-out set of 20 projects (67%
recall) with 9% false positives, against 31% recall for repeated reruns with the same time
budget.

:::hint
Context (flaky tests waste time), gap (no targeted detector for the commonest cause),
contribution (the study and Steady's key idea), evidence (numbers against a baseline),
implication. Delete every sentence that carries no information.
:::

:::solution
A model answer (about 125 words):

> *Flaky tests, which pass or fail on the same code, waste developer time and erode trust
> in test suites. To find their causes, we studied 1,340 flaky tests in 52 open-source Java
> projects and found that 46% are caused by timing: sleeps, timeouts and thread scheduling.
> Existing detectors rerun tests many times and hope to observe a failure, which rarely
> exposes timing problems. We present Steady, which reruns each test under deliberately
> varied thread schedules. On a held-out set of 20 projects, Steady found 412 of 617
> timing-flaky tests (67% recall) with 9% false positives, compared with 31% recall for
> repeated reruns given the same time budget. Targeting the dominant cause of flakiness
> therefore more than doubles detection at no extra cost.*

What changed: the first sentence defines flaky tests instead of calling them "very
important"; the study's size and finding are stated with numbers; the gap is explicit; the
key idea of the tool is given in one sentence; the evaluation names a baseline and a fair
condition (same time budget) and uses a held-out set; and the empty final sentence became
an implication drawn from the numbers. Every passive and nominalisation of the original
("it was found", "the detection of") has gone.
:::
:::

:::summary
- Write early: drafting the paper exposes gaps and shows which experiments you need. Build the paper around **one sharp idea**.
- The **introduction** states the problem, why it is hard, your idea, and a list of **refutable contributions** with section pointers.
- The **abstract** moves from context to gap to contribution to evidence (with numbers) to implication, and stands alone.
- Clear sentences put **actors in subjects and actions in verbs**, keep subject and verb close, put **old information first and new information last**, avoid **nominalisations**, and use one term per concept.
- **Text statistics** (sentence length, syllables, Flesch reading ease, flagged passives and vague words) help compare drafts and find bad sentences; they are not targets.
- **Authorship** needs a substantial contribution and accountability; never plagiarise or submit in duplicate; follow your venue's rules on AI tools and check every citation yourself.
:::
