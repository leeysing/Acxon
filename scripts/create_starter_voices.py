"""Create six starter voices on this computer with VoxCPM2 "voice design" (text description -> voice).

Nothing is downloaded and no recording of a real person is used: every voice is synthesised here
from the description below. Each candidate is checked for a plausible pitch so a "male" voice does
not come out as a female one. Safe to run again: voices that already exist are skipped.

Run:  venv\\Scripts\\python.exe scripts\\create_starter_voices.py
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config, library  # noqa: E402
from app.engine import free_gpu_gb  # noqa: E402

os.environ.update(config.runtime_env())
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1")

REFERENCE_TEXT = "在浩瀚的宇宙中，我们所在的星球，不过是一粒微尘。然而正是在这粒微尘之上，诞生了所有的故事。"
SPLIT_HZ = 165  # median pitch above this is accepted as a female voice, below as a male voice

# id, display name, gender, style, delivery hint (used when the voice reads other languages), description, first seed
STARTERS = [
    ("female-soft", "温柔女声", "女", "温柔", "温柔舒缓的旁白语气",
     "三十岁左右的女性，声音柔和温暖，语气亲切细腻，吐字清晰，语速舒缓", 1001),
    ("female-bright", "清亮女声", "女", "清亮", "明亮自然的叙述语气",
     "年轻女性，声音清亮干净，有朝气，自然流畅，吐字清晰", 2001),
    ("female-elegant", "知性旁白女声", "女", "旁白", "沉稳知性的纪录片旁白语气",
     "成熟女性，中低音，沉稳自信，优雅知性的纪录片旁白，吐字清晰", 3001),
    ("male-documentary", "纪录片权威男声", "男", "旁白", "权威沉稳的纪录片旁白语气",
     "中年男性，低沉浑厚的男中音，权威可信的纪录片旁白，语速沉稳，吐字清晰有力", 4001),
    ("male-epic", "史诗预告男声", "男", "预告片", "低沉震撼的电影预告片旁白语气",
     "成年男性，声音非常低沉有力，带胸腔共鸣和少许沙哑，史诗电影预告片旁白，节奏缓慢，有停顿", 5001),
    ("male-elder", "长者叙事男声", "男", "说书", "庄重从容的说书语气",
     "年长男性，嗓音深沉厚实，睿智庄重，像讲述古老传说的说书人，语速缓慢从容", 6001),
]
ATTEMPTS = 8


def median_pitch(audio, rate) -> float:
    import librosa
    import numpy as np

    f0, voiced, _ = librosa.pyin(librosa.resample(audio, orig_sr=rate, target_sr=16000),
                                 fmin=50, fmax=450, sr=16000)
    values = f0[voiced & ~np.isnan(f0)]
    return float(np.median(values)) if len(values) else 0.0


def main() -> int:
    missing = [s for s in STARTERS if not library.get_voice(s[0])]
    if not missing:
        print("starter voices already exist")
        return 0
    if not (config.MODEL / "model.safetensors").exists():
        print("voice model not found; run scripts/download_model.py first", file=sys.stderr)
        return 2
    free = free_gpu_gb()
    if free is not None and free < config.MIN_FREE_GB:
        print(f"only {free:.1f} GB of GPU memory is free, {config.MIN_FREE_GB} GB are needed. "
              "Close programs that use the GPU and run this script again.", file=sys.stderr)
        return 3

    import numpy as np
    import soundfile as sf
    import torch
    from voxcpm import VoxCPM

    config.ensure_dirs()
    model = VoxCPM.from_pretrained(str(config.MODEL), load_denoiser=False, optimize=False)
    rate = model.tts_model.sample_rate
    created = 0
    for order, (voice_id, name, gender, style, delivery, description, seed) in enumerate(STARTERS, start=1):
        if library.get_voice(voice_id):
            continue
        for attempt in range(ATTEMPTS):
            torch.manual_seed(seed + attempt)
            audio = np.asarray(model.generate(text=f"({description}){REFERENCE_TEXT}", cfg_value=2.0,
                                              inference_timesteps=24), dtype=np.float32)
            pitch = median_pitch(audio, rate)
            fits = pitch > SPLIT_HZ if gender == "女" else 0 < pitch < SPLIT_HZ
            print(f"{voice_id} seed {seed + attempt}: median pitch {pitch:.0f} Hz {'ok' if fits else 'rejected'}",
                  flush=True)
            if fits:
                break
        else:
            print(f"{voice_id}: no take with a suitable pitch, skipped", file=sys.stderr)
            continue
        with tempfile.TemporaryDirectory() as temp:
            take = Path(temp) / "take.wav"
            sf.write(take, audio, rate, subtype="PCM_24")
            library.add_voice(take, {
                "name": name, "gender": gender, "style": style, "delivery": delivery,
                "description": description.split("，")[0] + "，" + description.split("，")[1],
                "ref_text": REFERENCE_TEXT, "ref_lang": "华语",
                "source": "VoxCPM2 文字设计（本机生成的起始声音）", "seed": seed + attempt, "order": order,
            }, voice_id)
        created += 1
    print(f"created {created} starter voice(s); library now has {len(library.list_voices())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
