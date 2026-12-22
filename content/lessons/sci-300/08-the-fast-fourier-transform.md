---
title: "The fast Fourier transform"
minutes: 100
objectives:
  - "Define the discrete Fourier transform, its inverse and frequency layout, and use `np.fft` correctly"
  - "Derive the radix-2 Cooley–Tukey FFT and explain its $O(n\\log n)$ cost"
  - "Recognise aliasing and spectral leakage, and use windows and the sampling theorem"
  - "Compute convolutions and correlations with the FFT, with correct zero padding"
  - "Differentiate and solve periodic PDEs (Poisson, heat) spectrally, with exponential accuracy"
---

A seismometer records a million samples, and you want the spectrum to see which frequencies an earthquake
excited. Computed straight from the definition, a discrete Fourier transform of a million points needs $10^{12}$
complex multiplications: about an hour. The **fast Fourier transform** does it in $2 \times 10^7$, a few
milliseconds. James Cooley and John Tukey published the algorithm in 1965, and it was later found in an
unpublished 1805 notebook of Gauss, who used it to interpolate the orbits of asteroids. It is arguably the most
important numerical algorithm ever found: it underlies audio and image compression, radio and Wi-Fi, MRI,
X-ray crystallography, large-number multiplication, and, as you will see at the end of this lesson, some of the most
accurate methods for solving differential equations. This lesson builds on the spectra you plotted in sci-200 and
on the periodic trapezoid rule of lesson 4.

## The discrete Fourier transform

Take $n$ equally spaced samples $x_0, \dots, x_{n-1}$. Their **discrete Fourier transform** (DFT) is

$$ X_k = \sum_{j=0}^{n-1} x_j\,e^{-2\pi i\,jk/n}, \qquad k = 0, \dots, n-1, $$

and the **inverse** DFT recovers the samples, $x_j = \tfrac1n\sum_k X_k\,e^{+2\pi i\,jk/n}$. The DFT writes the
signal as a sum of $n$ complex exponentials (sines and cosines) that fit a whole number of times into the record.
Two facts make it precise:

1. It is the trapezoid rule (lesson 4) for the Fourier coefficients of a periodic function, so for smooth periodic
   functions it is spectrally accurate.
2. It is a matrix-vector product, $\mathbf X = F\mathbf x$ with $F_{kj} = \omega^{jk}$ and $\omega = e^{-2\pi i/n}$.
   The columns of $F/\sqrt n$ are orthonormal, so $F^{-1} = \bar F/n$: the transform is perfectly conditioned.

**Frequencies.** With sample spacing $\Delta t$ (total time $T = n\Delta t$), index $k$ corresponds to frequency
$k/T$ for $k < n/2$, and to the *negative* frequency $(k - n)/T$ for $k > n/2$. `np.fft.fftfreq(n, d=dt)` returns
this layout and `np.fft.fftshift` reorders it with zero in the middle. For **real** signals $X_{n-k} = \overline{X_k}$,
so the negative half is redundant; `np.fft.rfft` and `rfftfreq` return only $k = 0, \dots, n/2$.

| Quantity | Value |
|---|---|
| frequency resolution (bin width) | $\Delta f = 1/T = 1/(n\Delta t)$ |
| highest frequency, the **Nyquist frequency** | $f_N = 1/(2\Delta t)$ |
| amplitude of a sine $A\sin(2\pi ft)$ in bin $f$ | $\lvert X_k\rvert = An/2$ (so scale by $2/n$) |
| `np.fft` convention | no factor on the forward transform, $1/n$ on the inverse |

```python run
import numpy as np

n, dt = 8, 0.125                                    # one second of data, 8 samples
t = np.arange(n) * dt
x = 3 + 2 * np.cos(2 * np.pi * 1 * t) + np.sin(2 * np.pi * 3 * t)
X = np.fft.fft(x)
print("frequencies:", np.fft.fftfreq(n, d=dt))
print("X rounded  :", np.round(X, 10))
F = np.exp(-2j * np.pi * np.outer(np.arange(n), np.arange(n)) / n)
print("matrix DFT agrees:", np.allclose(F @ x, X), "  inverse recovers x:", np.allclose(np.fft.ifft(X).real, x))
print("rfft keeps", np.fft.rfft(x).size, "of", n, "values; amplitudes:", np.round(2 * np.abs(np.fft.rfft(x)) / n, 10))
```

