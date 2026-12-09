// Single source of truth for the decorative-animation settings, read by every
// animated module so they all agree on one state. Three independent knobs:
//
//   - enabled: the user's "Animations" toggle (a Controls checkbox). When off, the
//     eye-candy motion stops (the assemble intro is skipped, the receptor/drug gem
//     dots stop twinkling and hold a static frame, the drug surface wash and the
//     circuit traveling pulse don't run) while the *content* still shows: focusing
//     a receptor/drug/circuit still lights its regions/arrows, just without motion.
//     Every page load starts OFF, whatever was ticked last visit: the choice lasts
//     for the session only and is never persisted (an `anim=1` URL key turns it on).
//
//   - quality: 0..1, the adaptive-rendering level (see createAdaptiveQuality in
//     js/main.js). The render loop drives it DOWN when it measures dropped frames
//     and back UP once they recover, so a weak GPU degrades gracefully instead of
//     stuttering. 1 = full detail. The renderer scales its devicePixelRatio by it
//     (the dominant cost lever) and the gem/bead builders scale their counts by it.
//     NOT persisted: it is a live measurement of this session's hardware, re-learned
//     each load (a resize / GPU-state change should be free to re-raise it).
//
//   - speed: the user's animation-speed multiplier (a Settings slider that surfaces
//     only while an animation is showing). 1 = the reference (baked) pace; the slider's
//     midpoint maps to 1 and its ends to [0.25x, 4x]. Every animated module multiplies
//     its per-frame time delta by this, so a live change re-paces without a phase jump.
//     Persisted to localStorage (an explicit preference, not a measurement).
//
// No dependency: a tiny observable holding two numbers. Modules import the shared
// `animSettings` singleton; nothing here touches three.js or the DOM, prefs.js holds
// the speed's persistence.

import { loadString, saveString } from "./prefs.js";

const SPEED_KEY = "neurarium.animspeed";

/** Speed multiplier bounds. 1 = the reference (baked) pace; the Settings slider maps its
 *  midpoint to 1 and its ends to these, so "50%" reads as the normal speed. */
const SPEED_MIN = 0.25;
const SPEED_MAX = 4;

function loadSpeed() {
  // A missing or unreadable value parses to NaN: the reference speed then.
  const v = parseFloat(loadString(SPEED_KEY));
  return Number.isFinite(v) ? Math.max(SPEED_MIN, Math.min(SPEED_MAX, v)) : 1;
}

/** Animations start off on every load (see the header). */
const DEFAULT_ENABLED = false;

let enabled = DEFAULT_ENABLED;
let quality = 1;
let speed = loadSpeed();
const subs = new Set();

function notify() {
  for (const fn of subs) fn();
}

export const animSettings = {
  /** Whether decorative animations run at all (the user's toggle). */
  get enabled() {
    return enabled;
  },
  /** Flip the toggle for this session (never persisted) and notify subscribers on a change. */
  setEnabled(v) {
    v = !!v;
    if (v === enabled) return;
    enabled = v;
    notify();
  },
  /** The load-time state, for the URL key's default. */
  get defaultEnabled() {
    return DEFAULT_ENABLED;
  },

  /** The adaptive quality level, 0..1 (1 = full detail). */
  get quality() {
    return quality;
  },
  /** Set the quality level (clamped 0..1). Silent: the adaptive controller owns the
   *  side effects (devicePixelRatio + repaint), so a change here notifies no one. */
  setQuality(q) {
    quality = Math.max(0, Math.min(1, q));
  },

  /** The user's animation-speed multiplier (1 = the reference pace). Read live each
   *  frame by every animated module, so a change takes effect immediately. */
  get speed() {
    return speed;
  },
  /** Set the speed multiplier (clamped to [SPEED_MIN, SPEED_MAX]) and persist it. Silent: the modules read `speed` live, so no subscriber needs waking. */
  setSpeed(v) {
    speed = Math.max(SPEED_MIN, Math.min(SPEED_MAX, Number(v) || 1));
    saveString(SPEED_KEY, speed);
  },
  /** The speed slider's bounds, so the UI's log mapping stays in sync with this module. */
  get speedRange() {
    return { min: SPEED_MIN, max: SPEED_MAX };
  },

  /** Subscribe to `enabled` changes; returns an unsubscribe fn. */
  subscribe(fn) {
    subs.add(fn);
    return () => subs.delete(fn);
  },
};
