"""Local web app. Listens on 127.0.0.1 only."""
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, config, export, library, monitor
from .engine import Engine, free_gpu_gb

config.ensure_dirs()
engine = Engine()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
chat_lock = threading.Lock()
HOSTS = {f"127.0.0.1:{config.PORT}", f"localhost:{config.PORT}"}


@app.middleware("http")
async def local_only(request: Request, call_next):
    # Blocks other websites from driving the studio through the user's browser.
    if request.headers.get("host") not in HOSTS:
        return JSONResponse({"detail": "forbidden host"}, 403)
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("origin")
        if request.headers.get("x-studio") != "1" or (origin and origin.split("//")[-1] not in HOSTS):
            return JSONResponse({"detail": "forbidden"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(ValueError)
@app.exception_handler(RuntimeError)
async def readable_errors(request, error):
    return JSONResponse({"detail": str(error)}, 400)


class ChatIn(BaseModel):
    backend: str = "qwen"
    message: str
    voice_id: str = ""
    lang: str = "zh"  # language of the assistant's replies: "zh" or "en"


class JobIn(BaseModel):
    voice_id: str
    text: str
    emotion: str = "natural"
    instruction: str = ""
    takes: int = 1
    project: str = ""
    steps: int = 24
    source: str = "manual"
    message_id: str = ""
    index: int = -1
    speed: float = 1.0


class VoiceIn(BaseModel):
    name: str | None = None
    favorite: bool | None = None


class SettingsIn(BaseModel):
    allow_api_keys: bool = False


class OutputIn(BaseModel):
    status: str


class FromOutputIn(BaseModel):
    output_id: str
    name: str


def history() -> list:
    return library.read_json(config.CHAT_FILE, [])


@app.get("/")
def index():
    return FileResponse(config.APP / "static" / "index.html")


@app.get("/api/status")
def status():
    return {"app": "voice-studio", "gpu_free_gb": free_gpu_gb(), **engine.state()}


@app.get("/api/options")
def options():
    return {"backends": ai.backends(), "emotions": [[k, v[0]] for k, v in config.EMOTIONS.items()]}


@app.get("/api/settings")
def get_settings():
    return {"allow_api_keys": ai.allow_api_keys()}


@app.post("/api/settings")
def set_settings(body: SettingsIn):
    with chat_lock:
        library.write_json(config.SETTINGS_FILE, {"allow_api_keys": body.allow_api_keys})
    return get_settings()


@app.get("/api/voices")
def voices():
    return library.list_voices()


@app.post("/api/voices/{voice_id}")
def edit_voice(voice_id: str, body: VoiceIn):
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    if "name" in changes:
        changes["name"] = changes["name"].strip()[:40]
        if not changes["name"]:
            raise ValueError("名称不能为空")
    try:
        return library.update_voice(voice_id, changes)
    except KeyError:
        raise HTTPException(404, "没有这个声音")


@app.delete("/api/voices/{voice_id}")
def remove_voice(voice_id: str):
    library.trash_voice(voice_id)
    return {"ok": True}


@app.post("/api/import-voice")
def import_voice(file: UploadFile = File(...), name: str = Form(...), gender: str = Form("未填"),
                 transcript: str = Form(""), consent: bool = Form(False)):
    if not consent:
        raise ValueError("请先确认这是你本人或已获授权的声音")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in (".wav", ".mp3", ".m4a", ".flac", ".ogg"):
        raise ValueError("只支持 wav、mp3、m4a、flac、ogg")
    if not name.strip():
        raise ValueError("请填写声音名称")
    with tempfile.TemporaryDirectory(dir=config.DATA) as temp:
        source = Path(temp) / f"upload{suffix}"
        with open(source, "wb") as handle:
            shutil.copyfileobj(file.file, handle)
        if source.stat().st_size > 50 * 2**20:
            raise ValueError("文件超过 50MB")
        try:
            return library.add_voice(source, {
                "name": name.strip()[:40], "gender": gender[:6], "style": "导入录音", "delivery": "",
                "description": "导入的真人录音", "ref_text": transcript.strip()[:500], "ref_lang": "",
                "source": "用户导入（已确认有权使用）", "order": 500,
            })
        except Exception as error:
            raise ValueError(f"无法读取这个音频：{type(error).__name__}")


@app.post("/api/voices-from-output")
def voice_from_output(body: FromOutputIn):
    output = library.get_output(body.output_id)
    if not output or not body.name.strip():
        raise ValueError("缺少音频或名称")
    base = library.get_voice(output["voice_id"]) or {}
    return library.add_voice(config.OUTPUTS / f"{output['id']}.wav", {
        "name": body.name.strip()[:40], "gender": base.get("gender", "未填"), "style": "固定角色",
        "delivery": base.get("delivery", ""), "description": f"取自 {output['voice_name']} 的一条满意配音",
        "ref_text": output["text"][:500], "ref_lang": "", "source": f"作品 {output['id']}", "order": 400,
    })


@app.get("/media/voice/{voice_id}/{name}")
def voice_media(voice_id: str, name: str):
    if name not in ("preview.mp3", "ref.wav", "sample_en.mp3", "sample_ms.mp3"):
        raise HTTPException(404)
    path = config.VOICES / library.check_id(voice_id) / name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path)


@app.get("/media/output/{output_id}.{kind}")
def output_media(output_id: str, kind: str):
    if kind not in ("mp3", "wav"):
        raise HTTPException(404)
    path = config.OUTPUTS / f"{library.check_id(output_id)}.{kind}"
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path)


