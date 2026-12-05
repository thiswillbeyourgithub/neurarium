// Panel DOM helpers: element / button / external-link builders, fold a panel's headed
// sections into <details>, and flash a row a jump landed on (unfolding the section
// holding it).

import { isWebUrl } from "../web-url.js";
import { sectionIcon, sectionIconKey } from "./section-icons.js";

/**
 * `document.createElement(tag)` with an optional class name and text. The one
 * builder every panel, tab and popup uses, so text always goes in through
 * `textContent` (never markup) the same way everywhere.
 * @param {string} tag
 * @param {?string} [cls]
 * @param {?string} [text] omitted / null / undefined leaves the node empty
 * @returns {HTMLElement}
 */
export function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}

/**
 * A heading's text as a key: lowered, every run of non-letters / non-digits one "-",
 * a trailing "(n)" count dropped ("Pharmacokinetic interactions (12)" ->
 * "pharmacokinetic-interactions", "5-HT2A" -> "5-ht2a"). Never contains the URL list
 * separator "," nor the nesting separator "/".
 * @param {string} text
 * @returns {string}
 */
export function slugKey(text) {
  return String(text).replace(/\s*\(\d+\)\s*$/, "").trim().toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "");
}

/**
 * `base`, or `base-2`, `base-3`, ... when `taken` already holds it, so two sections
 * of one panel never answer to one key (it would open both from one link). Adds the
 * returned key to `taken`.
 * @param {string} base
 * @param {Set<string>} taken
 * @returns {string}
 */
export function uniqueKey(base, taken) {
  let key = base;
  for (let n = 2; taken.has(key); n++) key = `${base}-${n}`;
  taken.add(key);
  return key;
}

/**
 * A stable key for one folded panel section (a `details.panel-sec`), the same on
 * every render of that panel and in either language, since it also rides the URL
 * (`open=` and `sec=`, see boot/url-bindings.js). foldSections stamps it once as
 * `data-sec-key` (made unique within its host, see uniqueKey); before that it is the
 * tour anchor, else the icon key, else the slugged heading (slugKey). A nested section
 * (nestedSection) is prefixed by its parent's key: "by-subtype/5-ht2a".
 * @param {HTMLElement} det
 * @returns {string}
 */
export function panelSectionKey(det) {
  if (det.dataset.secKey) return det.dataset.secKey;
  return det.dataset.tourSec || det.dataset.icon || slugKey(ownHeadingText(det));
}

/** A section's own heading text: its summary / head, subtitle and icon left out. */
function ownHeadingText(det) {
  const head = det.querySelector(":scope > summary, :scope > .panel-sec-head");
  return head ? [...head.childNodes]
    .filter((n) => !n.classList?.contains("section-sub") && !n.classList?.contains("beta-tag"))
    .map((n) => n.textContent).join("") : "";
}

/**
 * Stamp `data-sec-key` on every section under `host` (folded, empty or nested), in
 * document order, each unique among its siblings and prefixed by its parent's.
 * @param {HTMLElement} host
 */
function stampSectionKeys(host) {
  const taken = new Map(); // parent key ("" at the top) -> keys used under it
  for (const sec of host.querySelectorAll("details.panel-sec, .panel-sec-empty")) {
    if (sec.dataset.secKey) continue;
    const parent = sec.parentElement?.closest("details.panel-sec");
    const prefix = parent ? `${panelSectionKey(parent)}/` : "";
    if (!taken.has(prefix)) taken.set(prefix, new Set());
    sec.dataset.secKey = prefix + uniqueKey(panelSectionKey(sec), taken.get(prefix));
  }
}

