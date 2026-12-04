// Unit tests for the route helpers in public/js/util.js: one connection name can cover
// several pathways (Striatopallidal runs from the caudate and the putamen, each mirrored),
// and search listed it once per route, so "striat" showed duplicate rows. Search now groups
// by name and the panel lists the distinct routes. Run by tools/tests/test_js_units.py.
import test from "node:test";
import assert from "node:assert/strict";
import { baseRoute, distinctRoutes } from "../../public/js/util.js";

const p = (from, to) => ({ from, to, label: "Striatopallidal (direct)" });

test("baseRoute drops the hemisphere so mirror twins share a route", () => {
  assert.equal(baseRoute(p("caudate_R", "globus_pallidus_R")), "caudate->globus_pallidus");
  assert.equal(baseRoute(p("caudate_L", "globus_pallidus_L")), "caudate->globus_pallidus");
  assert.equal(baseRoute(p("vta", "accumbens_R")), "vta->accumbens");
});

test("distinctRoutes: four mirrored arrows, two routes, the picked side first", () => {
  const picked = p("putamen_L", "globus_pallidus_L");
  const routes = distinctRoutes([
    picked,
    p("putamen_R", "globus_pallidus_R"),
    p("caudate_R", "globus_pallidus_R"),
    p("caudate_L", "globus_pallidus_L"),
  ]);
  assert.deepEqual(routes.map(baseRoute), ["putamen->globus_pallidus", "caudate->globus_pallidus"]);
  assert.equal(routes[0], picked);
  assert.deepEqual(distinctRoutes([picked]), [picked]);
});
