#!/usr/bin/env python
"""Tell IndexNow search engines (Bing, Yandex, Naver, Seznam, Yep) which pages changed.

Run after a deploy: ``python tools/indexnow.py`` reads the LIVE sitemaps (``/sitemap.xml``
and ``/api/sitemap.xml``, the latter written into the image by ``render_api.py``), so it
submits exactly what is deployed, and POSTs every URL on the site's own host to
``api.indexnow.org``, which shares the submission with every participating engine.
``--dry-run`` prints the list without submitting; ``--url`` submits only the given URLs.

Google does not take part in IndexNow: it reads the sitemaps named in ``robots.txt``
(submit them once in Search Console to speed that up).

The key is the one ``<32 hex>.txt`` file at the ``public/`` root, served at the site root
where the engines fetch it to check the submission is ours. It is public by design: all
it lets anyone do is suggest our own URLs for a recrawl. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent / "data_generators"))
import llms_txt  # noqa: E402 (SITE_URL, defined once there)

PUBLIC = Path(__file__).resolve().parent.parent / "public"
ENDPOINT = "https://api.indexnow.org/indexnow"
SITEMAPS = ("/sitemap.xml", "/api/sitemap.xml")
KEY_FILE = re.compile(r"^[0-9a-f]{32}\.txt$")
MAX_URLS = 10_000  # the protocol's per-request cap
# A plain library UA: the Caddyfile hands such clients Markdown only on the page shells,
# never on the sitemaps fetched here.
UA = "neurarium-indexnow/1.0"


def key(public: Path = PUBLIC) -> str:
    """The key, from the one key file at the public/ root (its content is its own name)."""
    files = [p for p in public.iterdir() if KEY_FILE.match(p.name)]
    if len(files) != 1:
        raise SystemExit(f"want exactly one <32 hex>.txt key file in {public}, found {len(files)}")
    k = files[0].read_text(encoding="utf-8").strip()
    if f"{k}.txt" != files[0].name:
        raise SystemExit(f"{files[0].name}: content {k!r} does not match the file name")
    return k


def get(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}),
                                timeout=30) as r:
        return r.read().decode("utf-8")


def sitemap_urls(site: str) -> list[str]:
    """Every <loc> on the site's own host, from the live sitemaps, deduplicated in order.
    Another host (the drugs map's drugsmap.olicorne.org) is dropped: IndexNow refuses a
    batch mixing hosts, and that host is not the one the key is served on."""
    host = urlsplit(site).netloc
    seen: dict[str, None] = {}
    for path in SITEMAPS:
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", get(site + path)):
            if urlsplit(loc).netloc == host:
                seen.setdefault(loc.replace("&amp;", "&"), None)
    return list(seen)


def submit(site: str, k: str, urls: list[str]) -> None:
    host = urlsplit(site).netloc
    for i in range(0, len(urls), MAX_URLS):
        batch = urls[i:i + MAX_URLS]
        body = json.dumps({"host": host, "key": k, "keyLocation": f"{site}/{k}.txt",
                           "urlList": batch}).encode("utf-8")
        req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
            "Content-Type": "application/json; charset=utf-8", "User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                print(f"submitted {len(batch)} urls: HTTP {r.status}")
        except urllib.error.HTTPError as e:
            # 400 bad request, 403 key not found / invalid, 422 url not on host, 429 too many
            raise SystemExit(f"IndexNow refused {len(batch)} urls: HTTP {e.code} {e.reason}: "
                             f"{e.read().decode('utf-8', 'replace')[:500]}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", action="append", default=[],
                        help="Submit only this URL (repeatable) instead of the sitemaps' list.")
    parser.add_argument("--dry-run", action="store_true", help="Print the URLs, submit nothing.")
    args = parser.parse_args()
    site = llms_txt.SITE_URL
    k = key()
    try:
        served = get(f"{site}/{k}.txt").strip()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{site}/{k}.txt answers HTTP {e.code}: deploy the key file first")
    if served != k:
        raise SystemExit(f"{site}/{k}.txt serves {served[:40]!r}, not the key: deploy first")
    urls = args.url or sitemap_urls(site)
    if args.dry_run:
        print("\n".join(urls))
        print(f"{len(urls)} urls (dry run, nothing submitted)")
        return
    submit(site, k, urls)


if __name__ == "__main__":
    main()
