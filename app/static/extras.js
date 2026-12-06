"use strict";
// Script dubbing, merged export, system monitor. Uses the helpers defined in app.js.

// ---- script ---------------------------------------------------------
const LINE = /^\s*([^：:（(]{1,16}?)\s*(?:[（(]([^）)]{1,40})[）)])?\s*[：:]\s*(.+)$/;
let scriptJobs = [];

function parseScript() {
  return $("scriptText").value.split("\n").map((raw) => raw.trim()).filter(Boolean).map((raw) => {
    const m = raw.match(LINE);
    const [role, mood, text] = m ? [m[1].trim(), (m[2] || "").trim(), m[3].trim()] : [t("旁白"), "", raw];
    // an emotion may be written in either language
    const known = Object.entries(S.emotionNames || {}).find(([, names]) => names.some((n) => n.toLowerCase() === mood.toLowerCase()));
    return { role, text, emotion: known ? known[0] : "natural", instruction: mood && !known ? mood : "" };
  });
}

const castMap = () => { try { return JSON.parse(store.get("cast") || "{}"); } catch { return {}; } };

function renderCast() {
  const lines = parseScript();
  const roles = [...new Set(lines.map((l) => l.role))];
  const saved = castMap();
  $("cast").replaceChildren(...roles.map((role, i) => {
    const fallback = (S.voices[i % Math.max(S.voices.length, 1)] || {}).id || "";
    const value = S.voices.some((v) => v.id === saved[role]) ? saved[role] : fallback;
    const choice = select(S.voices.map((v) => [v.id, t(v.name)]), value);
    choice.dataset.role = role;
    choice.onchange = () => store.set("cast", JSON.stringify({ ...castMap(), [role]: choice.value }));
    return el("label", { className: "row small" }, el("span", { className: "role", textContent: role }), choice);
  }));
  $("scriptInfo").textContent = lines.length ? t("{lines} 句 · {roles} 个角色", { lines: lines.length, roles: roles.length }) : "";
}

$("scriptText").value = store.get("script");
$("scriptText").oninput = () => { store.set("script", $("scriptText").value); renderCast(); };

$("runScript").onclick = guard(async () => {
  const lines = parseScript();
  if (!lines.length) throw new Error(t("请先写剧本"));
  if (lines.length > 60) throw new Error(t("一次最多 60 句"));
  const voices = Object.fromEntries([...document.querySelectorAll("#cast select")].map((s) => [s.dataset.role, s.value]));
  $("runScript").disabled = true;
  try {
    scriptJobs = [];
    for (const l of lines) {
      const job = await submit({ voice_id: voices[l.role], text: l.text, emotion: l.emotion, instruction: l.instruction,
        source: "script", speed: Number($("speed").value) });
      scriptJobs.push(job.id);
    }
    store.set("scriptJobs", JSON.stringify(scriptJobs));
    renderQueue();
    toast(t("已排队 {n} 句。完成后到“作品”里点“选本次剧本”合并。", { n: lines.length }));
  } finally { $("runScript").disabled = false; }
});

// ---- export ---------------------------------------------------------
$("pickNone").onclick = () => pick([]);
$("pickApproved").onclick = () => pick(S.outputs.filter((o) => o.status === "已通过" && (!project() || o.project === project())).map((o) => o.id).reverse());
$("pickScript").onclick = () => {
  let jobs = scriptJobs;
  if (!jobs.length) { try { jobs = JSON.parse(store.get("scriptJobs") || "[]"); } catch { jobs = []; } }
  const ids = jobs.map((jobId) => {
    const takes = S.outputs.filter((o) => o.job_id === jobId);
    return (takes.find((o) => o.status === "已通过") || takes[takes.length - 1] || {}).id;
  });
  if (!ids.some(Boolean)) return toast(t("还没有本次剧本的配音"));
  if (ids.some((id) => !id)) toast(t("有些句子还没生成完，已跳过"));
  pick(ids.filter(Boolean));
};
$("musicDb").oninput = () => { $("musicDbValue").textContent = `${$("musicDb").value} dB`; };
$("openExports").onclick = guard(() => api("/api/open-exports", { method: "POST" }));