/**
 * One panel section, the one way every view starts one: a block (classes `cls`)
 * headed by an `<h3>` with its plain-language lead (withSubtitle; foldSections lifts
 * it into the body), keyed by `key` (its `data-tour-sec`, also its URL key) and drawn
 * with the `icon` section icon (section-icons.js) where the key does not name one.
 * `empty` (the panel's node kind) instead returns the section's standard empty bar
 * (emptySection), with `text` / `extra` as there. The heading never carries a count.
 * @param {string} title  the localized heading
 * @param {string} lead  the localized lead, required: every section says what it holds
 * @param {{key?: ?string, icon?: ?string, cls?: string, empty?: ?string, text?: ?string,
 *   extra?: ?Node, head?: ?HTMLElement}} [opts]  `head` replaces the plain heading (a
 *   beta-tagged one)
 * @returns {HTMLDivElement}
 */
export function panelSection(title, lead,
  { key = null, icon = null, cls = "", empty = null, text = null, extra = null, head = null } = {}) {
  const h = head || heading("h3", title, lead);
  if (empty) return emptySection(h, empty, { tourSec: key, icon, cls, text, extra });
  const sec = el("div", cls || null);
  if (key) sec.dataset.tourSec = key;
  if (icon) sec.dataset.icon = icon;
  sec.appendChild(h);
  return sec;
}

/**
 * A section nested in another one's body (a receptor family's subtypes), folded and
 * sticky like its parent (it pins just under the parent's header), remembered per tab
 * and carried in the URL under "<parent>/<key>" like any section (panelSectionKey).
 * @param {string|Node} title  the localized heading (or a ready node)
 * @param {{key?: ?string, cls?: string}} [opts]
 * @returns {{sec: HTMLDetailsElement, body: HTMLDivElement}}
 */
export function nestedSection(title, { key = null, cls = "" } = {}) {
  const sec = el("details", `disclosure panel-sec panel-sec-nested ${cls}`.trim());
  if (key) sec.dataset.tourSec = key;
  const summary = el("summary");
  summary.append(title);
  const body = el("div", "panel-sec-body");
  sec.append(summary, body);
  return { sec, body };
}

/**
 * Deep-link to a section of `host`: unfold it (and every section holding it), scroll
 * it into view and flash it (flashRow). `key` is its panelSectionKey ("pk",
 * "by-subtype/5-ht2a"), else a CSS selector (sectionSelector). False when no section
 * answers.
 * @param {HTMLElement} host
 * @param {?string} key
 * @returns {boolean}
 */
