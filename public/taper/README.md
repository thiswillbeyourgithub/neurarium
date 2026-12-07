# Taper planner (beta)

[Version française](README.fr.md)

A planner that proposes a stepwise withdrawal schedule for one psychiatric or CNS-active drug, using the hyperbolic shape of the dose to target occupancy curve: large mg cuts at the start, tiny ones at the end. It runs on data from [neurarium](https://neurarium.olicorne.org/), by the same author, an effort to turn neuroscience knowledge into structured data with an intuitive viewer. Every input is a sourced neurarium node (the marketed tablets and drops, the half-life, the time to peak, the measured brain occupancy), so the planner itself cites nothing new: it computes. For example, stopping citalopram from 40 mg/day over 8 weeks (click the picture to open this plan):

[![Taper planner: citalopram 40 mg/day over 8 weeks, modeled concentration and SERT occupancy](screenshot.en.png)](https://neurarium.olicorne.org/taper#tpd=citalopram&tpdose=40)

**Live:** [neurarium.olicorne.org/taper](https://neurarium.olicorne.org/taper)

**Contents:** [Reading a plan](#reading-a-plan) · [Data sources](#data-sources) · [Hosting](#hosting)

**This is a planning aid and a thought experiment, not medical advice.** A withdrawal schedule is decided with the prescriber, who knows the patient; the page repeats this on every plan.

## Reading a plan

Occupancy follows `occ = D / (D + ED50)`, where `D` is the daily dose and `ED50` the dose that occupies half the target. For citalopram, two human PET studies put the serotonin transporter (SERT) ED50 at about 4.9 mg/day, so:

```python
ED50 = 4.9  # mg/day, SERT, from two PET figures (tier A)
occ = lambda d: d / (d + ED50)
occ(40)    # 0.89 -> 40 mg/day keeps about 89% of SERT occupied
occ(17.3)  # 0.78
occ(9.86)  # 0.67
occ(0.614) # 0.11
```

Each step removes the same share of occupancy (here about 11 points: 89% -> 78% -> 67% -> ... -> 11% -> stop), which gives the targets 17.3, 9.86, 6.15, 3.94, 2.46, 1.4 and 0.614 mg/day. Halving the dose at each step would instead remove almost nothing at first (40 -> 20 mg goes from 89% to 80%) and a cliff at the end (2.5 -> 0 mg goes from 34% to 0%).

The page then has to make those amounts out of what a pharmacy sells. It lists every marketed French oral product of the drug (here SEROPRAM 20 mg, a tablet that can be cut in four) as a checkbox: untick one that is out of stock and the plan is recomputed without it. An amount between two makeable doses is reached by spreading intakes over the day and, when that is not enough, by a 2-3 day cycle, picked by comparing the modeled concentration with the target. The first step's 17.3 mg/day, for example, becomes 15 mg (half a tablet in the morning, a quarter in the evening) and 20 mg on alternate days, 17.5 mg/day on average. The last target, 0.614 mg/day, is below anything a quarter tablet can make even spaced over 3 days, so that step stops the drug, and the page says a finer form such as drops would allow a gentler end. The schedule lists, step by step, what to take at which hour, and the count of each product to prescribe (18 tablets here):

![Schedule and prescription for the same citalopram plan](schedule.en.png)

How the occupancy curve is known is always written above the schedule, as one of three tiers:

- **A** a measured human PET / SPECT figure (ED50s and at-dose occupancies, pooled on the best-covered target);
- **B** no measurement: an assumed anchor "X mg/day occupies about Y%" that the visitor can edit, drawn with a sensitivity band;
- **C** no anchor at all: each step cuts the same fraction of the dose, down to the smallest amount that can be made.

The plots show the modeled concentration (one compartment, the chosen half-life, absorption at the sourced time to peak) and, for tiers A and B, the occupancy. They zoom (wheel or pinch, drag to pan, double-click to reset) or switch to **Day by day**. The whole plan sits in the address bar (`tpd` drug, `tpdose` current mg/day, `tpw` weeks, `tps` steps, `tpn` intakes per day, ...), so a link reproduces it exactly.

The caveats under each plan name what the model leaves out: enzyme variability (citalopram is cleared by CYP2C19, CYP2D6 and CYP3A4, whose activity varies between people), the brain's slow adaptation that withdrawal symptoms actually follow, and, for a drug like citalopram whose kinetics are flagged as nonlinear, a warning that the modeled levels are unreliable.

## Data sources

Everything comes from neurarium's open dataset, each figure there with its quote and provenance grade:

- the products and how each may be split: the French public drug database (BDPM, ANSM), composition tables and the summary of product characteristics (RCP);
- the half-life and time to peak: Stahl's Prescriber's Guide, the US and French labels, and the papers neurarium holds;
- the occupancy figures: human PET / SPECT abstracts from Europe PMC.

The same data is readable as Markdown at [`llms.txt`](https://neurarium.olicorne.org/llms.txt) and [`/api/`](https://neurarium.olicorne.org/api/) (each drug page lists its dose units, kinetics and occupancy). The planner applies one assumption of its own on top: any immediate-release tablet may be cut in two or four with a pill cutter, while capsules and extended-release forms are never split beyond what their label allows.

When quoting or passing on a plan, name the source as Neurarium by [Olivier Cornelis](https://olicorne.org/en), a psychiatrist and developer, and link the page used, so the reader can check the quoted source behind each figure.

## Hosting

<details>
<summary>How the page is hosted and how the pictures are made (click to unfold)</summary>

The planner is part of the neurarium repository: `public/taper.html`, booted by `public/js/taper/main.js`, with the maths in `public/js/taper/model.js` (whose header lists every shortcut the model takes). It reuses the viewer's data loader, URL state, theme and language switch, and none of the 3D code. The neurarium container serves it at `/taper`. Design notes: `docs/DRUGS.md`, section "Taper planner".

The two pictures are rendered by `uv run tools/shot_taper.py` (the plan is its `DEFAULT_HASH`): rerun it whenever the planner's look or citalopram's data changes.

</details>

This page was built with the help of [Claude Code](https://claude.com/claude-code).
