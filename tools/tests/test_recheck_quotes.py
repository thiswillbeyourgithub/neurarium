#!/usr/bin/env python
"""Unit tests for tools/sourcing/recheck_quotes.py's corpus -> page-dir map.

Stdlib ``unittest`` only (no deps). Runnable directly::

    python tools/tests/test_recheck_quotes.py

pytest-discoverable. The regression guarded here: the map used to be hardcoded in
the script and covered only the six corpora that existed when it was written, so
``build`` died with a ``KeyError`` on the first quote from corpus #9-#12. It now
reads ``meta.source_corpora``, which the generator already emits, and this test
holds the two halves together as new corpora are added.

Built with the help of Claude Code.
"""

import argparse
import inspect
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools" / "sourcing"))
import recheck_quotes as R  # noqa: E402

CORPORA = json.loads(
    (REPO_ROOT / "public" / "data" / "meta.json").read_text(encoding="utf-8")
)["source_corpora"]


class PageDirTest(unittest.TestCase):

    def test_every_paged_corpus_is_covered(self):
        paged = {name for name, entry in CORPORA.items() if entry.get("pages_dir")}
        self.assertEqual(set(R.PAGE_DIR), paged)
        self.assertGreater(len(paged), 6, "the stale hardcoded map had six entries")

    def test_a_csv_corpus_is_absent_rather_than_pointing_nowhere(self):
        for name, entry in CORPORA.items():
            if entry.get("csv") and not entry.get("pages_dir"):
                self.assertNotIn(name, R.PAGE_DIR)

    def test_each_path_is_the_one_the_registry_states(self):
        for name, path in R.PAGE_DIR.items():
            self.assertEqual(path, CORPORA[name]["pages_dir"])




class ClaimReconstructionTest(unittest.TestCase):
    """The kinds that had never been rechecked must reach the judge as real claims.

    ``reconstruct_claims`` folds any quote it cannot place into a generic claim, and for
    a long while that fallback read "this quote substantiates a receptor/target mechanism
    classification" -- which a brand name or a half-life does not. Those kinds sat at 0%
    stamped, and had a pass run over them it would have asked the judge the wrong
    question. So: every one of them is reconstructed, and named.
    """

    @classmethod
    def setUpClass(cls):
        quotes = {q["id"]: q for q in R._jsonl("quotes.jsonl")}
        cls.claims, cls.kinds = R.reconstruct_claims(quotes)

    def _one(self, kind):
        got = [q for q, k in self.kinds.items() if k == kind]
        self.assertTrue(got, f"no quote reconstructed as {kind}")
        return got

    def test_brands_half_lives_and_metabolites_are_reconstructed(self):
        for kind in ("drug_brands", "drug_half_life", "drug_tmax", "drug_metabolites",
                     "drug_metabolite_bindings", "drug_metabolite_enzyme",
                     "drug_enzymes", "addons"):
            self._one(kind)

    def test_a_brand_claim_names_the_brand(self):
        drug = next(d for d in R._jsonl("drugs.jsonl") if d.get("brands"))
        brand = drug["brands"][0]
        qid = brand["sources"][0]["quote_id"]
        self.assertIn(brand["name"], " ".join(self.claims[qid]))
        self.assertEqual(self.kinds[qid], "drug_brands")

    def test_a_half_life_claim_names_the_duration(self):
        drug = next(d for d in R._jsonl("drugs.jsonl")
                    if d.get("half_life_sources") and d.get("half_life"))
        qid = drug["half_life_sources"][0]["quote_id"]
        self.assertIn(R._hours(drug["half_life"]), " ".join(self.claims[qid]))

    def test_a_tmax_claim_names_the_duration(self):
        # Same guarantee as the T½ claim above, for the other end of the curve: a judge
        # shown "reaches its peak ... " must see WHICH duration is being claimed, or it
        # can only check that the sentence is about a peak at all.
        drug = next(d for d in R._jsonl("drugs.jsonl")
                    if d.get("tmax_sources") and d.get("tmax"))
        qid = drug["tmax_sources"][0]["quote_id"]
        self.assertIn(R._hours(drug["tmax"]), " ".join(self.claims[qid]))
        self.assertEqual(self.kinds[qid], "drug_tmax")

    def test_a_claim_several_quotes_share_says_so(self):
        # A judge shown one quote beside a claim that two quotes back TOGETHER rejects a
        # citation that carries its share: 5-HT1B's synaptic="both" is one presynaptic
        # quote plus one postsynaptic one, and neither alone says "both". That cost two
        # good quotes a green check once, so the claim now states the arrangement.
        import collections
        per_site = collections.defaultdict(set)
        for qid, texts in self.claims.items():
            for text in texts:
                if " | " in text:
                    per_site[text.split(" | ", 1)[0]].add(qid)
        shared = {s for s, q in per_site.items() if len(q) > 1}
        self.assertTrue(shared, "no co-cited site in the dataset to check against")
        for site in shared:
            for qid in per_site[site]:
                text = next(t for t in self.claims[qid] if t.startswith(site + " | "))
                self.assertIn("cited here alongside", text, f"{qid} at {site}")
        for site, qids in per_site.items():
            if len(qids) == 1:
                qid = next(iter(qids))
                text = next(t for t in self.claims[qid] if t.startswith(site + " | "))
                self.assertNotIn("cited here alongside", text, f"{qid} at {site}")

    def test_the_unreconstructed_placeholder_is_not_a_shared_claim(self):
        # It is one sentence printed over every quote the walk could not reach, not a
        # claim any of them share. Counting it told a modafinil quote it was "cited
        # alongside 691 other quote(s)", and the judge rejected it on that reading.
        import recheck_quotes as R
        generic = [t for texts in self.claims.values() for t in texts
                   if t.startswith(R.UNRECONSTRUCTED_CLAIM[:60])]
        self.assertTrue(generic, "no unreconstructed quote in the dataset to check")
        self.assertGreater(len(generic), 1, "one alone could not collide anyway")
        for text in generic:
            self.assertNotIn("cited here alongside", text)

    def test_only_disputed_restricts_the_way_only_flagged_does(self):
        # --disputed is ADDITIVE (judge these too). Settling a disagreement needs the
        # restrictive form, or the build hands you all 3000 quotes to re-read for the
        # sake of two. The two "only" flags share one loop so they cannot drift apart.
        import argparse
        import recheck_quotes as R
        src = inspect.getsource(R._select)
        self.assertIn("only_disputed", src)
        parser = argparse.ArgumentParser()
        parser.add_argument("--only-flagged", action="store_true")
        parser.add_argument("--only-disputed", action="store_true")
        ns = parser.parse_args(["--only-disputed"])
        self.assertTrue(ns.only_disputed)
        self.assertFalse(ns.only_flagged)

    def test_nothing_in_those_kinds_falls_back_to_the_generic_claim(self):
        scoped = {"drug_brands", "drug_half_life", "drug_tmax", "drug_metabolites",
                  "drug_metabolite_bindings"}
        for qid, kind in self.kinds.items():
            if kind in scoped:
                self.assertNotIn("could not be reconstructed",
                                 " ".join(self.claims[qid]), qid)


