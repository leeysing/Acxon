"use strict";
const $ = (id) => document.getElementById(id);
const S = { voices: [], emotions: [], backends: [], jobs: [], outputs: [], chat: [], voice: "", emotion: "natural", spoken: {}, picked: [] };
const store = {
  get(k) { try { return localStorage.getItem(k) || ""; } catch { return ""; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
};
const sep = LANG === "en" ? ": " : "：";

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}
const button = (label, onclick, cls = "small") => el("button", { type: "button", textContent: label, className: cls, onclick });

function toast(text) {
  $("toast").textContent = text;
  $("toast").hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { $("toast").hidden = true; }, 6000);
}

async function api(path, { method = "GET", body, form } = {}) {
  const headers = method === "GET" ? { "X-Lang": LANG } : { "X-Studio": "1", "X-Lang": LANG };
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch(path, { method, headers, body: form || (body && JSON.stringify(body)) });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === "string" ? tm(data.detail) : t("请求失败 ({n})", { n: response.status }));
  return data;
}
const guard = (fn) => async (...args) => { try { await fn(...args); } catch (e) { toast(e.message); } };

// Stored values stay Chinese; these give the text shown in the current language.
const emotionLabel = (o) => (o.emotion_label === "自定义" ? t("自定义") : emotionName(o.emotion, o.emotion_label));

let player;
function play(src) {
  if (player) player.pause();
  player = new Audio(src);
  player.play().catch(() => toast(t("无法播放")));
}

// ---- voices ---------------------------------------------------------
function selectVoice(id) {
  S.voice = id;
  store.set("voice", id);
  const voice = S.voices.find((v) => v.id === id);
  $("current").textContent = voice ? t(voice.name) : t("未选择");
  document.querySelectorAll(".voice").forEach((n) => n.classList.toggle("on", n.dataset.id === id));
}

function renderVoices() {
  $("voiceCount").textContent = t("{n} 个", { n: S.voices.length });
  const search = $("voiceSearch").value.trim().toLowerCase();
  const gender = $("voiceGender").value;
  const shown = S.voices.filter((v) => (!gender || v.gender === gender)
    && (!search || `${v.name} ${t(v.name)} ${v.style} ${t(v.style)} ${v.description || ""}`.toLowerCase().includes(search)));
  $("voices").replaceChildren(...shown.map((v) => {
    const tools = el("div", { className: "tools" },
      button(t("▶ 试听"), () => play(`/media/voice/${v.id}/preview.mp3`)),
      ...(v.samples || []).map((s) => button(`▶ ${s.label}`, () => play(`/media/voice/${v.id}/${s.file}`))),
      button(v.favorite ? "★" : "☆", guard(async () => {
        await api(`/api/voices/${v.id}`, { method: "POST", body: { favorite: !v.favorite } });
        await loadVoices();
      })),
      button(t("改名"), guard(async () => {
        const name = prompt(t("新名称"), t(v.name));
        if (!name) return;
        await api(`/api/voices/${v.id}`, { method: "POST", body: { name } });
        await loadVoices();
      })),
      button(t("删除"), guard(async () => {
        if (!confirm(t("把「{name}」移到回收文件夹？", { name: t(v.name) }))) return;
        await api(`/api/voices/${v.id}`, { method: "DELETE" });
        await loadVoices();
      })));
    tools.onclick = (e) => e.stopPropagation();
    const node = el("div", { className: "voice", onclick: () => selectVoice(v.id), title: v.description || "" },
      el("div", { textContent: t(v.name) }),
      el("div", { className: "muted small", textContent: `${t(v.gender)} · ${t(v.style)}` }),
      tools);
    node.dataset.id = v.id;
    return node;
  }));
  selectVoice(S.voices.some((v) => v.id === S.voice) ? S.voice : (S.voices[0] || {}).id || "");
}

async function loadVoices() { S.voices = await api("/api/voices"); renderVoices(); }

// ---- generation -----------------------------------------------------
const STATUS = { queued: "排队中", loading: "正在腾显存并加载声音模型…", running: "生成中…", done: "完成", failed: "失败", cancelled: "已取消" };
const jobState = (job) => t(STATUS[job.status] || job.status) + (job.error ? `${sep}${tm(job.error)}` : "");
const project = () => $("project").value.trim();

async function submit(fields) {
  const job = await api("/api/generate", { method: "POST", body: { project: project(), ...fields } });
  S.jobs.push(job);
  return job;
}

