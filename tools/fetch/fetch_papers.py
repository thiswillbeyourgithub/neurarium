#!/usr/bin/env python
"""Build the full-text paper corpus (#25 ``papers``) from PDFs the author holds.

Europe PMC (#17) only stores abstracts, plus full text when a paper is open access. A
review that matters (Monti 2011 on serotonin and sleep) is often neither, so the author
drops its PDF in ``data_sources/papers/pdf/<key>.pdf`` and lists it in :data:`PAPERS`.
This script splits each PDF into Markdown (``tools/fetch/pdf_to_pages.py``, run with
``uv``; ``--layout`` OCRs a PDF with no text layer) and writes ONE quote-gate page per
paper, ``data_sources/papers/pages/<key>.md``: a header (title, authors, journal, ``doi:``,
``pmid:``, ``source:``, ``fetched:`` = the PDF's own file date) then the text under one
``## PDF page N`` heading per page, so a quote can be found back in the PDF. ``page`` on a
quote is the key (``monti2011``) and links at ``https://doi.org/<doi>``
(``data_generators.page_links``). A section under :data:`TRANSCRIPTION_MARKER` (a table
the text layer does not carry, transcribed from the rendered image by hand) is carried
over across re-runs, since no PDF re-split can reproduce it.

Usage (repo root)::

    python tools/fetch/fetch_papers.py              # every listed paper with a PDF
    python tools/fetch/fetch_papers.py --only monti2011

Author-side and offline (the PDFs, like the books, are never committed). Built with the
help of Claude Code.
"""
from __future__ import annotations

import argparse
import datetime
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib.page_file import page_path, read_page_file  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
PDF_DIR = ROOT / "data_sources" / "papers" / "pdf"
PAGES_DIR = ROOT / "data_sources" / "papers" / "pages"

# A table the PDF text layer does not carry (an image-only table) is transcribed by
# hand under this marker (see data_sources/papers/pages/yonemura1998.md). A re-run
# rebuilds each page from the PDF and would drop the section, taking every quote gated
# on it down with it, so main() carries it over (preserve_transcription).
TRANSCRIPTION_MARKER = "## Transcribed from an image, not the PDF text layer"


def preserve_transcription(fresh: str, old: str | None) -> str:
    """``fresh`` page text with the old file's transcribed section kept, if any.

    The transcription is author-side data no PDF re-split can reproduce (a vision model
    read the image), so it survives a re-run verbatim; the fresh PDF text wins
    everywhere else.
    """
    if not old or TRANSCRIPTION_MARKER not in old:
        return fresh
    section = old[old.index(TRANSCRIPTION_MARKER):].strip()
    return fresh.rstrip() + "\n\n" + section + "\n"

