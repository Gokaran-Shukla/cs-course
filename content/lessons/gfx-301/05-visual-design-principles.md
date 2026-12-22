---
title: "Visual design principles"
minutes: 85
objectives:
  - "Use the Gestalt principles, especially proximity, similarity and common region, to make structure visible"
  - "Build a clear visual hierarchy with size, weight, colour, position and space"
  - "Set readable type: a modular type scale, a comfortable line length and line height"
  - "Lay out screens on a grid with a consistent spacing scale, and detect near-miss alignments in code"
  - "Choose and apply colour deliberately, and keep a design consistent with design tokens"
---

In the 2000 United States presidential election, one Florida county used a "butterfly ballot":
candidates' names ran down two facing pages, with a single column of punch holes between them.
The second name on the left page was a major candidate, but the second *hole* belonged to the
first name on the right page, a different candidate. The hole for the left-hand name was the
third one. Thousands of voters appear to have punched the wrong hole; a later statistical study
by Jonathan Wand and colleagues, titled *The Butterfly Did It*, estimated that the ballot cost one
candidate more than 2,000 votes in that county alone. The statewide margin that decided the
election was 537 votes. Nobody needed to read anything wrong: the layout itself told voters that
a name and a hole belonged together when they did not. Visual design is not decoration. It is the
part of an interface that people understand *before* they read, and this lesson shows how to make
it say the right thing.

## Seeing before reading

Your eyes take in a screen in two passes. First, in a fraction of a second, the visual system
groups shapes, notices contrasts and finds the most prominent things, without conscious effort.
Features that are detected this way, such as colour, size, orientation and motion, are called
**preattentive**. Only then do you read, slowly, one element at a time. Good visual design uses the
first pass to guide the second: the most important things look most important, related things look
related, and the path through the screen is obvious.

A quick test for this is the **squint test**: squint at a screen (or blur a screenshot) until you
cannot read the text. What stands out? What forms groups? If the most prominent thing is a
decorative banner and the "Pay" button disappears into the background, the design has the wrong
hierarchy, however good the words are.

**Visual hierarchy** is the ordering of elements by visual importance. You control it with a small
set of variables:

| Variable | More prominent | Less prominent |
|---|---|---|
| **Size** | large | small |
| **Weight** | bold | regular, light |
| **Contrast and colour** | high contrast, saturated | low contrast, muted |
| **Position** | top, left (in left-to-right languages) | bottom, right |
| **Space** | isolated, surrounded by space | crowded |

Use few levels. A screen with seven distinct text sizes, four colours and three weights has no
hierarchy, only noise. Most interfaces need three or four levels of text (title, section heading,
body, small print) and *one* primary action per screen that is clearly the most prominent button.

## Gestalt: how we see groups

Early-twentieth-century **Gestalt** psychologists (Max Wertheimer, Kurt Koffka and Wolfgang Köhler)
described how people perceive wholes rather than separate parts. Their principles are the most
practical theory a designer has, because they say which elements people will see as *belonging
together*:

* **Proximity**: things close together are seen as a group. This is the strongest and most useful
  principle, and the one the butterfly ballot broke.
* **Similarity**: things that look alike (same colour, shape or size) are seen as related. All
  links blue and underlined; all destructive actions red.
* **Common region**: things inside the same boundary (a card, a box, a shaded band) are seen as a
  group, even if they are not close.
* **Continuity**: elements arranged on a line or curve are seen as continuing it; aligned items
  read as a column.
* **Closure**: people complete incomplete shapes; an icon need not be fully drawn.
* **Figure and ground**: people separate a foreground object from its background; a dialog over a
  dimmed page is figure, the page is ground.
* **Common fate**: things that move together are seen as a group, which matters for animation.

Proximity gives one rule you can apply to every form you ever build: **the space inside a group
must be smaller than the space between groups**. A label must be closer to its own field than to
the field above it, or the eye pairs them wrongly:

```text
  Ambiguous: equal spacing             Clear: label hugs its field
  ─────────────────────────            ─────────────────────────
  First name                           First name
                                       [__________________]
  [__________________]
                                       Last name
  Last name                            [__________________]

  [__________________]                 Email
                                       [__________________]
  Email

  [__________________]
```

On the left, "Last name" is exactly as close to the first box as to the second, so the reader must
work out which box it labels. On the right the answer is instant.

