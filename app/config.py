"""Paths and shared settings for the local voice studio."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
DATA = ROOT / "data"
VOICES = DATA / "voices"
OUTPUTS = DATA / "outputs"
TRASH = DATA / "trash"
LOGS = DATA / "logs"
SANDBOX = DATA / "ai-sandbox"
CHAT_FILE = DATA / "chat.json"
SETTINGS_FILE = DATA / "settings.json"
MODEL = ROOT / "models" / "VoxCPM2"
PYTHON = ROOT / "venv" / "Scripts" / "python.exe"
FFMPEG = ROOT / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"

HOST = "127.0.0.1"
PORT = int(os.environ.get("ACXON_PORT", "8765"))  # only the port can change; the app never listens beyond this computer
OLLAMA = "http://127.0.0.1:11434"
QWEN_MODEL = "qwen3.5:9b"
DSH_MODEL = "acxon-qwen:32k"
DSH_HOME = DATA / "dsh-home"
DEAD_PROXY = "http://127.0.0.1:9"
APP_NAME = "Acxon"
EXPORTS = DATA / "exports"
ICON = APP / "static" / "acxon.ico"

# Free GPU memory needed before the voice model is loaded (GiB).
MIN_FREE_GB = 6.4
# The voice process is closed after this many idle seconds so other apps get the memory back.
WORKER_IDLE_SECONDS = 180

EMOTIONS = {
    "natural": ("自然", ""),
    "narration": ("旁白", None),  # uses the voice's own delivery hint
    "calm": ("平静", "calm and gentle, natural pace"),
    "happy": ("开心", "excited and joyful, bright energetic voice"),
    "angry": ("愤怒", "very angry, intense, raised voice"),
    "choked": ("哽咽", "deeply sad, voice trembling, holding back tears, slow"),
    "whisper": ("耳语", "whispering very quietly, tense and cautious"),
}


def runtime_env() -> dict:
    """Environment for this app's own processes: caches stay inside the project."""
    env = dict(os.environ)
    cache = ROOT / "cache"
    env.update(
        HF_HOME=str(cache / "huggingface"),
        MODELSCOPE_CACHE=str(cache / "modelscope"),
        TORCH_HOME=str(cache / "torch"),
        NUMBA_CACHE_DIR=str(cache / "numba"),
        MPLCONFIGDIR=str(cache / "matplotlib"),
        PYTHONUTF8="1",
        PATH=str(FFMPEG.parent) + os.pathsep + env.get("PATH", ""),
    )
    return env


def ensure_dirs() -> None:
    for folder in (VOICES, OUTPUTS, TRASH, LOGS, SANDBOX):
        folder.mkdir(parents=True, exist_ok=True)
