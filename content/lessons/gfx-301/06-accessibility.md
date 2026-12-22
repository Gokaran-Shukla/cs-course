---
title: "Accessibility"
minutes: 95
objectives:
  - "Explain disability as a mismatch between people and design, and describe how people use assistive technologies"
  - "Apply the structure of the Web Content Accessibility Guidelines (POUR, levels A, AA, AAA) to a design"
  - "Compute colour contrast ratios and repair colours that fail them"
  - "Build interfaces from semantic HTML with correct names, keyboard access and focus order, using ARIA only where needed"
  - "Test accessibility with automated checks, manual keyboard and screen-reader passes, and disabled participants"
---

Try this before reading on. Turn on your phone's screen reader (VoiceOver on an iPhone, TalkBack on
Android; the settings app will tell you how to switch it off again), close your eyes, and try to buy
something from a shop's website. On a well-built site you will hear "Search, edit text", "Add to
basket, button", "Quantity, 1". On a badly built one you will hear "button", "button", "image",
"link", "unlabelled", and you will be stuck within a minute. Hundreds of millions of people use the
web this way, or with a keyboard alone, a switch, their voice or a screen magnified twenty times.
Whether they can use what you build is decided by decisions you make every day: which HTML element
you choose, whether a field has a label, how light that elegant grey text is. This lesson turns
those decisions into rules you can check, many of them in code.

## Disability is a mismatch

**Accessibility** means that people with disabilities can perceive, understand, navigate and
interact with a system as effectively as anyone else. A useful way to think about it is that
**disability is a mismatch** between a person's abilities and the design of their environment. A
wheelchair user is not disabled by a building with a ramp; they are disabled by one with only steps.
In software, a blind person is not disabled by a well-labelled form; they are disabled by one built
from unlabelled boxes.

The numbers are large. About one person in six worldwide lives with a significant disability (a
2023 global estimate), and the share rises steeply with age. And the mismatch view shows that
everyone moves in and out of disability. Inclusive designers describe a spectrum:

| Ability | Permanent | Temporary | Situational |
|---|---|---|---|
| Sight | blind | eye infection, dilated pupils | bright sunlight on a screen |
| Hearing | deaf | ear infection | a loud train |
| Movement | one arm | broken wrist | holding a baby |
| Attention | ADHD, brain injury | concussion | a crying child, exhaustion |

Designs that remove a mismatch for the permanent group help the others too. This is the **curb-cut
effect**: dropped kerbs, built for wheelchairs, are used by everyone with a pushchair, suitcase or
bicycle. Captions help deaf viewers and everyone in a quiet library; good contrast helps people with
low vision and everyone outdoors; keyboard support helps blind users and every power user.

People use **assistive technologies** to bridge the gap:

* **Screen readers** (NVDA, JAWS and Narrator on Windows, VoiceOver on Apple devices, TalkBack on
  Android, Orca on Linux) read the interface aloud or to a braille display, and let users jump
  between headings, links, form fields and landmarks.
* **Screen magnifiers** and browser zoom enlarge everything, so only a small part of the page is
  visible at once.
* **Keyboard-only** and **switch** users move focus from control to control; **voice control** users
  speak the names of what they want to press ("click Add to basket").
* **Captions**, **transcripts** and **sign-language** videos serve deaf and hard-of-hearing users.

Every one of these depends on information the page must provide: what each element *is* (its
**role**), what it is *called* (its **name**), what *state* it is in, and which element has keyboard
**focus**. Browsers build an **accessibility tree** from your HTML, a parallel version of the DOM
containing exactly that information, and assistive technologies read it.

## The guidelines: WCAG and POUR

The **Web Content Accessibility Guidelines** (WCAG), now at version 2.2 (2023), are the international
reference for digital accessibility, and many countries' laws require conformance to them, usually
at level AA. WCAG is organised around four principles, remembered as **POUR**:

* **Perceivable**: information can be perceived in more than one way (text alternatives for images,
  captions for video, enough contrast, content that adapts to zoom).
* **Operable**: everything can be operated in more than one way (keyboard, enough time, no seizures
  from flashing, findable navigation, adequate target sizes).
* **Understandable**: content and operation are understandable (readable text, predictable
  behaviour, help in avoiding and fixing input errors).
* **Robust**: content works with current and future assistive technologies (valid, semantic code
  with correct names, roles and states).

Under the principles are testable **success criteria**, each at a level: **A** (the minimum; failing
it blocks some people completely), **AA** (the usual target) and **AAA** (enhanced; not always
achievable for all content). Some examples you will use constantly:

