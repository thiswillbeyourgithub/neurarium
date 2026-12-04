// The taper page's inputs (BETA): one state object, the controls that edit it, and its
// mirror in the URL hash (js/url-state.js), so a link reproduces a plan. The controls are
// rebuilt only when their structure changes (another drug or tier); a number edit or a
// ticked product only recomputes the output. Built with the help of Claude Code.

import { el, button } from "../drug-map/dom.js";
import { LIST_SEP } from "../url-state.js";
import { foldText } from "../search/query.js";
import { wireHitList } from "../search-hits.js";
import { plannableDrugs, drugReleases, halfLifeChoices, hasMeasured, unitLabel, DEFAULT_ANCHOR_PCT } from "./params.js";
import { plannerUnits } from "./units.js";
import { DEFAULTS, defaultTier } from "./compute.js";

/** A fresh state: everything at its default (the drug included: none picked). */
export const emptyState = () => ({
  drug: null, dose: null, weeks: null, steps: null, window: null,
  maxPerDay: null, hl: null, tier: null, anchor: null, skip: new Set(),
});

/** A positive number from a text value, else null (the field's default). */
const num = (v) => {
  const x = parseFloat(String(v ?? "").replace(",", "."));
  return Number.isFinite(x) && x > 0 ? x : null;
};

/** "8-22" <-> [8, 22]; null for anything unreadable or a window shorter than an hour. */
export function parseWindow(v) {
  const m = /^(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)$/.exec(String(v || ""));
  if (!m) return null;
  const a = Number(m[1]), b = Number(m[2]);
  return a >= 0 && b <= 24 && b - a >= 1 ? [a, b] : null;
}

/** "150-80" <-> {dose: 150, pct: 80}. */
export function parseAnchor(v) {
  const m = /^(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)$/.exec(String(v || ""));
  if (!m) return null;
  const dose = Number(m[1]), pct = Number(m[2]);
  return dose > 0 && pct > 0 && pct < 100 ? { dose, pct } : null;
}

/**
 * The form. `onChange()` fires after every edit (the page recomputes); `hint(r)` fills
 * the placeholders of the fields left at their computed default (current dose, steps).
 * @returns {{state: object, drug: () => object|null, render: () => void,
 *   hint: (r: object) => void, registerUrl: (urlState: object) => void}}
 */
