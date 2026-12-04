// The taper plots' time window (BETA): the whole taper, zoomed (wheel / pinch, drag to
// pan, double-click or double-tap to reset), or one midnight-to-midnight day stepped
// with the arrows, a swipe, the arrow keys or the day field. The window is mirrored in
// the URL hash (`tpz` = zoomed hours "a,b", `tpday` = the day shown), so a shared link
// opens the same view. The window maths is pure and exported for
// tools/tests/taper_view.test.mjs; drawing is js/taper/chart.js. Built with the help of
// Claude Code.

import { el, button } from "../drug-map/dom.js";
import { buildTaperCharts, plotFrac, taperExtent } from "./chart.js";

/** The narrowest zoom, in hours: closer than this a plot is one intake's shape. */
export const MIN_SPAN = 6;
const SWIPE_PX = 50, TAP_MS = 320, TAP_PX = 30;

/** Days a taper's extent shows whole: `[first, last]` (day 0 = the first reduced day). */
export function dayRange([e0, e1]) {
  return [Math.ceil(e0 / 24), Math.max(Math.ceil(e0 / 24), Math.floor(e1 / 24) - 1)];
}

/**
 * Zoom `[a, b]` by `factor` (< 1 closer) about the fraction `frac` of it, kept inside the
 * extent `[e0, e1]` and no narrower than MIN_SPAN. Null when it covers the whole extent
 * (no zoom).
 * >>> zoomAt([0, 100], 0.5, 0.5, [0, 100])  // [25, 75]
 */
export function zoomAt([a, b], factor, frac, [e0, e1]) {
  const span = Math.min(e1 - e0, Math.max(MIN_SPAN, (b - a) * factor));
  if (span >= e1 - e0 - 1e-9) return null;
  const at = a + frac * (b - a);
  return clampWindow([at - frac * span, at - frac * span + span], [e0, e1]);
}

/** Slide `[a, b]` inside `[e0, e1]` without changing its width (null: no window). */
export function clampWindow(w, [e0, e1]) {
  if (!w) return null;
  const span = Math.min(w[1] - w[0], e1 - e0);
  const a = Math.max(e0, Math.min(w[0], e1 - span));
  return span >= e1 - e0 - 1e-9 ? null : [a, a + span];
}

/** "a,b" hours <-> [a, b]: null for anything unreadable or narrower than MIN_SPAN. */
export function parseZoom(v) {
  const m = /^(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)$/.exec(String(v || ""));
  if (!m) return null;
  const a = Number(m[1]), b = Number(m[2]);
  return b - a >= MIN_SPAN ? [a, b] : null;
}
const fmtZoom = (w) => w.map((x) => Number(x.toFixed(1))).join(",");

/**
 * @param {{t: Function}} o
 * @returns {{mount: (host: HTMLElement, r: object) => void, registerUrl: (urlState: object) => void}}
 */
