"""Read-only preflight for speckit.c4.refresh."""

import sys
from pathlib import Path

base = Path(".specify/extensions/memory")
if not all((base / path).is_file() for path in ("scripts/speckit_memory.py", "commands/sync.md")):
    sys.exit(
        "Install Spec Kit Memory 2.0.4 with: specify extension add /path/to/speckit-memory --dev"
    )
