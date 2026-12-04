// A text input's list of matching buttons (the simulation's "Add drug" / "Add receptor"
// pickers, the taper page's drug field): typing filters `items()` on their pre-folded
// text, the arrows move the highlight, Enter picks it, Escape hands over to the caller.
// One implementation so every picker folds, highlights and picks the same way. No CSS of
// its own: the hits reuse simulation.css's `.sim-hit` chips. Built with the help of
// Claude Code.

/** At most this many hits are drawn: a picker is a search, not a list. */
export const MAX_HITS = 12;

/**
 * Wire `input` to fill `hits` with up to `max` buttons.
 * @param {object} o
 * @param {HTMLInputElement} o.input
 * @param {HTMLElement} o.hits the container the buttons are drawn in
 * @param {() => {label: string, folded: string}[]} o.items the pool, `folded` already
 *   passed through `fold`
 * @param {(s: string) => string} o.fold the query's folding (js/search/query.js `foldText`)
 * @param {(item: object) => void} o.onPick
 * @param {string} o.noMatch text drawn when nothing matches
 * @param {number} [o.minChars] an empty query draws nothing below this many characters
 *   (0: the whole pool shows on an empty query)
 * @param {() => void} [o.onEscape]
 * @returns {{refresh: () => void, clear: () => void}}
 */
export function wireHitList({ input, hits, items, fold, onPick, noMatch, minChars = 0, onEscape, max = MAX_HITS }) {
  let active = -1;
  const buttons = () => [...hits.querySelectorAll(".sim-hit")];
  const setActive = (i) => {
    const all = buttons();
    active = all.length ? (i + all.length) % all.length : -1;
    all.forEach((b, j) => b.classList.toggle("active", j === active));
  };
  const clear = () => { hits.textContent = ""; active = -1; };
  const refresh = () => {
    clear();
    const raw = input.value.trim();
    if (raw.length < minChars) return;
    const q = fold(raw);
    const pool = items();
    const found = (q ? pool.filter((it) => it.folded.includes(q)) : pool).slice(0, max);
    if (!found.length) {
      const none = hits.appendChild(document.createElement("div"));
      none.className = "sim-nohit";
      none.textContent = noMatch;
      return;
    }
    for (const it of found) {
      const b = hits.appendChild(document.createElement("button"));
      b.type = "button";
      b.className = "sim-hit";
      b.textContent = it.label;
      // mousedown, not click: the input's blur (which may hide the list) runs before click.
      b.addEventListener("mousedown", (ev) => ev.preventDefault());
      b.addEventListener("click", () => onPick(it));
    }
    setActive(0);
  };
  input.addEventListener("input", refresh);
  input.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") { ev.stopPropagation(); onEscape?.(); }
    else if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
      ev.preventDefault();
      setActive(active + (ev.key === "ArrowDown" ? 1 : -1));
    } else if (ev.key === "Enter") {
      ev.preventDefault();
      buttons()[active]?.click();
    }
  });
  return { refresh, clear };
}
