---
title: "Representing text, images and sound"
minutes: 50
objectives:
  - "Explain how agreed codes (encodings) let numbers stand for letters, colours and sounds"
  - "Use ASCII and Unicode code points, and explain why UTF-8 uses 1 to 4 bytes per character"
  - "Describe an image as a grid of pixels and calculate the size of an uncompressed image"
  - "Explain sampling and bit depth, and calculate the size of uncompressed audio"
  - "Tell lossless from lossy compression and say why compression matters"
---

You type "Hi 👋" and press send. A moment later your friend's phone, made by a different
company and running different software, shows exactly the same two letters and the same
little waving hand. Yet all that travelled between the two phones was a row of 0s and 1s.
How did both phones agree what those bits meant? And how can the same 0s and 1s also be
holiday photos, voice notes and films? This lesson answers that, and along the way you'll
build a picture out of numbers and draw a sound wave.

## Bits mean nothing until we agree on a code

From the last lesson, a byte is 8 bits, which can be read as a number from 0 to 255. But
the byte `01001000` doesn't "know" what it is. It could be:

* the number 72,
* the letter `H`,
* the brightness of one dot in a photo,
* one tiny slice of a sound.

What it means depends entirely on an **agreement** between the program that wrote it and
the program that reads it. Such an agreement is called an **encoding**: a rule for turning
some kind of information into numbers (and so into bits) and back again.

:::definition Encoding
An **encoding** is an agreed rule for representing information as numbers. To
**encode** is to turn information into numbers; to **decode** is to turn the numbers back.
:::

Think of Morse code: dots and dashes mean nothing by themselves, but because ship operators
all agreed that `·−` means A, they could talk. Computers use the same idea for everything.
So the recipe for any kind of data is the same:

1. Find a way to describe it with **numbers**.
2. Store the numbers in **binary**.

The rest of this lesson applies that recipe to text, then images, then sound.

## Text: ASCII and Unicode

### ASCII: a number for every key

The simplest idea is to number the characters. In 1963 American engineers agreed on
**ASCII** (the American Standard Code for Information Interchange, said "ask-ee"). It gives
a number from 0 to 127 to each English letter, digit, punctuation mark and a few control
signals such as "new line". 128 values fit in 7 bits, so each character fits easily in one
byte.

| Character | Code | Binary | | Character | Code | Binary |
|:---:|---:|---|---|:---:|---:|---|
| space | 32 | `00100000` | | `A` | 65 | `01000001` |
| `0` | 48 | `00110000` | | `B` | 66 | `01000010` |
| `1` | 49 | `00110001` | | `Z` | 90 | `01011010` |
| `9` | 57 | `00111001` | | `a` | 97 | `01100001` |
| `!` | 33 | `00100001` | | `z` | 122 | `01111010` |

The designers chose the numbers cleverly. The letters are in order, so `B` is one more than
`A`, which makes sorting easy. And a lower-case letter is exactly 32 more than its capital:
in binary, they differ in a single bit.

In Python, `ord` gives the code of a character and `chr` goes back from a code to the
character. Press **Run**:

```python run
print(ord("A"))     # the code for capital A
print(ord("a"))     # lower-case a is 32 more
print(chr(72), chr(105))   # which characters are 72 and 105?
for ch in "Hi!":
    print(ch, "->", ord(ch), "->", format(ord(ch), "08b"))
```

The last two lines go through each character of `"Hi!"` and show its code and its 8-bit
pattern. Those three bytes are literally what a computer stores for the text `Hi!`.

Note that the **digit** `"7"` (code 55) is not the **number** 7. When you type 7 into a
form, the computer first receives the character code 55, and a program must convert it.
This is why, in the next module, you'll see Python treat `"7"` and `7` differently.

### Unicode: every character in every language

