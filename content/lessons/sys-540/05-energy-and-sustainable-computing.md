---
title: "Energy and sustainable computing"
minutes: 150
objectives:
  - "Explain energy proportionality, PUE and power oversubscription, and compute their effect on a data centre"
  - "Choose an energy-optimal frequency or power limit from a simple power model, and explain race-to-idle"
  - "Account for operational and embodied carbon, and reproduce the savings of carbon-aware temporal shifting"
  - "Critique energy and carbon claims: average versus marginal intensity, forecasts, and rebound effects"
  - "Identify open problems in sustainable computing, labelled by how settled they are"
---

A single large data centre can draw as much power as a small city, and the electricity it uses is only
part of its footprint: building the chips, servers and buildings releases carbon too, before the first
instruction runs. Demand is rising fast, driven by machine learning. Yet the same computation can cost
very different amounts of energy and carbon depending on how busy the machines are, how fast their
processors are clocked, and even what time of day the job runs, because the electricity grid is cleaner
when the sun shines or the wind blows. This lesson reads the papers that turned energy and carbon into
first-class systems metrics, from energy-proportional servers and power oversubscription to carbon-aware
scheduling and accelerator power limits, reproduces their key results in miniature, and separates what is
established from what is still a hope.

## Energy proportionality and the cost of idling

Luiz André Barroso and Urs Hölzle's *The Case for Energy-Proportional Computing* (IEEE Computer, 2007)
made an observation that reshaped server design. Servers in large services spend most of their time at
between 10% and 50% utilisation, because operators keep headroom for peaks and failures. But servers of
the time drew about half their peak power when *idle*. So they were least efficient exactly where they spent
most of their time. The authors called for **energy-proportional** machines, whose power is proportional to
their load, ideally drawing nothing when idle.

Model a server's power as linear in its utilisation $u$:

$$
P(u) = P_{\text{idle}} + (P_{\text{peak}} - P_{\text{idle}})\,u .
$$

Its **energy efficiency** (work per joule) relative to its efficiency at full load is
$\dfrac{u / P(u)}{1 / P_{\text{peak}}}$.

```python run
def power(u, idle_fraction, peak=1.0):
    return idle_fraction * peak + (1 - idle_fraction) * peak * u

def relative_efficiency(u, idle_fraction):
    return (u / power(u, idle_fraction)) / (1 / power(1.0, idle_fraction))

print(f"{'util':>5}" + "".join(f"  idle={f:.0%}" for f in [0.5, 0.3, 0.1]))
for u in [0.1, 0.2, 0.3, 0.5, 0.7, 1.0]:
    print(f"{u:5.0%}" + "".join(f"  {relative_efficiency(u, f):8.0%}" for f in [0.5, 0.3, 0.1]))
```

At 30% utilisation, a server that idles at half its peak power is less than half as efficient as at full
load. Server hardware has become much more proportional since 2007, thanks to deeper processor sleep states
and better power management, but memory, storage, networking and power supplies still burn power at idle,
so proportionality is incomplete, and accelerators add a new, large idle floor (**Established**: the
argument and the trend; the exact idle fraction varies by machine).

The building adds its own overhead. **Power usage effectiveness** (**PUE**) is total facility power
divided by the power delivered to IT equipment: cooling, power conversion and lighting push it above 1.
Efficient large data centres report values close to 1.1, while older or smaller facilities are often far
higher (**Established** as a metric). PUE has a known blind spot: it rewards a facility for efficient
cooling but says nothing about whether the servers do useful work, so an idle data centre can have an
excellent PUE.

## Power provisioning: building for the peak that never comes

Power infrastructure (substations, transformers, distribution units, backup power) is expensive and is
sized for a **power budget**. If every server could draw its nameplate peak at once, the budget would have
to cover the sum of the peaks. Xiaobo Fan, Wolf-Dietrich Weber and Luiz André Barroso's *Power Provisioning
for a Warehouse-sized Computer* (ISCA 2007) measured thousands of servers and found that the aggregate
power of a large group never came close to the sum of individual peaks: individual machines peak at
different times. Deploying more servers than the nameplate budget allows, **power oversubscription**, is
therefore safe most of the time, and power capping (throttling servers if the aggregate approaches the
limit) handles the rest (**Established**: oversubscription with capping is standard practice in large
fleets).

The miniature models 2,000 servers for a week, each with a fleet-wide daily cycle, its own daily cycle and
noise, and measures the observed peak power of groups of different sizes.