class ApplyMergeTest(unittest.TestCase):
    """A scoped pass must not wipe the stamps it did not re-judge.

    ``apply`` used to write ``quote_llm.json`` from this pass's verdicts alone, which was
    harmless while every run covered the whole corpus and destructive the moment
    ``build --kinds`` narrowed one: the 759 quotes an earlier pass confirmed would have
    been dropped by a pass that only looked at brands.
    """

    def test_merge_keeps_untouched_stamps_and_demotes_a_failed_recheck(self):
        quotes = [q for q in R._jsonl("quotes.jsonl")][:3]
        keep, demote, promote = (q["id"] for q in quotes)
        with tempfile.TemporaryDirectory() as tmp:
            cache, batches = Path(tmp) / "cache", Path(tmp) / "batches"
            cache.mkdir(), batches.mkdir()
            (cache / "quote_llm.json").write_text(
                json.dumps({keep: {"*": "sonnet"}, demote: {"*": "sonnet"}}), encoding="utf-8")
            (cache / "quote_recheck_flagged.json").write_text(
                json.dumps([{"qid": keep, "note": "an older flag"},
                            {"qid": promote, "note": "this pass re-judged it"}]),
                encoding="utf-8")
            (batches / "batch_0.json").write_text(
                json.dumps({"pages": {}, "items": [{"qid": promote, "page_ref": "x:1",
                                                    "quote": "q", "claims": ["c"]}]}),
                encoding="utf-8")
            verdicts = Path(tmp) / "v.json"
            verdicts.write_text(json.dumps({"verdicts": {
                demote: {"present": True, "supports": False, "note": "does not attribute"},
                promote: {"present": True, "supports": True}}}), encoding="utf-8")

            old_cache = R.CACHE
            R.CACHE = str(cache)
            try:
                R.cmd_apply(argparse.Namespace(batches=str(batches),
                                               verdicts=str(verdicts), llm="sonnet"))
            finally:
                R.CACHE = old_cache

            stamped = json.loads((cache / "quote_llm.json").read_text(encoding="utf-8"))
            flagged = json.loads(
                (cache / "quote_recheck_flagged.json").read_text(encoding="utf-8"))
        self.assertEqual(stamped.get(keep), {"*": "sonnet"}, "an untouched stamp was dropped")
        self.assertNotIn(demote, stamped, "a failed recheck kept its stamp")
        self.assertEqual(stamped.get(promote), {"*": "sonnet"})
        self.assertIn(keep, [f["qid"] for f in flagged], "an untouched flag was dropped")
        self.assertIn(demote, [f["qid"] for f in flagged])
        self.assertNotIn(promote, [f["qid"] for f in flagged],
                         "a flag this pass cleared was carried over")

    def test_a_flag_on_a_quote_nobody_cites_any_more_is_dropped(self):
        # A rejected quote is either dropped or repaired into a different sentence, and
        # the id is a content hash, so both leave the old id uncited. Left in the file it
        # is re-proposed by every pass for ever and reads as an item nothing can close.
        quotes = [q for q in R._jsonl("quotes.jsonl")][:2]
        live, judged = (q["id"] for q in quotes)
        with tempfile.TemporaryDirectory() as tmp:
            cache, batches = Path(tmp) / "cache", Path(tmp) / "batches"
            cache.mkdir(), batches.mkdir()
            (cache / "quote_recheck_flagged.json").write_text(
                json.dumps([{"qid": live, "note": "still cited, still open"},
                            {"qid": "q_goneforever", "note": "its sentence was dropped"}]),
                encoding="utf-8")
            (batches / "batch_0.json").write_text(
                json.dumps({"pages": {}, "items": [{"qid": judged, "page_ref": "x:1",
                                                    "quote": "q", "claims": ["c"]}]}),
                encoding="utf-8")
            verdicts = Path(tmp) / "v.json"
            verdicts.write_text(json.dumps({"verdicts": {
                judged: {"present": True, "supports": True}}}), encoding="utf-8")
            old = R.CACHE
            try:
                R.CACHE = str(cache)
                R.cmd_apply(argparse.Namespace(batches=str(batches),
                                               verdicts=str(verdicts), llm="sonnet"))
            finally:
                R.CACHE = old
            flagged = {f["qid"] for f in json.loads(
                (cache / "quote_recheck_flagged.json").read_text(encoding="utf-8"))}
            self.assertEqual(flagged, {live})


    def test_a_split_flag_whose_rejected_sites_no_longer_cite_it_is_dropped(self):
        # A split verdict flags only its rejected sites; once demote_quotes.py removed the
        # source there the quote is still cited elsewhere, so the qid prune keeps the row
        # and it lingers as an open item (three did, from the excretion and demographics
        # passes). A row whose rejected site still cites the quote stays.
        quotes = [q for q in R._jsonl("quotes.jsonl")][:3]
        done, open_, judged = (q["id"] for q in quotes)
        with tempfile.TemporaryDirectory() as tmp:
            cache, batches = Path(tmp) / "cache", Path(tmp) / "batches"
            cache.mkdir(), batches.mkdir()
            (cache / "quote_recheck_flagged.json").write_text(json.dumps([
                {"qid": done, "sites": ["drug:x/a"], "note": "already demoted"},
                {"qid": open_, "sites": ["drug:x/b"], "note": "still to demote"}]),
                encoding="utf-8")
            (batches / "batch_0.json").write_text(
                json.dumps({"pages": {}, "items": [{"qid": judged, "page_ref": "x:1",
                                                    "quote": "q", "claims": ["c"]}]}),
                encoding="utf-8")
            verdicts = Path(tmp) / "v.json"
            verdicts.write_text(json.dumps({"verdicts": {
                judged: {"present": True, "supports": True}}}), encoding="utf-8")
            old, old_cited = R.CACHE, R._cited_sites
            try:
                R.CACHE = str(cache)
                R._cited_sites = lambda _q: {done: {"drug:x/keep"},
                                             open_: {"drug:x/keep", "drug:x/b"}}
                R.cmd_apply(argparse.Namespace(batches=str(batches),
                                               verdicts=str(verdicts), llm="sonnet"))
            finally:
                R.CACHE, R._cited_sites = old, old_cited
            flagged = {f["qid"] for f in json.loads(
                (cache / "quote_recheck_flagged.json").read_text(encoding="utf-8"))}
            self.assertEqual(flagged, {open_})