ASCII has no `é`, no `ß`, no `अ`, no `ع`, no `中`, no `😀`. For decades different countries
used different, clashing codes, and text sent from one computer often arrived as gibberish.
The fix is **Unicode**, a single catalogue that gives every character in every writing
system its own number, called a **code point**. Unicode now lists about 150,000 characters,
including about 3,800 emoji, and has room for over a million. Code points are written in
hex with `U+` in front: `A` is U+0041 (65, the same as ASCII), `é` is U+00E9, `中` is
U+4E2D and 👋 is U+1F44B.

```python run
for ch in ["A", "é", "अ", "ع", "中", "👋"]:
    print(ch, "code point:", ord(ch), "=", "U+" + format(ord(ch), "04X"))
```

### UTF-8: storing code points as bytes

A code point can be as large as about 1.1 million, which needs 21 bits. Storing every
character in 4 bytes would make plain English text four times bigger than necessary. The
clever answer, used by almost every web page today, is **UTF-8**: a **variable-length**
encoding that uses

| Code points | Bytes in UTF-8 | Examples |
|---|:---:|---|
| 0 to 127 (ASCII) | 1 | `A`, `7`, `!` |
| 128 to 2,047 | 2 | `é`, `ß`, `ع`, Greek, Cyrillic |
| 2,048 to 65,535 | 3 | `अ`, `中`, `€`, `☕` |
| 65,536 and above | 4 | most emoji, `👋`, `😀` |

So English text costs one byte per letter, exactly as in ASCII (old ASCII files *are* valid
UTF-8), while every other script still works. Python's `.encode("utf-8")` shows the actual
bytes:

```python run
for text in ["A", "é", "中", "👋", "Hi 👋"]:
    data = text.encode("utf-8")
    print(repr(text), "->", len(data), "bytes:", list(data))
```

When the writing program and the reading program disagree about the encoding, you get
**mojibake** (Japanese for "character transformation"): `café` written in UTF-8 but read as an
old Western code shows up as `cafÃ©`. You've probably seen this in emails. Here it is
happening on purpose:

```python run
data = "café".encode("utf-8")          # store correctly as UTF-8
print(data.decode("utf-8"))            # read with the right code
print(data.decode("latin-1"))          # read with the WRONG code: mojibake
```

:::example Decoding a secret message
**Problem.** A friend sends you these ASCII codes: 67, 111, 100, 101, 33. What does the
message say?

**Plan.** Look each number up in the ASCII table (or use `chr`).

**Solution.**

1. 67: capitals start at 65 = A, so 67 is the third capital, **C**.
2. 111: lower-case starts at 97 = a; 111 − 97 = 14, the 15th letter, **o**.
3. 100: 100 − 97 = 3, the 4th letter, **d**.
4. 101: **e**.
5. 33: **!**

The message is **Code!** Let Python check:

```python run
codes = [67, 111, 100, 101, 33]
print("".join(chr(c) for c in codes))
```

**Check.** Each `chr` result matches our hand lookup.
:::

## Images: a grid of numbers

Look very closely at any screen (a magnifying glass helps) and you'll see it's made of tiny
coloured squares called **pixels** (short for *picture elements*). A digital image is just a
grid of pixels, and each pixel is stored as numbers.

### Black and white, then shades of grey

The simplest image uses one bit per pixel: 0 for black, 1 for white. Here is a 7 × 7
smiley face as a grid of numbers, drawn by Python. Read the grid, then look at the picture:

```python run
import matplotlib.pyplot as plt

smiley = [
    [1, 1, 1, 1, 1, 1, 1],
    [1, 1, 0, 1, 0, 1, 1],
    [1, 1, 0, 1, 0, 1, 1],
    [1, 1, 1, 1, 1, 1, 1],
    [1, 0, 1, 1, 1, 0, 1],
    [1, 1, 0, 0, 0, 1, 1],
    [1, 1, 1, 1, 1, 1, 1],
]
for row in smiley:
    print(" ".join("#" if v == 0 else "." for v in row))

plt.imshow(smiley, cmap="gray")
plt.axis("off")
plt.title("7 x 7 pixels, 1 bit each")
```

