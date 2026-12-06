"""Chat backends. Every AI answers with the same shape: a reply plus proposed voice jobs.

The AIs never run anything themselves; the app validates the proposals and queues them.
"""
import glob
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from . import config, library
from .engine import NO_WINDOW, ollama

SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {"type": "string"},
        "jobs": {"type": "array", "items": {
            "type": "object",
            "properties": {"voice_id": {"type": "string"}, "emotion": {"type": "string"},
                           "instruction": {"type": "string"}, "text": {"type": "string"}},
            "required": ["voice_id", "emotion", "text"],
        }},
    },
    "required": ["reply", "jobs"],
}
_CACHE = {}


EMOTION_EN = {"natural": "natural", "narration": "narration", "calm": "calm", "happy": "happy",
              "angry": "angry", "choked": "choked up", "whisper": "whisper"}


def system_prompt_en(selected_voice: str) -> str:
    voices = "\n".join(f"- {v['id']}: {v['name']} ({v['gender']}, {v.get('description', '')})"
                       for v in library.list_voices())
    emotions = ", ".join(f"{key}={EMOTION_EN.get(key, key)}" for key in config.EMOTIONS)
    return f"""You are the voice director in the user's local dubbing studio. Reply in English, briefly and directly.

Available voices (use voice_id exactly as written):
{voices}

The voice currently selected in the interface: {selected_voice or 'none'}. Use it when the user names no voice.
The emotion field must be one of these keys: {emotions}

Output exactly one JSON object: {{"reply": "what the user sees", "jobs": [{{"voice_id": "...", "emotion": "...", "instruction": "", "text": "..."}}]}}
Rules:
1. Fill jobs only when the user asks you to read aloud, dub or generate speech. For ordinary chat, jobs is an empty array.
2. text is only the line that will be spoken: no quotation marks, character names or stage directions.
3. For dialogue between several characters, make one job per line. At most 8 jobs.
4. Only when none of the listed emotions fits, describe the delivery briefly in English in instruction; otherwise leave it empty.
5. The language of the spoken lines follows the user's request (Mandarin, English or Malay). If the user gives the exact text, use it word for word.
6. You cannot delete files, install software or run commands. Do not claim the audio is already generated: the app generates it."""


def system_prompt(selected_voice: str, lang: str = "zh") -> str:
    if lang == "en":
        return system_prompt_en(selected_voice)
    voices = "\n".join(f"- {v['id']}：{v['name']}（{v['gender']}，{v.get('description', '')}）"
                       for v in library.list_voices())
    emotions = "、".join(f"{key}={label}" for key, (label, _) in config.EMOTIONS.items())
    return f"""你是用户本地配音工作室里的配音导演。用简体中文回复，简短直接。

可用声音（voice_id 必须原样使用）：
{voices}

用户界面当前选中的声音：{selected_voice or '无'}。用户没有指定声音时用它。
情绪 emotion 只能是：{emotions}

只输出一个 JSON 对象：{{"reply": "给用户看的话", "jobs": [{{"voice_id": "...", "emotion": "...", "instruction": "", "text": "..."}}]}}
规则：
1. 只有当用户要求朗读、配音、生成声音时才填 jobs，普通聊天时 jobs 为空数组。
2. text 只写真正要念出来的台词，不要加引号、角色名或舞台说明。
3. 多角色对话时每一句单独一个 job。一次最多 8 个。
4. 现有情绪不够时，才在 instruction 里用简短英文描述语气，否则留空。
5. 台词语言按用户要求（华语、英语、马来语）。用户给了原文就一字不改地使用。
6. 你不能删除文件、安装软件或运行命令；不要声称已经生成好了，生成由软件执行。"""


def _remembered(name: str, search):
    """Find a program once and keep the answer. A miss is never remembered, so installing it later is noticed
    without restarting Acxon."""
    path = _CACHE.get(name)
    if path and Path(path).exists():
        return path
    path = search()
    if path:
        _CACHE[name] = path
    else:
        _CACHE.pop(name, None)
    return path


def claude_path():
    def search():
        pattern = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Claude-Data", "*", "claude-code", "*", "*", "claude.exe")
        local = Path.home() / ".local" / "bin" / "claude.exe"
        found = sorted(glob.glob(pattern), key=os.path.getmtime)
        return str(local) if local.exists() else (found[-1] if found else shutil.which("claude"))
    return _remembered("claude", search)


def codex_path():
    def search():
        on_path = shutil.which("codex")  # the command-line install (npm)
        if on_path:
            return on_path
        try:  # the Codex desktop app
            location = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "(Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1).InstallLocation"],
                capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW,
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return None
        exe = Path(location) / "app" / "resources" / "codex.exe" if location else None
        return str(exe) if exe and exe.exists() else None
    return _remembered("codex", search)


