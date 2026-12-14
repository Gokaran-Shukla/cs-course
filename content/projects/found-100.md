---
title: "Project: From keypress to pixel"
---

You press the **A** key. Within a few hundredths of a second, an "a" appears on your screen.
In between, that single press has passed through a tiny computer inside the keyboard, a cable
or radio link, the operating system's kernel and drivers, the app you are typing into, a font,
the graphics hardware and the screen itself, touching almost everything in this module. Your
project is to explain that journey on **one illustrated page**, so clearly that a friend who has
never studied computing could follow it.

Explaining something simply is the best test of whether you understand it. Professional
engineers write documents like this ("what happens when…") all the time, and "what happens when
you type a letter / open a web page?" is a classic job-interview question.

## What you'll make

A single page (A4 or letter size, paper or digital) that contains:

* a **diagram** of the path from finger to pixel, with every major stage drawn as a box and
  every hand-over as an arrow;
* short **captions** (one to three sentences each) explaining what happens at each stage, using
  the vocabulary of this module: bits, bytes, encoding, CPU, RAM, process, kernel, driver,
  system call, pixel, RGB;
* a **timeline**: roughly how long each stage takes, and the total;
* at least one **"zoom-in" panel** that shows the actual bits or bytes at one point of the
  journey (for example, the code for "a" in ASCII and binary, or the RGB values of a few pixels
  of the letter).

You can draw it by hand, in a slides program, in a drawing app, or with Python and matplotlib.
What matters is that it is correct, clear and complete.

## Specification

Your page must:

1. Cover **at least eight stages**, in order, from the key being pressed to the light leaving the
   screen. The stages you must include somewhere are: the keyboard detecting the press; the
   signal reaching the computer; the operating system (interrupt, driver, kernel); the event
   being delivered to the right app; the app updating its text; turning the character into
   pixels; and the screen displaying them.
2. Show the letter at **three levels of representation** somewhere on the page: as a key
   position (which key was pressed), as a character code (Unicode/ASCII number, in decimal and
   binary), and as pixels.
3. Give a **time estimate** for each stage and a **total**, with a note that the numbers are
   approximate. Your total should be in a realistic range (see the hints).
4. Use every technical word **correctly**, and define any word a non-specialist wouldn't know.
5. Fit on **one page** and be readable when printed. Aim for about 300 to 600 words of text
   plus the diagram.
6. End with a short **"Sources"** list naming the books, articles or documentation you used.

## Leads

### First step

Before drawing anything, write a plain list of every "hand-over" you can think of: *finger →
switch → keyboard's chip → cable → computer → … → screen → eye*. Don't worry about order or
gaps. Then put the list in order and mark the places where you are unsure. Those question marks
are your research plan.

### Milestones

:::note Milestone 1: the keyboard
Find out what happens inside the keyboard. How does a keyboard with 100 keys detect which one
you pressed without 100 separate wires? What is a **scan code**?

:::hint
Look up the **key matrix**: keys sit at the crossings of rows and columns, and the keyboard's own
small processor (a **microcontroller**) checks the rows and columns hundreds or thousands of
times a second. Also look up **debouncing**: a mechanical switch "bounces" for a few
milliseconds, and the keyboard must not report one press as several. The keyboard sends a code
for the key *position*, not a letter: the same key gives "a" on an English layout and "q" on a
French one.
:::
:::

:::note Milestone 2: from keyboard to computer
How does the code travel to the computer, and how often? What changes for a wireless keyboard
or a phone's touch screen?

:::hint
For wired keyboards, look up **USB HID** (Human Interface Device). The computer *polls* a USB
keyboard at a fixed rate: commonly 125 times a second (every 8 ms) for ordinary keyboards and
1,000 times a second for gaming keyboards. Bluetooth keyboards send radio packets instead. On a
phone, the touch controller reports a touch position and the on-screen keyboard app decides
which key you hit.
:::
:::

:::note Milestone 3: the operating system takes over
What does the OS do when the keyboard's report arrives? Name the pieces you met in lesson 4.

