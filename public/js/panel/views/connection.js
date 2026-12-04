// The Connection view: one projection (pathway) with its endpoints, transmitter, sign
// and sources, or every route one pathway name covers (Striatopallidal from the
// caudate and from the putamen), each route its own block with its own pills.

const { t } = window.__I18N__;

/**
 * @param {object} P  the panel context
 * @param {object} proj  the picked projection
 * @param {object[]} [routes]  every distinct route sharing its name, `proj` first
 *   (util.js distinctRoutes); defaults to `proj` alone
 */
export function show(P, proj, routes = [proj]) {
  const { body, clearBody, el, finishBody } = P;
  clearBody("connection");
  body.appendChild(el("h2", "info-title", proj.label || t("info.connection")));
  // Type line: the connection's analogue of a structure's group line ("Lobe"
  // etc.), stating plainly what this node is (a projection / neuron pathway).
  body.appendChild(el("div", "info-group", t("info.projectionType")));
  for (const route of routes) appendRoute(P, route, routes.length > 1);
  finishBody(); // no headed section to fold, but the footer still closes it
}

// One route's rows (endpoints, kind / transmitter, description), each with its own
// pill. `boxed` frames the block when the panel lists several routes, so whose
// description is whose stays plain.
function appendRoute(P, proj, boxed) {
  const { colourMeaningOf, data, el, endpointEl, nodePill, sourceBackedPill } = P;
  const host = boxed ? el("div", "info-route-block") : P.body;
  if (boxed) P.body.appendChild(host);

  // The pathway's one source grade (strongest over its citations), shown on
  // each data row below so every claim (route, transmitter, description) carries
  // its own badge, rather than a single block at the bottom that leaves it
  // unclear which node it backs. The tooltip lists the citation(s).
  const provPill = () => nodePill(proj);

  // Route line: from -> to (or <-> for a bidirectional/commissural link), each
  // endpoint clickable to jump to (and isolate) that structure.
  const route = el("div", "info-route");
  route.appendChild(endpointEl(proj.from));
  route.appendChild(el("span", "conn-dir", proj.bidirectional ? "↔" : "→"));
  route.appendChild(endpointEl(proj.to));
  route.appendChild(provPill());
  host.appendChild(route);

  // Kind swatch + kind/transmitter text + its source badge. The kind line used to
  // state two claims at once ("Excitatory · Glutamate") under the pathway's single
  // grade, so a sentence that only said region A projects to region B also published
  // a green check on the transmitter AND on the sign that colours the arrow in
  // Potential mode. Each is its own graded node now (see the generator's
  // quotes/attestation.py), so each gets its own pill, and a part no cited quote
  // names reads grey rather than borrowing the route's check.
  const claims = proj.claims || {};
  // The shared node pill, so a sub-claim carrying uncertainty bullets reads orange.
  const claimPill = (claim) => sourceBackedPill((claim && claim.grade) || "llm", claim);
  const meta = el("div", "info-meta");
  const swatch = el("span", "swatch line");
  swatch.style.background = proj.color || "#fff";
  meta.appendChild(swatch);
  // A signed pathway splits into two rows (the sign here, the transmitter below);
  // a modulatory one makes no sign claim at all, so its single line ("Histaminergic
  // · Histamine") is entirely the transmitter claim. Localized via the shared
  // colourMeaningOf so this type line and the arrow's colour-meaning tooltip cannot
  // drift.
  const kindLabel = (data.meta.kindLabels && data.meta.kindLabels[proj.kind])
    || proj.kind || "";
  meta.appendChild(el("span", null, claims.sign ? kindLabel : colourMeaningOf(proj)));
  meta.appendChild(claimPill(claims.sign || claims.transmitter));
  host.appendChild(meta);
  if (claims.sign && proj.neurotransmitter) {
    const nt = el("div", "info-meta");
    // An invisible swatch keeps this row aligned under the kind line above it
    // (same indent, no second colour chip: the arrow has only one colour).
    const spacer = el("span", "swatch line");
    spacer.style.visibility = "hidden";
    nt.appendChild(spacer);
    nt.appendChild(el("span", null, proj.neurotransmitter));
    nt.appendChild(claimPill(claims.transmitter));
    host.appendChild(nt);
  }

  // Short description + its source badge (inline at the end, like the receptor
  // baked-description pill).
  if (proj.description) {
    const p = el("p", "info-desc", proj.description);
    p.appendChild(document.createTextNode(" "));
    p.appendChild(provPill());
    host.appendChild(p);
  }
}
