// The Drug view: one drug, its bindings and their effects, formulations, timing,
// metabolism, pharmacogenomics, history and reference material.

import { appendDrugHistory } from "../../drug-history.js";
import { appendPhyschemChips, hasPhyschem } from "../../physchem.js";
import { appendTdmChips, valueChip } from "../../tdm.js";
import { bindingKi, formatHalfLife } from "../format.js";
import { flashRow, btn, emptySection, heading, noDataText, panelSection, subSection } from "../dom.js";
import { pkInteractionsSection } from "../pk-interactions.js";
import { activeMetabolitesSubsection } from "../active-metabolites.js";
import { variantsForDrug } from "../../receptor-variants.js";
import { toneWeightOf } from "../../data.js";
import { loadFlag, saveFlag } from "../../prefs.js";
import { hasNonLinearPk } from "../../data/pk.js";

const { t } = window.__I18N__;

/** Whether the binding profile lists the active metabolites' own bindings too. */
const METABOLITE_BINDINGS_KEY = "neurarium.panelMetaboliteBindings";

/**
 * The binding profile's "Include / Exclude metabolites" picker.
 * @param {boolean} on  metabolites currently included
 * @param {(on: boolean) => void} onChange
 * @returns {HTMLElement}
 */
function metabolitePicker(on, onChange) {
  const label = document.createElement("label");
  label.className = "metab-pick";
  label.append(`${t("drug.metabBindings")} `);
  const select = document.createElement("select");
  for (const [value, key] of [["in", "drug.metabInclude"], ["out", "drug.metabExclude"]]) {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = t(key);
    opt.selected = (value === "in") === on;
    select.appendChild(opt);
  }
  select.addEventListener("change", () => onChange(select.value === "in"));
  label.appendChild(select);
  return label;
}