The constant 3 appears in $X_0 = 3n = 24$. The cosine of amplitude 2 at 1 Hz splits into $X_1 = X_7 = 8$, at
$\pm 1$ Hz. The sine at 3 Hz gives $\mp 4i$ in bins $\pm 3$. The rfft amplitudes $2|X_k|/n$ read 2 and 1 for the two
tones; the zero-frequency entry reads $2 \times 3 = 6$, because the factor 2 should not be applied to the mean (nor to
the Nyquist bin).

## The fast Fourier transform

Split the sum into even and odd samples. With $m = n/2$ and $\omega_n = e^{-2\pi i/n}$, since $\omega_n^{2} = \omega_m$,

$$ X_k = \underbrace{\sum_{j=0}^{m-1} x_{2j}\,\omega_m^{jk}}_{E_k} \;+\; \omega_n^{k}\underbrace{\sum_{j=0}^{m-1} x_{2j+1}\,\omega_m^{jk}}_{O_k}. $$

$E$ and $O$ are DFTs of length $m$, and they are periodic in $k$ with period $m$. Using $\omega_n^{k+m} = -\omega_n^k$,

$$ X_k = E_k + \omega_n^kO_k, \qquad X_{k+m} = E_k - \omega_n^kO_k, \qquad k = 0, \dots, m-1 . $$

So one DFT of length $n$ costs two of length $n/2$ plus $n/2$ multiplications, the **butterflies**. Applying this
recursively when $n$ is a power of 2 gives $\log_2 n$ levels of $O(n)$ work: the **radix-2 Cooley–Tukey FFT**, with cost
$O(n\log n)$. Library FFTs (`np.fft`, `scipy.fft`) handle any $n$ by also splitting into factors 3, 5, 7, ... and use
special algorithms for large primes, but they are fastest when $n$ has only small prime factors (`scipy.fft.next_fast_len`
finds a good size).

```python run
import time
import numpy as np

def fft_rec(x):
    n = len(x)
    if n == 1:
        return x.astype(complex)
    E, O = fft_rec(x[0::2]), fft_rec(x[1::2])
    tw = np.exp(-2j * np.pi * np.arange(n // 2) / n) * O      # twiddle factors times odd part
    return np.concatenate([E + tw, E - tw])

n = 2048
x = np.random.default_rng(0).standard_normal(n)
np.fft.fft(x)                                     # warm-up call, so its one-off set-up is not timed
t0 = time.perf_counter()
F = np.exp(-2j * np.pi * np.outer(np.arange(n), np.arange(n)) / n)
X_mat = F @ x
t1 = time.perf_counter(); X_rec = fft_rec(x)
t2 = time.perf_counter(); X_np = np.fft.fft(x)
t3 = time.perf_counter()
print(f"DFT matrix, built and applied   {1e3 * (t1 - t0):8.2f} ms, error {np.abs(X_mat - X_np).max():.1e}")
print(f"recursive Python FFT            {1e3 * (t2 - t1):8.2f} ms, error {np.abs(X_rec - X_np).max():.1e}")
print(f"np.fft.fft                      {1e3 * (t3 - t2):8.2f} ms")
print(f"operation counts for n = 1e6: n^2 = {1e12:.0e}, n log2 n = {1e6 * np.log2(1e6):.1e}")
```

Building and applying the $2048 \times 2048$ DFT matrix takes over a hundred milliseconds (and 64 MB of memory); the
ten-line recursive Python FFT is already more than ten times faster, and the compiled library FFT is faster again by a factor of
hundreds. (Exact timings depend on your machine and browser.) The FFT is also *more accurate* than the matrix product: its
rounding error grows like $\varepsilon\log n$, and the error column shows the matrix version losing a few more digits.

## Sampling, aliasing and leakage

**Aliasing.** A sampled signal cannot distinguish frequency $f$ from $f \pm 1/\Delta t$: at the sample times
$\cos(2\pi(f + 1/\Delta t)t_j) = \cos(2\pi ft_j)$. So any content above the Nyquist frequency $f_N = 1/(2\Delta t)$
is **folded** back into $[0, f_N]$ and is indistinguishable from real low-frequency content. The **sampling theorem**
says a signal with no content above $f_N$ is captured completely by its samples; in practice you must filter
(**anti-alias**) before sampling, because no computation can undo aliasing afterwards. The wagon wheels that turn
backwards in films are aliasing in time.

