// Entry point of the drugs map page (drugs-map.html): load the dataset without its
// brain geometry, build the map (js/drug-map/view.js), and mirror its view into the URL
// hash like the viewer does (js/url-state.js), so a link reproduces what is on screen.
// The theme, version stamp and language switch are the same modules the viewer uses;
// nothing here touches three.js.

import { loadBrainData } from "./data.js";
import { createUrlState } from "./url-state.js";
import { createTheme } from "./theme.js";
import { stampVersion } from "./boot/version-stamp.js";
import { wireThemeButton } from "./boot/header-toggles.js";
import { createDrugMap } from "./drug-map/view.js";
import { OPENING_PRESET, PRESETS, presetView } from "./drug-map/presets.js";
import { viewerUrl, readmeUrl } from "./drug-map/site.js";
import { showDevNotice } from "./dev-notice.js";

const { t, tHtml, lang } = window.__I18N__;

async function main() {
  stampVersion();
  wireThemeButton(createTheme());
  // Rendered here rather than by i18n.js's data-i18n-html pass, which runs at
  // DOMContentLoaded and would overwrite a link filled before it with the bare template.
  document.getElementById("dmp-intro").innerHTML = tHtml("drugmap.page.intro", { url: viewerUrl(lang) });
  document.getElementById("dmp-viewer").href = viewerUrl(lang);
  document.getElementById("dmp-readme").href = readmeUrl(lang);
  showDevNotice();

  let data;
  try {
    data = await loadBrainData("data", null, { shapes: false });
  } catch (err) {
    console.error(err);
    window.showErrorBanner?.(t("status.loadError", { msg: err.message }));
    return;
  }

  const urlState = createUrlState();
  // A link naming no map key (every one starts with "dm") opens on the opening preset; a
  // link that names some applies them over the defaults, as when it was written.
  const named = [...new URLSearchParams(window.location.hash.replace(/^#/, "")).keys()]
    .some((k) => k.startsWith("dm"));
  const start = named ? null : presetView(PRESETS.find((p) => p.id === OPENING_PRESET));
  const drugMap = createDrugMap({ data, onChange: () => urlState.sync(), start });
  drugMap.registerUrl(urlState);
  // Apply the incoming link before the first draw (each applied key re-renders, but a
  // newer render cancels an older one, so only the last is drawn), then follow later
  // hash edits.
  urlState.applyHash();
  urlState.start();
  drugMap.render();
}

main();