For a **greyscale** photo we use one byte per pixel: 0 is black, 255 is white and the 254
numbers in between are shades of grey. Change any number in the grid below and run again:

```python run
import matplotlib.pyplot as plt

grey = [
    [  0,  40,  80, 120, 160, 200, 255],
    [ 40,  80, 120, 160, 200, 255, 200],
    [ 80, 120, 160, 200, 255, 200, 160],
    [120, 160, 200, 255, 200, 160, 120],
]
plt.imshow(grey, cmap="gray", vmin=0, vmax=255)
plt.axis("off")
plt.title("Each number is one pixel's brightness (0 to 255)")
```

### Colour: red, green and blue

Your screen makes every colour by mixing three lights: **red**, **green** and **blue**
(**RGB**). Each pixel stores three bytes, one per colour, each from 0 (off) to 255 (full
brightness). That gives $256^3 = 16{,}777{,}216$ possible colours, more than the human eye
can tell apart.

| (R, G, B) | Colour | Hex code |
|---|---|---|
| (255, 0, 0) | red | `#FF0000` |
| (0, 255, 0) | green | `#00FF00` |
| (255, 255, 0) | yellow (red + green light) | `#FFFF00` |
| (255, 255, 255) | white (all three full) | `#FFFFFF` |
| (0, 0, 0) | black (all off) | `#000000` |
| (128, 128, 128) | mid grey | `#808080` |

Mixing *light* is not like mixing paint: red and green light make yellow. Here is a tiny
2 × 3 colour image built from RGB triples:

```python run
import matplotlib.pyplot as plt

image = [
    [(255, 0, 0),   (0, 255, 0),   (0, 0, 255)],
    [(255, 255, 0), (255, 255, 255), (0, 0, 0)],
]
plt.imshow(image)
plt.axis("off")
plt.title("2 x 3 pixels, 3 bytes each")
print("Bytes needed:", 2 * 3 * 3)
```

The number of pixels is the **resolution**. A Full HD screen is 1920 × 1080 pixels; a
typical phone camera takes photos of about 12 megapixels (12 million pixels), roughly
4000 × 3000.

:::example How big is a photo?
**Problem.** A phone takes a 4000 × 3000 colour photo. How many bytes would it take stored
as raw RGB? Why is the file on your phone only about 3 MB?

**Plan.** Count pixels, multiply by bytes per pixel, compare with the real file size.

**Solution.**

1. Pixels: 4000 × 3000 = 12,000,000.
2. Bytes: 3 per pixel (R, G, B), so 36,000,000 bytes = **36 MB**.
3. The real JPEG file is about 3 MB, roughly 12 times smaller.

```python run
pixels = 4000 * 3000
raw = pixels * 3
print("Pixels:", pixels)
print("Raw size:", raw / 1e6, "MB")
print("Compression ratio for a 3 MB JPEG: about", round(raw / 3e6), "to 1")
```

**Check and explanation.** The JPEG is smaller because it is **compressed**, using the
tricks in the last section of this lesson: it throws away fine detail your eye barely
notices. Without compression, a 128 GB phone would hold only about 3,500 photos instead of
about 40,000.
:::

## Sound: sampling a wave

Sound is a wave: air pressure rising and falling hundreds or thousands of times a second.
A microphone turns that into a smoothly changing voltage. A smooth curve has infinitely
many points, but a computer can store only a finite list of numbers. The solution is to
**sample**: measure the height of the wave at regular, very short intervals and store each
measurement as a number.

```text
 pressure
    ▲         ●  ●
    │      ●        ●                        ● = a sample: one stored number
    │   ●              ●
  0 ┼●─────────────────────●─────────────────●──▶ time
    │                         ●           ●
    │                            ●     ●
    │                               ●
```

