#!/usr/bin/env python3
"""Check site/privacy/ and site/terms/ against the live API pages; exit 1 if either differs.

The live pages (https://api.reconnectaichat.com/privacy and /terms) are what production serves,
including the lines the API adds at runtime for flags that are on (for example
RADAR_EMAIL_READING), which the raw templates read by sync_legal.py do not contain. The text
between <main> and </main> is normalised exactly as sync_legal.py does and compared with this
site's legal article. Read-only; never writes the site. Standard library only.

    python3 tools/check_legal_live.py
"""

import sys
import urllib.error
import urllib.request

from sync_legal import ROOT, render

API = "https://api.reconnectaichat.com"
PAGES = ("privacy", "terms")


def fetch(name: str) -> str:
    request = urllib.request.Request(f"{API}/{name}", headers={"User-Agent": "reconnect-site-legal-check/1"})
    with urllib.request.urlopen(request, timeout=20) as response:
        if response.status != 200:
            raise SystemExit(f"{API}/{name}: HTTP {response.status}")
        return response.read().decode("utf-8")


def main() -> int:
    stale = []
    for name in PAGES:
        try:
            live = fetch(name)
        except urllib.error.URLError as error:
            print(f"{API}/{name}: cannot fetch ({error})")
            return 1
        page = ROOT / "site" / name / "index.html"
        current = page.read_text(encoding="utf-8")
        if render(current, live) != current:
            stale.append(f"site/{name}/index.html differs from {API}/{name}")
    for line in stale:
        print(line)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
