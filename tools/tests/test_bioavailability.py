#!/usr/bin/env python
"""Unit tests for the bioavailability pass (kind ``drug_bioavailability``): the route
vocabulary, the figure gate, the applier's gates and the generator's validation.

Stdlib ``unittest`` only, hand-built inputs, so it runs on a clone lacking the
gitignored ``data_sources/``::

    python -m unittest discover -t tools/tests -s tools/tests -p test_bioavailability.py

Built with the help of Claude Code.
"""

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))
import apply_bioavailability as A  # noqa: E402
import fetch_bioavailability as F  # noqa: E402
from judged_fixture import fill  # noqa: E402
from data_generators import bioavailability as B  # noqa: E402
from data_generators.provenance import _quote_sources  # noqa: E402
import fetch_tmax  # noqa: E402
from lib.page_file import page_file, read_page_file  # noqa: E402

LINE0 = "A bioavailability of approximately 76.1 ± 24% is good for oral administration."
LINE1 = "The oral bioavailability ranges from 60 to 80%."
LINE2 = "La biodisponibilité absolue par voie orale est de 76,1 %."


class FigureGateTest(unittest.TestCase):
    def err(self, quote, **node):
        return B.node_error({"route": "oral", **node}, quote)

    def test_accepts_written_figures(self):
        self.assertIsNone(self.err(LINE0, percent=76.1))
        self.assertIsNone(self.err(LINE1, percent=60, percent_max=80))
        # A decimal comma is read as a point.
        self.assertIsNone(self.err(LINE2, percent=76.1))

    def test_refuses_a_number_not_in_the_quote(self):
        self.assertIn("not written", self.err(LINE0, percent=80))
        self.assertIn("percent_max not written", self.err(LINE1, percent=60, percent_max=90))

    def test_plus_minus_is_not_a_range(self):
        # "76.1 ± 24%": 24 is a spread, so neither a range end nor a figure of its own.
        self.assertIsNotNone(self.err(LINE0, percent=76.1, percent_max=100.1))
        self.assertIn("not written", self.err(LINE0, percent=24))
        self.assertEqual(B.figures_in(LINE0), {76.1})

    def test_range_and_bounds(self):
        self.assertIn("exceed", self.err(LINE1, percent=80, percent_max=60))
        self.assertIn("exceed", self.err(LINE1, percent=60, percent_max=60))
        self.assertIn("(0, 100]", self.err("oral bioavailability 120%", percent=120))
        self.assertIn("no percent", self.err(LINE0))
        self.assertIn("(0, 100]", self.err(LINE0, percent="76.1"))

    def test_fraction_counts_as_its_percent(self):
        self.assertIsNone(self.err("The oral bioavailability (F) was 0.76.", percent=76))
        self.assertIn("not written", self.err("The oral bioavailability (F) was 0.76.",
                                              percent=7.6))

    def test_small_bare_number_reads_one_way_only(self):
        # A bare figure at most one is a fraction: it backs its percent, never itself.
        line = "The F value (bioavailability) of the parent drug was 0.36+/-0.13."
        self.assertIsNone(B.node_error({"route": "oral", "percent": 36}, line, frame="oral"))
        self.assertIn("not written", B.node_error({"route": "oral", "percent": 0.36}, line,
                                                  frame="oral"))
        # A %-signed figure is a percent: it never backs its hundredfold.
        self.assertIsNone(self.err("The oral bioavailability was 0.5%.", percent=0.5))
        self.assertIn("not written", self.err("The oral bioavailability was 0.5%.",
                                              percent=50))
        # A spread's % sign is stripped with the spread, so 24 backs nothing.
        self.assertEqual(B.percent_figures(LINE0), set())

    def test_quote_must_name_bioavailability_and_route(self):
        self.assertIn("bioavailability", self.err("About 76.1% is absorbed orally.",
                                                  percent=76.1))
        self.assertIn("intramuscular", B.node_error(
            {"route": "intramuscular", "percent": 76.1}, LINE0))

    def test_unknown_route_refused(self):
        self.assertIn("not in bioavailability.ROUTES",
                      B.node_error({"route": "intravenous", "percent": 76.1}, LINE0))

    def test_named_and_routes(self):
        self.assertEqual(B.named(LINE0), ["oral"])
        self.assertEqual(B.named("Bioavailability | 76%"), [])          # no route
        self.assertEqual(B.named("the oral bioavailability was studied"), [])  # no figure
        self.assertTrue(B.says("intramuscular", "after i.m. injection"))
        self.assertFalse(B.says("intramuscular", "the image"))
        self.assertTrue(B.says("subcutaneous", "voie sous-cutanée"))
        self.assertIn("intravenous", B.__doc__)