Two settings decide the quality:

* **Sample rate**: how many samples per second. CD audio uses **44,100** per second (44.1 kHz).
  A rule called the *Nyquist–Shannon sampling theorem* says you must sample at more than twice
  the highest frequency you want to keep. Human hearing tops out around 20,000 Hz, so
  44,100 per second is just enough.
* **Bit depth**: how many bits per sample. CD audio uses **16 bits**, so each sample is one of
  65,536 levels. Fewer bits make the "steps" coarser and add a hiss.

The program below draws a sound wave of 440 Hz (the note A that orchestras tune to) and samples
it, first coarsely, then finely. Run it and compare the dots with the smooth curve:

```python run
import numpy as np
import matplotlib.pyplot as plt

t = np.linspace(0, 0.005, 1000)              # 5 milliseconds of time
wave = np.sin(2 * np.pi * 440 * t)           # a pure 440 Hz tone

fig, axes = plt.subplots(2, 1, figsize=(7, 4), sharex=True)
for ax, rate in zip(axes, [4000, 44100]):
    ts = np.arange(0, 0.005, 1 / rate)       # the sampling moments
    ax.plot(t * 1000, wave, color="lightgray")
    ax.plot(ts * 1000, np.sin(2 * np.pi * 440 * ts), "o", markersize=3)
    ax.set_title(f"{rate} samples per second: {len(ts)} numbers for 5 ms")
axes[1].set_xlabel("time (milliseconds)")
fig.tight_layout()
print("At 44,100 samples per second, one second of one channel is 44,100 numbers.")
```

:::example One minute of CD-quality audio
**Problem.** How many bytes does one minute of uncompressed CD audio need? CD audio is
stereo (2 channels), 44,100 samples per second, 16 bits per sample.

**Plan.** Samples per second × bytes per sample × channels × seconds.

**Solution.**

1. 16 bits = 2 bytes per sample.
2. Per second: 44,100 × 2 bytes × 2 channels = 176,400 bytes.
3. Per minute: × 60 = 10,584,000 bytes ≈ **10.6 MB**.

```python run
per_second = 44100 * 2 * 2
per_minute = per_second * 60
print("Bytes per second:", per_second)
print("MB per minute:", per_minute / 1e6)
print("Bit rate in kilobits per second:", per_second * 8 / 1000)
```

**Check.** The bit rate, 1,411.2 kbps, is the well-known figure for CD audio. A typical MP3
at 128 kbps is about 11 times smaller, which is why a 4-minute song is around 4 MB as an MP3
but about 42 MB on a CD.
:::

## Compression: saying the same thing in fewer bytes

Raw data is huge. One minute of uncompressed Full HD video (1920 × 1080 pixels, 3 bytes
each, 30 frames a second) is about 11 GB. Streaming services send it at a few megabits per
second instead. They can, thanks to **compression**: encoding data in fewer bits.

There are two kinds:

* **Lossless** compression shrinks the data so that decoding gives back **exactly** the
  original, bit for bit. It works by spotting repetition. ZIP files and PNG images are lossless.
  You must use lossless compression for text and programs: one wrong bit in a bank record is
  a disaster.
* **Lossy** compression throws away details that people are unlikely to notice: very fine
  textures in photos (JPEG), sounds masked by louder sounds (MP3, AAC), small changes between
  video frames (H.264, AV1). The result is far smaller but can never be restored exactly.

The simplest lossless method is **run-length encoding**: instead of storing `WWWWWWBBBWWWW`,
store "6 W, 3 B, 4 W". Run it:

```python run
row = "WWWWWWBBBWWWW"
runs = []
current, count = row[0], 0
for ch in row:
    if ch == current:
        count += 1
    else:
        runs.append((count, current))
        current, count = ch, 1
runs.append((count, current))

print("Original:", row, "=", len(row), "characters")
print("Encoded: ", runs)
print("Stored as:", "".join(f"{n}{c}" for n, c in runs), "=",
      len("".join(f"{n}{c}" for n, c in runs)), "characters")
```

