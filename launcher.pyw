"""Double-click entry point: start the studio if needed, then open its window."""
import ctypes
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import config  # noqa: E402

URL = f"http://{config.HOST}:{config.PORT}"


def running() -> bool:
    try:
        with urllib.request.urlopen(URL + "/api/status", timeout=3) as response:
            return json.load(response).get("app") == "voice-studio"
    except (OSError, ValueError):
        return False


def start_server() -> None:
    config.ensure_dirs()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    with open(config.LOGS / "server.log", "a", encoding="utf-8") as log:
        subprocess.Popen([str(config.PYTHON), "-m", "app.server"], cwd=str(config.ROOT),
                         env=config.runtime_env(), stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                         creationflags=flags)


def open_window() -> None:
    for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES")):
        edge = Path(base or "") / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        if base and edge.exists():
            subprocess.Popen([str(edge), f"--app={URL}", "--window-size=1400,900"])
            return
    webbrowser.open(URL)


def main() -> None:
    if not running():
        start_server()
        for _ in range(60):
            time.sleep(0.5)
            if running():
                break
        else:
            ctypes.windll.user32.MessageBoxW(
                None, f"{config.APP_NAME} 没有启动成功。\n请查看 {config.LOGS / 'server.log'}", config.APP_NAME, 0x10)
            return
    if "--no-window" not in sys.argv:
        open_window()


if __name__ == "__main__":
    main()