You can even let a program find the groups that proximity creates, which is handy for checking
layouts automatically. Given the vertical positions of elements, split them wherever the gap is
larger than a threshold:

```javascript run
// Elements of a form: name, top (y) and height, in pixels.
const items = [
  { name: "First name label", y: 0,   h: 18 },
  { name: "First name field", y: 22,  h: 40 },
  { name: "Last name label",  y: 86,  h: 18 },
  { name: "Last name field",  y: 108, h: 40 },
  { name: "Email label",      y: 172, h: 18 },
  { name: "Email field",      y: 194, h: 40 },
];

function groupByProximity(els, maxGap) {
  const sorted = [...els].sort((a, b) => a.y - b.y);
  const groups = [[sorted[0]]];
  for (let i = 1; i < sorted.length; i++) {
    const prev = sorted[i - 1];
    const gap = sorted[i].y - (prev.y + prev.h);
    if (gap > maxGap) groups.push([]);
    groups[groups.length - 1].push(sorted[i]);
  }
  return groups;
}

groupByProximity(items, 10).forEach((g, i) => console.log(`group ${i + 1}: ${g.map((e) => e.name).join(" + ")}`));
```

Each label lands in a group with its own field (gap 4 px inside, 24 px between). If you moved the
labels to sit midway between fields, the same function would pair them with nothing, revealing the
ambiguity before any person had to squint at it.

## Typography: hierarchy you can read

**Typography** is the arrangement of type. In interfaces, four decisions do most of the work.

**A type scale.** Rather than choosing sizes one at a time, pick a base size for body text and a
**ratio**, and generate every other size by multiplying: a **modular scale**. A ratio of 1.25 (a
"major third", borrowing a term from music) gives sizes that are clearly different without being
dramatic; larger ratios such as 1.5 suit expressive pages with few levels.

**Line length** (also called the **measure**). Robert Bringhurst's *The Elements of Typographic
Style* recommends about 45 to 75 characters per line for continuous reading, with around 66 as a
comfortable target. Longer lines make it hard to find the start of the next line; shorter ones break
the reading rhythm. On wide screens this means limiting the width of text columns, for example with
`max-width: 66ch` in CSS (the `ch` unit is the width of the digit 0).

**Line height** (leading). Body text reads well at about 1.4 to 1.6 times the font size; headings,
being short and large, need less (about 1.1 to 1.3).

**Few families, clear roles.** One typeface family, used in two or three weights, is enough for most
interfaces; two families (one for headings, one for text) at most. Prefer the system's interface
font or a well-hinted text face for small sizes.

```python run
def modular_scale(base, ratio, steps_down=2, steps_up=5):
    return {k: round(base * ratio ** k, 1) for k in range(-steps_down, steps_up + 1)}

names = {-2: "caption", -1: "small", 0: "body", 1: "h4", 2: "h3", 3: "h2", 4: "h1", 5: "display"}
scale = modular_scale(16, 1.25)
print("CSS custom properties for a 1.25 scale on a 16px base:")
for k, px in scale.items():
    print(f"  --text-{names[k]}: {px / 16:.3f}rem;   /* {px}px */")
```

Writing the scale as CSS **custom properties** (variables) means every size on every page comes from
the same short list. Using `rem` units (multiples of the root font size) means that if a reader
increases their browser's default font size, the whole scale grows with it, an accessibility point
we return to in lesson 6.

:::example A readable article column
**Problem.** A blog uses 16 px text in a column 1,100 px wide. Readers complain that long posts are
tiring. Assuming an average character is about half the font size wide, estimate the line length and
choose a column width that gives about 66 characters. Also pick a line height.

**Plan.** Characters per line ≈ column width ÷ average character width. Then solve for the width
that gives 66 characters, and express it in CSS.

**Solution.**

1. Average character width ≈ 0.5 × 16 = 8 px.
2. Current line length ≈ 1100 / 8 ≈ 137 characters: nearly twice the comfortable maximum.
3. Target width ≈ 66 × 8 = 528 px. In CSS, `max-width: 66ch` expresses the same idea in a unit that
   follows the font (`ch` is the width of the digit 0, a little wider than an average character, so
   the result is slightly narrower in characters: fine).
4. Line height: 1.5 for body text.