:::hint
The hardware raises an **interrupt**, so the CPU pauses what it is doing and runs kernel code.
The keyboard **driver** reads the report. The OS turns the key position into a character using
your **keyboard layout** setting (this is where Shift, Caps Lock and language settings come in),
then places an "event" in a queue. The window system sends it to the app whose window has
**focus**. Which process gets it? Only the focused one: a nice link to memory protection and
security.
:::
:::

:::note Milestone 4: the app and the character
What does the app (say, a text editor) do with the event? Where is the letter stored, and as what?

:::hint
The app's **event loop** picks up the event and inserts the character into the document it keeps
in **RAM**. Inside, the letter is a number: "a" is Unicode code point 97, stored in UTF-8 as the
single byte `01100001` (lesson 2). Nothing has been saved to storage yet, which is why a power cut
at this moment would lose it (lesson 3). This is a good place for your "zoom-in" panel. You can
check your numbers with the code box at the bottom of this page.
:::
:::

:::note Milestone 5: from character to pixels to light
How does the number 97 become a shape on the screen? And when does the screen actually show it?

:::hint
Look up **fonts** and **glyphs**: a font file stores the outline of each character's shape, and
the app (or OS) **rasterises** the outline into a small grid of pixels, using shades of grey or
colour at the edges (**anti-aliasing**) so it looks smooth. The new pixels are drawn into a block
of memory called the **frame buffer**, combined with the other windows by the **compositor**,
and sent by the **GPU** (graphics processor) to the screen. A typical screen refreshes 60 times a
second, every 16.7 ms (120 Hz screens every 8.3 ms), so your letter may wait for the next refresh.
The screen's pixels then take a few milliseconds to change.
:::
:::

:::note Milestone 6: the timeline and the final page
Add up your time estimates, then design the page: diagram first, captions second, timeline and
zoom-in panel last.

:::hint
Measurements of real computers find that "keyboard-to-screen" delay is usually somewhere between
about 30 and 150 ms, and old 1980s computers were often *faster* than modern ones because there
were fewer layers in between. If your total is under 10 ms or over 500 ms, recheck your numbers.
Give each stage a range rather than a single number if you're unsure. Ask a friend to read your
draft and tell you the first place they got lost: fix that place, and repeat.
:::
:::

### Resources (by name)

* **Charles Petzold, *Code: The Hidden Language of Computer Hardware and Software*** (2nd edition):
  the module's reading; the chapters on codes, binary, memory and the processor cover the
  journey's lower half beautifully.
* **Nisan and Schocken, *The Elements of Computing Systems*** (the "Nand to Tetris" course): its
  chapters on the screen and keyboard memory maps show how a simple computer connects keys and
  pixels to memory.
* **Dan Luu's essay *Computer latency: 1977–2017***: real measurements of keypress-to-screen delay
  on dozens of machines, with explanations of where the time goes.
* **The USB HID specification**, from the USB Implementers Forum: skim the overview only, for how
  keyboards describe key presses.
* **The Unicode Standard** and its code charts: for the exact code point of any character you use.
* Your own computer's **keyboard settings** (layout, repeat rate) and **display settings**
  (resolution, refresh rate): real numbers for your timeline.

### Check your work

Before you call it finished, check each of these:

* [ ] Every stage in the specification appears, in the right order, and every arrow is labelled
  with *what* is handed over (an electrical signal, a scan code, an event, a character code,
  pixels, light).
* [ ] The three representations of the letter are present and the numbers are right (use the
  code box below).
* [ ] Every time estimate has a source or a reason, and the total is in a realistic range.
* [ ] You can point to where each of these module ideas appears: **binary**, **encoding**,
  **RAM**, **CPU**, **interrupt or driver**, **process**, **pixel/RGB**.
* [ ] Someone who hasn't taken this course read it and could retell the journey in their own
  words.
* [ ] It fits on one page and has a Sources list.

