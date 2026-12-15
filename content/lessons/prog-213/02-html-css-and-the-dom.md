---
title: "HTML, CSS and the DOM"
minutes: 80
objectives:
  - "Write a small, well-structured HTML document using semantic elements and attributes"
  - "Style a page with CSS selectors, and predict which rule wins using specificity and the cascade"
  - "Describe the DOM as a tree of nodes, and select, change, create and remove elements from JavaScript"
  - "Render data into a page safely, escaping text so that user input cannot become code"
---

Press the "dark mode" switch on a website and the whole page changes colour in an instant,
without loading anything new. What actually happened? The page you see is not a picture,
and it is not the text file the server sent either. When the browser reads that file it
builds a **tree** of objects in memory, one for every heading, paragraph and button, and it
draws the screen from that tree. Your JavaScript can reach into the tree and change it, and
the browser redraws whatever changed. The switch most likely did one tiny thing: it added
the word `dark` to the list of classes on the page's root element, and a set of style rules
that only apply under `dark` took over. This lesson teaches the three layers involved: HTML
for structure, CSS for appearance, and the DOM, the tree that JavaScript can program.

## HTML: the structure of a page

**HTML** (HyperText Markup Language) describes the structure and meaning of a page. It is
made of **elements**, each written as an opening **tag**, some content and a closing tag:
`<p>Hello</p>` is a paragraph element. Opening tags can carry **attributes**, extra
settings written as `name="value"`. Elements nest inside each other, and that nesting is what
makes the page a tree. Here is a complete small document:

```html
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Reading list</title>
    <link rel="stylesheet" href="style.css">
  </head>
  <body>
    <header>
      <h1>My reading list</h1>
    </header>
    <main>
      <ul id="books" class="list">
        <li class="book done">Eloquent JavaScript</li>
        <li class="book">The Design of Everyday Things</li>
      </ul>
      <form id="add-form">
        <label for="title">Title</label>
        <input id="title" name="title" required>
        <button type="submit">Add</button>
      </form>
    </main>
    <script type="module" src="main.js"></script>
  </body>
</html>
```

Some points to notice:

* The first line, `<!DOCTYPE html>`, tells the browser to use modern standards mode.
* `<head>` holds information *about* the page (its title, character set, linked style
  sheet); `<body>` holds what is shown.
* Some elements have no content and no closing tag, such as `<meta>`, `<link>` and
  `<input>`. They are called **void elements**.
* `id` names one unique element on the page; `class` gives an element one or more labels,
  separated by spaces, that many elements can share. Here the first book has two classes,
  `book` and `done`.
* The `<script>` element loads JavaScript. `type="module"` makes it an ES module (lesson 1)
  and also delays running it until the page has been read, so the script can safely find
  the elements above it.

Choose elements for their **meaning**, not their look. `<button>` is a button, `<h1>` is the
main heading, `<nav>` holds navigation links, `<ul>` and `<li>` make a list. Such **semantic
elements** give you keyboard support and screen-reader support for free; a `<div>` styled to
look like a button gets neither. A `<label>` whose `for` matches an input's `id` tells
assistive technology what the box is for, and clicking the label focuses the box.

## CSS: rules, selectors and the cascade

**CSS** (Cascading Style Sheets) says how elements look. A style sheet is a list of
**rules**. Each rule has a **selector**, which picks elements, and a block of
**declarations**, each a `property: value;` pair:

```css
body {
  font-family: system-ui, sans-serif;
  margin: 0 auto;
  max-width: 40rem;
}
.book {                     /* every element with class "book" */
  padding: 0.5rem;
  border-bottom: 1px solid #ddd;
}
.book.done {                /* elements with BOTH classes */
  text-decoration: line-through;
  color: gray;
}
#books li:hover {           /* li elements inside #books, under the mouse */
  background: #f3f3f3;
}
```

The selectors you will use most:

| Selector | Picks | Example |
|---|---|---|
| `p` | every element of that **type** (tag) | `li` |
| `.name` | elements with that class | `.book` |
| `#name` | the element with that id | `#books` |
| `a.b` (no space) | elements matching **both** | `li.done` |
| `a b` (space) | `b` anywhere **inside** an `a` (descendant) | `main li` |
| `a > b` | `b` directly inside an `a` (child) | `ul > li` |
| `[attr]`, `[attr="v"]` | elements with that attribute | `[required]` |
| `:hover`, `:focus`, `:first-child` | elements in a state or position (**pseudo-classes**) | `button:focus` |