This works brilliantly on images with big flat areas (early fax machines used it), and
badly on varied data: `WBWBWB` becomes `1W1B1W1B1W1B`, which is *longer*. No lossless method
can shrink every possible input; it only wins when the data has patterns.

:::warning Common mistakes
1. **Thinking a file "contains" letters or colours.** It contains only bytes. The same bytes
   are text, a picture or noise depending on which encoding the reading program applies.
   Changing a file's name from `.txt` to `.jpg` doesn't turn it into a photo.
2. **Confusing the digit with the number.** The character `"7"` has code 55. Text that looks
   like a number must be converted before you can do arithmetic with it.
3. **Assuming one character = one byte.** True only for ASCII characters in UTF-8. `é` is 2
   bytes, `中` is 3 and most emoji are 4. Systems that limit "characters" by counting bytes
   cut emoji in half.
4. **Mixing paint and light.** On screens, red + green = yellow and all three at full = white.
5. **Thinking lossy compression can be undone.** Once a JPEG or MP3 has discarded detail, it
   is gone. Re-saving a JPEG many times makes it steadily worse.
:::

:::quiz Quick check
- q: "The bytes 72, 105 are read as ASCII text. What do they say?"
  options: ["`Hi`", "`hi`", "`HI`", "`72105`"]
  answer: A
  solution: |
    1. 72: capitals start at 65 (A), and 72 − 65 = 7, the 8th letter: **H**.
    2. 105: lower case starts at 97 (a), and 105 − 97 = 8, the 9th letter: **i**.
    3. So the text is **Hi**. B and C get the capitals wrong (h would be 104, I would be 73). D treats the bytes as digits to print, not as character codes.
- q: "How many bytes does the emoji 👋 take in UTF-8?"
  options: ["1", "2", "3", "4"]
  answer: D
  solution: |
    1. 👋 is code point U+1F44B, which is 128,075 in decimal.
    2. UTF-8 uses 4 bytes for every code point of 65,536 and above.
    3. So the answer is **4**. 1 byte is only for ASCII (0 to 127); 2 bytes cover up to 2,047; 3 bytes up to 65,535.
- q: "Which of these are lossy formats? Select all that apply."
  type: multi
  options: ["JPEG photos", "ZIP archives", "MP3 music", "PNG images"]
  answer: [A, C]
  solution: |
    1. JPEG discards fine detail the eye barely notices: lossy.
    2. ZIP must give back every file exactly: lossless.
    3. MP3 discards sounds masked by louder sounds: lossy.
    4. PNG stores images exactly: lossless.
    5. So **A and C**.
- q: "A greyscale image is 100 × 50 pixels with 1 byte per pixel. How big is it uncompressed?"
  options: ["150 bytes", "5,000 bytes", "15,000 bytes", "40,000 bytes"]
  answer: B
  solution: |
    1. Pixels: 100 × 50 = 5,000.
    2. Greyscale uses 1 byte per pixel, so 5,000 × 1 = **5,000 bytes**.
    3. A adds instead of multiplying; C assumes 3 bytes per pixel (RGB colour); D counts bits (5,000 × 8).
:::

## Exercises

As before, replace each `None` with your answer and press **Run tests**. Text answers go in
quotes, like `answer = "yellow"`.

:::exercise [easy] Look up a letter
What is the ASCII code of capital `Z`? And of lower-case `z`?

```python starter
code_Z = None
code_z = None
```
```python tests
assert code_Z is not None and code_z is not None, "Fill in both values."
assert code_Z == ord("Z"), "Capital A is 65 and Z is the 26th letter."
assert code_z == ord("z"), "Lower-case letters are 32 more than capitals."
print("Correct!")
```