```python run
import numpy as np

rng = np.random.default_rng(0)
DAY = 24 * 12                                     # samples every 5 minutes
T, N = 7 * DAY, 2000
t = np.arange(T)
shared = 0.45 + 0.2 * np.sin(2 * np.pi * t / DAY)                 # fleet-wide daily cycle
scale = rng.uniform(0.4, 1.3, N)[:, None]                         # busier and quieter services
phase = rng.uniform(0, 2 * np.pi, N)[:, None]
own = 0.15 * np.sin(2 * np.pi * t / DAY + phase)                  # each service's own cycle
util = np.clip(shared * scale + own + rng.normal(0, 0.12, (N, T)), 0, 1)
power = 0.5 + 0.5 * util                                          # idle at 50% of peak

print(f"mean utilisation {util.mean():.0%}, mean power {power.mean():.0%} of nameplate")
for k in [1, 40, 400, 2000]:
    groups = [power[g:g + k] for g in range(0, N, k)]
    peak = np.mean([grp.sum(axis=0).max() / len(grp) for grp in groups])
    print(f"group of {k:4d} servers: observed peak {peak:5.1%} of nameplate "
          f"-> {1 / peak:4.2f}x as many servers fit the same budget")
```

A single server reaches close to its nameplate power, but a rack of 40 peaks at about 80%, so a quarter
more servers fit the same power budget. Beyond the rack the gain flattens, because the shared daily cycle
makes every server busy at the same time of day: correlated load limits multiplexing, the same lesson as
memory pooling in lesson 2. Fan and colleagues reported gains of the same kind, larger at larger groupings
in their measured fleet. The idle power floor (50% here) also compresses the range of power, which is one
reason why better proportionality makes oversubscription *harder*: a fully proportional fleet swings
further between quiet and busy.

## Frequency, power limits and race-to-idle

Processors and accelerators trade speed for power with **dynamic voltage and frequency scaling** (**DVFS**).
Dynamic power grows roughly as $C V^2 f$, and since voltage must rise with frequency, it grows roughly as
$f^3$. A task of $W$ cycles at frequency $f$ takes $W/f$ seconds. With a **static** power $P_s$ (leakage
and the rest of the system, paid for as long as the task runs), the energy is

$$
E(f) = \left(P_s + k f^3\right)\frac{W}{f} = \frac{P_s W}{f} + k W f^2 ,
$$

which is minimised at $f^* = \left(P_s / 2k\right)^{1/3}$. Running slower than $f^*$ wastes static energy
over a longer time; running faster wastes dynamic energy. When static power is large, $f^*$ is high, and the
best strategy is **race-to-idle**: finish fast and sleep. Etienne Le Sueur and Gernot Heiser's *Dynamic
Voltage and Frequency Scaling: The Laws of Diminishing Returns* (HotPower 2010) measured exactly this on
successive processor generations: as static power grew in importance and voltage ranges narrowed, the
energy savings from slowing down shrank (**Established**).

Accelerators revived the question. Jie You, Jae-Won Chung and Mosharaf Chowdhury's *Zeus: Understanding and
Optimizing GPU Energy Consumption of DNN Training* (NSDI 2023) observed that a GPU's **power limit** can
often be lowered substantially at a small cost in training speed, because the last increments of power buy
little throughput. Zeus profiles each power limit online and chooses the one minimising a cost that blends
energy and time, $\eta E + (1-\eta) P_{\max} T$, where $\eta$ expresses how much the user values energy
over speed (**Emerging**: consistent gains reported on several models and GPUs; the size of the gain
depends on the workload).

:::example Choosing a power limit
**Problem.** A training job's throughput and average power at five GPU power limits were profiled (below).
The epoch needs 10,000 iterations. Which power limit minimises energy? Which minimises the Zeus cost with
$\eta = 0.5$ and $P_{\max} = 300$ W? What does the energy-optimal choice cost in time?

**Plan.** For each limit, time $T = 10000 / \text{throughput}$, energy $E = P \times T$, cost
$\eta E + (1-\eta) P_{\max} T$.

**Solution.**

```python run
profile = [  # (power limit W, iterations/s, average power W)
    (300, 10.0, 290), (250, 9.6, 245), (200, 8.8, 198), (150, 6.4, 150), (100, 4.2, 100)]
iters, eta, pmax = 10000, 0.5, 300
print(f"{'limit':>5} {'time s':>7} {'energy kJ':>10} {'Zeus cost':>10}")
rows = []
for limit, tput, p in profile:
    T = iters / tput
    E = p * T
    cost = eta * E + (1 - eta) * pmax * T
    rows.append((limit, T, E, cost))
    print(f"{limit:5d} {T:7.0f} {E / 1000:10.1f} {cost / 1000:10.1f}")
best_e = min(rows, key=lambda r: r[2])
best_c = min(rows, key=lambda r: r[3])
fastest = rows[0]
print(f"min energy at {best_e[0]} W: {1 - best_e[2] / fastest[2]:.0%} less energy, {best_e[1] / fastest[1] - 1:.0%} more time")
print(f"min Zeus cost (eta={eta}) at {best_c[0]} W")
```

