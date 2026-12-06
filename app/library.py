"""Voice library and generated audio, stored as plain folders and JSON files."""
import json
import re
import shutil
import subprocess
import threading
import time
import uuid

from . import config

LOCK = threading.RLock()
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def new_id(prefix: str) -> str:
    return f"{prefix}-{time.strftime('%y%m%d%H%M%S')}-{uuid.uuid4().hex[:5]}"


def check_id(value: str) -> str:
    if not _ID.match(value or ""):
        raise ValueError("invalid id")
    return value


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path, data) -> None:
    with LOCK:
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)


def ffmpeg(*args) -> None:
    subprocess.run(
        [str(config.FFMPEG), "-y", "-loglevel", "error", *map(str, args)],
        check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def listening_copy(source, target) -> None:
    """MP3 at a consistent loudness with headroom. The WAV master is left untouched."""
    ffmpeg("-i", source, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-b:a", "192k", target)


def change_speed(wav, factor: float) -> None:
    """Faster or slower without changing pitch."""
    temp = wav.with_name(wav.stem + "_tempo.wav")
    ffmpeg("-i", wav, "-af", f"atempo={factor}", "-ar", "48000", "-c:a", "pcm_s24le", temp)
    temp.replace(wav)


# ---- voices -------------------------------------------------------------

def list_voices() -> list:
    voices = [read_json(p, None) for p in config.VOICES.glob("*/meta.json")]
    return sorted((v for v in voices if v), key=lambda v: (not v.get("favorite"), v.get("order", 999), v["name"]))


def get_voice(voice_id: str):
    return read_json(config.VOICES / check_id(voice_id) / "meta.json", None)


def add_voice(source_audio, meta: dict, voice_id: str | None = None) -> dict:
    voice_id = check_id(voice_id or new_id("voice"))
    folder = config.VOICES / voice_id
    folder.mkdir(parents=True, exist_ok=False)
    try:
        ffmpeg("-i", source_audio, "-ac", "1", "-ar", "48000", "-c:a", "pcm_s24le", "-t", "30", folder / "ref.wav")
        listening_copy(folder / "ref.wav", folder / "preview.mp3")
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    record = {"id": voice_id, "created": now(), "favorite": False, "samples": [], **meta}
    write_json(folder / "meta.json", record)
    return record


def update_voice(voice_id: str, changes: dict) -> dict:
    with LOCK:
        voice = get_voice(voice_id)
        if not voice:
            raise KeyError(voice_id)
        voice.update(changes)
        write_json(config.VOICES / voice_id / "meta.json", voice)
        return voice


def trash_voice(voice_id: str) -> None:
    folder = config.VOICES / check_id(voice_id)
    if folder.is_dir():
        shutil.move(str(folder), str(config.TRASH / f"{voice_id}-{int(time.time())}"))


# ---- generated audio ----------------------------------------------------

def list_outputs(limit: int = 200) -> list:
    records = [read_json(p, None) for p in config.OUTPUTS.glob("*.json")]
    records = [r for r in records if r]
    return sorted(records, key=lambda r: (r["created"], r["id"]), reverse=True)[:limit]


def get_output(output_id: str):
    return read_json(config.OUTPUTS / f"{check_id(output_id)}.json", None)


def save_output(record: dict) -> None:
    write_json(config.OUTPUTS / f"{record['id']}.json", record)


def trash_output(output_id: str) -> None:
    check_id(output_id)
    for suffix in (".json", ".wav", ".mp3"):
        path = config.OUTPUTS / f"{output_id}{suffix}"
        if path.exists():
            shutil.move(str(path), str(config.TRASH / path.name))
