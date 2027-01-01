#!/usr/bin/env python3
"""Exercise the deployment boundary on disposable copies, never the real site."""

import shutil
import tempfile
import unittest
from pathlib import Path

from check import PRODUCT_PORTALS, ROOT, check_site


class GateTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / ".local"
        scratch.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self.temp.cleanup)
        self.site = Path(self.temp.name) / "site"
        shutil.copytree(ROOT / "site", self.site)
        self.index = self.site / "index.html"
        self.original = self.index.read_text(encoding="utf-8")

    def test_actual_site_passes(self):
        self.assertEqual(check_site(ROOT / "site"), [])

    def test_ready_copy_passes_silently(self):
        self.assertEqual(check_site(self.site), [])

    def test_rejects_unsafe_or_incomplete_html(self):
        cases = [
            ("<p>\u4e2d</p>", "CJK"),
            ("<p>&#x4e2d;</p>", "CJK"),
            ('<script src="https://example.com/a.js"></script>', "external script"),
            ('<p onpointerenter="alert(1)">Text</p>', "inline event handler"),
            ('<a href="java&#x09;script:alert(1)">Link</a>', "javascript:"),
            ('<a href="https://example.com/">Link</a>', "external URL"),
            ('<a href="//example.com/">Link</a>', "external URL"),
            ('<meta content="https://agentslive.app.evil.test/">', "external URL"),
            ('<img src="/assets/og.png">', "missing alt"),
            ('<img alt="Mark" src="/missing.png">', "does not resolve"),
            ('<a href="/missing/">Link</a>', "does not resolve"),
            ('<a href="#missing">Link</a>', "fragment does not resolve"),
            ('<img alt="Mark" src="/%2e%2e/secret.png">', "leaves site"),
            ('<img alt="Mark" src="https://agentslive.app/icon.png">', "external resource"),
            ('<style>@import "https://example.com/site.css";</style>', "CSS imports"),
            ('<style>body { background:url(https://example.com/a.png) }</style>', "external URL"),
            ('<iframe srcdoc="Hello"></iframe>', "embedded content"),
            ("<p>PENDING</p>", "PENDING"),
            ("<p>lorem</p>", "draft marker"),
            ("<p>TODO</p>", "draft marker"),
            ("<p>FIXME</p>", "draft marker"),
        ]
        for addition, reason in cases:
            with self.subTest(reason=reason, addition=addition):
                self.index.write_text(self.original.replace("</body>", addition + "</body>"), encoding="utf-8")
                self.assertTrue(any(reason in failure for failure in check_site(self.site)))

    def test_rejects_owner_personal_and_google_verification_refs(self):
        cases = [
            ("<p>Founder: Jie Xi</p>", "owner or personal reference"),
            ('<a href="https://www.linkedin.com/in/jiexi">Profile</a>', "owner or personal reference"),
            ('<a href="mailto:xj@reconnectaichat.com">Mail</a>', "owner or personal reference"),
            ('<meta name="google-site-verification" content="abc123">', "Google verification"),
            ("<p>Open Loops watches your calendar.</p>", "personal-agent"),
            ("<p>Back on the App Store soon</p>", "personal-agent"),
        ]
        for addition, reason in cases:
            with self.subTest(reason=reason, addition=addition):
                self.index.write_text(self.original.replace("</body>", addition + "</body>"), encoding="utf-8")
                self.assertTrue(any(reason in failure for failure in check_site(self.site)))
        (self.site / "google1234abcd.html").write_text("google-site-verification", encoding="utf-8")
        self.assertTrue(any("Google verification file" in failure for failure in check_site(self.site)))

    def test_non_home_pages_forbid_scripts(self):
        privacy = self.site / "privacy/index.html"
        privacy.write_text(privacy.read_text(encoding="utf-8").replace("</body>", "<script>1</script></body>"), encoding="utf-8")
        self.assertTrue(any("non-home" in failure for failure in check_site(self.site)))

    def test_every_required_head_element_is_enforced(self):
        for line in self.original.splitlines():
            if line.strip().startswith(("<meta", "<link", "<title")):
                with self.subTest(element=line.strip()):
                    self.index.write_text(self.original.replace(line, ""), encoding="utf-8")
                    self.assertTrue(any("head" in failure for failure in check_site(self.site)))

    def test_home_links_all_three_product_portals(self):
        for portal in PRODUCT_PORTALS:
            with self.subTest(portal=portal):
                self.index.write_text(self.original.replace(portal, "https://reconnectaichat.com/"), encoding="utf-8")
                self.assertTrue(any("missing product portal link" in failure for failure in check_site(self.site)))

    def test_legal_pages_are_required_and_linked(self):
        for page in ("privacy", "terms"):
            with self.subTest(page=page):
                shutil.rmtree(self.site)
                shutil.copytree(ROOT / "site", self.site)
                (self.site / page / "index.html").unlink()
                self.assertTrue(any("required file" in failure for failure in check_site(self.site)))
        for page in ("index.html", "404.html", "privacy/index.html", "terms/index.html"):
            for link in ("/privacy", "/terms"):
                with self.subTest(page=page, link=link):
                    shutil.rmtree(self.site)
                    shutil.copytree(ROOT / "site", self.site)
                    path = self.site / page
                    path.write_text(path.read_text(encoding="utf-8").replace(f'href="{link}"', 'href="/"'), encoding="utf-8")
                    self.assertTrue(any(f"footer link to {link}" in failure for failure in check_site(self.site)))

    def test_legal_page_identity_and_umbrella_terms_are_enforced(self):
        privacy = self.site / "privacy/index.html"
        text = privacy.read_text(encoding="utf-8")
        cases = [
            (text.replace("https://reconnectaichat.com/privacy", "https://reconnectaichat.com/"), "canonical"),
            (text.replace("<title>Privacy Policy — RECONNECT.AI LTD</title>", "<title>Reconnect</title>"), "title"),
            (text.replace("<h1>", "<h2>").replace("</h1>", "</h2>"), "h1"),
            (text.replace('<html lang="en">', "<html>"), "lang"),
            (text.replace("17506546", "00000000"), "17506546"),
        ]
        for changed, reason in cases:
            with self.subTest(reason=reason):
                privacy.write_text(changed, encoding="utf-8")
                self.assertTrue(any(reason in failure for failure in check_site(self.site)))

    def test_obsolete_pages_are_rejected(self):
        (self.site / "support").mkdir()
        (self.site / "support/index.html").write_text("<!doctype html><html lang='en'></html>", encoding="utf-8")
        self.assertTrue(any("obsolete" in failure for failure in check_site(self.site)))

    def test_size_limit(self):
        self.index.write_text(self.original + " " * (12 * 1024), encoding="utf-8")
        self.assertTrue(any("exceeds 12 KB" in failure for failure in check_site(self.site)))

    def test_symlink_is_rejected(self):
        (self.site / "alias.html").symlink_to(self.index)
        self.assertTrue(any("symlink" in failure for failure in check_site(self.site)))

    def test_non_utf8_html_is_rejected(self):
        self.index.write_bytes(b"\xff" + self.original.encode())
        self.assertTrue(any("UTF-8" in failure for failure in check_site(self.site)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