class InlineStampCollisionTest(unittest.TestCase):
    """One excerpt cited at two sites, one carrying an inline ``llm`` judge stamp and one
    not (scopolamine's grapefruit sentence: judged at its CYP site, new at its food site),
    is the same quote node keeping the strongest stamp, not a quote id collision."""

    QUOTE = "Grapefruit juice decreases metabolism of the drug (test fixture)."

    def setUp(self):
        from data_generators import quote_table as QT
        self.QT = QT
        self.saved = dict(QT.QUOTES)

    def tearDown(self):
        self.QT.QUOTES.clear()
        self.QT.QUOTES.update(self.saved)

    def _src(self, **extra):
        return {"corpus": "wikipedia_pharm", "page": "x", "quote": self.QUOTE,
                "provenance": "verified", **extra}

    def test_stamped_then_unstamped_merges(self):
        a = self.QT.externalize_quotes(self._src(llm="opus"))
        b = self.QT.externalize_quotes(self._src())
        self.assertEqual(a["quote_id"], b["quote_id"])
        self.assertEqual(self.QT.QUOTES[a["quote_id"]].get("llm"), "opus")

    def test_unstamped_then_stamped_merges(self):
        a = self.QT.externalize_quotes(self._src())
        self.QT.externalize_quotes(self._src(llm="opus"))
        self.assertEqual(self.QT.QUOTES[a["quote_id"]].get("llm"), "opus")

    def test_a_real_difference_still_raises(self):
        a = self.QT.externalize_quotes(self._src(species="Rat"))
        self.QT.QUOTES[a["quote_id"]] = {**self.QT.QUOTES[a["quote_id"]], "page": "other"}
        with self.assertRaises(ValueError):
            self.QT.externalize_quotes(self._src(species="Rat"))