class DrugboxRowTest(unittest.TestCase):
    """A drugbox row naming its route is offered whole, a route-less one never."""

    ARTICLE = ("Codeine\nBioavailability | c. 60% (by mouth)\n"
               "Bioavailability | 76%\nProtein binding | 7-25%\n")

    def test_route_naming_row_offered_whole(self):
        rows = F.drugbox_rows(self.ARTICLE, "codeine")
        self.assertEqual([r["line"] for r in rows], ["Bioavailability | c. 60% (by mouth)"])
        self.assertEqual(rows[0]["named"], ["oral"])
        # The shared sentence split would have cut it at "c.", losing "Bioavailability".
        self.assertEqual(B.named("60% (by mouth)"), [])

    def test_route_less_row_refused(self):
        self.assertEqual(F.drugbox_rows("Bioavailability | 76%\n", "x"), [])
        self.assertEqual(F.drugbox_rows("Bioavailability | IV/IM\n", "x"), [])  # no figure

    def test_row_replaces_its_fragments_in_place(self):
        row = {"corpus": "wikipedia_pharm", "page": "clobazam",
               "line": "Bioavailability | Rapidly absorbed; 87%–95% (oral)", "named": ["oral"]}
        cands = [{"corpus": "wikipedia_pharm", "page": "clobazam", "line": "other 90% oral"},
                 {"corpus": "wikipedia_pharm", "page": "clobazam", "line": "87%–95% (oral)"},
                 {"corpus": "dailymed", "page": "x", "line": "87%–95% (oral)"}]
        out = F.with_rows(cands, [row])
        self.assertEqual([c["line"] for c in out],
                         ["other 90% oral", row["line"], "87%–95% (oral)"])
        # No fragment offered: the row goes first (the article first).
        self.assertEqual(F.with_rows(cands[2:], [row])[0], row)


class FakePages:
    def __init__(self, text):
        self.text = text

    def on_page(self, corpus, page, line):
        return line in self.text


class ApplierGateTest(unittest.TestCase):
    OFFERED = {"tropatepine": {"name": "Tropatepine", "candidates": [
        {"index": 0, "corpus": "papers", "page": "bun1997", "line": LINE0},
        {"index": 1, "corpus": "dailymed", "page": "abc", "line": LINE1}]}}

    def gate(self, judged, page=LINE0 + "\n" + LINE1):
        judged = {d: [fill(dict(p), self.OFFERED.get(d, {}).get("candidates", []))
                      for p in ps] for d, ps in judged.items()}
        return A.gate(judged, self.OFFERED, {"tropatepine", "clozapine"}, FakePages(page))

    def test_accepts(self):
        out, rej = self.gate({"tropatepine": [
            {"index": 0, "route": "oral", "percent": 76.1}]})
        self.assertEqual(rej, [])
        self.assertEqual(out["tropatepine"], [
            {"route": "oral", "percent": 76.1,
             "sources": [{"corpus": "papers", "page": "bun1997", "quote": LINE0,
                          "provenance": "verified"}]}])

    def test_rejections(self):
        out, rej = self.gate({
            "ghost": [{"index": 0, "route": "oral", "percent": 76.1}],
            "clozapine": [{"index": 0, "route": "oral", "percent": 76.1}],
            "tropatepine": [
                {"index": 9, "route": "oral", "percent": 76.1},
                {"index": 0, "qid": "deadbeef", "route": "oral", "percent": 76.1},
                {"index": 0, "route": "lungs", "percent": 76.1},
                {"index": 0, "route": "oral", "percent": 80},
                {"index": 0, "route": "oral", "percent": 76.1, "percent_max": 24}]})
        self.assertEqual(out, {})
        joined = "\n".join(rej)
        self.assertEqual(len(rej), 7, joined)
        for why in ("not a dataset drug", "offers no candidate", "not in bioavailability.ROUTES",
                    "not written", "exceed"):
            self.assertIn(why, joined)

    def test_qid_mismatch_refused(self):
        out, rej = self.gate({"tropatepine": [
            {"index": 0, "qid": "deadbeef", "route": "oral", "percent": 76.1}]})
        self.assertEqual(out, {})
        self.assertEqual(len(rej), 1)

    def test_one_route_two_figures_refused(self):
        out, rej = self.gate({"tropatepine": [
            {"index": 0, "route": "oral", "percent": 76.1},
            {"index": 1, "route": "oral", "percent": 60, "percent_max": 80}]})
        self.assertEqual(out, {})
        self.assertIn("different figures", rej[0])

    def test_quote_must_be_on_the_page(self):
        out, rej = self.gate({"tropatepine": [{"index": 0, "route": "oral", "percent": 76.1}]},
                             page="other text")
        self.assertEqual(out, {})
        self.assertIn("quote not found", rej[0])