1. Energy is lowest at 200 W: about 22% less than at 300 W, because power falls by a third while throughput
   falls by only 12%.
2. With $\eta = 0.5$ the blended cost also favours 200 W; at 100 W the job is so slow that even its energy
   rises.
3. The energy-optimal limit costs about 14% more time.

**Check.** The curve has an interior minimum for the same reason as the DVFS formula: below some point,
slowing down stretches fixed overheads (here the rest of the server, implicit in the measured power) over
more time. In a real cluster, a slower job also holds its GPUs longer, which other users pay for; a full
analysis counts that too.
:::

## Carbon: operational, embodied, and when to compute

Energy is not the same as carbon. **Operational carbon** is the electricity used multiplied by the grid's
**carbon intensity** (grams of CO2-equivalent per kWh), which varies by region and by hour. **Embodied
carbon** is released in manufacturing and building, amortised over the hardware's lifetime. Udit Gupta and
colleagues' *Chasing Carbon: The Elusive Environmental Footprint of Computing* (HPCA 2021) argued from
industry sustainability reports and life-cycle analyses that for many devices, and increasingly for data
centres powered by low-carbon electricity, embodied carbon is the larger part (**Emerging**: the direction is
widely accepted; the numbers rest on life-cycle estimates with large uncertainty). This changes design
choices: buying newer, more efficient hardware can *increase* total carbon if the old hardware still had
useful life, which is the argument of Jennifer Switzer, Gabriel Marcano, Ryan Kastner and Pat Pannuto's
*Junkyard Computing: Repurposing Discarded Smartphones to Minimize Carbon* (ASPLOS 2023).

For machine learning, Emma Strubell, Ananya Ganesh and Andrew McCallum's *Energy and Policy Considerations
for Deep Learning in NLP* (ACL 2019) started a public debate by estimating the footprint of training large
models; David Patterson and colleagues' *Carbon Emissions and Large Neural Network Training* (arXiv 2021)
showed that the choice of data centre, hardware and model architecture changes the footprint of the same
training by large factors; and Jesse Dodge and colleagues' *Measuring the Carbon Intensity of AI in Cloud
Instances* (FAccT 2022) measured how much the region and the time of day change the emissions of cloud
training jobs.

That last point is the basis of **carbon-aware scheduling**: many jobs (batch analytics, model training,
backups) have **slack** and can be delayed or moved to when or where electricity is cleaner. Philipp
Wiesner and colleagues' *Let's Wait Awhile: How Temporal Workload Shifting Can Reduce Carbon Emissions in
the Cloud* (Middleware 2021) quantified temporal shifting on real grid data; Ana Radovanović and colleagues'
*Carbon-Aware Computing for Datacenters* (IEEE Transactions on Power Systems, 2023) described a production
system that shifts flexible load using day-ahead forecasts; and Abel Souza and colleagues' *Ecovisor: A
Virtual Energy System for Carbon-Efficient Applications* (ASPLOS 2023) exposes power and carbon information
to applications so that each can adapt in its own way. Bilge Acun and colleagues' *Carbon Explorer: A
Holistic Framework for Designing Carbon Aware Datacenters* (ASPLOS 2023) weighs these operational choices
against the embodied carbon of extra servers and batteries needed to exploit them.

The miniature reproduces the core result of temporal shifting: a four-hour job may start any time within a
slack window, and a scheduler picks the start minimising total carbon, first with perfect knowledge and then
with a noisy forecast.