### Which rule wins?

Several rules often set the same property on one element. The **cascade** is the procedure
that decides which declaration wins. Leaving aside `!important` (an override flag best kept
for emergencies) and styles written directly on an element with the `style` attribute (which
beat any selector), it compares:

1. **Specificity.** Every selector gets a score of three numbers $(a, b, c)$: $a$ counts ids,
   $b$ counts classes, attribute selectors and pseudo-classes, $c$ counts element types.
   Scores are compared like version numbers: first $a$, then $b$ only if the $a$'s tie, then
   $c$. So one id beats any number of classes, and one class beats any number of types.
2. **Order.** If the specificities are equal, the rule that comes **later** in the style
   sheet wins.

Some properties, such as `color` and `font-family`, are also **inherited**: if no rule sets
them on an element, it takes its parent's value. That is why setting `font-family` on `body`
changes the whole page.

:::example Settling a style argument with specificity
**Problem.** A list item `<li class="book done">` inside `<ul id="books">` is matched by these
three rules. Which colour does it get?

```css
#books li     { color: navy; }    /* rule 1 */
li.book.done  { color: gray; }    /* rule 2 */
.done         { color: green; }   /* rule 3, last in the file */
```

**Plan.** Compute $(a, b, c)$ for each selector by counting ids, classes and types, then
compare the triples from left to right. Only if two are equal does order decide.

**Solution.** We can let JavaScript count for us. A regular expression finds each kind of
part; this simple version handles ids, classes, attributes, pseudo-classes and type names.

```javascript run
function specificity(selector) {
  const ids = (selector.match(/#[\w-]+/g) ?? []).length;
  const classes = (selector.match(/\.[\w-]+|\[[^\]]*\]|:[\w-]+/g) ?? []).length;
  // type names: a word at the start or right after a space or ">"
  const types = (selector.match(/(^|[\s>])[a-zA-Z][\w-]*/g) ?? []).length;
  return [ids, classes, types];
}

function compare(s1, s2) {             // positive if s1 is more specific
  const [a, b] = [specificity(s1), specificity(s2)];
  for (let i = 0; i < 3; i++) {
    if (a[i] !== b[i]) return a[i] - b[i];
  }
  return 0;
}

const rules = ["#books li", "li.book.done", ".done"];
for (const r of rules) console.log(r.padEnd(14), specificity(r));
// sort most specific first; equal ones keep their order (sort is stable)
const ranked = [...rules].sort((x, y) => compare(y, x));
console.log("winner:", ranked[0]);
```

1. `#books li` is $(1, 0, 1)$: one id, one type.
2. `li.book.done` is $(0, 2, 1)$: two classes, one type.
3. `.done` is $(0, 1, 0)$.
4. Comparing the first numbers, rule 1 has an id and the others do not, so **rule 1 wins and
   the text is navy**, even though rule 3 comes last and rule 2 matches more of the element.

**Check.** This surprises many people, which is exactly why heavy use of id selectors makes
style sheets hard to change: to override `#books li` you need another id. A common habit in
real projects is to style with classes only, keeping every selector at a similar specificity
so that order decides. (Browsers' developer tools show the winning and losing declarations
for any element, crossed out, under the **Styles** panel.)
:::

### Boxes and layout, in one paragraph

Every element is drawn as a rectangular **box**: its content, surrounded by `padding`
(space inside the border), a `border`, and `margin` (space outside). By default most boxes
either stack vertically (**block** elements such as `<p>` and `<div>`) or flow along a line
like words (**inline** elements such as `<a>` and `<strong>`). For arranging things in rows
or columns, `display: flex` (flexbox) and `display: grid` are the modern tools. One more
feature makes dark mode easy: **custom properties** (CSS variables), declared with two dashes
and read with `var()`:

```css
:root      { --bg: white; --text: #222; }
:root.dark { --bg: #121212; --text: #eee; }
body       { background: var(--bg); color: var(--text); }
```

Adding the class `dark` to the root element switches every colour at once. That is the
one-line JavaScript change from the start of the lesson.

## The DOM: the page as a tree of objects

When the browser reads HTML, it builds the **Document Object Model** (**DOM**): a tree of
JavaScript objects called **nodes**, one per element and one per piece of text. The reading
list above becomes (leaving out whitespace text):

