#!/usr/bin/env python3
"""Send one outbound test email through Resend from Looped Up <hello@loopedup.app> (item 504).

Used once the owner has added a scoped Resend Sending key, to confirm DKIM, SPF and DMARC pass on a
real message (open it in Gmail, Show original). Nothing is sent unless both --to and --confirm-send
are given. The key is read from ~/.config/reconnect/resend.env (mode 600, line RESEND_API_KEY=...)
and is never printed. Standard library only.

    python3 tools/send_test_resend.py --to someone@example.com               # preflight only
    python3 tools/send_test_resend.py --to someone@example.com --confirm-send
"""

import argparse
import json
import os
import stat
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ENV_FILE = Path(os.environ.get("RESEND_ENV_FILE", Path.home() / ".config/reconnect/resend.env"))
SENDER = "Looped Up <hello@loopedup.app>"
API = "https://api.resend.com/emails"


def load_key(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"error: {path} not found (see docs/cloudflare-loopedup-setup.md)")
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode != 0o600:
        raise SystemExit(f"error: {path} must have mode 600 (found {mode:o}); run chmod 600")
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[len("export "):]
        name, sep, value = line.partition("=")
        if sep and name.strip() == "RESEND_API_KEY":
            value = value.strip().strip("'\"")
            if value:
                return value
    raise SystemExit(f"error: RESEND_API_KEY is not set in {path}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--to", required=True, help="Recipient address for the test message.")
    parser.add_argument("--confirm-send", action="store_true", help="Actually send; without it, preflight only.")
    args = parser.parse_args(argv)
    if "@" not in args.to or any(c in args.to for c in "\r\n,;<>"):
        raise SystemExit("error: --to must be a single plain email address")

    key = load_key(ENV_FILE)
    print(f"key file {ENV_FILE}: present, mode 600 (value not shown)")
    if not args.confirm_send:
        print(f"preflight ok: would send from {SENDER} to {args.to}; add --confirm-send to send")
        return 0

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    payload = {
        "from": SENDER,
        "to": [args.to],
        "subject": f"Looped Up outbound test {stamp}",
        "text": ("This is a one-off deliverability test from hello@loopedup.app via Resend.\n"
                 "In Gmail, open Show original and confirm SPF, DKIM and DMARC all PASS.\n"),
    }
    request = urllib.request.Request(
        API, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                 "User-Agent": "loopedup-send-test/1"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:500].replace(key, "[redacted]")
        print(f"error: Resend returned HTTP {error.code}: {detail}", file=sys.stderr)
        return 1
    except urllib.error.URLError as error:
        print(f"error: could not reach Resend: {error.reason}", file=sys.stderr)
        return 1
    print(f"sent: id {body.get('id', '?')} from {SENDER} to {args.to}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
