# loopedup.app on Cloudflare Pages, Email Routing and Resend (item 504)

The same stack as Agents Live: Cloudflare Pages serves `site/`, Cloudflare Email Routing receives
`hello@loopedup.app`, and Resend sends as `loopedup.app` (return path `send.loopedup.app`).

**`reconnectaichat.com` stays exactly as it is until items 398 (Google OAuth verification) and 464
(WorkOS verification) clear.** Do not change its DNS, `.github/workflows/pages.yml`, `site/CNAME` or the
privacy policy and terms text. GitHub Pages keeps serving it. `site/CNAME` does nothing on Cloudflare Pages
and stays until Phase 5.

## Phase 2: Cloudflare Pages

1. In Cloudflare, add the zone `loopedup.app` and point the registrar at the two assigned
   `*.ns.cloudflare.com` nameservers.
2. Create the Pages project `loopedup` (production branch `main`), Direct Upload, no Git connection:
   deploys come from `tools/deploy_pages.sh`. Note: `wrangler pages project create` fails with a
   Pages-only token (wrangler 4 probes the Workers scripts API first) and writes a stray `wrangler.jsonc`;
   create the project with `POST /accounts/<id>/pages/projects` or in the dashboard instead.
3. Project > Custom domains: add `loopedup.app` and `www.loopedup.app`, and add proxied CNAMEs `@` and
   `www` to `loopedup.pages.dev` in the zone. Wait for both domains to show Active.
4. Zone `loopedup.app` > Rules > Redirect Rules > Create: when hostname equals `www.loopedup.app`,
   dynamic redirect to `concat("https://loopedup.app", http.request.uri.path)`, status **301**, preserve
   query string.
5. My Profile > API Tokens > Create Token > Custom: permission **Account > Cloudflare Pages > Edit**,
   account resources limited to this account only. No zone permissions.
6. Store it on the Mac (never in the repo):

   ```sh
   mkdir -p ~/.config/reconnect
   umask 077
   cat > ~/.config/reconnect/cloudflare-pages.env   # type the two lines, then Ctrl-D
   # CLOUDFLARE_API_TOKEN=...
   # CLOUDFLARE_ACCOUNT_ID=...
   chmod 600 ~/.config/reconnect/cloudflare-pages.env
   ```

7. Preflight, then deploy:

   ```sh
   bash tools/deploy_pages.sh --dry-run   # gates + wrangler, no credentials, no upload
   bash tools/deploy_pages.sh             # gates, then wrangler pages deploy site
   ```

   The script runs `python3 tools/check.py` and, by default, `python3 tools/check_legal_live.py`, which
   compares the privacy policy and terms with the live `https://api.reconnectaichat.com/privacy` and `/terms`
   (these include runtime flag lines such as RADAR_EMAIL_READING). `--app-repo <path>` or `--app-ref <ref>`
   compare with the raw app templates via `sync_legal.py` instead; `--skip-legal` skips the check. Project name: `CF_PAGES_PROJECT` (default `loopedup`).

## Phase 3: email

1. Zone `loopedup.app` > Email > Email Routing > Enable. Let Cloudflare add its MX records
   (`route1/2/3.mx.cloudflare.net`) and the SPF TXT `v=spf1 include:_spf.mx.cloudflare.net ~all`.
2. Destination addresses: add the owner's Gmail and confirm the verification email.
3. Routing rules: custom address `hello@loopedup.app` > Send to the owner's Gmail.
4. Resend > Domains > Add `loopedup.app`, region Ireland (eu-west-1), return path `send` (the same as
   agentslive.app). Choose Manual setup and add these records in Cloudflare, DNS only (grey cloud):
   - TXT `resend._domainkey` (DKIM public key from Resend)
   - CNAME `send` to `send.forge.rmta.net` (return path)
   - CNAME `rsend` to `rsend-euw1.forge.rmta.net` (SPF)

   Do not add Resend's optional MX at `@` (receiving): it would compete with Cloudflare Email Routing.
   Leave Resend receiving off. Then "I've already added the records" and wait for Verified.
5. DMARC: TXT `_dmarc` with `v=DMARC1; p=none; rua=mailto:hello@loopedup.app`. Raise it to
   `p=quarantine` once reports look clean.
6. Resend > API Keys > Create `LoopedUp Sending`: permission **Sending access**, domain `loopedup.app` only. Store it:

   ```sh
   umask 077
   cat > ~/.config/reconnect/resend.env   # RESEND_API_KEY=..., then Ctrl-D
   chmod 600 ~/.config/reconnect/resend.env
   ```

7. Outbound test (sends only with `--confirm-send`), then check Show original in Gmail for SPF, DKIM and
   DMARC PASS:

   ```sh
   python3 tools/send_test_resend.py --to <owner gmail>                 # preflight
   python3 tools/send_test_resend.py --to <owner gmail> --confirm-send  # one message
   ```

   Inbound test: send a message to `hello@loopedup.app` and confirm it reaches the Gmail inbox.

## Verify

```sh
bash tools/verify_loopedup.sh
```

Read-only. Checks the NS, MX, SPF, DMARC, Email Routing DKIM and Resend records through 1.1.1.1; HTTP 200
on `/`, `/privacy/`, `/terms/`, `/support/` and `/assets/og.png`, 404 on a missing path; 301 from `www` to
the apex (path and query kept); and that `reconnectaichat.com/`, `/privacy/`, `/terms/` and
`api.reconnectaichat.com/healthz` still return 200. HTTP requests are pinned to addresses from 1.1.1.1.

## State on 26 December 2026

Done and verified: Pages project `loopedup` deployed; `loopedup.app` and `www.loopedup.app` Active (Google
certificates); redirect rule `www.loopedup.app to apex (301)`; Email Routing enabled with
`hello@loopedup.app` forwarded to the owner's verified Gmail; DMARC `p=none`; Resend domain `loopedup.app`
Verified (eu-west-1); tokens `LoopedUp Pages Deploy` (Cloudflare Pages Edit, this account) and
`LoopedUp Sending` (Resend, sending only, `loopedup.app`) stored in the two mode-600 files. No test email
has been sent.

Note: the pages served on `loopedup.app` still carry `reconnectaichat.com` canonicals and contact
addresses; changing them is later-phase work, after 398 and 464.
