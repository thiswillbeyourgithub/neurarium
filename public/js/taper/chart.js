// The taper page's two inline-SVG plots (BETA): the modeled concentration over the whole
// taper (in daily-dose equivalents, so a steady D mg/day reads D) against each step's
// target, and, when an ED50 is known, the occupancy it implies (tier B adds the band an
// ED50 halved or doubled would give). Same ink classes as the Simulation tab
// (css/simulation.css `.sim-*`) plus the `.tp-*` colours of css/taper-page.css.
// Built with the help of Claude Code.

import { svg, timeStep } from "../sim-plots.js";
import { occupancy } from "./model.js";

const W = 720, H = 230;
const M = { left: 52, right: 12, top: 10, bottom: 30 };
const plotW = W - M.left - M.right;
const plotH = H - M.top - M.bottom;

/**
 * An empty frame over hours `[x0, x1]` and values `[0, yMax]`: grid, y ticks
 * (`yFmt(v)`), day ticks (day 0 = the first reduced day) and a dashed line at every
 * step boundary. Returns `{root, xOf, yOf}`.
 */
function frame({ x0, x1, yMax, yFmt, label, bounds, t }) {
  const root = svg("svg", { class: "sim-plot tp-plot", viewBox: `0 0 ${W} ${H}`,
    preserveAspectRatio: "xMidYMid meet", role: "img", "aria-label": label });
  const xOf = (h) => M.left + ((h - x0) / (x1 - x0)) * plotW;
  const yOf = (v) => M.top + plotH * (1 - Math.max(0, Math.min(1, v / yMax)));
  for (const frac of [0, 0.25, 0.5, 0.75, 1]) {
    const v = frac * yMax;
    root.appendChild(svg("line", { class: "sim-grid", x1: M.left, x2: W - M.right, y1: yOf(v), y2: yOf(v) }));
    root.appendChild(svg("text", { class: "sim-tick", x: M.left - 6, y: yOf(v) + 3, "text-anchor": "end" }, yFmt(v)));
  }
  const step = Math.max(24, timeStep(x1 - x0));
  for (let h = Math.ceil(x0 / step) * step; h <= x1 + 1e-6; h += step) {
    root.appendChild(svg("line", { class: "sim-axis-tick", x1: xOf(h), x2: xOf(h), y1: yOf(0), y2: yOf(0) + 4 }));
    root.appendChild(svg("text", { class: "sim-tick", x: xOf(h), y: yOf(0) + 15, "text-anchor": "middle" },
      String(Math.round(h / 24))));
  }
  root.appendChild(svg("text", { class: "sim-tick sim-axis-name", x: W - M.right, y: H - 4,
    "text-anchor": "end" }, t("sim.pkAxisDays")));
  for (const b of bounds) {
    root.appendChild(svg("line", { class: "tp-bound", x1: xOf(b), x2: xOf(b), y1: M.top, y2: yOf(0) }));
  }
  return { root, xOf, yOf };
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

/**
 * Both plots for one computed taper (js/taper/compute.js `computeTaper`).
 * @returns {HTMLElement[]} the concentration plot, then the occupancy plot when an ED50 is known
 */
export function buildTaperCharts(r, t) {
  const tr = r.plan.trace;
  const x0 = tr[0].t, x1 = tr[tr.length - 1].t;
  const bounds = r.plan.steps.map((s) => s.from * 24);
  const pt = (f, v) => `${f.xOf(v.t).toFixed(1)},${f.yOf(v.y).toFixed(1)}`;
  const out = [];

  const cMax = 1.15 * Math.max(r.d0, ...tr.map((p) => p.c));
  const conc = frame({ x0, x1, yMax: cMax, yFmt: (v) => t("taper.chart.mgDay", { n: round(v) }),
    label: t("taper.chart.conc"), bounds, t });
  for (const s of targetSegments(r, (tg) => tg.dose)) {
    conc.root.appendChild(svg("line", { class: "tp-target", x1: conc.xOf(s.x0), x2: conc.xOf(s.x1),
      y1: conc.yOf(s.v), y2: conc.yOf(s.v) }));
  }
  conc.root.appendChild(polyline(tr.map((p) => pt(conc, { t: p.t, y: p.c })), "sim-line tp-conc",
    t("taper.chart.conc")));
  out.push(conc.root);

  if (r.ed.ed50) {
    const occ = frame({ x0, x1, yMax: 1, yFmt: (v) => `${Math.round(v * 100)}%`,
      label: t("taper.chart.occ"), bounds, t });
    if (r.ed.tier === "B") {
      // The band: what the same concentrations occupy if the true ED50 is half or twice
      // the assumed one (a factor-of-two uncertainty on the anchor).
      const hi = tr.map((p) => pt(occ, { t: p.t, y: occupancy(p.c, r.ed.ed50 / 2) }));
      const lo = tr.map((p) => pt(occ, { t: p.t, y: occupancy(p.c, r.ed.ed50 * 2) })).reverse();
      const band = svg("polygon", { class: "tp-band", points: [...hi, ...lo].join(" ") });
      band.appendChild(svg("title", {}, t("taper.chart.band")));
      occ.root.appendChild(band);
    }
    const d0occ = occupancy(r.d0, r.ed.ed50);
    for (const s of targetSegments(r, (tg, first) => (first ? d0occ : tg.occ))) {
      occ.root.appendChild(svg("line", { class: "tp-target", x1: occ.xOf(s.x0), x2: occ.xOf(s.x1),
        y1: occ.yOf(s.v), y2: occ.yOf(s.v) }));
    }
    occ.root.appendChild(polyline(tr.map((p) => pt(occ, { t: p.t, y: p.occ })), "sim-line tp-occ",
      t("taper.chart.occ")));
    out.push(occ.root);
  }
  return out;
}

const round = (x) => Number(x.toPrecision(2));
