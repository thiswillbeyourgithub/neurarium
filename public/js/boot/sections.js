// The accordion's sections, read off the DOM so index.html's markup is their only list
// (order included): every `.browse-section` whose `#<id>-toggle` header and `#<id>-body`
// are its direct children. The Data browser row has a toggle but no in-place body (its body
// is a detached container hosted in the details pane), so it is left out by construction.
export const browseSections = (root = document) =>
  [...root.querySelectorAll(".browse-section")]
    .map((el) => ({
      id: el.id,
      el,
      toggle: el.querySelector(`:scope > #${el.id}-toggle`),
      body: el.querySelector(`:scope > #${el.id}-body`),
    }))
    .filter((s) => s.toggle && s.body);

// The open section, or null when the accordion rests closed.
export const openSection = (root = document) =>
  browseSections(root).find((s) => s.toggle.getAttribute("aria-expanded") === "true") ?? null;
