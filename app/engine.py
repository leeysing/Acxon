"""One GPU, one user at a time: a job queue for voice generation and a lock shared with Qwen."""
import json
import queue
import random
import re
import subprocess
import threading
import time
import urllib.request

from . import config, library

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def free_gpu_gb():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15, check=True, creationflags=NO_WINDOW,
        ).stdout.splitlines()[0]
        return round(int(out) / 1024, 2)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def ollama(path: str, body=None, timeout: float = 10):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(config.OLLAMA + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def unload_ollama() -> None:
    """Ask Ollama to give the GPU back before the voice model loads."""
    try:
        for model in ollama("/api/ps").get("models", []):
            ollama("/api/generate", {"model": model["name"], "keep_alive": 0}, timeout=30)
        for _ in range(20):
            if not ollama("/api/ps").get("models"):
                break
            time.sleep(0.5)
    except OSError:
        pass  # Ollama is not running, so it holds no memory


def split_text(text: str, limit: int = 120) -> list:
    sentences = [s for s in re.split(r"(?<=[。！？!?；;\n])|(?<=\.)\s+", text) if s and s.strip()]
    chunks = []
    for sentence in (s.strip() for s in sentences):
        while len(sentence) > limit * 2:
            cut = max(sentence.rfind(mark, 0, limit * 2) for mark in "，, ")
            cut = cut + 1 if cut > 0 else limit * 2
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if chunks and len(chunks[-1]) + len(sentence) <= limit:
            joiner = " " if chunks[-1][-1].isascii() else ""
            chunks[-1] = chunks[-1] + joiner + sentence
        elif sentence:
            chunks.append(sentence)
    return chunks


class Engine:
    def __init__(self):
        self.gpu = threading.Lock()
        self.jobs = {}
        self.pending = queue.Queue()
        self.worker = None
        self.last_used = 0.0
        threading.Thread(target=self._run, daemon=True).start()

    # ---- public ---------------------------------------------------------

    def submit(self, voice_id, text, emotion="natural", instruction="", takes=1,
               project="", steps=24, source="manual", speed=1.0) -> dict:
        voice = library.get_voice(voice_id)
        if not voice:
            raise ValueError("找不到这个声音")
        text = (text or "").strip()
        if not text:
            raise ValueError("台词是空的")
        if len(text) > 3000:
            raise ValueError("台词超过 3000 字，请分段")
        instruction = (instruction or "").replace("(", " ").replace(")", " ").strip()[:200]
        label = "自定义"
        if not instruction:
            label, preset = config.EMOTIONS.get(emotion, config.EMOTIONS["natural"])
            instruction = voice.get("delivery", "") if preset is None else preset
        job = {
            "id": library.new_id("job"), "status": "queued", "voice_id": voice_id,
            "voice_name": voice["name"], "text": text, "emotion": emotion, "emotion_label": label,
            "instruction": instruction, "takes": min(max(int(takes), 1), 4),
            "project": (project or "").strip()[:60], "steps": min(max(int(steps), 8), 40),
            "source": source, "outputs": [], "error": "", "created": library.now(),
            "speed": round(min(max(float(speed), 0.75), 1.35), 2),
        }
        if len(self.jobs) > 300:  # the list only grows during a session; forget the oldest finished jobs
            for old in [j["id"] for j in self.jobs.values() if j["status"] in ("done", "failed", "cancelled")][:100]:
                del self.jobs[old]
        self.jobs[job["id"]] = job
        self.pending.put(job["id"])
        return job

    def cancel(self, job_id) -> None:
        job = self.jobs.get(job_id)
        if job and job["status"] == "queued":
            job["status"] = "cancelled"

    def release(self) -> None:
        """Close the voice process. Call only while holding self.gpu."""
        if self.worker:
            try:
                self.worker.stdin.close()
                self.worker.wait(timeout=20)
            except (OSError, subprocess.SubprocessError):
                self.worker.kill()
            self.worker = None

    def busy(self) -> bool:
        return any(j["status"] in ("queued", "loading", "running") for j in list(self.jobs.values()))

    def state(self) -> dict:
        return {"voice_model_loaded": bool(self.worker and self.worker.poll() is None), "busy": self.busy()}

    def shutdown(self) -> None:
        if self.worker and self.worker.poll() is None:
            self.worker.kill()

    # ---- internals ------------------------------------------------------

    def _read(self, timeout: float) -> dict:
        process = self.worker
        watchdog = threading.Timer(timeout, process.kill)
        watchdog.start()
        try:
            while True:
                line = process.stdout.readline()
                if not line:
                    raise RuntimeError("配音进程意外退出，详情见 data/logs/voice.log")
                if line.startswith("@@"):
                    return json.loads(line[2:])
        finally:
            watchdog.cancel()

    def _start(self) -> None:
        if self.worker and self.worker.poll() is None:
            return
        self.worker = None
        unload_ollama()
        free = free_gpu_gb()
        if free is not None and free < config.MIN_FREE_GB:
            raise RuntimeError(f"显存只剩 {free}GB，需要约 {config.MIN_FREE_GB}GB。请关闭 Blender 等程序后重试。")
        log = open(config.LOGS / "voice.log", "a", encoding="utf-8")
        self.worker = subprocess.Popen(
            [str(config.PYTHON), str(config.APP / "tts_worker.py"), str(config.MODEL)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf-8",
            errors="replace", env=config.runtime_env(), cwd=str(config.ROOT), creationflags=NO_WINDOW,
        )
        log.close()
        hello = self._read(300)
        if not hello.get("ready"):
            self.release()
            raise RuntimeError("配音模型加载失败：" + hello.get("error", "未知错误"))

    def _generate(self, job) -> None:
        voice = library.get_voice(job["voice_id"])
        if not voice:
            raise RuntimeError("声音已被删除")
        job["status"] = "loading"
        self._start()
        job["status"] = "running"
        chunks = split_text(job["text"])
        for take in range(job["takes"]):
            output_id = library.new_id("out")
            seed = random.randint(1, 2**30)
            target = config.OUTPUTS / f"{output_id}.wav"
            started = time.time()
            self.worker.stdin.write(json.dumps({
                "chunks": chunks, "instruction": job["instruction"], "seed": seed, "steps": job["steps"],
                "reference": str(config.VOICES / voice["id"] / "ref.wav"), "out": str(target),
            }) + "\n")
            self.worker.stdin.flush()
            reply = self._read(900)
            if not reply.get("ok"):
                if reply.get("fatal"):
                    self.release()
                raise RuntimeError(reply.get("error", "生成失败"))
            if job["speed"] != 1.0:
                reply["seconds"] = round(reply["seconds"] / job["speed"], 2)
                library.change_speed(target, job["speed"])
            library.listening_copy(target, config.OUTPUTS / f"{output_id}.mp3")
            library.save_output({
                "id": output_id, "job_id": job["id"], "voice_id": voice["id"], "voice_name": voice["name"],
                "text": job["text"], "emotion": job["emotion"], "emotion_label": job["emotion_label"],
                "instruction": job["instruction"],
                "seed": seed, "steps": job["steps"], "model": "VoxCPM2@7936080b", "project": job["project"],
                "source": job["source"], "audio_seconds": reply["seconds"], "take": take + 1,
                "speed": job["speed"],
                "generate_seconds": round(time.time() - started, 1), "status": "待验收",
                "created": library.now(),
            })
            job["outputs"].append(output_id)

    def _run(self) -> None:
        while True:
            try:
                job_id = self.pending.get(timeout=5)
            except queue.Empty:
                idle = time.time() - self.last_used > config.WORKER_IDLE_SECONDS
                if self.worker and idle and self.gpu.acquire(blocking=False):
                    try:
                        self.release()
                    finally:
                        self.gpu.release()
                continue
            job = self.jobs[job_id]
            if job["status"] != "queued":
                continue
            with self.gpu:
                try:
                    self._generate(job)
                    job["status"] = "done"
                except Exception as error:  # any failure belongs to this job, not the queue
                    job["status"], job["error"] = "failed", str(error)[:500]
                    if self.worker and self.worker.poll() is not None:
                        self.worker = None
                self.last_used = time.time()