```python run
import numpy as np

fs = 100.0                                          # 100 samples per second: Nyquist frequency 50 Hz
t = np.arange(0, 1, 1 / fs)
for f_true in [10.0, 90.0, 110.0, 60.0]:
    x = np.cos(2 * np.pi * f_true * t)
    k = np.argmax(np.abs(np.fft.rfft(x)))
    print(f"a {f_true:5.1f} Hz cosine appears at {np.fft.rfftfreq(t.size, 1 / fs)[k]:5.1f} Hz")
```

**Leakage.** The DFT treats the record as one period of a periodic signal. If a tone does not fit a whole number of
times into the record, the periodic extension has a jump, and the tone's energy **leaks** into all bins, falling off
only like $1/|f - f_0|$. A strong tone's leakage can bury a weak one. Multiplying the record by a smooth **window** that
goes to zero at both ends, such as the **Hann window** $w_j = \sin^2(\pi j/n)$, removes the jump, at the cost of a
slightly wider peak.

:::example A weak spectral line next to a strong one
**Problem.** A spectroscopy signal, sampled at 1000 Hz for 1 s, contains a strong line at 50.3 Hz (amplitude 1) and a
weak one at 80 Hz (amplitude $10^{-3}$). Can you see the weak line in the spectrum?

**Plan.** Compute the amplitude spectrum $2|X_k|/n$ with and without a Hann window (for a window, divide by
$\sum w_j$ instead of $n$ to keep amplitudes right). Compare the level at 80 Hz with the background around it, and plot
both on a logarithmic scale.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

fs = 1000.0
t = np.arange(0, 1, 1 / fs)
x = np.sin(2 * np.pi * 50.3 * t) + 1e-3 * np.sin(2 * np.pi * 80.0 * t)
f = np.fft.rfftfreq(t.size, 1 / fs)
raw = 2 * np.abs(np.fft.rfft(x)) / t.size
w = np.hanning(t.size)
win = 2 * np.abs(np.fft.rfft(x * w)) / w.sum()

k80 = np.argmin(np.abs(f - 80))
for name, s in [("no window", raw), ("Hann window", win)]:
    background = np.median(s[150:300])
    print(f"{name:11s}: level at 80 Hz {s[k80]:.1e}, background 150-300 Hz {background:.1e}")

fig, ax = plt.subplots(figsize=(7, 3.8))
ax.semilogy(f, raw, label="no window")
ax.semilogy(f, win, label="Hann window")
ax.set_xlim(0, 200)
ax.set_ylim(1e-9, 2)
ax.set_xlabel("frequency (Hz)")
ax.set_ylabel("amplitude")
ax.legend()
fig.tight_layout()
plt.show()
```

**Check.** Without a window, leakage from the 50.3 Hz line is about $8 \times 10^{-3}$ at 80 Hz, eight times the weak
line itself, which is invisible. With the Hann window the leakage near 80 Hz falls to about $10^{-5}$ (and far lower further from
the strong line), and the weak line stands out at its true amplitude $1.0 \times 10^{-3}$. The price is a peak about twice as wide. In the plot, the unwindowed
spectrum is a broad skirt decaying like $1/|f - 50.3|$; the windowed one falls off much faster. (If the strong line had
been exactly 50 Hz, a whole number of cycles in 1 s, there would have been no leakage at all, a lucky case you cannot count on.)
:::

## Convolution and correlation

The **convolution** $(a * b)_j = \sum_\ell a_\ell b_{j-\ell}$ appears whenever an instrument blurs a signal, a filter
smooths data, or a Green's function produces a field from its sources. The **convolution theorem** says the DFT turns
**circular** convolution into multiplication:

$$ \mathcal F(a \circledast b) = \mathcal F(a)\cdot\mathcal F(b). $$

So convolving two length-$n$ signals costs $O(n\log n)$ instead of $O(n^2)$. To get the ordinary **linear**
convolution, which does not wrap around, **zero-pad** both signals to length at least $n_a + n_b - 1$ first;
otherwise the end of the result wraps onto the beginning. **Correlation** (how similar a signal is to a shifted copy of
another, used to find time delays) is the same with one signal conjugated: $\mathcal F^{-1}(\overline{\mathcal F(a)}\,\mathcal F(b))$.
`scipy.signal.fftconvolve` does the padding for you.

```python run
import numpy as np