```python run
font_px, char_em = 16, 0.5
char_px = font_px * char_em
for width in (1100, 720, 528, 360):
    cpl = width / char_px
    verdict = "too long" if cpl > 75 else ("too short" if cpl < 45 else "comfortable")
    print(f"{width:5d}px column: about {cpl:5.1f} characters per line  ({verdict})")
```

```css
article {
  max-width: 66ch;      /* about 66 characters per line */
  margin-inline: auto;  /* centre the column */
  font-size: 1rem;      /* follows the reader's chosen size */
  line-height: 1.5;
}
```

**Check.** At 528 px the estimate is exactly 66 characters, inside the 45 to 75 band; at 360 px (a
phone) it is 45, just at the lower edge, which is acceptable on a small screen. The estimate depends
on the font: a condensed face fits more characters, so check with real text.
:::

## Layout: alignment, grids and spacing

**Alignment** is continuity in action: when elements share an edge, the eye draws an invisible line
through them and reads them as an ordered set. A layout with many slightly different left edges
looks messy even if nobody can say why. The most damaging case is the **near miss**: two edges that
are *almost* aligned, two or three pixels apart. A large, deliberate offset reads as intentional; a
tiny one reads as a mistake.

A **grid** is a set of columns and gutters (the gaps between columns) that elements snap to; a
**spacing scale** is a short list of allowed distances. Many teams use multiples of 4 or 8 pixels
(an "8-point grid"): 4, 8, 16, 24, 32, 48, 64. Fewer distinct values means more consistent rhythm,
and the proximity rule becomes easy to follow: small steps inside groups, larger steps between them.

CSS Grid (met in prog-213) expresses a column grid directly:

```css
:root { --space-1: 4px; --space-2: 8px; --space-3: 16px; --space-4: 24px; --space-5: 32px; --space-6: 48px; }

.page {
  display: grid;
  grid-template-columns: repeat(12, 1fr);   /* twelve flexible columns */
  column-gap: var(--space-4);               /* 24px gutters */
  padding: var(--space-5);
}
.sidebar { grid-column: 1 / span 3; }
.content { grid-column: 4 / span 9; }

@media (max-width: 700px) {                 /* one column on small screens */
  .sidebar, .content { grid-column: 1 / -1; }
}
```

Because positions are data, near misses can be found automatically, for example in screenshots'
element boxes exported from a design tool or from the browser:

```javascript run
const boxes = [
  { id: "title",   left: 32 },
  { id: "intro",   left: 32 },
  { id: "photo",   left: 34 },   // a near miss
  { id: "caption", left: 48 },   // a deliberate indent
  { id: "button",  left: 31 },   // another near miss
];

function nearMisses(bs, tolerance = 3) {
  const out = [];
  for (let i = 0; i < bs.length; i++)
    for (let j = i + 1; j < bs.length; j++) {
      const d = Math.abs(bs[i].left - bs[j].left);
      if (d > 0 && d <= tolerance) out.push(`${bs[i].id} (${bs[i].left}) vs ${bs[j].id} (${bs[j].left})`);
    }
  return out;
}

const snap = (v, grid = 8) => Math.round(v / grid) * grid;
console.log("near misses:", nearMisses(boxes));
console.log("snapped to an 8px grid:", boxes.map((b) => `${b.id}=${snap(b.left)}`).join(", "));
```

Snapping to the grid fixes the near misses and keeps the deliberate 48 px indent. (Rounding 31, 32
and 34 to the nearest multiple of 8 gives 32 for all three.)

## Colour with a purpose

Colour is powerful and easily overused. Use it to carry **meaning** and **emphasis**, not to
decorate everything:

* **A small palette.** A neutral range (greys for text, borders and backgrounds), one **primary**
  colour for the main actions and links, and a few **semantic** colours for status: success, warning,
  error, information. A common guideline is roughly 60% neutral background, 30% secondary surfaces
  and 10% accent, so that the accent stays special.
* **Consistent meaning.** If red means "error" or "destructive", never use it for a decorative
  heading. Similarity (Gestalt) will make people think the heading is an error.
* **Never colour alone.** About one man in twelve and one woman in two hundred have some form of
  red–green colour-vision deficiency. A form that marks errors only by turning the border red fails
  them, and fails everyone on a dim phone in sunlight. Add an icon, a text message or a pattern. This
  is also a formal accessibility requirement (lesson 6).
