// WriteBetter 프론트엔드
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

const state = {
  config: null,
  type: null,          // 현재 글 유형 정의
  skillOrder: [],      // 스킬 id 순서
  selected: new Set(), // 선택된 스킬 id
  original: {},        // 다듬기 전 입력
  result: {},          // 다듬은 결과(사용자가 수정 가능)
};

const DRAFT_KEY = "writebetter.draft.v2";
const OLD_DRAFT_KEY = "writebetter.draft.v1";

// ───────── 공통 ─────────
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove("show"), 2200);
}

function setStatus(el, msg, kind = "") {
  el.textContent = msg;
  el.className = "status " + kind;
}

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({ error: `서버 응답 오류 (${res.status})` }));
  if (!res.ok) throw new Error(data.error || `요청 실패 (${res.status})`);
  return data;
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ───────── 초기화 ─────────
async function init() {
  try {
    state.config = await api("/api/config");
  } catch (e) {
    document.body.insertAdjacentHTML("afterbegin", `<p class="status error" style="padding:16px">설정을 불러오지 못했습니다: ${esc(e.message)}</p>`);
    return;
  }
  $("#modelBadge").textContent = `모델 · ${state.config.model}`;
  renderDriveBadge(state.config.drive);
  $("#folderName").textContent = state.config.drive.folder;

  state.skillOrder = state.config.skills.map(s => s.id);
  renderTypeTabs();

  const draft = loadDraft();
  const startType = state.config.types.find(t => t.id === draft.type) || state.config.types[0];
  selectType(startType.id);

  bindEvents();
}

function renderDriveBadge(d) {
  const b = $("#driveBadge");
  b.textContent = d.connected ? "Drive 연결됨" : (d.has_credentials_file ? "Drive 미연결" : "Drive 설정 필요");
  b.classList.toggle("on", d.connected);
  $("#connectBtn").textContent = d.connected ? "다른 계정으로 다시 연결" : "Google Drive 연결";
}

// ───────── STEP 1: 유형 / 폼 / 스킬 ─────────
function renderTypeTabs() {
  $("#typeTabs").innerHTML = state.config.types.map(t => `
    <button type="button" class="type-tab" role="tab" data-type="${esc(t.id)}" aria-selected="false">
      <span class="icon">${esc(t.icon || "•")}</span><b>${esc(t.label)}</b>
    </button>`).join("");
}

function selectType(id) {
  const draft = loadDraft();
  const typeDraft = draft.byType[id];
  state.type = state.config.types.find(t => t.id === id);
  $$(".type-tab").forEach(b => b.setAttribute("aria-selected", b.dataset.type === id));
  $("#typeDesc").textContent = state.type.description || "";

  $("#fields").innerHTML = state.type.fields.map(f => {
    const req = f.required ? ' <span class="req">*</span>' : "";
    const note = f.refine ? "" : " <small>(다듬지 않고 그대로 사용)</small>";
    const input = f.type === "textarea"
      ? `<textarea name="${esc(f.key)}" rows="${f.rows || 8}" placeholder="${esc(f.placeholder || "")}"></textarea>
         <div class="counter" data-for="${esc(f.key)}">0자</div>`
      : `<input type="text" name="${esc(f.key)}" placeholder="${esc(f.placeholder || "")}" />`;
    return `<div class="field"><label class="field-label">${esc(f.label)}${req}${note}</label>${input}</div>`;
  }).join("");

  // 이 유형의 초안이 있으면 초안 우선, 없으면 기본 스킬 선택
  if (typeDraft) {
    for (const [k, v] of Object.entries(typeDraft.fields || {})) {
      const el = $(`#fields [name="${CSS.escape(k)}"]`);
      if (el) el.value = v;
    }
    const skills = (typeDraft.skills || []).filter(s => state.skillOrder.includes(s));
    state.selected = new Set(skills);
    state.skillOrder = [...skills, ...state.skillOrder.filter(s => !skills.includes(s))];
    $("#tone").value = typeDraft.tone || "keep";
    $("#extra").value = typeDraft.extra || "";
  } else {
    state.selected = new Set((state.type.default_skills || []).filter(s => state.skillOrder.includes(s)));
  }
  updateCounters();
  renderSkills();
}

