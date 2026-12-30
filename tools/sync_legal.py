#!/usr/bin/env python3
"""Generate site/privacy/ and site/terms/ from the app repository's server templates.

The policy and the terms have one source: `server/app/templates/privacy/en.html` and
`server/app/templates/terms/en.html` in the app repository (jxi5410/Reconnect.AI). Their
canonical address is this site (https://loopedup.app/privacy and /terms); the API pages'
rel=canonical is set in the app repository and must be changed there to match. This script
copies the text between <main> and </main> into this site's own page, keeping the site's head,
ring header and footer, and fills the three placeholders with the production values.

    python3 tools/sync_legal.py /path/to/Reconnect.AI          # write both pages
    python3 tools/sync_legal.py /path/to/Reconnect.AI --check  # exit 1 if either differs

Run --check before every website deploy and after every policy or terms change in the app
repository. Standard library only.
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Production values of the API's PRIVACY_ENTITY, PRIVACY_CONTACT_EMAIL and GUEST_RETENTION_DAYS.
VALUES = {
    "{{ENTITY}}": "RECONNECT.AI LTD",
    "{{CONTACT_EMAIL}}": "xj@reconnectaichat.com",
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("app_repo", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    stale = []
    for name, source in PAGES.items():
        page = ROOT / "site" / name / "index.html"
        current = page.read_text(encoding="utf-8")
        wanted = render(current, (args.app_repo / source).read_text(encoding="utf-8"))
        if wanted == current:
            continue
        if args.check:
            stale.append(f"site/{name}/index.html differs from {source}")
        else:
            page.write_text(wanted, encoding="utf-8")
    for line in stale:
        print(line)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