:::solution
```python
code_Z = 90
code_z = 122
```
`A` is 65 and `Z` is 25 letters later: 65 + 25 = 90. Lower case is 32 more: 90 + 32 = 122.
:::
:::

:::exercise [easy] Name that colour
What colour is the RGB pixel (255, 255, 0)? Answer with one word in quotes, in lower case.
And how many bytes does one RGB pixel take? Put that in `bytes_per_pixel`.

```python starter
answer = None
bytes_per_pixel = None
```
```python tests
assert answer is not None and bytes_per_pixel is not None, "Fill in both values."
assert str(answer).strip().lower() == "yellow", "Full red light plus full green light, no blue..."
assert bytes_per_pixel == 3, "One byte each for red, green and blue."
print("Correct!")
```

:::solution
```python
answer = "yellow"
bytes_per_pixel = 3
```
Full red and full green light with no blue makes **yellow**: screens mix light, not paint.
Each pixel stores three bytes, one for each of R, G and B.
:::
:::

:::exercise [medium] Size of a song
How many **megabytes** (decimal, 10⁶ bytes) does a 3-minute song take as uncompressed CD
audio (44,100 samples per second, 16 bits, stereo)? Round to one decimal place.

```python starter
answer = None
```
```python tests
assert answer is not None, "Replace None with your answer."
expected = 44100 * 2 * 2 * 180 / 1e6
assert abs(answer - expected) < 0.06, "Not quite. Bytes per second = 44,100 × 2 bytes × 2 channels; then × 180 seconds."
print("Correct!")
```

:::hint
Per second: 44,100 × 2 × 2 = 176,400 bytes. A 3-minute song lasts 180 seconds.
:::

:::solution
```python
answer = 31.8
```
1. 16 bits = 2 bytes per sample; stereo = 2 channels.
2. Per second: 44,100 × 2 × 2 = 176,400 bytes.
3. For 180 s: 176,400 × 180 = 31,752,000 bytes ≈ **31.8 MB**.

As a 128 kbps MP3 it would be 128,000 ÷ 8 × 180 = 2.88 MB, about 11 times smaller.
:::
:::

:::exercise [medium] Run-length encoding by hand
Run-length encode the row of pixels `BBBBWWBBBBBBBBW` in the style `4B2W…`. Put the result
in `answer` as text.

```python starter
answer = None
```
```python tests
assert answer is not None, "Replace None with your answer in quotes."
assert answer.replace(" ", "") == "4B2W8B1W", "Count each run carefully: how many B's at the start, then how many W's, and so on."
print("Correct!")
```

:::solution
```python
answer = "4B2W8B1W"
```
Split the row into runs: `BBBB` (4 B), `WW` (2 W), `BBBBBBBB` (8 B), `W` (1 W). The original
is 15 characters; the encoding is 8. Note that the last single `W` costs 2 characters (`1W`),
more than the original 1: run-length encoding only saves space on long runs.
:::
:::

:::exercise [hard] Counting UTF-8 bytes
How many bytes does the text `café ☕` (c, a, f, é, a space, and the hot-drink emoji ☕,
code point U+2615) take in UTF-8? Count by hand using the table in the lesson.

```python starter
answer = None
```
```python tests
assert answer is not None, "Replace None with your answer."
assert answer == len("café ☕".encode("utf-8")), "Not quite. Look up each character's code point range in the UTF-8 table."
print("Correct!")
```

:::hint
c, a, f and the space are ASCII. é is U+00E9 = 233. ☕ is U+2615 = 9,749. Which row of the
table does each fall into?
:::

:::solution
```python
answer = 9
```
1. `c`, `a`, `f`: ASCII, 1 byte each: 3 bytes.
2. `é` = 233, between 128 and 2,047: 2 bytes.
3. space: ASCII, 1 byte.
4. `☕` = 9,749, between 2,048 and 65,535: 3 bytes.
5. Total: 3 + 2 + 1 + 3 = **9 bytes** for 6 characters.

