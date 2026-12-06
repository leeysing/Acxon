"""End-to-end check against the running studio. Usage: smoke_test.py manual|qwen|claude|codex|cleanup"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:" + os.environ.get("ACXON_PORT", "8765")
PROJECT = "自测"


def call(path, body=None, method=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if data else "GET"),
                                     headers={"Content-Type": "application/json", "X-Studio": "1"})
    try:
        with urllib.request.urlopen(request, timeout=480) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{path} -> {error.code} {error.read().decode()[:300]}")


def wait(job_id):
    for _ in range(600):
        job = next(j for j in call("/api/jobs") if j["id"] == job_id)
        if job["status"] in ("done", "failed", "cancelled"):
            outputs = [o for o in call("/api/outputs") if o["job_id"] == job_id]
            print("job", job["status"], job["error"], [(o["audio_seconds"], o["generate_seconds"]) for o in outputs])
            return job
        time.sleep(1)
    raise SystemExit("job timed out")


mode = sys.argv[1]
VOICE = next(iter(call("/api/voices")), {}).get("id", "")  # the first voice in the library
if mode != "cleanup" and not VOICE:
    raise SystemExit("the voice library is empty; run scripts/create_starter_voices.py first")
if mode == "manual":
    started = time.time()
    job = call("/api/generate", {"voice_id": VOICE, "emotion": "happy", "project": PROJECT,
                                 "text": "欢迎来到我的频道。今天我们一起看一看星空。Selamat datang!"})
    wait(job["id"])
    print("total seconds", round(time.time() - started, 1), call("/api/status"))
elif mode in ("qwen", "claude", "codex"):
    answer = call("/api/chat", {"backend": mode, "voice_id": VOICE,
                                "message": "请平静地读这一句：夜深了，早点休息吧。"})
    print(json.dumps({k: answer.get(k) for k in ("content", "jobs", "seconds", "error")}, ensure_ascii=False))
    if mode == "qwen" and answer.get("jobs"):
        job = answer["jobs"][0]
        wait(call("/api/generate", {**job, "project": PROJECT, "message_id": answer["id"], "index": 0})["id"])
        print(call("/api/status"))
elif mode == "cleanup":
    for output in call("/api/outputs"):
        if output["project"] == PROJECT:
            call(f"/api/outputs/{output['id']}", method="DELETE")
    call("/api/chat/new", {})
    print("test outputs moved to trash, chat reset")