```python run
import numpy as np

rng = np.random.default_rng(1)
H = 24 * 14                                        # two weeks, hourly
h = np.arange(H)
solar = np.clip(np.sin(2 * np.pi * (h % 24 - 6) / 24), 0, None)
intensity = 450 - 250 * solar + 40 * np.sin(2 * np.pi * h / (24 * 7)) + rng.normal(0, 25, H)

def best_start(signal, arrive, duration, slack):
    return min(range(arrive, arrive + slack + 1), key=lambda s: signal[s:s + duration].sum())

DURATION = 4
print(f"grid intensity: min {intensity.min():.0f}, mean {intensity.mean():.0f}, max {intensity.max():.0f} g/kWh\n")
print(f"{'slack h':>7} {'saving, perfect':>16} {'saving, forecast':>17}")
for slack in [0, 2, 6, 12, 24]:
    perfect, forecast = [], []
    for arrive in range(0, H - 48, 3):
        base = intensity[arrive:arrive + DURATION].sum()
        s = best_start(intensity, arrive, DURATION, slack)
        perfect.append(1 - intensity[s:s + DURATION].sum() / base)
        noisy = intensity + rng.normal(0, 60, H)            # forecast error
        s = best_start(noisy, arrive, DURATION, slack)
        forecast.append(1 - intensity[s:s + DURATION].sum() / base)
    print(f"{slack:7d} {np.mean(perfect):16.1%} {np.mean(forecast):17.1%}")
```

With a daily solar dip, savings grow with slack until the window spans a whole day; beyond that the
cleanest hours of the day are already within reach, and extra slack helps only through slower weekly
variation. Forecast errors eat part of the gain, here one to two percentage points; poorer forecasts, or a
grid with flatter intensity where the true differences between hours are small, lose more. Wiesner and colleagues found savings of the same kind,
largest in grids with strong daily patterns and smaller where intensity is flat (**Emerging**). The deeper
questions are what the measured "saving" really means, which the warning box addresses.

:::example Should you replace the servers?
**Problem.** A cluster of old servers draws 400 W each on average. New servers do the same work at 250 W.
Each new server carries 1,500 kg CO2e of embodied carbon. The grid averages 300 g/kWh, and the data centre's
PUE is 1.2. How long must a new server run before the operational savings repay its embodied carbon? What if
the data centre buys electricity with a carbon intensity of 50 g/kWh?

**Plan.** Annual operational saving = power saved × PUE × hours × intensity. Payback = embodied carbon ÷
annual saving.

**Solution.**

1. Power saved: 150 W; with PUE, 180 W at the meter; per year $0.18 \times 8760 = 1577$ kWh.
2. At 300 g/kWh: 473 kg CO2e saved per year, so payback is $1500 / 473 \approx 3.2$ years.
3. At 50 g/kWh: 79 kg per year, so payback is about 19 years, longer than the server's life.

```python run
def payback_years(old_w, new_w, embodied_kg, intensity_g_per_kwh, pue=1.2):
    kwh_per_year = (old_w - new_w) / 1000 * pue * 8760
    saved_kg = kwh_per_year * intensity_g_per_kwh / 1000
    return embodied_kg / saved_kg

for g in [600, 300, 100, 50]:
    print(f"grid {g:3d} g/kWh: payback {payback_years(400, 250, 1500, g):5.1f} years")
```

**Check.** On a carbon-intensive grid the replacement pays back within a typical server lifetime; on a clean
grid it never does, and keeping the old servers is the lower-carbon choice. This is the Chasing Carbon
argument in one line: as electricity gets cleaner, embodied carbon dominates, and hardware lifetime becomes
a sustainability lever. (The embodied figure here is illustrative; published estimates vary widely.)
:::

:::warning Common mistakes
1. **Using average instead of marginal carbon intensity.** Shifting load changes which power plants run;
   the relevant number is the **marginal** intensity of the extra load, which can differ greatly from the
   average. Say which one an evaluation uses.
2. **Counting only operational carbon.** Ignoring embodied carbon favours designs that buy more hardware
   (extra servers to absorb shifted load, batteries, frequent upgrades).
3. **Optimising PUE instead of useful work.** A facility of idle servers can have an excellent PUE; report
   energy per unit of useful work.
4. **Assuming slower is always greener.** Below the energy-optimal frequency or power limit, static power
   makes slow runs cost *more* energy.
5. **Reporting savings with perfect foresight.** Carbon-aware schedulers use forecasts; evaluate with
   realistic forecast errors.
6. **Ignoring rebound.** Cheaper or greener computing can increase total demand (the Jevons paradox), so a
   per-job saving need not reduce total emissions.
:::

## Open problems