rng = np.random.default_rng(2)
a = rng.standard_normal(1000)
b = np.exp(-np.arange(50) / 10.0)                   # an instrument's decaying response
direct = np.convolve(a, b)                          # linear convolution, length 1049
m = len(a) + len(b) - 1
via_fft = np.fft.irfft(np.fft.rfft(a, m) * np.fft.rfft(b, m), m)
wrapped = np.fft.irfft(np.fft.rfft(a) * np.fft.rfft(b, len(a)), len(a))   # no padding: circular
print("zero-padded FFT convolution matches np.convolve:", np.allclose(via_fft, direct))
print("without padding, the first samples are wrong by up to", np.abs(wrapped[:49] - direct[:49]).max().round(3))
```

## Spectral differentiation

If $u$ is periodic on $[0, L)$ and $u = \sum_k \hat u_k e^{i\kappa_kx}$ with wavenumbers $\kappa_k = 2\pi k/L$, then
$u' = \sum_k i\kappa_k\hat u_k e^{i\kappa_kx}$. So the derivative is: FFT, multiply by $i\kappa$, inverse FFT. For a
smooth periodic function this **spectral derivative** is exact for every Fourier mode the grid can represent, and the
error falls **geometrically** with $n$, like Chebyshev interpolation in lesson 3, instead of like $h^2$ for central
differences. (For odd derivatives, set the Nyquist mode $k = n/2$ to zero: its derivative is ambiguous on the grid.)

```python run
import numpy as np
import matplotlib.pyplot as plt