| Criterion | Level | In short |
|---|---|---|
| 1.1.1 Non-text Content | A | images and icons have text alternatives |
| 1.3.1 Info and Relationships | A | structure (headings, lists, labels) is in the code, not only the look |
| 1.4.1 Use of Color | A | colour is never the only way information is conveyed |
| 1.4.3 Contrast (Minimum) | AA | text contrast at least 4.5:1, large text 3:1 |
| 1.4.10 Reflow | AA | usable at 320 CSS pixels wide (about 400% zoom) without sideways scrolling |
| 1.4.11 Non-text Contrast | AA | controls' boundaries and meaningful graphics at least 3:1 |
| 2.1.1 Keyboard | A | everything works from a keyboard |
| 2.4.3 Focus Order | A | focus moves in an order that preserves meaning |
| 2.4.7 Focus Visible | AA | you can see where keyboard focus is |
| 2.5.8 Target Size (Minimum) | AA | targets at least 24 by 24 CSS pixels, or enough space around them (new in 2.2) |
| 3.3.1 Error Identification | A | input errors are identified and described in text |
| 4.1.2 Name, Role, Value | A | every control exposes its name, role and state to assistive technology |

Conformance is necessary but not sufficient. A site can pass every criterion and still be confusing;
the usability methods of the earlier lessons still apply, with disabled participants among the
people you test with.

## Colour contrast, computed

**Contrast** is the difference in brightness between text and its background. WCAG measures it with a
**contrast ratio** built from **relative luminance**, the perceived brightness of a colour on a scale
from 0 (black) to 1 (white). For an sRGB colour with 8-bit channels:

1. Scale each channel to $c \in [0, 1]$ by dividing by 255.
2. **Linearise** it (undo the screen's gamma encoding):
   $c_{lin} = c/12.92$ if $c \le 0.04045$, otherwise $\left(\frac{c + 0.055}{1.055}\right)^{2.4}$.
3. Weight the channels by the eye's sensitivity: $L = 0.2126R + 0.7152G + 0.0722B$.

The contrast ratio between two colours with luminances $L_1 \ge L_2$ is

$$
\text{CR} = \frac{L_1 + 0.05}{L_2 + 0.05},
$$

which ranges from 1:1 (identical) to 21:1 (black on white). The $0.05$ terms model the glare of a
real screen. The thresholds:

| Content | AA | AAA |
|---|---|---|
| normal text | 4.5:1 | 7:1 |
| large text (at least 24 px, or 18.66 px bold) | 3:1 | 4.5:1 |
| UI component boundaries, focus indicators, meaningful graphics | 3:1 | (none) |

(WCAG's own text states the linearisation threshold as 0.03928, an older value; for 8-bit colours the
two give identical results, because no channel value falls between them.)

```python run
def channel(c8):
    c = c8 / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def luminance(hex_colour):
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)

def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

pairs = [("#000000", "#ffffff"), ("#999999", "#ffffff"), ("#767676", "#ffffff"),
         ("#1f6fd1", "#ffffff"), ("#00ff00", "#ffffff"), ("#ff0000", "#00ff00")]
for fg, bg in pairs:
    cr = contrast(fg, bg)
    level = "AAA" if cr >= 7 else "AA" if cr >= 4.5 else "AA large only" if cr >= 3 else "fail"
    print(f"{fg} on {bg}: {cr:5.2f}:1  {level}")
```

Two lessons hide in that output. Popular light grey (`#999999`) fails on white, and `#767676` is the
lightest grey that passes AA, which is why you see it everywhere. And bright red on bright green, which
look wildly different in hue, have poor contrast (2.9:1) and are nearly indistinguishable to someone
with red–green colour-vision deficiency. Contrast is about **lightness**, not hue.

:::example Repairing a brand colour
**Problem.** A designer wants body links in the brand orange `#e67e22` on white. Does it pass AA for
normal text? If not, find the lightest version of the same hue that does.

**Plan.** Compute the ratio. If it fails, keep the hue and saturation in HSL and lower the lightness
step by step until the ratio reaches 4.5.

**Solution.**

1. Compute the contrast with the functions above.
2. Convert to HSL with `colorsys`, decrease lightness by 0.01 at a time, convert back, re-check.
3. Stop at the first passing colour: that is the lightest one, closest to the original.

```python run
import colorsys

def channel(c8):
    c = c8 / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def luminance(h):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)

def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

def darken_until(fg, bg, target=4.5):
    r, g, b = (int(fg[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    while True:
        rr, gg, bb = colorsys.hls_to_rgb(h, l, s)
        candidate = "#{:02x}{:02x}{:02x}".format(*(round(c * 255) for c in (rr, gg, bb)))
        if contrast(candidate, bg) >= target or l <= 0:
            return candidate
        l = max(0.0, round(l - 0.01, 4))

orange = "#e67e22"
print(f"{orange} on white: {contrast(orange, '#ffffff'):.2f}:1")
fixed = darken_until(orange, "#ffffff")
print(f"darkened: {fixed} gives {contrast(fixed, '#ffffff'):.2f}:1")
```

**Check.** The original is about 2.85:1, a clear fail; the darkened `#b25e14` reaches about 4.7:1 and is
still recognisably the brand orange, just deeper. A common solution is to keep the bright orange for
large elements and decoration (where 3:1 or no requirement applies) and use the darker shade for text.
:::

## Semantic HTML, names and ARIA

The single most effective accessibility technique is to use the **right HTML element**. A `<button>`
is focusable with the keyboard, activates with Enter and Space, announces itself as "button" and
takes its name from its text, all for free. A `<div>` with a click handler has none of that:

```html
<!-- Inaccessible: not focusable, no role, no keyboard activation -->
<div class="btn" onclick="addToBasket()">Add to basket</div>

<!-- Accessible, with less code -->
<button type="button" onclick="addToBasket()">Add to basket</button>

<!-- Form fields need programmatic labels; placeholder text is not a label -->
<label for="qty">Quantity</label>
<input id="qty" type="number" min="1" value="1" aria-describedby="qty-help">
<p id="qty-help">Maximum 10 per order.</p>

<!-- Images: meaningful ones get a description, decorative ones an empty alt -->
<img src="shoe.jpg" alt="Black running shoe, side view">
<img src="divider.png" alt="">

<!-- Icon-only buttons need a name -->
<button type="button" aria-label="Close dialog">✕</button>
```

The structure of a page should also be in its code: one `<h1>`, then `<h2>` and `<h3>` without
skipping levels, because screen-reader users jump between headings to skim; **landmarks** such as
`<header>`, `<nav>`, `<main>` and `<footer>` let them jump between regions; lists are `<ul>` or
`<ol>`; tables of data are `<table>` with `<th>` headers.

**ARIA** (Accessible Rich Internet Applications) is a set of attributes that add or change roles,
names and states in the accessibility tree: `role="dialog"`, `aria-label`, `aria-expanded="true"`,
`aria-live="polite"` and so on. It changes only what assistive technology is *told*, never behaviour:
`role="button"` on a `<div>` does not make it focusable or keyboard-operable. Hence the **first rule of
ARIA**: if a native HTML element does what you need, use it instead. ARIA is for what HTML lacks, such
as announcing that a disclosure is expanded, or that new content has appeared (a **live region**:
`<div aria-live="polite">` is read out when its text changes, useful for "Added to basket" messages).

Every interactive element needs an **accessible name**. Browsers compute it by a fixed precedence;
simplified: `aria-labelledby` (the text of other elements), then `aria-label`, then the associated
`<label>` (for form fields), then the element's own text content (for buttons and links), then `alt`
(for images), and finally `title`. Because the algorithm is mechanical, the most common faults can be
found by a program walking the tree:

```javascript run
// A tiny page as data: each node has a tag, attributes and children.
const page = { tag: "body", children: [
  { tag: "h1", text: "Running shoes" },
  { tag: "h3", text: "Filters" },                                   // skips h2
  { tag: "img", attrs: { src: "shoe.jpg" } },                       // no alt
  { tag: "img", attrs: { src: "line.png", alt: "" } },              // decorative: fine
  { tag: "button", text: "Add to basket" },
  { tag: "button", text: "", attrs: { class: "icon-heart" } },      // no name
  { tag: "button", text: "", attrs: { "aria-label": "Close" } },
  { tag: "input", attrs: { id: "qty" } },                           // no label
  { tag: "label", attrs: { for: "email" }, text: "Email" },
  { tag: "input", attrs: { id: "email" } },
  { tag: "div", attrs: { onclick: "buy()" }, text: "Buy now" },     // clickable div
]};

function flatten(node, out = []) {
  out.push(node);
  (node.children || []).forEach((c) => flatten(c, out));
  return out;
}

function audit(root) {
  const nodes = flatten(root);
  const labelled = new Set(nodes.filter((n) => n.tag === "label").map((n) => n.attrs.for));
  const problems = [];
  let lastHeading = 0;
  for (const n of nodes) {
    const a = n.attrs || {};
    const name = a["aria-label"] || (n.text || "").trim();
    if (n.tag === "img" && !("alt" in a)) problems.push(`img ${a.src}: missing alt`);
    if (n.tag === "button" && !name) problems.push(`button.${a.class || ""}: no accessible name`);
    if (n.tag === "input" && !labelled.has(a.id) && !a["aria-label"]) problems.push(`input#${a.id}: no label`);
    if (n.tag === "div" && a.onclick) problems.push(`div "${n.text}": clickable div, use <button>`);
    const m = /^h([1-6])$/.exec(n.tag);
    if (m) {
      const level = Number(m[1]);
      if (level > lastHeading + 1) problems.push(`${n.tag} "${n.text}": skips from h${lastHeading} to h${level}`);
      lastHeading = level;
    }
  }
  return problems;
}