| Open problem | Status | Lead |
|---|---|---|
| Carbon-aware scheduling with marginal intensity and forecast error | **Emerging** | Extend the miniature with a separate marginal-intensity signal and compare decisions made on average versus marginal signals; public hourly grid data from national grid operators gives realistic series |
| Energy-efficient large-model training and serving | **Emerging** | Zeus picks one power limit per job; in a pipeline-parallel job, stages off the critical path can run at lower power without slowing the step; model a pipeline with unequal stage times and assign per-stage power limits |
| Embodied-carbon accounting for data-centre design | **Emerging** | Read Chasing Carbon and Carbon Explorer; build a model that chooses server count, battery size and scheduling slack to minimise total (operational plus embodied) carbon for a given workload |
| Measuring energy honestly | **Emerging** | Software power estimates (from performance counters or device power readings) differ from wall-socket measurements; compare two estimation methods on the same workload and report their disagreement |
| Hardware lifetime extension | **Speculative** | Junkyard Computing reused phones; what workloads tolerate old, slower, less reliable servers? Simulate a cluster with a mix of old and new machines and a scheduler that places latency-tolerant work on the old ones |
| Rebound effects of efficient AI | **Speculative** | Whether efficiency gains reduce total energy use or increase demand is an empirical question; find public data on model inference demand and costs over time and look for elasticity, carefully separating correlation from cause |

:::quiz Quick check
- q: "A server idles at 50% of its peak power and power is linear in load. At 25% utilisation, what is its energy efficiency relative to full load?"
  options: ["25%", "40%", "50%", "62.5%"]
  answer: B
  solution: |
    1. Power at 25%: $0.5 + 0.5 \times 0.25 = 0.625$ of peak.
    2. Work per unit power: $0.25 / 0.625 = 0.4$; at full load it is $1/1 = 1$.
    3. Relative efficiency **40%**, B. A confuses utilisation with efficiency (a perfectly proportional server would be 100% efficient at every load); C is the idle fraction and D the power level, neither of which is an efficiency.
- q: "Why can a data centre deploy more servers than its power budget would allow at nameplate power?"
  options: ["Because servers never use their nameplate power", "Because the aggregate power of many servers peaks well below the sum of their individual peaks, and capping handles rare excursions", "Because PUE is below 1", "Because idle servers draw no power"]
  answer: B
  solution: |
    1. Servers peak at different times, so a group's peak is lower than the sum of peaks: **B**.
    2. A is too strong: single servers do approach nameplate power. C is impossible (PUE is at least 1). D contradicts the lack of energy proportionality.
- q: "Static power is large compared with dynamic power. Which strategy minimises the energy of a fixed task?"
  options: ["Run at the lowest frequency", "Race to idle: run fast and then sleep", "Run at a random frequency", "Frequency makes no difference to energy"]
  answer: B
  solution: |
    1. Static power is paid for the whole run time, so a slow run accumulates more static energy.
    2. With $f^* = (P_s/2k)^{1/3}$, a large $P_s$ pushes the optimum to high frequency: finish fast and sleep, **B**.
    3. A is right only when static power is negligible.
- q: "Which choices can raise total carbon even though they lower operational carbon? Select all that apply."
  type: multi
  options: ["Replacing working servers early with more efficient ones on a very clean grid", "Buying extra servers so that load can be shifted to clean hours", "Lowering a GPU's power limit to its energy-optimal point", "Adding large batteries to run on stored solar power at night"]
  answer: [A, B, D]
  solution: |
    1. A, B and D each add manufactured hardware, whose embodied carbon may exceed the operational saving, especially where the grid is already clean.
    2. C changes only how existing hardware runs, adding no embodied carbon (though it makes jobs slower).
:::

## Exercises

:::exercise [easy] Power, efficiency and PUE
Write `server_power(u, idle_w, peak_w)`, `relative_efficiency(u, idle_w, peak_w)` (work per watt at
utilisation `u`, divided by work per watt at full load; return 0 for `u == 0`) and
`facility_power(it_w, pue)`.

```python starter
def server_power(u, idle_w, peak_w):
    pass

def relative_efficiency(u, idle_w, peak_w):
    pass

def facility_power(it_w, pue):
    pass
```

```python tests
assert server_power(0, 100, 300) == 100
assert server_power(0.5, 100, 300) == 200
assert abs(relative_efficiency(0.25, 150, 300) - 0.4) < 1e-12
assert relative_efficiency(0, 150, 300) == 0
assert abs(relative_efficiency(0.3, 0, 300) - 1.0) < 1e-12, "a perfectly proportional server is equally efficient at every load"
assert abs(facility_power(1000, 1.2) - 1200) < 1e-9
```

:::solution
```python
def server_power(u, idle_w, peak_w):
    return idle_w + (peak_w - idle_w) * u

def relative_efficiency(u, idle_w, peak_w):
    if u == 0:
        return 0.0
    return (u / server_power(u, idle_w, peak_w)) / (1 / peak_w)

def facility_power(it_w, pue):
    return it_w * pue
```
With zero idle power, $P(u) = P_{\text{peak}}u$ and work per watt is constant: that is energy
proportionality. Every watt of idle power lowers efficiency most at low load, where servers spend most
of their time. PUE multiplies all of it by the building's overhead.
:::
:::

