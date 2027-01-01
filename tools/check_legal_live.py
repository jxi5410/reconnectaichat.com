#!/usr/bin/env python3
"""Check site/privacy/ and site/terms/ against the live API pages; exit 1 if either differs.

The same as `python3 tools/sync_legal.py --check`, which holds the fetch and the normalising.
Read-only; never writes the site. Standard library only.

    python3 tools/check_legal_live.py
"""

import sys

from sync_legal import main

if __name__ == "__main__":
    sys.exit(main(["--check"]))