const players = new Map();
function audioFor(key, id) {
  const cacheKey = `${key}:${id}`;
  if (!players.has(cacheKey)) players.set(cacheKey, el("audio", { controls: true, preload: "none", src: `/media/output/${id}.mp3` }));
  return players.get(cacheKey);
}

function jobStatus(box, jobId, key) {
  const job = S.jobs.find((j) => j.id === jobId);
  const outputs = S.outputs.filter((o) => o.job_id === jobId).reverse();
  const signature = `${job ? job.status : "past"}|${outputs.map((o) => o.id).join()}`;
  if (box.dataset.signature === signature) return;
  box.dataset.signature = signature;
  const nodes = [];
  if (job && job.status !== "done") {
    nodes.push(el("div", { className: job.status === "failed" ? "bad small" : "muted small", textContent: jobState(job) }));
  }
  outputs.forEach((o) => nodes.push(audioFor(key, o.id)));
  if (!job && !outputs.length) nodes.push(el("div", { className: "muted small", textContent: t("没有可播放的结果（可能已删除或中断）") }));
  box.replaceChildren(...nodes);
}

// ---- chat -----------------------------------------------------------
function select(options, value) {
  const node = el("select", {}, ...options.map(([v, label]) => el("option", { value: v, textContent: label })));
  node.value = value;
  return node;
}

function jobCard(message, job, index) {
  const voice = select(S.voices.map((v) => [v.id, t(v.name)]), job.voice_id);
  const emotion = select(S.emotions, job.emotion);
  const text = el("textarea", { rows: 2, value: job.text });
  const result = el("div", { className: "result" });
  result.dataset.key = `${message.id}-${index}`;
  const go = button(job.job_id ? t("重新生成") : t("生成"), guard(async () => {
    go.disabled = true;
    try {
      const same = emotion.value === job.emotion;
      const created = await submit({ voice_id: voice.value, emotion: emotion.value, instruction: same ? job.instruction || "" : "",
        text: text.value, source: message.backend, message_id: message.id, index });
      Object.assign(job, { job_id: created.id, voice_id: voice.value, emotion: emotion.value, text: text.value });
      result.dataset.job = created.id;
      go.textContent = t("重新生成");
      refreshResults();
    } finally { go.disabled = false; }
  }), "small primary");
  if (job.job_id) result.dataset.job = job.job_id;
  job.start = () => go.onclick();
  return el("div", { className: "card" }, el("div", { className: "row" }, voice, emotion, el("span", { className: "grow" }), go),
    job.instruction ? el("div", { className: "muted small", textContent: `${t("语气：")}${job.instruction}` }) : null, text, result);
}