* **Enough contrast.** Text must stand out from its background by a measurable amount; lesson 6
  computes it.

Thinking in **HSL** (hue, saturation, lightness) rather than RGB makes palettes easier to build: keep
hue and saturation, vary lightness to make a range of tints and shades of one colour, or rotate the
hue to find companion colours.

```python run
import colorsys

def hex_to_hsl(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hh, l, s = colorsys.rgb_to_hls(r, g, b)       # note: Python's order is H, L, S
    return hh * 360, s, l

def hsl_to_hex(hue, s, l):
    r, g, b = colorsys.hls_to_rgb(hue / 360, l, s)
    return "#{:02x}{:02x}{:02x}".format(*(round(c * 255) for c in (r, g, b)))

primary = "#1f6fd1"
hue, sat, light = hex_to_hsl(primary)
print(f"{primary}: hue {hue:.0f}°, saturation {sat:.0%}, lightness {light:.0%}")

print("tint and shade scale:")
for step, l in zip((100, 300, 500, 700, 900), (0.92, 0.75, light, 0.32, 0.18)):
    print(f"  primary-{step}: {hsl_to_hex(hue, sat, l)}  (lightness {l:.0%})")

print("companions by hue rotation:")
for name, turn in (("complement", 180), ("triad A", 120), ("triad B", 240)):
    print(f"  {name:10s}: {hsl_to_hex((hue + turn) % 360, sat, light)}")
```

A scale like `primary-100` to `primary-900` gives you light backgrounds for selected rows, the main
colour for buttons and dark shades for text on light tints, all recognisably the same colour.
Colour harmony rules such as complements and triads are starting points, not laws; test the result
on real screens and with real content.

:::example Fixing a cluttered settings card
**Problem.** A settings card shows six toggles in a single list with equal 16 px gaps, every label in
bold 16 px text, a blue title, blue "Learn more" links and a blue "Delete account" link at the end.
Users do not notice that the toggles are in two unrelated groups (notifications and privacy) and
some have tapped "Delete account" thinking it was another "Learn more". Redesign it with this
lesson's principles.

**Plan.** Diagnose with Gestalt and hierarchy, then fix structure (proximity, common region),
hierarchy (type and weight) and meaning (colour).

**Solution.**

1. **Proximity:** equal gaps hide the two groups. Use 8 px between toggles inside a group and 32 px
   between groups, plus a small heading for each group ("Notifications", "Privacy").
2. **Common region:** optionally put each group in its own subtle card, strengthening the grouping.
3. **Hierarchy:** labels in regular weight at the body size; group headings at the next step up the
   type scale in semi-bold; the card title one step higher. Three levels, clearly different.
