// The Functional area view (BETA): one Brodmann area, its Wikipedia picture and lead,
// and the modeled structures it lies in.

import { stripSide } from "../../util.js";
import { panelSection } from "../dom.js";

const { t } = window.__I18N__;

/**
 * The clickable list of the modeled structures behind `ids` (sided ids folded to one
 * row per base), shared by the area and network views.
 */
export function structureList(P, ids) {
  const { data, locationList } = P;
  const seen = new Set();
  const names = [];
  const bases = [];
  for (const id of ids) {
    const base = stripSide(id);
    if (seen.has(base)) continue;
    seen.add(base);
    const s = data.byId.get(id);
    names.push(s ? s.base_name : base);
    bases.push(base);
  }
  return locationList(names, bases);
}

/**
 * The "structures" section the area, network, circuit and collective panels share: the
 * clickable structureList of `ids` under `title` + `lead`, an optional `note` paragraph
 * first, or the standard empty bar (`kind` = the panel's node kind) when `ids` is empty.
 * @param {object} P  the panel context
 * @param {string} title @param {string} lead @param {string[]} ids
 * @param {{kind: string, key?: string, icon?: ?string, note?: ?string}} opts
 * @returns {HTMLDivElement}
 */
export function structuresSection(P, title, lead, ids, { kind, key = "structures", icon = null, note = null }) {
  if (!ids.length) return panelSection(title, lead, { key, icon, empty: kind });
  const sec = panelSection(title, lead, { key, icon, cls: "info-locations" });
  if (note) sec.appendChild(P.el("p", "area-coarse", note));
  sec.appendChild(structureList(P, ids));
  return sec;
}

/**
 * Populate the panel for a functional area (a Functional areas legend row / search):
 * its name with the beta tag and the book quote's grade on the heading line, the
 * Wikipedia illustration + lead (the same appendWikiImages / appendReference a circuit
 * uses), then the structures it lies in, each clickable. Until the area has its own
 * drawn shape (`own_shape`) a note says the whole lobe is lit instead.
 */
export function showArea(P, area) {
  const {
    appendReference, appendSourcedHeading, appendWikiImages, body, clearBody, el, finishBody,
  } = P;
  clearBody("area");
  const title = el("h2", "info-title", area.name);
  title.appendChild(el("span", "beta-tag", t("sim.beta")));
  body.appendChild(title);
  appendSourcedHeading(t("area.heading", { n: area.number }), area.provenance,
    area.sources, true);
  appendWikiImages(area.structureImage, area.structureImageGallery, area.name, "wiki");
  appendReference({ url: area.wikipedia, description: "", descriptionProvenance: null });

  // Until the area has its own drawn shape, the whole lobe is lit instead: said first.
  const note = area.own_shape ? null : t("area.coarse");
  body.appendChild(structuresSection(P, t("area.structures"), t("area.structuresSub"),
    area.structures, { kind: "area", note }));
  finishBody();
}
