"use strict";

// Small wrapper around fetch: adds the login token and turns API errors into readable messages.
const Api = {
  get token() { try { return localStorage.getItem("tf-token"); } catch { return null; } },
  set token(value) {
    try { value ? localStorage.setItem("tf-token", value) : localStorage.removeItem("tf-token"); } catch { /* private mode */ }
  },

  async request(path, { method = "GET", body } = {}) {
    const headers = {};
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (this.token) headers.Authorization = `Bearer ${this.token}`;

    const res = await fetch(path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });

    if (res.status === 401 && this.token) {
      this.token = null;
      window.dispatchEvent(new Event("logged-out")); // app.js shows the login screen
    }
    if (res.status === 204) return null;

    const data = await res.json().catch(() => null);
    if (!res.ok) {
      const d = data?.detail;
      throw new Error(Array.isArray(d) ? d.map(e => `${e.loc.at(-1)}: ${e.msg}`).join("; ") : d || `Error ${res.status}`);
    }
    return data;
  },

  // file upload: the browser sets the multipart Content-Type with the boundary itself
  async upload(path, formData) {
    const res = await fetch(path, { method: "POST", body: formData, headers: { Authorization: `Bearer ${this.token}` } });
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new Error(data?.detail || `Error ${res.status}`);
    return data;
  },

  // binary download (avatar, data export) with the login token -> Blob
  async blob(path) {
    const res = await fetch(path, { headers: { Authorization: `Bearer ${this.token}` } });
    if (!res.ok) return null;
    return res.blob();
  },

  get: path => Api.request(path),
  post: (path, body) => Api.request(path, { method: "POST", body }),
  patch: (path, body) => Api.request(path, { method: "PATCH", body }),
  del: path => Api.request(path, { method: "DELETE" }),
};