audit(page).forEach((p) => console.log("✗", p));
```

Real tools such as axe-core apply hundreds of rules of this kind to the live accessibility tree. They
are fast and worth running on every build. But no program can tell whether `alt="image123.jpg"` is a
*good* description or whether the reading order makes sense; that takes a human.

## Keyboard, focus and targets

Many people never use a mouse: blind users, people with tremors or limited movement, switch users
(whose switches emulate keys) and power users. WCAG's rule is simple: **everything must work with the
keyboard** (2.1.1). The keys to know: **Tab** and **Shift+Tab** move focus between interactive
elements, **Enter** activates links and buttons, **Space** activates buttons and toggles checkboxes,
**arrow keys** move within composite widgets such as menus, tabs and radio groups, and **Escape**
closes dialogs and menus.

Focus must be **visible** (2.4.7): never remove the browser's focus outline with `outline: none`
unless you replace it with something at least as clear. The `:focus-visible` selector shows a ring
for keyboard users without showing it on mouse clicks:

```css
:focus-visible {
  outline: 3px solid #1f6fd1;   /* at least 3:1 against the background */
  outline-offset: 2px;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

(The second rule respects people who have asked their system to reduce motion, for whom animations
can cause dizziness or nausea.)

Focus **order** follows the order of elements in the HTML, which is why the source order should match
the visual order. The `tabindex` attribute changes it: `tabindex="0"` adds a non-focusable element to
the natural order (for custom widgets), `tabindex="-1"` makes it focusable by script but not by Tab
(for moving focus into a dialog), and a **positive** `tabindex` jumps the element *ahead* of everything
else. The browser's rule is mechanical, so you can model it:

```javascript run
// DOM order, with each element's tabindex (null = no attribute) and whether it is natively focusable.
const elements = [
  { id: "logo-link", focusable: true,  tabindex: null },
  { id: "search",    focusable: true,  tabindex: null },
  { id: "promo",     focusable: false, tabindex: 2 },
  { id: "card",      focusable: false, tabindex: 0 },
  { id: "buy",       focusable: true,  tabindex: 1 },
  { id: "dialog",    focusable: false, tabindex: -1 },
  { id: "footer",    focusable: true,  tabindex: null },
];

function tabOrder(els) {
  const inOrder = els.map((e, i) => ({ ...e, i }));
  const positive = inOrder.filter((e) => e.tabindex > 0).sort((a, b) => a.tabindex - b.tabindex || a.i - b.i);
  const natural = inOrder.filter((e) => e.tabindex === 0 || (e.tabindex === null && e.focusable));
  return [...positive, ...natural].map((e) => e.id);
}

console.log(tabOrder(elements).join(" → "));
```

"buy" and "promo" jump ahead of the logo and search box because of their positive tabindex values: a
keyboard user lands on a promotion first and must tab past the whole page to get back. That is why
positive tabindex is almost always a bug. "dialog" is skipped, as intended.

Two more operable concerns. In a **modal dialog**, focus must move into the dialog when it opens, stay
within it while it is open (a **focus trap**), and return to the button that opened it when it closes;
the native `<dialog>` element opened with `showModal()` does most of this for you. And targets must be
big enough to hit: WCAG 2.2 asks for at least **24 by 24 CSS pixels** at AA (2.5.8), or enough empty
space around a smaller target; 44 by 44 is the AAA level and a comfortable size for touch. Lesson 1's
Fitts's law explains why: for someone with a tremor, a small target is a very high index of difficulty.

:::example Fixing an inaccessible error message
**Problem.** A sign-up form marks an invalid email by turning the field's border red. Nothing else
changes. List which WCAG criteria this fails and write accessible markup.

**Plan.** Walk through POUR for a blind user, a colour-blind user and a keyboard user, then fix each
failure with native HTML first and ARIA only where needed.

**Solution.**

1. **1.4.1 Use of Color (A):** the error is shown only by colour. Colour-blind users, and many people
   in bright light, will not see it.
2. **3.3.1 Error Identification (A):** the error is not described in text, so nobody knows *what* is
   wrong.
3. **4.1.2 Name, Role, Value (A):** the invalid state is not exposed to assistive technology, so a
   screen-reader user hears nothing.
4. **1.4.11 Non-text Contrast (AA):** check that the red border reaches 3:1 against the background.
5. Fix: add a text message with an icon, link it to the field with `aria-describedby`, mark the field
   with `aria-invalid="true"`, and after a failed submit move focus to the first invalid field so that
   its description is read out.

```html
<label for="email">Email</label>
<input id="email" type="email" autocomplete="email"
       aria-invalid="true" aria-describedby="email-error">
<p id="email-error" class="error">
  <span aria-hidden="true">⚠</span> Enter an email address like name@example.com
</p>
```

**Check.** A screen reader now announces "Email, invalid entry, edit text, Enter an email address like
name@example.com"; the visible message works without colour; the icon is hidden from screen readers
(`aria-hidden`) because the text already says everything. The message also says how to fix the error,
which WCAG 3.3.3 (Error Suggestion, AA) asks for. Finally, test it: tab to the field with a real screen
reader running and listen.
:::

## Testing for accessibility

Accessibility is tested in layers, from cheap and automatic to slow and essential:

1. **Automated checks** (axe-core, Lighthouse, WAVE, or linters in your editor and build) find
   missing alt text, missing labels, low contrast, invalid ARIA and similar faults. They are fast but
   find only a minority of all problems, because many criteria need judgement.
2. **Keyboard pass**: unplug the mouse. Can you reach and operate everything with Tab, Shift+Tab,
   Enter, Space, arrows and Escape? Is focus always visible? Does the order make sense? Do you ever get
   trapped?
3. **Zoom and reflow**: zoom to 200% and 400% (or make the window 320 px wide). Is everything still
   readable and usable without scrolling sideways? Set the browser's text size larger; does text grow?
4. **Screen-reader pass**: with NVDA or VoiceOver, navigate by headings, landmarks and form fields.
   Does every control announce a sensible name, role and state? Are changes announced?
5. **Testing with disabled people**: the usability testing of lesson 4, with participants who use
   assistive technology every day. They are experts at things you are not, and they will find problems
   no checklist describes. Pay them for their time, and make your test materials and venue accessible.

Above all, build it in from the start. Accessibility added at the end is expensive patching; designed
in from the first sketch (semantic structure, contrast in the palette, keyboard paths in the state
machine) it costs little more than doing things properly anyway.

:::warning Common mistakes
1. **Clickable divs and spans.** They lack focus, keyboard activation, role and name. Use `<button>` for
   actions and `<a href>` for navigation.
2. **Placeholder text as the only label.** It disappears when people type, usually has poor contrast,
   and is not reliably announced. Use a visible `<label>`.
3. **`outline: none`** with no replacement, leaving keyboard users blind to where they are.
4. **Light grey text.** `#999` on white is about 2.85:1. Check every text colour against its background.
5. **Colour as the only signal** for errors, required fields, links or chart series.
6. **Bad alt text.** File names, "image of", or a description of a decorative swirl; and missing `alt`
   (which makes screen readers read the file name). Decorative images get `alt=""`.
7. **ARIA instead of HTML.** `role="button"` adds no keyboard support; wrong ARIA is worse than none.
8. **Positive tabindex**, which scrambles focus order. Fix the source order instead.
9. **Trusting a green automated report.** Tools catch only part of the problems; test with keyboard,
   screen reader and people.
:::

:::quiz Quick check
- q: "Text in #777777 on a white background has a contrast ratio of about 4.48:1. For normal-size body text, does it meet WCAG AA?"
  options: ["Yes, 4.48 rounds to 4.5", "No, 4.5:1 is a minimum and 4.48 is below it", "Yes, because grey is a neutral colour", "Only at level AAA"]
  answer: B
  solution: |
    1. The AA threshold for normal text is a ratio of at least 4.5:1.
    2. Thresholds are not rounded: 4.48 < 4.5, so it **fails** (B). The next darker grey, #767676, gives about 4.54:1 and passes.
    3. C is irrelevant (hue does not matter, only luminance); D is backwards, since AAA needs 7:1.
- q: "Which of these give an image button a proper accessible name? Select all that apply."
  type: multi
  options: ["`<button aria-label=\"Search\"><img src=\"lens.svg\" alt=\"\"></button>`", "`<button><img src=\"lens.svg\" alt=\"Search\"></button>`", "`<div role=\"button\"><img src=\"lens.svg\"></div>`", "`<button title=\"\"><img src=\"lens.svg\" alt=\"\"></button>`"]
  answer: [A, B]
  solution: |
    1. A: `aria-label` names the button "Search"; the image is marked decorative. Good.
    2. B: a button's name comes from its content, and the image's `alt` text provides "Search". Good.
    3. C: no name (the image has no alt), and the div is not focusable or keyboard-operable despite its role.
    4. D: every source of a name is empty, so the button is announced only as "button".
    5. So the answer is **A and B**.
- q: "Elements in DOM order have tabindex: A none (a link), B 3, C 0 (a div), D 1, E -1. In what order does Tab visit them?"
  options: ["A, B, C, D", "D, B, A, C", "B, D, A, C, E", "A, C, D, B"]
  answer: B
  solution: |
    1. Positive tabindex values come first, in ascending order: D (1), then B (3).
    2. Then elements with tabindex 0 or natively focusable ones without tabindex, in DOM order: A (link), then C (tabindex 0).
    3. E (tabindex -1) is never reached by Tab.
    4. So the order is **D, B, A, C** (B).
- q: "Why is 'disability is a mismatch' a useful way to think as a designer?"
  options: ["It means disability is not real", "It puts the cause of exclusion in the design, which you can change, and shows that temporary and situational limits matter too", "It means only permanent disabilities need to be considered", "It replaces the need for WCAG"]
  answer: B
  solution: |
    1. The mismatch view says exclusion happens where a design does not fit a person's abilities.
    2. That makes the design the thing to fix, and widens the view to temporary and situational limits (a broken wrist, bright sunlight): **B**.
    3. A misreads it; C contradicts the spectrum; D is wrong because WCAG gives the testable criteria for acting on it.
:::

## Exercises

:::exercise [easy] Contrast ratio
Write `contrast(a, b)` that returns the WCAG contrast ratio of two colours given as `#rrggbb` strings
(either order, upper or lower case).

```python starter
def contrast(a, b):
    # your code here
    pass
```

```python tests
assert abs(contrast("#000000", "#ffffff") - 21.0) < 1e-9, "black on white is 21:1"
assert abs(contrast("#FFFFFF", "#000000") - 21.0) < 1e-9, "order and case do not matter"
assert abs(contrast("#767676", "#ffffff") - 4.542) < 0.001
assert abs(contrast("#999999", "#ffffff") - 2.849) < 0.001
assert contrast("#1f6fd1", "#1f6fd1") == 1.0, "a colour against itself is 1:1"
```

:::solution
```python
def _channel(c8):
    c = c8 / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def _luminance(h):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)

def contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
```
`int(..., 16)` accepts both cases of hex digits. Sorting the two luminances makes the order of the
arguments irrelevant, and the formula guarantees a result between 1 and 21.
:::
:::

:::exercise [easy] Which level? (JavaScript)
Write `textLevel(ratio, large)` that returns `"AAA"`, `"AA"` or `"fail"` for text with the given
contrast ratio; `large` is `true` for large text. Use the thresholds in the lesson (normal: 7 and 4.5;
large: 4.5 and 3).

```javascript starter
function textLevel(ratio, large = false) {
  // your code here
}
```

```javascript tests
{
  assert(textLevel(21) === "AAA", "21:1 normal text is AAA");
  assert(textLevel(5) === "AA", "5:1 normal text is AA");
  assert(textLevel(4.49) === "fail", "4.49 is below 4.5: thresholds are not rounded");
  assert(textLevel(4.5, true) === "AAA", "large text needs only 4.5 for AAA");
  assert(textLevel(3, true) === "AA" && textLevel(2.99, true) === "fail", "large text AA at 3");
}
```

:::solution
```javascript
function textLevel(ratio, large = false) {
  const [aaa, aa] = large ? [4.5, 3] : [7, 4.5];
  if (ratio >= aaa) return "AAA";
  if (ratio >= aa) return "AA";
  return "fail";
}
```
Choosing the pair of thresholds first, then comparing, keeps the two cases from drifting apart. Note
`>=`: a ratio of exactly 4.5 passes AA.
:::
:::

:::exercise [medium] The lightest passing shade
Write `lightest_passing(fg, bg, target=4.5)` that keeps the hue and saturation of `fg` and lowers its
HSL lightness in steps of 0.01 until its contrast with `bg` is at least `target`, returning the first
passing colour as a lower-case `#rrggbb` string. If `fg` already passes, return it unchanged (lower
case). You may use the `contrast` function from the previous exercise (include it in your answer).

```python starter
import colorsys

def lightest_passing(fg, bg, target=4.5):
    # your code here
    pass
```

```python tests
assert lightest_passing("#999999", "#ffffff") == "#757575", lightest_passing("#999999", "#ffffff")
assert lightest_passing("#e67e22", "#ffffff") == "#b25e14", lightest_passing("#e67e22", "#ffffff")
assert lightest_passing("#1F6FD1", "#ffffff") == "#1f6fd1", "already passes: unchanged"
c = lightest_passing("#4a90e2", "#ffffff")
assert contrast(c, "#ffffff") >= 4.5, "the result must pass"
```

:::hint
`colorsys.rgb_to_hls` returns `(h, l, s)` in that order, with values from 0 to 1. Convert back with
`hls_to_rgb`, multiply by 255 and round. Round the lightness after each step (`round(l - 0.01, 4)`) to
stop floating-point drift.
:::

:::solution
```python
import colorsys

def _channel(c8):
    c = c8 / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def _luminance(h):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)

def contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

def lightest_passing(fg, bg, target=4.5):
    fg = fg.lower()
    if contrast(fg, bg) >= target:
        return fg
    r, g, b = (int(fg[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    while l > 0:
        l = max(0.0, round(l - 0.01, 4))
        rr, gg, bb = colorsys.hls_to_rgb(h, l, s)
        cand = "#{:02x}{:02x}{:02x}".format(*(round(c * 255) for c in (rr, gg, bb)))
        if contrast(cand, bg) >= target:
            return cand
    return "#000000"
```
Stepping down from the original finds the passing colour *closest* to what the designer chose, which
matters: brand colours are negotiated, and the smallest change is the easiest to accept. The loop
always ends, because at lightness 0 the colour is black, which has at least 4.5:1 against any
background lighter than about `#767676`. (For dark backgrounds you would *raise* lightness instead.)
:::
:::

:::exercise [medium] Tab order (JavaScript)
Write `tabOrder(elements)`, where each element is `{ id, focusable, tabindex }` in DOM order and
`tabindex` is a number or `null`. Return the ids in the order Tab visits them: first elements with a
positive tabindex, by increasing tabindex (DOM order for ties); then, in DOM order, elements with
tabindex 0 and natively focusable elements with no tabindex. Elements with a negative tabindex are
never visited. Then write `positiveTabindexIds(elements)` returning the ids with a positive tabindex,
for a lint warning.

```javascript starter
function tabOrder(elements) {
  // your code here
}

function positiveTabindexIds(elements) {
  // your code here
}
```

```javascript tests
{
  const els = [
    { id: "a", focusable: true, tabindex: null }, { id: "b", focusable: false, tabindex: 3 },
    { id: "c", focusable: false, tabindex: 0 },   { id: "d", focusable: true, tabindex: 1 },
    { id: "e", focusable: true, tabindex: -1 },   { id: "f", focusable: false, tabindex: null },
    { id: "g", focusable: true, tabindex: 3 },
  ];
  assert(JSON.stringify(tabOrder(els)) === '["d","b","g","a","c"]', JSON.stringify(tabOrder(els)));
  assert(JSON.stringify(positiveTabindexIds(els)) === '["b","d","g"]', "positive ids in DOM order");
  assert(JSON.stringify(tabOrder([])) === "[]");
  assert(!tabOrder(els).includes("e") && !tabOrder(els).includes("f"), "tabindex -1 and plain divs are skipped");
}
```

:::hint
Attach each element's DOM index first (`elements.map((e, i) => ({ ...e, i }))`). Build two lists with
`filter`: positive tabindex (then `sort` by tabindex, then index) and the natural ones; concatenate.
:::

:::solution
```javascript
function tabOrder(elements) {
  const indexed = elements.map((e, i) => ({ ...e, i }));
  const positive = indexed
    .filter((e) => e.tabindex !== null && e.tabindex > 0)
    .sort((a, b) => a.tabindex - b.tabindex || a.i - b.i);
  const natural = indexed.filter((e) => e.tabindex === 0 || (e.tabindex === null && e.focusable));
  return [...positive, ...natural].map((e) => e.id);
}

function positiveTabindexIds(elements) {
  return elements.filter((e) => e.tabindex !== null && e.tabindex > 0).map((e) => e.id);
}
```
Remembering each element's DOM index `i` makes the tie-break explicit (`b` before `g`, both 3).
Note that `null > 0` is `false` in JavaScript, so the explicit `!== null` test is only for clarity
here, but it protects you if someone later writes `>= 0`. In a real audit, any id from
`positiveTabindexIds` is a warning: fix the source order instead.
:::
:::

:::exercise [hard] An accessibility audit (JavaScript)
Write `audit(root)` for page trees like the one in the lesson (`{ tag, text, attrs, children }`, with
`text`, `attrs` and `children` all optional). Return an array of problem strings, in document order
(depth first, parent before children), using exactly these formats:

* `"img-alt <src>"` for an `img` without an `alt` attribute (an empty `alt` is fine);
* `"button-name"` for a `button` whose `aria-label` and trimmed text are both empty **and** which
  contains no child `img` with a non-empty `alt`;
* `"input-label <id>"` for an `input` with no `aria-label` and no `label` anywhere in the tree whose
  `attrs.for` equals its id;
* `"heading-skip h<from>-h<to>"` when a heading's level is more than one deeper than the previous
  heading's. Before the first heading the "previous" level counts as 0, so a page that starts with an
  h2 reports `"heading-skip h0-h2"`.

```javascript starter
function audit(root) {
  // your code here
}
```

```javascript tests
{
  const page = { tag: "body", children: [
    { tag: "h1", text: "Shop" },
    { tag: "nav", children: [
      { tag: "button", children: [{ tag: "img", attrs: { src: "menu.svg", alt: "Menu" } }] },
      { tag: "button", children: [{ tag: "img", attrs: { src: "cart.svg", alt: "" } }] },
    ]},
    { tag: "h3", text: "Deals" },
    { tag: "img", attrs: { src: "deal.jpg" } },
    { tag: "img", attrs: { src: "rule.png", alt: "" } },
    { tag: "input", attrs: { id: "q" } },
    { tag: "label", attrs: { for: "email" }, text: "Email" },
    { tag: "input", attrs: { id: "email" } },
    { tag: "input", attrs: { id: "zip", "aria-label": "Postcode" } },
    { tag: "button", text: "   " },
    { tag: "h4", text: "Small print" },
  ]};
  const r = audit(page);
  const expect = ["button-name", "heading-skip h1-h3", "img-alt deal.jpg", "input-label q", "button-name"];
  assert(JSON.stringify(r) === JSON.stringify(expect), "got " + JSON.stringify(r));
  assert(JSON.stringify(audit({ tag: "h2", text: "x" })) === '["heading-skip h0-h2"]', "starting at h2 skips h1");
  assert(JSON.stringify(audit({ tag: "body" })) === "[]", "an empty page has no problems");
}
```

:::hint
First flatten the tree in document order (a recursive function that pushes the node, then recurses into
its children), and collect the set of `for` values of all labels. Then walk the flat list once, keeping
`lastLevel` for headings. For the button rule, write a helper that searches a node's descendants for an
`img` with a non-empty `alt`.
:::

:::solution
```javascript
function flatten(node, out = []) {
  out.push(node);
  for (const c of node.children || []) flatten(c, out);
  return out;
}

function hasNamedImage(node) {
  return (node.children || []).some((c) =>
    (c.tag === "img" && (c.attrs || {}).alt) || hasNamedImage(c));
}

function audit(root) {
  const nodes = flatten(root);
  const labelled = new Set(nodes.filter((n) => n.tag === "label").map((n) => (n.attrs || {}).for));
  const out = [];
  let lastLevel = 0;
  for (const n of nodes) {
    const a = n.attrs || {};
    if (n.tag === "img" && !("alt" in a)) out.push(`img-alt ${a.src}`);
    if (n.tag === "button" && !(a["aria-label"] || "").trim() && !(n.text || "").trim() && !hasNamedImage(n))
      out.push("button-name");
    if (n.tag === "input" && !a["aria-label"] && !labelled.has(a.id)) out.push(`input-label ${a.id}`);
    const m = /^h([1-6])$/.exec(n.tag);
    if (m) {
      const level = Number(m[1]);
      if (level > lastLevel + 1) out.push(`heading-skip h${lastLevel}-h${level}`);
      lastLevel = level;
    }
  }
  return out;
}
```
The first button gets its name from its image's `alt` ("Menu"), following the accessible-name rules;
the second has only a decorative image, so it has no name at all, a very common bug with icon buttons.
Collecting label targets *before* checking inputs means a label that appears after its input still
counts, as it does in a browser. Going from h3 to h4 is fine (one level deeper); going from h1 to h3 is
reported.
:::
:::

:::exercise [hard] Target size with the spacing exception
WCAG 2.5.8 (AA) passes a target if it is at least 24 × 24 CSS pixels. A smaller (**undersized**) target
also passes if a circle of diameter 24 centred on it does not intersect any *other target*, nor the
24-pixel circle of any other undersized target. Write `failing_targets(targets)` where each target is
`(name, x, y, w, h)` (top-left corner, width, height) and return the sorted list of names that fail.

```python starter
import math

def failing_targets(targets):
    # your code here
    pass
```

```python tests
ok_big = [("save", 0, 0, 44, 44), ("open", 50, 0, 44, 44)]
assert failing_targets(ok_big) == [], "full-size targets always pass"
spaced = [("a", 0, 0, 16, 16), ("b", 40, 0, 16, 16)]
assert failing_targets(spaced) == [], "centres 40 px apart: the 12 px circles do not touch"
crowded = [("a", 0, 0, 16, 16), ("b", 20, 0, 16, 16)]
assert failing_targets(crowded) == ["a", "b"], "centres 20 px apart: circles overlap"
near_big = [("x", 0, 0, 10, 10), ("big", 14, 0, 30, 30)]
assert failing_targets(near_big) == ["x"], "x's circle (radius 12 around (5,5)) reaches into big's box at x = 14"
far_big = [("x", 0, 0, 10, 10), ("big", 18, 0, 30, 30)]
assert failing_targets(far_big) == [], "13 px from x's centre to big's box: no intersection"
```

:::hint
A target is undersized if `w < 24 or h < 24`. Its circle has radius 12 around the centre
`(x + w/2, y + h/2)`. Two undersized circles intersect if their centres are closer than 24. A circle
intersects a rectangle if the distance from the centre to the nearest point of the rectangle is less
than the radius; the nearest point is found by clamping the centre's coordinates into the rectangle.
Test every other target's rectangle, and additionally the circle of every other undersized target.
:::

:::solution
```python
import math

def _centre(t):
    _, x, y, w, h = t
    return x + w / 2, y + h / 2

def _undersized(t):
    return t[3] < 24 or t[4] < 24

def _circle_hits_rect(cx, cy, r, t):
    _, x, y, w, h = t
    nx = min(max(cx, x), x + w)        # nearest point of the rectangle to the centre
    ny = min(max(cy, y), y + h)
    return math.hypot(cx - nx, cy - ny) < r

def failing_targets(targets):
    failing = []
    for t in targets:
        if not _undersized(t):
            continue
        cx, cy = _centre(t)
        for other in targets:
            if other is t:
                continue
            hits_rect = _circle_hits_rect(cx, cy, 12, other)
            hits_circle = _undersized(other) and math.dist((cx, cy), _centre(other)) < 24
            if hits_rect or hits_circle:
                failing.append(t[0])
                break
    return sorted(failing)
```
Clamping the centre into the rectangle gives the rectangle's nearest point, a standard trick in
collision detection (you may meet it again in games and graphics). The rule makes physical sense via
Fitts's law: a small target with empty space around it is effectively larger, because a slightly
missed tap hits nothing instead of the wrong control. (The full criterion also has exceptions, such
as links inside a sentence, which this model leaves out.)
:::
:::

:::summary
- **Disability is a mismatch** between people and design; permanent, temporary and situational limits all matter, and fixes help everyone (the **curb-cut effect**).
- Assistive technologies (screen readers, magnifiers, keyboards, switches, voice control, captions) read the **accessibility tree**: every element needs a correct **role**, **name** and **state**.
- **WCAG 2.2** organises testable success criteria under **POUR** (perceivable, operable, understandable, robust) at levels **A**, **AA** (the usual target) and **AAA**.
- Contrast is computed from **relative luminance**: $\text{CR} = (L_1 + 0.05)/(L_2 + 0.05)$; normal text needs **4.5:1**, large text and UI boundaries **3:1**; repair colours by changing lightness, and never rely on colour alone.
- Use **semantic HTML** first (buttons, links, labels, headings, landmarks); ARIA only where HTML has no answer (**first rule of ARIA**).
- Everything must work by **keyboard**, with **visible focus**, a sensible **focus order** (no positive tabindex), managed focus in dialogs and targets of at least **24 × 24** CSS px.
- Test in layers: automated checks, keyboard, zoom, screen reader, and above all **people who use assistive technology**.
:::
