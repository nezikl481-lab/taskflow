"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const PRIORITY_COLOR = { high: "var(--high)", medium: "var(--medium)", low: "var(--low)" };
const state = { tasks: [], editing: null, q: "", priority: "", sort: "created" };

/* ================= auth ================= */
let mode = "login";

function showAuth() {
  $("#appView").hidden = true;
  $("#authView").hidden = false;
}

async function showApp() {
  try {
    const user = await Api.get("/api/auth/me");
    window.currentUser = user;
    $("#userName").textContent = user.name;
    window.renderProfile?.(user);          // avatar + account page (account.js)
    $("#authView").hidden = true;
    $("#appView").hidden = false;
    await refresh();
  } catch {
    showAuth();
  }
}

$(".switch").addEventListener("click", e => {
  const btn = e.target.closest("[data-mode]");
  if (!btn) return;
  mode = btn.dataset.mode;
  $$(".switch button").forEach(b => b.setAttribute("aria-selected", b === btn));
  $("#nameField").hidden = mode !== "register";
  $("#authForm").name.required = mode === "register";
  $("#authForm").password.autocomplete = mode === "register" ? "new-password" : "current-password";
  $("#authBtn").textContent = mode === "register" ? "Create account" : "Log in";
  $("#authMsg").textContent = "";
});

async function authenticate(body) {
  const btn = $("#authBtn");
  btn.disabled = true;
  $("#authMsg").textContent = "";
  try {
    const res = await Api.post(`/api/auth/${mode}`, body);
    Api.token = res.token;
    $("#authForm").reset();
    await showApp();
  } catch (e) {
    $("#authMsg").textContent = e.message;
  } finally {
    btn.disabled = false;
  }
}

$("#authForm").addEventListener("submit", e => {
  e.preventDefault();
  const f = e.target;
  if (!f.reportValidity()) return;
  const body = { email: f.email.value.trim(), password: f.password.value };
  if (mode === "register") body.name = f.name.value.trim();
  authenticate(body);
});

$("#demoBtn").addEventListener("click", () => {
  mode = "login";
  authenticate({ email: "demo@taskflow.dev", password: "demo1234" });
});

$("#logoutBtn").addEventListener("click", async () => {
  await Api.post("/api/auth/logout").catch(() => {});
  Api.token = null;
  showAuth();
});

window.addEventListener("logged-out", showAuth);

/* ================= board ================= */
async function refresh() {
  const params = new URLSearchParams({ sort: state.sort });
  if (state.q) params.set("q", state.q);
  if (state.priority) params.set("priority", state.priority);
  const [tasks, stats] = await Promise.all([Api.get(`/api/tasks?${params}`), Api.get("/api/tasks/stats")]);
  state.tasks = tasks;
  renderBoard();
  renderStats(stats);
}

