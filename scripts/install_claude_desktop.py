"""Add this server to Claude Desktop's config (claude_desktop_config.json).

Usage (from the repo folder):
    uv run python scripts/install_claude_desktop.py            # print the entry
    uv run python scripts/install_claude_desktop.py --install  # back up, then merge it in

Only the "apple-photos" entry under "mcpServers" is added or replaced; every other setting and
server is left alone. Restart Claude Desktop afterwards.
"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONFIG = Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
NAME = "apple-photos"


def entry() -> dict:
    return {
        "command": str(REPO / ".venv" / "bin" / "python"),
        "args": ["-m", "apple_photos_mcp.server"],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    args = ap.parse_args()
    new = entry()
    if not Path(new["command"]).exists():
        raise SystemExit("No .venv yet. Run: uv sync --extra mac")
    if not args.install:
        print(json.dumps({NAME: new}, indent=2))
        return
    config: dict = {}
    if CONFIG.exists():
        config = json.loads(CONFIG.read_text() or "{}")
        backup = CONFIG.with_name(f"{CONFIG.stem}.backup-{datetime.now():%Y%m%d-%H%M%S}.json")
        shutil.copy2(CONFIG, backup)
        print(f"Backed up existing config to {backup}")
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    servers = config.setdefault("mcpServers", {})
    action = "Replaced" if NAME in servers else "Added"
    servers[NAME] = new
    CONFIG.write_text(json.dumps(config, indent=2) + "\n")
    print(f"{action} '{NAME}' in {CONFIG}. Restart Claude Desktop to load it.")


if __name__ == "__main__":
    main()