$("doExport").onclick = guard(async () => {
  if (!S.picked.length) throw new Error(t("请先勾选要合并的配音"));
  const form = new FormData();
  form.append("ids", S.picked.join(","));
  form.append("gap", $("gap").value || "0.5");
  form.append("title", project() || "Acxon");
  form.append("music_db", $("musicDb").value);
  if ($("music").files[0]) form.append("music", $("music").files[0]);
  $("doExport").disabled = true;
  try {
    const result = await api("/api/export", { method: "POST", form });
    const link = (f) => `/media/export/${encodeURIComponent(f)}`;
    const label = (f) => f.endsWith(".srt") ? t("字幕 SRT") : f.endsWith("_mix.wav") ? t("混音 WAV") : f.endsWith(".wav") ? t("纯人声 WAV") : "MP3";
    $("exportResult").replaceChildren(
      el("div", { className: "small", textContent: t("{lines} 句 · {seconds} 秒", { lines: result.lines, seconds: result.seconds }) }),
      el("audio", { controls: true, src: link(result.files.find((f) => f.endsWith(".mp3"))) }),
      el("div", { className: "row small" }, ...result.files.map((f) => el("a", { href: link(f), download: f, textContent: label(f) }))));
  } finally { $("doExport").disabled = false; }
});

// ---- manual tab and voice list helpers ------------------------------
$("speed").oninput = () => { $("speedValue").textContent = `${Number($("speed").value).toFixed(2)}×`; };
$("line").oninput = () => {
  const n = $("line").value.trim().length;
  $("lineInfo").textContent = n ? t("{n} 字符", { n }) : "";
};
$("line").onkeydown = (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); $("generate").click(); } };
$("voiceSearch").oninput = () => renderVoices();
$("voiceGender").onchange = () => renderVoices();
document.querySelector('nav [data-tab="script"]').addEventListener("click", renderCast);

// ---- system monitor -------------------------------------------------
const CORNERS = ["br", "bl", "tl", "tr"];
let monitorTimer;

function bar(label, percent, text) {
  const fill = el("i", { className: percent >= 90 ? "hot" : "" });
  fill.style.width = `${percent || 0}%`;
  return el("div", { className: "meter" }, el("div", { className: "row small" }, el("span", { className: "muted", textContent: label }),
    el("span", { className: "grow" }), el("span", { textContent: text })), el("div", { className: "track" }, fill));
}

async function tick() {
  clearTimeout(monitorTimer);
  if ($("monitor").hidden) return;
  try {
    const d = await api("/api/monitor");
    const rows = [bar("CPU", d.cpu, d.cpu === null ? "…" : `${d.cpu}%`), bar(t("内存"), d.ram.percent, `${d.ram.used} / ${d.ram.total} GB`)];
    if (d.gpu) {
      rows.push(bar(t("显卡"), d.gpu.percent, `${d.gpu.percent}% · ${d.gpu.temp}°C · ${d.gpu.power}W`));
      rows.push(bar(t("显存"), Math.round((100 * d.gpu.used) / d.gpu.total), `${d.gpu.used} / ${d.gpu.total} GB`));
    }
    d.disks.forEach((k) => rows.push(bar(t("{name} 盘", { name: k.name }), k.percent, t("剩 {n} GB", { n: k.free }))));
    $("monBars").replaceChildren(...rows);
  } catch { $("monBars").replaceChildren(el("div", { className: "muted small", textContent: t("读取不到") })); }
  clearTimeout(monitorTimer);
  monitorTimer = setTimeout(tick, 2000);
}

function showMonitor(on) {
  $("monitor").hidden = !on;
  $("monitorToggle").classList.toggle("on", on);
  store.set("monitor", on ? "1" : "0");
  if (on) tick();
}

function setCorner(corner) {
  $("monitor").className = CORNERS.includes(corner) ? corner : "br";
  store.set("corner", $("monitor").className);
}

$("monitorToggle").onclick = () => showMonitor($("monitor").hidden);
$("monClose").onclick = () => showMonitor(false);
$("monCorner").onclick = () => setCorner(CORNERS[(CORNERS.indexOf($("monitor").className) + 1) % 4]);
$("monDetail").onclick = guard(async () => {
  if ($("monProcs").childElementCount) return $("monProcs").replaceChildren();
  $("monProcs").replaceChildren(el("div", { className: "muted", textContent: t("读取中…") }));
  const rows = await api("/api/monitor/processes");
  $("monProcs").replaceChildren(...(rows.length ? rows.map((p) => el("div", { className: "row" },
    el("span", { textContent: p.name }), el("span", { className: "grow" }),
    el("span", { className: "muted", textContent: t("显存 {vram} · 内存 {ram} GB", { vram: p.vram, ram: p.ram }) })))
    : [el("div", { className: "muted", textContent: t("读取不到") })]));
});
$("overlay").onclick = guard(async () => {
  await api("/api/overlay", { method: "POST" });
  toast(t("桌面监视已打开：拖动可移动，双击换角，右键关闭"));
});

setCorner(store.get("corner"));
showMonitor(store.get("monitor") === "1");