export function createTaperForm(host, drugs, { t, onChange }) {
  const list = plannableDrugs(drugs);
  const byId = new Map(list.map((d) => [d.id, d]));
  let state = emptyState();
  let syncUrl = () => {};
  const inputs = {};
  const drug = () => byId.get(state.drug) || null;

  const changed = (rebuild) => {
    if (rebuild) render();
    syncUrl();
    onChange();
  };

  /** Pick a drug: every field that depends on it goes back to its default. */
  const setDrug = (id) => {
    if (id === state.drug) return;
    state = { ...emptyState(), weeks: state.weeks, window: state.window, maxPerDay: state.maxPerDay };
    state.drug = byId.has(id) ? id : null;
  };

  // Every field is label / control / hint, the hint line kept (blank) when there is none,
  // so the controls of one row share a baseline whichever fields carry a hint.
  const field = (label, control, hint, tag = "label") => {
    const f = el(tag, "tp-field");
    f.appendChild(el("span", "tp-label", label));
    f.appendChild(control);
    f.appendChild(el("span", "tp-hint", hint || "\u00a0"));
    return f;
  };
  /** A field two grid columns wide (the drug name, a long select, the tier switch). */
  const wide = (f) => { f.classList.add("tp-wide"); return f; };

  /** The drug field: type to filter (js/search-hits.js), nothing listed while empty. */
  const items = list.map((x) => ({ id: x.id, label: x.label, folded: foldText(`${x.label} ${x.id}`) }));
  const drugField = (d) => {
    const wrap = el("div", "tp-drug");
    const input = wrap.appendChild(el("input", "tp-input tp-drug-input"));
    input.type = "search";
    input.placeholder = t("taper.form.pick");
    input.autocomplete = "off";
    input.setAttribute("aria-label", t("taper.form.drug"));
    input.value = d ? d.label : "";
    const hits = wrap.appendChild(el("div", "sim-hits tp-drug-hits"));
    const restore = () => { input.value = d ? d.label : ""; picker.clear(); };
    const picker = wireHitList({ input, hits, items: () => items, fold: foldText, minChars: 1,
      noMatch: t("sim.noMatch"), onEscape: () => { restore(); input.blur(); },
      onPick: (it) => { setDrug(it.id); changed(true); } });
    input.addEventListener("focus", () => input.select());
    input.addEventListener("blur", restore);
    return wide(field(t("taper.form.drug"), wrap, null, "div"));
  };
  const select = (options, value, onPick) => {
    const s = el("select", "tp-input");
    for (const [v, text] of options) {
      const o = s.appendChild(el("option", null, text));
      o.value = v;
      if (v === value) o.selected = true;
    }
    s.addEventListener("change", () => onPick(s.value));
    return s;
  };
  const number = (value, attrs, onSet) => {
    const i = el("input", "tp-input tp-num");
    i.type = "number";
    Object.assign(i, attrs);
    i.value = value ?? "";
    i.addEventListener("change", () => onSet(num(i.value)));
    return i;
  };

  function render() {
    host.replaceChildren();
    const d = drug();
    const top = host.appendChild(el("div", "tp-row"));
    top.appendChild(drugField(d));
    if (!d) return;

    const releases = drugReleases(d);
    inputs.dose = number(state.dose, { min: 0, step: "any" }, (v) => { state.dose = v; changed(false); });
    top.appendChild(field(t("taper.form.dose"), inputs.dose, t("taper.form.mgDay")));

    const time = host.appendChild(el("div", "tp-row"));
    time.appendChild(field(t("taper.form.weeks"), number(state.weeks ?? DEFAULTS.weeks,
      { min: 1, max: 104, step: "any" }, (v) => { state.weeks = v === DEFAULTS.weeks ? null : v; changed(false); })));
    inputs.steps = number(state.steps, { min: 1, max: 60, step: 1 }, (v) => { state.steps = v; changed(false); });
    time.appendChild(field(t("taper.form.steps"), inputs.steps, t("taper.form.auto")));
    const win = state.window || DEFAULTS.window;
    const setWin = (i) => (v) => {
      const next = [...win];
      next[i] = v ?? 0;
      const ok = parseWindow(next.join("-"));
      state.window = ok && (ok[0] !== DEFAULTS.window[0] || ok[1] !== DEFAULTS.window[1]) ? ok : null;
      changed(true);
    };
    time.appendChild(field(t("taper.form.from"), number(win[0], { min: 0, max: 23, step: "any" }, setWin(0)), t("taper.form.hour")));
    time.appendChild(field(t("taper.form.to"), number(win[1], { min: 1, max: 24, step: "any" }, setWin(1)), t("taper.form.hour")));
    time.appendChild(field(t("taper.form.perDay"), select([1, 2, 3, 4].map((n) => [String(n), String(n)]),
      String(state.maxPerDay || DEFAULTS.maxPerDay), (v) => {
        const n = Number(v);
        state.maxPerDay = n === DEFAULTS.maxPerDay ? null : n;
        changed(false);
      })));

    const model = host.appendChild(el("div", "tp-row"));
    const choices = halfLifeChoices(d, releases[0]);
    if (choices.length > 1) {
      model.appendChild(wide(field(t("taper.form.halfLife"), select(
        choices.map((c) => [c.key, t("taper.form.hlOption", { name: c.name, h: Number(c.hours.toPrecision(3)) })]),
        state.hl || choices[0].key, (v) => { state.hl = v === choices[0].key ? null : v; changed(false); }))));
    }
    const tier = state.tier || defaultTier(d);
    const seg = el("div", "seg-switch tp-tiers");
    seg.setAttribute("role", "group");
    for (const k of ["A", "B", "C"]) {
      const b = seg.appendChild(button(`seg-btn${k === tier ? " active" : ""}`, t(`taper.tier.${k}`), () => {
        state.tier = k === defaultTier(d) ? null : k;
        changed(true);
      }));
      b.title = t(`taper.tier.${k}Tip`);
      if (k === "A" && !hasMeasured(d)) b.disabled = true;
    }
    model.appendChild(wide(field(t("taper.form.tier"), seg)));
    if (tier === "B") {
      const a = state.anchor || { dose: null, pct: DEFAULT_ANCHOR_PCT };
      const setA = (key) => (v) => {
        const next = { ...a, [key]: v };
        state.anchor = next.dose && next.pct > 0 && next.pct < 100 ? next : null;
        changed(false);
      };
      inputs.anchorDose = number(a.dose, { min: 0, step: "any" }, setA("dose"));
      model.appendChild(field(t("taper.form.anchorDose"), inputs.anchorDose, t("taper.form.mgDay")));
      model.appendChild(field(t("taper.form.anchorPct"),
        number(a.pct, { min: 1, max: 99, step: "any" }, setA("pct")), "%"));
    }

    // Every product of every release, ticked unless the visitor said it is not at hand;
    // grouped under its release's name when there are several.
    const units = host.appendChild(el("fieldset", "tp-units"));
    units.appendChild(el("legend", null, t("taper.form.units")));
    for (const release of releases) {
      const all = plannerUnits(d.doseUnits, [release], unitLabel);
      const group = releases.length > 1 ? units.appendChild(el("div", "tp-unit-group")) : units;
      if (group !== units) group.appendChild(el("span", "tp-label", all[0].row.releaseLabel || release));
      for (const u of all) unitBox(group, u);
    }
  }

  /** One product's checkbox: unticking it drops it from the plan and recomputes. */
  function unitBox(host, u) {
    const lab = host.appendChild(el("label", "tp-unit"));
    const box = lab.appendChild(el("input"));
    box.type = "checkbox";
    box.checked = !state.skip.has(u.key);
    box.addEventListener("change", () => {
      if (box.checked) state.skip.delete(u.key); else state.skip.add(u.key);
      changed(false);
    });
    const parts = u.parts > 1 ? ` ${t("taper.form.parts", { n: u.parts })}` : "";
    lab.appendChild(el("span", null, `${u.label}${parts}`));
  }

  /** Placeholders show the computed defaults (largest unit, auto step count, the anchor). */
  function hint(r) {
    if (inputs.dose) inputs.dose.placeholder = r.d0 && !state.dose ? String(r.d0) : "";
    if (inputs.steps) inputs.steps.placeholder = r.steps && !state.steps ? String(r.steps) : "";
    if (inputs.anchorDose && r.anchor) inputs.anchorDose.placeholder = String(r.anchor.dose);
  }

  function registerUrl(urlState) {
    syncUrl = () => urlState.sync();
    // A link sets several keys at once: redraw once, after the last one.
    let queued = false;
    const redraw = () => {
      if (queued) return;
      queued = true;
      queueMicrotask(() => { queued = false; render(); onChange(); });
    };
    const reg = (key, read, write, priority = 1) => urlState.register(key, {
      read, write: (v) => { write(v); redraw(); },
    }, priority);
    reg("tpd", () => state.drug, (v) => setDrug(v), 0);
    reg("tpdose", () => (state.dose ? String(state.dose) : null), (v) => { state.dose = num(v); });
    reg("tpw", () => (state.weeks ? String(state.weeks) : null), (v) => { state.weeks = num(v); });
    reg("tps", () => (state.steps ? String(state.steps) : null), (v) => { state.steps = num(v); });
    reg("tpwin", () => (state.window ? state.window.join("-") : null), (v) => { state.window = parseWindow(v); });
    reg("tpn", () => (state.maxPerDay ? String(state.maxPerDay) : null), (v) => {
      const n = Math.round(num(v) || 0);
      state.maxPerDay = n >= 1 && n <= 4 && n !== DEFAULTS.maxPerDay ? n : null;
    });
    reg("tphl", () => state.hl, (v) => { state.hl = v || null; });
    reg("tpt", () => state.tier, (v) => { state.tier = ["A", "B", "C"].includes(v) ? v : null; });
    reg("tpa", () => (state.anchor ? `${state.anchor.dose}-${state.anchor.pct}` : null),
      (v) => { state.anchor = parseAnchor(v); });
    reg("tpx", () => (state.skip.size ? [...state.skip].sort().join(LIST_SEP) : null),
      (v) => { state.skip = new Set(String(v || "").split(LIST_SEP).filter(Boolean)); });
  }

  return { get state() { return state; }, drug, render, hint, registerUrl };
}
