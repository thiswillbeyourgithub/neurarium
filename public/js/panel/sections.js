// The BETA receptor sections: effects (stored and derived), downstream release
// modulation, demographics, genetic variants and the work-up list, each a betaSection.

import { attachTip } from "./tooltip.js";
import { isWebUrl } from "../web-url.js";
import { extLink, btn, emptySection, heading, withSubtitle } from "./dom.js";
import { deriveReleaseChanges, transmitterVars } from "../release-modulation.js";
import { formatConditions, groupWorkup } from "../workup.js";
import { formatValue, groupExcretion } from "../excretion.js";
import { formatBioavailability } from "../bioavailability.js";
import { formatOccupancy, groupOccupancy } from "../occupancy.js";
import { speciesLabel } from "./pills.js";
import { formatEquivalent, formatStrength } from "../diazepam-equivalents.js";
import { formatDoseUnit, formatProducts, groupDoseUnits } from "../dose-units.js";
import { groupByVariant, variantsForDrug } from "../receptor-variants.js";
import { groupByMode } from "../receptor-effects.js";
import { EFFECT_GROUPINGS, groupPossibleEffects, loadEffectGrouping, saveEffectGrouping }
  from "../effect-grouping.js";
import { bindingKi } from "./format.js";
import { buildEffectSiteSwitch, filterBySite } from "../effect-site.js";

const { ofNoun, t } = window.__I18N__;

// Drug-level effect sections carrying an addon slot (section id -> slot).
const DRUG_EFFECT_SLOTS = { sleep: "drug.sleep" };

