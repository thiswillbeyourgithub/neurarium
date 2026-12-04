// Entry point of the taper planner page (taper.html, BETA): load the dataset without the
// brain geometry, build the form (js/taper/form.js), and redraw the plan, plots and
// prescription (js/taper/compute.js, chart.js, report.js) after every edit. Same theme,
// version stamp, language switch and URL-hash mirror as the drugs map page
// (js/drugs-map-main.js). Built with the help of Claude Code.

import { loadBrainData } from "../data.js";
import { createUrlState } from "../url-state.js";
import { createTheme } from "../theme.js";
import { stampVersion } from "../boot/version-stamp.js";
import { wireThemeButton } from "../boot/header-toggles.js";
import { showDevNotice } from "../dev-notice.js";
import { viewerUrl } from "../drug-map/site.js";
import { el } from "../drug-map/dom.js";
import { unitLabel } from "./params.js";
import { computeTaper } from "./compute.js";
import { createTaperView } from "./view.js";
import { buildReport } from "./report.js";
import { createTaperForm } from "./form.js";

const { t, tHtml, lang } = window.__I18N__;

function draw(out, form, addonsBySlot, view) {
  const drug = form.drug();
  out.replaceChildren();
  if (!drug) {
    out.appendChild(el("p", "tp-empty", t("taper.empty")));
    return;
  }
  const r = computeTaper(drug, form.state, unitLabel, addonsBySlot);
  if (r.error) {
    out.appendChild(el("p", "tp-error", t(`taper.error.${r.error}`)));
    return;
  }
  form.hint(r);
  const plots = out.appendChild(el("section", "tp-section tp-plots"));
  plots.appendChild(el("h2", null, t("taper.chart.title")));
  plots.appendChild(el("p", "tp-note", t("taper.chart.note")));
  view.mount(plots, r);
  out.appendChild(buildReport(r, t));
}

async function main() {
  stampVersion();
  wireThemeButton(createTheme());
  // Rendered here rather than by i18n.js's data-i18n-html pass, which runs on
  // DOMContentLoaded and would overwrite the link filled in before it.
  document.getElementById("tp-intro").innerHTML = tHtml("taper.intro", { url: viewerUrl(lang) });
  document.getElementById("tp-viewer").href = viewerUrl(lang);
  showDevNotice();

  let data;
  try {
    data = await loadBrainData("data", null, { shapes: false });
  } catch (err) {
    console.error(err);
    window.showErrorBanner?.(t("status.loadError", { msg: err.message }));
    return;
  }
  const controls = document.getElementById("tp-form");
  const out = document.getElementById("tp-out");
  const form = createTaperForm(controls, data.drugs, { t, onChange: () => draw(out, form, data.addonsBySlot, view) });
  const view = createTaperView({ t });
  const urlState = createUrlState();
  form.registerUrl(urlState);
  view.registerUrl(urlState);
  urlState.applyHash();
  urlState.start();
  form.render();
  draw(out, form, data.addonsBySlot, view);
}

main();