:::exercise [easy] The carbon of a job
Write `job_carbon_kg(avg_power_w, hours, intensity_g_per_kwh, pue)` for operational carbon, and
`embodied_share_kg(embodied_kg, lifetime_years, hours)` for the part of a machine's embodied carbon
attributable to a job using the whole machine for `hours` (amortise linearly over the lifetime, with 8,760
hours per year).

```python starter
def job_carbon_kg(avg_power_w, hours, intensity_g_per_kwh, pue):
    pass

def embodied_share_kg(embodied_kg, lifetime_years, hours):
    pass
```

```python tests
assert abs(job_carbon_kg(1000, 10, 400, 1.0) - 4.0) < 1e-12
assert abs(job_carbon_kg(1000, 10, 400, 1.5) - 6.0) < 1e-12
assert abs(embodied_share_kg(1752, 4, 10) - 0.5) < 1e-12
assert job_carbon_kg(1000, 10, 0, 1.2) == 0, "zero-carbon electricity still leaves embodied carbon"
```

:::solution
```python
def job_carbon_kg(avg_power_w, hours, intensity_g_per_kwh, pue):
    kwh = avg_power_w / 1000 * hours * pue
    return kwh * intensity_g_per_kwh / 1000

def embodied_share_kg(embodied_kg, lifetime_years, hours):
    return embodied_kg * hours / (lifetime_years * 8760)
```
A 1 kW job for 10 hours uses 10 kWh at the server and 15 kWh at the meter with PUE 1.5; at 400 g/kWh that
is 6 kg. A machine with 1,752 kg of embodied carbon over four years carries 0.05 kg per hour of use, 0.5 kg for
the job. On clean electricity the embodied share is all that remains, which is why lifetime and
utilisation matter: an idle machine's embodied carbon is charged to nobody's useful work.
:::
:::

:::exercise [medium] Carbon-aware start time
Write `best_start(intensity, arrive, duration, slack)` returning the start hour in
`arrive .. arrive + slack` (inclusive) that minimises the sum of `intensity` over the job's `duration`
hours (earliest on ties), and `saving(intensity, arrive, duration, slack)` returning the fractional saving
against starting at `arrive`. You may assume `arrive + slack + duration <= len(intensity)`.

```python starter
def best_start(intensity, arrive, duration, slack):
    pass

def saving(intensity, arrive, duration, slack):
    pass
```

```python tests
sig = [5, 5, 1, 1, 5, 5, 1, 1, 1]
assert best_start(sig, 0, 2, 0) == 0
assert best_start(sig, 0, 2, 3) == 2
assert best_start(sig, 0, 3, 6) == 6
assert abs(saving(sig, 0, 2, 3) - 0.8) < 1e-12
assert saving(sig, 0, 2, 0) == 0
assert best_start([3, 3, 3, 3], 0, 2, 2) == 0, "ties go to the earliest start"
```

:::hint
`min(range(arrive, arrive + slack + 1), key=...)` returns the first minimum, which is the earliest start
on ties. The cost of a start `s` is `sum(intensity[s:s + duration])`.
:::

:::solution
```python
def best_start(intensity, arrive, duration, slack):
    return min(range(arrive, arrive + slack + 1),
               key=lambda s: sum(intensity[s:s + duration]))

def saving(intensity, arrive, duration, slack):
    base = sum(intensity[arrive:arrive + duration])
    s = best_start(intensity, arrive, duration, slack)
    return 1 - sum(intensity[s:s + duration]) / base
```
Starting at 0 costs $5 + 5 = 10$; with 3 hours of slack the job can start at hour 2 and cost
$1 + 1 = 2$, an 80% saving. Recomputing the window sum for every start costs $O(\text{slack} \times
\text{duration})$; a running sum makes it $O(\text{slack} + \text{duration})$, which matters for minute
resolution over days.
:::
:::

:::exercise [medium] How many servers fit the budget?
Write `servers_for_budget(power_traces, budget_w, quantile=100)`. `power_traces` is a NumPy array of shape
(servers, time) of measured power for a *sample* of servers. Assume new servers behave like this sample
(repeat the sample as needed: server `i` uses trace `i % len(sample)`). Return the largest number of
servers whose summed power, at the given percentile over time (100 means the maximum), stays within
`budget_w`. Also write `nameplate_count(peak_w, budget_w)` for the conservative count.

