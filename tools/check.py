#!/usr/bin/env python3
"""Offline, standard-library deployment gate for reconnectaichat.com. Success is silent; failures exit 1."""

import argparse
import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_HOSTS = {
    "reconnectaichat.com",
    "agentslive.app",
    "loopedup.app",
    "slowwire.ai",
    "ico.org.uk",
}
PRODUCT_PORTALS = (
    "https://agentslive.app",
    "https://loopedup.app",
    "https://slowwire.ai",
)
ALLOWED_MAILTO = {"mailto:hello@reconnectaichat.com"}
LEGAL_PAGES = {
    "privacy/index.html": ("https://reconnectaichat.com/privacy", "Privacy Policy — RECONNECT.AI LTD"),
    "terms/index.html": ("https://reconnectaichat.com/terms", "Terms of Service & Intellectual Property — RECONNECT.AI LTD"),
}
DESCRIPTION = "RECONNECT.AI LTD — parent company of Agents Live, Looped Up, and SlowWire."
CJK = re.compile(
    "[\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\ufe30-\ufe4f\uff66-\uff9f"
    "\U0001b000-\U0001b2ff\U00020000-\U000323af]"
)
URL = re.compile(r"(?:[a-z][a-z0-9+.-]*:)?//[^\s\"'<>]+", re.I)
FORBIDDEN_OWNER_PATTERNS = (
    re.compile(r"\bjie\s+xi\b", re.I),
    re.compile(r"\bjiexi\b", re.I),
    re.compile(r"\bjxi5410\b", re.I),
    re.compile(r"xj@reconnectaichat\.com", re.I),
    re.compile(r"linkedin\.com", re.I),
)
FORBIDDEN_PRODUCT_PATTERNS = (
    re.compile(r"\bopen\s+loops\b", re.I),
    re.compile(r"\bapp\s+store\b", re.I),
    re.compile(r"\btestflight\b", re.I),
    re.compile(r"\bgranola\b", re.I),
    re.compile(r"\bwispr\s+flow\b", re.I),
    re.compile(r"google-site-verification", re.I),
)
DISALLOWED_SCRIPT_API = re.compile(r"\b(?:fetch|XMLHttpRequest|WebSocket|eval|Function|importScripts)\b")