```text
document
 └─ html
     ├─ head
     │   ├─ meta, meta, title ("Reading list"), link
     └─ body
         ├─ header
         │   └─ h1 ── "My reading list"
         ├─ main
         │   ├─ ul#books.list
         │   │   ├─ li.book.done ── "Eloquent JavaScript"
         │   │   └─ li.book ── "The Design of Everyday Things"
         │   └─ form#add-form
         │       ├─ label, input#title, button
         └─ script
```

The vocabulary is a family tree's: each node has one **parent** (except the root), may have
**children**, and nodes with the same parent are **siblings**. An element's descendants are
everything below it. The global object **`document`** is the entry point to the tree. In a
page's script (not in the boxes on this page, which run without a page), you write:

```javascript
// Finding elements
const list = document.querySelector("#books");          // first match of a CSS selector
const books = document.querySelectorAll(".book");       // all matches (a NodeList)
const form = document.getElementById("add-form");       // by id, no "#"

// Reading and changing them
console.log(books.length, books[0].textContent);        // "Eloquent JavaScript"
books[1].classList.add("done");                         // also remove, toggle, contains
document.documentElement.classList.toggle("dark");      // the <html> element: dark mode!
list.setAttribute("aria-label", "Books I am reading");
books[0].style.fontWeight = "bold";                     // inline style (camelCase names)

// Creating and removing
const li = document.createElement("li");
li.className = "book";
li.textContent = "Structure and Interpretation of Computer Programs";
list.append(li);                                        // add as the last child
books[0].remove();                                      // take it out of the tree
```

Every change is reflected on screen straight away. Notice that `querySelector` takes exactly
the same selectors as CSS: everything in the selector table above works here too.

:::tip Try it on any web page
Open any page in a desktop browser and press <kbd>F12</kbd> (or right-click and choose
**Inspect**) to open the **developer tools**. The **Elements** panel shows the live DOM
tree. The **Console** panel runs JavaScript against the page: type
`document.querySelectorAll("a").length` to count the links, or
`document.body.style.background = "pink"`. Nothing you do there changes the real website;
reloading undoes it.
:::

### A DOM tree you can run

The boxes on this page have no `document`, but the idea of the DOM is just a tree of objects,
and you can build one yourself. Representing each element as
`{ tag, attrs, children }`, with text as plain strings, gives a model that behaves like the
real thing for reading and searching. Walking it is the tree recursion from prog-111:

```javascript run
// h("li", { class: "book" }, "text") builds one element node
const h = (tag, attrs = {}, ...children) => ({ tag, attrs, children });

const page = h("main", {},
  h("h1", {}, "My reading list"),
  h("ul", { id: "books", class: "list" },
    h("li", { class: "book done" }, "Eloquent JavaScript"),
    h("li", { class: "book" }, "The Design of Everyday Things")),
);

// depth-first, in document order: the same order querySelectorAll uses
function* walk(node) {
  yield node;
  for (const child of node.children) {
    if (typeof child !== "string") yield* walk(child);
  }
}

function textContent(node) {
  return node.children
    .map((c) => (typeof c === "string" ? c : textContent(c)))
    .join("");
}

const hasClass = (node, cls) => (node.attrs.class ?? "").split(" ").includes(cls);

console.log([...walk(page)].map((n) => n.tag));
console.log([...walk(page)].filter((n) => hasClass(n, "book")).map(textContent));
console.log(textContent(page));
```

`function*` defines a **generator function**, JavaScript's version of a Python function with
`yield`; `yield*` hands over everything another generator yields, like Python's `yield from`.
The last line shows that `textContent` joins all the text below a node with no spaces, which
is also what the real `textContent` does.

## From data to the page, safely

Most apps keep their information in ordinary JavaScript data (an array of books, say) and
build the page from it. There are two ways to put content into an element:

* `element.textContent = s` sets the element's content to the plain text `s`. Characters
  such as `<` are shown literally. It is always safe.
* `element.innerHTML = s` **parses** `s` as HTML and builds new nodes from it. It is
  convenient for building larger chunks, and dangerous with text you did not write.

The danger has a name: **cross-site scripting** (**XSS**). Suppose your app shows a book
title typed by a user, and you write `list.innerHTML += "<li>" + title + "</li>"`. A user
who types this title

```html
<img src="nope" onerror="alert('your account is mine')">
```

