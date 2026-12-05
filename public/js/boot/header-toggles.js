// The panel header's two view buttons: day/night (#toggle-theme) and the cube
// (#toggle-3d), whose menu offers the panel-only "reading" mode (fullscreen panel)
// and collapsing the panel. Every label names the state a click would GIVE you, so
// it is re-announced on every flip.

import { loadFlag, saveFlag } from "../prefs.js";

const { t } = window.__I18N__;
const NO3D_KEY = "neurarium.no3d";

/**
 * @returns {{no3dOn: () => boolean, setNo3d: (on: boolean, opts?: {persist?: boolean}) => void,
 *   setViewMenu: (open: boolean) => void}} setViewMenu opens / closes the cube menu (the tour
 *   sets it, where a click on the cube flips it)
 */
export function wireHeaderToggles({ theme, expandPanel, invalidate, intro, urlState }) {
  wireThemeButton(theme);

  // Panel-only ("reading") mode: the stylesheet hides the canvas + label overlay
  // and lets the expanded panel fill the viewport, for reading the sourced texts
  // without a brain behind them. Persisted, since it is a lasting preference about
  // how the site is used, not a per-visit action.
  const toggle3d = document.getElementById("toggle-3d");
  const menu = document.getElementById("panel-view-menu");
  const itemNo3d = document.getElementById("menu-no3d");
  const itemCollapse = document.getElementById("menu-collapse");
  const controlsToggle = document.getElementById("controls-toggle");
  const no3dOn = () => document.body.classList.contains("no-3d");
  const collapsed = () => controlsToggle?.getAttribute("aria-expanded") !== "true";
  // The item's span keeps its data-i18n key in step, so nothing re-translating the
  // page could put back the wording of the other state; the search row reads the
  // same visible words (see commandRows).
  const labelItem = (item, key) => {
    const span = item?.querySelector("span");
    if (!span) return;
    span.dataset.i18n = key;
    span.textContent = t(key);
  };
  const labelMenu = () => {
    labelItem(itemNo3d, no3dOn() ? "panel.show3d" : "panel.no3d");
    labelItem(itemCollapse, collapsed() ? "panel.expand" : "panel.collapse");
  };
  labelMenu();
  // Fixed under the cube, or above it when the cube sits in the lower half (a
  // collapsed portrait panel is a bar at the bottom of the screen).
  const placeMenu = () => {
    const r = toggle3d.getBoundingClientRect();
    const up = r.top > window.innerHeight / 2;
    menu.style.right = `${Math.max(4, window.innerWidth - r.right)}px`;
    menu.style.top = up ? "" : `${r.bottom + 4}px`;
    menu.style.bottom = up ? `${window.innerHeight - r.top + 4}px` : "";
  };
  const setMenu = (open) => {
    if (!menu || !toggle3d) return;
    if (open) { labelMenu(); placeMenu(); }
    menu.hidden = !open;
    toggle3d.setAttribute("aria-expanded", String(open));
  };
  toggle3d?.addEventListener("click", () => setMenu(menu?.hidden));
  // Any press outside the menu (and its cube, whose own click toggles) closes it, except
  // on the tour's overlay: a tour step opens the menu to ring an item, and a stray tap
  // the tour swallows must not take that item away.
  document.addEventListener("pointerdown", (e) => {
    if (menu && !menu.hidden && !menu.contains(e.target) && !toggle3d.contains(e.target) &&
      !e.target.closest?.("#tour-root")) setMenu(false);
  }, true);
  itemNo3d?.addEventListener("click", () => { setMenu(false); setNo3d(!no3dOn()); });
  // Through the header's own toggle, so the pan-aside, the link and leaving the
  // reading mode all follow exactly as a tap on the header does.
  itemCollapse?.addEventListener("click", () => { setMenu(false); controlsToggle?.click(); });
  // `persist` is what separates the two ways in: the header button states a lasting
  // preference, while a view that merely wants the room (the Data browser) borrows
  // the mode for this visit and must not rewrite what the visitor chose.
  const setNo3d = (on, { persist = true } = {}) => {
    if (on === no3dOn()) return;
    // With no brain behind it a collapsed panel would leave a blank viewport, so
    // entering the reading mode maximizes the panel rather than hiding everything.
    if (on) expandPanel();
    document.body.classList.toggle("no-3d", on);
    labelMenu();
    if (persist) saveFlag(NO3D_KEY, on);
    if (!on) invalidate(); // the scene is back and holds a stale frame; repaint it
    else intro.cancel(); // nothing renders while hidden, so don't resume mid-pose
    urlState.sync(); // whether the brain is shown is part of the shareable link
  };
  // The mirror of setNo3d's expandPanel: folding the panel back down leaves the
  // reading mode, since a collapsed panel with no brain behind it is a bare black
  // viewport. This listener is added after wireControls' own (it runs second), so
  // the body's `hidden` already reflects the click; a collapse is read off the DOM.
  controlsToggle?.addEventListener("click", () => {
    if (document.getElementById("controls-body")?.hidden && no3dOn()) setNo3d(false);
    labelMenu();
  });
  // The persisted preference first, so the link registered below (which may have been
  // parked since the hash was applied) is the one that wins: `#panel=0` must be able to
  // force the brain back on for a visitor whose stored preference is the reading mode.
  if (loadFlag(NO3D_KEY, false)) setNo3d(true);
  // `#panel=1` opens straight into the reading mode, `#panel=0` forces the brain back
  // on; a link that says nothing about it leaves the persisted preference alone.
  urlState.register("panel", {
    read: () => (no3dOn() ? "1" : null),
    write: (v) => setNo3d(v !== "0"),
  });

  return { no3dOn, setNo3d, setViewMenu: setMenu };
}

/**
 * Day/night (#toggle-theme): a pure viewing preference, so it owns no app state at all.
 * js/theme.js persists the choice (and, in the viewer, repaints the scene); the button
 * only flips it and re-announces itself. Exported on its own because the drugs map page
 * (js/drugs-map-main.js) carries the same button but none of the 3D toggles.
 * @param {{get: () => string, toggle: () => string}} theme from createTheme
 */
export function wireThemeButton(theme) {
  const themeBtn = document.getElementById("toggle-theme");
  if (!themeBtn) return;
  const labelTheme = () => {
    const next = theme.get() === "dark" ? "light" : "dark";
    const label = t(next === "light" ? "panel.themeLight" : "panel.themeDark");
    themeBtn.setAttribute("title", label);
    themeBtn.setAttribute("aria-label", label);
  };
  labelTheme();
  themeBtn.addEventListener("click", () => { theme.toggle(); labelTheme(); });
}