So "6 characters" and "9 bytes" are both correct descriptions of the same text, which is why
programmers must always be clear which one they mean.
:::
:::

:::exercise [hard] Why video must be compressed
A film is 2 hours long, Full HD (1920 × 1080 pixels), 24 frames per second, 3 bytes per pixel.
1. How many **gigabytes** (10⁹ bytes) would it take uncompressed? Put it in `raw_gb`, rounded
   to the nearest whole number.
2. A streaming service sends it at 5 megabits per second. How many gigabytes is that for 2 hours?
   Put it in `stream_gb` (one decimal place).

```python starter
raw_gb = None
stream_gb = None
```
```python tests
assert None not in (raw_gb, stream_gb), "Fill in both values."
raw = 1920 * 1080 * 3 * 24 * 7200 / 1e9
assert abs(raw_gb - raw) < 1, "Raw: bytes per frame × frames per second × seconds in 2 hours, then ÷ 10⁹."
stream = 5e6 / 8 * 7200 / 1e9
assert abs(stream_gb - stream) < 0.06, "Stream: 5 megabits per second ÷ 8 = bytes per second; × 7,200 seconds."
print("Correct! Ratio about", round(raw / stream), "to 1.")
```

:::hint
Two hours is 7,200 seconds. One frame is 1920 × 1080 × 3 bytes.
:::

:::solution
```python
raw_gb = 1075
stream_gb = 4.5
```
1. One frame: 1920 × 1080 × 3 = 6,220,800 bytes (about 6.2 MB).
2. Per second: × 24 = 149,299,200 bytes.
3. For 7,200 s: ≈ 1.075 × 10¹² bytes ≈ **1,075 GB**, more than a whole terabyte.
4. Stream: 5 × 10⁶ ÷ 8 = 625,000 bytes per second; × 7,200 = 4.5 × 10⁹ bytes = **4.5 GB**.

The compressed stream is about 240 times smaller. Video codecs manage this by storing mostly
the *differences* between one frame and the next (in most scenes, little changes in 1/24 of a
second) and by discarding detail the eye won't miss.
:::
:::

:::exercise [medium] Same bytes, different meanings
The three bytes 255, 165, 0 are stored in a file. Give two different things they could mean,
and explain what decides which meaning is right.

:::solution
Some correct meanings:

* **Three numbers**: 255, 165 and 0, for example three test scores or sensor readings.
* **One RGB pixel**: full red, a lot of green, no blue, which is **orange** (`#FFA500`).
* **Three greyscale pixels**: white, light grey, black.
* **Audio**: three tiny samples of a sound.
* (Not ASCII text: ASCII only goes up to 127, so 255 and 165 are not ASCII characters. In
  UTF-8 they are not valid text either.)

What decides the meaning is the **encoding** that the program reading the file assumes, which
is usually set by the file format (for example, a PNG file's header says "this is an image,
this wide, this tall, 3 bytes per pixel"). The bytes themselves carry no meaning.
:::
:::

:::summary
- Bits have no built-in meaning; an **encoding** is the agreement that says what they stand for.
- **ASCII** numbers 128 English characters (A = 65, a = 97). **Unicode** gives every character in every language a **code point**; **UTF-8** stores code points in 1 to 4 bytes, with ASCII taking 1.
- An **image** is a grid of **pixels**; greyscale uses 1 byte per pixel (0 black to 255 white), colour uses 3 (**RGB**). Raw size = width × height × bytes per pixel.
- **Sound** is stored by **sampling** a wave: the **sample rate** (44,100 per second for CDs) and **bit depth** (16 bits) set the quality. Raw size = rate × bytes per sample × channels × seconds.
- **Compression** shrinks data: **lossless** (ZIP, PNG) gives back the exact original by exploiting repetition; **lossy** (JPEG, MP3, video codecs) discards details people barely notice, for much bigger savings.
:::
