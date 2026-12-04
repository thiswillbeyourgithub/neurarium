// The taper page's two inline-SVG plots (BETA): the modeled concentration (in daily-dose
// equivalents, so a steady D mg/day reads D) against each step's target, and, when an
// ED50 is known, the occupancy it implies (tier B adds the band an ED50 halved or doubled
// would give). Drawn over any time window: the whole taper, a zoomed part of it, or one
// midnight-to-midnight day (js/taper/view.js owns which). Same ink classes as the
// Simulation tab (css/simulation.css `.sim-*`) plus the `.tp-*` colours of
// css/taper-page.css. Built with the help of Claude Code.

import { svg, timeStep } from "../sim-plots.js";
import { occupancy } from "./model.js";

const W = 720, H = 230;
const M = { left: 62, right: 12, top: 10, bottom: 30 };
const plotW = W - M.left - M.right;
const plotH = H - M.top - M.bottom;
/** About this many curve points per plot when zoomed: one per plot pixel. */
const FINE_POINTS = 700;
/** Below this many hours on screen the intakes are drawn, with their mg in a close-up. */
const MARK_SPAN = 7 * 24, LABEL_SPAN = 2 * 24;

let clipSeq = 0;

/**
 * Where `clientX` falls across the plot area of `plot` (any plot of this module: they
 * share one geometry), as a fraction (0 = left edge of the data, 1 = right edge; outside
 * the area it runs past 0..1).
 */
export function plotFrac(plot, clientX) {
  const rect = plot.getBoundingClientRect();
  return ((clientX - rect.left) * (W / rect.width) - M.left) / plotW;
}

/**
 * An empty frame over hours `[x0, x1]` and values `[0, yMax]`: grid, y ticks (`yFmt(v)`),
 * time ticks (days when wide, hours of the day when close; day 0 = the first reduced
 * day), a dashed line at every step boundary and a clip path for the data.
 * Returns `{root, xOf, yOf, clip}`.
 */
function frame({ x0, x1, yMax, yFmt, label, bounds, day, t }) {
  const root = svg("svg", { class: "sim-plot tp-plot", viewBox: `0 0 ${W} ${H}`,
    preserveAspectRatio: "xMidYMid meet", role: "img", "aria-label": label });
  const xOf = (h) => M.left + ((h - x0) / (x1 - x0)) * plotW;
  const yOf = (v) => M.top + plotH * (1 - Math.max(0, Math.min(1, v / yMax)));
  const id = `tp-clip-${++clipSeq}`;
  const defs = root.appendChild(svg("defs"));
  defs.appendChild(svg("clipPath", { id })).appendChild(svg("rect",
    { x: M.left, y: M.top - 2, width: plotW, height: plotH + 2 }));
  for (const frac of [0, 0.25, 0.5, 0.75, 1]) {
    const v = frac * yMax;
    root.appendChild(svg("line", { class: "sim-grid", x1: M.left, x2: W - M.right, y1: yOf(v), y2: yOf(v) }));
    root.appendChild(svg("text", { class: "sim-tick", x: M.left - 6, y: yOf(v) + 3, "text-anchor": "end" }, yFmt(v)));
  }
  const step = timeStep(x1 - x0);
  const tickText = step >= 24 ? (h) => String(Math.round(h / 24))
    : day !== null ? (h) => t("taper.chart.hour", { h: Math.round(h - 24 * day) })
      : (h) => {
        const d = Math.floor(Math.round(h) / 24);
        return t("taper.chart.dayHour", { d, h: Math.round(h) - 24 * d });
      };
  for (let h = Math.ceil(x0 / step - 1e-9) * step; h <= x1 + 1e-6; h += step) {
    root.appendChild(svg("line", { class: "sim-axis-tick", x1: xOf(h), x2: xOf(h), y1: yOf(0), y2: yOf(0) + 4 }));
    root.appendChild(svg("text", { class: "sim-tick", x: xOf(h), y: yOf(0) + 15, "text-anchor": "middle" },
      tickText(h)));
  }
  root.appendChild(svg("text", { class: "sim-tick sim-axis-name", x: W - M.right, y: H - 4,
    "text-anchor": "end" }, day !== null ? t("taper.chart.dayAxis", { n: day })
    : step >= 24 ? t("sim.pkAxisDays") : ""));
  const clip = root.appendChild(svg("g", { "clip-path": `url(#${id})` }));
  for (const b of bounds) {
    if (b > x0 && b < x1) clip.appendChild(svg("line", { class: "tp-bound", x1: xOf(b), x2: xOf(b), y1: M.top, y2: yOf(0) }));
  }
  return { root, xOf, yOf, clip };
}

const polyline = (pts, cls, title) => {
  const el = svg("polyline", { class: cls, points: pts.join(" ") });
  if (title) el.appendChild(svg("title", {}, title));
  return el;
};

/** Each target as a horizontal segment (a merged step keeps all of its own), the current dose before day 0. */
function targetSegments(r, valueOf) {
  const segs = [{ x0: r.plan.trace[0].t, x1: 0, v: valueOf({ dose: r.d0, occ: null }, true) }];
  for (const s of r.plan.steps) {
    for (const p of s.parts) segs.push({ x0: p.from * 24, x1: p.to * 24, v: valueOf(p.target, false) });
  }
  return segs;
}

