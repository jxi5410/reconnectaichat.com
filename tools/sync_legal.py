#!/usr/bin/env python3
"""Generate site/privacy/ and site/terms/ from the live API pages.

The source is what production serves at https://api.reconnectaichat.com/privacy and /terms. The
API swaps lines by runtime flag, so the raw templates in the app repository (jxi5410/Reconnect.AI)
can differ from the served text; use them only to compare. This script copies the text between
<main> and </main> into this site's own page, keeping the site's head, ring header and footer.

    python3 tools/sync_legal.py                               # write both pages from the live API
    python3 tools/sync_legal.py --check                       # exit 1 if either differs
    python3 tools/sync_legal.py /path/to/Reconnect.AI --check # compare with raw templates

Run --check before every website deploy and after every policy or terms change. Standard library only.
"""

import argparse
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.reconnectaichat.com"
# Production values for placeholders in raw templates; the served pages have none.
VALUES = {
    "{{ENTITY}}": "RECONNECT.AI LTD",
    "{{CONTACT_EMAIL}}": "hello@reconnectaichat.com",
    "{{GUEST_RETENTION_DAYS}}": "30",
}
PAGES = {
    "privacy": "server/app/templates/privacy/en.html",
    "terms": "server/app/templates/terms/en.html",
}
BLOCK = re.compile(r"(<(?:h1|h2|p|li|dt|dd)\b[^>]*>.*?</(?:h1|h2|p|li|dt|dd)>|</?(?:ul|dl)>)", re.S)


def article(template: str) -> str:
    main = re.search(r"<main>(.*)</main>", template, re.S)
    if main is None:
        raise SystemExit("template has no <main>")
    body = main.group(1)
    for token, value in VALUES.items():
        body = body.replace(token, value)
    if "{{" in body:
        raise SystemExit("template has an unknown placeholder")
    body = re.sub(r"<footer>(.*?)</footer>", r'<p class="closing">\1</p>', body, flags=re.S)
    # Text outside the copied blocks would be lost without warning.
    left = re.sub(r"<!--.*?-->|<[^>]+>", "", BLOCK.sub("", body), flags=re.S).strip()
    if left:
        raise SystemExit(f"source has text outside the known blocks: {left[:80]!r}")
    lines, depth = [], 0
    for block in BLOCK.findall(body):
        block = re.sub(r"\s+", " ", block.strip())
        if block in ("</ul>", "</dl>"):
            depth -= 1
        lines.append("      " + "  " * depth + block)
        if block.startswith(("<ul", "<dl")) and not block.endswith(("</ul>", "</dl>")):
            depth += 1
    return "\n".join(lines)


def render(site_page: str, template: str) -> str:
    start = site_page.index('<article class="legal">') + len('<article class="legal">')
    end = site_page.index("    </article>")
    return site_page[:start] + "\n" + article(template) + "\n" + site_page[end:]


def fetch(name: str) -> str:
    request = urllib.request.Request(f"{API}/{name}", headers={"User-Agent": "reconnect-site-legal-check/1"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.status != 200:
                raise SystemExit(f"{API}/{name}: HTTP {response.status}")
            return response.read().decode("utf-8")
    except urllib.error.URLError as error:
        raise SystemExit(f"{API}/{name}: cannot fetch ({error})")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("app_repo", type=Path, nargs="?", help="raw templates; default: the live API pages")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    # Read both sources before writing either page.
    if args.app_repo:
        sources = {name: (path, (args.app_repo / path).read_text(encoding="utf-8")) for name, path in PAGES.items()}
    else:
        sources = {name: (f"{API}/{name}", fetch(name)) for name in PAGES}
    stale, wanted = [], {}
    for name, (label, source) in sources.items():
        page = ROOT / "site" / name / "index.html"
        current = page.read_text(encoding="utf-8")
        text = render(current, source)
        if text != current:
            wanted[page] = text
            stale.append(f"site/{name}/index.html differs from {label}")
    if not args.check:
        for page, text in wanted.items():
            page.write_text(text, encoding="utf-8")
        return 0
    for line in stale:
        print(line)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
