// The Separate amount's single writer, and the launch decision that uses it. Pure (no
// three.js, no DOM beyond the slider it is handed), so tools/tests/spread.test.mjs runs it.
//
// Why one writer: the slider, the region layout and the URL `explode=` key are three
// copies of one number. Several things move it (a drag, a link, the assemble intro, the
// auto-spread of a deep focus, the tour's demo sweep), and each used to write some of
// the copies itself, so one of them could drift: a link restoring `explode=1` followed by
// the intro (or the animations-off reset) left the slider at 100% over an assembled brain.
// Every write now goes through `set`, which updates all three, and an animation `claim`s
// the spread so starting one stops whichever was driving it before.

/**
 * @param {{slider: {value: string}, layout: (amount: number, fast: boolean) => void,
 *   onChange?: () => void}} deps `layout` re-lays out the regions (applyExplode),
 *   `onChange` refreshes the URL (debounced by url-state)
 */
export function createSpread({ slider, layout, onChange }) {
  let owner = null; // the stop() of the animation now driving the spread, if any
  return {
    /** The current amount, 0 (assembled) .. 1 (fully separated). */
    get: () => parseFloat(slider.value),
    /** Write `amount` everywhere: slider, layout, URL. `fast` = cheap arrow re-fit. */
    set(amount, fast = false) {
      slider.value = String(amount);
      layout(amount, fast);
      if (onChange) onChange();
    },
    /** An animation takes over the spread (null = the user did, by hand or link):
     *  whichever animation was driving it is stopped first, so two never fight. */
    claim(stop) {
      const prev = owner;
      owner = stop;
      if (prev && prev !== stop) prev();
    },
    /** An animation finished by itself: give the spread back. */
    release(stop) {
      if (owner === stop) owner = null;
    },
  };
}

/**
 * What the launch click does, given how the page was opened.
 * - `pinned`: a `?explode=` query (screenshots, deep-link captures) fixed the amount.
 * - `restored`: the hash restored a view (`#tabs=...&explode=1`): that view stands, so
 *   no intro is played over it and nothing resets the spread.
 * - `framed`: the restored view placed the camera itself (a focus or a `cam=`), so the
 *   default framing must not undo it.
 * @param {{pinned: boolean, restored: boolean, framed: boolean, animations: boolean}} s
 * @returns {{frame: boolean, intro: boolean, assemble: boolean, settle: null | "now" | "completed"}}
 *   `frame`: seat the default framing; `intro`: play the assemble; `assemble`: put the
 *   brain together at once; `settle`: settle the launch gate now (`now`, no tour) or as
 *   a completed launch (`completed`, the tour may follow); null when the intro will.
 */
export function launchPlan({ pinned, restored, framed, animations }) {
  if (pinned) return { frame: false, intro: false, assemble: false, settle: "now" };
  if (restored) return { frame: !framed, intro: false, assemble: false, settle: "now" };
  if (animations) return { frame: true, intro: true, assemble: false, settle: null };
  return { frame: true, intro: false, assemble: true, settle: "completed" };
}