class GeneratorTest(unittest.TestCase):
    SRC = [{"corpus": "papers", "page": "x", "quote": LINE0, "provenance": "verified"}]
    SRC_IM = [{"corpus": "papers", "page": "x", "provenance": "verified",
               "quote": "Intramuscular bioavailability is 90%."}]

    def run_rows(self, rows):
        return B.drug_bioavailability("x", _quote_sources, {"drugs": {"x": rows}})

    def test_sorted_in_route_order(self):
        rows = self.run_rows([
            {"route": "intramuscular", "percent": 90, "sources": self.SRC_IM},
            {"route": "oral", "percent": 76.1, "sources": self.SRC}])["bioavailability"]
        self.assertEqual([r["route"] for r in rows], ["oral", "intramuscular"])
        self.assertEqual(B.drug_bioavailability("y", _quote_sources, {"drugs": {}}), {})

    def test_validation(self):
        for bad in ([{"route": "oral", "percent": 76.1, "sources": []}],
                    [{"route": "oral", "percent": 76.1, "sources": self.SRC}] * 2,
                    [{"route": "oral", "percent": 80, "sources": self.SRC}],
                    [{"route": "nasal", "percent": 76.1, "sources": self.SRC}]):
            with self.assertRaises(ValueError):
                self.run_rows(bad)

    def test_cache_is_valid(self):
        if not B.CACHE.exists():
            self.skipTest("no bioavailability cache yet")
        data = json.loads(B.CACHE.read_text(encoding="utf-8"))
        for did in data["drugs"]:
            B.drug_bioavailability(did, _quote_sources, data)


# A BDPM RCP page as fetch_bdpm writes it: a header block, a blank line, then section 5.2.
RCP = ("# NOZINAN 25 mg, comprimé pelliculé sécable\ncis: 67348996\nform: comprimé\n"
       "{route}\nholder: X\n\n5.2. Propriétés pharmacocinétiques\n"
       "La biodisponibilité est de 50 %.\n"
       "La biodisponibilité par voie rectale est de 30 %.\n")
BARE = "La biodisponibilité est de 50 %."
RECTAL = "La biodisponibilité par voie rectale est de 30 %."