has injected an image whose error handler runs *their* code in *your* page, with access to
everything your page can do. If the title is stored and shown to other users, it runs on their
screens too. The defence is to **escape** text before it goes into HTML, replacing the five
characters that have special meaning with **character references**: `&` becomes `&amp;`, `<`
becomes `&lt;`, `>` becomes `&gt;`, `"` becomes `&quot;` and `'` becomes `&#39;`. The browser
then displays those characters instead of treating them as markup.

```javascript run
function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")       // must be first, or we would escape our own escapes
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

const title = `<img src="nope" onerror="alert('hi')">`;
console.log(escapeHtml(title));
console.log(escapeHtml("Fish & Chips"));
```

:::example Rendering a table from data
**Problem.** A page shows a list of products as an HTML table: a header row, then one row per
product with its name and price formatted to two decimals. Product names come from users, so
they must be escaped. When the list is empty, show a single row saying "No products".

**Plan.** Write a **render function**: a function from data to an HTML string. Template
literals make the structure readable, `map` turns each product into a row, and `join("")`
glues the rows together (without it, an array in a template literal is joined with commas).
In the real page, one line installs the result:
`document.querySelector("#products").innerHTML = renderTable(products);`.

**Solution.**

1. Escape every piece of user text; numbers we format ourselves are safe.
2. Build the rows, or the "empty" row.
3. Wrap them in the table and header.

```javascript run
function escapeHtml(text) {
  return String(text).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

function renderTable(products) {
  const rows = products.length === 0
    ? `<tr><td colspan="2">No products</td></tr>`
    : products
        .map((p) => `<tr><td>${escapeHtml(p.name)}</td><td class="num">${p.price.toFixed(2)}</td></tr>`)
        .join("");
  return `<table><thead><tr><th>Name</th><th>Price</th></tr></thead><tbody>${rows}</tbody></table>`;
}

console.log(renderTable([{ name: "Tea <green>", price: 3.5 }, { name: "Cake", price: 4 }]));
console.log(renderTable([]));
```

**Check.** The angle brackets in `Tea <green>` come out as `&lt;green&gt;`, so the browser
shows the text and does not create a `<green>` element. Prices read `3.50` and `4.00`. The
empty case produces one row spanning both columns (`colspan="2"`). Because `renderTable` is a
pure function of its input, we could test it without any browser at all, which is a design
idea you will use for the rest of the module.
:::

:::aside Why rebuilding everything is not always wise
Replacing a whole element's `innerHTML` throws away its old child nodes and builds new ones.
That is fine for small pieces, but it also loses things that lived on the old nodes: the
text cursor in an input box, scroll position, and any event listeners attached to them
(lesson 3). Each change to the DOM can also make the browser recompute the position of
every box, a step called **layout** (or **reflow**), and reading a size, such as
`element.offsetHeight`, straight after a change forces that work to happen immediately.
Two habits help: build new nodes off-screen and insert them in one step (for example with
`list.replaceChildren(...newNodes)`), and change existing nodes rather than recreating them
when only a little has changed. Frameworks such as React, Vue and Svelte automate exactly
this: you write a render function from data to page, and the framework works out the
smallest set of DOM changes.
:::

:::warning Common mistakes
1. **Running a script before the elements exist.** A plain `<script>` in `<head>` runs before
   the body is read, so `querySelector` returns `null`, and the next line throws
   `TypeError: Cannot read properties of null`. Use `type="module"` (or `defer`), or put the
   script at the end of `<body>`.
2. **Putting user text into `innerHTML`.** That is an XSS hole. Use `textContent`, or escape.
3. **Confusing `querySelector` with `querySelectorAll`.** The first returns one element or
   `null`; the second returns a list (possibly empty) that you must loop over:
   `document.querySelectorAll(".book").classList` is `undefined`.
4. **Forgetting the dot or hash.** `querySelector("book")` looks for a `<book>` element; you
   meant `".book"`. And `getElementById("#books")` looks for an id that literally starts with
   `#`; it takes the bare name.
5. **Fighting specificity with `!important`.** It works once, then the next override needs
   another `!important`. Lower the specificity of the original rule instead.
6. **Using a `<div>` as a button.** It cannot be reached with the <kbd>Tab</kbd> key and is
   not announced as a button. Use `<button>`.
7. **Joining with commas by accident.** `` `${items.map(f)}` `` puts commas between the
   items; add `.join("")`.