def ollama_path():
    return _remembered("ollama", lambda: shutil.which("ollama") or next(
        (str(p) for p in [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"] if p.exists()), None))


def ensure_ollama() -> None:
    try:
        ollama("/api/version", timeout=3)
        return
    except OSError:
        pass
    exe = Path(ollama_path() or "")
    if not ollama_path():
        raise RuntimeError("没有找到 Ollama。请先安装它（设置里有安装命令），或换一个 AI")
    if exe.exists():
        subprocess.Popen([str(exe), "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=NO_WINDOW)
        for _ in range(30):
            time.sleep(1)
            try:
                ollama("/api/version", timeout=2)
                return
            except OSError:
                continue
    raise RuntimeError("Ollama 没有启动成功")


def backends() -> list:
    """`site` is only a page to open in the browser so the user can read about or install the program."""
    return [
        {"id": "qwen", "name": "Qwen 3.5（本地，断网可用）", "available": bool(ollama_path()),
         "note": "", "site": "https://ollama.com/download"},
        {"id": "claude", "name": "Claude（需联网，按你自己的账号计费）", "available": bool(claude_path()),
         "note": "对话内容会发送到云端，计费方式取决于你在 Claude Code 里的登录", "site": "https://claude.com/product/claude-code"},
        {"id": "codex", "name": "Codex（需联网，按你自己的账号计费）", "available": bool(codex_path()),
         "note": "对话内容会发送到云端，计费方式取决于你在 Codex 里的登录", "site": "https://developers.openai.com/codex"},
        {"id": "dsh", "name": "DSH（本地 Qwen 驱动，不产生费用）", "available": bool(dsh_paths()),
         "note": "只连本机 Ollama，读不到 DeepSeek 账号；回复比直接用 Qwen 慢",
         "site": "https://github.com/deepseek-ai/deepseek-harness"},
    ]


def _cli_env() -> dict:
    """Only what the official CLIs need. API keys in the environment are left out unless the user turned on
    "allow API keys" in Settings, so a forgotten key cannot silently switch a signed-in CLI to metered billing."""
    keep = ["SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "USERPROFILE", "HOMEDRIVE",
            "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
            "TEMP", "TMP", "USERNAME", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
            "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY"]
    if allow_api_keys():
        keep += ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "OPENAI_API_KEY", "OPENAI_BASE_URL"]
    return {k: v for k, v in os.environ.items() if k.upper() in keep}


def allow_api_keys() -> bool:
    return bool(library.read_json(config.SETTINGS_FILE, {}).get("allow_api_keys"))


def _run_cli(args, prompt: str):
    try:
        return subprocess.run(args, input=prompt, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=240, cwd=str(config.SANDBOX), env=_cli_env(),
                              creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise RuntimeError("这个 AI 超过 4 分钟没有回应")


def _transcript(history: list) -> str:
    lines = [("User" if m["role"] == "user" else "Assistant") + ": " + m["content"] for m in history]
    return "The conversation so far follows. Reply to the last user message and output only the JSON.\n\n" + "\n".join(lines)


def _ask_qwen(system: str, history: list, gpu_engine) -> str:
    ensure_ollama()
    messages = [{"role": "system", "content": system}]
    messages += [{"role": m["role"], "content": m["content"]} for m in history]
    with gpu_engine.gpu:
        gpu_engine.release()
        answer = ollama("/api/chat", {
            "model": config.QWEN_MODEL, "messages": messages, "stream": False, "think": False,
            "format": SCHEMA, "keep_alive": "2m", "options": {"num_ctx": 8192, "temperature": 0.5},
        }, timeout=420)
    return answer["message"]["content"]


def _ask_claude(system: str, history: list) -> str:
    result = _run_cli([claude_path(), "-p", "--output-format", "json", "--tools", "", "--strict-mcp-config",
                       "--no-session-persistence", "--setting-sources", "", "--system-prompt", system],
                      _transcript(history))
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise RuntimeError("Claude 调用失败：" + (result.stderr or result.stdout)[-400:])
    if data.get("is_error"):
        raise RuntimeError("Claude 返回错误：" + str(data.get("result", ""))[:400])
    return data.get("result", "")


def _ask_codex(system: str, history: list) -> str:
    with tempfile.TemporaryDirectory(dir=config.SANDBOX) as temp:
        out = Path(temp) / "last.txt"
        result = _run_cli([codex_path(), "exec", "-s", "read-only", "--skip-git-repo-check", "--ephemeral",
                           "--ignore-user-config", "-o", str(out), "-"],
                          system + "\n\nDo not read any file or run any command.\n\n" + _transcript(history))
        if not out.exists():
            raise RuntimeError("Codex 调用失败：" + (result.stderr or result.stdout)[-400:])
        return out.read_text(encoding="utf-8", errors="replace")


def dsh_paths():
    entry = Path(os.environ.get("APPDATA", "")) / "npm" / "node_modules" / "@deepseek-ai" / "dsh" / "lib" / "bin.js"
    node = shutil.which("node")
    return (node, str(entry)) if node and entry.exists() else None


def dsh_env() -> dict:
    """Environment in which DSH cannot reach a paid account.

    Its home is an empty folder (no saved sign-in), no API keys are passed on, and
    anything that is not this computer is sent to a dead proxy.
    """
    env = {k: v for k, v in _cli_env().items() if not k.upper().endswith(("_API_KEY", "_AUTH_TOKEN", "_BASE_URL"))}
    home = str(config.DSH_HOME)
    env.update(DSH_HOME=home, USERPROFILE=home, HOME=home, HTTP_PROXY=config.DEAD_PROXY,
               HTTPS_PROXY=config.DEAD_PROXY, NO_PROXY="127.0.0.1,localhost")
    return env


def ensure_dsh_model() -> None:
    """A copy of the local Qwen entry with a context long enough for DSH. Shares the same weights."""
    names = {m["name"] for m in ollama("/api/tags").get("models", [])}
    if config.DSH_MODEL not in names:
        ollama("/api/create", {"model": config.DSH_MODEL, "from": config.QWEN_MODEL,
                               "parameters": {"num_ctx": 32768}, "stream": False}, timeout=120)


def _ask_dsh(system: str, history: list, gpu_engine) -> str:
    paths = dsh_paths()
    if not paths:
        raise RuntimeError("找不到 DSH 或 Node.js")
    node, entry = paths
    config.DSH_HOME.mkdir(parents=True, exist_ok=True)
    ensure_ollama()
    with gpu_engine.gpu:
        gpu_engine.release()
        ensure_dsh_model()
        result = subprocess.run(
            [node, entry, "--profile", "headless", "--patch", str(config.APP / "dsh_local.yml"), "--json",
             "--permission-mode", "read-only", "--approval-policy", "never", "-"],
            input=system + "\n\nDo not call any tool; answer directly.\n\n" + _transcript(history),
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
            cwd=str(config.SANDBOX), env=dsh_env(), creationflags=NO_WINDOW,
        )
    for line in reversed(result.stdout.splitlines()):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "final":
            reason = event.get("reason") or {}
            if reason.get("kind") == "error":
                raise RuntimeError("DSH 出错：" + str(reason.get("error", {}).get("message", ""))[:400])
            return event.get("text", "")
    raise RuntimeError("DSH 没有返回结果：" + result.stderr[-400:])


def _parse(raw: str, selected_voice: str):
    start, end = raw.find("{"), raw.rfind("}")
    try:
        data = json.loads(raw[start:end + 1])
    except (json.JSONDecodeError, ValueError):
        return raw.strip() or "（没有回复内容）", []
    voices = {v["id"]: v for v in library.list_voices()}
    by_name = {v["name"].replace(" ", ""): v["id"] for v in voices.values()}
    jobs = []
    for item in (data.get("jobs") or [])[:8]:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text", "")).strip()
        wanted = str(item.get("voice_id", "")).strip()
        voice_id = wanted if wanted in voices else by_name.get(wanted.replace(" ", ""), selected_voice)
        if not text or voice_id not in voices:
            continue
        emotion = item.get("emotion") if item.get("emotion") in config.EMOTIONS else "natural"
        jobs.append({"voice_id": voice_id, "emotion": emotion, "text": text[:3000],
                     "instruction": str(item.get("instruction") or "").strip()[:200]})
    return str(data.get("reply", "")).strip() or "好的。", jobs


def ask(backend: str, history: list, selected_voice: str, gpu_engine, lang: str = "zh"):
    system = system_prompt(selected_voice, lang)
    if backend == "qwen":
        raw = _ask_qwen(system, history, gpu_engine)
    elif backend == "claude" and claude_path():
        raw = _ask_claude(system, history)
    elif backend == "codex" and codex_path():
        raw = _ask_codex(system, history)
    elif backend == "dsh":
        raw = _ask_dsh(system, history, gpu_engine)
    else:
        raise RuntimeError("这个 AI 当前不可用")
    return _parse(raw, selected_voice)
