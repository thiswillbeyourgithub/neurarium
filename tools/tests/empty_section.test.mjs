// Unit tests for the empty-section wording of public/js/panel/dom.js (lowerFirst,
// noDataText), run by tools/tests/test_js_units.py. Its Python twin
// (api_sections.lower_first / no_data) is pinned to the same examples in
// tools/tests/test_panel_md_parity.py, so the panel and /api placeholders agree.
import test from "node:test";
import assert from "node:assert/strict";

globalThis.window = globalThis.window || {};
await import("../../public/js/i18n/en.js");
const EN = window.__I18N_MESSAGES__.en;
window.__I18N__ = {
  t: (key, vars = {}) => Object.entries(vars)
    .reduce((s, [k, v]) => s.replaceAll(`{${k}}`, v), EN[key] ?? key),
};
const { appendCapped, lowerFirst, noDataText, sectionSelector, slugKey, uniqueKey } = await import("../../public/js/panel/dom.js");

test("sectionSelector finds a section by its tour anchor, else all its classes", () => {
  assert.equal(sectionSelector({ tourSec: "workup", cls: "info-locations" }),
    '[data-tour-sec="workup"]');
  assert.equal(sectionSelector({ cls: "info-connections info-tone" }),
    ".info-connections.info-tone");
  assert.equal(sectionSelector({ cls: "" }), null);
  assert.equal(sectionSelector(), null);
});

test("lowerFirst lowers a heading's first letter, never an acronym", () => {
  assert.equal(lowerFirst("Age and sex differences"), "age and sex differences");
  assert.equal(lowerFirst("CNS penetration"), "CNS penetration");
  assert.equal(lowerFirst("Pharmacogenomics"), "pharmacogenomics");
  assert.equal(lowerFirst(""), "");
  assert.equal(lowerFirst("A"), "a");
});

test("noDataText names the section and the panel's kind", () => {
  assert.equal(noDataText("Age and sex differences", "receptor"),
    "No information about age and sex differences for this receptor yet.");
  assert.equal(noDataText("CNS penetration", "drug"),
    "No information about CNS penetration for this drug yet.");
});

test("every kind the panels pass has its noun", () => {
  for (const kind of ["drug", "receptor", "target", "structure", "circuit", "group", "enzyme"])
    assert.ok(EN[`info.kindThis.${kind}`], kind);
});

test("slugKey: a heading's stable section key, a trailing count dropped, digits kept", () => {
  assert.equal(slugKey("Interacting drugs (12)"), "interacting-drugs");
  assert.equal(slugKey("5-HT2A"), "5-ht2a");
  assert.equal(slugKey("Âge et sexe"), "âge-et-sexe");
  assert.equal(slugKey("  Pathways in  "), "pathways-in");
});

test("uniqueKey suffixes a repeat so two same-named sections never share a key", () => {
  const taken = new Set();
  assert.equal(uniqueKey("pathways", taken), "pathways");
  assert.equal(uniqueKey("pathways", taken), "pathways-2");
  assert.equal(uniqueKey("pathways", taken), "pathways-3");
  assert.equal(uniqueKey("structures", taken), "structures");
});

// A bare stand-in for the few DOM calls appendCapped makes (el + appendChild + click).
class FakeNode {
  constructor(tag) { this.tag = tag; this.children = []; this.listeners = {}; this.parent = null; }
  appendChild(c) { c.parent = this; this.children.push(c); return c; }
  remove() { this.parent.children = this.parent.children.filter((c) => c !== this); }
  addEventListener(type, fn) { this.listeners[type] = fn; }
  set className(v) { this.cls = v; }
}
test("appendCapped shows the first rows, builds the rest only behind +n more", () => {
  globalThis.document = { createElement: (tag) => new FakeNode(tag) };
  const host = new FakeNode("div"), ul = new FakeNode("ul");
  const built = [];
  appendCapped(host, ul, [1, 2, 3, 4, 5], (n) => { built.push(n); return new FakeNode("li"); }, 3);
  assert.deepEqual(built, [1, 2, 3]);
  const more = host.children[1];
  assert.equal(more.textContent, "+2 more");
  more.listeners.click();
  assert.deepEqual(built, [1, 2, 3, 4, 5]);
  assert.equal(ul.children.length, 5);
  assert.equal(host.children.length, 1); // the button is gone
  const short = new FakeNode("div");
  appendCapped(short, new FakeNode("ul"), [1], () => new FakeNode("li"), 3);
  assert.equal(short.children.length, 1); // no button when nothing is hidden
});