:::

:::quiz Quick check
- q: "Which selector has the highest specificity?"
  options: ["`ul li a`", "`.nav .item`", "`#menu`", "`li:first-child`"]
  answer: C
  solution: |
    1. Compute $(a, b, c)$ = (ids, classes/attributes/pseudo-classes, types).
    2. `ul li a` is (0, 0, 3); `.nav .item` is (0, 2, 0); `#menu` is (1, 0, 0); `li:first-child` is (0, 1, 1).
    3. Compare the first number first: only `#menu` has an id, so it wins: **C**. Three type selectors (A) never beat a single class, and no number of classes beats an id.
- q: "Two rules with equal specificity both set `color` on an element. Which applies?"
  options: ["The first in the style sheet", "The last in the style sheet", "Neither: the browser default", "The one with fewer declarations"]
  answer: B
  solution: |
    1. Specificity is compared first, and here it ties.
    2. On a tie, source order decides and the **later** rule wins: **B**.
    3. The number of declarations in a rule plays no part, and the browser default only applies when no rule sets the property.
- q: "Which of these are safe ways to show the text in `name`, typed by a user, inside an element `el`? Select all that apply."
  type: multi
  options: ["`el.textContent = name`", "`el.innerHTML = name`", "`el.innerHTML = escapeHtml(name)`", "`el.innerHTML = \"<b>\" + name + \"</b>\"`"]
  answer: [A, C]
  solution: |
    1. `textContent` never parses HTML, so A is safe.
    2. B parses the user's text as HTML: a title containing an `<img onerror=...>` runs code. Unsafe.
    3. C escapes the special characters first, so they are displayed, not parsed: safe.
    4. D wraps unescaped text in tags; the user's text is still parsed as HTML. Unsafe.
- q: "What does `document.querySelector(\".book\")` return when no element has class `book`?"
  options: ["An empty list", "`null`", "`undefined`", "It throws an error"]
  answer: B
  solution: |
    1. `querySelector` returns the first matching element, or **`null`** when there is none: **B**.
    2. An empty list (A) is what `querySelectorAll` returns. It does not throw (D); the error usually comes on the next line, when code uses the `null`.
:::

## Exercises

These exercises use the runnable model of the DOM from this lesson, so you can practise the
ideas here; they carry straight over to the real DOM in your own pages.
In the model, an element is `{ tag, attrs, children }`, and each child is either a string
(text) or another element.

:::exercise [easy] Escape it
Write `escapeHtml(text)` that converts `text` to a string and replaces `&`, `<`, `>`, `"` and
`'` with `&amp;`, `&lt;`, `&gt;`, `&quot;` and `&#39;`.

```javascript starter
function escapeHtml(text) {
  // your code here
}
```

```javascript tests
{
  assert(escapeHtml("a < b") === "a &lt; b", "< must become &lt;");
  assert(escapeHtml("Tom & Jerry") === "Tom &amp; Jerry", "& must become &amp;");
  assert(escapeHtml(`"hi" 'there'`) === "&quot;hi&quot; &#39;there&#39;", "quotes must be escaped");
  assert(escapeHtml("&lt;") === "&amp;lt;", "an existing &lt; must be escaped again (escape & first)");
  assert(escapeHtml(42) === "42", "numbers are converted to strings");
}
```

:::solution
```javascript
function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
```
`&` must be replaced first. If we replaced `<` first, we would produce `&lt;`, and the later
`&` step would turn it into `&amp;lt;`, which the browser displays as the literal text
`&lt;`. `String(text)` makes numbers and other values safe to call string methods on.
:::
:::

:::exercise [easy] Render a list
Write `renderList(items)` that returns an HTML string for an unordered list with one `<li>`
per item, escaping each item. An empty array gives `<ul></ul>`. Include your own escaping
(you may copy the solution above).

```javascript starter
function renderList(items) {
  // your code here
}
```

```javascript tests
{
  assert(renderList(["a", "b"]) === "<ul><li>a</li><li>b</li></ul>", "got " + renderList(["a", "b"]));
  assert(renderList([]) === "<ul></ul>", "an empty array gives <ul></ul>");
  assert(renderList(["<b>x</b>"]) === "<ul><li>&lt;b&gt;x&lt;/b&gt;</li></ul>", "items must be escaped");
  assert(!renderList(["a", "b"]).includes(","), "there should be no commas between items (did you forget join?)");
}
```

