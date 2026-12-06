"use strict";
// English / Chinese interface. The Chinese text is the key: t("中文") returns the English text when the
// language is English and the Chinese text otherwise. Texts that come from the server are translated by tm().
const LANG = (() => {
  try { const saved = localStorage.getItem("lang"); if (saved === "en" || saved === "zh") return saved; } catch { /* private mode */ }
  return /^zh/i.test(navigator.language || "") ? "zh" : "en";
})();

const EN = {
  // header and layout
  "连接中…": "Connecting…", "项目": "Project", "未分类": "Uncategorized", "系统监视": "System monitor",
  "桌面监视": "Desktop monitor", "在屏幕角落显示一个置顶小窗": "Show an always-on-top mini window in a screen corner",
  "作品文件夹": "Outputs folder", "退出": "Quit", "切换语言": "Switch language",
  "声音库": "Voices", "搜索声音": "Search voices", "全部": "All", "女": "Female", "男": "Male", "未填": "Unspecified",
  "导入真人录音": "Import a real recording", "声音名称": "Voice name",
  "录音里说的内容（可不填）": "What is said in the recording (optional)",
  "这是我本人或已获授权的声音": "This is my own voice, or I am authorized to use it", "导入": "Import",
  "自动生成（3 条以内）": "Auto-generate (up to 3 lines)", "朗读回复": "Read replies aloud", "新对话": "New chat",
  "例如：用知性旁白女声，开心地读：欢迎来到我的频道。（Enter 发送，Shift+Enter 换行）":
    "e.g. Read this cheerfully in the elegant narrator voice: Welcome to my channel. (Enter to send, Shift+Enter for a new line)",
  "发送": "Send", "当前声音：": "Current voice: ", "未选择": "None selected",
  "手动配音": "Manual", "剧本": "Script", "作品": "Outputs",
  "不需要任何 AI 也能用。声音在左边选。": "Works without any AI. Pick the voice on the left.",
  "自定义语气（可选，建议用英文描述）": "Custom delivery (optional, an English description works best)",
  "要念的台词（Ctrl+Enter 生成）": "Text to speak (Ctrl+Enter to generate)",
  "语速": "Speed", "版本数": "Takes", "生成": "Generate", "任务": "Jobs",
  "每行一句：": "One line each: ", "角色（情绪）：台词": "Character (emotion): line",
  "。情绪可省略，也可以自己写。没写角色的行算作“旁白”。": ". The emotion is optional and can be your own words. A line without a character is spoken by the narrator.",
  "旁白：夜色降临，整座城市安静了下来。\n小美（开心）：你终于回来了！\n阿强（哽咽）：对不起，让你等了这么久。":
    "Narrator: Night fell and the whole city went quiet.\nMia (happy): You're finally back!\nTom (choked): I'm sorry I kept you waiting so long.",
  "全部生成": "Generate all", "合并导出": "Merge & export", "在下面勾选": "Tick lines below",
  "选本次剧本": "Pick this script", "选已通过": "Pick approved", "清空": "Clear",
  "句间停顿": "Pause between lines", "秒": "s", "背景音乐（可选，说话时自动压低）": "Background music (optional, ducks under speech)",
  "音乐音量": "Music volume", "导出 MP3 / WAV / 字幕": "Export MP3 / WAV / subtitles", "导出文件夹": "Exports folder",
  "换一个角": "Change corner", "占用详情": "Usage details",
  // voices
  "{n} 个": "{n}", "▶ 试听": "▶ Preview", "改名": "Rename", "删除": "Delete", "新名称": "New name",
  "把「{name}」移到回收文件夹？": "Move \"{name}\" to the trash folder?",
  "无法播放": "Cannot play this audio",
  "温柔女声": "Soft female", "清亮女声": "Bright female", "知性旁白女声": "Elegant female narrator",
  "纪录片权威男声": "Authoritative documentary male", "史诗预告男声": "Epic trailer male", "长者叙事男声": "Elder storyteller male",
  "温柔": "Soft", "清亮": "Bright", "旁白": "Narrator", "预告片": "Trailer", "说书": "Storyteller",
  "导入录音": "Imported recording", "固定角色": "Saved character",
  // jobs and results
  "排队中": "Queued", "正在腾显存并加载声音模型…": "Freeing GPU memory and loading the voice model…", "生成中…": "Generating…",
  "完成": "Done", "失败": "Failed", "已取消": "Cancelled", "没有可播放的结果（可能已删除或中断）": "Nothing to play (deleted or interrupted)",
  "重新生成": "Regenerate", "语气：": "Delivery: ", "填到手动配音": "Use in Manual", "复制": "Copy", "已复制": "Copied",
  "直接告诉我要配什么：哪个声音、什么情绪、什么台词。也可以让我先帮你写台词。右边的「手动配音」不需要 AI。":
    "Tell me what to dub: which voice, what emotion, what line. I can also write the lines first. \"Manual\" on the right works without any AI.",
  "思考中…（本地模型首次回复要先加载，正在配音时会排队）": "Thinking… (the local model must load on first use, and waits while a voice is being generated)",
  "已选 {n} 条": "{n} selected", "第 {n} 句": "Line {n}", "选用": "Use",
  "待验收": "To review", "已通过": "Approved", "自定义": "Custom", "取消通过": "Unapprove", "通过": "Approve", "重做": "Redo",
  "已加入队列": "Queued", "存为声音": "Save as voice", "给这个角色声音起名": "Name this character voice", "{name} 固定版": "{name} (saved)",
  "已加入声音库": "Added to the voice library", "把这条音频移到回收文件夹？": "Move this audio to the trash folder?",
  "还没有作品": "No outputs yet", "取消": "Cancel", "没有任务": "No jobs",
  "本机运行 · 空闲显存 {gpu}GB · 声音模型{model}{busy}": "Local · free VRAM {gpu} GB · voice model {model}{busy}",
  "已加载": "loaded", "未加载": "not loaded", " · 工作中": " · working", "Acxon 已停止，请从桌面图标重新打开": "Acxon has stopped. Start it again from the desktop icon.",
  "声音已导入": "Voice imported", "退出 Acxon 并释放显存？": "Quit Acxon and free the GPU memory?", "已退出，可以关闭窗口": "Quit. You can close this window.",
  "请求失败 ({n})": "Request failed ({n})",
  // script and export
  "旁白：": "Narrator: ", "请先写剧本": "Write a script first", "一次最多 60 句": "At most 60 lines at a time",
  "已排队 {n} 句。完成后到“作品”里点“选本次剧本”合并。": "{n} lines queued. When done, open Outputs and press \"Pick this script\" to merge.",
  "{lines} 句 · {roles} 个角色": "{lines} lines · {roles} characters",
  "还没有本次剧本的配音": "No dubbing from this script yet", "有些句子还没生成完，已跳过": "Some lines are not finished yet and were skipped",
  "请先勾选要合并的配音": "Tick the lines to merge first", "字幕 SRT": "Subtitles SRT", "混音 WAV": "Mixed WAV", "纯人声 WAV": "Voice-only WAV",
  "{lines} 句 · {seconds} 秒": "{lines} lines · {seconds} s", "{n} 字符": "{n} characters",
  // monitor
  "内存": "RAM", "显卡": "GPU", "显存": "VRAM", "{name} 盘": "Drive {name}", "剩 {n} GB": "{n} GB free", "读取不到": "Unavailable",
  "读取中…": "Reading…", "显存 {vram} · 内存 {ram} GB": "VRAM {vram} · RAM {ram} GB",
  "桌面监视已打开：拖动可移动，双击换角，右键关闭": "Desktop monitor opened: drag to move, double-click to change corner, right-click to close",
  // assistants
  "Qwen 3.5（本地，断网可用）": "Qwen 3.5 (local, works offline)", "Claude（需联网，按你自己的账号计费）": "Claude (online, billed to your own account)",
  "Codex（需联网，按你自己的账号计费）": "Codex (online, billed to your own account)", "DSH（本地 Qwen 驱动，不产生费用）": "DSH (local Qwen, no charges)",
  "对话内容会发送到云端，计费方式取决于你在 Claude Code 里的登录": "Your messages are sent to the cloud. Billing depends on how you signed in to Claude Code",
  "对话内容会发送到云端，计费方式取决于你在 Codex 里的登录": "Your messages are sent to the cloud. Billing depends on how you signed in to Codex",
  "只连本机 Ollama，读不到 DeepSeek 账号；回复比直接用 Qwen 慢": "Talks only to the local Ollama and cannot reach any DeepSeek account; slower than using Qwen directly",
  // messages that come from the server
  "名称不能为空": "The name cannot be empty", "没有这个声音": "No such voice", "请先确认这是你本人或已获授权的声音": "Please confirm this is your own voice or that you are authorized to use it",
  "只支持 wav、mp3、m4a、flac、ogg": "Only wav, mp3, m4a, flac and ogg are supported", "请填写声音名称": "Enter a voice name", "文件超过 50MB": "The file is larger than 50 MB",
  "无法读取这个音频": "Cannot read this audio", "缺少音频或名称": "Missing audio or name", "无法更新": "Cannot update", "消息是空的": "The message is empty",
  "出错了": "Error", "一次最多合并 200 条": "At most 200 lines can be merged at once", "背景音乐只支持 wav、mp3、m4a、flac、ogg": "Background music must be wav, mp3, m4a, flac or ogg",
  "背景音乐超过 100MB": "The background music is larger than 100 MB", "无法处理这个背景音乐文件": "Cannot process this background music file",
  "找不到这个声音": "Voice not found", "台词是空的": "The text is empty", "台词超过 3000 字，请分段": "The text is over 3000 characters; split it up",
  "配音进程意外退出，详情见 data/logs/voice.log": "The voice process exited unexpectedly; see data/logs/voice.log", "配音模型加载失败": "The voice model failed to load",
  "未知错误": "unknown error", "声音已被删除": "The voice was deleted", "生成失败": "Generation failed", "音频采样率不一致，无法合并": "The audio sample rates differ, cannot merge",
  "显存不足。请关闭 Blender 等占显存的程序后重试。": "Not enough GPU memory. Close programs that use it (such as Blender) and try again.",
  "Ollama 没有启动成功": "Ollama did not start", "Claude 调用失败": "Claude call failed", "Claude 返回错误": "Claude returned an error", "Codex 调用失败": "Codex call failed",
  "找不到 DSH 或 Node.js": "DSH or Node.js not found", "DSH 出错": "DSH error", "DSH 没有返回结果": "DSH returned nothing", "这个 AI 当前不可用": "This AI is not available",
  "（没有回复内容）": "(no reply)", "好的。": "OK.",
  "设置": "Settings", "语言": "Language", "选择你的 AI 助手": "Choose your AI assistant", "已检测到": "Detected", "未检测到": "Not detected",
  "打开官网": "Open website", "关闭": "Close", "复制": "Copy", "已复制": "Copied", "命令行": "Command line", "重新检测": "Check again",
  "装好并登录后，Acxon 会自动识别，不需要手动连接。AI 只会“提议”配音任务，由软件执行。":
    "After you install and sign in, Acxon detects it by itself; no manual connection is needed. An assistant only proposes dubbing jobs; the app runs them.",
  "命令来自各程序的官方文档，可能随版本变化，以官网为准。": "Commands come from each program's own documentation and may change; the website is the reference.",
  "回到这里，点“重新检测”。检测到后聊天框的 AI 列表里就能选它。": "Come back here and press “Check again”. Once detected, it can be chosen in the chat's AI list.",
  "使用 API 计费时：允许 Acxon 把环境变量里的 API 密钥交给它（按 API 用量计费）。默认关闭，只用该程序自己的登录。":
    "If you pay by API: let Acxon pass the API keys from your environment variables to it (billed by API usage). Off by default; only the program's own sign-in is used.",
  "安装 Ollama": "Install Ollama", "下载 Qwen 模型（约 6.6 GB）": "Download the Qwen model (about 6.6 GB)", "安装 Claude Code": "Install Claude Code",
  "在终端运行并按提示登录": "Run it in a terminal and sign in when asked", "安装 Node.js（已装可跳过）": "Install Node.js (skip if already installed)",
  "安装 Codex": "Install Codex", "登录": "Sign in", "安装 DSH（还需要“Qwen”页的两步）": "Install DSH (the two steps on the Qwen tab are also needed)",
  "没有找到 Ollama。请先安装它（设置里有安装命令），或换一个 AI": "Ollama was not found. Install it first (the command is in Settings), or choose another AI",
  "这个 AI 超过 4 分钟没有回应": "This AI did not answer within 4 minutes",
};

