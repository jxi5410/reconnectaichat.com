#!/usr/bin/env bash
# Read-only checks for loopedup.app after Cloudflare Pages, Email Routing and Resend DNS are set up
# (item 504), plus a zero-regression check on reconnectaichat.com. Makes DNS queries and HTTP GET/HEAD
# requests only; changes nothing. Exits 1 if any check fails.
#
#   bash tools/verify_loopedup.sh
set -uo pipefail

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
  out="$(curl -sS -o /dev/null --max-time 15 -w '%{http_code} %{redirect_url}' "$url" 2>/dev/null)" || out="000 "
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
dns TXT "resend._domainkey.send.$DOMAIN"   "Resend DKIM"                 'p=[A-Za-z0-9+/]'
dns MX  "send.$DOMAIN"                     "Resend return-path"          'feedback-smtp\..*amazonses\.com'
dns TXT "send.$DOMAIN"                     "Resend SPF"                  'v=spf1 .*include:amazonses\.com'

echo "== loopedup.app over HTTPS"
for path in / /privacy/ /terms/ /support/ /assets/og.png; do
  http 200 "https://$DOMAIN$path"
done
http 301 "https://www.$DOMAIN/" "https://$DOMAIN/"

echo "== reconnectaichat.com regression (must be unchanged)"
for url in https://reconnectaichat.com/ https://reconnectaichat.com/privacy/ https://reconnectaichat.com/terms/ \
           https://api.reconnectaichat.com/healthz; do
  http 200 "$url"
done

echo
if [ "$FAILURES" -eq 0 ]; then
  echo "All checks passed."
  exit 0
fi
echo "$FAILURES check(s) failed."
exit 1
