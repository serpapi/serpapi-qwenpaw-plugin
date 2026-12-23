"""Location of the engine catalog bundled with the plugin.

`build-engines.py` in the repository generates the catalog. The plugin only
reads it, so the generator is not part of the packaged plugin.
"""

from __future__ import annotations

from pathlib import Path

ENGINES_DIR = Path(__file__).resolve().parent / "engines"
