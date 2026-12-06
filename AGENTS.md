# Acxon (local voice studio): notes for AI assistants

Local app on `http://127.0.0.1:8765`. Start it with `venv\Scripts\python.exe launcher.pyw --no-window`.

## Operating it
Every non-GET request needs the header `X-Studio: 1`. Request bodies are UTF-8 JSON.

- `GET /api/voices` — voice library
- `POST /api/generate` — `{"voice_id","text","emotion","instruction":"","takes":1,"project":"","speed":1.0}`
  emotion: natural, narration, calm, happy, angry, choked, whisper
- `GET /api/jobs`, `GET /api/outputs` — progress and results
- `POST /api/export` (form) — `ids` comma separated, `gap`, `title`, optional `music` file and `music_db`
- `GET /api/monitor`, `GET /api/monitor/processes` — system usage
- `POST /api/quit` — stop the app and free GPU memory

Leave new audio as 待验收: only the owner approves it. Delete voices or audio only when the owner asks.

## Working on the code
- `app/server.py` API, `app/engine.py` GPU queue, `app/tts_worker.py` VoxCPM2 process, `app/ai.py` chat
  backends, `app/export.py` merge/subtitles/music, `app/monitor.py` + `app/overlay.pyw` system monitor,
  `app/static/` UI. No build step, no external web resources (the app must work offline).
- DSH must never reach a paid account: keep `ai.dsh_env()` (empty home, no keys, dead proxy) and
  `app/dsh_local.yml` (local Ollama route, DeepSeek components disabled).
- GPU: on Windows read free memory from `nvidia-smi`, not `torch.cuda.mem_get_info()`.
- `scripts/smoke_test.py manual|qwen|claude|codex|cleanup` tests a running studio. The claude and codex
  modes are billed to the tester's own account.