```python starter
import numpy as np

def servers_for_budget(power_traces, budget_w, quantile=100):
    pass

def nameplate_count(peak_w, budget_w):
    pass
```

```python tests
import numpy as np
flat = np.full((4, 10), 200.0)
assert servers_for_budget(flat, 1000) == 5
assert nameplate_count(300, 1000) == 3
anti = np.array([[100, 300] * 5, [300, 100] * 5], dtype=float)
assert servers_for_budget(anti, 1200) == 6, "peaks at different times cancel in pairs"
same = np.array([[100, 300] * 5, [100, 300] * 5], dtype=float)
assert servers_for_budget(same, 1200) == 4, "aligned peaks: no gain over nameplate"
assert servers_for_budget(same, 1200, quantile=50) >= 4
```

:::hint
Grow the count one server at a time, keeping a running sum of traces, and stop when the percentile of the
running sum exceeds the budget. For the nameplate count, use integer division.
:::

:::solution
```python
import numpy as np

def servers_for_budget(power_traces, budget_w, quantile=100):
    total = np.zeros(power_traces.shape[1])
    n = 0
    while True:
        candidate = total + power_traces[n % len(power_traces)]
        if np.percentile(candidate, quantile) > budget_w:
            return n
        total = candidate
        n += 1

def nameplate_count(peak_w, budget_w):
    return int(budget_w // peak_w)
```
Two servers that alternate between 100 W and 300 W sum to a constant 400 W, so six fit in 1,200 W where
nameplate provisioning allows four. When their peaks align, the sum swings between 200 and 600 W and only
four fit, no better than nameplate. Real fleets lie between: diversity across services helps, shared daily
cycles hurt. Using a percentile below 100 oversubscribes further, which is safe only with a power-capping
mechanism that throttles servers when the rare excursion comes.
:::
:::

:::exercise [hard] The energy-time frontier
Given profiles `(power_limit, throughput, avg_power)` for a fixed number of iterations, write
`evaluate(profile, iters)` returning a list of `(limit, time, energy)`, `pareto(points)` returning the
limits whose `(time, energy)` point is not dominated (no other point is at least as good in both and
strictly better in one), sorted by limit descending, and `zeus_choice(profile, iters, eta, pmax)` returning
the limit minimising `eta * E + (1 - eta) * pmax * T`.

```python starter
def evaluate(profile, iters):
    pass

def pareto(points):
    pass

def zeus_choice(profile, iters, eta, pmax):
    pass
```

```python tests
profile = [(300, 10.0, 290), (250, 9.6, 245), (200, 8.8, 198), (150, 6.4, 150), (100, 4.2, 100)]
pts = evaluate(profile, 10000)
assert pts[0] == (300, 1000.0, 290000.0)
assert pareto(pts) == [300, 250, 200], pareto(pts)
assert zeus_choice(profile, 10000, 1.0, 300) == 200, "pure energy"
assert zeus_choice(profile, 10000, 0.0, 300) == 300, "pure speed"
assert zeus_choice(profile, 10000, 0.5, 300) == 200
```

:::hint
Point `a` dominates `b` if `a.time <= b.time` and `a.energy <= b.energy` with at least one strict. A point
is on the frontier if no other point dominates it. Limits 150 and 100 use more energy *and* more time than
200, so they are dominated.
:::

:::solution
```python
def evaluate(profile, iters):
    out = []
    for limit, tput, power in profile:
        t = iters / tput
        out.append((limit, t, power * t))
    return out

def pareto(points):
    def dominates(a, b):
        return a[1] <= b[1] and a[2] <= b[2] and (a[1] < b[1] or a[2] < b[2])
    keep = [p for p in points if not any(dominates(q, p) for q in points if q is not p)]
    return sorted((p[0] for p in keep), reverse=True)

def zeus_choice(profile, iters, eta, pmax):
    pts = evaluate(profile, iters)
    return min(pts, key=lambda p: eta * p[2] + (1 - eta) * pmax * p[1])[0]
```
Only the 300, 250 and 200 W settings are worth considering: each buys time with energy or energy with time.
Below 200 W the job slows so much that it uses more energy too, the same interior minimum as in the DVFS
formula. Any rational choice lies on the frontier, and $\eta$ picks a point on it: $\eta = 0$ wants pure
speed (300 W), $\eta = 1$ pure energy (200 W). Zeus finds this frontier online, without a separate profiling
run, by exploring limits during the first epochs.
:::
:::