export function revealSection(host, key) {
  if (!host || !key) return false;
  const secs = [...host.querySelectorAll("details.panel-sec, .panel-sec-empty")];
  let target = secs.find((s) => panelSectionKey(s) === key);
  if (!target && /^[.#[]/.test(key)) target = host.querySelector(key);
  if (!target) return false;
  flashRow(target);
  return true;
}

/**
 * Append a section's plain-language subtitle (small, muted `span.section-sub`) to
 * its heading, the one way every panel heading carries one. It rides INSIDE the
 * heading so it travels with it; a top-level section then has it lifted out as the
 * first paragraph of its body (liftSubtitle), so a folded section shows its title
 * alone, while an `<h4>` subsection keeps it under its title. A falsy `sub` adds nothing.
 * @param {HTMLElement} head
 * @param {?string} [sub]
 * @returns {HTMLElement} `head`
 */
export function withSubtitle(head, sub) {
  if (sub) head.appendChild(el("span", "section-sub", sub));
  return head;
}

/**
 * Take a top-level heading's subtitle (withSubtitle) out of it, as the
 * `p.section-lead` that opens the section's body.
 * @param {HTMLElement} head  the heading, or the `<summary>` / `.panel-sec-head` holding its nodes
 * @returns {?HTMLParagraphElement}
 */
function liftSubtitle(head) {
  const sub = head.querySelector(":scope > .section-sub");
  if (!sub) return null;
  sub.remove();
  return el("p", "section-lead", sub.textContent);
}

/**
 * A panel heading (`<h3>` for a foldable section, `<h4>` inside one) with an
 * optional subtitle (see withSubtitle).
 * @param {string} tag
 * @param {string} title  the localized heading
 * @param {?string} [sub]  the localized subtitle
 * @param {?string} [cls]
 * @returns {HTMLElement}
 */
export function heading(tag, title, sub, cls) {
  return withSubtitle(el(tag, cls, title), sub);
}

/**
 * A titled subsection inside a panel section (CNS penetration under Pharmacokinetics,
 * Active metabolites under Metabolism): a `div.panel-subsec` headed by an `<h4>`.
 * An `<h4>`, not an `<h3>`, so foldSections never folds it into a section of its own.
 * @param {string} title  the localized heading
 * @param {string} [cls]  extra classes for the wrapper
 * @param {?string} [sub]  the localized subtitle (see withSubtitle)
 * @returns {HTMLDivElement}
 */
export function subSection(title, cls = "", sub = null) {
  const sec = el("div", `panel-subsec ${cls}`.trim());
  sec.appendChild(heading("h4", title, sub, "panel-subsec-title"));
  return sec;
}

/**
 * A heading's text lowered for use mid-sentence ("Age and sex differences" ->
 * "age and sex differences"), its first letter only, and never an acronym's ("CNS
 * penetration" stays). Twin of tools/api_sections.py lower_first (same rule, so the
 * /api placeholder reads exactly like the panel's).
 * @param {string} s
 * @returns {string}
 */
export function lowerFirst(s) {
  if (!s || (s.length > 1 && s[1] !== s[1].toLowerCase())) return s;
  return s[0].toLowerCase() + s.slice(1);
}

/**
 * Fill `ul` (appended to `host`) with the first `cap` rows of `items` and offer the
 * rest in place behind a "+n more" button, each row built by `rowOf` only when shown.
 * Long lists cap per group, never globally, so no whole group is swallowed.
 * @param {HTMLElement} host
 * @param {HTMLElement} ul
 * @param {Array} items
 * @param {(item: any) => Node} rowOf
 * @param {number} [cap]
 */
export function appendCapped(host, ul, items, rowOf, cap = 8) {
  for (const item of items.slice(0, cap)) ul.appendChild(rowOf(item));
  host.appendChild(ul);
  if (items.length <= cap) return;
  const more = el("button", "pk-more", window.__I18N__.t("info.more", { n: items.length - cap }));
  more.type = "button";
  more.addEventListener("click", () => {
    for (const item of items.slice(cap)) ul.appendChild(rowOf(item));
    more.remove();
  });
  host.appendChild(more);
}

/**
 * The one "nothing recorded yet" sentence of an empty panel section (i18n
 * `info.noData`): "No information about <section> for this <kind> yet.", so a reader
 * of one panel still learns the dataset tracks that section for other nodes.
 * @param {string} title  the section's localized heading
 * @param {string} kind   the panel's node kind (`info.kindThis.<kind>`)
 * @returns {string}
 */
export function noDataText(title, kind) {
  const { t } = window.__I18N__;
  return t("info.noData", { what: lowerFirst(title), kind: t(`info.kindThis.${kind}`) });
}

/**
 * An empty panel section: its heading (+ subtitle, + beta tag) then one muted
 * placeholder line, never an accordion with nothing inside. An `<h3>` head is turned
 * into a `div.panel-sec-head` so foldSections leaves the section open (no caret to
 * click into emptiness); an `<h4>` head makes it an empty subsection. Every panel
 * section skipped for lack of data goes through here (flags, such as the prodrug or
 * combo notes and addon slots, simply stay hidden).
 * @param {HTMLElement} head  built by heading() / betaHeading()
 * @param {string} kind  the panel's node kind (see noDataText)
 * @param {{tourSec?: ?string, icon?: ?string, cls?: string, text?: ?string, extra?: ?Node}} [opts]
 *   `icon` names the heading's section-icons.js key where `tourSec` does not; `text`
 *   replaces the generic sentence where a section has its own (Regional distribution's
 *   "no significant role" note); `extra` follows it (other-forms.js's link to the
 *   stereo form that fills the section)
 * @returns {HTMLDivElement}
 */
export function emptySection(head, kind,
  { tourSec = null, icon = null, cls = "", text = null, extra = null } = {}) {
  const title = [...head.childNodes].filter((n) => n.nodeType === 3)
    .map((n) => n.textContent).join("").trim();
  const sub = head.tagName === "H4";
  const sec = el("div", `${sub ? "panel-subsec" : "panel-sec"} panel-sec-empty ${cls}`.trim());
  if (tourSec) sec.dataset.tourSec = tourSec;
  if (icon) sec.dataset.icon = icon;
  let top = head;
  if (!sub) {
    top = el("div", "panel-sec-head");
    top.append(...[sectionIcon(sectionIconKey(sec))].filter(Boolean), ...head.childNodes);
  }
  sec.append(top, ...[!sub && liftSubtitle(top)].filter(Boolean),
    el("p", "panel-sec-none", text || noDataText(title, kind)));
  if (extra) sec.appendChild(extra);
  return sec;
}

/**
 * The CSS selector finding a section by the same `{tourSec, cls}` options emptySection
 * takes, so a section's empty and filled renderings answer to one selector.
 * @param {{tourSec?: ?string, cls?: string}} opts
 * @returns {?string}
 */
export function sectionSelector({ tourSec = null, cls = "" } = {}) {
  if (tourSec) return `[data-tour-sec="${tourSec}"]`;
  const classes = cls.split(/\s+/).filter(Boolean);
  return classes.length ? classes.map((c) => `.${c}`).join("") : null;
}

/**
 * A `<button type="button">` (never a form submit) with an optional class and text.
 * @param {?string} [cls]
 * @param {?string} [text]
 * @returns {HTMLButtonElement}
 */
export function btn(cls, text) {
  const b = el("button", cls, text);
  b.type = "button";
  return b;
}

/**
 * An external link opening in a new tab (`rel="noopener noreferrer"`), or a plain
 * `<span>` with the same text when `url` is not an absolute http(s) URL, so a stray
 * `javascript:` / `data:` value can never become clickable (see isWebUrl).
 * @param {string} text
 * @param {?string} url
 * @param {?string} [cls]
 * @returns {HTMLAnchorElement|HTMLSpanElement}
 */
export function extLink(text, url, cls) {
  if (!isWebUrl(url)) return el("span", cls, text);
  const a = el("a", cls, text);
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

/**
 * Scroll an element into view and flash it, for an action that lands the reader
 * somewhere they did not choose to scroll to: a click that navigates to another node
 * *because of* one row (arriving on the target's panel, the row that explains the jump
 * is under the eye instead of hunted for), or a search pick that flips a setting (the
 * changed toggle says so itself). Deferred a frame because the caller usually shows
 * the host pane right AFTER this runs (see focusDrug -> openDetailTab, and the search
 * pick, which closes the search box only after the item's select()), and
 * scrollIntoView on a hidden box is a no-op.
 * @param {?HTMLElement} elm
 */
export function flashRow(elm) {
  if (!elm) return;
  requestAnimationFrame(() => {
    // A row folded inside a collapsed section (see foldSections) is opened first, or
    // the jump would land on nothing visible. Inside the rAF: the fold pass runs
    // after a panel's rows are built, so the <details> only exists by now.
    if (elm.tagName === "DETAILS") elm.open = true;
    for (let d = elm.parentElement?.closest("details"); d;
      d = d.parentElement?.closest("details")) d.open = true;
    elm.scrollIntoView({ block: "center", behavior: "smooth" });
    elm.classList.add("node-flash");
    elm.addEventListener("animationend",
      () => elm.classList.remove("node-flash"), { once: true });
  });
}

/**
 * Let a reader select (and copy) a section title without folding it: a click on a
 * `.disclosure > summary` that ends a text selection inside it does not toggle the
 * `<details>`. One delegated listener on the scrolling pane covers every section any
 * view builds, now or later.
 * @param {HTMLElement} root
 */
export function keepSelectionOnSummaries(root) {
  root.addEventListener("click", (e) => {
    const summary = e.target.closest?.(".disclosure > summary");
    const sel = window.getSelection();
    if (summary && sel && !sel.isCollapsed && summary.contains(sel.anchorNode)) {
      e.preventDefault();
    }
  });
}

/**
 * Fold every headed section directly under `host` into a collapsed `<details>`: a
 * section whose first child is an `<h3>` becomes `details.disclosure.panel-sec` with
 * that heading as its `<summary>` and the rest in an indented `.panel-sec-body`; one
 * that already is a `<details>` just gets the same classes and body. Classes and `data-tour-*` hooks carry over, so a tour step
 * or flashRow still finds the section (and flashRow opens it). Unheaded blocks (the
 * title, intro, facts) stay as they are.
 * @param {HTMLElement} host
 */
export function foldSections(host) {
  for (const sec of [...host.children]) {
    const isDetails = sec.tagName === "DETAILS";
    const head = sec.firstElementChild;
    if (!head || (!isDetails && head.tagName !== "H3")) continue;
    let det = sec;
    let summary = head;
    if (!isDetails) {
      det = document.createElement("details");
      det.className = sec.className;
      Object.assign(det.dataset, sec.dataset);
      summary = document.createElement("summary");
      summary.append(...head.childNodes);
      head.remove();
    }
    det.classList.add("disclosure", "panel-sec");
    const icon = !summary.querySelector(":scope > .sec-icon") && sectionIcon(sectionIconKey(det));
    if (icon) summary.prepend(icon);
    const inner = document.createElement("div");
    inner.className = "panel-sec-body";
    inner.append(...[liftSubtitle(summary)].filter(Boolean),
      ...[...sec.childNodes].filter((n) => n !== summary));
    if (!isDetails) sec.replaceWith(det);
    det.replaceChildren(summary, inner);
  }
  stampSectionKeys(host);
  addFoldAll(host);
}

// Hosts already listening for their sections' toggles (one capture listener per
// host for its lifetime: #info-body outlives every view rendered into it).
const foldAllHosts = new WeakSet();

/** The folded sections directly under `host` (see foldSections). */
const panelSecs = (host) => [...host.querySelectorAll(":scope > details.panel-sec")];

/**
 * Relabel `host`'s fold-all button from its sections' state: "Fold all" once every
 * section is open, else "Unfold all".
 * @param {HTMLElement} host
 */
function syncFoldAll(host) {
  const b = host.querySelector(":scope > .sec-fold-all");
  if (!b) return;
  const allOpen = panelSecs(host).every((d) => d.open);
  b.textContent = window.__I18N__.t(allOpen ? "info.foldAll" : "info.unfoldAll");
  b.setAttribute("aria-expanded", String(allOpen));
}

/**
 * Put a fold-all / unfold-all button above `host`'s first folded section, when it
 * has at least two (idempotent: a view folding twice keeps one button). Its label
 * follows every toggle, whoever made it (a click, a tour step, a tab restore).
 * @param {HTMLElement} host
 */
function addFoldAll(host) {
  const secs = panelSecs(host);
  if (secs.length < 2 || host.querySelector(":scope > .sec-fold-all")) return;
  const b = btn("sec-fold-all");
  b.addEventListener("click", () => {
    const open = !panelSecs(host).every((d) => d.open);
    for (const d of panelSecs(host)) d.open = open;
  });
  host.insertBefore(b, secs[0]);
  // `toggle` does not bubble, so listen in the capture phase.
  if (!foldAllHosts.has(host)) {
    foldAllHosts.add(host);
    host.addEventListener("toggle", () => syncFoldAll(host), true);
  }
  syncFoldAll(host);
}