function renderSkills() {
  const byId = Object.fromEntries(state.config.skills.map(s => [s.id, s]));
  if (!state.skillOrder.length) {
    $("#skillList").innerHTML = `<li class="hint">설치된 스킬이 없습니다. skills/ 폴더를 확인해 주세요.</li>`;
    return;
  }
  let n = 0;
  $("#skillList").innerHTML = state.skillOrder.map((id, i) => {
    const s = byId[id];
    const on = state.selected.has(id);
    const stepNo = on ? `<span class="step-no">${++n}</span>` : "";
    return `
      <li class="skill ${on ? "on" : ""}" data-id="${esc(id)}">
        <input type="checkbox" ${on ? "checked" : ""} aria-label="${esc(s.label)} 사용" />
        <div title="${esc(s.description)}">
          <div class="name">${stepNo}${esc(s.label)}</div>
          <div class="sum">${esc(s.summary)}</div>
        </div>
        <div class="order">
          <button type="button" data-move="-1" ${i === 0 ? "disabled" : ""} aria-label="위로">▲</button>
          <button type="button" data-move="1" ${i === state.skillOrder.length - 1 ? "disabled" : ""} aria-label="아래로">▼</button>
        </div>
      </li>`;
  }).join("");
}

function updateCounters() {
  $$("#fields .counter").forEach(c => {
    const ta = $(`#fields [name="${CSS.escape(c.dataset.for)}"]`);
    c.textContent = `${ta.value.length.toLocaleString()}자`;
  });
}

function readForm() {
  const fields = {};
  state.type.fields.forEach(f => { fields[f.key] = $(`#fields [name="${CSS.escape(f.key)}"]`).value; });
  return fields;
}

function orderedSelectedSkills() {
  return state.skillOrder.filter(id => state.selected.has(id));
}

function saveDraft() {
  try {
    const draft = loadDraft();
    draft.type = state.type.id;
    draft.byType[state.type.id] = {
      fields: readForm(), skills: orderedSelectedSkills(),
      tone: $("#tone").value, extra: $("#extra").value,
    };
    localStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
  } catch { /* 저장 공간 없음: 무시 */ }
}
function loadDraft() {
  try {
    const d = JSON.parse(localStorage.getItem(DRAFT_KEY));
    if (d && d.byType) return d;
    const old = JSON.parse(localStorage.getItem(OLD_DRAFT_KEY));  // 예전 형식(유형 하나만 저장) 옮기기
    if (old && old.type) {
      const { type, ...rest } = old;
      return { type, byType: { [type]: rest } };
    }
  } catch { /* 깨진 초안: 무시 */ }
  return { type: null, byType: {} };
}

// ───────── 다듬기 실행 ─────────
async function runRefine(sourceFields, triggerBtn) {
  const skills = orderedSelectedSkills();
  const status = $("#runStatus");
  if (!skills.length) { setStatus(status, "스킬을 하나 이상 선택해 주세요.", "error"); toast("스킬을 선택해 주세요"); return; }

  const labels = skills.map(id => state.config.skills.find(s => s.id === id).label.split("·")[0].trim());
  triggerBtn.disabled = true;
  triggerBtn.classList.add("loading");
  const oldText = triggerBtn.textContent;
  triggerBtn.textContent = `다듬는 중… (${labels.join(" → ")})`;
  setStatus(status, "스킬이 많거나 글이 길면 1~2분 걸릴 수 있어요.");

  try {
    const data = await api("/api/refine", {
      type: state.type.id,
      fields: sourceFields,
      skills,
      tone: $("#tone").value,
      extra: $("#extra").value,
      include_references: $("#includeRefs").checked,
    });
    // 다듬지 않는 칸(예: 곡 제목)은 입력값 그대로 결과에 포함
    state.result = { ...sourceFields, ...data.fields };
    renderResult();
    renderNotes(data.steps);
    $("#step2").classList.remove("hidden");
    $("#step3").classList.remove("hidden");
    $("#saveTitle").value = state.result.title || firstLine(state.result) || "";
    setStatus(status, "완료! 아래에서 직접 수정할 수 있어요.", "ok");
    $("#step2").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    setStatus(status, e.message, "error");
    toast("다듬기에 실패했어요");
  } finally {
    triggerBtn.disabled = false;
    triggerBtn.classList.remove("loading");
    triggerBtn.textContent = oldText;
  }
}

function firstLine(fields) {
  const main = state.type.fields.find(f => f.type === "textarea");
  const text = (fields[main?.key] || "").split("\n").map(s => s.trim()).find(s => s && !/^\[.*\]$/.test(s));
  return (text || "").slice(0, 30);
}

