// Structure collective view: a textbook name for a set of modeled structures (the
// striatum, the basal ganglia), its Wikipedia lead, its members, the parts it names
// that the viewer does not draw, and the pathways entering, leaving and inside it.

import { partitionPathways } from "../../collective-pathways.js";
import { panelSection } from "../dom.js";
import { structuresSection } from "./area.js";

const { t } = window.__I18N__;

/**
 * Populate the panel for a collective (a Collectives legend row / search): name, the
 * membership quotes' grade on the heading line, the Wikipedia illustration + live lead, the member
 * structures (each clickable), the unmodeled parts as plain text, then the pathways
 * derived from the projections (see partitionPathways), never stored.
 */
export function showCollective(P, col) {
  const {
    appendPathwayList, appendReference, appendSourcedHeading, appendWikiImages, body,
    clearBody, data, el, finishBody,
  } = P;
  clearBody("collective");
  body.appendChild(el("h2", "info-title", col.name));
  appendSourcedHeading(t("collective.heading"), col.provenance, col.sources, true);
  appendWikiImages(col.structureImage, col.structureImageGallery, col.name, "wiki");
  appendReference({ url: col.wikipedia, description: "", descriptionProvenance: null });

  body.appendChild(structuresSection(P, t("collective.structures"),
    t("collective.structuresSub"), col.structures, { kind: "collective" }));

  if (col.unmodeled.length) {
    const extra = panelSection(t("collective.unmodeled"), t("collective.unmodeledSub"),
      { key: "unmodeled", icon: "structures", cls: "info-locations" });
    const ul = el("ul");
    for (const part of col.unmodeled) ul.appendChild(el("li", null, part));
    extra.appendChild(ul);
    body.appendChild(extra);
  }

  const { incoming, outgoing, internal } = partitionPathways(data.projections, col.structures);
  appendPathwayList(t("collective.pathwaysIn"), t("collective.pathwaysInSub"), incoming,
    "collective", "pathwaysIn");
  appendPathwayList(t("collective.pathwaysOut"), t("collective.pathwaysOutSub"), outgoing,
    "collective", "pathwaysOut");
  appendPathwayList(t("collective.internal"), t("collective.internalSub"), internal,
    "collective", "pathwaysInside");
  finishBody();
}