L = 2 * np.pi
ns = np.array([8, 12, 16, 24, 32, 48, 64, 96, 128])
spec, fd = [], []
for n in ns:
    x = np.arange(n) * L / n
    u = np.exp(np.sin(x))
    du = np.cos(x) * u
    kappa = 2 * np.pi * np.fft.fftfreq(n, d=L / n)
    if n % 2 == 0:
        kappa[n // 2] = 0                           # Nyquist mode
    spec.append(np.abs(np.fft.ifft(1j * kappa * np.fft.fft(u)).real - du).max())
    h = L / n
    fd.append(np.abs((np.roll(u, -1) - np.roll(u, 1)) / (2 * h) - du).max())
for n, s, d in zip(ns, spec, fd):
    print(f"n = {n:3d}: spectral error {s:.1e}, central-difference error {d:.1e}")

fig, ax = plt.subplots(figsize=(5.5, 4))
ax.semilogy(ns, spec, "o-", label="spectral (FFT)")
ax.semilogy(ns, fd, "s-", label="central difference")
ax.set_xlabel("grid points $n$")
ax.set_ylabel(r"max error in $d/dx\, e^{\sin x}$")
ax.legend()
fig.tight_layout()
plt.show()
```

With 32 points the spectral derivative is exact to rounding. Central differences would need over a hundred million points
to match it, and rounding error (sci-200) would stop them long before that. This is the idea behind **spectral methods** for PDEs: represent the solution by its Fourier (or Chebyshev)
coefficients, where derivatives are trivial. They dominate in turbulence simulations, weather and climate dynamical
cores on the sphere, and quantum dynamics.

## Solving periodic PDEs with the FFT

In Fourier space, linear constant-coefficient differential operators become multiplication, so whole PDEs become
algebra:

| Equation (periodic) | In Fourier space | Solution |
|---|---|---|
| Poisson $\nabla^2\varphi = f$ | $-\lvert\boldsymbol\kappa\rvert^2\hat\varphi = \hat f$ | $\hat\varphi = -\hat f/\lvert\boldsymbol\kappa\rvert^2$ (set $\hat\varphi_0 = 0$) |
| Heat $u_t = Du_{xx}$ | $\hat u_t = -D\kappa^2\hat u$ | $\hat u(t) = e^{-D\kappa^2t}\hat u(0)$, exact in time |
| Free Schrödinger $i\psi_t = -\tfrac12\psi_{xx}$ | $i\hat\psi_t = \tfrac12\kappa^2\hat\psi$ | $\hat\psi(t) = e^{-i\kappa^2t/2}\hat\psi(0)$ |

For the Poisson equation the $\boldsymbol\kappa = 0$ mode is special: a periodic solution exists only if $f$ has zero
mean (total charge zero, or a neutralising background), and $\varphi$ is defined up to a constant. The heat equation, which
was stiff for explicit time stepping in lesson 5, can be advanced over any time interval in one step, with no stability
limit, because each mode is solved exactly.

:::example Gravitational potential in a periodic box
**Problem.** Cosmological simulations compute the gravitational potential of matter in a periodic box by FFT (the
**particle-mesh** method). Solve $\nabla^2\varphi = \rho - \bar\rho$ on the unit square with periodic boundaries, for a
density with a known answer, $\rho = \cos(2\pi x)\cos(4\pi y)$ (so $\varphi = -\rho/(20\pi^2)$), on a $64 \times 64$ grid.
Then use the same solver on a lumpy density and check that the discrete Laplacian of the answer returns the density.

**Plan.** `np.fft.fftfreq` gives the wavenumbers in each direction; build $|\boldsymbol\kappa|^2$ on the 2D grid with
`np.meshgrid`, divide, zero the mean mode, transform back.

**Solution.**

```python run
import numpy as np

def poisson_periodic(rho, L=1.0):
    n = rho.shape[0]
    kappa = 2 * np.pi * np.fft.fftfreq(n, d=L / n)
    KX, KY = np.meshgrid(kappa, kappa, indexing="ij")
    k2 = KX**2 + KY**2
    k2[0, 0] = 1.0                                  # avoid 0/0; the mean mode is set below
    phi_hat = -np.fft.fft2(rho) / k2
    phi_hat[0, 0] = 0.0                             # zero-mean potential
    return np.fft.ifft2(phi_hat).real

n = 64
x = np.arange(n) / n
X, Y = np.meshgrid(x, x, indexing="ij")
rho = np.cos(2 * np.pi * X) * np.cos(4 * np.pi * Y)
phi = poisson_periodic(rho)
print("error against the exact potential:", np.abs(phi + rho / (20 * np.pi**2)).max())

rng = np.random.default_rng(3)
blobs = sum(np.exp(-((X - cx)**2 + (Y - cy)**2) / 0.002) for cx, cy in rng.uniform(0.2, 0.8, (5, 2)))
phi = poisson_periodic(blobs - blobs.mean())
lap = np.fft.ifft2(-(2 * np.pi * np.fft.fftfreq(n, 1 / n))[:, None]**2 * np.fft.fft2(phi)
                   - (2 * np.pi * np.fft.fftfreq(n, 1 / n))[None, :]**2 * np.fft.fft2(phi)).real
print("spectral Laplacian of phi reproduces rho - mean:", np.allclose(lap, blobs - blobs.mean(), atol=1e-10))
print(f"deepest potential well {phi.min():.4f} at grid point {np.unravel_index(phi.argmin(), phi.shape)}")
```

**Check.** For the single Fourier mode the answer is exact to rounding ($10^{-18}$), because the method is exact for
every mode the grid resolves. For the five Gaussian blobs, applying the spectral Laplacian to the computed potential gives back
the density minus its mean, and the deepest well sits where blobs crowd together. The whole solve is two FFTs and a division,
$O(n^2\log n)$ for $n^2$ unknowns, faster than any sparse direct solver from lesson 6, but only for periodic boxes (or,
with sine and cosine transforms, simple walls).
:::

:::warning Common mistakes
1. **Wrong frequency axis.** The second half of `np.fft.fft` is negative frequencies. Use `fftfreq`/`rfftfreq` with the
   correct sample spacing `d`, and `fftshift` only for display.
2. **Forgetting normalisation.** `np.fft.fft` has no $1/n$; amplitudes of real sines are $2|X_k|/n$ (but not for the mean or
   Nyquist bins), and for windowed data divide by $\sum w$.
3. **Linear convolution without zero padding.** The FFT convolves circularly; pad to $n_a + n_b - 1$.
4. **Ignoring aliasing.** Content above the Nyquist frequency folds down and cannot be removed afterwards. Sample faster or
   filter first.
5. **Reading leakage as signal.** A broad skirt around a strong peak is leakage. Window the data (Hann) before looking for weak
   lines.
6. **Spectral methods on non-periodic data.** The jump at the ends ruins the geometric convergence (Gibbs oscillations). Use
   Chebyshev methods or finite differences for non-periodic problems.
:::

:::quiz Quick check
- q: "A signal is sampled at 200 Hz for 5 s. What are the frequency resolution and the Nyquist frequency?"
  options: ["0.2 Hz and 100 Hz", "5 Hz and 200 Hz", "0.2 Hz and 200 Hz", "1 Hz and 100 Hz"]
  answer: A
  solution: |
    1. Resolution is $1/T = 1/5 = 0.2$ Hz.
    2. Nyquist is half the sampling rate, $200/2 = 100$ Hz.
    3. So **A**. B inverts the resolution and confuses Nyquist with the sampling rate; C and D each get one of the two wrong.
- q: "Sampled at 100 Hz, at what frequency does a 130 Hz tone appear in the spectrum?"
  options: ["30 Hz", "70 Hz", "130 Hz", "50 Hz"]
  answer: A
  solution: |
    1. Sampling cannot distinguish $f$ from $f - 100$ Hz, so 130 Hz looks like 30 Hz.
    2. 30 Hz is already below the Nyquist frequency of 50 Hz, so no further folding: **30 Hz**.
    3. 70 Hz would be the alias of 170 Hz or of a 70 Hz tone; 130 Hz cannot appear above Nyquist.
- q: "Which statements are true? Select all that apply."
  type: multi
  options:
    - "A radix-2 FFT of length $n$ needs about $n\\log_2 n$ operations, up to a constant."
    - "Multiplying two FFTs and inverting gives the linear convolution without any padding."
    - "For a smooth periodic function the spectral derivative converges faster than any power of $1/n$."
    - "In Fourier space the periodic heat equation can be advanced exactly over any time step."
  answer: [A, C, D]
  solution: |
    1. A: $\log_2 n$ levels, each with $O(n)$ butterflies.
    2. B is false: the product gives *circular* convolution; zero padding to $n_a + n_b - 1$ is needed for linear convolution.
    3. C: the error is set by the Fourier coefficients beyond the grid, which decay geometrically for analytic periodic functions.
    4. D: each mode evolves as $e^{-D\kappa^2t}$, so there is no stability limit or time-stepping error.
:::

## Exercises

:::exercise [easy] The DFT as a matrix
Write `dft(x)` that computes the DFT of a 1D array by building the matrix $F_{kj} = e^{-2\pi i jk/n}$ and multiplying.

```python starter
import numpy as np

def dft(x):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
for n in [1, 2, 7, 16, 33]:
    x = rng.standard_normal(n) + 1j * rng.standard_normal(n)
    assert np.allclose(dft(x), np.fft.fft(x)), f"mismatch for n = {n}"
assert np.allclose(dft(np.ones(4)), [4, 0, 0, 0])
```

:::solution
```python
import numpy as np

def dft(x):
    x = np.asarray(x)
    n = len(x)
    jk = np.outer(np.arange(n), np.arange(n))
    return np.exp(-2j * np.pi * jk / n) @ x
```
Row $k$ of $F$ samples the complex exponential of frequency $k$; the product correlates the signal with each one. A constant
signal correlates only with frequency 0, giving $X_0 = n$. Building $F$ costs $O(n^2)$ memory and time, which is exactly what the
FFT avoids.
:::
:::

:::exercise [easy] The dominant frequency
Write `dominant_frequency(x, dt)` returning the frequency (in Hz, as a float) of the largest peak of the amplitude spectrum
of the real signal `x` sampled every `dt` seconds, ignoring the zero-frequency bin.

```python starter
import numpy as np

def dominant_frequency(x, dt):
    # your code here
    pass
```

```python tests
import numpy as np
t = np.arange(0, 2, 0.001)
x = 5 + np.sin(2 * np.pi * 37 * t) + 0.5 * np.sin(2 * np.pi * 120 * t)
assert np.isclose(dominant_frequency(x, 0.001), 37.0), "the mean (5) must be ignored"
rng = np.random.default_rng(1)
y = np.cos(2 * np.pi * 12.5 * t) + 0.3 * rng.standard_normal(t.size)
assert abs(dominant_frequency(y, 0.001) - 12.5) <= 0.5
```

:::solution
```python
import numpy as np

def dominant_frequency(x, dt):
    X = np.abs(np.fft.rfft(x))
    f = np.fft.rfftfreq(len(x), d=dt)
    k = 1 + np.argmax(X[1:])
    return float(f[k])
```
`rfft` returns only the non-negative frequencies of a real signal, and `rfftfreq` labels them. Skipping index 0 ignores the mean,
which would otherwise dominate (here $5n$). The answer can only be a bin centre, so its accuracy is limited to the resolution
$1/T = 0.5$ Hz; interpolating between bins, or a longer record, refines it.
:::
:::

:::exercise [medium] A recursive FFT
Write `fft_radix2(x)` that computes the DFT of an array whose length is a power of 2 by the even/odd recursion. Raise
`ValueError` for other lengths.

```python starter
import numpy as np

def fft_radix2(x):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
for n in [1, 2, 4, 64, 1024]:
    x = rng.standard_normal(n)
    assert np.allclose(fft_radix2(x), np.fft.fft(x)), f"mismatch for n = {n}"
try:
    fft_radix2(np.ones(12))
    assert False, "length 12 should raise ValueError"
except ValueError:
    pass
```

:::hint
Base case: length 1 returns the array itself (as complex). Otherwise recurse on `x[0::2]` and `x[1::2]`, multiply the odd part
by the twiddle factors $e^{-2\pi ik/n}$, $k = 0, \dots, n/2 - 1$, and concatenate `E + tw` and `E - tw`. A power of 2 satisfies
`n & (n - 1) == 0`.
:::

:::solution
```python
import numpy as np

def fft_radix2(x):
    x = np.asarray(x, dtype=complex)
    n = len(x)
    if n == 0 or n & (n - 1):
        raise ValueError("length must be a power of 2")
    if n == 1:
        return x.copy()
    E = fft_radix2(x[0::2])
    O = fft_radix2(x[1::2])
    tw = np.exp(-2j * np.pi * np.arange(n // 2) / n) * O
    return np.concatenate([E + tw, E - tw])
```
Each level of the recursion does $O(n)$ work in total (the butterflies) and there are $\log_2 n$ levels, so the cost is
$O(n\log n)$. The two halves of the output share $E_k$ and $O_k$ because length-$n/2$ DFTs are periodic with period $n/2$,
and $\omega_n^{k + n/2} = -\omega_n^k$ supplies the minus sign.
:::
:::

:::exercise [medium] Fast linear convolution
Write `fft_convolve(a, b)` returning the linear convolution of two real 1D arrays (the same result as `np.convolve(a, b)`),
computed with real FFTs of a padded length.

```python starter
import numpy as np

def fft_convolve(a, b):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
for na, nb in [(1, 1), (5, 3), (100, 37), (1000, 1000)]:
    a, b = rng.standard_normal(na), rng.standard_normal(nb)
    got = fft_convolve(a, b)
    assert got.shape == (na + nb - 1,), f"wrong length {got.shape}"
    assert np.allclose(got, np.convolve(a, b)), f"mismatch for sizes {na}, {nb}"
assert np.allclose(fft_convolve([1, 2, 3], [0, 1, 0.5]), [0, 1, 2.5, 4, 1.5])
```

:::hint
`np.fft.rfft(a, m)` zero-pads `a` to length `m`. Use `m = len(a) + len(b) - 1` and pass the same `m` to `irfft`.
:::

:::solution
```python
import numpy as np

def fft_convolve(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    m = len(a) + len(b) - 1
    return np.fft.irfft(np.fft.rfft(a, m) * np.fft.rfft(b, m), m)
```
The FFT multiplies to give a *circular* convolution of length $m$. Padding both signals with zeros to $m = n_a + n_b - 1$ leaves
room for the whole linear result, so nothing wraps around. Passing `m` to `irfft` is essential: without it, `irfft` assumes an
even length and an odd `m` would come back one sample short. For production code, `scipy.signal.fftconvolve` also picks a fast
FFT length.
:::
:::

:::exercise [hard] A spectral derivative
Write `spectral_derivative(u, L, order=1)` returning the `order`-th derivative of the periodic function sampled as `u` on
`len(u)` equally spaced points in $[0, L)$. For odd orders, zero the Nyquist mode when `len(u)` is even.

```python starter
import numpy as np

def spectral_derivative(u, L, order=1):
    # your code here
    pass
```

```python tests
import numpy as np
n, L = 64, 2 * np.pi
x = np.arange(n) * L / n
u = np.exp(np.sin(x))
assert np.abs(spectral_derivative(u, L) - np.cos(x) * u).max() < 1e-12
d2 = (np.cos(x)**2 - np.sin(x)) * u
assert np.abs(spectral_derivative(u, L, order=2) - d2).max() < 1e-11
L2 = 10.0
x2 = np.arange(50) * L2 / 50
assert np.allclose(spectral_derivative(np.sin(2 * np.pi * 3 * x2 / L2), L2), 2 * np.pi * 3 / L2 * np.cos(2 * np.pi * 3 * x2 / L2))
assert np.allclose(spectral_derivative(np.cos(32 * x), L), 0), "the Nyquist mode's first derivative is set to 0"
```

:::hint
Wavenumbers: `kappa = 2 * np.pi * np.fft.fftfreq(n, d=L / n)`. Multiply the FFT by `(1j * kappa) ** order`, then take the
real part of the inverse FFT (the input is real).
:::

:::solution
```python
import numpy as np

def spectral_derivative(u, L, order=1):
    u = np.asarray(u, dtype=float)
    n = u.size
    kappa = 2 * np.pi * np.fft.fftfreq(n, d=L / n)
    factor = (1j * kappa) ** order
    if order % 2 == 1 and n % 2 == 0:
        factor[n // 2] = 0
    return np.fft.ifft(factor * np.fft.fft(u)).real
```
Differentiation multiplies the mode $e^{i\kappa x}$ by $i\kappa$. On an even grid the Nyquist mode $\cos(n\pi x/L)$ is
sampled as $\pm 1$ alternately, and its sine partner is invisible (zero at every grid point), so the first derivative of that
mode cannot be represented; setting it to zero keeps the result real and symmetric. Even derivatives ($-\kappa^2$) have no such
ambiguity. With 64 points the derivatives of $e^{\sin x}$ are exact to rounding.
:::
:::

:::exercise [hard] The heat equation in one step
Write `heat_periodic(u0, L, D, t)` that returns the solution at time `t` of $u_t = Du_{xx}$ on a periodic domain of length `L`,
starting from samples `u0` on `len(u0)` equally spaced points, by advancing every Fourier mode exactly.

```python starter
import numpy as np

def heat_periodic(u0, L, D, t):
    # your code here
    pass
```

```python tests
import numpy as np
L, D, n = 1.0, 0.1, 128
x = np.arange(n) * L / n
u0 = 1 + np.sin(2 * np.pi * x) + 0.5 * np.cos(6 * np.pi * x)
exact = 1 + np.exp(-D * (2 * np.pi)**2 * 0.3) * np.sin(2 * np.pi * x) + 0.5 * np.exp(-D * (6 * np.pi)**2 * 0.3) * np.cos(6 * np.pi * x)
assert np.allclose(heat_periodic(u0, L, D, 0.3), exact, atol=1e-13)
spike = np.zeros(n); spike[0] = n
u = heat_periodic(spike, L, D, 0.01)
assert np.isclose(u.mean(), 1.0), "total heat is conserved"
assert np.all(u > -1e-12), "diffusion keeps a positive profile positive"
assert np.allclose(heat_periodic(u0, L, D, 0.0), u0)
```

:::hint
$\hat u_k(t) = e^{-D\kappa_k^2t}\hat u_k(0)$ with `kappa = 2 * np.pi * np.fft.fftfreq(n, d=L / n)`. Use `rfft`/`irfft` (with `n`) for
real data.
:::

:::solution
```python
import numpy as np

def heat_periodic(u0, L, D, t):
    u0 = np.asarray(u0, dtype=float)
    n = u0.size
    kappa = 2 * np.pi * np.fft.rfftfreq(n, d=L / n)
    return np.fft.irfft(np.exp(-D * kappa**2 * t) * np.fft.rfft(u0), n)
```
Each Fourier mode of the heat equation decays independently at rate $D\kappa^2$, so multiplying by $e^{-D\kappa^2t}$ is the exact
solution of the semi-discrete problem for any $t$: no time steps, no stability limit, no time-stepping error. The $\kappa = 0$
mode, the mean, is untouched, which is conservation of heat. High-wavenumber modes, the ones that made explicit Euler unstable in
lesson 5, are simply damped to nothing.
:::
:::

:::summary
- The **DFT** $X_k = \sum_j x_je^{-2\pi ijk/n}$ is a perfectly conditioned change of basis to sines and cosines; bin $k$ is frequency $k/T$ (negative above $n/2$), the resolution is $1/T$, and `np.fft` puts the $1/n$ on the inverse.
- The **FFT** splits a length-$n$ DFT into two of length $n/2$ plus $n/2$ butterflies, giving $O(n\log n)$ instead of $O(n^2)$, and is more accurate as well as faster.
- Frequencies above the **Nyquist frequency** $1/(2\Delta t)$ **alias** onto lower ones; tones that do not fit the record **leak**, and a **Hann window** suppresses the leakage.
- The **convolution theorem** turns convolution into multiplication; zero-pad to $n_a + n_b - 1$ for linear rather than circular convolution.
- **Spectral differentiation** (multiply by $i\kappa$) converges geometrically for smooth periodic functions, far faster than finite differences.
- In Fourier space periodic linear PDEs become algebra: Poisson is a division, and the heat and free Schrödinger equations are advanced exactly over any time.
:::
