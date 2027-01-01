#!/usr/bin/env bash
# Read-only checks for loopedup.app after Cloudflare Pages, Email Routing and Resend DNS are set up
# (item 504), plus a zero-regression check on reconnectaichat.com. Makes DNS queries and HTTP GET/HEAD
# requests only; changes nothing. Exits 1 if any check fails.
#
#   bash tools/verify_loopedup.sh                   # reconnectaichat.com still serves its own pages
#   bash tools/verify_loopedup.sh --after-redirect  # reconnectaichat.com answers 301 to loopedup.app
set -uo pipefail

AFTER_REDIRECT=0
case "${1:-}" in
  "") ;;
  --after-redirect) AFTER_REDIRECT=1 ;;
  *) echo "error: unknown argument: $1" >&2; exit 2 ;;
esac

RESOLVER="${RESOLVER:-1.1.1.1}"
DOMAIN="loopedup.app"
FAILURES=0

pass() { printf 'PASS  %s\n' "$*"; }
fail() { printf 'FAIL  %s\n' "$*"; FAILURES=$((FAILURES + 1)); }

# dns <type> <name> <label> <grep -E pattern or empty for any answer>
dns() {
  local type="$1" name="$2" label="$3" pattern="$4" answer
  answer="$(dig +short +time=5 +tries=2 "@$RESOLVER" "$type" "$name" 2>/dev/null)"
  if [ -z "$answer" ]; then
    fail "$type $name ($label): no answer"
  elif [ -n "$pattern" ] && ! grep -qiE "$pattern" <<<"$answer"; then
    fail "$type $name ($label): unexpected answer: $(tr '\n' ' ' <<<"$answer")"
  else
    pass "$type $name ($label): $(tr '\n' ' ' <<<"$answer")"
  fi
}

# http <expected code> <url> [expected redirect target]
http() {
  local want="$1" url="$2" target="${3:-}" out code location
  local host ip pin=()
  # Resolve through $RESOLVER as well, so a stale local negative cache cannot fail the check.
  host="${url#https://}"; host="${host%%/*}"
  ip="$(dig +short +time=5 +tries=2 "@$RESOLVER" A "$host" 2>/dev/null | grep -E '^[0-9.]+$' | head -n 1)"
  [ -n "$ip" ] && pin=(--resolve "$host:443:$ip")
  out="$(curl -sS -o /dev/null --max-time 15 "${pin[@]}" -w '%{http_code} %{redirect_url}' "$url" 2>/dev/null)" || out="000 "
  code="${out%% *}"
  location="${out#* }"
  if [ "$code" != "$want" ]; then
    fail "$url: HTTP $code (want $want)"
  elif [ -n "$target" ] && [ "$location" != "$target" ]; then
    fail "$url: HTTP $code to '$location' (want $target)"
  else
    pass "$url: HTTP $code${location:+ -> $location}"
  fi
}

echo "== DNS via $RESOLVER"
dns NS  "$DOMAIN"                          "Cloudflare nameservers"      'ns\.cloudflare\.com\.?$'
dns MX  "$DOMAIN"                          "Cloudflare Email Routing"    'route[0-9]+\.mx\.cloudflare\.net'
dns TXT "$DOMAIN"                          "SPF"                         'v=spf1 .*include:_spf\.mx\.cloudflare\.net'
dns TXT "_dmarc.$DOMAIN"                   "DMARC"                       'v=DMARC1'
dns TXT "cf2024-1._domainkey.$DOMAIN"       "Email Routing DKIM"          'v=DKIM1'
# Resend (Forge, eu-west-1): DKIM on the root domain, return path and SPF through CNAMEs.
dns TXT "resend._domainkey.$DOMAIN"        "Resend DKIM"                 'p=[A-Za-z0-9+/]'
dns CNAME "send.$DOMAIN"                   "Resend return path"          '^send\.forge\.rmta\.net\.?$'
dns CNAME "rsend.$DOMAIN"                  "Resend SPF"                  '^rsend-euw1\.forge\.rmta\.net\.?$'

# content <url>: company wording present, no personal mailbox. Needs the current site/ to be deployed.
content() {
  local url="$1" body want missing=""
  body="$(curl -sSL --max-time 15 "$url" 2>/dev/null)"
  for want in "© 2027 RECONNECT.AI LTD" "Looped Up is a product of RECONNECT.AI LTD" "17506546" \
    "5 Bramfield Road" "hello@loopedup.app" "hello@reconnectaichat.com"; do
    grep -qF "$want" <<<"$body" || missing="$missing [$want]"
  done
  if [ -n "$missing" ]; then
    fail "$url: missing$missing"
  elif grep -qi 'xj@' <<<"$body"; then
    fail "$url: personal mailbox present"
  else
    pass "$url: company wording"
  fi
}

echo "== loopedup.app over HTTPS"
for path in / /privacy/ /terms/ /support/ /about/ /assets/og.png; do
  http 200 "https://$DOMAIN$path"
done
http 404 "https://$DOMAIN/this-page-does-not-exist"
http 301 "https://www.$DOMAIN/" "https://$DOMAIN/"
http 301 "https://www.$DOMAIN/privacy/?q=1" "https://$DOMAIN/privacy/?q=1"

echo "== loopedup.app company wording"
for path in / /privacy/ /terms/ /support/ /about/ /this-page-does-not-exist; do
  content "https://$DOMAIN$path"
done

echo "== reconnectaichat.com mail and API (must never change)"
dns MX  reconnectaichat.com                   "Google Workspace"            '^1 smtp\.google\.com\.$'
dns TXT reconnectaichat.com                   "SPF"                         'v=spf1 include:_spf\.google\.com'
dns TXT google._domainkey.reconnectaichat.com "Google DKIM"                 'v=DKIM1'
dns DS  reconnectaichat.com                   "DNSSEC"                      '^41467 13 2 '
dns A   api.reconnectaichat.com               "production API"              '^34\.13\.30\.206$'
http 200 https://api.reconnectaichat.com/healthz

if [ "$AFTER_REDIRECT" -eq 1 ]; then
  echo "== reconnectaichat.com redirects to $DOMAIN"
  for host in reconnectaichat.com www.reconnectaichat.com; do
    for path in / /privacy/ "/support?q=1"; do
      http 301 "https://$host$path" "https://$DOMAIN$path"
    done
  done
else
  echo "== reconnectaichat.com pages (before the redirect)"
  for path in / /privacy/ /terms/; do
    http 200 "https://reconnectaichat.com$path"
  done
fi

echo
if [ "$FAILURES" -eq 0 ]; then
  echo "All checks passed."
  exit 0
fi
echo "$FAILURES check(s) failed."
exit 1
