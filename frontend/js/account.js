"use strict";
/* Account: profile photo, password change, data export and account deletion. */

const initials = name => name.split(/\s+/).map(w => w[0]).join("").slice(0, 2).toUpperCase();
let avatarUrl = null;

// The photo needs the login token, so it can't be a plain <img src="/api/...">.
// We download it with fetch and show it through a temporary object URL.
async function renderProfile(user) {
  $("#accName").textContent = user.name;
  $("#accEmail").textContent = user.email;
  if (avatarUrl) URL.revokeObjectURL(avatarUrl);
  avatarUrl = null;
  if (user.avatar_version > 0) {
    const blob = await Api.blob(`/api/account/avatar?v=${user.avatar_version}`);
    if (blob) avatarUrl = URL.createObjectURL(blob);
  }
  for (const el of [$("#topAvatar"), $("#bigAvatar")]) {
    el.style.backgroundImage = avatarUrl ? `url(${avatarUrl})` : "";
    el.textContent = avatarUrl ? "" : initials(user.name);
  }
  $("#avatarRemove").hidden = !avatarUrl;
}
window.renderProfile = renderProfile;

function msg(id, text, ok = false) {
  const el = $(id);
  el.className = ok ? "msg ok" : "msg";
  el.textContent = text;
}

$("#avatarInput").addEventListener("change", async e => {
  const file = e.target.files[0];
  if (!file) return;
  if (file.size > 3 * 1024 * 1024) return msg("#avatarMsg", "The image is larger than 3 MB.");
  const form = new FormData();
  form.append("file", file);
  try {
    msg("#avatarMsg", "Uploading…", true);
    const user = await Api.upload("/api/account/avatar", form);
    window.currentUser = user;
    await renderProfile(user);
    msg("#avatarMsg", "Photo updated.", true);
  } catch (err) {
    msg("#avatarMsg", err.message);
  } finally {
    e.target.value = "";
  }
});

$("#avatarRemove").addEventListener("click", async () => {
  const user = await Api.del("/api/account/avatar");
  window.currentUser = user;
  renderProfile(user);
});

$("#pwForm").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target;
  if (!f.reportValidity()) return;
  try {
    await Api.post("/api/account/password", { current_password: f.current_password.value, new_password: f.new_password.value });
    // the server logged out every device, including this one: log in again with the new password
    const res = await Api.post("/api/auth/login", { email: window.currentUser.email, password: f.new_password.value });
    Api.token = res.token;
    f.reset();
    msg("#pwMsg", "Password changed. Other devices were logged out.", true);
  } catch (err) {
    msg("#pwMsg", err.message);
  }
});

$("#exportBtn").addEventListener("click", async () => {
  const blob = await Api.blob("/api/account/export");
  if (!blob) return;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "taskflow-my-data.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});

$("#deleteForm").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target;
  if (!f.reportValidity()) return;
  if (!confirm("Delete your account and ALL data? This cannot be undone.")) return;
  try {
    await Api.request("/api/account", { method: "DELETE", body: { password: f.password.value } });
    Api.token = null;
    location.reload();
  } catch (err) {
    msg("#delMsg", err.message);
  }
});