function messageNode(m) {
  const node = el("div", { className: `msg ${m.role}` });
  if (m.role === "assistant") {
    const name = t((S.backends.find((b) => b.id === m.backend) || {}).name || m.backend);
    node.append(el("div", { className: "muted small", textContent: name.split(/[（(]/)[0].trim() + (m.seconds ? ` · ${m.seconds}s` : "") }));
  }
  const content = m.role === "assistant" ? tm(m.content) : m.content;
  node.append(el("div", { className: `bubble${m.error ? " bad" : ""}`, textContent: content }));
  if (m.role === "assistant" && !m.error && m.id !== "wait") {
    node.append(el("div", { className: "msg-tools" }, button(t("填到手动配音"), () => {
      $("line").value = m.content;
      document.querySelector('nav [data-tab="manual"]').click();
      $("line").focus();
    }), button(t("复制"), guard(async () => { await navigator.clipboard.writeText(m.content); toast(t("已复制")); }))));
  }
  (m.jobs || []).forEach((job, i) => node.append(jobCard(m, job, i)));
  if (S.spoken[m.id]) {
    const box = el("div", { className: "result" });
    Object.assign(box.dataset, { key: `speak-${m.id}`, job: S.spoken[m.id] });
    node.append(box);
  }
  return node;
}

function renderChat() {
  const nodes = S.chat.map(messageNode);
  if (!nodes.length) nodes.push(el("div", { className: "msg muted", textContent: t("直接告诉我要配什么：哪个声音、什么情绪、什么台词。也可以让我先帮你写台词。右边的「手动配音」不需要 AI。") }));
  $("messages").replaceChildren(...nodes);
  refreshResults();
  $("messages").scrollTop = $("messages").scrollHeight;
}

function refreshResults() {
  document.querySelectorAll(".result[data-job]").forEach((box) => jobStatus(box, box.dataset.job, box.dataset.key));
}

const send = guard(async () => {
  const text = $("input").value.trim();
  if (!text || $("send").disabled) return;
  $("send").disabled = true;
  const backend = $("backend").value;
  S.chat.push({ id: "local", role: "user", content: text });
  S.chat.push({ id: "wait", role: "assistant", backend, content: t("思考中…（本地模型首次回复要先加载，正在配音时会排队）") });
  renderChat();
  $("input").value = "";
  try {
    const answer = await api("/api/chat", { method: "POST", body: { backend, message: text, voice_id: S.voice, lang: LANG } });
    S.chat = await api("/api/chat");
    if ($("speak").checked && !answer.error && !answer.jobs.length && S.voice) {
      S.spoken[answer.id] = (await submit({ voice_id: S.voice, text: answer.content.slice(0, 600), source: "reply" })).id;
    }
    renderChat();
    const shown = S.chat.find((m) => m.id === answer.id);
    if ($("auto").checked && shown && shown.jobs.length && shown.jobs.length <= 3) {
      for (const job of shown.jobs) await job.start();
    }
  } catch (e) {
    S.chat = await api("/api/chat").catch(() => S.chat);
    renderChat();
    $("input").value = text;
    throw e;
  } finally { $("send").disabled = false; }
});

// ---- right panel ----------------------------------------------------
const cards = new Map();
function showPicked() {
  $("picked").textContent = S.picked.length ? t("已选 {n} 条", { n: S.picked.length }) : t("在下面勾选");
  document.querySelectorAll("#outputs input[data-pick]").forEach((box) => {
    const at = S.picked.indexOf(box.dataset.pick);
    box.checked = at >= 0;
    box.nextElementSibling.textContent = at >= 0 ? t("第 {n} 句", { n: at + 1 }) : t("选用");
  });
}

function pick(ids) { S.picked = ids; showPicked(); }

function pickBox(id) {
  const box = el("input", { type: "checkbox", onchange: () => pick(box.checked ? [...S.picked, id] : S.picked.filter((x) => x !== id)) });
  box.dataset.pick = id;
  return el("label", { className: "check" }, box, el("span", { textContent: t("选用") }));
}

function outputCard(o) {
  const signature = o.status;
  const cached = cards.get(o.id);
  if (cached && cached.signature === signature) return cached.node;
  const node = el("div", { className: "card clip" },
    pickBox(o.id),
    el("div", { className: "small" }, el("strong", { textContent: t(o.voice_name) }),
      ` · ${emotionLabel(o)} · ${o.audio_seconds}s · ${t(o.status)}${o.project ? ` · ${o.project}` : ""}`),
    el("div", { className: "muted small", textContent: o.text }),
    audioFor("works", o.id),
    el("div", { className: "row" },
      button(o.status === "已通过" ? t("取消通过") : t("通过"), guard(async () => {
        await api(`/api/outputs/${o.id}`, { method: "POST", body: { status: o.status === "已通过" ? "待验收" : "已通过" } });
        await loadOutputs();
      })),
      button(t("重做"), guard(async () => {
        const custom = o.emotion_label === "自定义";
        await submit({ voice_id: o.voice_id, text: o.text, emotion: o.emotion || "natural", instruction: custom ? o.instruction : "" });
        toast(t("已加入队列"));
      })),
      button(t("存为声音"), guard(async () => {
        const name = prompt(t("给这个角色声音起名"), t("{name} 固定版", { name: t(o.voice_name) }));
        if (!name) return;
        await api("/api/voices-from-output", { method: "POST", body: { output_id: o.id, name } });
        await loadVoices();
        toast(t("已加入声音库"));
      })),
      el("a", { href: `/media/output/${o.id}.wav`, download: `${o.voice_name}-${o.id}.wav`, textContent: "WAV", className: "small" }),
      button(t("删除"), guard(async () => {
        if (!confirm(t("把这条音频移到回收文件夹？"))) return;
        await api(`/api/outputs/${o.id}`, { method: "DELETE" });
        await loadOutputs();
      }))));
  cards.set(o.id, { node, signature });
  return node;
}

function renderOutputs() {
  const wanted = project();
  const list = S.outputs.filter((o) => !wanted || o.project === wanted);
  $("outputs").replaceChildren(...(list.length ? list.map(outputCard) : [el("div", { className: "muted", textContent: t("还没有作品") })]));
  S.picked = S.picked.filter((id) => S.outputs.some((o) => o.id === id));
  showPicked();
  const names = [...new Set(S.outputs.map((o) => o.project).filter(Boolean))];
  $("projects").replaceChildren(...names.map((value) => el("option", { value })));
}

function renderQueue() {
  const list = S.jobs.slice(-8).reverse();
  $("queue").replaceChildren(...(list.length ? list.map((j) => el("div", { className: "card clip" },
    el("div", { className: j.status === "failed" ? "small bad" : "small", textContent: `${t(j.voice_name)} · ${emotionLabel(j)} · ${jobState(j)}` }),
    el("div", { className: "muted small", textContent: j.text.slice(0, 60) }),
    j.status === "queued" ? button(t("取消"), guard(() => api(`/api/jobs/${j.id}/cancel`, { method: "POST" }))) : null))
    : [el("div", { className: "muted small", textContent: t("没有任务") })]));
}

async function loadOutputs() { S.outputs = await api("/api/outputs"); renderOutputs(); refreshResults(); }

let lastJobs = "";
async function poll() {
  try {
    const [status, jobs] = await Promise.all([api("/api/status"), api("/api/jobs")]);
    S.jobs = jobs;
    $("status").textContent = t("本机运行 · 空闲显存 {gpu}GB · 声音模型{model}{busy}", {
      gpu: status.gpu_free_gb ?? "?", model: status.voice_model_loaded ? t("已加载") : t("未加载"), busy: status.busy ? t(" · 工作中") : "" });
    const signature = jobs.map((j) => `${j.id}${j.status}${j.outputs.length}`).join();
    if (signature !== lastJobs) { lastJobs = signature; renderQueue(); await loadOutputs(); }
  } catch { $("status").textContent = t("Acxon 已停止，请从桌面图标重新打开"); }
  setTimeout(poll, 2000);
}

// ---- chat assistants -------------------------------------------------
function backendNote() {
  $("backendNote").textContent = t((S.backends.find((b) => b.id === $("backend").value) || {}).note || "");
}
function showBackends(list) {
  const chosen = $("backend").value;
  S.backends = list;
  $("backend").replaceChildren(...list.map((b) => el("option", { value: b.id, textContent: t(b.name), disabled: !b.available })));
  const keep = list.find((b) => b.id === chosen && b.available);
  $("backend").value = keep ? chosen : (list.find((b) => b.available) || list[0]).id;
  backendNote();
}

// ---- start ----------------------------------------------------------
async function start() {
  const options = await api("/api/options");
  S.emotionNames = Object.fromEntries(options.emotions.map(([key, zh]) => [key, [zh, emotionName(key, zh)]]));
  S.emotions = options.emotions.map(([key, zh]) => [key, emotionName(key, zh)]);
  showBackends(options.backends);
  $("backend").onchange = backendNote;
  $("emotions").replaceChildren(...S.emotions.map(([key, label]) => {
    const chip = button(label, () => {
      S.emotion = key;
      document.querySelectorAll("#emotions button").forEach((b) => b.classList.toggle("on", b === chip));
    });
    if (key === S.emotion) chip.classList.add("on");
    return chip;
  }));
  S.voice = store.get("voice");
  $("project").value = store.get("project");
  $("project").oninput = () => { store.set("project", project()); renderOutputs(); };
  await loadVoices();
  S.chat = await api("/api/chat");
  await loadOutputs();
  renderChat();
  renderQueue();
  poll();
}

$("composer").onsubmit = (e) => { e.preventDefault(); send(); };
$("input").onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); } };
$("newChat").onclick = guard(async () => { await api("/api/chat/new", { method: "POST" }); S.chat = []; renderChat(); });
$("generate").onclick = guard(async () => {
  await submit({ voice_id: S.voice, text: $("line").value, emotion: S.emotion, instruction: $("custom").value,
    takes: Number($("takes").value), speed: Number($("speed").value) });
  renderQueue();
});
document.querySelectorAll("nav button").forEach((tab) => {
  tab.onclick = () => {
    document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b === tab));
    document.querySelectorAll(".tab").forEach((p) => { p.hidden = p.id !== tab.dataset.tab; });
  };
});
$("importForm").onsubmit = guard(async (e) => {
  e.preventDefault();
  await api("/api/import-voice", { method: "POST", form: new FormData(e.target) });
  e.target.reset();
  $("importBox").open = false;
  await loadVoices();
  toast(t("声音已导入"));
});
$("openFolder").onclick = guard(() => api("/api/open-outputs", { method: "POST" }));
// ---- settings ---------------------------------------------------------
// Commands come from each program's own documentation and may change; the website is the reference.
const AI_STEPS = {
  qwen: [["安装 Ollama", "winget install -e --id Ollama.Ollama"],
         ["下载 Qwen 模型（约 6.6 GB）", "ollama pull qwen3.5:9b"]],
  claude: [["安装 Claude Code", "irm https://claude.ai/install.ps1 | iex"],
           ["在终端运行并按提示登录", "claude"]],
  codex: [["安装 Node.js（已装可跳过）", "winget install -e --id OpenJS.NodeJS.LTS"],
          ["安装 Codex", "npm install -g @openai/codex"],
          ["登录", "codex login"]],
  dsh: [["安装 Node.js（已装可跳过）", "winget install -e --id OpenJS.NodeJS.LTS"],
        ["安装 DSH（还需要“Qwen”页的两步）", "npm install -g @deepseek-ai/dsh"]],
};
let aiTab = "qwen";

