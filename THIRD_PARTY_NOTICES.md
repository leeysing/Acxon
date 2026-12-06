# Third-party software and models

Acxon's own code is MIT-licensed (see `LICENSE`). **This repository contains none of the software below.**
The installer downloads each item from its official source onto the user's own computer, and each item
stays under its own license. Acxon is not affiliated with or endorsed by any of these projects.

## AI models

| Model | Used for | License | Source |
|---|---|---|---|
| VoxCPM2 (OpenBMB) | Speech generation, voice design from text | Apache-2.0 | https://huggingface.co/openbmb/VoxCPM2 |
| Qwen3.5 9B (Alibaba Qwen team) | Optional local chat assistant, run through Ollama | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-9B |

Both licenses allow commercial use. Apache-2.0 asks anyone who redistributes the weights to keep the license
text and notices; the installer downloads the weights from their original repositories and does not redistribute them.

The starter voices are produced on the user's computer by VoxCPM2 from text descriptions. They are synthetic and
are not based on any real person's recording.

## Programs the installer downloads

| Software | Used for | License | Source |
|---|---|---|---|
| uv (Astral) 0.11.29 | Installs Python and packages | MIT or Apache-2.0 | https://github.com/astral-sh/uv |
| Python 3.12 | Runtime | PSF License | https://www.python.org |
| FFmpeg n8.1.4 (BtbN LGPL shared build) | MP3 export, loudness, speed change | LGPL-2.1+ | https://ffmpeg.org , build scripts https://github.com/BtbN/FFmpeg-Builds |
| Ollama (optional) | Runs the local Qwen model | MIT | https://github.com/ollama/ollama |

FFmpeg is used unmodified, as a separate program and as dynamic libraries. Its source code is available from the
links above. The installer does not use a GPL build of FFmpeg.

## Python packages

`requirements.lock.txt` pins every package; `THIRD_PARTY_PYTHON_PACKAGES.txt` lists each one with the license
declared in its metadata. Highlights:

- PyTorch, torchaudio, torchcodec: BSD-style. The CUDA build of PyTorch also contains NVIDIA CUDA runtime libraries
  under NVIDIA's own license terms. They are downloaded from pytorch.org, not from this repository.
- soxr: LGPL-2.1+ (a dependency of librosa, used as a normal installed package).
- certifi, orjson, tqdm: contain MPL-2.0 parts.
- Everything else in the list is MIT, BSD, Apache-2.0, PSF or similar.

### Deliberately not installed: funasr and kaldiio

`voxcpm` declares `funasr` as a dependency, and `funasr` requires `kaldiio`. `kaldiio` (NTT) is published under
a *Software License Agreement for Evaluation*: internal testing and evaluation only, no transfer or distribution.
That is not an open-source license and does not fit use in a published project or in paid work.
The `voxcpm` package never imports either of them, and Acxon does not use the speech-recognition features that
would need them (it clones voices from a reference clip without transcribing it). The installer therefore installs
packages from the lock file with `--no-deps` and leaves both out.

If you install `funasr` or `kaldiio` yourself, you are bound by their licenses.

## Optional cloud assistants

Claude Code, Codex and DSH are not included and not downloaded. If you install them yourself, Acxon only calls
the programs already on your computer, under your own account and their own terms.