/** The full time range of a computed taper, in hours: `[first, last]` trace point. */
export function taperExtent(r) {
  const tr = r.plan.trace;
  return [tr[0].t, tr[tr.length - 1].t];
}

/**
 * The curve over `[x0, x1]`: the stored hourly trace when it is dense enough, else a
 * finer one recomputed for the window, one hour of margin each side so the line runs
 * off the clipped edges instead of stopping short of them.
 */
function visibleTrace(r, x0, x1) {
  const step = (x1 - x0) / FINE_POINTS;
  if (step >= 1 || !r.plan.traceAt) return r.plan.trace.filter((p) => p.t >= x0 - 1 && p.t <= x1 + 1);
  return r.plan.traceAt(Math.floor(x0) - 1, Math.ceil(x1) + 1, step);
}

/** The intakes of a window as tick marks on the time axis, their mg written above in a close-up. */
function intakeMarks(f, r, x0, x1, t) {
  if (x1 - x0 > MARK_SPAN) return;
  const label = x1 - x0 <= LABEL_SPAN;
  for (const it of r.plan.intakes) {
    if (it.t < x0 || it.t > x1) continue;
    const x = f.xOf(it.t), y = f.yOf(0);
    const mark = f.clip.appendChild(svg("line", { class: "tp-intake", x1: x, x2: x, y1: y, y2: y - 8 }));
    mark.appendChild(svg("title", {}, t("taper.chart.intake", { mg: mg(it.mg) })));
    if (label) {
      f.clip.appendChild(svg("text", { class: "sim-tick tp-intake-mg", x, y: y - 11, "text-anchor": "middle" },
        t("taper.chart.mg", { n: mg(it.mg) })));
    }
  }
}

/**
 * Both plots for one computed taper (js/taper/compute.js `computeTaper`) over hours
 * `[x0, x1]` (default: all of it); `day` (an integer, or null) labels the axis with the
 * hours of that midnight-to-midnight day. The concentration axis scales to what is
 * visible, the occupancy axis stays 0-100%.
 * @returns {SVGElement[]} the concentration plot, then the occupancy plot when an ED50 is known
 */
export function buildTaperCharts(r, t, { x0, x1, day = null } = {}) {
  const [e0, e1] = taperExtent(r);
  x0 ??= e0; x1 ??= e1;
  const tr = visibleTrace(r, x0, x1);
  const bounds = r.plan.steps.map((s) => s.from * 24);
  const pt = (f, v) => `${f.xOf(v.t).toFixed(1)},${f.yOf(v.y).toFixed(1)}`;
  const out = [];

  const concSegs = targetSegments(r, (tg) => tg.dose).filter((s) => s.x1 > x0 && s.x0 < x1);
  const cMax = 1.15 * Math.max(1e-9, ...tr.filter((p) => p.t >= x0 && p.t <= x1).map((p) => p.c),
    ...concSegs.map((s) => s.v));
  const conc = frame({ x0, x1, yMax: cMax, yFmt: (v) => t("taper.chart.mgDay", { n: round(v) }),
    label: t("taper.chart.conc"), bounds, day, t });
  for (const s of concSegs) {
    conc.clip.appendChild(svg("line", { class: "tp-target", x1: conc.xOf(s.x0), x2: conc.xOf(s.x1),
      y1: conc.yOf(s.v), y2: conc.yOf(s.v) }));
  }
  conc.clip.appendChild(polyline(tr.map((p) => pt(conc, { t: p.t, y: p.c })), "sim-line tp-conc",
    t("taper.chart.conc")));
  intakeMarks(conc, r, x0, x1, t);
  out.push(conc.root);

  if (r.ed.ed50) {
    const occ = frame({ x0, x1, yMax: 1, yFmt: (v) => `${Math.round(v * 100)}%`,
      label: t("taper.chart.occ"), bounds, day, t });
    if (r.ed.tier === "B") {
      // The band: what the same concentrations occupy if the true ED50 is half or twice
      // the assumed one (a factor-of-two uncertainty on the anchor).
      const hi = tr.map((p) => pt(occ, { t: p.t, y: occupancy(p.c, r.ed.ed50 / 2) }));
      const lo = tr.map((p) => pt(occ, { t: p.t, y: occupancy(p.c, r.ed.ed50 * 2) })).reverse();
      const band = svg("polygon", { class: "tp-band", points: [...hi, ...lo].join(" ") });
      band.appendChild(svg("title", {}, t("taper.chart.band")));
      occ.clip.appendChild(band);
    }
    const d0occ = occupancy(r.d0, r.ed.ed50);
    for (const s of targetSegments(r, (tg, first) => (first ? d0occ : tg.occ))) {
      if (s.x1 <= x0 || s.x0 >= x1) continue;
      occ.clip.appendChild(svg("line", { class: "tp-target", x1: occ.xOf(s.x0), x2: occ.xOf(s.x1),
        y1: occ.yOf(s.v), y2: occ.yOf(s.v) }));
    }
    occ.clip.appendChild(polyline(tr.map((p) => pt(occ, { t: p.t, y: p.occ })), "sim-line tp-occ",
      t("taper.chart.occ")));
    intakeMarks(occ, r, x0, x1, t);
    out.push(occ.root);
  }
  return out;
}

const round = (x) => Number(x.toPrecision(2));
/** An intake in mg, 3 significant digits: 12.5 must not read 13. */
const mg = (x) => Number(x.toPrecision(3));
