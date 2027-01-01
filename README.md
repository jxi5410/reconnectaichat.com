# reconnectaichat.com

Corporate umbrella portal for **RECONNECT.AI LTD** (Company No. 17506546, England and Wales), parent
company and intellectual property holder for **Agents Live**, **Looped Up**, and **SlowWire**.

Only `site/` is deployed. No build step, web fonts, analytics, cookies, or external resource requests.

## Structure

- `site/index.html` — Minimal conceptual portal with access buttons for Agents Live (`https://agentslive.app`), Looped Up (`https://loopedup.app`), and SlowWire (`https://slowwire.ai`).
- `site/privacy/index.html` — Corporate umbrella Privacy Policy (HTTP 200; directs users to each product's own website for product-specific policies and OAuth disclosures).
- `site/terms/index.html` — Corporate umbrella Terms of Service & Intellectual Property notice (HTTP 200).
- `site/404.html` — Minimal 404 page.
- `site/CNAME` — Custom domain (`reconnectaichat.com`) for GitHub Pages.
- `site/assets/` — Monochrome obsidian icons (`favicon.svg`, `favicon-32.png`, `favicon-192.png`, `favicon-512.png`, `apple-touch-icon.png`) and Open Graph preview (`og.png`).

## Preview

```sh
python3 -m http.server --directory site 8080
```

Open `http://127.0.0.1:8080/`, `/privacy/`, `/terms/`, or `/404.html`.

## Check

```sh
python3 tools/check.py
python3 tools/test_check.py
```

The deployment gate (`tools/check.py`) uses Python's standard library, prints one line per failure,
and exits 1 on failure. Success is silent. `.github/workflows/pages.yml` runs the gate before
deploying `site/` to GitHub Pages on pushes to `main`.
