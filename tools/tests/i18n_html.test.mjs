// Unit tests for public/js/i18n.js (t / tHtml, setLang), run by tools/tests/test_js_units.py
// via `node --test`. i18n.js is a classic script (an IIFE that sets
// window.__I18N__), so it runs in a vm context with the few browser globals it
// touches stubbed.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

// The string tables load first, as in index.html: i18n.js reads them off a global.
const SRC = ["i18n/en.js", "i18n/fr.js", "i18n.js"]
  .map((f) => readFileSync(new URL(`../../public/js/${f}`, import.meta.url), "utf8"));

// `href` is the page address; `stored` the saved choice. Returns the API plus the
// navigations setLang asked for, so a test can read where the switch sends the page.
function loadI18n({ href = "https://example.org/", stored = "en" } = {}) {
  const nav = [];
  const store = { "neurarium:lang": stored };
  const location = {
    href,
    search: new URL(href).search,
    reload: () => nav.push(["reload"]),
    replace: (url) => nav.push(["replace", url]),
  };
  const window = { location };
  const ctx = {
    window,
    location,
    URL,
    URLSearchParams,
    localStorage: { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; } },
    navigator: { languages: ["en"] },
    document: { documentElement: {}, addEventListener() {} },
  };
  vm.createContext(ctx);
  for (const src of SRC) vm.runInContext(src, ctx);
  return Object.assign(window.__I18N__, { nav, store });
}

test("tHtml escapes interpolated values, t leaves them raw", () => {
  const { t, tHtml } = loadI18n();
  const evil = '<img src=x onerror="alert(1)">&';
  assert.equal(t("tour.step", { n: evil, total: 2 }).includes(evil), true);
  const safe = tHtml("tour.step", { n: evil, total: 2 });
  assert.equal(safe.includes("<img"), false);
  assert.ok(safe.includes("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;&amp;"));
});

test("tHtml keeps the catalogue entry's own markup and equals t without vars", () => {
  const { t, tHtml } = loadI18n();
  assert.equal(tHtml("tour.welcome.body"), t("tour.welcome.body"));
  assert.equal(tHtml("no.such.key"), "no.such.key");
});

test("setLang saves the choice and reloads", () => {
  const i18n = loadI18n();
  i18n.setLang("fr");
  assert.equal(i18n.store["neurarium:lang"], "fr");
  assert.deepEqual(i18n.nav, [["reload"]]);
});

// Regression: ?lang= outranks the saved choice, so on `/?lang=fr` the EN button saved
// "en" then reloaded the same address, which came back French.
test("setLang rewrites a ?lang= in the address instead of reloading into it", () => {
  const i18n = loadI18n({ href: "https://example.org/?lang=fr&ui=0#tabs=drug:sertraline", stored: "fr" });
  assert.equal(i18n.lang, "fr");
  i18n.setLang("en");
  assert.equal(i18n.store["neurarium:lang"], "en");
  assert.deepEqual(i18n.nav, [["replace", "https://example.org/?lang=en&ui=0#tabs=drug:sertraline"]]);
});