4. **Similarity and colour:** "Delete account" currently looks exactly like the harmless links, so
   people group it with them. Make it a separate, clearly destructive control: red text *and* a
   warning icon *and* the label "Delete account permanently", set apart at the bottom with 48 px of
   space above. (Lesson 1's slip defences apply too: confirmation by typing the account name.)

**Check.** Run the squint test on the result: you should now see a title, two blocks and a lonely
item at the bottom that looks different from everything else, which is exactly the structure of the
content. Then test it: in a quick comparison with five people (lesson 4), count how many mistake the
delete link for a help link in each version.
:::

## Consistency and design systems

**Consistency** means the same thing looks and behaves the same way everywhere. **Internal
consistency** is within your product: one button style for primary actions, one date format, one
word for each concept ("basket" or "cart", never both). **External consistency** is with the
conventions people already know from other products: a magnifying glass means search, a logo at
the top left leads home. Nielsen calls the second one **Jakob's law**: users spend most of their
time on *other* sites, so they expect yours to work the same way. Break a convention only when the
benefit is large and you have tested it.

At scale, consistency is maintained with a **design system**: a shared library of **design tokens**
(named values for colours, sizes, spacing, radii), **components** (buttons, inputs, cards, dialogs)
built from those tokens, and guidelines for using them. Tokens are simply data, so they can be
turned into CSS automatically, and code that uses a value *not* in the token set can be flagged:

```javascript run
const tokens = {
  color: { text: "#1d1d1f", muted: "#5f6368", primary: "#1f6fd1", danger: "#c5221f", surface: "#ffffff" },
  space: { 1: 4, 2: 8, 3: 16, 4: 24, 5: 32, 6: 48 },
  radius: { sm: 4, md: 8 },
};

// 1. Generate CSS custom properties from the tokens.
const css = [":root {"];
for (const [group, values] of Object.entries(tokens))
  for (const [name, v] of Object.entries(values))
    css.push(`  --${group}-${name}: ${typeof v === "number" ? v + "px" : v};`);
css.push("}");
console.log(css.join("\n"));

// 2. Lint a component's styles: every spacing value must be on the scale.
const allowed = new Set(Object.values(tokens.space));
const card = { paddingTop: 16, paddingBottom: 18, gap: 8, marginTop: 30 };
for (const [prop, v] of Object.entries(card))
  if (!allowed.has(v)) console.log(`off-scale: ${prop} = ${v}px`);
```

Generated CSS means designers and programmers literally share the same numbers; the linter catches
the 18 px and 30 px that crept in during a late-night fix. When the primary colour changes, one token
changes and every component follows.

:::warning Common mistakes
1. **Equal spacing everywhere.** If gaps inside groups equal gaps between groups, proximity tells the
   eye nothing. Inside small, between large.
2. **Too many levels.** Many sizes, weights and colours produce noise, not hierarchy. Three or four
   text levels and one primary action per screen are usually enough.
3. **Near-miss alignment.** Edges 1 to 3 pixels apart look like mistakes. Align exactly, or offset
   clearly and deliberately; snap to a grid.
4. **Full-width text.** Lines of 120+ characters are tiring; limit the measure to about 45 to 75.
5. **Colour as the only signal.** Errors, required fields, chart series and status must also be shown
   by text, icons or patterns.
6. **Decorative use of semantic colours.** If red means danger, a red decoration invites false alarms
   and teaches people to ignore real ones.
7. **Inventing a new convention.** Unusual navigation, icons or gestures cost every user learning time;
   follow platform conventions unless testing shows a clear win.
:::

:::quiz Quick check
- q: "In a form, each label sits exactly midway between the field above and the field below. Which principle is being violated?"
  options: ["Closure", "Proximity", "Figure and ground", "Common fate"]
  answer: B
  solution: |
    1. Labels are grouped with fields by being *closer* to them than to anything else.
    2. Midway placement means equal distances, so proximity cannot pair them: **B**.
    3. Closure concerns completing shapes, figure and ground concerns foreground and background, common fate concerns things moving together.
- q: "With a 16 px base and a ratio of 1.25, what size is two steps up the scale?"
  options: ["24 px", "25 px", "20 px", "32 px"]
  answer: B
  solution: |
    1. Each step multiplies by 1.25.
    2. One step: 16 × 1.25 = 20 px. Two steps: 20 × 1.25 = **25 px** (B).
    3. C is one step; A adds 4 px twice instead of multiplying; D doubles.
- q: "Which are good uses of colour in an interface? Select all that apply."
  type: multi
  options: ["Marking a required field with a red asterisk and the word 'required'", "Showing errors only by turning the field's border red", "One accent colour reserved for primary actions", "A different bright colour for every section heading to make the page lively"]
  answer: [A, C]
  solution: |
    1. A uses colour *and* text, so it works for everyone, including people with colour-vision deficiency.
    2. B relies on colour alone: it fails for many readers and in poor light.
    3. C keeps the accent meaningful and the primary action prominent.
    4. D spends colour on decoration, so colour no longer signals anything, and similarity suggests the headings mean different things.
    5. So the answer is **A and C**.
- q: "An element's left edge is at 34 px while the elements above and below are at 32 px. What should you do?"
  options: ["Leave it; 2 px is invisible", "Align it exactly to 32 px (or move it clearly, e.g. to 48 px, if an indent is intended)", "Add a border so the difference is hidden", "Change the others to 33 px as a compromise"]
  answer: B
  solution: |
    1. A 1 to 3 px difference is a **near miss**: noticeable as sloppiness even when people cannot say why.
    2. Either align exactly or make the offset clearly deliberate: **B**.
    3. A underestimates the eye; C adds clutter; D moves everything off the grid.
:::

## Exercises

:::exercise [easy] A modular type scale
Write `type_scale(base, ratio, n)` that returns a list of the sizes from the base upwards: `n` sizes,
`base * ratio**0` to `base * ratio**(n-1)`, each rounded to 1 decimal place.

```python starter
def type_scale(base, ratio, n):
    # your code here
    pass
```

```python tests
assert type_scale(16, 1.25, 5) == [16.0, 20.0, 25.0, 31.2, 39.1], type_scale(16, 1.25, 5)
assert type_scale(10, 2, 3) == [10.0, 20.0, 40.0]
assert type_scale(16, 1.5, 1) == [16.0]
assert type_scale(16, 1.25, 0) == []
```

:::solution
```python
def type_scale(base, ratio, n):
    return [round(base * ratio ** k, 1) for k in range(n)]
```
Each size is the previous one times the ratio, so the *ratio* between adjacent sizes is constant:
that constant ratio is what makes a modular scale look orderly. (Note `round(31.25, 1)` gives `31.2`:
31.25 is stored exactly, and Python rounds an exact half to the even digit.)
:::
:::

:::exercise [easy] Snap to the grid (JavaScript)
Write `snap(value, grid)` that rounds a pixel value to the nearest multiple of `grid` (default 8),
and `snapAll(values, grid)` that snaps every value in an array, returning a new array.

```javascript starter
function snap(value, grid = 8) {
  // your code here
}

function snapAll(values, grid = 8) {
  // your code here
}
```

```javascript tests
{
  assert(snap(31) === 32 && snap(34) === 32 && snap(36) === 40, "nearest multiple of 8");
  assert(snap(5, 4) === 4 && snap(6, 4) === 8, "grid of 4; halves round up");
  assert(snap(0) === 0, "zero stays zero");
  const v = [3, 13, 30];
  const s = snapAll(v);
  assert(JSON.stringify(s) === "[0,16,32]", "got " + JSON.stringify(s));
  assert(v[0] === 3, "the input array is not changed");
}
```

:::solution
```javascript
function snap(value, grid = 8) {
  return Math.round(value / grid) * grid;
}

function snapAll(values, grid = 8) {
  return values.map((v) => snap(v, grid));
}
```
`map` builds a new array, so the input is untouched. `Math.round` rounds halves up (6 / 4 = 1.5
becomes 2), which is fine for layout; what matters is that every value ends up on the grid.
:::
:::

:::exercise [medium] Group by proximity (JavaScript)
Write `groups(items, maxGap)` where each item is `{ name, y, h }`. Sort by `y`, and start a new group
whenever the gap between the bottom of the previous item (`y + h`) and the top of the next is larger
than `maxGap`. Return an array of arrays of **names**. An empty input gives `[]`.

```javascript starter
function groups(items, maxGap) {
  // your code here
}
```

```javascript tests
{
  const form = [
    { name: "email field", y: 194, h: 40 }, { name: "first label", y: 0, h: 18 },
    { name: "first field", y: 22, h: 40 }, { name: "email label", y: 172, h: 18 },
  ];
  const r = groups(form, 10);
  assert(JSON.stringify(r) === '[["first label","first field"],["email label","email field"]]', JSON.stringify(r));
  assert(JSON.stringify(groups(form, 200)) === '[["first label","first field","email label","email field"]]', "a big threshold joins everything");
  assert(JSON.stringify(groups([], 10)) === "[]", "empty input");
  assert(form[0].name === "email field", "do not reorder the input");
}
```

:::hint
Handle the empty array first. Sort a copy by `y`, start with one group holding the first name, and for
each later item compare its `y` with the previous item's `y + h`.
:::

:::solution
```javascript
function groups(items, maxGap) {
  if (items.length === 0) return [];
  const sorted = [...items].sort((a, b) => a.y - b.y);
  const out = [[sorted[0].name]];
  for (let i = 1; i < sorted.length; i++) {
    const prev = sorted[i - 1];
    if (sorted[i].y - (prev.y + prev.h) > maxGap) out.push([]);
    out[out.length - 1].push(sorted[i].name);
  }
  return out;
}
```
Sorting a copy keeps the caller's data intact. The threshold is the code version of the proximity
rule: if your layout uses 4 px inside groups and 24 px between them, any threshold between those
values recovers the intended groups; if no threshold works, the layout's grouping is ambiguous.
:::
:::

:::exercise [medium] Check the measure
Write `chars_per_line(width_px, font_px, char_em=0.5)` that estimates characters per line, and
`best_width(font_px, target=66, char_em=0.5)` that returns the column width in whole pixels (rounded)
for the target line length. Then write `verdict(cpl)` returning `"too short"` below 45,
`"too long"` above 75, otherwise `"comfortable"`.

```python starter
def chars_per_line(width_px, font_px, char_em=0.5):
    # your code here
    pass

def best_width(font_px, target=66, char_em=0.5):
    # your code here
    pass

def verdict(cpl):
    # your code here
    pass
```

```python tests
assert chars_per_line(1100, 16) == 137.5
assert best_width(16) == 528
assert best_width(18, target=60) == 540
assert verdict(chars_per_line(1100, 16)) == "too long"
assert verdict(chars_per_line(528, 16)) == "comfortable"
assert verdict(40) == "too short" and verdict(45) == "comfortable" and verdict(75) == "comfortable"
```

:::hint
An average character is `font_px * char_em` pixels wide, so characters per line is the width divided by
that. Reverse the calculation for `best_width`, and use `round`.
:::

:::solution
```python
def chars_per_line(width_px, font_px, char_em=0.5):
    return width_px / (font_px * char_em)

def best_width(font_px, target=66, char_em=0.5):
    return round(target * font_px * char_em)

def verdict(cpl):
    if cpl < 45:
        return "too short"
    if cpl > 75:
        return "too long"
    return "comfortable"
```
The model is deliberately crude (real fonts vary, and so do words), but it is good enough to spot
the common failure of text stretched across a wide screen. The boundaries 45 and 75 are included in
"comfortable", as the tests specify.
:::
:::

:::exercise [hard] Near-miss alignments (JavaScript)
Write `nearMisses(boxes, tolerance)` where each box is `{ id, left }`. Return an array of pairs
`[idA, idB]` for every pair whose left edges differ by more than 0 and at most `tolerance` pixels.
Within each pair, list the box with the smaller `left` first (if equal, the smaller id first); sort the
pairs by their first id, then their second. Then write `suggestAlignment(boxes, tolerance)` that
returns an object mapping each id involved in a near miss to the most common `left` value among the
boxes it nearly matches **and itself** (ties broken by the smaller value), so that the "odd one out"
moves to the majority edge.

```javascript starter
function nearMisses(boxes, tolerance = 3) {
  // your code here
}

function suggestAlignment(boxes, tolerance = 3) {
  // your code here
}
```

```javascript tests
{
  const boxes = [
    { id: "title", left: 32 }, { id: "intro", left: 32 }, { id: "photo", left: 34 },
    { id: "caption", left: 48 }, { id: "button", left: 31 },
  ];
  const m = nearMisses(boxes, 3);
  const expect = [["button", "intro"], ["button", "photo"], ["button", "title"], ["intro", "photo"], ["title", "photo"]];
  assert(JSON.stringify(m) === JSON.stringify(expect), JSON.stringify(m));
  const s = suggestAlignment(boxes, 3);
  assert(s.photo === 32 && s.button === 32, "the odd ones out move to 32: " + JSON.stringify(s));
  assert(s.title === 32 && s.intro === 32, "boxes already on the majority edge stay: " + JSON.stringify(s));
  assert(!("caption" in s), "the deliberate indent is not involved");
  assert(JSON.stringify(nearMisses([{ id: "a", left: 0 }, { id: "b", left: 10 }], 3)) === "[]", "no near misses");
}
```

:::hint
For `nearMisses`, a double loop over pairs; order each pair by `(left, id)`; finally sort with a
comparator on `a[0]` then `a[1]` using `localeCompare`. For `suggestAlignment`, for each box collect
its own `left` plus the `left` of every box within the tolerance (difference 0 counts here), count
them in a `Map`, and pick the most frequent.
:::

:::solution
```javascript
function nearMisses(boxes, tolerance = 3) {
  const out = [];
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const [a, b] = [boxes[i], boxes[j]];
      const d = Math.abs(a.left - b.left);
      if (d > 0 && d <= tolerance) {
        const first = a.left < b.left || (a.left === b.left && a.id < b.id) ? a : b;
        const second = first === a ? b : a;
        out.push([first.id, second.id]);
      }
    }
  }
  return out.sort((p, q) => p[0].localeCompare(q[0]) || p[1].localeCompare(q[1]));
}

function suggestAlignment(boxes, tolerance = 3) {
  const involved = new Set(nearMisses(boxes, tolerance).flat());
  const result = {};
  for (const box of boxes) {
    if (!involved.has(box.id)) continue;
    const counts = new Map();
    for (const other of boxes) {
      if (Math.abs(other.left - box.left) <= tolerance) counts.set(other.left, (counts.get(other.left) || 0) + 1);
    }
    let best = null;
    for (const [left, c] of counts) {
      if (best === null || c > best[1] || (c === best[1] && left < best[0])) best = [left, c];
    }
    result[box.id] = best[0];
  }
  return result;
}
```
The majority vote captures a designer's instinct: if three elements sit at 32 and one at 34, the one
at 34 is the mistake. The tie-breaking rule makes the function deterministic, which matters for an
automated check: the same layout must always produce the same advice. Real tools also compare right
edges, centres and baselines in the same way.
:::
:::

:::exercise [hard] A design-token linter
Write `lint_styles(styles, tokens)` where `styles` maps a component name to a dict of CSS properties
and values, and `tokens` has keys `"space"` (a list of allowed pixel values) and `"color"` (a list of
allowed hex colours, lower case). For each property whose value is an `int`, it must be in
`tokens["space"]`; for each value that is a string starting with `#`, it must be in
`tokens["color"]` (compare case-insensitively). Return a sorted list of tuples
`(component, property, value, suggestion)`, where the suggestion is the nearest allowed spacing value
(ties to the smaller) for numbers and `None` for colours.

```python starter
def lint_styles(styles, tokens):
    # your code here
    pass
```

```python tests
tokens = {"space": [4, 8, 16, 24, 32, 48], "color": ["#1d1d1f", "#1f6fd1", "#ffffff"]}
styles = {
    "card":   {"padding": 18, "gap": 8, "background": "#FFFFFF", "border": "1px solid"},
    "button": {"padding": 12, "color": "#1f6fd2", "margin": 30},
}
r = lint_styles(styles, tokens)
assert r == [
    ("button", "color", "#1f6fd2", None),
    ("button", "margin", 30, 32),
    ("button", "padding", 12, 8),
    ("card", "padding", 18, 16),
], r
assert lint_styles({}, tokens) == []
```

:::hint
`min(tokens["space"], key=lambda t: (abs(t - v), t))` finds the nearest value with ties going to the
smaller. Sorting a list of tuples sorts by component, then property, which is what the test expects.
:::

:::solution
```python
def lint_styles(styles, tokens):
    space = tokens["space"]
    colors = {c.lower() for c in tokens["color"]}
    problems = []
    for comp, props in styles.items():
        for prop, value in props.items():
            if isinstance(value, int) and value not in space:
                nearest = min(space, key=lambda t: (abs(t - value), t))
                problems.append((comp, prop, value, nearest))
            elif isinstance(value, str) and value.startswith("#") and value.lower() not in colors:
                problems.append((comp, prop, value, None))
    return sorted(problems)
```
`#FFFFFF` passes because colours are compared in lower case, while `#1f6fd2` fails: it is one step
away from the primary blue, almost certainly a typo that would create a second, nearly identical blue
in the product. For colours, "nearest" would need a perceptual colour distance, so the linter just
reports them. The 12 px padding is equidistant from 8 and 16, and the tie rule picks 8.
:::
:::

:::summary
- People perceive structure **before** they read: use the **squint test**, and build a clear **visual hierarchy** from size, weight, contrast, position and space, with few levels and one primary action.
- **Gestalt** principles predict grouping; above all **proximity**: space inside a group must be smaller than space between groups. Similarity and common region reinforce it.
- Readable type: a **modular type scale** (e.g. ratio 1.25), a **measure** of about 45 to 75 characters (`max-width: 66ch`), body **line height** about 1.5, few typefaces, sizes in `rem`.
- Align exactly to a **grid** and a **spacing scale**; tiny **near misses** look like mistakes and can be detected and snapped in code.
- Use **colour** for meaning and emphasis: a small palette built in HSL, consistent semantic colours, and **never colour alone**.
- **Consistency**, internal and external (**Jakob's law**), is maintained with a **design system** of tokens and components; tokens can generate CSS and drive automatic linting.
:::
