# loopedup.app

The Reconnect website, https://loopedup.app (Cloudflare Pages; `docs/cloudflare-loopedup-setup.md`,
including Phase 5, the redirect from reconnectaichat.com): one screen, system fonts, inline CSS, and no JavaScript,
analytics, web fonts, or external resource requests. Only `site/` is deployed.

## Preview

From this repository, run:

```sh
python3 -m http.server --directory site 8080
```

Open `http://127.0.0.1:8080/` or `http://127.0.0.1:8080/404.html`.
The palette follows the system's light/dark appearance. No build step is needed.

## Check

```sh
python3 tools/check.py
python3 tools/test_check.py
```

The gate uses Python's standard library, prints one line per failure, and exits 1
if anything fails. Success is silent; any failure blocks the Pages deploy job.
The test suite exercises the gate on temporary copies in ignored `.local/`.

## Copy and styles

The page copy (four paragraphs, the iPhone call to action), metadata, and footer
live in `site/index.html`. The 16 October 2026 update (voice-first lead, one
"coming next" line, black and white) is recorded in `docs/update-2026-10-16.md`.
`site/404.html` contains the missing-address message and home link. Each document
has one inline stylesheet; keep their shared styles identical. Since 25 December 2026 the
header on every page (home, 404, about, support, privacy policy and terms) is the Two-way ring
(an ink arc and a green arc, inline SVG, 40 px) beside the name; see `docs/update-2026-12-25.md`.

- `docs/update-2027-01-01.md`: the RECONNECT.AI LTD company wording and contacts; the founder credit removed.
- `docs/update-2026-12-25.md`: the Two-way ring logo, the name in the header, new icons and share image.
- `docs/update-2026-12-07.md`: the quiet founder credit in the home footer and the `/about/` page; the App
  Store call to action.
- `docs/update-2026-12-02.md`: the privacy policy and terms are generated from the app repository's server
  templates; the support page. Since 1 January 2027 `python3 tools/sync_legal.py` copies them from the live API
  pages instead (`--check` before every deploy).
- `docs/update-2026-10-27.md`: the privacy policy and terms pages (`site/privacy/`, `site/terms/`), copied from
  the production API; change both copies together. Superseded by the 2 December update.
- `docs/update-2026-10-16.md`: the owner's choices for the current copy and look.
- `docs/WO-W01-website.md`: binding implementation order.
- `docs/PROPOSAL-2026-10-06.md`: approved proposal and owner decisions.
- `docs/mock-2026-10-06.html`: historical approved mock; never deployed.
- `docs/evidence/wo-W01/`: browser captures, Lighthouse reports, and gate output.
- `STATUS.md`: implementation status, verification, and handoff questions.

## Regenerate assets

The images in `site/assets/` are written by the app repository's icon script, which holds the
ring's geometry (macOS, Xcode command line tools):

```sh
cd /path/to/Reconnect.AI
swift tools/brand/twoway_icon.swift --site /path/to/reconnectaichat.com
```

It writes the three tab icons, `favicon.svg`, the touch icon and the share image. The share
image keeps the wordmark's letter shapes from `tools/brand-masters/lockup-tight.png` and draws
the ring beside them. At 32 px and under the ring's two cuts are drawn 1.7 times wider so they
stay open.

## Delivery

`.github/workflows/pages.yml` checks the site before uploading `site/` and
deploying it on a push to `main`, or a manual workflow dispatch. The deploy job
depends on the gate and uses the `github-pages` environment.

The App Store listing (live since 4 December 2026) was taken off sale on 18 December 2026 until a
bigger update ships; the home page shows "Back on the App Store soon" instead of a link. The gate
still allows `apps.apple.com` only for that listing's path, so the link can be restored.
Repository visibility, Pages enablement, custom-domain settings, DNS, and HTTPS
are separate owner/Claude go-live work. This work order does not change them.
`site/CNAME` stays until GitHub Pages is retired.
