"""Build script to package EOR GTD Distribution as a standalone Windows .exe."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build() -> int:
    icon_path = ROOT / "ui" / "assets" / "eor_icon.ico"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "EOR_GTD_Distribution",
    ]
    if icon_path.exists():
        cmd.extend(["--icon", str(icon_path)])
    cmd.extend(
        [
            "--add-data",
            f"{ROOT / 'ui'};ui",
            "--add-data",
            f"{ROOT / 'sample_data'};sample_data",
            "--collect-all",
            "webview",
            "--collect-all",
            "clr_loader",
            "--collect-all",
            "pythonnet",
            str(ROOT / "main.py"),
        ]
    )
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(ROOT))


if __name__ == "__main__":
    raise SystemExit(build())