export function makeSections(P) {
  const {
    appendAddons, body, data, derivedActiveMetabolites, effectById, el, fmtKi, foodById, metaboliteContributors,
    nodePill, onEffectPick, onFoodPick, onTargetPick, resolveBase, sourceBackedPill, targetById,
    withOtherForms,
  } = P;
  // A drug section's `empty` line plus, when `has(form)` holds for another stereo form
  // of `drug`, the link to it (panel/other-forms.js).
  const otherFormsExtra = (drug, tourSec, has) => withOtherForms(drug, has, { tourSec }).extra;

  // receptor_effect (BETA) section heading: the label plus the same quiet "beta"
  // qualifier the Simulation section wears (.beta-tag, i18n sim.beta), then the
  // subtitle (withSubtitle) after the tag.
  const betaHeading = (key, sub, tag = "h3") => {
    const h = el(tag, tag === "h4" ? "panel-subsec-title" : null, t(key));
    h.appendChild(el("span", "beta-tag", t("sim.beta")));
    return withSubtitle(h, sub);
  };

  // The shell every list section of a panel shares (effects, release modulation,
  // demographics, variants, workup): a tour-anchored block, its heading (with the
  // quiet "beta" tag unless `beta: false`, and the `subKey` lead), its `hintKey` caption
  // (or, with no `subKey`, the hint itself as the lead), then either one list (`ul`)
  // or, `grouped`, one sub-heading + list per `group(label)` call (a label string, or
  // a ready heading node). `close()` appends the not-medical-advice style caveat
  // (`caveatKey`) after the content and mounts the section on the panel. `nested`
  // makes it an `<h4>` subsection (dom.js subSection's look) of a section the caller
  // builds: `close()` then returns it unmounted, for the caller to place, or, given a
  // `host` (implies `nested`), mounts it there (a drug section inside its parent).
  // `empty` (the panel's node kind): no data, so the section is its heading plus the
  // shared "no information" line (dom.js emptySection), no caption; `close()` mounts
  // it the same way and the list builders are never used; `extra` follows that line.
  const betaSection = (tourSec, headingKey, hintKey,
    { grouped = false, caveatKey = null, beta = true, cls = "info-effects", subKey = null,
      nested = false, empty = null, extra = null, host = null } = {}) => {
    if (host) nested = true;
    const mount = (sec) => {
      if (host) host.appendChild(sec);
      else if (!nested) body.appendChild(sec);
      return sec;
    };
    const sub = t(subKey || hintKey);
    const tag = nested ? "h4" : "h3";
    const head = beta ? betaHeading(headingKey, sub, tag)
      : heading(tag, t(headingKey), sub, nested ? "panel-subsec-title" : null);
    if (empty) {
      const sec = emptySection(head, empty, { tourSec, cls: `info-locations ${cls}`, extra });
      return { sec, close: () => mount(sec) };
    }
    const sec = el("div", `info-locations ${cls}${nested ? " panel-subsec" : ""}`);
    sec.dataset.tourSec = tourSec;
    sec.appendChild(head);
    if (subKey) sec.appendChild(el("p", "legend-caption", t(hintKey)));
    const ul = grouped ? null : sec.appendChild(el("ul"));
    const group = (label, headCls = "loc-group-label") => {
      sec.appendChild(typeof label === "string" ? el("h4", headCls, label) : label);
      return sec.appendChild(el("ul"));
    };
    const close = () => {
      if (caveatKey) sec.appendChild(el("p", "var-caveat", t(caveatKey)));
      return mount(sec);
    };
    return { sec, ul, group, close };
  };

  // One derived "via" chip on a drug panel: the binding (jumps to its target) plus
  // the pill of the receptor-level node it was joined with, and, when the readout
  // mixes compounds, the compound this binding is (`compound`, see
  // metaboliteContributors).
  const viaChip = (binding, node, compound = null) => {
    const tgt = targetById.get(binding.target);
    const chip = el("button", "eff-chip",
      `${binding.targetName} (${binding.actionLabel || binding.action})`);
    if (compound) chip.appendChild(el("span", "eff-from", compound));
    chip.type = "button";
    if (tgt && tgt.focusable) chip.addEventListener("click", () => onTargetPick(tgt));
    else chip.disabled = true;
    const wrap = el("span", "eff-via-item");
    wrap.appendChild(chip);
    if (node) wrap.appendChild(nodePill(node));
    return wrap;
  };

  // One derived drug-panel row: its conditional sentence (or a ready head node, the
  // effect panel's drug name), then one via chip each, labelled by `compoundOf`.
  const derivedRow = (text, via, compoundOf = null) => {
    const li = el("li", "eff-row");
    li.appendChild(typeof text === "string" ? el("span", "loc-name", text) : text);
    const box = el("span", "eff-via");
    for (const { binding, node } of via)
      box.appendChild(viaChip(binding, node, compoundOf && compoundOf(binding)));
    li.appendChild(box);
    return li;
  };

  // A row head that opens a panel: the effect panel from a receptor / drug panel's
  // effect row, a drug from the effect panel's drug list. A plain `.loc-name` when
  // `onClick` is null (an effect absent from the index cannot happen, but stays inert).
  const linkName = (text, onClick) => {
    const span = el("span", "loc-name", text);
    if (onClick) {
      span.classList.add("eff-link");
      span.addEventListener("click", onClick);
    }
    return span;
  };

  const effectLink = (effectId, text) => {
    const effect = effectById.get(effectId);
    return linkName(text, effect ? () => onEffectPick(effect) : null);
  };

  // A receptor / target panel's "Effects" section (BETA): one row per receptor_effect
  // node with its own pill, grouped under one heading per mode (Agonism, Antagonism,
  // ..., groupByMode). An owner with no effect but a recorded search (`unknown`,
  // {searched, corpora}) gets one row with the blue UNKNOWN pill naming that search;
  // with neither, the empty section. `kind`: "receptor" | "target" (its wording).
  const appendEffects = (rows, unknown, kind) => {
    const has = !!(rows && rows.length);
    const { sec, ul, close } = betaSection("effects", "effects.heading", "effects.hint",
      { grouped: has, subKey: "effects.headingSub", empty: has || unknown ? null : kind });
    if (!has && !unknown) return close();
    if (!has) {
      const li = el("li");
      li.appendChild(el("span", "loc-name", t("effects.unknown")));
      li.appendChild(sourceBackedPill("unknown", { unknown }));
      ul.appendChild(li);
      return close();
    }
    // The central / peripheral switch (js/effect-site.js) re-renders the groups in place.
    const box = el("div", "effect-site-box");
    const render = () => {
      box.textContent = "";
      const shown = filterBySite(rows);
      if (!shown.length) box.appendChild(el("p", "legend-caption", t("effects.siteEmpty")));
      for (const { rows: inMode } of groupByMode(shown, (e) => e.mode, data.meta.effectModes)) {
        box.appendChild(el("h4", "drug-cat", inMode[0].modeLabel));
        const list = box.appendChild(el("ul"));
        for (const e of inMode) {
          const li = el("li");
          li.appendChild(effectLink(e.effect, e.label));
          li.appendChild(nodePill(e));
          list.appendChild(li);
        }
      }
    };
    sec.append(buildEffectSiteSwitch(render).el, box);
    render();
    close();
  };

  // A derived drug readout whose via chips include an active metabolite's bindings:
  // the shared "several compounds" caution box goes above its list, and the returned
  // contributors label every chip by compound. Null (no box) when all are the drug's own.
  const mixedCompounds = (drug, sec, ul, via) => {
    const mix = metaboliteContributors(drug, via.map((v) => v.binding));
    if (mix) sec.insertBefore(derivedActiveMetabolites(drug, body, mix), ul);
    return mix;
  };

  // The drug's Ki at one binding, compact ("Ki 1.1 nM", the binding profile's
  // number), or null when unmeasured.
  const kiTag = (binding) => {
    const ki = bindingKi(binding);
    return Number.isFinite(ki) ? el("span", "eff-ki", `Ki ${fmtKi(ki)} nM`) : null;
  };

  // The drug panel's derived "Predicted effects (target-based)" (BETA): the drug's
  // directional bindings joined with the receptor_effect nodes of their targets, read
  // from the build-time effect index (data.possibleEffectsByDrug, see
  // tools/data_generators/effect_index.py). Never stored, and worded conditionally: one
  // "could cause" lead line says what acting on these receptors can cause, never that
  // this drug does. A segmented switch groups by effect (the default) or by receptor,
  // both ordered by the drug's Ki (js/effect-grouping.js), persisted via js/prefs.js.
  // Folded with the rest of the drug panel by its final foldSections.
  const appendPossibleEffects = (drug, host = null) => {
    const effectsOf = (d) => data.possibleEffectsByDrug.get(d.id) || [];
    const effects = effectsOf(drug);
    const { sec, ul, close } = betaSection("effects", "effects.drugHeading", "effects.drugHint",
      { subKey: "effects.drugHeadingSub", empty: effects.length ? null : "drug", host,
        extra: otherFormsExtra(drug, "effects", (d) => effectsOf(d).length) });
    if (!effects.length) return close();
    const mix = mixedCompounds(drug, sec, ul, effects.flatMap((e) => e.via));
    const compoundOf = mix && mix.compoundOf;
    const modeSwitch = el("div", "seg-switch");
    let curMode = loadEffectGrouping();
    sec.insertBefore(modeSwitch, ul);
    sec.insertBefore(buildEffectSiteSwitch(() => render(curMode)).el, ul);
    sec.insertBefore(el("p", "eff-lead", t("effects.couldCauseLead")), ul);
    const render = (mode) => {
      curMode = mode;
      ul.innerHTML = "";
      for (const seg of modeSwitch.children) seg.classList.toggle("active", seg.dataset.mode === mode);
      const shown = filterBySite(effects);
      if (!shown.length) ul.appendChild(el("li", "legend-caption", t("effects.siteEmpty")));
      for (const g of groupPossibleEffects(shown, mode, bindingKi)) {
        if (mode === "effect") {
          const li = derivedRow(effectLink(g.key, g.label), g.items, compoundOf);
          // The Ki sits right after each via chip (before its pill), items in order.
          [...li.querySelectorAll(".eff-via-item")].forEach((item, i) => {
            const tag = kiTag(g.items[i].binding);
            if (tag) item.insertBefore(tag, item.children[1] || null);
          });
          ul.appendChild(li);
          continue;
        }
        const li = el("li", "eff-row");
        const head = viaChip(g.key, null, compoundOf && compoundOf(g.key));
        const tag = kiTag(g.key);
        if (tag) head.appendChild(tag);
        li.appendChild(head);
        const box = el("span", "eff-via");
        for (const it of g.items) {
          const item = el("span", "eff-via-item");
          item.append(effectLink(it.effect, it.label), nodePill(it.node));
          box.appendChild(item);
        }
        li.appendChild(box);
        ul.appendChild(li);
      }
    };
    for (const mode of EFFECT_GROUPINGS) {
      const seg = btn("seg-btn", t(mode === "effect" ? "effects.byEffect" : "effects.byReceptor"));
      seg.dataset.mode = mode;
      seg.addEventListener("click", () => {
        saveEffectGrouping(mode);
        render(mode);
      });
      modeSwitch.appendChild(seg);
    }
    render(curMode);
    close();
  };

  // " in <structure>" for a release-modulation line, or "" when the node names none.
  const inStructure = (base) => (base
    ? t("relmod.inStructure", { structure: resolveBase(base)?.base_name
        || resolveBase(base)?.name || base })
    : "");

  // A receptor panel's "Release modulation" section (BETA): one row per
  // receptor_release_modulation node, "activating it decreases dopamine release"
  // + "heteroreceptor on GABA interneurons in VTA" with that node's own pill.
  const appendDownstream = (rows, kind) => {
    const has = !!(rows && rows.length);
    const { ul, close } = betaSection("downstream", "relmod.heading", "relmod.hint",
      { subKey: "relmod.headingSub", empty: has ? null : kind });
    if (!has) return close();
    for (const n of rows) {
      const li = el("li", "eff-row");
      li.appendChild(el("span", "loc-name", t(`relmod.activation.${n.effect}`,
        transmitterVars(n.transmitterLabel, ofNoun))));
      li.appendChild(nodePill(n));
      li.appendChild(el("span", "eff-mode eff-site", t("relmod.site",
        { kind: n.kindLabel, cell: n.cellLabel, where: inStructure(n.structure) })));
      ul.appendChild(li);
    }
    close();
  };

  // A receptor / target panel's "Age and sex differences" section (BETA): one row per
  // receptor_demographic node, a direction chip ("↓ Age") then the conditional
  // sentence ("reported to decline with age in Caudate nucleus") with that node's own
  // pill, and the paper's own magnitude wording under it when it states one.
  const appendDemographics = (rows, kind) => {
    const has = !!(rows && rows.length);
    const { ul, close } = betaSection("demographics", "demog.heading", "demog.hint",
      { subKey: "demog.headingSub", empty: has ? null : kind });
    if (!has) return close();
    for (const n of rows) {
      const li = el("li", "eff-row");
      li.appendChild(el("span", "demog-chip", `${n.glyph} ${n.factorLabel}`));
      li.appendChild(el("span", "loc-name", t(n.textKey, { where: inStructure(n.structure) })));
      li.appendChild(nodePill(n));
      if (n.magnitude) {
        li.appendChild(el("span", "eff-mode eff-site", t("demog.magnitude", { magnitude: n.magnitude })));
      }
      ul.appendChild(li);
    }
    close();
  };

  // One receptor_variant row: the evidence-level chip (its meaning on hover), the
  // conditional sentence, the node's pill (ClinPGx's per-genotype sentences on hover),
  // then a muted line with the phenotypes, the population and the ClinPGx link.
  // `prefix` names the variant when the row is not already under its heading.
  const variantRow = (row, prefix) => {
    const li = el("li", "var-row");
    li.appendChild(attachTip(el("span", "var-level",
      t("variant.level", { level: row.level, strength: row.strength })), row.levelLabel));
    const drugs = [...row.drugs.map((d) => d.name), ...row.drugNames].join(", ");
    const category = row.categories.join(", ");
    const text = drugs ? t("variant.assoc", { category, drugs })
      : t("variant.assocNoDrug", { category });
    li.appendChild(el("span", "loc-name",
      prefix ? t("variant.withVariant", { variant: prefix, text }) : text));
    li.appendChild(nodePill(row));
    const meta = el("span", "var-meta",
      [row.phenotypes.join(", "),
       row.population ? t("variant.population", { population: row.population }) : ""]
        .filter(Boolean).join(" · "));
    if (isWebUrl(row.url)) {
      const a = extLink(t("variant.link"), row.url);
      a.title = t("variant.linkTitle");
      if (meta.textContent) meta.appendChild(document.createTextNode(" · "));
      meta.appendChild(a);
    }
    li.appendChild(meta);
    return li;
  };

  // A receptor / target panel's "Pharmacogenomics" section (ClinPGx #20): the gene's
  // annotated variants, one sub-heading per variant, strongest level first, folded,
  // with the not-medical-advice caveat once at the end.
  const appendVariants = (rows, kind) => {
    const has = !!(rows && rows.length);
    const { group, close } = betaSection("variants", "variant.heading", "variant.hint",
      { beta: false, cls: "info-variants", grouped: true, caveatKey: "variant.caveat",
        subKey: "variant.headingSub", empty: has ? null : kind });
    if (!has) return close();
    for (const g of groupByVariant(rows)) {
      const ul = group(g.variant, "var-name");
      for (const row of g.rows) ul.appendChild(variantRow(row));
    }
    close();
  };

  // The drug panel's "Pharmacogenomic associations (ClinPGx)": every receptor_variant
  // node naming this drug, grouped under the target whose gene carries it (the
  // heading jumps to that target). A BETA subsection of the drug's Pharmacogenomics
  // section (views/drug.js), returned for the caller to place (the empty subsection
  // when none).
  const drugVariantsSubsection = (drug) => {
    const hits = variantsForDrug(drug.id, data.targets);
    const { group, close } = betaSection("variants", "variant.drugHeading", "variant.drugHint",
      { cls: "info-variants", grouped: true, caveatKey: "variant.caveat",
        subKey: "variant.drugHeadingSub", nested: true, empty: hits.length ? null : "drug",
        extra: otherFormsExtra(drug, "variants", (d) => variantsForDrug(d.id, data.targets).length) });
    if (!hits.length) return close();
    const byTarget = new Map();
    for (const { target, row } of hits) {
      if (!byTarget.has(target)) byTarget.set(target, []);
      byTarget.get(target).push(row);
    }
    for (const [target, rows] of byTarget) {
      const head = el("h4", "var-name");
      const chip = btn("var-target", target.name);
      if (target.focusable) chip.addEventListener("click", () => onTargetPick(target));
      else chip.disabled = true;
      head.appendChild(chip);
      const ul = group(head);
      for (const row of rows) ul.appendChild(variantRow(row, row.variant));
    }
    return close();
  };

  // The drug panel's derived "Presynaptic modulation" (BETA): its directional
  // bindings joined with the release-modulation nodes of their receptors
  // (js/release-modulation.js), an antagonist flipping the effect of activation and
  // affinity_only contributing nothing. Computed, never stored, worded conditionally.
  const appendReleaseChanges = (drug, host = null) => {
    const changesOf = (d) => deriveReleaseChanges(
      d.allBindings, (tid) => data.modulationByTarget.get(tid) || [], data.meta.effectModes);
    const changes = changesOf(drug);
    const { sec, ul, close } = betaSection("downstream", "relmod.drugHeading", "relmod.drugHint",
      { subKey: "relmod.headingSub", empty: changes.length ? null : "drug", host,
        extra: otherFormsExtra(drug, "downstream", (d) => changesOf(d).length) });
    if (!changes.length) return close();
    const mix = mixedCompounds(drug, sec, ul, changes.flatMap((c) => c.via));
    for (const c of changes) {
      ul.appendChild(derivedRow(t(`relmod.could.${c.direction}`,
        { ...transmitterVars(c.transmitterLabel, ofNoun), where: inStructure(c.structure) }),
        c.via, mix && mix.compoundOf));
    }
    close();
  };

  // One BETA drug-panel section over one list of the drug's nodes (work-up, excretion,
  // occupancy, dose units, each drug-level effect kind): anchored and iconed by
  // `section`, worded by the drug.<section>, ...Hint, ...Sub (and, `caveat`, ...Caveat)
  // keys; a greyed bar (plus the other stereo form's link) when the drug has none, else
  // one row per node (its `name`, an optional `note` after it, its pill), under
  // `groups(nodes)`' `{label, rows}` headings when given. `slot`: the section's addon
  // slot, drawn even when it has no row. `host`: the parent section it nests in (betaSection).
  const drugNodeSection = (drug, { section, nodesOf, groups = null, name,
    note = () => null, caveat = false, slot = null, host = null }) => {
    const has = (d) => nodesOf(d).length > 0;
    const key = `drug.${section}`;
    const { sec, ul, group, close } = betaSection(section, key, `${key}Hint`,
      { grouped: !!groups, subKey: `${key}Sub`, caveatKey: caveat ? `${key}Caveat` : null,
        empty: has(drug) ? null : "drug", extra: otherFormsExtra(drug, section, has), host });
    if (slot) appendAddons(sec, "drug", drug.id, slot);
    if (!has(drug)) return close();
    const rowOf = (n) => {
      const li = el("li", "eff-row");
      li.appendChild(el("span", "loc-name", name(n)));
      const extra = note(n);
      if (extra) li.appendChild(el("span", "workup-cond", extra));
      li.appendChild(nodePill(n));
      return li;
    };
    if (!groups) for (const n of nodesOf(drug)) ul.appendChild(rowOf(n));
    else {
      for (const g of groups(nodesOf(drug))) {
        const list = group(g.label);
        for (const n of g.rows) list.appendChild(rowOf(n));
      }
    }
    close();
  };
  const field = (f) => (d) => d[f] || [];

  // "Checks before and during treatment": the French label's work-up, grouped by
  // timing (the RCP sentence on each pill's hover). Neutral wording ("the French label
  // asks for") plus the not-medical-advice caveat: a label's checklist is a regulatory
  // text, not a care plan.
  const appendWorkup = (drug, host) => drugNodeSection(drug, {
    section: "workup", host, nodesOf: field("workup"), caveat: true,
    groups: (ns) => groupWorkup(ns).map((g) => ({ label: t(`drug.workup.${g.timing}`), rows: g.rows })),
    name: (n) => n.testLabel, note: (n) => formatConditions(n, t("drug.workupOnlyIf")),
  });
  // "Excretion": grouped by aspect (route, unchanged share, kidney handling, urine pH).
  const appendExcretion = (drug, host) => drugNodeSection(drug, {
    section: "excretion", host, nodesOf: field("excretion"),
    groups: (ns) => groupExcretion(ns, data.meta.excretionAspects), name: formatValue,
  });
  // "Bioavailability": one row per administration route ("Oral: 76.1%"), a route inferred
  // off the page rather than read in the sentence noted on its row.
  const appendBioavailability = (drug, host) => drugNodeSection(drug, {
    section: "bioavailability", host, nodesOf: field("bioavailability"), name: formatBioavailability,
    note: (n) => (n.routeFrame ? t("drug.bioavailabilityFrame") : null),
  });
  // "Brain target occupancy": one PET / SPECT figure per row, grouped by target; a
  // species-marked row notes the species its data come from, not measured in humans.
  const appendOccupancy = (drug, host) => drugNodeSection(drug, {
    section: "occupancy", host, nodesOf: field("occupancy"), groups: groupOccupancy,
    name: (n) => formatOccupancy(n, t("drug.occupancyAtDose")),
    note: (n) => (n.species && n.species !== "human"
      ? t("drug.occupancySpecies", { species: speciesLabel(n.species) }) : null),
  });
  // "Diazepam-equivalent dose": the dose each published table puts level with its own
  // reference dose of diazepam ("0.5 mg = 10 mg diazepam"), the comparable strength per
  // milligram after it (and the route first, when it is not the oral default).
  const appendDiazepamEquivalent = (drug, host) => drugNodeSection(drug, {
    section: "diazepamEquivalent", host, nodesOf: field("diazepamEquivalent"), caveat: true,
    name: (n) => formatEquivalent(n, (v) => t("drug.diazepamRow", v)),
    note: (n) => formatStrength(n, (v) => t("drug.diazepamPerMg", v),
                                n.route === "oral" ? null : n.routeLabel),
  });
  // "Dose units (France)": a strength a French oral product offers, grouped by unit,
  // the products offering it after the figure.
  const appendDoseUnits = (drug, host) => drugNodeSection(drug, {
    section: "doseUnits", host, nodesOf: field("doseUnits"), groups: groupDoseUnits,
    name: (n) => formatDoseUnit(n, t("drug.doseUnitsSplit")), note: formatProducts,
  });
  // One drug-level effect kind (meta drug_effect_kinds, e.g. "Seizure threshold"),
  // keyed by its `section`. A kind with `groups` (food interactions) lists its rows
  // under one heading per group in vocabulary order, the heading opening that group's
  // panel (the Foods section) when it has one: "Grapefruit juice" -> its drugs.
  const effectGroupHead = (k, id) => {
    const food = foodById.get(id);
    const head = el("h4", "loc-group-label");
    head.appendChild(linkName(k.groups[id], food ? () => onFoodPick(food) : null));
    return head;
  };
  const groupEffects = (k) => (nodes) => Object.keys(k.groups)
    .map((id) => ({ label: effectGroupHead(k, id), rows: nodes.filter((n) => n.group === id) }))
    .filter((g) => g.rows.length);
  const appendDrugEffects = (drug, k, host) => drugNodeSection(drug, {
    section: k.section, host, nodesOf: (d) => (d.effectNodes || {})[k.field] || [], caveat: true,
    slot: DRUG_EFFECT_SLOTS[k.section] || null, name: (n) => n.label,
    groups: Object.keys(k.groups || {}).length ? groupEffects(k) : null,
  });

  return {
    appendDemographics, appendExcretion, appendBioavailability, appendOccupancy, appendDiazepamEquivalent, appendDoseUnits, appendDrugEffects, appendDownstream, drugVariantsSubsection, appendEffects,
    appendPossibleEffects, appendReleaseChanges, appendVariants, appendWorkup,
    betaHeading, betaSection, derivedRow, effectLink, inStructure, linkName,
    variantRow, viaChip,
  };
}
