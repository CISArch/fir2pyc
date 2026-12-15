"""Test environment: make firtool 1.62.0 visible to CLI subprocesses."""

import os
import shutil

os.environ.setdefault("FIRTOOL", os.environ.get("FIRTOOL")
                      or shutil.which("firtool") or "firtool")