function command(text) {
  return el("div", { className: "cmd" },
    el("code", { textContent: text }),
    button(t("复制"), guard(async () => { await navigator.clipboard.writeText(text); toast(t("已复制")); })));
}

function renderAi() {
  $("aiTabs").replaceChildren(...S.backends.map((b) => el("button", {
    type: "button", className: "tab-btn" + (b.id === aiTab ? " on" : ""), onclick: () => { aiTab = b.id; renderAi(); } },
    el("span", { className: "dot" + (b.available ? " ok" : "") }), b.id === "qwen" ? "Qwen" : b.id === "claude" ? "Claude Code"
      : b.id === "codex" ? "Codex" : "DSH")));
  const b = S.backends.find((x) => x.id === aiTab);
  const steps = AI_STEPS[aiTab].map(([title, cmd], i) => el("div", { className: "step" },
    el("span", { className: "num", textContent: i + 1 }), el("div", { className: "grow" },
      el("div", { textContent: t(title) }), command(cmd))));
  const last = el("div", { className: "step" }, el("span", { className: "num", textContent: AI_STEPS[aiTab].length + 1 }),
    el("div", { className: "grow" }, el("div", { textContent: t("回到这里，点“重新检测”。检测到后聊天框的 AI 列表里就能选它。") })));
  const extra = [];
  if (aiTab === "claude" || aiTab === "codex") {
    const box = el("input", { type: "checkbox", id: "allowKeys" });
    box.onchange = guard(async () => { await api("/api/settings", { method: "POST", body: { allow_api_keys: box.checked } }); });
    api("/api/settings").then((s) => { box.checked = s.allow_api_keys; }).catch(() => {});
    extra.push(el("label", { className: "check small" }, box, " ",
      t("使用 API 计费时：允许 Acxon 把环境变量里的 API 密钥交给它（按 API 用量计费）。默认关闭，只用该程序自己的登录。")));
  }
  $("aiPanel").replaceChildren(
    el("div", { className: "row" },
      el("span", { className: "badge", textContent: t("命令行") }),
      el("span", { className: b.available ? "pill ok" : "pill", textContent: b.available ? t("已检测到") : t("未检测到") }),
      el("span", { className: "grow" }),
      button(t("重新检测"), guard(async () => {
        showBackends((await api("/api/options")).backends);
        renderAi();
      })),
      el("a", { href: b.site, target: "_blank", rel: "noopener noreferrer", textContent: t("打开官网") + " ↗", className: "small" })),
    el("div", { className: "muted small", textContent: t("装好并登录后，Acxon 会自动识别，不需要手动连接。AI 只会“提议”配音任务，由软件执行。") }),
    ...steps, last, ...extra,
    el("div", { className: "muted small", textContent: t(b.note || "命令来自各程序的官方文档，可能随版本变化，以官网为准。") }));
}

document.querySelectorAll("#langSeg button").forEach((choice) => {
  choice.classList.toggle("on", choice.dataset.lang === LANG);
  choice.onclick = () => { if (choice.dataset.lang !== LANG) { store.set("lang", choice.dataset.lang); location.reload(); } };
});
$("settingsClose").onclick = () => $("settings").close();
$("settingsBtn").onclick = guard(async () => {
  showBackends((await api("/api/options")).backends);
  renderAi();
  $("settings").showModal();
});
$("quit").onclick = guard(async () => {
  if (!confirm(t("退出 Acxon 并释放显存？"))) return;
  await api("/api/quit", { method: "POST" });
  toast(t("已退出，可以关闭窗口"));
});
start().catch((e) => toast(e.message));
