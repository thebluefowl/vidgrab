"""PyInstaller entry point.

Kept separate from vidgrab/__main__.py: a frozen script is run as a top-level
script rather than as part of the package, so the relative import there
(`from .cli import main`) would fail.
"""

import sys

from vidgrab.cli import main

if __name__ == "__main__":
    sys.exit(main())
