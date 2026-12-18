#!/usr/bin/env python3
"""Executable entrypoint for the Standalone Zip File Processor Service."""

import sys
from pathlib import Path

# Allow importing the package when invoked directly from a checkout without
# installing it. Installed environments can use the `zip-processor` script.
sys.path.insert(0, str(Path(__file__).parent / "src"))

from monitor_fuzzy_dollop.zip_processor import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
