"""Join approved lines into one track, with subtitles and optional background music."""
import time

import numpy as np
import soundfile as sf

from . import config, library

LEAD = 0.8  # seconds of music before the first line
TAIL = 1.5


def _stamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def export(output_ids: list, gap: float = 0.5, title: str = "", music=None, music_db: float = -18.0) -> dict:
    records = [library.get_output(i) for i in output_ids]
    records = [r for r in records if r]
    if not records:
        raise ValueError("请先勾选要合并的配音")
    gap = min(max(gap, 0.0), 5.0)
    lead, tail = (LEAD, TAIL) if music else (0.0, 0.0)
    rate, pieces, subtitles, clock = 48000, [], [], lead
    if lead:
        pieces.append(np.zeros(int(rate * lead), dtype=np.float32))
    for index, record in enumerate(records, 1):
        audio, file_rate = sf.read(config.OUTPUTS / f"{record['id']}.wav", dtype="float32", always_2d=False)
        if file_rate != rate:
            raise ValueError("音频采样率不一致，无法合并")
        length = len(audio) / rate
        subtitles.append(f"{index}\n{_stamp(clock)} --> {_stamp(clock + length)}\n{record['text']}\n")
        pieces.append(audio)
        clock += length
        if index < len(records):
            pieces.append(np.zeros(int(rate * gap), dtype=np.float32))
            clock += gap
    if tail:
        pieces.append(np.zeros(int(rate * tail), dtype=np.float32))
        clock += tail

    safe = "".join(c for c in title if c.isalnum() or c in " _-").strip()[:40] or "export"
    stem = f"{safe}-{time.strftime('%y%m%d-%H%M%S')}"
    config.EXPORTS.mkdir(parents=True, exist_ok=True)
    voice_wav = config.EXPORTS / f"{stem}_voice.wav"
    sf.write(voice_wav, np.concatenate(pieces), rate, subtype="PCM_24")
    srt = config.EXPORTS / f"{stem}.srt"
    srt.write_text("\n".join(subtitles), encoding="utf-8-sig")  # BOM so editors read Chinese correctly

    files = [voice_wav.name]
    source = voice_wav
    if music:
        level = min(max(music_db, -40.0), 0.0)
        source = config.EXPORTS / f"{stem}_mix.wav"
        # The music drops automatically while someone is speaking.
        graph = (f"[1:a]aresample=48000,volume={level}dB,afade=t=in:d=0.8,"
                 f"afade=t=out:st={max(clock - 1.4, 0):.2f}:d=1.4[m];"
                 "[0:a]aformat=channel_layouts=stereo,asplit[v][key];"
                 "[m][key]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=450[ducked];"
                 "[v][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89[out]")
        library.ffmpeg("-i", voice_wav, "-stream_loop", "-1", "-i", music, "-filter_complex", graph,
                       "-map", "[out]", "-t", f"{clock:.3f}", "-c:a", "pcm_s24le", source)
        files.append(source.name)
    listen = config.EXPORTS / f"{stem}.mp3"
    library.listening_copy(source, listen)
    files = [listen.name, *files, srt.name]
    return {"files": files, "seconds": round(clock, 1), "lines": len(records)}