class SiteKeyedJudgeTest(unittest.TestCase):
    """A judge verdict covers the claim(s) it was shown, never a claim added later.

    The bug this guards: stamps were keyed by quote id, so when sibutramine's "has these
    metabolites" sentence was later reused to back new metabolite *binding* claims, those
    citations silently read as judged although no judge had ever weighed the sentence
    against them. A stamp is now ``{quote id: {citation site: model}}``.
    """

    def _cite(self, quote, site):
        from data_generators import quote_table as QT
        ref = QT.externalize_quotes({"corpus": "stahl", "page": 1, "quote": quote,
                                     "provenance": "verified"})
        return ref, site

    def test_a_site_the_judge_never_saw_reads_unjudged(self):
        from data_generators import quote_table as QT
        judged_site = "drug:sibutramine/metabolites[desmethylsibutramine]"
        new_site = "metabolite:desmethylsibutramine/bindings[sert:reuptake_inhibitor]"
        a, _ = self._cite("Sibutramine has active metabolites.", judged_site)
        b, _ = self._cite("Sibutramine has active metabolites.", new_site)
        saved = dict(QT._LLM_OVERRIDES)
        QT._LLM_OVERRIDES.clear()
        QT._LLM_OVERRIDES[a["quote_id"]] = {judged_site: "opus"}
        try:
            QT.finalize_citations([a, b], {id(a): judged_site, id(b): new_site})
        finally:
            QT._LLM_OVERRIDES.clear()
            QT._LLM_OVERRIDES.update(saved)
        self.assertEqual(a["pipeline"], "page_llm_judged")
        self.assertEqual(b["pipeline"], "page_llm",
                         "a new claim inherited a verdict given on another claim")
        self.assertFalse([k for k in a if k.startswith("_")], "transient keys leaked")

    def test_apply_keys_the_stamp_to_the_sites_shown(self):
        qid = next(q["id"] for q in R._jsonl("quotes.jsonl"))
        with tempfile.TemporaryDirectory() as tmp:
            cache, batches = Path(tmp) / "cache", Path(tmp) / "batches"
            cache.mkdir(), batches.mkdir()
            (cache / "quote_llm.json").write_text(
                json.dumps({qid: {"drug:a/half_life": "sonnet"}}), encoding="utf-8")
            (batches / "batch_0.json").write_text(json.dumps({"pages": {}, "items": [
                {"qid": qid, "page_ref": "x:1", "quote": "q",
                 "claims": ["drug:a/tmax | Drug A peaks at 2 h."]}]}), encoding="utf-8")
            verdicts = Path(tmp) / "v.json"
            verdicts.write_text(json.dumps({"verdicts": {
                qid: {"present": True, "supports": True}}}), encoding="utf-8")
            old = R.CACHE
            try:
                R.CACHE = str(cache)
                R.cmd_apply(argparse.Namespace(batches=str(batches),
                                               verdicts=str(verdicts), llm="opus"))
            finally:
                R.CACHE = old
            stamped = json.loads((cache / "quote_llm.json").read_text(encoding="utf-8"))
        self.assertEqual(stamped[qid], {"drug:a/half_life": "sonnet", "drug:a/tmax": "opus"})

    def test_a_split_verdict_stamps_the_rest_and_flags_only_the_rejected_site(self):
        qid = next(q["id"] for q in R._jsonl("quotes.jsonl"))
        with tempfile.TemporaryDirectory() as tmp:
            cache, batches = Path(tmp) / "cache", Path(tmp) / "batches"
            cache.mkdir(), batches.mkdir()
            (cache / "quote_llm.json").write_text(
                json.dumps({qid: {"drug:a/bindings[d2:antagonist]": "sonnet"}}),
                encoding="utf-8")
            (batches / "batch_0.json").write_text(json.dumps({"pages": {}, "items": [
                {"qid": qid, "page_ref": "x:1", "quote": "q", "claims": [
                    "drug:a/bindings[d2:antagonist] | Drug A blocks D2.",
                    "drug:a/bindings[d2:partial_agonist] | Drug A is a D2 partial agonist."]}]}),
                encoding="utf-8")
            verdicts = Path(tmp) / "v.json"
            verdicts.write_text(json.dumps({"verdicts": {qid: {
                "present": True, "supports": False, "note": "partial agonism only",
                "rejected_sites": ["drug:a/bindings[d2:antagonist]"]}}}), encoding="utf-8")
            old = R.CACHE
            try:
                R.CACHE = str(cache)
                R.cmd_apply(argparse.Namespace(batches=str(batches),
                                               verdicts=str(verdicts), llm="opus"))
            finally:
                R.CACHE = old
            read = lambda n: json.loads((cache / n).read_text(encoding="utf-8"))
            stamped, flagged = read("quote_llm.json"), read("quote_recheck_flagged.json")
        self.assertEqual(stamped[qid], {"drug:a/bindings[d2:partial_agonist]": "opus"})
        self.assertEqual([f.get("sites") for f in flagged],
                         [["drug:a/bindings[d2:antagonist]"]])

    def test_the_emitted_data_carries_no_quote_level_stamp_leak(self):
        # Every emitted citation is finalized: no transient key survives the write.
        for name in ("drugs.jsonl", "projections.jsonl", "receptors.jsonl"):
            text = (Path(R.DATA) / name).read_text(encoding="utf-8")
            self.assertNotIn('"_extraction"', text, name)