:::solution
```javascript
function escapeHtml(text) {
  return String(text).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

function renderList(items) {
  return `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
}
```
`map` turns each item into an `<li>` string and `join("")` glues them with nothing in
between. Without `join`, putting the array inside a template literal would call its default
string conversion, which separates items with commas. The empty case needs no special code:
mapping an empty array gives an empty array, which joins to `""`.
:::
:::

:::exercise [medium] Text content
In the tree model, write `textContent(node)` that returns all the text inside `node`, in
document order, joined with no separator, like the DOM property of the same name. Text
directly in `node` and text in deeply nested elements both count.

```javascript starter
function textContent(node) {
  // your code here
}
```

```javascript tests
{
  const h = (tag, attrs = {}, ...children) => ({ tag, attrs, children });
  assert(textContent(h("p", {}, "Hello")) === "Hello", "a single text child");
  assert(textContent(h("p", {}, "Hello, ", h("b", {}, "world"), "!")) === "Hello, world!", "mixed text and elements");
  const deep = h("div", {}, h("ul", {}, h("li", {}, "a"), h("li", {}, h("i", {}, "b"), "c")));
  assert(textContent(deep) === "abc", "deeply nested text, in order");
  assert(textContent(h("br")) === "", "an element with no children has no text");
}
```

:::hint
Each child is either a string (use it as it is) or an element (recurse). `map` then `join("")`.
:::

:::solution
```javascript
function textContent(node) {
  return node.children
    .map((child) => (typeof child === "string" ? child : textContent(child)))
    .join("");
}
```
This is structural recursion over a tree: the text of a node is the text of its children,
glued together; a string child is its own text, and an element child's text is found by the
same function. The base case is hidden in the data: an element with no children maps to
`[]`, which joins to `""`.
:::
:::

:::exercise [medium] Serialise the tree
Write `toHTML(node)` that turns a model element back into an HTML string: the opening tag with
its attributes in the order they appear (each as ` name="value"`, value escaped), the children
(text escaped, elements serialised recursively), and the closing tag. **Void elements**
(`br`, `img`, `input`, `meta`, `link`, `hr`) have no children and no closing tag.

```javascript starter
const VOID = new Set(["br", "img", "input", "meta", "link", "hr"]);

function toHTML(node) {
  // your code here
}
```

```javascript tests
{
  const h = (tag, attrs = {}, ...children) => ({ tag, attrs, children });
  assert(toHTML(h("p", {}, "hi")) === "<p>hi</p>", "a simple element");
  assert(toHTML(h("a", { href: "/x", class: "link" }, "go")) === '<a href="/x" class="link">go</a>', "attributes in order");
  assert(toHTML(h("p", {}, "a ", h("b", {}, "bold"), " move")) === "<p>a <b>bold</b> move</p>", "nested elements");
  assert(toHTML(h("input", { name: "q" })) === '<input name="q">', "void elements have no closing tag");
  assert(toHTML(h("p", { title: 'say "hi"' }, "1 < 2")) === '<p title="say &quot;hi&quot;">1 &lt; 2</p>', "text and attribute values are escaped");
}
```

:::hint
Build the attribute string with `Object.entries(node.attrs).map(([k, v]) => ...).join("")`.
You will need an escaping function too. Handle the void case before you look at children.
:::

:::solution
```javascript
const VOID = new Set(["br", "img", "input", "meta", "link", "hr"]);