class HeaderRouteTest(unittest.TestCase):
    """A route-less French RCP sentence takes the route its page header names alone."""

    def test_header_words(self):
        self.assertEqual(B.header_route("route: orale"), "oral")
        self.assertEqual(B.header_route("route: nasale"), "intranasal")
        for bad in ("route: intramusculaire;intraveineuse", "route: intraveineuse;orale",
                    "route: voie buccale autre", "route: intraveineuse", "orale", None):
            self.assertIsNone(B.header_route(bad), bad)

    def test_header_route_used(self):
        page = RCP.format(route="route: orale")
        self.assertEqual(F.page_route_line(page), "route: orale")
        cands = F.header_candidates(page, "67348996")
        # Only the route-less line: the rectal one names its own route, so the plain scan
        # offers it, never the header.
        self.assertEqual(cands, [{"corpus": "bdpm", "page": "67348996", "line": BARE,
                                  "named": ["oral"], "route_line": "route: orale"}])
        node = {"route": "oral", "percent": 50}
        self.assertIsNone(B.node_error(node, BARE, "route: orale"))
        self.assertIn("does not name the oral route", B.node_error(node, BARE))

    def test_multi_route_header_refused(self):
        page = RCP.format(route="route: intramusculaire;intraveineuse")
        self.assertEqual(F.header_candidates(page, "1"), [])
        self.assertEqual(F.header_candidates(RCP.format(route="form: x"), "1"), [])
        self.assertIn("alone", B.node_error({"route": "intramuscular", "percent": 50}, BARE,
                                            "route: intramusculaire;intraveineuse"))

    def test_sentence_route_wins(self):
        # An oral header never re-routes a sentence naming the rectal route.
        self.assertIn("another route", B.node_error({"route": "oral", "percent": 30},
                                                    RECTAL, "route: orale"))
        self.assertIsNone(B.node_error({"route": "rectal", "percent": 30}, RECTAL,
                                       "route: orale"))

    def gate(self, pick, page_text):
        cand = {"index": 0, "corpus": "bdpm", "page": "67348996", "line": BARE,
                "named": ["oral"], "route_line": "route: orale"}
        offered = {"levomepromazine": {"name": "Levomepromazine", "candidates": [cand]}}
        judged = {"levomepromazine": [fill(dict(pick), [cand])]}
        with mock.patch.object(A, "read_page_file", lambda _path: page_text):
            return A.gate(judged, offered, {"levomepromazine"}, FakePages(page_text))

    def test_applier_stores_the_header_as_route_sources(self):
        out, rej = self.gate({"index": 0, "route": "oral", "percent": 50},
                             RCP.format(route="route: orale"))
        self.assertEqual(rej, [])
        self.assertEqual(out["levomepromazine"][0]["route_sources"], [
            {"corpus": "bdpm", "page": "67348996", "quote": "route: orale",
             "provenance": "verified", "extraction": "code"}])

    def test_applier_rereads_the_header(self):
        # The page's header changed since the worklist: the offered route is stale.
        out, rej = self.gate({"index": 0, "route": "oral", "percent": 50},
                             RCP.format(route="route: orale;rectale"))
        self.assertEqual(out, {})
        self.assertIn("not the page's route line", rej[0])
        out, rej = self.gate({"index": 0, "route": "rectal", "percent": 50},
                             RCP.format(route="route: orale"))
        self.assertEqual(out, {})
        self.assertIn("alone", rej[0])

    def test_generator_emits_and_validates_route_sources(self):
        src = [{"corpus": "bdpm", "page": "67348996", "quote": BARE, "provenance": "verified"}]
        hdr = [{"corpus": "bdpm", "page": "67348996", "quote": "route: orale",
                "provenance": "verified", "extraction": "code"}]
        run = lambda row: B.drug_bioavailability("x", _quote_sources, {"drugs": {"x": [row]}})
        row = run({"route": "oral", "percent": 50, "sources": src, "route_sources": hdr})
        self.assertEqual(len(row["bioavailability"][0]["route_sources"]), 1)
        self.assertIn("route_line", F.__doc__)
        self.assertIn("route: orale", B.claim_en({"route": "oral", "percent": 50,
                                                  "route_sources": hdr}, "Levomepromazine"))
        other_page = [dict(hdr[0], page="1")]
        multi = [dict(hdr[0], quote="route: orale;rectale")]
        for bad in (other_page, multi, []):
            with self.assertRaises(ValueError):
                run({"route": "oral", "percent": 50, "sources": src, "route_sources": bad})

    def test_stored_route_sources_are_the_page_header_line(self):
        # check_data's quote gate is a substring match, so "route: orale" would also pass
        # on a "route: orale;rectale" page: re-read the exact line here (author-side).
        if not B.CACHE.exists():
            self.skipTest("no bioavailability cache yet")
        data = json.loads(B.CACHE.read_text(encoding="utf-8"))
        checked = 0
        for did, nodes in data["drugs"].items():
            for n in nodes:
                for h in n.get("route_sources") or []:
                    path = page_file(fetch_tmax.BDPM_PAGES, h["page"])
                    if not Path(path).exists():
                        continue
                    checked += 1
                    self.assertEqual(F.page_route_line(read_page_file(path)), h["quote"],
                                     f"{did} {n['route']}")
        if not checked:
            self.skipTest("no route_sources with a page on disk")

    def test_judge_sees_the_emitted_header_text(self):
        # The emitted route_sources are {quote_id} refs, so the claim walk must resolve
        # them through the quote table, or the judge reads "header line ''".
        import claim_walk as CW
        data = CW.load_emitted()
        quotes = {q["id"]: q for q in CW._jsonl("quotes.jsonl")}
        nodes = [(d["name"], x) for d in data["drugs"] for x in d.get("bioavailability", [])
                 if x.get("route_sources")]
        if not nodes:
            self.skipTest("no emitted bioavailability node takes its route off a header")
        claims, _ = CW.reconstruct_claims(quotes, data)
        texts = [c for cs in claims.values() for c in cs]
        for name, x in nodes:
            headers = [quotes[r["quote_id"]]["quote"] for r in x["route_sources"]]
            mine = [c for c in texts if "/bioavailability[" in c and "header line" in c
                    and f" of drug {name} is " in c]
            self.assertTrue(mine, name)
            self.assertTrue(all(any(repr(h) in c for h in headers) for c in mine), mine)