This code box gives you exact numbers for your zoom-in panel and a starting chart for your
timeline. Change the letter and the stage times to match your own research, then press **Run**:

```python run
import matplotlib.pyplot as plt

letter = "a"
code = ord(letter)
print(f"Letter {letter!r}: Unicode code point {code}, binary {code:08b}, "
      f"UTF-8 bytes {list(letter.encode('utf-8'))}")

# Rough, illustrative stage times in milliseconds: REPLACE these with your own estimates.
stages = [
    ("key travel + debounce", 5),
    ("keyboard scan + USB poll", 8),
    ("interrupt, driver, OS", 1),
    ("event to the app", 2),
    ("app updates text", 2),
    ("font rasterising + drawing", 3),
    ("wait for next screen refresh", 8),
    ("screen pixels change", 10),
]
total = sum(ms for _, ms in stages)
print("Total (illustrative):", total, "ms")

fig, ax = plt.subplots(figsize=(8, 3))
start = 0
for name, ms in stages:
    ax.barh(0, ms, left=start)
    ax.text(start + ms / 2, 0.45, name, rotation=40, ha="left", va="bottom", fontsize=8)
    start += ms
ax.set_yticks([])
ax.set_ylim(-0.6, 2.2)
ax.set_xlabel("time after the key starts moving (ms)")
ax.set_title("From keypress to pixel: a timeline (replace with your numbers)")
fig.tight_layout()
```

## Stretch goals

* **Two keyboards, one page.** Add a second, thinner path showing what's different when you
  type on a **phone's touch screen** (touch controller, on-screen keyboard app, autocorrect).
* **Typing over the network.** Add a panel for typing into a shared online document: the
  character now also travels as packets, through DNS-resolved servers, to a collaborator's
  screen (lesson 6). How much time does that add for someone on another continent?
* **Measure it.** Film your screen and keyboard with a phone's slow-motion camera (often 240
  frames a second, so about 4 ms per frame), count the frames between the key going down and the
  letter appearing, and compare with your estimate.
* **Make it interactive.** After the next module, turn your page into a small Python program
  that prints the journey stage by stage, with the timings.

:::challenge Build your own
Here are three more projects at this level, each with a lead to get you started. Pick one that
excites you, or invent your own along the same lines: choose an everyday action, follow it all
the way down through the layers, and explain it to someone else.

**1. The life of a photo.** Explain on one page everything that happens from the moment you take
a photo on your phone until it appears on a friend's phone in another country: light on the
camera sensor, pixels and RGB values, JPEG compression, saving to storage as a file, being split
into packets, routed across the internet, and decoded and drawn on the other screen.
*Lead:* start with your own numbers. Find a real photo's resolution and file size in your
phone's photo details, calculate its raw RGB size (lesson 2) and the compression ratio, then
work out how many 1,500-byte packets it needs (lesson 6).

**2. Teach binary with five cards.** Make a set of five paper cards showing 1, 2, 4, 8 and 16
dots, and design a short activity that teaches a younger student or family member to count from
0 to 31 in binary by turning cards face up or face down, then to send a secret message using
5-bit letter codes (A = 1, B = 2, …).
*Lead:* look up the **CS Unplugged** "binary numbers" activity for inspiration, then test your
activity on one real person and rewrite the instructions wherever they got stuck. Add a "why
computers use two states" explanation in your own words (lesson 1).

**3. Trace your own internet.** Measure how far, in time, your computer is from servers around
the world, and compare with the speed of light. Use the `ping` command to measure round-trip
times and `tracert` (Windows) or `traceroute` (macOS, Linux) to list the routers on the way,
for well-known sites hosted on different continents.
*Lead:* for each server, note the round-trip time, look up the approximate distance between your
city and the city the server is in, and calculate the physical minimum (2 × distance ÷ 200,000
km/s). Present a table and a map of the ratio "measured ÷ minimum", and explain the gaps using
routing, router delays and cable paths (lesson 6). Note: some networks block these tools'
packets, so a few lines of asterisks in `traceroute` are normal.
:::