# key -> metadata. `ocr` = the PDF has no usable text layer (pdf_to_pages --layout).
# `drugs` = drug ids the paper is a study OF: the PK scans offer all its sentences for
# them, not only those naming the drug (fetch_tmax.papers_candidates, routed).
# `url` = the page a quote links to when the DOI landing page is not the best one
# (a free PMC copy); default https://doi.org/<doi>.
PAPERS: dict[str, dict] = {
    "wichniak2017": {
        "title": "Effects of Antidepressants on Sleep",
        "authors": "Wichniak A, Wierzbicka A, Walęcka M, Jernajczyk W.",
        "journal": "Current Psychiatry Reports 19(9):63, 2017",
        "doi": "10.1007/s11920-017-0816-4", "pmid": "28791566"},
    "bates2026": {
        "title": "Pharmacological Interventions and Their Effects on Total Sleep, Slow Wave "
                 "Sleep, and REM Sleep: A Scoping Review of Current Evidence",
        "authors": "Bates J, Krall T, Kelbert J, Lau C, Tobin J, Lee-Iannotti J.",
        "journal": "Observations and Insights in Pulmonary and Critical Care 1(3), 2026",
        "doi": "10.2458/001c.161875", "pmid": None},
    "watson2010": {
        "title": "Neuropharmacology of Sleep and Wakefulness",
        "authors": "Watson CJ, Baghdoyan HA, Lydic R.",
        "journal": "Sleep Medicine Clinics 5(4):513-528, 2010",
        "doi": "10.1016/j.jsmc.2010.08.003", "pmid": "21278831"},
    "zilles2009": {
        "title": "Receptor mapping: architecture of the human cerebral cortex",
        "authors": "Zilles K, Amunts K.",
        "journal": "Current Opinion in Neurology 22(4):331-339, 2009",
        "doi": "10.1097/WCO.0b013e32832d95db", "pmid": "19512925"},
    "monti2011": {
        "title": "Serotonin control of sleep-wake behavior",
        "authors": "Monti JM.",
        "journal": "Sleep Medicine Reviews 15(4):269-281, 2011",
        "doi": "10.1016/j.smrv.2010.11.003", "pmid": "21459634", "ocr": True},
    "bun1997": {
        "title": "Pharmacokinetics of Tropatepine in Healthy Volunteers",
        "authors": "Bun H, Monjanel-Mouterde S, Audebert C, Vincent Du Laurier M, Durand A, Cano JP.",
        "journal": "Clinical Drug Investigation 14(1):53-60, 1997",
        "doi": "10.2165/00044011-199714010-00007", "pmid": None,
        "url": "https://link.springer.com/article/10.2165/00044011-199714010-00007"},
    "nigam2021": {
        "title": "Successful treatment of drug-resistant cataplexy with the anticholinergic drug tropatepine",
        "authors": "Nigam M, Leu-Semenescu S, Arnulf I.",
        "journal": "Journal of Clinical Sleep Medicine 17(4):849-851, 2021",
        "doi": "10.5664/jcsm.9030", "pmid": "33231168",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC8020693/"},
    "nandi2011": {
        "title": "Bioequivalence study of two tablet formulations containing rimonabant 20 mg in healthy Indian subjects",
        "authors": "Nandi U, Bhaumik U, Chakrabarty US, Das A, Pal TK.",
        "journal": "Arzneimittelforschung 61(2):80-84, 2011",
        "doi": "10.1055/s-0031-1296171", "pmid": "21428241",
        "drugs": ("rimonabant",)},
    "agranoff1957": {
        "title": "Determination and physiologic disposition of meprobamate",
        "authors": "Agranoff BW, Bradley RM, Axelrod J.",
        "journal": "Proceedings of the Society for Experimental Biology and Medicine 96(1):261-264, 1957",
        "doi": "10.3181/00379727-96-23449", "pmid": "13485074",
        "drugs": ("meprobamate",)},
    "seyberth1983": {
        "title": "Pharmacokinetics and biotransformation of the new benzodiazepine, lormetazepam, in man. "
                 "III. Repeated administration and transfer to neonates via breast milk",
        "authors": "Seyberth HW.",
        "journal": "European Journal of Clinical Pharmacology 24(1):139-140, 1983",
        "doi": "10.1007/bf00613941", "pmid": "6131824",
        "drugs": ("lormetazepam",)},
    "potgieter2002": {
        "title": "Pharmacokinetics of pipamperone from three different tablet formulations",
        "authors": "Potgieter GE, Groenewoud G, Jordaan PJ, Hundt HK, Schall R, Kummer M, Sewarte-Ross G.",
        "journal": "Arzneimittelforschung 52(6):430-434, 2002",
        "doi": "10.1055/s-0031-1299910", "pmid": "12109042",
        "drugs": ("pipamperone",)},
    "smith1979": {
        "title": "Pharmacokinetics of prazepam in man",
        "authors": "Smith MT, Evans LE, Eadie MJ, Tyrer JH.",
        "journal": "European Journal of Clinical Pharmacology 16(2):141-147, 1979",
        "doi": "10.1007/bf00563121", "pmid": "387419",
        "drugs": ("prazepam",)},
    "bourin2004": {
        "title": "Preclinical and clinical pharmacology of cyamemazine: anxiolytic effects and "
                 "prevention of alcohol and benzodiazepine withdrawal syndrome",
        "authors": "Bourin M, Dailly E, Hascoet M.",
        "journal": "CNS Drug Reviews 10(3):219-229, 2004",
        "doi": "10.1111/j.1527-3458.2004.tb00023.x", "pmid": "15492772",
        "drugs": ("cyamemazine",)},
    "jenner1973": {
        "title": "Preliminary investigation of the metabolism of piribedil (ET 495); a new central "
                 "dopaminergic agonist and potential anti-parkinson agent",
        "authors": "Jenner P, Taylor AR, Campbell DB.",
        "journal": "Journal of Pharmacy and Pharmacology 25(9):749-750, 1973",
        "doi": "10.1111/j.2042-7158.1973.tb10060.x", "pmid": "4148514",
        "drugs": ("piribedil",)},
    "schmitt1989": {
        "title": "Preparative high-performance liquid chromatographic method for the 2-hydroxy "
                 "metabolite of carpipramine, excreted by isolated perfused liver",
        "authors": "Schmitt P, Batt AM, Decouvelaere B, Gaillot J, Siest G.",
        "journal": "Journal of Chromatography 491(2):495-500, 1989",
        "doi": "10.1016/s0378-4347(00)82871-6", "pmid": "2808634",
        "drugs": ("carpipramine",)},
    "mckay1982": {
        "title": "Simple and sensitive high-performance liquid chromatographic procedure with "
                 "electrochemical detection for the determination of plasma concentrations of "
                 "trimeprazine following single oral doses",
        "authors": "McKay G, Cooper JK, Midha KK, Hall K, Hawes EM.",
        "journal": "Journal of Chromatography 233:417-422, 1982",
        "doi": "10.1016/s0378-4347(00)81778-8", "pmid": "7161357",
        "drugs": ("alimemazine",)},
    "benvenuti1989": {
        "title": "The pharmacokinetics of clotiazepam after oral and sublingual administration to volunteers",
        "authors": "Benvenuti C, Botta V, Broggini M, Gambaro V, Lodi F, Valenti M.",
        "journal": "European Journal of Clinical Pharmacology 37(6):617-619, 1989",
        "doi": "10.1007/bf00562556", "pmid": "2575522",
        "drugs": ("clotiazepam",)},
    "alarcan2022": {
        "title": "Suivi thérapeutique pharmacologique de la cyamémazine : comment interpréter une "
                 "concentration ? Une revue de la littérature",
        "authors": "Alarcan H, Schnell D, Rouleau S, Chachia A, Saint-Marcoux F, Mathieu O, Couderc S.",
        "journal": "Thérapie 77(5):603-609, 2022",
        "doi": "10.1016/j.therap.2022.01.018", "pmid": "35221129",
        "drugs": ("cyamemazine",)},
    "humpel1982": {
        "title": "Pharmacokinetics and biotransformation of the new benzodiazepine, lormetazepam, "
                 "in man. III. Repeated administration and transfer to neonates via breast milk",
        "authors": "Hümpel M, Stoppelli I, Milia S, Rainer E.",
        "journal": "European Journal of Clinical Pharmacology 21(5):421-425, 1982",
        "doi": "10.1007/bf00542330",
        "drugs": ("lormetazepam",)},
    "zheng2014": {
        "title": "Pharmacokinetic and bioequivalence assessment of two formulations of tianeptine "
                 "sodium in healthy male volunteers",
        "authors": "Zheng R, Kim BH.",
        "journal": "International Journal of Clinical Pharmacology and Therapeutics 52(9):817-823, 2014",
        "doi": "10.5414/CP202128",
        "pmid": "25109511",
        "drugs": ("tianeptine",)},
    "viau1973": {
        "title": "Prazepam metabolism after chronic administration to humans",
        "authors": "Viau JP, Epps JE, Di Carlo FJ.",
        "journal": "Xenobiotica 3(9):581-587, 1973",
        "doi": "10.3109/00498257309151546", "pmid": "4763144",
        "drugs": ("prazepam",)},
    "koechlin1962": {
        "title": "Metabolism of C14-iproniazid and C14-isocarboxazid in man",
        "authors": "Koechlin BA, Schwartz MA, Oberhaensli WE.",
        "journal": "Journal of Pharmacology and Experimental Therapeutics 138(1):11-20, 1962",
        "doi": "10.1016/S0022-3565(25)26381-9", "pmid": "14034092",
        "drugs": ("iproniazid", "isocarboxazid")},
    "yonemura1998": {
        "title": "Profiles of the affinity of antipsychotic drugs for neurotransmitter "
                 "receptors and their clinical implication",
        "authors": "Yonemura K, Miyanaga K, Machiyama Y.",
        "journal": "The Kitakanto Medical Journal 48(2):87-102, 1998",
        "doi": "10.2974/kmj.48.87", "pmid": None,
        "url": "https://www.jstage.jst.go.jp/article/kmj1997/48/2/48_2_87/_article"},
}


def split_pdf(pdf: Path, ocr: bool) -> list[str]:
    """The PDF's pages as Markdown, in order (pdf_to_pages.py into a scratch dir)."""
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["uv", "run", str(ROOT / "tools" / "fetch" / "pdf_to_pages.py"),
               "--pdf", str(pdf), "--out", tmp] + (["--layout"] if ocr else [])
        subprocess.run(cmd, check=True, cwd=ROOT, capture_output=True)
        files = sorted(Path(tmp).glob("*.md"), key=lambda p: int(p.stem))
        return [f.read_text(encoding="utf-8") for f in files]


def page_text(key: str, meta: dict, pages: list[str], fetched: str) -> str:
    head = [f"# {meta['title']}", f"authors: {meta['authors']}",
            f"journal: {meta['journal']}", f"doi: {meta['doi']}"]
    if meta.get("pmid"):
        head.append(f"pmid: {meta['pmid']}")
    head += [f"source: {meta.get('url') or 'https://doi.org/' + meta['doi']}", f"key: {key}", f"fetched: {fetched}", ""]
    body = []
    for n, text in enumerate(pages, 1):
        body += [f"## PDF page {n}", "", text.strip(), ""]
    return "\n".join(head + body)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", help="comma-separated paper keys")
    args = ap.parse_args()
    only = set(args.only.split(",")) if args.only else None
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    for key, meta in PAPERS.items():
        if only and key not in only:
            continue
        pdf = PDF_DIR / f"{key}.pdf"
        if not pdf.exists():
            print(f"[skip] {key}: no {pdf.relative_to(ROOT)}")
            continue
        fetched = datetime.date.fromtimestamp(pdf.stat().st_mtime).isoformat()
        pages = split_pdf(pdf, bool(meta.get("ocr")))
        path = page_path(PAGES_DIR, key)
        old = read_page_file(path)
        path.write_text(preserve_transcription(page_text(key, meta, pages, fetched), old),
                        encoding="utf-8")
        print(f"[ok] {key}: {len(pages)} page(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
