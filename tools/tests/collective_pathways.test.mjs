// Unit tests for public/js/collective-pathways.js partitionPathways: the pathways a
// structure collective's panel lists as entering, leaving and inside the group.
// Run by tools/tests/test_js_units.py via `node --test`.
import test from "node:test";
import assert from "node:assert/strict";
import { partitionPathways } from "../../public/js/collective-pathways.js";

const members = ["caudate_R", "putamen_R"];
const p = (from, to, bidirectional = false) => ({ from, to, bidirectional });

test("a pathway is in, out or inside by which of its ends is a member", () => {
  const cortexIn = p("frontal_R", "caudate_R");
  const pallidumOut = p("putamen_R", "globus_pallidus_R");
  const within = p("caudate_R", "putamen_R");
  const elsewhere = p("thalamus_R", "frontal_R");
  const got = partitionPathways([cortexIn, pallidumOut, within, elsewhere], members);
  assert.deepEqual(got, { incoming: [cortexIn], outgoing: [pallidumOut], internal: [within] });
});

test("a bidirectional pathway across the boundary is listed both ways", () => {
  const recip = p("caudate_R", "thalamus_R", true);
  const got = partitionPathways([recip], members);
  assert.deepEqual(got, { incoming: [recip], outgoing: [recip], internal: [] });
});

test("the other hemisphere's twin is outside unless it is a member", () => {
  const commissural = p("caudate_R", "caudate_L");
  assert.deepEqual(partitionPathways([commissural], members).outgoing, [commissural]);
  assert.deepEqual(partitionPathways([commissural], [...members, "caudate_L"]).internal,
    [commissural]);
});