export function showDrug(P, drug, opts = {}) {
  const {
    addFactRow, appendAddons, appendLookupLink,
    appendPossibleEffects, appendReference, appendReleaseChanges, appendWorkup, appendExcretion, appendBioavailability, appendOccupancy, appendDiazepamEquivalent, appendDoseUnits, appendDrugEffects,
    bindingRow, body, clearBody, clinpgxSearchUrl, data, derivedActiveMetabolites,
    derivedAutoModulation, derivedBox, derivedJumpBox, directionArrow, drugById, drugNameLink,
    drugVariantsSubsection, el,
    enzymeById, enzymeRow, fmtTone, finishBody, metaboliteContributors, netTone,
    nodePill, onDrugPick,
    onEnzymePick, onImagePick, onProjectionGroupPick, onTargetPick, pgxSection,
    targetById, withOtherForms,
  } = P;
  // An empty section's options, plus the link to another stereo form filling it.
  const other = (has, opts) => withOtherForms(drug, has, opts);
  // A top-level section's panelSection opts, turned into its greyed bar (pointing at
  // a stereo form that has the data, see other-forms.js) when `has` fails for this drug.
  const emptyUnless = (has, opts) => (has(drug) ? opts : { ...opts, empty: "drug",
    extra: withOtherForms(drug, has, { tourSec: opts.key, icon: opts.icon }).extra || null });
  // A parent section's BETA subsections (panel/sections.js builders, each `(d, host)`),
  // built into a fragment the parent appends last. `of(d)` says whether any of them holds
  // data for drug `d`, so a parent filled only by them is not greyed (another stereo form
  // gets its own throwaway build, for the other-forms link).
  const childSections = (builders) => {
    const build = (d) => {
      const f = document.createDocumentFragment();
      for (const b of builders) b(d, f);
      return f;
    };
    const filled = (f) => [...f.children].some((s) => !s.classList.contains("panel-sec-empty"));
    const frag = build(drug);
    const mine = filled(frag);
    return { frag, of: (d) => (d === drug ? mine : filled(build(d))) };
  };
  // The drug-level effect kinds (meta drug_effect_kinds) placed by section id: food under
  // Pharmacokinetics, seizure threshold then sleep under Prescribing, and a kind this map
  // does not know at the end of Prescribing, so a new kind is never dropped.
  const effectKinds = data.meta.drugEffectKinds || [];
  const KIND_PARENTS = { food: "pk", seizure: "prescribing", sleep: "prescribing" };
  const kindSection = (section) => (d, f) => {
    for (const k of effectKinds) if (k.section === section) appendDrugEffects(d, k, f);
  };
  const unroutedKinds = (d, f) => {
    for (const k of effectKinds) if (!KIND_PARENTS[k.section]) appendDrugEffects(d, k, f);
  };
  clearBody("drug");
  body.appendChild(el("h2", "info-title", drug.label || drug.name));
  if (drug.category) body.appendChild(el("div", "info-group", drug.category));
  // This drug IS another drug's active metabolite (paliperidone = risperidone's
  // 9-hydroxy metabolite): say so up top, each parent a link, the claim carrying
  // the parent's sourced metabolite pill.
  if (drug.metaboliteOf && drug.metaboliteOf.length) {
    const p = el("p", "info-desc metab-of", `${t("drug.activeMetaboliteOf")} `);
    drug.metaboliteOf.forEach(({ parent, ...claim }, i) => {
      if (i) p.appendChild(document.createTextNode(", "));
      p.appendChild(drugNameLink(parent));
      p.appendChild(nodePill(claim));
    });
    body.appendChild(p);
  }

  // Combination drug: no PDSP Ki of its own (it is a mixture). Warn, and link to
  // each constituent we model as a standalone drug so its binding profile is one
  // click away; interactions between the constituents may exist.
  if (drug.combo && drug.combo.length) {
    const warn = el("div", "combo-warning");
    warn.appendChild(el("strong", null, t("drug.combo")));
    warn.appendChild(el("p", null, t("drug.comboNote")));
    const links = el("div", "combo-parts");
    drug.combo.forEach((c, i) => {
      if (i) links.appendChild(document.createTextNode(" · "));
      const linked = c.drugId && drugById.get(c.drugId);
      if (linked && linked.focusable) {
        const a = btn("combo-link", linked.displayName);
        a.addEventListener("click", () => onDrugPick(linked));
        links.appendChild(a);
      } else {
        links.appendChild(el("span", "combo-plain", c.name));
      }
    });
    // A salt's declared composition is its own graded node (drug_constituents);
    // a combo named after its parts states nothing to grade.
    const cc = drug.constituentsClaim;
    if (cc) {
      links.appendChild(document.createTextNode(" "));
      links.appendChild(nodePill(cc));
    }
    warn.appendChild(links);
    body.appendChild(warn);
  }

  // Addon slot: a caveat about the drug as a whole, above everything it does.
  // Below the combo warning, which is about what this row even IS.
  appendAddons(body, "drug", drug.id, "drug.top");

  // Vendored molecular-structure SVG (from Wikipedia, see tools/fetch_molecules.py).
  // It is black/grey line art on transparent; the .mol-structure CSS inverts it
  // to read as light strokes on the dark panel. Absent when no SVG was fetched.
  if (drug.structureImage) {
    const fig = el("figure", "mol-structure");
    const img = document.createElement("img");
    img.alt = t("drug.structureAlt", { name: drug.name });
    img.decoding = "async";
    img.title = t("image.zoomHint");
    // A failed molecule SVG degrades gracefully (drop the figure, no broken
    // icon) and opts out of the global error banner, exactly like the Wikipedia
    // illustrations: an absent diagram is not an app error to shout about.
    img.dataset.optional = "1";
    img.addEventListener("error", () => fig.remove());
    // Click to enlarge; the lightbox inverts it too so the line-art reads on
    // the dark backdrop, matching the panel's .mol-structure treatment.
    img.addEventListener("click", () =>
      onImagePick(img.currentSrc || img.src, img.alt, { invert: true }));
    img.src = drug.structureImage; // set src last, after error handler is wired
    fig.appendChild(img);
    body.appendChild(fig);
  }

  // Description (the drug's Wikipedia lead, baked + live-refreshed) then the
  // Wikipedia link below it, via the shared appendReference. A "sourced"
  // description is the WP lead (CC BY-SA); an "llm" one a mechanism synthesis.
  const { paragraph, wiki } = appendReference({
    url: drug.wikipedia, description: drug.description,
    descriptionProvenance: drug.descriptionProvenance,
    descriptionExtra: drug.descriptionProvenance === "sourced"
      ? t("info.descFromWikipedia") : "",
  });
  // External drug-database lookup links beside the reference. Each is a
  // search-by-name link (it always lands on a results page), a convenience
  // lookup rather than a source for a specific claim, so none carries a
  // provenance pill; all are only linked (navigated to), never fetched, so the
  // CSP is unaffected. Vidal (the French database) shows only in French; the
  // EMA (Europe) and the US FDA show regardless of locale. ANSM is intentionally
  // absent: its ecodex search has no URL-addressable form to deep-link.
  if (wiki) {
    const addLookup = (labelKey, href, titleKey) =>
      appendLookupLink(wiki, labelKey, href, titleKey);
    const q = encodeURIComponent(drug.name);
    // Order: the two regulators first (EMA, FDA), then ClinPGx, then the
    // consumer-facing Drugs.com, so the list runs from the most authoritative
    // to the most readable.
    addLookup(
      "info.ema",
      "https://www.ema.europa.eu/en/search?search_api_fulltext=" + q,
      "info.emaTitle");
    addLookup(
      "info.fda",
      "https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm"
        + "?event=BasicSearch.process&searchTerm=" + q,
      "info.fdaTitle");
    addLookup("info.clinpgx", clinpgxSearchUrl(drug.name), "info.clinpgxTitle");
    // Drugs.com search by name. A search link (always lands on the drug),
    // chosen over a direct /monograph/<name>.html so it never 404s for a drug
    // whose monograph slug differs (combos especially); shown regardless of
    // locale.
    addLookup(
      "info.drugscom",
      "https://www.drugs.com/search.php?searchterm="
        + encodeURIComponent(drug.name.toLowerCase()),
      "info.drugscomTitle");
    if (window.__I18N__.lang === "fr") {
      addLookup(
        "info.vidal",
        "https://www.vidal.fr/recherche/substances.html?query="
          + encodeURIComponent(drug.name.toLowerCase()),
        "info.vidalTitle");
    }
  }

  // The reference row itself (the Wikipedia link + the external-database
  // lookups) is its own tour anchor, so a step can point at "links to reputable
  // sources to read more" distinctly from the description that sits above it.
  if (wiki) wiki.dataset.tourSec = "links";
  // Group the description + Wikipedia link (+ lookups) under one anchor so the
  // guided tour can spotlight the "what it is" section; the live lead lands
  // inside it too (inserted above the link). No-op when there is no wiki wrap.
  if (wiki && wiki.parentNode) {
    const introWrap = el("div", "info-intro");
    introWrap.dataset.tourSec = "wiki";
    wiki.parentNode.insertBefore(introWrap, paragraph || wiki);
    if (paragraph) introWrap.appendChild(paragraph);
    introWrap.appendChild(wiki);
  }

  // Commercial brand names, each its own graded node (Stahl backs na, Wikipedia
  // eu/fr; the region tag is never shown). Listed on one wrapping row, sorted
  // alphabetically (locale-aware, case-insensitive), each brand a chip holding its
  // own provenance pill, so no node is left unbadged and the pill reads as that
  // brand's. A brand sold as one formulation (Seroquel XR) is listed under it in the
  // Pharmacokinetics table instead (see below), so this row keeps the molecule's.
  const brandRow = (brands) => {
    const row = el("div", "brand-row");
    const collator = new Intl.Collator(window.__I18N__.lang, { sensitivity: "base", numeric: true });
    for (const b of [...brands].sort((x, y) => collator.compare(x.name, y.name))) {
      const chip = el("span", "brand-chip");
      chip.appendChild(el("span", "bind-target", b.name));
      // A brand's grade is its top-region source's (the one the row keeps).
      chip.appendChild(nodePill({ ...b, provenance: b.sources && b.sources.length ? b.sources[0].provenance : null }));
      row.appendChild(chip);
    }
    return row;
  };
  // Identification: the class and NbN nomenclature, the regulatory history (first
  // approval + years since, withdrawals) and the brands, i.e. what the drug is as a
  // named, marketed product rather than as a molecule.
  const admin = panelSection(t("drug.admin"), t("drug.adminSub"),
    { icon: "identity", cls: "info-bindings info-admin" });
  // Classification facts: the coarse class(es) and the NbN nomenclature line.
  // Both are clickable: each runs a search (class:"..." / nbn:"...") that filters
  // to the matching drugs, so you can pivot from one drug to its whole class. The
  // class list shows one clickable chip per category.
  const facts = el("div", "info-facts");
  facts.dataset.tourSec = "facts"; // guided-tour section anchor
  // The class classification is its own node: pill it (its own grade, or the
  // verbatim quote when category_sources exist), so the claim "this drug is an
  // SSRI/..." carries its provenance beside the value like every other node.
  const catPill = nodePill({ provenance: drug.categoryProvenance, sources: drug.categorySources });
  addFactRow(facts, t("drug.class"), null, null, {
    links: drug.categoryLabels.map((label) => ({
      text: label,
      query: `class:"${label}"`,
    })),
    pill: catPill,
  });
  if (drug.nbn) {
    // The NbN line is quote-sourced from Stahl; show its provenance pill
    // (with the verbatim quote in the tooltip) beside the clickable value. If a
    // drug ever carries an NbN value with no source, still show a pill (its
    // grade, else the red NOSOURCE pill) so the node is never left unbadged.
    const nbnPill = nodePill({ provenance: drug.nbnProvenance, sources: drug.nbnSources });
    addFactRow(facts, t("drug.nomenclature"), null, null, {
      links: [{ text: drug.nbn, query: `nbn:"${drug.nbn}"` }],
      pill: nbnPill,
      // A newer drug with no formal NbN carries Stahl's drug-class descriptor
      // instead; flag it so the value isn't misread as an official NbN.
      note: drug.nbnNonstandard ? t("drug.nbnNonstandard") : null,
    });
  }
  appendDrugHistory(facts, drug,
    { addFactRow, nodePill, t, lang: window.__I18N__.lang });
  if (facts.childElementCount) admin.appendChild(facts);
  const moleculeBrands = (drug.brandsOrdered || []).filter((b) => !b.release);
  if (moleculeBrands.length) {
    const brandsEl = el("div", "info-brands");
    brandsEl.dataset.tourSec = "brands"; // guided-tour section anchor
    brandsEl.appendChild(heading("h4", t("drug.brands"), t("drug.brandsSub")));
    brandsEl.appendChild(brandRow(moleculeBrands));
    admin.appendChild(brandsEl);
  } else if (!(drug.brandsOrdered || []).length) {
    // No brand at all (a formulation's own brands, listed under Pharmacokinetics,
    // count: the row is then simply not repeated here).
    admin.appendChild(emptySection(heading("h4", t("drug.brands"), t("drug.brandsSub")), "drug",
      other((d) => (d.brandsOrdered || []).length, { tourSec: "brands", cls: "info-brands" })));
  }
  if (admin.childElementCount > 1) body.appendChild(admin);

  // Does the Metabolism section below carry a non-linear-kinetics admonition?
  // A single T½ is only meaningful when clearance is a straight line, so a drug
  // that changes its own clearance makes the number above misleading on its own.
  // The admonition is written down there (it needs the enzyme rows to make sense),
  // so the chip gets a warning that points at it rather than a second copy of it.
  // Either form counts: the authored addon (a mechanism a source attests) or, in
  // its absence, the derived autoModulation flag, exactly the fallback the section
  // itself uses. Gated on the section actually rendering, or the warning would
  // promise a place to jump to that is not there.
  const nonLinearPk = hasNonLinearPk(drug, data.addonsBySlot);

  // The two per-drug durations, each its own sourced node, placed between brands
  // and the binding list and formatted to days/hours/minutes. They share one
  // section because they are the two ends of one curve (the peak is when the
  // drug arrives, the T½ how long it takes to leave), which is also how
  // js/sim-model.js reads them; either may be missing on its own. The blood
  // levels the AGNP guideline monitors (therapeutic range, alert level) close
  // the block: they are where on that curve the concentration should sit.
  const forms = drug.formulations || [];
  const hasForms = (d) => (d.formulations || []).length;
  const hasPkTiming = (d) => d.halfLife || d.tmax || d.therapeuticRange || d.alertLevel
    || hasForms(d) || hasPhyschem(d);
  // Its BETA subsections, after the timing and brain-entry blocks: how much reaches the
  // blood, what food does to that, and how the drug leaves.
  const pkKids = childSections([appendBioavailability, kindSection("food"), appendExcretion]);
  const hasPk = (d) => hasPkTiming(d) || pkKids.of(d);
  const hlEl = panelSection(t("drug.pkTiming"), t("drug.pkTimingSub"),
    emptyUnless(hasPk, { icon: "pk", cls: "info-bindings info-halflife" }));
  if (!hasPk(drug)) {
    body.appendChild(hlEl);
  } else {
    const chipHelpers = { el, nodePill, t,
                          lang: window.__I18N__.lang };
    if (drug.tmax) {
      hlEl.appendChild(valueChip(chipHelpers, {
        label: t("drug.tmax"), tip: t("drug.tmaxTip"),
        value: formatHalfLife(drug.tmax),
        provenance: drug.tmaxProvenance, sources: drug.tmaxSources,
        uncertainty: drug.tmax.uncertainty }));
    }
    if (drug.halfLife) {
      const chip = valueChip(chipHelpers, {
        label: t("drug.halfLife"), value: formatHalfLife(drug.halfLife),
        provenance: drug.halfLifeProvenance, sources: drug.halfLifeSources,
        uncertainty: drug.halfLife.uncertainty });
      hlEl.appendChild(chip);
    }
    // The caveats on these numbers, each jumping to where it is spelled out: the
    // active metabolites (their own T½ and bindings) and a clearance that does not
    // scale with dose (the T½ above then only holds near one dose).
    const metabNames = (drug.metabolites || []).map((m) => m.name);
    if (metabNames.length) {
      hlEl.appendChild(derivedJumpBox("caution", t("drug.metabolites"),
        t("drug.activeMetabPk", { names: metabNames.join(", ") }), t("drug.activeMetabSee"),
        body, '[data-tour-sec="metabolites"]'));
    }
    if (nonLinearPk) {
      hlEl.appendChild(derivedJumpBox("caution", t("drug.nonLinearPkTitle"),
        t("drug.nonLinearPk"), t("drug.nonLinearPkSee"), body, '[data-tour-sec="metabolism"]'));
    }
    // Addon slot: a caveat about what these two numbers measure (a serum
    // half-life the brain does not follow), right under the chips it qualifies.
    appendTdmChips(hlEl, drug, chipHelpers);
    appendAddons(hlEl, "drug", drug.id, "drug.timing");
    // Per-formulation list: what a source ties to ONE product (its release
    // type, a pill on the claim that it exists), under the molecule-level values
    // above, which no source tied to a product.
    if (forms.length) {
      const wrap = el("div", "formulations");
      wrap.appendChild(heading("h4", t("drug.formulations"), t("drug.formulationsSub")));
      for (const f of forms) {
        // One line per formulation: "Release: Brand Brand" (the release pill is
        // the claim that the product exists), then its Tmax / T½, wrapping only
        // on overflow.
        const row = el("div", "form-row");
        const head = el("div", "form-head");
        // The pill rides inside the release name, so the row's wide gap
        // only separates whole items (each chip already ends in its pill).
        const release = el("span", "form-release", `${f.label} `);
        release.appendChild(nodePill({ provenance: f.releaseProvenance, sources: f.releaseSources }));
        if (f.brands.length) release.appendChild(document.createTextNode(":"));
        head.appendChild(release);
        if (f.brands.length) head.appendChild(brandRow(f.brands)).classList.add("form-brands");
        if (f.tmax) {
          head.appendChild(valueChip(chipHelpers, {
            label: t("drug.tmax"), tip: t("drug.tmaxTip"),
            value: formatHalfLife(f.tmax),
            provenance: f.tmaxProvenance, sources: f.tmaxSources,
            uncertainty: f.tmax.uncertainty }));
        }
        if (f.halfLife) {
          head.appendChild(valueChip(chipHelpers, {
            label: t("drug.halfLife"), value: formatHalfLife(f.halfLife),
            provenance: f.halfLifeProvenance, sources: f.halfLifeSources,
            uncertainty: f.halfLife.uncertainty }));
        }
        row.appendChild(head);
        wrap.appendChild(row);
      }
      hlEl.appendChild(wrap);
    } else {
      hlEl.appendChild(emptySection(heading("h4", t("drug.formulations"), t("drug.formulationsSub")),
        "drug", other(hasForms, { cls: "formulations" })));
    }
    // CNS penetration: the computed lipophilicity and polar surface (PubChem) beside the
    // curated blood-brain-barrier label (B3DB), each its own node. A subsection, since
    // the timing above says when the drug peaks and how long it stays, this whether
    // and how easily it reaches the brain at all.
    if (hasPhyschem(drug)) {
      const pc = subSection(t("drug.physchem"), "info-physchem", t("drug.physchemSub"));
      appendPhyschemChips(pc.appendChild(el("div", "pk-chips")), drug, chipHelpers);
      hlEl.appendChild(pc);
    } else {
      hlEl.appendChild(emptySection(heading("h4", t("drug.physchem"), t("drug.physchemSub")),
        "drug", other(hasPhyschem, { cls: "info-physchem" })));
    }
    hlEl.appendChild(pkKids.frag);
    body.appendChild(hlEl);
  }

  // (Ki ranking uses the shared bindingKi helper.)

  // What it binds: one row per target, coloured by the action's net effect.
  // Its BETA subsections, after the bindings and the tone read off them: what the
  // bindings may do, the release changes they imply, and the measured brain occupancy.
  const hasActs = (d) => d.prodrug || d.allBindings.length;
  const pdKids = childSections([appendPossibleEffects, appendReleaseChanges, appendOccupancy]);
  const hasPd = (d) => hasActs(d) || pdKids.of(d);
  const acts = panelSection(t("drug.actsOn"), t("drug.actsOnSub"),
    emptyUnless(hasPd, { key: "bindings", cls: "info-bindings" }));
  if (!hasPd(drug)) body.appendChild(acts);
  // A prodrug's own graded claim (kind drug_prodrug): it binds nothing itself, so
  // every row below is borrowed from its active metabolite ("via ...").
  if (drug.prodrug) {
    const p = el("p", "info-desc", `${t("drug.prodrug")} `);
    p.title = t("drug.prodrugTip");
    p.appendChild(nodePill(drug.prodrug));
    acts.appendChild(p);
  }
  // The active metabolites' own bindings are rows of this list too (metaboliteBindings,
  // empty for a prodrug, which took them as its own), so a target both compounds bind
  // shows once per compound. A picker on top hides them (a lasting choice, js/prefs.js);
  // included, the shared "several compounds" box, and each row names its compound.
  const lent = drug.metaboliteBindings.length > 0;
  let withMetabolites = lent ? loadFlag(METABOLITE_BINDINGS_KEY, true) : false;
  if (lent) acts.appendChild(metabolitePicker(withMetabolites, (on) => {
    withMetabolites = on;
    saveFlag(METABOLITE_BINDINGS_KEY, on);
    paintBindings();
  }));
  const listHost = acts.appendChild(el("div", "bind-list"));
  const paintBindings = () => {
    listHost.replaceChildren();
    const shown = withMetabolites ? drug.allBindings : drug.bindings;
    const mix = metaboliteContributors(drug, shown);
    if (mix) listHost.appendChild(derivedActiveMetabolites(drug, body, mix));
    if (!shown.length) {
      // A prodrug (its own claim above), or a drug only its BETA subsections fill.
      listHost.appendChild(el("p", "panel-sec-none", noDataText(t("drug.bindingsWhat"), "drug")));
      return;
    }
    const ul = el("ul");
    // Parent rows first, then each metabolite's, the order the tone terms use; within
    // each, strongest affinity first (representative Ki ascending, no measured Ki
    // last). Sorted copies, so the authored arrays stay untouched; a stable sort
    // keeps the authored order within each tier.
    const byKi = (list) => [...list].sort((a, b) => bindingKi(a) - bindingKi(b));
    for (const b of [...byKi(drug.bindings), ...(withMetabolites ? byKi(drug.metaboliteBindings) : [])]) {
      // If this binding's target is browsable on its own (in the merged
      // "Receptors & targets" list and focusable), make the row jump to it.
      const tgt = targetById.get(b.target);
      const onActivate = tgt && tgt.focusable
        ? () => onTargetPick(tgt) : null;
      const row = bindingRow(b, drug, b.targetName, onActivate, mix && mix.compoundOf(b));
      // Guided-tour hook: the drug's own target row (a metabolite may share the target).
      if (!b.fromMetabolite) row.dataset.tourId = `ixtarget:${b.target}`;
      ul.appendChild(row);
    }
    listHost.appendChild(ul);
  };
  paintBindings();

  // No standalone drug-level "Source(s)" block: the Stahl citation that backs
  // the drug is shown per-binding (each binding's pill above), so a source
  // always refers to a specific binding node rather than "the whole drug".

  // Net neurotransmission (estimate), the binding profile's last subsection, since it
  // is read off the bindings above: the ascending systems this drug's flow
  // overlay lights (drug.flowKinds, from meta.system_flow_kinds). A *derived*
  // inference from the drug's *tone-setter* bindings only (a reuptake/enzyme/
  // vesicle target or a presynaptic autoreceptor, see js/data.js toneBySystem):
  // each row shows the signed sum (up arrow = raises the tone, down arrow = lowers
  // it), jumps to that projection group, and lists the per-binding arithmetic with
  // each binding's own pill, so the value is traceable. A system the drug engages
  // only through a POSTSYNAPTIC receptor (drug.contextKinds, e.g. an H1 / 5-HT2
  // blocker) gets a "no tone change" row after them: its pathways light statically
  // in the 3D view (dimmed, no beads), and the row says why it carries no value.
  const groupsByKey = data.projectionGroupsByKey;
  const projColors = data.meta.projectionColors || {};
  const flowKinds = drug.flowKinds || [];
  const contextKinds = drug.contextKinds || [];
  if ((flowKinds.length || contextKinds.length) && groupsByKey) {
    const proj = subSection(t("drug.tone"), "info-connections info-tone", t("drug.toneSub"));
    const warn = derivedBox("caution", t("drug.toneWarnTitle"));
    warn.appendChild(el("p", "addon-text", t("drug.toneWarn")));
    proj.appendChild(warn);
    proj.appendChild(el("p", "legend-caption", t("drug.toneHow", {
      none: fmtTone(toneWeightOf(null)).slice(1),
      auto: fmtTone((data.meta.toneFactors || {}).autoreceptor ?? 1).slice(1) })));
    // The tone sums the active metabolites' tone-setters too (allBindings): when one
    // contributes, the shared "several compounds" box, and each term names its compound.
    const mix = metaboliteContributors(drug,
      flowKinds.flatMap((kind) => drug.flowSystems[kind].terms));
    if (mix) proj.appendChild(derivedActiveMetabolites(drug, body, mix));
    const ul = el("ul");
    for (const kind of flowKinds) {
      const group = groupsByKey.get(`kind:${kind}`);
      if (!group) continue;
      const flow = drug.flowSystems[kind];
      const li = el("li", "clickable");
      li.title = group.name;
      li.appendChild(directionArrow(projColors[kind] || "#fff",
        flow.direction < 0 ? "down" : "up",
        (data.meta.kindLabels && data.meta.kindLabels[kind]) || kind));
      li.appendChild(el("span", "conn-label", group.name));
      li.appendChild(el("span", "tone-value", fmtTone(netTone(drug, kind))));
      li.addEventListener("click", () => onProjectionGroupPick(group));
      ul.appendChild(li);
      // The arithmetic behind the value: one line per tone-setting binding, each
      // with its own source pill, clickable to its target like a target row.
      const terms = el("li", "tone-terms");
      for (const b of flow.terms) {
        const row = el("div", "tone-term");
        row.appendChild(el("span", "tone-term-target", b.targetName));
        if (mix) row.appendChild(el("span", "eff-from", mix.compoundOf(b)));
        row.appendChild(el("span", "tone-term-rule", t(`tone.rule.${b.toneRule}`)));
        // "+1 × 0.50 × 0.43 = +0.21": sign, bucket factor (shown only when not 1),
        // Ki weight; the same product toneBySystem sums.
        const factor = b.toneFactor ?? 1;
        const mag = (v) => fmtTone(v).slice(1);
        row.appendChild(el("span", "tone-term-math",
          `${b.toneSign > 0 ? "+1" : "−1"}${factor !== 1 ? ` × ${mag(factor)}` : ""} × ${mag(b.toneWeight)}`
          + ` = ${fmtTone(b.toneSign * factor * b.toneWeight)}`));
        row.appendChild(nodePill(b));
        const tgt = targetById.get(b.target);
        if (tgt && tgt.focusable) {
          row.classList.add("clickable");
          row.addEventListener("click", (e) => {
            if (e.target.closest(".help-icon")) return;
            onTargetPick(tgt);
          });
        }
        terms.appendChild(row);
      }
      ul.appendChild(terms);
    }
    // Neutral swatch, no direction arrow: blocking a postsynaptic receptor makes NO
    // tone claim. Excludes any system already flowing (a tone-setter row above).
    for (const kind of contextKinds) {
      const group = groupsByKey.get(`kind:${kind}`);
      if (!group) continue;
      const li = el("li", "clickable tone-context");
      li.title = group.name;
      const sw = el("span", "swatch line");
      sw.style.background = projColors[kind] || "#fff";
      li.appendChild(sw);
      li.appendChild(el("span", "conn-label", group.name));
      li.appendChild(el("span", "tone-value", t("drug.toneNone")));
      li.addEventListener("click", () => onProjectionGroupPick(group));
      ul.appendChild(li);
      ul.appendChild(el("li", "tone-terms", t("drug.toneNoneWhy")));
    }
    proj.appendChild(ul);
    acts.appendChild(proj);
  } else if (drug.prodrug || drug.allBindings.length) {
    acts.appendChild(emptySection(heading("h4", t("drug.tone"), t("drug.toneSub")), "drug",
      other((d) => (d.flowKinds || []).length || (d.contextKinds || []).length,
        { cls: "info-connections info-tone" })));
  }
  if (hasPd(drug)) {
    acts.appendChild(pdKids.frag);
    body.appendChild(acts);
  }

  // Metabolism: pharmacokinetics has no anatomy, so it sits AFTER the sections that
  // do (Pharmacodynamics); only Pharmacogenomics and Prescribing
  // follow it. Its active metabolites first (what the drug turns into), then the
  // enzymes that clear it or whose activity it changes, and the drug -> drug
  // interactions those roles imply.
  const metab = activeMetabolitesSubsection(P, drug, opts);
  const enzymesOf = (d) => Boolean(d.enzymes && d.enzymes.length);
  const metabolitesOf = (d) => Boolean(d.metabolites && d.metabolites.length);
  const hasEnzymes = enzymesOf(drug);
  // The drug's own metab.sec decides, not metabolitesOf (an inactive-only list renders none).
  const hasMetab = (d) => (d === drug ? Boolean(metab.sec) : metabolitesOf(d)) || enzymesOf(d);
  const metabWrap = panelSection(t("drug.metabolism"), t("drug.metabolismSub"),
    emptyUnless(hasMetab, { key: "metabolism", cls: "info-bindings" }));
  if (!hasMetab(drug)) {
    body.appendChild(metabWrap);
  } else {
    // Each half its own subsection, the missing one as the shared empty line, so
    // the enzyme rows never read as part of the metabolites above.
    const subHead = (key) => heading("h4", t(key), t(`${key}Sub`), "panel-subsec-title");
    metabWrap.appendChild(metab.sec || emptySection(subHead("drug.metabolites"), "drug",
      other(metabolitesOf, { tourSec: "metabolites", cls: "info-metabolites" })));
    const enzWrap = metabWrap.appendChild(hasEnzymes
      ? subSection(t("drug.metabEnzymes"), "info-enzymes", t("drug.metabEnzymesSub"))
      : emptySection(subHead("drug.metabEnzymes"), "drug", other(enzymesOf, { cls: "info-enzymes" })));
    if (hasEnzymes) {
      enzWrap.appendChild(el("p", "legend-caption", t("drug.metabolismHint")));
      // Where to go read the pharmacokinetic pathways themselves: the enzyme rows
      // below say *which* isoform, ClinPGx draws the route. A lookup link like the
      // ones beside the reference, so it carries no provenance pill.
      const pathRow = el("div", "info-wiki");
      pathRow.appendChild(el("span", null, t("info.pathways")));
      appendLookupLink(pathRow, "info.clinpgx",
        clinpgxSearchUrl(drug.name, "Pathway"), "info.clinpgxPathwaysTitle");
      enzWrap.appendChild(pathRow);
      // Addon slot: the coverage caveat on the list below (a union of the routes
      // some corpus names, never all of them). Anchored on the SECTION rather than
      // on this drug, since the claim holds for every drug at once; read before the
      // rows (folded to its title, so it does not push them down).
      appendAddons(enzWrap, "section", "metabolism", "section.metabolism");
      // Addon slot: a caveat about how this drug is cleared, which the per-isoform
      // rows below cannot state (a row gives a role, never a curve). Above the
      // first enzyme so it is read before them, not as a footnote after.
      // An authored addon states a mechanism a source attests; failing one, the
      // same slot takes the derived flag off the enzyme rows below.
      if (!appendAddons(enzWrap, "drug", drug.id, "drug.metabolism")) {
        const derived = derivedAutoModulation(drug);
        if (derived) enzWrap.appendChild(derived);
      }
      // One heading per role ("Substrate of", then what it does to others), the
      // isoforms indented under it, each carrying its role pill and, when a source
      // qualifies it, its strength + pill (strength is per (enzyme, role), so it
      // stays on the isoform's line rather than on the heading).
      const roleOrder = ["substrate", "inhibitor", "inducer"];
      const byRole = new Map();
      for (const row of drug.enzymes) {
        if (!byRole.has(row.role)) byRole.set(row.role, []);
        byRole.get(row.role).push(row);
      }
      // opts.highlightEnzymes: arrived from another drug's interaction row, so land
      // on the isoform the two share instead of making the reader find it.
      const wanted = new Set(opts.highlightEnzymes || []);
      let flashEnz = null;
      const roles = [...roleOrder.filter((r) => byRole.has(r)),
        ...[...byRole.keys()].filter((r) => !roleOrder.includes(r))];
      for (const role of roles) {
        const group = byRole.get(role).sort((a, b) => a.label.localeCompare(b.label));
        enzWrap.appendChild(el("h4", "enz-role", group[0].roleHeading));
        const enzUl = el("ul", "enz-role-list");
        for (const row of group) {
          const enz = enzymeById.get(row.enzyme);
          const li = enzymeRow(row, row.label, enz ? () => onEnzymePick(enz) : null);
          if (!flashEnz && wanted.has(row.enzyme)) flashEnz = li;
          enzUl.appendChild(li);
        }
        enzWrap.appendChild(enzUl);
      }
      flashRow(flashEnz);
    }
    // Pharmacokinetic interactions (panel/pk-interactions.js), last: the drug -> drug
    // edges the enzyme roles above imply.
    // Absent only without enzymes, whose own empty line already says so.
    if (hasEnzymes) metabWrap.appendChild(pkInteractionsSection(P, drug));
    body.appendChild(metabWrap);
    // Arrived from a metabolite's receptor row: bring it into view and flash it, so
    // the user sees why the parent drug opened.
    flashRow(metab.flash);
  }
  // Pharmacogenomics, right under Metabolism: how genes change dosing (CPIC, corpus
  // #15: what a clearance speed means for THIS prescription, read against the
  // isoforms just above) and response (ClinPGx #20, the one BETA subsection, so it
  // wears its own tag). Omitted when the drug has neither.
  const pgx = pgxSection(drug);
  const variants = drugVariantsSubsection(drug); // its empty subsection when none
  const pgxOf = (d) => (d.pgx || []).length;
  // The drug's own built pieces decide (pgxSection may render nothing for listed rows).
  const hasPgxOrVariants = (d) => (d === drug
    ? Boolean(pgx) || !variants.classList.contains("panel-sec-empty")
    : pgxOf(d) || variantsForDrug(d.id, data.targets).length);
  const pgxWrap = panelSection(t("drug.pharmacogenomics"), t("drug.pharmacogenomicsSub"),
    emptyUnless(hasPgxOrVariants, { key: "pharmacogenomics", cls: "info-bindings" }));
  if (!hasPgxOrVariants(drug)) {
    body.appendChild(pgxWrap);
  } else {
    pgxWrap.appendChild(pgx || emptySection(heading("h4", t("drug.pgx"), t("drug.pgxSub"),
      "panel-subsec-title"), "drug", other(pgxOf, { tourSec: "pgx", cls: "info-pgx" })));
    pgxWrap.appendChild(variants);
    body.appendChild(pgxWrap);
  }
  // Prescribing, last: what a prescriber reads off the label and the literature before
  // and during treatment (the doses France sells, the checks, seizure risk, sleep), all
  // BETA subsections, so the section itself only exists through them.
  const rxKids = childSections([appendDoseUnits, appendDiazepamEquivalent, appendWorkup,
    kindSection("seizure"),
    kindSection("sleep"), unroutedKinds]);
  const rxWrap = panelSection(t("drug.prescribing"), t("drug.prescribingSub"),
    emptyUnless(rxKids.of, { key: "prescribing", cls: "info-bindings" }));
  if (rxKids.of(drug)) rxWrap.appendChild(rxKids.frag);
  body.appendChild(rxWrap);
  // Every headed section starts collapsed (a drug panel is long). Arrived from another
  // stereo form's empty section (panel/other-forms.js): open and flash the section
  // that answers it.
  finishBody({ section: opts.highlightSection });
}
