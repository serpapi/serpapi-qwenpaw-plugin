#!/usr/bin/env python3
"""Refresh the engine catalog bundled with the plugin from the SerpApi Playground."""

import sys

from serpapi_qwenpaw_plugin.engine_catalog import ENGINES_DIR, generate_engines


def main() -> int:
    count = generate_engines(ENGINES_DIR)
    print(f"Wrote {count} engine files to {ENGINES_DIR}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