class _ApplyHelper:
    """Run ``apply`` over one quote stamped ``prior``, returning the three caches."""

    def _apply(self, tmp, prior, verdict, llm):
        qid = next(q["id"] for q in R._jsonl("quotes.jsonl"))
        cache, batches = Path(tmp) / "cache", Path(tmp) / "batches"
        cache.mkdir(), batches.mkdir()
        (cache / "quote_llm.json").write_text(json.dumps({qid: {"*": prior}}),
                                              encoding="utf-8")
        (batches / "batch_0.json").write_text(
            json.dumps({"pages": {}, "items": [{"qid": qid, "page_ref": "x:1",
                                               "quote": "q", "claims": ["c"]}]}),
            encoding="utf-8")
        verdicts = Path(tmp) / "v.json"
        verdicts.write_text(json.dumps({"verdicts": {qid: verdict}}), encoding="utf-8")
        old_cache = R.CACHE
        R.CACHE = str(cache)
        try:
            R.cmd_apply(argparse.Namespace(batches=str(batches),
                                           verdicts=str(verdicts), llm=llm))
        finally:
            R.CACHE = old_cache
        read = lambda name: json.loads((cache / name).read_text(encoding="utf-8"))
        # Flattened to the one site these claims carry (no `site | ` prefix -> "*").
        stamps = {q: v.get("*") for q, v in read("quote_llm.json").items()}
        return qid, stamps, read("quote_recheck_flagged.json"), \
            read("quote_recheck_disputed.json")