class Document(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.tags, self.head_tags, self.ids = [], [], set()
        self.scripts = []
        self.in_head = self.in_title = self.in_style = self.in_script = False
        self.title = self.css = ""
        self._current_script = ""
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        self.tags.append((tag, attributes))
        if tag == "head":
            self.in_head = True
        if self.in_head:
            self.head_tags.append((tag, attributes))
        self.in_title = tag == "title" and self.in_head or self.in_title
        self.in_style = tag == "style" or self.in_style
        if tag == "script":
            self.in_script = True
            self._current_script = ""
        if attributes.get("id"):
            self.ids.add(attributes["id"])

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False
        if tag == "title":
            self.in_title = False
        if tag == "style":
            self.in_style = False
        if tag == "script":
            self.in_script = False
            self.scripts.append(self._current_script)
            self._current_script = ""

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.in_style:
            self.css += data
        if self.in_script:
            self._current_script += data


def check_site(site):
    site = site.resolve()
    failures, documents, sources = [], {}, {}

    def fail(path, message):
        line = f"site/{path.relative_to(site).as_posix()}: {message}"
        if line not in failures:
            failures.append(line)

    required = [
        "index.html",
        "404.html",
        *LEGAL_PAGES,
        "CNAME",
        "robots.txt",
        "sitemap.xml",
        "assets/favicon.svg",
        "assets/favicon-32.png",
        "assets/favicon-192.png",
        "assets/favicon-512.png",
        "assets/apple-touch-icon.png",
        "assets/og.png",
    ]
    for name in required:
        if not (site / name).is_file():
            fail(site / name, "required file is missing.")

    for obsolete in ("about/index.html", "support/index.html"):
        if (site / obsolete).exists():
            fail(site / obsolete, "obsolete personal-agent/founder page must not exist.")

    cname = site / "CNAME"
    if cname.is_file() and cname.read_text(encoding="utf-8").strip() != "reconnectaichat.com":
        fail(cname, "CNAME must stay reconnectaichat.com.")

    for path in sorted(site.rglob("*")):
        if path.is_symlink():
            fail(path, "symlinks are not deployable site files.")
            continue
        if not path.is_file():
            continue
        if re.match(r"^google[0-9a-f]+\.html$", path.name, re.I):
            fail(path, "Google verification file must not exist on reconnectaichat.com.")
        if path.suffix.lower() in {".js", ".mjs", ".cjs", ".woff", ".woff2", ".ttf", ".otf"}:
            fail(path, "external JavaScript and web font files are forbidden.")
        raw = path.read_bytes()
        if b"PENDING" in raw:
            fail(path, "PENDING placeholder must be replaced before deployment.")
        if re.search(rb"\b(?:lorem|TODO|FIXME)\b", raw, re.I):
            fail(path, "draft marker (lorem, TODO or FIXME).")
        try:
            source = raw.decode("utf-8")
        except UnicodeDecodeError:
            if path.suffix.lower() != ".png":
                fail(path, "site text must be UTF-8.")
            continue
        decoded = unescape(source)
        if CJK.search(decoded):
            fail(path, "CJK character is forbidden.")
        if "PENDING" in decoded:
            fail(path, "PENDING placeholder must be replaced before deployment.")
        if re.search(r"\b(?:lorem|TODO|FIXME)\b", decoded, re.I):
            fail(path, "draft marker (lorem, TODO or FIXME).")
        if re.search(r"javascript\s*:", decoded, re.I):
            fail(path, "javascript: URL is forbidden.")
        for pat in FORBIDDEN_OWNER_PATTERNS:
            if pat.search(decoded):
                fail(path, f"owner or personal reference is forbidden: {pat.pattern}")
        for pat in FORBIDDEN_PRODUCT_PATTERNS:
            if pat.search(decoded):
                fail(path, f"personal-agent or Google verification reference is forbidden: {pat.pattern}")
        if path.suffix.lower() == ".html":
            documents[path] = Document(source)
            sources[path] = decoded

    def reference(path, value, resource=False):
        value = value.strip()
        normalized = re.sub(r"[\x00-\x20]", "", value)
        if normalized.lower().startswith("javascript:"):
            fail(path, "javascript: URL is forbidden.")
            return
        try:
            url = urlsplit(normalized)
        except ValueError:
            fail(path, f"invalid URL: {value}")
            return
        if url.scheme == "mailto" and not resource:
            if value not in ALLOWED_MAILTO:
                fail(path, f"unexpected mailto link: {value}")
            return
        if url.netloc or url.scheme:
            if url.scheme not in ("", "https") or url.hostname not in ALLOWED_HOSTS or url.username or url.password:
                fail(path, f"external URL is not allowed: {value}")
                return
            if url.hostname != "reconnectaichat.com":
                if resource:
                    fail(path, f"external resource request is forbidden: {value}")
                return
        target_path = unquote(url.path)
        target = site / target_path.lstrip("/") if target_path.startswith("/") else path.parent / target_path
        if not target_path:
            target = path
        target = target.resolve()
        if not target.is_relative_to(site):
            fail(path, f"internal reference leaves site/: {value}")
            return
        if target.is_dir():
            target /= "index.html"
        if not target.is_file():
            fail(path, f"internal reference does not resolve: {value}")
        elif url.fragment and target in documents and unquote(url.fragment) not in documents[target].ids:
            fail(path, f"internal fragment does not resolve: {value}")

    index = site / "index.html"
    for path, doc in documents.items():
        script_tags = [(tag, attrs) for tag, attrs in doc.tags if tag == "script"]
        if path != index and script_tags:
            fail(path, "script tag is forbidden on non-home pages.")
        elif path == index:
            if len(script_tags) > 1:
                fail(path, "at most one inline script tag is allowed on index.html.")
            for _, attrs in script_tags:
                if "src" in attrs:
                    fail(path, "external script src is forbidden.")
            for body in doc.scripts:
                if URL.search(body) or DISALLOWED_SCRIPT_API.search(body):
                    fail(path, "inline script must not make network requests or evaluate dynamic code.")

        for tag, attrs in doc.tags:
            for name, value in attrs.items():
                if name.startswith("on"):
                    fail(path, f"inline event handler is forbidden: {name}")
                if value and re.sub(r"\s", "", value).lower().startswith("javascript:"):
                    fail(path, "javascript: URL is forbidden.")
                if name in {"href", "src", "content", "poster", "action"} and value is not None:
                    if name == "content":
                        for found in URL.findall(value):
                            reference(path, found)
                        if not URL.search(value) and (
                            attrs.get("property") in {"og:image", "og:url"} or attrs.get("name") == "twitter:image"
                        ):
                            reference(path, value)
                    else:
                        reference(path, value, resource=name != "href" or tag != "a")
                if name == "srcset" and value:
                    for candidate in value.split(","):
                        if candidate.strip():
                            reference(path, candidate.strip().split()[0], resource=True)
            if tag == "img" and "alt" not in attrs:
                fail(path, "img element is missing alt text.")
            if tag in {"iframe", "object", "embed"} or "srcdoc" in attrs:
                fail(path, f"active embedded content is forbidden: {tag}")
            if tag == "meta" and attrs.get("http-equiv", "").lower() == "refresh":
                fail(path, "meta refresh is forbidden.")
        css = doc.css + "\n" + "\n".join(attrs.get("style", "") or "" for _, attrs in doc.tags)
        if re.search(r"@import|@font-face", css, re.I):
            fail(path, "CSS imports and web fonts are forbidden.")
        for value in re.findall(r"url\(\s*['\"]?(.*?)['\"]?\s*\)", css, re.I):
            reference(path, value, resource=True)

    for path, doc in documents.items():
        hrefs = {attrs.get("href") for tag, attrs in doc.tags if tag == "a"}
        for legal in ("/privacy", "/terms"):
            if legal not in hrefs:
                fail(path, f"footer link to {legal} is missing.")
        if "RECONNECT.AI LTD" not in sources[path]:
            fail(path, "corporate name RECONNECT.AI LTD is missing.")

    for name, (canonical, title) in LEGAL_PAGES.items():
        page = site / name
        if page not in documents:
            continue
        doc = documents[page]
        text = sources[page]
        hrefs = {attrs.get("href") for tag, attrs in doc.tags if tag == "a"}
        if not any(t == "link" and a.get("rel") == "canonical" and a.get("href") == canonical for t, a in doc.head_tags):
            fail(page, f"missing or incorrect canonical link: {canonical}")
        if doc.title.strip() != title:
            fail(page, "missing or incorrect head title.")
        if not any(
            t == "meta" and a.get("name") == "viewport" and a.get("content") == "width=device-width, initial-scale=1"
            for t, a in doc.head_tags
        ):
            fail(page, "missing viewport meta.")
        if not any(tag == "html" and attrs.get("lang") == "en" for tag, attrs in doc.tags):
            fail(page, "html lang must be en.")
        if sum(tag == "style" for tag, _ in doc.tags) != 1:
            fail(page, "exactly one inline style element is required.")
        if sum(tag == "h1" for tag, _ in doc.tags) != 1:
            fail(page, "exactly one h1 is required.")
        if not page.read_text(encoding="utf-8").lstrip().lower().startswith("<!doctype html>"):
            fail(page, "HTML5 doctype is required.")
        for required_term in ("17506546", "England and Wales", "Agents Live", "Looped Up", "SlowWire"):
            if required_term not in text:
                fail(page, f"missing required umbrella term: {required_term}")
        for portal in PRODUCT_PORTALS:
            if portal not in hrefs:
                fail(page, f"missing product portal link: {portal}")

    if index.is_file() and index.stat().st_size > 12 * 1024:
        fail(index, f"index.html exceeds 12 KB ({index.stat().st_size} bytes).")
    if index in documents:
        doc = documents[index]
        hrefs = {attrs.get("href") for tag, attrs in doc.tags if tag == "a"}
        for portal in PRODUCT_PORTALS:
            if portal not in hrefs:
                fail(index, f"missing product portal link: {portal}")
        expected = [
            ("meta", {"name": "description", "content": DESCRIPTION}),
            ("link", {"rel": "canonical", "href": "https://reconnectaichat.com/"}),
            ("meta", {"property": "og:type", "content": "website"}),
            ("meta", {"property": "og:site_name", "content": "Reconnect"}),
            ("meta", {"property": "og:title", "content": "Reconnect"}),
            ("meta", {"property": "og:description", "content": DESCRIPTION}),
            ("meta", {"property": "og:url", "content": "https://reconnectaichat.com/"}),
            ("meta", {"property": "og:image", "content": "https://reconnectaichat.com/assets/og.png"}),
            ("meta", {"property": "og:image:width", "content": "1200"}),
            ("meta", {"property": "og:image:height", "content": "630"}),
            ("meta", {"property": "og:image:alt", "content": "Reconnect monochrome ring mark and wordmark"}),
            ("meta", {"name": "twitter:card", "content": "summary_large_image"}),
            ("meta", {"name": "twitter:title", "content": "Reconnect"}),
            ("meta", {"name": "twitter:description", "content": DESCRIPTION}),
            ("meta", {"name": "twitter:image", "content": "https://reconnectaichat.com/assets/og.png"}),
            ("meta", {"name": "theme-color", "content": "#0e0e0d"}),
            ("link", {"rel": "apple-touch-icon", "href": "/assets/apple-touch-icon.png"}),
            ("link", {"rel": "icon", "type": "image/svg+xml", "href": "/assets/favicon.svg"}),
            ("meta", {"name": "viewport", "content": "width=device-width, initial-scale=1"}),
            ("meta", {"charset": "utf-8"}),
        ] + [
            ("link", {"rel": "icon", "type": "image/png", "sizes": f"{size}x{size}", "href": f"/assets/favicon-{size}.png"})
            for size in (32, 192, 512)
        ]
        for tag, attrs in expected:
            if not any(t == tag and all(a.get(k) == v for k, v in attrs.items()) for t, a in doc.head_tags):
                fail(index, f"missing or incorrect head element: {tag} {attrs}")
        if doc.title.strip() != "Reconnect":
            fail(index, "missing or incorrect head title.")
        if not any(tag == "html" and attrs.get("lang") == "en" for tag, attrs in doc.tags):
            fail(index, "html lang must be en.")
        if sum(tag == "style" for tag, _ in doc.tags) != 1:
            fail(index, "exactly one inline style element is required.")
        if not index.read_text(encoding="utf-8").lstrip().lower().startswith("<!doctype html>"):
            fail(index, "HTML5 doctype is required.")
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=ROOT / "site", help="Site root; defaults to this repo's site/.")
    failures = check_site(parser.parse_args().site)
    for failure in failures:
        print(failure)
    raise SystemExit(1 if failures else 0)
