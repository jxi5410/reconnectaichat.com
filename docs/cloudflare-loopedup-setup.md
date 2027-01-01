# loopedup.app on Cloudflare Pages, Email Routing and Resend (item 504)

The same stack as Agents Live: Cloudflare Pages serves `site/`, Cloudflare Email Routing receives
`hello@loopedup.app`, and Resend sends as `loopedup.app` (return path `send.loopedup.app`).

**Until Phase 5 below, `reconnectaichat.com` stays exactly as it is.** Do not change its DNS, `.github/workflows/pages.yml`, `site/CNAME` or the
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
`api.reconnectaichat.com/healthz` still return 200 and its MX, SPF, DKIM, DNSSEC and API records are
unchanged. After Phase 5 use `--after-redirect`. HTTP requests are pinned to addresses from 1.1.1.1.

## State on 26 December 2026

Done and verified: Pages project `loopedup` deployed; `loopedup.app` and `www.loopedup.app` Active (Google
certificates); redirect rule `www.loopedup.app to apex (301)`; Email Routing enabled with
`hello@loopedup.app` forwarded to the owner's verified Gmail; DMARC `p=none`; Resend domain `loopedup.app`
Verified (eu-west-1); tokens `LoopedUp Pages Deploy` (Cloudflare Pages Edit, this account) and
`LoopedUp Sending` (Resend, sending only, `loopedup.app`) stored in the two mode-600 files. No test email
has been sent.

Note: the pages deployed on 26 December still carry `reconnectaichat.com` canonicals and contact
addresses. The branch `jxi5410/loopedup-sole-site` changes them.

## Phase 5: loopedup.app is the only site (owner, 30 December 2026)

`reconnectaichat.com/*` answers 301 to `https://loopedup.app/*`. Mail for `reconnectaichat.com` and
`api.reconnectaichat.com` do not change.

**On hold since 1 January 2027 (item 694):** `reconnectaichat.com` is now the company site of RECONNECT.AI LTD,
served from `main`. Do not add the redirect or merge this branch into `main` without a new owner decision.

### Before the redirect

1. **Google (item 398).** Google does not allow the app's homepage to redirect to another domain, and wants
   the privacy policy on the homepage's domain (https://support.google.com/cloud/answer/13807376). Changing
   the homepage or privacy link on the consent screen starts brand verification again
   (https://support.google.com/cloud/answer/15549049). So either wait for approval on
   `reconnectaichat.com`, or first verify `loopedup.app` in Search Console, add it to the authorised domains,
   change the consent-screen links to it and have Google accept them. Never redirect while the consent
   screen names `reconnectaichat.com` and a review is open. Check WorkOS (item 464) the same way.
2. The item 398 privacy text is live in the API and copied here with `tools/sync_legal.py`. A push to `main`
   also publishes to `reconnectaichat.com` through GitHub Pages: that is how Google sees the new policy, and
   also why this branch must not be merged while Google still reviews the old homepage.
3. Deploy this branch to Cloudflare Pages and run `verify_loopedup.sh`.
4. Every page body is wrapped in `<!--email_off-->` comments (`tools/check.py` requires them), so Cloudflare's
   Email Address Obfuscation leaves the email links readable without JavaScript. Keep them.
5. Send a test message to `hello@loopedup.app` from outside and confirm that it arrives.
6. App repository: change the canonicals in `server/app/templates/privacy/en.html` and `terms/en.html`,
   `oauth_client_metadata.py` and `granola_sync.py` (`client_uri`, terms and policy links), with their tests.
   App Store Connect: change the privacy, support and marketing URLs.

### Redirect: Caddy on the London server (recommended)

DNS stays at Spaceship, so MX, SPF, DKIM, the API record and DNSSEC are not involved. Spaceship signs the
edited records itself; never edit the DS record.

1. A day before, lower the TTL of the apex `A` records and the `www` CNAME to 60-300 seconds.
2. Get a certificate for `reconnectaichat.com` and `www.reconnectaichat.com` before the DNS change with a
   manual DNS-01 challenge (TXT `_acme-challenge` and `_acme-challenge.www` at Spaceship). Without it HTTPS
   fails from the DNS change until Caddy has its own certificate.
3. Back up `/opt/reconnect/caddy/Caddyfile`, add the block, run `caddy validate`, then `caddy reload` (not a
   container restart; the same Caddy serves the API). The certificate paths must be visible in the container.

   ```
   reconnectaichat.com, www.reconnectaichat.com {
       tls /path/to/fullchain.pem /path/to/privkey.pem
       redir https://loopedup.app{uri} 301
   }
   ```

   Test before DNS: `curl -sSI --resolve reconnectaichat.com:443:34.13.30.206 'https://reconnectaichat.com/privacy/?q=1'`.
4. At Spaceship replace the four apex `A` records (`185.199.108-111.153`) with one, `34.13.30.206`, and the
   `www` CNAME with `A 34.13.30.206`. Touch nothing else. Never put a CNAME at the apex: it would displace MX.
5. Run `bash tools/verify_loopedup.sh --after-redirect`, then delete the `tls` line and the challenge TXT
   records and reload, so that Caddy renews the certificate itself. Confirm the new certificate.
6. Leave GitHub Pages serving for at least a week. Then remove its custom domain, `site/CNAME` and
   `.github/workflows/pages.yml`. Keep the domain registered and redirecting for as long as mail uses it.

Rollback: restore the four `A` records and the `www` CNAME. Browsers can keep a 301 they already saw.

### Alternatives

- **Spaceship URL redirect:** offers 301 with HTTPS and needs no server, but it is not confirmed that it keeps
  the path and query or serves the apex without a certificate gap. Test on a spare name first.
- **Cloudflare redirect rule:** needs the whole zone moved to Cloudflare. With DNSSEC on, changing the
  nameservers before the DS record is removed and expired breaks mail and the API as well as the site.
  Not worth it for a redirect.
- **GitHub Pages:** cannot answer a 301 to another domain for every path.

The token in `cloudflare-pages.env` has no zone access (checked 30 December 2026: active, reads the
Pages project, sees no zones). It can deploy the site and cannot edit DNS.