:::exercise [hard] Review a carbon claim
A paper claims: "Our carbon-aware scheduler reduces the emissions of batch jobs by 40%." The evaluation
replays one month of jobs from one cluster, uses hourly average grid intensity for one region with perfect
knowledge of the future, allows every job up to 48 hours of delay, and counts only operational carbon.
List the weaknesses and the experiments you would request (about 250 words).

:::hint
Consider the intensity signal (average or marginal?), forecasts, the slack assumption, the region and
season, the embodied carbon of capacity needed to absorb shifted load, and what users pay in delay.
:::

:::solution
A model answer.

**Weaknesses.** (1) **Average intensity** overstates the effect of moving load: the emissions avoided depend
on the **marginal** generator, which may be a fossil plant at all hours. (2) **Perfect foresight** inflates
savings; real schedulers use forecasts with errors. (3) **48 hours of slack for every job** is unrealistic;
the savings depend strongly on slack, so the result needs a distribution of slack drawn from real job
deadlines. (4) **One region, one month**: grids differ greatly in daily variation, and seasons change solar
and wind patterns. (5) **Only operational carbon**: shifting load concentrates it into clean hours, raising
peak demand; if extra servers are needed to absorb those peaks, their embodied carbon must be counted.
(6) **No cost to users**: delayed jobs delay results; report the distribution of added delay.

**Experiments.** Results with both average and marginal intensity signals; with day-ahead forecasts and
their measured errors; across several regions with different grid mixes and across seasons; with slack
drawn from the cluster's actual job deadlines, and as a curve against slack; including the peak capacity
required and its embodied carbon; and a comparison with spatial shifting (moving jobs to a cleaner region)
and with simply improving utilisation, which may save more carbon for less user cost.
:::
:::

## Reading list

* Luiz André Barroso and Urs Hölzle, *The Case for Energy-Proportional Computing*, IEEE Computer, 2007.
* Xiaobo Fan, Wolf-Dietrich Weber and Luiz André Barroso, *Power Provisioning for a Warehouse-sized
  Computer*, ISCA 2007.
* Luiz André Barroso, Urs Hölzle and Parthasarathy Ranganathan, *The Datacenter as a Computer: Designing
  Warehouse-Scale Machines* (book, third edition, 2018).
* Etienne Le Sueur and Gernot Heiser, *Dynamic Voltage and Frequency Scaling: The Laws of Diminishing
  Returns*, HotPower 2010.
* Emma Strubell, Ananya Ganesh and Andrew McCallum, *Energy and Policy Considerations for Deep Learning in
  NLP*, ACL 2019.
* Udit Gupta and colleagues, *Chasing Carbon: The Elusive Environmental Footprint of Computing*, HPCA 2021.
* Philipp Wiesner and colleagues, *Let's Wait Awhile: How Temporal Workload Shifting Can Reduce Carbon
  Emissions in the Cloud*, Middleware 2021.
* David Patterson and colleagues, *Carbon Emissions and Large Neural Network Training*, arXiv 2021.
* Jesse Dodge and colleagues, *Measuring the Carbon Intensity of AI in Cloud Instances*, FAccT 2022.
* Jie You, Jae-Won Chung and Mosharaf Chowdhury, *Zeus: Understanding and Optimizing GPU Energy Consumption
  of DNN Training*, NSDI 2023.
* Abel Souza and colleagues, *Ecovisor: A Virtual Energy System for Carbon-Efficient Applications*, ASPLOS
  2023; Bilge Acun and colleagues, *Carbon Explorer*, ASPLOS 2023; Jennifer Switzer and colleagues,
  *Junkyard Computing*, ASPLOS 2023.
* Ana Radovanović and colleagues, *Carbon-Aware Computing for Datacenters*, IEEE Transactions on Power
  Systems, 2023.

:::summary
- Servers that are not **energy-proportional** are least efficient at the low utilisations where they
  spend most time; **PUE** measures the building's overhead but not useful work.
- Group power peaks well below the sum of individual peaks, so **power oversubscription** with capping
  fits more servers per budget; correlated load limits the gain.
- With static power, energy has an interior minimum in frequency or power limit: below it, slow runs cost
  more energy (**race-to-idle**); Zeus picks GPU power limits on the energy-time **frontier**.
- Carbon is **operational** (energy × intensity × PUE) plus **embodied**; on clean grids embodied carbon
  dominates and hardware lifetime matters.
- **Carbon-aware scheduling** with slack saves operational carbon, with diminishing returns and losses
  from forecast error; honest claims use marginal intensity, realistic slack and embodied carbon.
:::
