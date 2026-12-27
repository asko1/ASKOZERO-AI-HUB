"""ASKOZERO-only bridge for ML packages stored in the user's selected data root.

The embedded CPython distribution ignores PYTHONPATH by design. This small
sitecustomize hook exposes only the workspace path explicitly supplied by the
ASKOZERO child process; it never reads or changes the global Python installation.
"""
from __future__ import annotations

import os
import sys

raw_paths = os.environ.get("ASKOZERO_TRAINING_SITE_PACKAGES", "")
for raw_path in reversed(raw_paths.split(os.pathsep)):
    candidate = os.path.abspath(os.path.expanduser(raw_path.strip())) if raw_path.strip() else ""
    if candidate and os.path.isdir(candidate) and candidate not in sys.path:
        sys.path.insert(0, candidate)
