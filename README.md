# Acxon

A chat-style voice studio that runs entirely on your own Windows PC. Pick or design a voice, choose an emotion,
and generate speech in English, Malay, Mandarin and about 30 other languages with
[VoxCPM2](https://huggingface.co/openbmb/VoxCPM2). An optional local AI (Qwen, through Ollama) can direct the
session in plain language. Voice generation needs no internet and no account after installation.

Made for narration and character dialogue: dub a script line by line, then merge it into one file with subtitles
and optional background music that ducks under the voice.

> Acxon is a thin application around other people's work (VoxCPM2, Qwen, Ollama, PyTorch, FFmpeg and more).
> It is free, non-commercial in intent, and not affiliated with any of them. See `THIRD_PARTY_NOTICES.md`.

## What you need

| | |
|---|---|
| OS | Windows 10 or 11, 64-bit, with Microsoft Edge (preinstalled on Windows 11) |
| GPU | NVIDIA, **8 GB video memory minimum** (6.4 GB must be free to load the voice model). Developed and tested on a 16 GB RTX 5070 Ti only; smaller cards are untested |
| Driver | NVIDIA driver 570 or newer (the CUDA 12.8 build of PyTorch is installed) |
| RAM | 16 GB recommended (developed on 64 GB) |
| Disk | **30 GB free** (about 15 GB without the local chat AI) |
| Internet | Only while installing |

AMD and Intel GPUs, macOS and Linux are not supported.

**Status:** the installer was run once from an empty folder on the developer's PC (Windows 11, RTX 5070 Ti): packages,
FFmpeg, voice model and six starter voices installed and speech was generated. The Ollama/Qwen step and a
machine that has never had these tools are not tested yet.

## Install

1. Download or clone this repository to a folder with enough space, for example `D:\Acxon`.
2. Open PowerShell in that folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

The installer puts everything inside the folder (Python, packages, FFmpeg, the voice model). It checks your GPU and
disk first, verifies the downloads, installs Ollama with winget only if you agree, pulls `qwen3.5:9b`, creates six
starter voices on your PC, and adds an **Acxon** shortcut to the desktop and Start menu.
Options: `-SkipQwen` (no local chat AI), `-SkipVoices`, `-NoShortcuts`, `-Yes` (no questions).
It can be run again at any time; finished steps are skipped. The log is `data\logs\install.log`.

## Use

Double-click **Acxon**.

- **Language:** the interface is available in English and Chinese. Open **Settings** in the top bar and choose the
  language; the local chat assistant then replies in that language too. Without a saved choice it follows your browser
  language. Settings also shows, for each chat assistant (Qwen, Claude Code, Codex, DSH), whether Acxon found it, the
  install and sign-in commands to copy, a "Check again" button and a link to its official website.
- **Manual dubbing:** choose a voice, emotion and speed, type text, press Ctrl+Enter.
- **Script:** one line per `Character (emotion): line`, assign a voice per character, generate everything.
- **Works:** audition, approve, rename, merge to MP3/WAV with an SRT subtitle file and optional ducked music.
- **Voices:** search, favourite, import a recording **you have the right to use**, or save a good result as a new voice.
- **System monitor:** a corner overlay with CPU, RAM, GPU and video memory.
- **Chat assistants:** the local Qwen works offline. Claude Code, Codex and DSH are used only if you already have
  them installed and signed in; they send your messages to their cloud service and are billed to your own account, as a subscription or by API
  usage depending on how you signed in. Acxon does not pass API keys from your environment to them unless you switch
  that on in Settings.
  Assistants only *propose* dubbing jobs; the app queues them. Nothing is generated or deleted without you.

Your voices, audio and chats live in the `data` folder next to the program. Back it up to keep them.
Nothing in `data` is ever part of this repository.

## Responsible use

Voice cloning can be abused. Only clone or import voices of people who have agreed. Do not use Acxon to
impersonate someone, deceive listeners, or make content that is illegal where you live. Say clearly when audio is
AI-generated where platforms or laws require it. You are responsible for what you make and for the license terms
of the models and programs you install.

## Not included

Blender lip-sync, AI video, music and sound-effect generation, microphone input.

## License

Acxon's code: MIT (`LICENSE`). Models and downloaded software keep their own licenses (`THIRD_PARTY_NOTICES.md`).

---

# Acxon（中文说明）

完全在你自己的 Windows 电脑上运行的聊天式配音软件。选声音、选情绪，用
[VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) 生成英语、马来语、华语等约 30 种语言的配音。
可选的本地 AI（Qwen，经 Ollama 运行）可以用自然语言帮你导演。装好之后生成配音不需要联网和账号。

**配置要求：** Windows 10/11 64 位；NVIDIA 显卡，显存至少 8GB（加载模型时要有 6.4GB 空闲），驱动 570 以上；
内存建议 16GB；硬盘空闲 30GB（不装本地聊天 AI 约 15GB）；只有安装时需要联网。
开发和测试只在一张 16GB 显卡上做过，更小的显卡没有测过。不支持 AMD/Intel 显卡、macOS 和 Linux。

**安装：** 下载本仓库到空间足够的文件夹，在该文件夹打开 PowerShell，运行
`powershell -ExecutionPolicy Bypass -File scripts\install.ps1`。
安装脚本会把一切装在这个文件夹里，先检查显卡和硬盘，校验下载，征得同意才用 winget 装 Ollama，下载 `qwen3.5:9b`，
在你的电脑上生成 6 个起始声音，并创建桌面和开始菜单的 Acxon 快捷方式。可重复运行。

**使用：** 双击 Acxon。界面有英文和中文两种，在顶栏“设置”里切换，聊天 AI 的回复语言也会跟着变；设置里还能看到各 AI 助手（Qwen、Claude Code、Codex、DSH）是否被检测到、可复制的安装和登录命令、“重新检测”按钮和官网链接。手动配音、剧本批量配音、作品合并导出（MP3/WAV + SRT 字幕 + 可自动压低的背景音乐）、
声音库（可导入你有权使用的录音）、系统监视。Claude Code、Codex、DSH 只有你自己装好并登录时才会出现，
它们会把对话发到云端，费用算在你自己的账号上（订阅或 API 计费，取决于你在该程序里的登录方式；默认不会把环境变量里的 API 密钥交给它们，需要时在设置里打开）；AI 只能“提议”配音任务，不会自己运行或删除任何东西。

**请负责任地使用：** 只克隆或导入已同意的人的声音；不要冒充他人或欺骗听众；按平台和法律要求标注 AI 生成内容。

**许可：** Acxon 自己的代码为 MIT。模型和下载的软件各自保留自己的许可证，详见 `THIRD_PARTY_NOTICES.md`。
其中 `kaldiio`（仅限评估的私有许可）被刻意排除在安装之外。
