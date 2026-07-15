"""Module entry point so the systemd unit can run `python3 -m belegbote`.

The production host has no uv and no installed console script — it runs the
system interpreter against the checked-out package (SPEC §13, deploy/).
"""

import sys

from belegbote.cli import main

if __name__ == "__main__":
    sys.exit(main())
