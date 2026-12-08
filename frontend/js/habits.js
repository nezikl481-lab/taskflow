"use strict";
/* Habits: daily check-ins, streaks and an activity map (like GitHub's contribution graph). */

// "today" in the user's own time zone, sent to the API so the server agrees on the date
const localISO = (d = new Date()) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const daysAgo = n => { const d = new Date(); d.setDate(d.getDate() - n); return d; };
const WEEKS = 18;

async function loadHabits() {
  const today = localISO();
  const habits = await Api.get(`/api/habits?today=${today}`);
  const done = habits.filter(h => h.done_today).length;
  $("#habitSummary").textContent = habits.length
    ? `Today: ${done} of ${habits.length} done${done === habits.length ? " 🎉" : ""}`
    : "Add your first habit — small and daily works best.";

  $("#habitList").innerHTML = habits.map(h => habitCard(h)).join("") ||
    `<p class="empty">No habits yet.</p>`;

  // activity maps are loaded per habit (one small request each)
  for (const h of habits) {
    const hist = await Api.get(`/api/habits/${h.id}/history?weeks=${WEEKS}&today=${today}`);
    drawHeatmap(h, new Set(hist.days));
  }
}
window.loadHabits = loadHabits;

function habitCard(h) {
  const week = h.last_7.map((on, i) => {
    const d = daysAgo(6 - i);
    const label = d.toLocaleDateString("en-GB", { weekday: "short" }).slice(0, 2);
    return `<button type="button" class="day ${on ? "on" : ""}" data-toggle="${h.id}" data-day="${localISO(d)}"
              title="${d.toLocaleDateString("en-GB")}" aria-pressed="${on}"><small>${label}</small></button>`;
  }).join("");
  return `<article class="habit" style="--c:${esc(h.color)}" data-id="${h.id}">
    <header>
      <span class="emoji">${esc(h.emoji)}</span>
      <div class="h-title"><h3>${esc(h.name)}</h3>
        <span class="muted">🔥 ${h.current_streak} day${h.current_streak === 1 ? "" : "s"} · best ${h.best_streak} · ${Math.round(h.rate_30 * 100)}% in 30 days</span></div>
      <button type="button" class="x" data-del="${h.id}" aria-label="Delete habit">×</button>
    </header>
    <div class="week">${week}</div>
    <button type="button" class="btn ${h.done_today ? "ghost" : "primary"} wide done-btn" data-toggle="${h.id}" data-day="${localISO()}">
      ${h.done_today ? "✓ Done today — undo" : "Mark today as done"}</button>
    <div class="heat" id="heat-${h.id}" aria-label="Activity in the last ${WEEKS} weeks"></div>
  </article>`;
}

// columns = weeks, rows = Monday..Sunday; each cell is one day
function drawHeatmap(h, days) {
  const box = document.getElementById(`heat-${h.id}`);
  if (!box) return;
  const end = new Date();
  const start = new Date(); start.setDate(end.getDate() - WEEKS * 7 + 1);
  start.setDate(start.getDate() - ((start.getDay() + 6) % 7));        // back to Monday
  let cells = "";
  for (let d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
    const iso = localISO(d);
    cells += `<i class="${days.has(iso) ? "on" : ""}" title="${iso}"></i>`;
  }
  box.innerHTML = cells;
}

$("#habitList").addEventListener("click", async e => {
  const t = e.target.closest("[data-toggle]");
  if (t) {
    t.disabled = true;
    await Api.post(`/api/habits/${t.dataset.toggle}/toggle?day=${t.dataset.day}&today=${localISO()}`);
    if (t.classList.contains("done-btn") && !t.classList.contains("ghost")) celebrate(t);
    return loadHabits();
  }
  const del = e.target.closest("[data-del]");
  if (del && confirm("Delete this habit and its history?")) {
    await Api.del(`/api/habits/${del.dataset.del}`);
    loadHabits();
  }
});

$("#habitForm").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target;
  if (!f.reportValidity()) return;
  await Api.post("/api/habits", { name: f.name.value.trim(), emoji: f.emoji.value, color: f.color.value });
  f.name.value = "";
  loadHabits();
});

// a tiny burst of confetti when a habit is completed
function celebrate(el) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const r = el.getBoundingClientRect();
  for (let i = 0; i < 18; i++) {
    const s = document.createElement("span");
    s.className = "confetti";
    s.textContent = ["🔥", "✨", "🎉"][i % 3];
    s.style.left = `${r.left + r.width / 2}px`;
    s.style.top = `${r.top}px`;
    s.style.setProperty("--dx", `${(Math.random() - .5) * 220}px`);
    s.style.setProperty("--dy", `${-60 - Math.random() * 120}px`);
    document.body.appendChild(s);
    setTimeout(() => s.remove(), 900);
  }
}