class SecondReadTest(_ApplyHelper, unittest.TestCase):
    """A second, weaker model reading a quote can corroborate it or dispute it, never
    silently demote it.

    The user's rule is that no LLM-picked quote ships unjudged by Sonnet or better, and
    the corollary is that a quote Opus already confirmed does not become *less* trusted
    because Sonnet read it too. So a confirming second pass keeps the stronger stamp, and
    a contradicting one parks the quote in ``quote_recheck_disputed.json`` until the
    stronger model is asked again.
    """

    def test_a_weaker_confirming_read_keeps_the_stronger_stamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            qid, stamped, flagged, disputed = self._apply(
                tmp, "opus", {"present": True, "supports": True}, "sonnet")
        self.assertEqual(stamped.get(qid), "opus", "a corroboration demoted the stamp")
        self.assertEqual(flagged, [])
        self.assertEqual(disputed, [])

    def test_a_weaker_doubting_read_disputes_rather_than_demotes(self):
        with tempfile.TemporaryDirectory() as tmp:
            qid, stamped, flagged, disputed = self._apply(
                tmp, "opus", {"present": True, "supports": False, "note": "no"}, "sonnet")
        self.assertEqual(stamped.get(qid), "opus", "a disagreement demoted on its own")
        self.assertEqual(flagged, [], "a disagreement was reported as a settled failure")
        self.assertEqual([d["qid"] for d in disputed], [qid])
        self.assertEqual(disputed[0]["doubted_by"], "sonnet")

    def test_the_stamping_model_settling_it_demotes_and_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            qid, stamped, flagged, disputed = self._apply(
                tmp, "opus", {"present": True, "supports": False, "note": "no"}, "opus")
        self.assertNotIn(qid, stamped, "the model that stamped it could not un-stamp it")
        self.assertEqual([f["qid"] for f in flagged], [qid])
        self.assertEqual(disputed, [])

    def test_a_stronger_confirming_read_upgrades_the_stamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            qid, stamped, _, _ = self._apply(
                tmp, "haiku", {"present": True, "supports": True}, "sonnet")
        self.assertEqual(stamped.get(qid), "sonnet")


class VisionJudgeTest(_ApplyHelper, unittest.TestCase):
    """mistral-large-4, the vision-capable judge image-transcribed quotes need.

    It joins SOURCING_LLMS between mistral-5-flash (text-only) and sonnet: strong
    enough to settle a flash stamp, never strong enough to demote a sonnet one.
    """

    def test_ranked_between_flash_and_sonnet(self):
        rank = R.LLM_RANK
        self.assertIn("mistral-large-4", rank)
        self.assertLess(rank["mistral-5-flash"], rank["mistral-large-4"])
        self.assertLess(rank["mistral-large-4"], rank["sonnet"])

    def test_a_confirming_vision_read_upgrades_a_flash_stamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            qid, stamped, flagged, disputed = self._apply(
                tmp, "mistral-5-flash", {"present": True, "supports": True},
                "mistral-large-4")
        self.assertEqual(stamped.get(qid), "mistral-large-4")
        self.assertEqual(flagged, [])
        self.assertEqual(disputed, [])

    def test_a_vision_doubt_disputes_rather_than_demotes_a_sonnet_stamp(self):
        # The dispute outcome below holds only because mistral-large-4 is a
        # RECOGNIZED judge ranked below sonnet: cmd_apply gives an unranked
        # model rank -1 (LLM_RANK.get(llm, -1)), which would produce the same
        # dispute by accident. Pin the rank inside the scenario; pre-fix this
        # line raises KeyError, which is what makes the test prove the
        # placement instead of passing on the unknown-model default.
        self.assertLess(R.LLM_RANK["mistral-large-4"], R.LLM_RANK["sonnet"])
        with tempfile.TemporaryDirectory() as tmp:
            qid, stamped, flagged, disputed = self._apply(
                tmp, "sonnet", {"present": True, "supports": False, "note": "no"},
                "mistral-large-4")
        self.assertEqual(stamped.get(qid), "sonnet")
        self.assertEqual(flagged, [])
        self.assertEqual([d["qid"] for d in disputed], [qid])
        self.assertEqual(disputed[0]["doubted_by"], "mistral-large-4")