@app.get("/api/jobs")
def jobs():
    return list(engine.jobs.values())[-60:]


@app.post("/api/generate")
def generate(body: JobIn):
    job = engine.submit(body.voice_id, body.text, body.emotion, body.instruction, body.takes,
                        body.project, body.steps, body.source, body.speed)
    if body.message_id:
        with chat_lock:
            items = history()
            for message in items:
                if message["id"] == body.message_id and 0 <= body.index < len(message.get("jobs", [])):
                    message["jobs"][body.index].update(
                        job_id=job["id"], voice_id=body.voice_id, text=body.text, emotion=body.emotion)
            library.write_json(config.CHAT_FILE, items)
    return job


@app.post("/api/jobs/{job_id}/cancel")
def cancel(job_id: str):
    engine.cancel(job_id)
    return {"ok": True}


@app.get("/api/outputs")
def outputs():
    return library.list_outputs()


@app.post("/api/outputs/{output_id}")
def mark_output(output_id: str, body: OutputIn):
    record = library.get_output(output_id)
    if not record or body.status not in ("待验收", "已通过"):
        raise ValueError("无法更新")
    record["status"] = body.status
    library.save_output(record)
    return record


@app.delete("/api/outputs/{output_id}")
def remove_output(output_id: str):
    library.trash_output(output_id)
    return {"ok": True}


@app.get("/api/chat")
def get_chat():
    return history()


@app.post("/api/chat")
def chat(body: ChatIn):
    text = body.message.strip()
    if not text:
        raise ValueError("消息是空的")
    user = {"id": library.new_id("msg"), "role": "user", "content": text[:6000], "created": library.now()}
    with chat_lock:
        items = history() + [user]
        library.write_json(config.CHAT_FILE, items)
    recent = []
    for message in items[-12:]:
        content = message["content"]
        if message.get("jobs"):
            content += "\n(proposed dubbing: " + "; ".join(f"{j['voice_id']}: {j['text'][:60]}" for j in message["jobs"]) + ")"
        if not message.get("error"):
            recent.append({"role": message["role"], "content": content})
    started = time.time()
    answer = {"id": library.new_id("msg"), "role": "assistant", "backend": body.backend, "jobs": []}
    try:
        answer["content"], answer["jobs"] = ai.ask(body.backend, recent, body.voice_id, engine,
                                                   "en" if body.lang == "en" else "zh")
    except Exception as error:  # shown in the chat so the user can switch AI or generate by hand
        answer["content"], answer["error"] = f"出错了：{str(error)[:500]}", True
    answer.update(created=library.now(), seconds=round(time.time() - started, 1))
    with chat_lock:
        library.write_json(config.CHAT_FILE, history() + [answer])
    return answer


@app.post("/api/chat/new")
def new_chat():
    with chat_lock:
        if config.CHAT_FILE.exists():
            config.CHAT_FILE.replace(config.DATA / f"chat-{time.strftime('%y%m%d-%H%M%S')}.json")
    return {"ok": True}


@app.post("/api/open-outputs")
def open_outputs():
    os.startfile(config.OUTPUTS)
    return {"ok": True}


@app.post("/api/quit")
def quit_app():
    engine.shutdown()
    threading.Timer(0.5, os._exit, args=(0,)).start()
    return {"ok": True}


@app.get("/api/monitor")
def system_usage():
    return monitor.sample()


@app.get("/api/monitor/processes")
def busiest_programs():
    return monitor.top_processes()


@app.post("/api/overlay")
def desktop_overlay(request: Request):
    env = config.runtime_env()
    env["ACXON_LANG"] = "en" if request.headers.get("x-lang") == "en" else "zh"
    subprocess.Popen([str(config.PYTHON.with_name("pythonw.exe")), str(config.APP / "overlay.pyw")],
                     cwd=str(config.ROOT), env=env, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"ok": True}


@app.post("/api/export")
def export_lines(ids: str = Form(...), gap: float = Form(0.5), title: str = Form(""),
                 music_db: float = Form(-18.0), music: UploadFile | None = File(None)):
    chosen = [library.check_id(i) for i in ids.split(",") if i]
    if len(chosen) > 200:
        raise ValueError("一次最多合并 200 条")
    with tempfile.TemporaryDirectory(dir=config.DATA) as temp:
        track = None
        if music and music.filename:
            suffix = Path(music.filename).suffix.lower()
            if suffix not in (".wav", ".mp3", ".m4a", ".flac", ".ogg"):
                raise ValueError("背景音乐只支持 wav、mp3、m4a、flac、ogg")
            track = Path(temp) / f"music{suffix}"
            with open(track, "wb") as handle:
                shutil.copyfileobj(music.file, handle)
            if track.stat().st_size > 100 * 2**20:
                raise ValueError("背景音乐超过 100MB")
        try:
            return export.export(chosen, gap, title, track, music_db)
        except subprocess.CalledProcessError:
            raise ValueError("无法处理这个背景音乐文件")


@app.get("/media/export/{name}")
def export_media(name: str):
    path = config.EXPORTS / Path(name).name
    if Path(name).name != name or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, filename=name if path.suffix != ".mp3" else None)


@app.post("/api/open-exports")
def open_exports():
    config.EXPORTS.mkdir(parents=True, exist_ok=True)
    os.startfile(config.EXPORTS)
    return {"ok": True}


app.mount("/static", StaticFiles(directory=config.APP / "static"), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning")
