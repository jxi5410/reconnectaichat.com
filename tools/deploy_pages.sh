#!/usr/bin/env bash
# Deploy site/ to the Cloudflare Pages project for loopedup.app (item 504).
#
#   bash tools/deploy_pages.sh --dry-run                 # local gates + wrangler availability, no credentials
#   bash tools/deploy_pages.sh                           # gates, then wrangler pages deploy
#   bash tools/deploy_pages.sh --app-repo <path>         # legal check against that worktree's templates
#   bash tools/deploy_pages.sh --app-ref origin/main     # legal check against raw templates at a ref
#   bash tools/deploy_pages.sh --skip-legal              # no legal check
#
# Credentials: ~/.config/reconnect/cloudflare-pages.env (mode 600) with CLOUDFLARE_API_TOKEN and
# CLOUDFLARE_ACCOUNT_ID. Token values are never printed. Project: CF_PAGES_PROJECT (default loopedup).
# Legal check: by default the live https://api.reconnectaichat.com/privacy and /terms (which carry
# runtime flag lines); --app-repo / --app-ref use raw templates (APP_REPO_DIR default Reconnect.AI).
# This script never touches GitHub Pages, reconnectaichat.com DNS or site/CNAME.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${CF_PAGES_ENV_FILE:-$HOME/.config/reconnect/cloudflare-pages.env}"
CF_PAGES_PROJECT="${CF_PAGES_PROJECT:-loopedup}"
APP_REPO_DIR="${APP_REPO_DIR:-/Users/jiexi/Reconnect/Reconnect.AI}"
APP_REF=""
DRY_RUN=0
SKIP_LEGAL=0
APP_WORKTREE=""

usage() { sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --skip-legal) SKIP_LEGAL=1 ;;
    --app-repo) [ $# -ge 2 ] || { echo "error: --app-repo needs a path" >&2; exit 2; }; APP_WORKTREE="$2"; shift ;;
    --app-repo=*) APP_WORKTREE="${1#--app-repo=}" ;;
    --app-ref) [ $# -ge 2 ] || { echo "error: --app-ref needs a git ref" >&2; exit 2; }; APP_REF="$2"; shift ;;
    --app-ref=*) APP_REF="${1#--app-ref=}" ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

