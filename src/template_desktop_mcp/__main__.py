"""Command line entry point. Also the script PyInstaller bundles, so imports are absolute."""

from __future__ import annotations

import argparse
import logging
import sys

from dotenv import load_dotenv

from template_desktop_mcp import __version__
from template_desktop_mcp.config import ConfigError, load_settings
from template_desktop_mcp.logs import configure_logging
from template_desktop_mcp.server import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Desktop MCP server. Speaks MCP over stdin and stdout.")
    parser.add_argument("--version", action="version", version=__version__)
    # Never loaded by itself: the desktop worker decides the working directory, and a
    # .env file that happens to be there must not change what this program may do.
    parser.add_argument("--env-file", help="read settings from this file (local development)")
    arguments = parser.parse_args()
    if arguments.env_file and not load_dotenv(arguments.env_file):
        parser.error(f"{arguments.env_file} is missing or empty")

    try:
        settings = load_settings()
    except ConfigError as exc:
        sys.exit(f"level=ERROR invalid configuration: {exc}")
    configure_logging(settings.log_level)
    logging.getLogger(__name__).info("starting version %s", __version__)
    create_server(settings).run("stdio")


if __name__ == "__main__":
    main()