class DoubtsAlreadyRecordedTest(unittest.TestCase):
    """A judge must be told what the dataset already concedes about a claim.

    Without it the judge re-derives the doubt and calls it a rejection: a Kandel
    sentence describing a diffuse system's whole sweep was rejected for not naming one
    pathway, which is precisely the `blanket_claim` those arrows already carry. Acting
    on that verdict would have demoted a citation over something the dataset was
    already honest about.
    """

    def test_an_unflagged_node_adds_nothing(self):
        self.assertEqual(R._doubts({"target": "d2"}), "")
        self.assertEqual(R._doubts({"uncertainty": []}), "")
        self.assertEqual(R._doubts(None), "")

    def test_a_flag_arrives_with_the_words_a_reader_is_shown(self):
        out = R._doubts({"uncertainty": [{"kind": "side_effect_rule"}]})
        self.assertIn("side_effect_rule", out)
        self.assertIn(R.UNCERTAINTY_REASONS["side_effect_rule"], out)

    def test_the_counts_in_a_reason_are_filled_in(self):
        out = R._doubts({"uncertainty": [{"kind": "family_claim", "args": {"n": 3}}]})
        self.assertIn("3 receptor subtypes", out)
        self.assertNotIn("{n}", out)

    def test_an_unknown_kind_still_names_itself(self):
        # Better a bare key than a silently empty flag: the judge still learns the
        # claim is doubted, and the missing string shows up as something to write.
        self.assertIn("brand_new_doubt",
                      R._doubts({"uncertainty": [{"kind": "brand_new_doubt"}]}))

    def test_every_emitted_reason_has_an_english_sentence(self):
        # The catalogue is scraped out of js/i18n/en.js, so a reason added to the
        # generator without its EN string would reach a judge as a bare key.
        with open(Path(R.DATA) / "meta.json", encoding="utf-8") as fh:
            emitted = set(json.load(fh).get("uncertainty_reasons", {}))
        self.assertEqual(emitted - set(R.UNCERTAINTY_REASONS), set())

    def test_a_reason_with_an_escaped_quote_is_read_in_english(self):
        # set_claim's sentence quotes \"the cerebral cortex\": the scraper's regex once
        # double-escaped its backslash, so the EN line never matched and the judge was
        # silently handed the French sentence instead.
        self.assertIn('"the cerebral cortex"', R.UNCERTAINTY_REASONS["set_claim"])

    def test_the_real_flagged_claims_carry_their_flag(self):
        quotes = {q["id"]: q for q in R._jsonl("quotes.jsonl")}
        claims, _ = R.reconstruct_claims(quotes)
        flagged = [c for texts in claims.values() for c in texts
                   if "ALREADY FLAGGED UNCERTAIN" in c]
        self.assertTrue(flagged, "the dataset flags bindings, projections and enzyme "
                                 "rows, so some claim line must say so")
        self.assertTrue(any("blanket_claim" in c for c in flagged),
                        "the blanket pathway claim is the one that caused a false "
                        "rejection, so it must be the one a judge now sees")


class PerSiteSelectionTest(unittest.TestCase):
    """Every ``build`` selector decides one (quote, citation site) pair, never a quote.

    Stamps are keyed per site, so a quote judged for one claim and newly cited at
    another ships unjudged there. Norzimelidine's SERT binding reused the zimelidine
    sentence already judged for "zimelidine has metabolite norzimelidine": the quote was
    first seen as ``drug_metabolites``, so ``--unjudged --kinds
    drug_metabolite_bindings`` dropped it and a second ``--unstamped --kinds
    drug_metabolites`` pass was needed.
    """

    OLD = "drug:zimelidine/metabolites[norzimelidine]"
    NEW = "metabolite:norzimelidine/bindings[sert:reuptake_inhibitor]"

    def _select(self, *flags):
        from unittest import mock
        claims = {"q1": [f"{self.OLD} | Zimelidine has metabolite norzimelidine.",
                         f"{self.NEW} | Norzimelidine inhibits SERT."]}
        site_kinds = {("q1", self.OLD): "drug_metabolites",
                      ("q1", self.NEW): "drug_metabolite_bindings"}
        ap = argparse.ArgumentParser()
        for f in ("--unjudged", "--unstamped", "--flagged", "--disputed",
                  "--only-flagged", "--only-disputed"):
            ap.add_argument(f, action="store_true")
        ap.add_argument("--kinds", default="")
        ap.add_argument("--stamped-by")
        args = ap.parse_args(list(flags))
        stamps = {"quote_llm.json": {"q1": {self.OLD: "opus"}}}
        with mock.patch.object(R, "_load", lambda path, d: stamps.get(Path(path).name, d)), \
                mock.patch.object(R, "_unjudged_quotes", lambda unjudged: {"q1"}), \
                mock.patch.object(R, "_unjudged_pipelines", lambda: {"page_llm"}), \
                mock.patch("builtins.print"):
            got = R._select(claims, site_kinds, args, {}, {("q1", self.NEW)})
        return [R.site_of(t) for t in got.get("q1", [])]

    def test_unjudged_keeps_only_the_new_site_under_its_own_kind(self):
        self.assertEqual(self._select("--unjudged", "--kinds", "drug_metabolite_bindings"),
                         [self.NEW])

    def test_unjudged_alone_skips_the_judged_site(self):
        self.assertEqual(self._select("--unjudged"), [self.NEW])

    def test_unstamped_is_per_site_too(self):
        self.assertEqual(self._select("--unstamped"), [self.NEW])
        self.assertEqual(self._select("--unstamped", "--kinds", "drug_metabolites"), [])

    def test_stamped_by_reads_the_site_stamp(self):
        self.assertEqual(self._select("--stamped-by", "opus"), [self.OLD])

    def test_kinds_is_per_site(self):
        self.assertEqual(self._select("--kinds", "drug_metabolite_bindings"), [self.NEW])