function escapeHtml(text) {
  return String(text).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

function toHTML(node) {
  const attrs = Object.entries(node.attrs)
    .map(([name, value]) => ` ${name}="${escapeHtml(value)}"`)
    .join("");
  const open = `<${node.tag}${attrs}>`;
  if (VOID.has(node.tag)) return open;
  const inner = node.children
    .map((c) => (typeof c === "string" ? escapeHtml(c) : toHTML(c)))
    .join("");
  return `${open}${inner}</${node.tag}>`;
}
```
`Object.entries` lists an object's properties in insertion order (for string keys), which is
why the attributes come out in the order they were written. Attribute values must be escaped
too: an unescaped `"` would end the attribute early and let the rest of the value become new
attributes, another XSS route. Browsers do the reverse of this function when they parse HTML,
and the real DOM offers this function as the `outerHTML` property.
:::
:::

:::exercise [hard] A small querySelectorAll
Write `querySelectorAll(root, selector)` for the tree model. It returns all matching elements
in document order (depth-first, parent before children), **including `root` itself if it
matches**. Support **compound selectors** built from an optional tag name followed by any
number of `#id` and `.class` parts, such as `li`, `.book`, `#books`, `li.book.done` or
`ul#books`. (No spaces in the selector.)

```javascript starter
function querySelectorAll(root, selector) {
  // your code here
}
```

```javascript tests
{
  const h = (tag, attrs = {}, ...children) => ({ tag, attrs, children });
  const tree = h("main", {},
    h("ul", { id: "books", class: "list" },
      h("li", { class: "book done" }, "A"),
      h("li", { class: "book" }, "B"),
      h("li", { class: "bookish" }, "C")),
    h("p", { class: "book" }, "D"));
  const texts = (nodes) => nodes.map((n) => n.children.join("")).join(",");
  assert(texts(querySelectorAll(tree, "li")) === "A,B,C", "select by tag");
  assert(texts(querySelectorAll(tree, ".book")) === "A,B,D", "select by class; 'bookish' is not 'book'");
  assert(texts(querySelectorAll(tree, "li.book")) === "A,B", "tag and class together");
  assert(texts(querySelectorAll(tree, ".book.done")) === "A", "two classes");
  assert(querySelectorAll(tree, "#books")[0].tag === "ul", "select by id");
  assert(querySelectorAll(tree, "ul#books.list").length === 1, "tag, id and class together");
  assert(querySelectorAll(tree, "main")[0] === tree, "the root itself can match");
  assert(querySelectorAll(tree, "li.missing").length === 0, "no matches gives []");
}
```

:::hint
Split the job in two. First **parse** the selector into `{ tag, id, classes }`, for example
with `selector.match(/^[a-zA-Z][\w-]*/)` for the tag and `selector.match(/[#.][\w-]+/g)` for
the rest. Then write `matches(node, parsed)`, and walk the tree in document order collecting
nodes that match (the `walk` generator from the lesson does the order for you). Compare
classes as whole words: split the `class` attribute on spaces.
:::

:::solution
```javascript
function parseSelector(selector) {
  const tag = selector.match(/^[a-zA-Z][\w-]*/)?.[0] ?? null;
  const parts = selector.match(/[#.][\w-]+/g) ?? [];
  return {
    tag,
    ids: parts.filter((p) => p[0] === "#").map((p) => p.slice(1)),
    classes: parts.filter((p) => p[0] === ".").map((p) => p.slice(1)),
  };
}

function matches(node, sel) {
  const classList = (node.attrs.class ?? "").split(/\s+/);
  return (sel.tag === null || node.tag === sel.tag)
    && sel.ids.every((id) => node.attrs.id === id)
    && sel.classes.every((c) => classList.includes(c));
}

function querySelectorAll(root, selector) {
  const sel = parseSelector(selector);
  const found = [];
  const visit = (node) => {
    if (matches(node, sel)) found.push(node);        // parent before children
    for (const child of node.children) {
      if (typeof child !== "string") visit(child);
    }
  };
  visit(root);
  return found;
}
```
Separating parsing from matching keeps each piece small and testable, which is how real
selector engines are organised. `?.[0]` reads "the first item, if the match succeeded";
`?? null` gives `null` when there is no tag. Splitting the `class` attribute into a list and
using `includes` compares whole class names, so `.book` does not match `bookish`, which a
substring test such as `"bookish".includes("book")` would get wrong. Visiting a node before
its children gives document order, the order the real `querySelectorAll` guarantees.
:::
:::

:::exercise [hard] Descendant selectors
Extend the previous exercise to support the **descendant combinator**: a space between two
compound selectors, as in `ul li` or `main .list .done`. An element matches `A B` if it
matches `B` and has an **ancestor** (parent, grandparent, ...) that matches `A`; with more
parts, the ancestors must match the earlier parts in order, from nearest outward, as in CSS.
Return matches in document order, each element at most once. Only consider ancestors inside
the `root` you were given (including `root` itself).

```javascript starter
function querySelectorAll(root, selector) {
  // your code here
}
```

```javascript tests
{
  const h = (tag, attrs = {}, ...children) => ({ tag, attrs, children });
  const tree = h("main", { class: "app" },
    h("nav", {}, h("ul", {}, h("li", { class: "active" }, "Home"), h("li", {}, "About"))),
    h("section", {},
      h("ul", { class: "list" },
        h("li", { class: "done" }, "A"),
        h("li", {}, h("span", { class: "done" }, "B")))));
  const texts = (nodes) => nodes.map((n) => n.children.filter((c) => typeof c === "string").join("")).join(",");
  assert(texts(querySelectorAll(tree, "nav li")) === "Home,About", "li inside nav");
  assert(texts(querySelectorAll(tree, "section .done")) === "A,B", "any depth below section");
  assert(texts(querySelectorAll(tree, ".list li.done")) === "A", "compound part on the right");
  assert(texts(querySelectorAll(tree, "main ul .done")) === "A,B", "three parts");
  assert(querySelectorAll(tree, "nav .done").length === 0, "nothing marked done in nav");
  assert(querySelectorAll(tree, "ul ul li").length === 0, "no ul inside another ul");
  assert(querySelectorAll(tree, ".app li").length === 4, "four li elements under .app, each once");
  assert(querySelectorAll(tree, "li").length === 4, "a single part still works");
}
```

:::hint
Walk the tree while carrying the **path** of ancestors (an array, nearest last). A node
matches when it matches the last part, and the earlier parts can be found among its ancestors
from nearest outward: go backwards through the path, and each time an ancestor matches the
next part (also going backwards), move on to the part before it. It is enough to find them
greedily, nearest first.
:::

:::solution
```javascript
function parseCompound(s) {
  const tag = s.match(/^[a-zA-Z][\w-]*/)?.[0] ?? null;
  const parts = s.match(/[#.][\w-]+/g) ?? [];
  return {
    tag,
    ids: parts.filter((p) => p[0] === "#").map((p) => p.slice(1)),
    classes: parts.filter((p) => p[0] === ".").map((p) => p.slice(1)),
  };
}

function matches(node, sel) {
  const classList = (node.attrs.class ?? "").split(/\s+/);
  return (sel.tag === null || node.tag === sel.tag)
    && sel.ids.every((id) => node.attrs.id === id)
    && sel.classes.every((c) => classList.includes(c));
}

function querySelectorAll(root, selector) {
  const parts = selector.trim().split(/\s+/).map(parseCompound);
  const last = parts.length - 1;
  const found = [];

  function ancestorsMatch(path) {
    let p = last - 1;                       // next part we need to find
    for (let i = path.length - 1; i >= 0 && p >= 0; i--) {
      if (matches(path[i], parts[p])) p--;  // nearest matching ancestor first
    }
    return p < 0;                           // all earlier parts were found
  }

  function visit(node, path) {
    if (matches(node, parts[last]) && ancestorsMatch(path)) found.push(node);
    for (const child of node.children) {
      if (typeof child !== "string") visit(child, [...path, node]);
    }
  }

  visit(root, []);
  return found;
}
```
Browsers match selectors **right to left**, as this solution does: first test the element
against the rightmost part (most elements fail here, cheaply), and only then search upwards
through its ancestors. Greedy matching is correct for the descendant combinator: if an
ancestor matches the part we are looking for, taking the nearest one never hurts, because any
ancestor further out that could serve for the earlier parts is still available above it.
Visiting each node once means each element is reported at most once, in document order, even
when several ancestors could satisfy the selector (the `.app li` test). Copying the path with
`[...path, node]` is simple; a faster version would push and pop one shared array.
:::
:::

:::summary
- **HTML** gives a page its structure: nested elements with attributes such as `id` and
  `class`. Choose **semantic elements** (`button`, `nav`, `label`) for meaning and accessibility.
- **CSS** rules pair a selector with declarations. When rules conflict, the **cascade**
  compares **specificity** $(a, b, c)$ = (ids, classes/attributes/pseudo-classes, types)
  first, then source order; some properties are inherited.
- The **DOM** is the live tree of nodes the browser builds from HTML. `document.querySelector`
  and `querySelectorAll` take CSS selectors; `textContent`, `classList`, `setAttribute`,
  `createElement`, `append` and `remove` read and change the tree, and the screen follows.
- Toggling a class and letting CSS (often custom properties) do the styling is the clean way
  to change appearance from JavaScript.
- Never put untrusted text into `innerHTML`: use `textContent` or escape `& < > " '` to avoid
  **XSS**.
- Writing pure render functions from data to HTML, and walking trees recursively, lets you
  test page logic without a browser.
:::
