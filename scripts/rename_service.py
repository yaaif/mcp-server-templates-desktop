"""Turn this template into a concrete tool.

Usage: python scripts/rename_service.py invoice-app

Produces:
  project      invoice-app-mcp-service
  program      invoice-app-mcp-stdio
  package      invoice_app_mcp
  package key  invoice-app.mcp
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIPPED = {".git", ".venv", "dist", "build", "__pycache__", ".idea"}


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    name = re.sub(r"[^a-z0-9]+", "-", sys.argv[1].lower()).strip("-").removesuffix("-mcp-service")
    if not re.match(r"[a-z]", name):
        sys.exit("the name must start with a letter")
    old_package = ROOT / "src" / "template_desktop_mcp"
    if not old_package.is_dir():
        sys.exit("src/template_desktop_mcp not found (already renamed?)")

    snake = name.replace("-", "_")
    replacements = {
        "template-desktop-mcp": f"{name}-mcp",
        "template_desktop_mcp": f"{snake}_mcp",
        "template-desktop.mcp": f"{name}.mcp",
        "Template desktop MCP": f"{name.replace('-', ' ').capitalize()} MCP",
    }
    old_package.rename(ROOT / "src" / f"{snake}_mcp")
    for path in ROOT.rglob("*"):
        if not path.is_file() or path == Path(__file__).resolve() or SKIPPED & set(path.parts):
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        renamed = text
        for old, new in replacements.items():
            renamed = renamed.replace(old, new)
        if renamed != text:
            path.write_bytes(renamed.encode("utf-8"))
    print(f"Renamed to {name}. Next: uv sync, then replace the sample tools and documents.py.")


if __name__ == "__main__":
    main()