class EveryPickedCitationIsPlacedTest(unittest.TestCase):
    """The claim walk places every LLM-picked citation the dataset emits.

    A citation the walk never reaches reads site ``*`` in the generator, so a judge
    stamp at its real site never covers it and it ships unjudged forever: the
    ``isolated_tissue`` bullets on five receptor effects did, because the effect walk
    passed no node and its bullets were never placed (and check_data never gated them).
    Code-copied rows (``machine`` / ``page_code``) need no judge and are not asked.
    """

    def test_no_picked_citation_is_left_unplaced(self):
        import claim_walk as CW
        data = CW.load_emitted()
        quotes = {q["id"]: q for q in R._jsonl("quotes.jsonl")}
        placed = set()
        CW.reconstruct_claims(quotes, data, on_cite=lambda site, ref: placed.add(id(ref)))
        missed = []

        def walk(node, path):
            if isinstance(node, dict):
                if (node.get("quote_id") and id(node) not in placed
                        and str(node.get("pipeline", "")).startswith("page_llm")):
                    missed.append(f"{path}: {node['quote_id']}")
                for k, v in node.items():
                    walk(v, f"{path}.{k}")
            elif isinstance(node, list):
                for v in node:
                    walk(v, path)
        for name, rows in data.items():
            walk(rows, name)
        self.assertEqual(missed, [])


class SourceLessContradictedClaimTest(unittest.TestCase):
    """A claim no source attests can still carry a contradicted bullet.

    The enzyme walks placed a node's uncertainty bullets only inside its sources
    loop, so a source-less contradicted tier shipped its denial citation unplaced
    (site ``*``, never shown to a judge). The receptor-classification walk already
    called ``_place_bullets`` unconditionally; these guard the same contract for an
    enzyme row, its strength tier, and a projection sub-claim.
    """

    def _data(self, enzymes=(), projections=()):
        return {
            "meta": {"drug_category_labels": {}, "drug_targets": {}},
            "receptors": [], "metabolites": [],
            "drugs": [{"id": "d1", "name": "Drug One", "enzymes": list(enzymes)}],
            "projections": list(projections), "circuits": [],
            "projection_groups": [], "structures": [], "addons": [],
            "functional_areas": [], "networks": [], "collectives": [],
        }

    def _placed(self, data):
        import claim_walk as CW
        quotes = {"q_denial": {"id": "q_denial", "corpus": "wikipedia_pharm"}}
        placed = []
        claims, _ = CW.reconstruct_claims(
            quotes, data, on_cite=lambda site, ref: placed.append((site, ref["quote_id"])))
        return placed, claims

    def test_a_sourceless_contradicted_tier_places_its_denial(self):
        row = {"enzyme": "cyp2e1", "role": "substrate", "strength": "minor",
               "sources": [],
               "claims": {"strength": {"grade": "llm", "uncertainty": [
                   {"kind": "contradicted", "sources": [{"quote_id": "q_denial"}]}]}}}
        placed, claims = self._placed(self._data(enzymes=[row]))
        site = "drug:d1/enzymes[cyp2e1:substrate]/strength/uncertainty[contradicted]"
        self.assertIn((site, "q_denial"), placed)
        self.assertTrue(any(c.startswith(f"{site} | ") for c in claims.get("q_denial", [])),
                        "the judge must be shown the denial as its own claim")

    def test_a_sourceless_contradicted_row_places_its_denial(self):
        row = {"enzyme": "cyp3a4", "role": "substrate", "sources": [],
               "uncertainty": [{"kind": "contradicted",
                                "sources": [{"quote_id": "q_denial"}]}]}
        placed, _ = self._placed(self._data(enzymes=[row]))
        self.assertIn(("drug:d1/enzymes[cyp3a4:substrate]/uncertainty[contradicted]",
                       "q_denial"), placed)

    def test_a_sourceless_contradicted_projection_claim_places_its_denial(self):
        proj = {"from": "a", "to": "b", "kind": "glutamate", "neurotransmitter": "Glutamate",
                "sources": [],
                "claims": {"transmitter": {"grade": "llm", "uncertainty": [
                    {"kind": "contradicted", "sources": [{"quote_id": "q_denial"}]}]}}}
        placed, _ = self._placed(self._data(projections=[proj]))
        self.assertIn(("projection:a->b/transmitter/uncertainty[contradicted]",
                       "q_denial"), placed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
