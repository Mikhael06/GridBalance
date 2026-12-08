"""GridBalance — Native Desktop Application Entry Point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.api import DesktopAPI, get_default_db_path, get_resource_dir
from app.database import Database


def launch_desktop(db_path: Path, debug: bool = False) -> None:
    """Launch the native Windows desktop window powered by PyWebView (Edge WebView2)."""
    import webview

    ui_index = get_resource_dir() / "ui" / "index.html"
    if not ui_index.exists():
        raise FileNotFoundError(f"UI entrypoint missing: {ui_index}")

    db = Database(db_path)
    api = DesktopAPI(db)

    icon_path = get_resource_dir() / "ui" / "assets" / "gridbalance_icon.ico"
    window = webview.create_window(
        title="GridBalance",
        url=ui_index.as_uri(),
        js_api=api,
        width=1480,
        height=920,
        min_size=(1160, 720),
        background_color="#09090b",
        text_select=True,
    )
    api.attach_window(window)
    start_kwargs = {"debug": debug, "gui": "edgechromium"}
    if icon_path.exists():
        start_kwargs["icon"] = str(icon_path)
    webview.start(**start_kwargs)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="GridBalance — Multi-Series iRacing League Driver Placement App"
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Optional custom SQLite database file path.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable WebView DevTools for debugging.",
    )
    args = parser.parse_args()

    db_path = args.db if args.db else get_default_db_path()
    launch_desktop(db_path=db_path, debug=args.debug)
    return 0


if __name__ == "__main__":
    sys.exit(main())
