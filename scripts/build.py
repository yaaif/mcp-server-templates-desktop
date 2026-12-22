"""Build the standalone program and its YAA\\F package archive for this operating system.

Usage: uv run scripts/build.py

PyInstaller cannot build for another system: run this on Windows for Windows, and so on.
"""

from __future__ import annotations

import json
import platform
import subprocess
import sys
import zipfile
from pathlib import Path

NAME = "template-desktop-mcp-stdio"
PACKAGE = "template_desktop_mcp"
ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def main() -> None:
    manifest = json.loads((ROOT / "yaaif-tool-package.json").read_text(encoding="utf-8"))
    subprocess.run(
        [
            *(sys.executable, "-m", "PyInstaller", "--onefile", "--console", "--clean", "--noconfirm"),
            *("--name", NAME, "--copy-metadata", "mcp", "--log-level", "WARN"),
            *("--distpath", str(DIST), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build")),
            str(ROOT / "src" / PACKAGE / "__main__.py"),
        ],
        check=True,
    )

    program = DIST / (f"{NAME}.exe" if sys.platform == "win32" else NAME)
    version = subprocess.run(
        [program, "--version"], check=True, capture_output=True, text=True
    ).stdout.strip()
    if version != manifest["version"]:
        sys.exit(f"the program is {version}, but yaaif-tool-package.json says {manifest['version']}")

    system = {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")
    archive = (
        DIST / "packages" / f"{manifest['tool_key']}-{version}-{system}-{platform.machine().lower()}.zip"
    )
    archive.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
        package.write(program, program.name)
    print(f"built {program.relative_to(ROOT)}\nbuilt {archive.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