export function createTaperView({ t }) {
  let zoom = null; // [a, b] hours, whole-taper mode only
  let day = null; // the day shown, or null for the whole taper
  let r = null, plots = null, bar = null, extent = [0, 1];
  let syncUrl = () => {};

  const changed = () => { draw(); syncUrl(); };
  const setDay = (d) => {
    const [lo, hi] = dayRange(extent);
    day = d === null ? null : Math.max(lo, Math.min(hi, Math.round(d)));
    changed();
  };
  const window_ = () => (day !== null ? [24 * day, 24 * day + 24] : zoom || extent);

  function draw() {
    if (!r) return;
    zoom = clampWindow(zoom, extent);
    const [x0, x1] = window_();
    plots.replaceChildren(...buildTaperCharts(r, t, { x0, x1, day }));
    plots.classList.toggle("tp-zoomed", day === null && !!zoom);
    bar.update();
  }

  /** The mode switch, the day stepper and the gesture hint above the plots. */
  function buildBar() {
    const host = el("div", "tp-view");
    const seg = host.appendChild(el("div", "seg-switch tp-view-mode"));
    seg.setAttribute("role", "group");
    const whole = seg.appendChild(button("seg-btn", t("taper.view.whole"), () => setDay(null)));
    const daily = seg.appendChild(button("seg-btn", t("taper.view.daily"),
      () => { if (day === null) setDay(Math.max(0, dayRange(extent)[0])); }));
    const stepper = host.appendChild(el("div", "tp-day"));
    const prev = stepper.appendChild(button("tp-day-btn", "◀", () => setDay(day - 1)));
    prev.setAttribute("aria-label", t("taper.view.prev"));
    const lab = stepper.appendChild(el("label", "tp-day-field"));
    lab.appendChild(el("span", null, t("taper.view.day")));
    const input = lab.appendChild(el("input", "tp-input tp-num tp-day-input"));
    input.type = "number";
    input.step = 1;
    input.addEventListener("change", () => {
      const v = parseInt(input.value, 10);
      if (Number.isFinite(v)) setDay(v); else input.value = String(day);
    });
    const next = stepper.appendChild(button("tp-day-btn", "▶", () => setDay(day + 1)));
    next.setAttribute("aria-label", t("taper.view.next"));
    const hint = host.appendChild(el("span", "tp-hint tp-view-hint"));
    const reset = host.appendChild(button("tp-day-btn tp-view-reset", t("taper.view.reset"),
      () => { zoom = null; changed(); }));
    host.update = () => {
      const [lo, hi] = dayRange(extent);
      whole.classList.toggle("active", day === null);
      daily.classList.toggle("active", day !== null);
      stepper.hidden = day === null;
      if (day !== null) {
        input.min = lo; input.max = hi;
        if (document.activeElement !== input) input.value = String(day);
        prev.disabled = day <= lo; next.disabled = day >= hi;
      }
      hint.textContent = t(day === null ? "taper.view.zoomHint" : "taper.view.dayHint");
      reset.hidden = day !== null || !zoom;
    };
    return host;
  }

  /**
   * Gestures on the plots' wrapper (it outlives every redraw, so a drag keeps its
   * pointer capture): wheel and pinch zoom, a drag pans, a double-click or double-tap
   * resets; in the day view a horizontal swipe steps a day instead.
   */
  function wireGestures(host) {
    const pts = new Map(); // pointerId -> {x, y}
    let drag = null, pinch = null, lastTap = null, raf = 0;
    const frac = (x) => plotFrac(host.querySelector("svg") || host, x);
    const redraw = () => {
      if (raf) return;
      raf = requestAnimationFrame(() => { raf = 0; changed(); });
    };
    host.addEventListener("wheel", (ev) => {
      if (day !== null || !r) return;
      ev.preventDefault();
      zoom = zoomAt(zoom || extent, Math.exp(ev.deltaY * 0.0015), Math.max(0, Math.min(1, frac(ev.clientX))), extent);
      redraw();
    }, { passive: false });
    host.addEventListener("dblclick", () => { if (day === null && zoom) { zoom = null; changed(); } });
    host.addEventListener("pointerdown", (ev) => {
      if (!r || (ev.pointerType === "mouse" && ev.button !== 0)) return;
      pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      host.setPointerCapture(ev.pointerId);
      if (pts.size === 2 && day === null) {
        const [p, q] = [...pts.values()];
        pinch = { dist: Math.abs(p.x - q.x) || 1, w: zoom || extent };
        drag = null;
      } else if (pts.size === 1) {
        drag = { x: ev.clientX, y: ev.clientY, w: zoom || extent, moved: false };
      }
    });
    host.addEventListener("pointermove", (ev) => {
      if (!pts.has(ev.pointerId)) return;
      pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      if (pinch && pts.size === 2) {
        const [p, q] = [...pts.values()];
        const f = Math.max(0, Math.min(1, frac((p.x + q.x) / 2)));
        zoom = zoomAt(pinch.w, pinch.dist / (Math.abs(p.x - q.x) || 1), f, extent);
        redraw();
      } else if (drag && day === null && zoom) {
        const dx = frac(ev.clientX) - frac(drag.x);
        if (Math.abs(ev.clientX - drag.x) > 3) drag.moved = true;
        zoom = clampWindow([drag.w[0] - dx * (drag.w[1] - drag.w[0]), drag.w[1] - dx * (drag.w[1] - drag.w[0])], extent);
        redraw();
      }
    });
    const end = (ev) => {
      if (!pts.has(ev.pointerId)) return;
      pts.delete(ev.pointerId);
      if (pinch) { if (pts.size < 2) pinch = null; drag = null; return; }
      if (!drag) return;
      const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
      if (day !== null && Math.abs(dx) > SWIPE_PX && Math.abs(dx) > 1.5 * Math.abs(dy)) setDay(day + (dx < 0 ? 1 : -1));
      else if (ev.pointerType === "touch" && Math.hypot(dx, dy) < TAP_PX) {
        // A double-tap: the browser sends no dblclick for a touch on a no-zoom surface.
        const now = performance.now();
        if (lastTap && now - lastTap.at < TAP_MS && Math.hypot(ev.clientX - lastTap.x, ev.clientY - lastTap.y) < TAP_PX) {
          lastTap = null;
          if (day === null && zoom) { zoom = null; changed(); }
        } else lastTap = { at: now, x: ev.clientX, y: ev.clientY };
      }
      drag = null;
    };
    host.addEventListener("pointerup", end);
    host.addEventListener("pointercancel", end);
  }

  // The arrow keys step the day view, unless a field has the keyboard.
  document.addEventListener("keydown", (ev) => {
    if (day === null || !r || !plots?.isConnected || ev.altKey || ev.ctrlKey || ev.metaKey) return;
    if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight") return;
    if (ev.target.closest?.("input, select, textarea, [contenteditable]")) return;
    ev.preventDefault();
    setDay(day + (ev.key === "ArrowRight" ? 1 : -1));
  });

  /** Draw the plots of computed taper `r` into `host` (rebuilt on every recompute). */
  function mount(host, taper) {
    r = taper;
    extent = taperExtent(r);
    if (day !== null) {
      const [lo, hi] = dayRange(extent);
      day = Math.max(lo, Math.min(hi, day));
    }
    bar = host.appendChild(buildBar());
    plots = host.appendChild(el("div", "tp-plots-wrap"));
    wireGestures(plots);
    draw();
  }

  function registerUrl(urlState) {
    syncUrl = () => urlState.sync(150);
    urlState.register("tpz", {
      read: () => (day === null && zoom ? fmtZoom(zoom) : null),
      write: (v) => { zoom = parseZoom(v); draw(); },
    });
    urlState.register("tpday", {
      read: () => (day !== null ? String(day) : null),
      write: (v) => { const d = parseInt(v, 10); day = Number.isFinite(d) ? d : null; draw(); },
    });
  }

  return { mount, registerUrl };
}