step() { printf '==> %s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

file_mode() { if [ "$(uname)" = Darwin ]; then stat -f '%Lp' "$1"; else stat -c '%a' "$1"; fi; }

cd "$ROOT"

# 1. Site gate.
step "python3 tools/check.py"
python3 tools/check.py || die "site gate failed; nothing deployed"
echo "    passed"

# 2. Legal pages match what production serves.
#    Default: the live API pages (they include runtime flag lines such as RADAR_EMAIL_READING).
#    --app-repo <path>: that worktree's raw templates via sync_legal.py.
#    --app-ref <ref>: the raw templates at <ref> of APP_REPO_DIR (e.g. origin/main).
LEGAL_TEMPLATES=(server/app/templates/privacy/en.html server/app/templates/terms/en.html)
if [ "$SKIP_LEGAL" -eq 1 ]; then
  step "legal check skipped (--skip-legal)"
elif [ -n "$APP_WORKTREE" ]; then
  [ -d "$APP_WORKTREE" ] || die "--app-repo path not found: $APP_WORKTREE"
  step "python3 tools/sync_legal.py $APP_WORKTREE --check (worktree templates)"
  python3 tools/sync_legal.py "$APP_WORKTREE" --check || die "legal pages differ from $APP_WORKTREE; nothing deployed"
  echo "    passed"
elif [ -n "$APP_REF" ]; then
  # Read the templates at APP_REF without touching the app checkout's working tree.
  mkdir -p "$ROOT/.local"
  SNAP="$(mktemp -d "$ROOT/.local/legal-snapshot.XXXXXX")"
  trap 'rm -rf "$SNAP"' EXIT
  SHA="$(git -C "$APP_REPO_DIR" rev-parse --short "$APP_REF" 2>/dev/null)" || die "cannot resolve $APP_REF in $APP_REPO_DIR"
  for path in "${LEGAL_TEMPLATES[@]}"; do
    mkdir -p "$SNAP/$(dirname "$path")"
    git -C "$APP_REPO_DIR" show "$APP_REF:$path" > "$SNAP/$path" || die "cannot read $APP_REF:$path"
  done
  step "python3 tools/sync_legal.py <$APP_REPO_DIR @ $APP_REF $SHA> --check (raw templates)"
  python3 tools/sync_legal.py "$SNAP" --check || die "legal pages differ from $APP_REF raw templates; nothing deployed (the live API adds flag-gated lines the raw templates lack; the default live check accounts for them)"
  echo "    passed"
else
  step "python3 tools/check_legal_live.py (live https://api.reconnectaichat.com/privacy and /terms)"
  python3 tools/check_legal_live.py || die "legal pages differ from the live API pages; nothing deployed"
  echo "    passed"
fi

# 3. Wrangler availability (no credentials needed).
step "npx --yes wrangler --version"
WRANGLER_VERSION="$(npx --yes wrangler --version 2>/dev/null | tail -n 1)" || die "wrangler is not available through npx"
echo "    wrangler $WRANGLER_VERSION"

# 4. Credentials. The dry run reports their state but does not require them.
cred_state="missing"
if [ -f "$ENV_FILE" ]; then
  mode="$(file_mode "$ENV_FILE")"
  if [ "$mode" != "600" ]; then
    cred_state="bad-mode-$mode"
  else
    cred_state="present"
  fi
fi

if [ "$DRY_RUN" -eq 1 ]; then
  step "credentials file $ENV_FILE: $cred_state (not loaded in a dry run)"
  step "dry run complete: would run npx --yes wrangler pages deploy site --project-name=$CF_PAGES_PROJECT --branch=main"
  exit 0
fi

case "$cred_state" in
  present) ;;
  missing) die "credentials file not found: $ENV_FILE (see docs/cloudflare-loopedup-setup.md)" ;;
  *) die "credentials file $ENV_FILE must have mode 600 (found ${cred_state#bad-mode-}); run chmod 600" ;;
esac

set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
[ -n "${CLOUDFLARE_API_TOKEN:-}" ] || die "CLOUDFLARE_API_TOKEN is not set in $ENV_FILE"
[ -n "${CLOUDFLARE_ACCOUNT_ID:-}" ] || die "CLOUDFLARE_ACCOUNT_ID is not set in $ENV_FILE"
echo "    credentials loaded (values not shown)"

# 5. Deploy. site/CNAME is harmless on Pages and stays for GitHub Pages parity until Phase 5.
step "npx --yes wrangler pages deploy site --project-name=$CF_PAGES_PROJECT --branch=main"
npx --yes wrangler pages deploy site --project-name="$CF_PAGES_PROJECT" --branch=main

cat <<'EOF'

==> Deployed. Verify live (expect 200, 200, 200, 200, 200, 404):
curl -sS -o /dev/null -w '%{http_code} %{url_effective}\n' https://loopedup.app/
curl -sS -o /dev/null -w '%{http_code} %{url_effective}\n' https://loopedup.app/privacy/
curl -sS -o /dev/null -w '%{http_code} %{url_effective}\n' https://loopedup.app/terms/
curl -sS -o /dev/null -w '%{http_code} %{url_effective}\n' https://loopedup.app/support/
curl -sS -o /dev/null -w '%{http_code} %{url_effective}\n' https://loopedup.app/assets/og.png
curl -sS -o /dev/null -w '%{http_code} %{url_effective}\n' https://loopedup.app/this-page-does-not-exist
Full DNS, email and regression check: bash tools/verify_loopedup.sh
EOF