// ───────── STEP 2: 결과 편집 ─────────
function renderResult() {
  $("#resultFields").innerHTML = state.type.fields.map(f => {
    const val = state.result[f.key] ?? "";
    const orig = state.original[f.key] ?? "";
    if (!val && !orig) return "";
    const rows = f.type === "textarea" ? (f.rows || 8) : 1;
    return `
      <div class="result-field">
        <label class="field-label">${esc(f.label)}</label>
        <div class="result-pair">
          <div class="original"><div class="pane-label">원문</div><textarea rows="${rows}" readonly>${esc(orig)}</textarea></div>
          <div class="edited"><div class="pane-label">다듬은 글 · 직접 수정 가능</div><textarea rows="${rows}" data-key="${esc(f.key)}">${esc(val)}</textarea></div>
        </div>
      </div>`;
  }).join("");
}

function renderNotes(steps) {
  $("#stepNotes").innerHTML = steps.map((s, i) => {
    const items = (s.notes || "").split("\n").map(l => l.replace(/^\s*[-*•]\s?/, "").trim()).filter(Boolean);
    return `<div class="note-step"><h4>${i + 1}. ${esc(s.label)}</h4>
      ${items.length ? `<ul>${items.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` : `<p class="hint">변경 요약 없음</p>`}</div>`;
  }).join("");
}

function composeDocument() {
  const r = state.result;
  const lines = [];
  const titleField = state.type.fields.find(f => f.key === "title");
  if (titleField && r.title) lines.push(r.title, "");
  state.type.fields.forEach(f => {
    if (f.key === "title" || !(r[f.key] || "").trim()) return;
    if (state.type.fields.filter(x => x.key !== "title").length > 1) lines.push(`■ ${f.label}`);
    lines.push(r[f.key].trim(), "");
  });
  return lines.join("\n").trim() + "\n";
}

// ───────── STEP 3: 저장 ─────────
async function connectDrive() {
  const btn = $("#connectBtn");
  btn.disabled = true;
  setStatus($("#saveStatus"), "이 PC의 브라우저에 구글 로그인 창이 열렸어요. 로그인하고 권한을 허용해 주세요…");
  try {
    const d = await api("/api/drive/connect", {});
    renderDriveBadge(d);
    setStatus($("#saveStatus"), "Google Drive가 연결됐어요.", "ok");
  } catch (e) {
    setStatus($("#saveStatus"), e.message, "error");
  } finally {
    btn.disabled = false;
  }
}

async function saveToDrive() {
  const btn = $("#saveBtn");
  btn.disabled = true;
  btn.classList.add("loading");
  setStatus($("#saveStatus"), "저장 중…");
  try {
    const info = await api("/api/save", {
      title: $("#saveTitle").value,
      type_label: state.type.label,
      format: $("#saveFormat").value,
      content: composeDocument(),
    });
    $("#saveStatus").className = "status ok";
    $("#saveStatus").innerHTML = info.link
      ? `저장 완료: <a href="${esc(info.link)}" target="_blank" rel="noopener">${esc(info.name)}</a>`
      : `저장 완료: ${esc(info.name)}`;
    toast("Drive에 저장했어요");
  } catch (e) {
    setStatus($("#saveStatus"), e.message, "error");
    if (/연결/.test(e.message)) renderDriveBadge({ connected: false, has_credentials_file: true });
  } finally {
    btn.disabled = false;
    btn.classList.remove("loading");
  }
}

// ───────── 글 작성 초기화 ─────────
function resetAll() {
  const hasText = Object.values(readForm()).some(v => v.trim()) || $("#extra").value.trim() || Object.keys(state.result).length;
  if (hasText && !confirm("입력한 글과 다듬은 결과를 모두 지우고 처음부터 시작할까요?\n(되돌릴 수 없어요)")) return;

  try { localStorage.removeItem(DRAFT_KEY); localStorage.removeItem(OLD_DRAFT_KEY); } catch { /* 무시 */ }
  state.original = {};
  state.result = {};
  state.skillOrder = state.config.skills.map(s => s.id);

  $("#tone").value = "keep";
  $("#extra").value = "";
  $("#includeRefs").checked = false;
  selectType(state.type.id);   // 초안을 지웠으니 빈 칸 + 기본 스킬로 다시 그림

  $("#resultFields").innerHTML = "";
  $("#stepNotes").innerHTML = "";
  $("#showOriginal").checked = false;
  $("#resultFields").classList.remove("show-original");
  $("#saveTitle").value = "";
  $("#step2").classList.add("hidden");
  $("#step3").classList.add("hidden");
  setStatus($("#runStatus"), "");
  setStatus($("#saveStatus"), "");

  $("main").scrollTo({ top: 0, behavior: "smooth" });
  toast("글 작성을 초기화했어요");
}

// ───────── 왼쪽 검색 브라우저 ─────────
const BROWSER_KEY = "writebetter.browser.v1";
const ENGINES = {
  google:    { home: "https://www.google.com/webhp?igu=1&hl=ko", search: q => `https://www.google.com/search?igu=1&hl=ko&q=${q}` },
  naver:     { home: "https://m.search.naver.com/", search: q => `https://m.search.naver.com/search.naver?query=${q}` },
  stdict:    { home: "https://stdict.korean.go.kr/main/main.do", search: q => `https://stdict.korean.go.kr/search/searchResult.do?searchKeyword=${q}` },
  naverdict: { home: "https://ko.dict.naver.com/", search: q => `https://ko.dict.naver.com/#/search?query=${q}` },
  wiki:      { home: "https://ko.wikipedia.org/", search: q => `https://ko.wikipedia.org/w/index.php?search=${q}` },
};
const browser = { url: "", seq: 0, hostOk: new Map() };

function loadBrowserPrefs() {
  try { return JSON.parse(localStorage.getItem(BROWSER_KEY)) || {}; } catch { return {}; }
}
function saveBrowserPrefs(patch) {
  try { localStorage.setItem(BROWSER_KEY, JSON.stringify({ ...loadBrowserPrefs(), ...patch })); } catch { /* 무시 */ }
}

async function canEmbed(url) {
  let host;
  try { host = new URL(url).host; } catch { return false; }
  if (browser.hostOk.has(host)) return browser.hostOk.get(host);
  let ok = true;
  try {
    ok = (await api(`/api/frame-check?url=${encodeURIComponent(url)}`)).embeddable !== false;
  } catch { /* 확인 실패: 일단 띄워 봄 */ }
  browser.hostOk.set(host, ok);
  return ok;
}

function blockedPage(url) {
  return `<!doctype html><meta charset="utf-8"><style>
    body{font-family:Pretendard,system-ui,sans-serif;color:#333;display:grid;place-items:center;height:96vh;margin:0;text-align:center}
    a{display:inline-block;margin-top:14px;padding:10px 18px;border-radius:8px;background:#2f5d50;color:#fff;text-decoration:none;font-weight:600}
    small{color:#888;word-break:break-all}</style>
    <div><p><b>이 사이트는 화면 안에서 열 수 없게 막혀 있어요.</b></p>
    <small>${esc(url)}</small><br>
    <a href="${esc(url)}" target="_blank" rel="noopener">새 창에서 열기 ↗</a></div>`;
}

async function browse(url) {
  const seq = ++browser.seq;
  browser.url = url;
  $("#browserUrl").textContent = url;
  $("#browserUrl").title = url;
  const frame = $("#browserFrame");
  const ok = await canEmbed(url);
  if (seq !== browser.seq) return;  // 그 사이 다른 검색을 했으면 무시
  if (ok) {
    frame.removeAttribute("srcdoc");
    frame.src = url;
  } else {
    frame.removeAttribute("src");
    frame.srcdoc = blockedPage(url);
  }
}

function browserSearch(q) {
  q = q.trim();
  const eng = ENGINES[$("#engine").value] || ENGINES.google;
  if (!q) return browse(eng.home);
  if (/^https?:\/\//i.test(q)) return browse(q);
  if (/^[\w-]+(\.[\w-]+)+(\/\S*)?$/.test(q)) return browse("https://" + q);  // naver.com 같은 주소
  browse(eng.search(encodeURIComponent(q)));
}

function setBrowserVisible(on) {
  $("#split").classList.toggle("no-browser", !on);
  const t = $("#browserToggle");
  t.setAttribute("aria-pressed", on);
  t.textContent = on ? "🔍 검색 창 숨기기" : "🔍 검색 창 열기";
  if (on && !browser.url) browserSearch("");
  saveBrowserPrefs({ visible: on });
}

function initBrowser() {
  const prefs = loadBrowserPrefs();
  if (prefs.engine && ENGINES[prefs.engine]) $("#engine").value = prefs.engine;
  if (prefs.width) $("#browserPane").style.setProperty("--browser-w", prefs.width);
  setBrowserVisible(prefs.visible !== false);

  $("#browserToggle").addEventListener("click", () =>
    setBrowserVisible($("#split").classList.contains("no-browser")));

  $("#browserForm").addEventListener("submit", e => {
    e.preventDefault();
    browserSearch($("#browserQuery").value);
  });
  $("#engine").addEventListener("change", () => {
    saveBrowserPrefs({ engine: $("#engine").value });
    browserSearch($("#browserQuery").value);
  });
  $("#browserHome").addEventListener("click", () => browse((ENGINES[$("#engine").value] || ENGINES.google).home));
  $("#browserReload").addEventListener("click", () => browse(browser.url));
  $("#browserPop").addEventListener("click", () => browser.url && window.open(browser.url, "_blank", "noopener"));

  // 가운데 막대를 끌어서 너비 조절
  const pane = $("#browserPane"), bar = $("#resizer");
  bar.addEventListener("pointerdown", e => {
    e.preventDefault();
    bar.setPointerCapture(e.pointerId);
    bar.classList.add("dragging");
    document.body.classList.add("resizing");
    const total = $("#split").getBoundingClientRect().width;
    const move = ev => {
      const pct = Math.min(75, Math.max(20, (ev.clientX / total) * 100));
      pane.style.setProperty("--browser-w", pct.toFixed(1) + "%");
    };
    const up = () => {
      bar.removeEventListener("pointermove", move);
      bar.removeEventListener("pointerup", up);
      bar.classList.remove("dragging");
      document.body.classList.remove("resizing");
      saveBrowserPrefs({ width: pane.style.getPropertyValue("--browser-w") });
    };
    bar.addEventListener("pointermove", move);
    bar.addEventListener("pointerup", up);
  });
}

// ───────── 이벤트 ─────────
function bindEvents() {
  $("#typeTabs").addEventListener("click", e => {
    const b = e.target.closest(".type-tab");
    if (!b || b.dataset.type === state.type.id) return;
    saveDraft();
    selectType(b.dataset.type);
  });

  $("#fields").addEventListener("input", () => { updateCounters(); saveDraft(); });
  $("#tone").addEventListener("change", saveDraft);
  $("#extra").addEventListener("input", saveDraft);

  $("#skillList").addEventListener("click", e => {
    const li = e.target.closest(".skill");
    if (!li) return;
    const id = li.dataset.id;
    const mv = e.target.closest("[data-move]");
    if (mv) {
      const i = state.skillOrder.indexOf(id), j = i + Number(mv.dataset.move);
      [state.skillOrder[i], state.skillOrder[j]] = [state.skillOrder[j], state.skillOrder[i]];
    } else {
      state.selected.has(id) ? state.selected.delete(id) : state.selected.add(id);
    }
    renderSkills();
    saveDraft();
  });

  $("#runBtn").addEventListener("click", () => {
    const fields = readForm();
    const missing = state.type.fields.find(f => f.required && !fields[f.key].trim());
    if (missing) { setStatus($("#runStatus"), `'${missing.label}' 칸을 입력해 주세요.`, "error"); return; }
    state.original = { ...fields };
    runRefine(fields, $("#runBtn"));
  });

  $("#resultFields").addEventListener("input", e => {
    const k = e.target.dataset.key;
    if (k) state.result[k] = e.target.value;
  });

  $("#rerunBtn").addEventListener("click", () => {
    state.original = { ...state.result };
    runRefine({ ...state.result }, $("#rerunBtn"));
  });

  $("#backBtn").addEventListener("click", () => $("#step1").scrollIntoView({ behavior: "smooth" }));
  $("#resetBtn").addEventListener("click", resetAll);

  $("#showOriginal").addEventListener("change", e =>
    $("#resultFields").classList.toggle("show-original", e.target.checked));

  $("#copyBtn").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(composeDocument());
      toast("클립보드에 복사했어요");
    } catch {
      toast("복사하지 못했어요. 글을 직접 선택해 복사해 주세요");
    }
  });

  $("#downloadBtn").addEventListener("click", () => {
    const blob = new Blob([composeDocument()], { type: "text/plain;charset=utf-8" });
    const a = Object.assign(document.createElement("a"), {
      href: URL.createObjectURL(blob),
      download: `${($("#saveTitle").value || "writebetter").replace(/[\\/:*?"<>|]/g, " ")}.txt`,
    });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });

  $("#connectBtn").addEventListener("click", connectDrive);
  $("#saveBtn").addEventListener("click", saveToDrive);
}

initBrowser();
init();
