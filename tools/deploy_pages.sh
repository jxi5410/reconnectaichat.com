#!/usr/bin/env bash
# Deploy site/ to the Cloudflare Pages project for loopedup.app (item 504).
#
#   bash tools/deploy_pages.sh --dry-run                 # local gates + wrangler availability, no credentials
#   bash tools/deploy_pages.sh                           # gates, then wrangler pages deploy
#   bash tools/deploy_pages.sh --app-repo <path>         # check legal pages against that worktree
#   bash tools/deploy_pages.sh --skip-legal              # standalone run without the app repository
#
# Credentials: ~/.config/reconnect/cloudflare-pages.env (mode 600) with CLOUDFLARE_API_TOKEN and
# CLOUDFLARE_ACCOUNT_ID. Token values are never printed. Project: CF_PAGES_PROJECT (default loopedup).
# Legal check: by default the templates on origin/main of APP_REPO_DIR
# (default /Users/jiexi/Reconnect/Reconnect.AI); with --app-repo, that worktree's files as they are.
# This script never touches GitHub Pages, reconnectaichat.com DNS or site/CNAME.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${CF_PAGES_ENV_FILE:-$HOME/.config/reconnect/cloudflare-pages.env}"
CF_PAGES_PROJECT="${CF_PAGES_PROJECT:-loopedup}"
APP_REPO_DIR="${APP_REPO_DIR:-/Users/jiexi/Reconnect/Reconnect.AI}"
APP_REF="origin/main"
DRY_RUN=0
SKIP_LEGAL=0
APP_WORKTREE=""

usage() { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --skip-legal) SKIP_LEGAL=1 ;;
    --app-repo) [ $# -ge 2 ] || { echo "error: --app-repo needs a path" >&2; exit 2; }; APP_WORKTREE="$2"; shift ;;
    --app-repo=*) APP_WORKTREE="${1#--app-repo=}" ;;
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

# 2. Legal pages match the app repository's server templates.
LEGAL_TEMPLATES=(server/app/templates/privacy/en.html server/app/templates/terms/en.html)
if [ "$SKIP_LEGAL" -eq 1 ]; then
  step "legal sync check skipped (--skip-legal)"
elif [ -n "$APP_WORKTREE" ]; then
  [ -d "$APP_WORKTREE" ] || die "--app-repo path not found: $APP_WORKTREE"
  step "python3 tools/sync_legal.py $APP_WORKTREE --check (worktree files)"
  python3 tools/sync_legal.py "$APP_WORKTREE" --check || die "legal pages differ from $APP_WORKTREE; nothing deployed"
  echo "    passed"
elif [ -d "$APP_REPO_DIR/.git" ] || [ -f "$APP_REPO_DIR/.git" ]; then
  # Read the templates from origin/main without touching the app checkout's working tree.
  SNAP_PARENT="$ROOT/.local"
  mkdir -p "$SNAP_PARENT"
  SNAP="$(mktemp -d "$SNAP_PARENT/legal-snapshot.XXXXXX")"
  trap 'rm -rf "$SNAP"' EXIT
  SHA="$(git -C "$APP_REPO_DIR" rev-parse --short "$APP_REF" 2>/dev/null)" || die "cannot resolve $APP_REF in $APP_REPO_DIR"
  for path in "${LEGAL_TEMPLATES[@]}"; do
    mkdir -p "$SNAP/$(dirname "$path")"
    git -C "$APP_REPO_DIR" show "$APP_REF:$path" > "$SNAP/$path" || die "cannot read $APP_REF:$path"
  done
  step "python3 tools/sync_legal.py <$APP_REPO_DIR @ $APP_REF $SHA> --check"
  python3 tools/sync_legal.py "$SNAP" --check || die "legal pages differ from $APP_REF; nothing deployed (the API adds flag-gated lines, e.g. RADAR_EMAIL_READING, that the raw template lacks; resolve with the owner, or pass --skip-legal knowingly)"
  echo "    passed"
else
  step "legal sync check skipped: app repository not found at $APP_REPO_DIR (set APP_REPO_DIR or pass --app-repo)"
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
curl -sS -o /dev/null -w '%{http_code} %{url_effective}\n' https://loopedup.app/404
Full DNS, email and regression check: bash tools/verify_loopedup.sh
EOF