// Emotion names by key (the server sends the Chinese ones).
const EMOTION_EN = { natural: "Natural", narration: "Narration", calm: "Calm", happy: "Happy", angry: "Angry", choked: "Choked up", whisper: "Whisper" };

function fill(text, vars) { return vars ? text.replace(/\{(\w+)\}/g, (_, k) => (k in vars ? vars[k] : `{${k}}`)) : text; }
function t(zh, vars) { return fill(LANG === "en" && EN[zh] !== undefined ? EN[zh] : zh, vars); }

// Translate a message that came from the server: whole text, "text：detail", or the GPU-memory message.
function tm(message) {
  const text = String(message ?? "");
  if (LANG !== "en") return text;
  if (EN[text] !== undefined) return EN[text];
  const vram = text.match(/^显存只剩 (\S+)GB，需要约 (\S+)GB。请关闭 Blender 等程序后重试。$/);
  if (vram) return `Only ${vram[1]} GB of GPU memory is free; about ${vram[2]} GB are needed. Close programs such as Blender and try again.`;
  const split = text.match(/^([^：]+)：([\s\S]*)$/);
  if (split && EN[split[1]] !== undefined) return `${EN[split[1]]}: ${tm(split[2])}`;
  return text;
}

// Display helpers for stored data (stored values stay Chinese so older data keeps working).
const emotionName = (key, zh) => (LANG === "en" ? EMOTION_EN[key] || zh : zh);

function applyStatic() {
  document.documentElement.lang = LANG === "en" ? "en" : "zh-CN";
  if (LANG !== "en") return;
  document.querySelectorAll("[data-t]").forEach((n) => { n.textContent = t(n.textContent.trim()); });
  document.querySelectorAll("[data-t-ph]").forEach((n) => { n.placeholder = t(n.placeholder); });
  document.querySelectorAll("[data-t-title]").forEach((n) => { n.title = t(n.title); });
}
applyStatic();
