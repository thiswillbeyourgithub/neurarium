// The taper page's written output (BETA): which tier set the ED50, the step-by-step
// schedule (what to take, how much, when), the count of each product to prescribe and the
// caveats. Draws one `computeTaper` result (js/taper/compute.js); the plots are
// js/taper/chart.js. Built with the help of Claude Code.

import { el } from "../drug-map/dom.js";
import { describePieces } from "./units.js";
import { patternDose } from "./compute.js";

const round = (x) => Number(Number(x).toPrecision(3));

/** "08:00", an intake hour rounded to the quarter hour. */
export function clock(hour) {
  const q = Math.round(hour * 4) / 4;
  const h = Math.floor(q) % 24, m = Math.round((q - Math.floor(q)) * 60);
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

/** One sentence naming where the ED50 comes from (tier A / B / C). */
function tierLine(r, t) {
  if (r.ed.tier === "A") {
    return t("taper.tier.lineA", { target: r.ed.targetName, ed50: round(r.ed.ed50), n: r.ed.used.length });
  }
  if (r.ed.tier === "B") {
    return t("taper.tier.lineB", { dose: r.anchor.dose, pct: r.anchor.pct, ed50: round(r.ed.ed50) });
  }
  return t("taper.tier.lineC");
}

/**
 * One fitted pattern as lines: "Day 1 08:00: 1 × 25 mg tablet". A one-day cycle drops the
 * day prefix (every day is the same).
 */
function patternLines(fit, pieces, t) {
  if (!fit.intakes.length) return [t("taper.sched.stop")];
  return fit.intakes.map((i) => {
    const what = describePieces(pieces(i.mg)) || t("taper.sched.mg", { n: round(i.mg) });
    const when = fit.cycle > 1 ? t("taper.sched.dayAt", { d: i.day + 1, at: clock(i.hour) }) : clock(i.hour);
    return `${when}: ${what}`;
  });
}

function table(heads, rows) {
  const tbl = el("table", "tp-table");
  const tr = el("tr");
  for (const h of heads) tr.appendChild(el("th", null, h));
  tbl.appendChild(el("thead")).appendChild(tr);
  const body = tbl.appendChild(el("tbody"));
  for (const cells of rows) {
    const row = body.appendChild(el("tr"));
    for (const c of cells) {
      const td = row.appendChild(el("td"));
      if (Array.isArray(c)) for (const line of c) td.appendChild(el("div", null, line));
      else td.textContent = c;
    }
  }
  return tbl;
}

/** The schedule table: the current dose, then one row per step. */
function scheduleTable(r, t) {
  const occ = (tg) => (tg.occ === null || tg.occ === undefined ? "" : ` (${Math.round(tg.occ * 100)}%)`);
  const cycleNote = (fit) => (fit.cycle > 1 ? t("taper.sched.cycle", { n: fit.cycle }) : t("taper.sched.daily"));
  const rows = [[
    t("taper.sched.before"), t("taper.chart.mgDay", { n: round(r.d0) }),
    t("taper.chart.mgDay", { n: round(patternDose(r.plan.start)) }),
    [cycleNote(r.plan.start), ...patternLines(r.plan.start, r.plan.pieces, t)],
  ]];
  r.plan.steps.forEach((s, i) => rows.push([
    // A step may span a fractional number of days (8 weeks / 6 steps): days shown rounded.
    t("taper.sched.days", { i: i + 1, from: Math.round(s.from) + 1, to: Math.round(s.to) }),
    // A merged step lists each target it covers, one per line.
    s.parts.map((p) => t("taper.chart.mgDay", { n: round(p.target.dose) }) + occ(p.target)),
    s.fit.intakes.length ? t("taper.chart.mgDay", { n: round(patternDose(s.fit)) }) : "0",
    s.fit.intakes.length ? [cycleNote(s.fit), ...patternLines(s.fit, r.plan.pieces, t)]
      : patternLines(s.fit, r.plan.pieces, t),
  ]));
  return table([t("taper.sched.hStep"), t("taper.sched.hTarget"), t("taper.sched.hMade"),
    t("taper.sched.hTake")], rows);
}

/** The prescription: how many of each product the whole taper uses. */
function rxTable(r, t) {
  return table([t("taper.rx.hForm"), t("taper.rx.hUnits")],
    r.rx.rows.map((row) => [row.label, String(row.units)]));
}

/** The whole written report, as a fragment of sections. */
export function buildReport(r, t) {
  const frag = document.createDocumentFragment();
  frag.appendChild(el("p", "tp-tier", tierLine(r, t)));

  const sched = frag.appendChild(el("section", "tp-section"));
  sched.appendChild(el("h2", null, t("taper.sched.title")));
  sched.appendChild(el("p", "tp-note", t("taper.sched.note")));
  sched.appendChild(scheduleTable(r, t));

  const rx = frag.appendChild(el("section", "tp-section"));
  rx.appendChild(el("h2", null, t("taper.rx.title")));
  rx.appendChild(el("p", "tp-note", t("taper.rx.note")));
  rx.appendChild(rxTable(r, t));

  const warn = frag.appendChild(el("section", "tp-section"));
  warn.appendChild(el("h2", null, t("taper.warn.title")));
  const ul = warn.appendChild(el("ul", "tp-warnings"));
  for (const w of r.warnings) ul.appendChild(el("li", `tp-warn tp-warn-${w.key}`, t(`taper.warn.${w.key}`, w.params)));
  return frag;
}