class FrameRouteTest(unittest.TestCase):
    """A route-less F-value line takes the route its single-study page names alone."""
    PAGE = ("# Comparative pharmacokinetics of intravenous and oral nefopam.\n"
            "pmid: 12787260\n\n"
            "Twenty-four healthy men received 20 mg nefopam orally or intravenously.\n"
            "The F value (bioavailability) of the parent drug was 0.36+/-0.13.\n"
            "Assuming 100 per cent bioavailability, clearance was estimated.\n"
            "The oral bioavailability (F) was 0.76 in a second study.\n")
    F_LINE = "The F value (bioavailability) of the parent drug was 0.36+/-0.13."
    CAND = {"corpus": "europepmc", "page": "12787260", "line": F_LINE,
            "named": ["oral"], "route_frame": "oral"}

    def test_page_frame(self):
        self.assertEqual(F.page_frame("given orally once\n"),
                         "oral")
        # Intravenous is outside bioavailability.ROUTES, so oral+IV still frames oral.
        self.assertEqual(F.page_frame("given orally or intravenously\n"), "oral")
        self.assertIsNone(F.page_frame("given orally or rectally\n"))
        self.assertIsNone(F.page_frame("given intravenously\n"))
        self.assertIsNone(F.page_frame(""))

    def test_definitional(self):
        self.assertTrue(B.definitional(self.F_LINE))
        self.assertTrue(B.definitional("Absolute bioavailability is 99 +/- 29%."))
        self.assertFalse(B.definitional(
            "Assuming 100 per cent bioavailability, clearance was estimated."))
        self.assertFalse(B.definitional("The f value was 0.36."))

    def test_frame_candidates(self):
        # Only the F-value line: the assumption is not definitional, the route-naming
        # line is left to the plain scan, the methods line names no bioavailability.
        self.assertEqual(F.frame_candidates(self.PAGE, "12787260"), [self.CAND])
        # A page naming two extravascular routes frames nothing.
        two = self.PAGE + "The rectal bioavailability was also measured.\n"
        self.assertEqual(F.frame_candidates(two, "12787260"), [])

    def test_node_error_frame_path(self):
        # The frame supplies the route the line does not name.
        self.assertIsNone(B.node_error({"route": "oral", "percent": 36}, self.F_LINE,
                                       frame="oral"))
        self.assertIn("does not name the oral route",
                      B.node_error({"route": "oral", "percent": 36}, self.F_LINE))
        self.assertIn("attests rectal",
                      B.node_error({"route": "oral", "percent": 36}, self.F_LINE,
                                   frame="rectal"))
        self.assertIn("not an F-value",
                      B.node_error({"route": "oral", "percent": 100},
                                   "Assuming 100 per cent bioavailability, clearance "
                                   "was estimated.", frame="oral"))
        # The fraction still backs only its percent.
        self.assertIn("not written", B.node_error({"route": "oral", "percent": 0.36},
                                                  self.F_LINE, frame="oral"))

    def test_claim_en_states_the_inference(self):
        claim = B.claim_en({"route": "oral", "percent": 36, "route_frame": "oral"},
                           "Nefopam")
        self.assertIn("names no route", claim)
        self.assertIn("only extravascular route", claim)
        plain = B.claim_en({"route": "oral", "percent": 36}, "Nefopam")
        self.assertNotIn("names no route", plain)

    def gate(self, pick, page_text, cand=None):
        cand = {"index": 0, **(cand or self.CAND)}
        offered = {"nefopam": {"name": "Nefopam", "candidates": [cand]}}
        judged = {"nefopam": [fill(dict(pick), [cand])]}
        with mock.patch.object(A, "read_page_file", lambda _path: page_text):
            return A.gate(judged, offered, {"nefopam"}, FakePages(page_text))

    def test_applier_stores_the_frame(self):
        out, rej = self.gate({"index": 0, "route": "oral", "percent": 36}, self.PAGE)
        self.assertEqual(rej, [])
        node = out["nefopam"][0]
        self.assertEqual(node["route"], "oral")
        self.assertEqual(node["percent"], 36)
        self.assertEqual(node["route_frame"], "oral")
        self.assertNotIn("route_sources", node)
        self.assertEqual(node["sources"], [{"corpus": "europepmc", "page": "12787260",
                                            "quote": self.F_LINE,
                                            "provenance": "verified"}])

    def test_applier_rereads_the_frame(self):
        # The page came to name a second extravascular route: the offered frame is stale.
        two = self.PAGE + "The rectal bioavailability was also measured.\n"
        out, rej = self.gate({"index": 0, "route": "oral", "percent": 36}, two)
        self.assertEqual(out, {})
        self.assertIn("not the page's frame", rej[0])
        # A foreign corpus cannot use the frame path at all.
        foreign = dict(self.CAND, corpus="papers", page="yonemura1998")
        out, rej = self.gate({"index": 0, "route": "oral", "percent": 36}, self.PAGE,
                             foreign)
        self.assertEqual(out, {})
        self.assertIn("europepmc", rej[0])

    def test_generator_emits_and_validates_route_frame(self):
        src = [{"corpus": "europepmc", "page": "12787260", "quote": self.F_LINE,
                "provenance": "verified"}]
        run = lambda row: B.drug_bioavailability("nefopam", _quote_sources,
                                                 {"drugs": {"nefopam": [row]}})
        row = run({"route": "oral", "percent": 36, "route_frame": "oral", "sources": src})
        self.assertEqual(row["bioavailability"][0]["route_frame"], "oral")
        for bad in ({"route": "oral", "percent": 36, "sources": src},
                    {"route": "oral", "percent": 36, "route_frame": "rectal",
                     "sources": src},
                    {"route": "oral", "percent": 0.36, "route_frame": "oral",
                     "sources": src}):
            with self.assertRaises(ValueError):
                run(bad)

    def test_generator_mixed_header_and_frame_sources(self):
        # One node can merge a header-routed label line and a frame-routed study line:
        # each source is validated against its own route attestation, so the frame is
        # never forced onto the header-routed source (not an F-value line).
        fr_line = "La biodisponibilité est de 36 %."
        src = [{"corpus": "bdpm", "page": "67348996", "quote": fr_line,
                "provenance": "verified"},
               {"corpus": "europepmc", "page": "12787260", "quote": self.F_LINE,
                "provenance": "verified"}]
        hdr = [{"corpus": "bdpm", "page": "67348996", "quote": "route: orale",
                "provenance": "verified", "extraction": "code"}]
        row = B.drug_bioavailability("x", _quote_sources, {"drugs": {"x": [
            {"route": "oral", "percent": 36, "route_frame": "oral",
             "sources": src, "route_sources": hdr}]}})
        self.assertEqual(row["bioavailability"][0]["route_frame"], "oral")
        self.assertEqual(len(row["bioavailability"][0]["sources"]), 2)


class DoctestTest(unittest.TestCase):
    def test_module_doctests(self):
        import doctest
        self.assertEqual(doctest.testmod(B).failed, 0)
        self.assertEqual(doctest.testmod(F).failed, 0)


if __name__ == "__main__":
    unittest.main()