function formatDate(iso) {
  return new Date(`${iso}T12:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

function taskCard(t) {
  return `<article class="task ${t.status}" draggable="true" data-id="${t.id}" style="--p:${PRIORITY_COLOR[t.priority]}" tabindex="0"
      aria-label="${esc(t.title)}, priority ${t.priority}">
    <h3>${esc(t.title)}</h3>
    ${t.description ? `<p>${esc(t.description)}</p>` : ""}
    <div class="meta">
      <span class="tag">${t.priority}</span>
      ${t.due_date ? `<span class="tag ${t.overdue ? "late" : ""}">${t.overdue ? "Overdue · " : "Due "}${formatDate(t.due_date)}</span>` : ""}
    </div>
  </article>`;
}

function renderBoard() {
  for (const column of $$(".column")) {
    const status = column.dataset.status;
    const items = state.tasks.filter(t => t.status === status);
    $(".list", column).innerHTML = items.map(taskCard).join("") || `<p class="empty">Nothing here</p>`;
    $(".count", column).textContent = items.length;
  }
}

function renderStats(s) {
  const cards = [
    ["Total", s.total], ["To do", s.todo], ["In progress", s.in_progress],
    ["Done this week", s.done_last_7_days], ["Overdue", s.overdue, s.overdue ? "warn" : ""],
  ];
  $("#stats").innerHTML = cards.map(([label, n, cls = ""]) => `<div class="stat ${cls}"><b>${n}</b><span>${label}</span></div>`).join("");
}

/* filters, with a short delay for typing */
let searchTimer;
$("#search").addEventListener("input", e => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => { state.q = e.target.value.trim(); refresh(); }, 300);
});
$("#priorityFilter").addEventListener("change", e => { state.priority = e.target.value; refresh(); });
$("#sort").addEventListener("change", e => { state.sort = e.target.value; refresh(); });

/* ================= drag & drop ================= */
let draggedId = null;

document.addEventListener("dragstart", e => {
  const card = e.target.closest(".task");
  if (!card) return;
  draggedId = Number(card.dataset.id);
  card.classList.add("dragging");
  e.dataTransfer.effectAllowed = "move";
});
document.addEventListener("dragend", e => {
  e.target.closest(".task")?.classList.remove("dragging");
  $$(".list.over").forEach(l => l.classList.remove("over"));
});

for (const list of $$(".list")) {
  list.addEventListener("dragover", e => { e.preventDefault(); list.classList.add("over"); }); // allow drop
  list.addEventListener("dragleave", () => list.classList.remove("over"));
  list.addEventListener("drop", async e => {
    e.preventDefault();
    list.classList.remove("over");
    const task = state.tasks.find(t => t.id === draggedId);
    const status = list.dataset.drop;
    if (!task || task.status === status) return;

    // optimistic update: move the card now, roll back if the server says no
    const previous = task.status;
    task.status = status;
    renderBoard();
    try {
      await Api.patch(`/api/tasks/${task.id}`, { status });
      refresh();
    } catch (err) {
      task.status = previous;
      renderBoard();
      alert(err.message);
    }
  });
}

/* ================= create / edit dialog ================= */
const dialog = $("#taskDialog"), form = $("#taskForm");

function openDialog(task = null) {
  state.editing = task;
  form.reset();
  $("#taskMsg").textContent = "";
  $("#dialogTitle").textContent = task ? "Edit task" : "New task";
  $("#deleteBtn").hidden = !task;
  if (task) {
    form.title.value = task.title;
    form.description.value = task.description;
    form.status.value = task.status;
    form.priority.value = task.priority;
    form.due_date.value = task.due_date || "";
  }
  dialog.showModal();
  form.title.focus();
}

$("#addBtn").addEventListener("click", () => openDialog());
$("#cancelBtn").addEventListener("click", () => dialog.close());

// click or Enter on a card opens it
$(".board").addEventListener("click", e => {
  const card = e.target.closest(".task");
  if (card) openDialog(state.tasks.find(t => t.id === Number(card.dataset.id)));
});
$(".board").addEventListener("keydown", e => {
  if (e.key === "Enter" && e.target.classList.contains("task")) e.target.click();
});

form.addEventListener("submit", async e => {
  e.preventDefault();
  if (!form.reportValidity()) return;
  const body = {
    title: form.title.value.trim(),
    description: form.description.value.trim(),
    status: form.status.value,
    priority: form.priority.value,
    due_date: form.due_date.value || null,
  };
  try {
    if (state.editing) await Api.patch(`/api/tasks/${state.editing.id}`, body);
    else await Api.post("/api/tasks", body);
    dialog.close();
    refresh();
  } catch (err) {
    $("#taskMsg").textContent = err.message;
  }
});

$("#deleteBtn").addEventListener("click", async () => {
  if (!state.editing || !confirm(`Delete "${state.editing.title}"?`)) return;
  await Api.del(`/api/tasks/${state.editing.id}`);
  dialog.close();
  refresh();
});

/* ================= views (Board / Habits / Account) ================= */
function showView(view) {
  $$(".views [data-view]").forEach(b => b.setAttribute("aria-selected", b.dataset.view === view));
  $$("#appView [data-pane]").forEach(p => (p.hidden = p.dataset.pane !== view));
  if (view === "habits") window.loadHabits?.();
  try { sessionStorage.setItem("tf-view", view); } catch { /* ignore */ }
}
$(".views").addEventListener("click", e => { const b = e.target.closest("[data-view]"); if (b) showView(b.dataset.view); });
$("#meBtn").addEventListener("click", () => showView("account"));

/* ================= dark / light theme ================= */
function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  $("#themeBtn").textContent = theme === "dark" ? "☀️" : "🌙";
  try { localStorage.setItem("tf-theme", theme); } catch { /* ignore */ }
}
$("#themeBtn").addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
setTheme(document.documentElement.dataset.theme || "light");

/* ================= start ================= */
// wait until habits.js and account.js are loaded too
document.addEventListener("DOMContentLoaded", async () => {
  if (!Api.token) return showAuth();
  await showApp();
  let view = "board";
  try { view = sessionStorage.getItem("tf-view") || "board"; } catch { /* ignore */ }
  showView(view);
});
