const tokenInput = document.querySelector("#token");
const status = document.querySelector("#status");
const sessions = document.querySelector("#sessions");
const summary = document.querySelector("#summary");
let token = "";

document.querySelector("#connect").addEventListener("click", async () => {
  token = tokenInput.value.trim();
  tokenInput.value = "";
  await loadSessions();
});

document.querySelector("#lock").addEventListener("click", () => {
  token = "";
  sessions.replaceChildren();
  summary.hidden = true;
  status.textContent = "Review locked.";
});

async function loadSessions() {
  status.textContent = "Loading authorized sessions…";
  const response = await fetch("/v1/history", {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    token = "";
    status.textContent = "Access denied. Check the credential and assigned sessions.";
    return;
  }
  const records = await response.json();
  status.textContent = records.length ? `${records.length} sessions available for review.` : "No sessions have been shared with this reviewer.";
  summary.hidden = false;
  summary.innerHTML = `<span>Sessions <strong>${records.length}</strong></span><span>Repetitions <strong>${records.reduce((sum, item) => sum + item.summary.repetitions, 0)}</strong></span>`;
  sessions.replaceChildren(...records.map(sessionCard));
}

function sessionCard(record) {
  const card = document.createElement("article");
  card.className = "session";
  const item = record.summary;
  card.innerHTML = `<p class="meta">${escapeText(item.exercise_id)} · ${escapeText(item.session_id)}</p><h2>${item.sets} sets</h2><div class="metric">${item.repetitions} reps</div><p class="meta">${item.duration_ms ?? 0} ms · observations only</p>`;
  return card;
}

function escapeText(value) {
  const node = document.createElement("span");
  node.textContent = String(value);
  return node.innerHTML;
}
