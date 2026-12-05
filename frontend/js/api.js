"use strict";
/* Talks to the Flask backend. Every POST carries the CSRF token in a header. */
const Api = (() => {
  let csrfToken = null;

  async function loadCsrf(force) {
    if (!csrfToken || force) {
      const res = await fetch("/api/csrf", { credentials: "same-origin" });
      csrfToken = (await res.json()).csrf_token;
    }
    return csrfToken;
  }

  async function request(method, path, body, retried) {
    const options = { method, credentials: "same-origin", headers: { Accept: "application/json" } };
    if (method !== "GET") {
      options.headers["Content-Type"] = "application/json";
      options.headers["X-CSRFToken"] = await loadCsrf(false);
      options.body = JSON.stringify(body || {});
    }

    let res;
    try {
      res = await fetch(path, options);
    } catch (e) {
      throw { status: 0, error: "Cannot reach the server. Is the backend running?", errors: {} };
    }

    let data = {};
    try { data = await res.json(); } catch (e) { /* empty or non-JSON body */ }

    if (!res.ok) {
      // Token expired (e.g. the session cookie was cleared): fetch a new one and retry once.
      if (res.status === 400 && /security token/i.test(data.error || "") && !retried) {
        await loadCsrf(true);
        return request(method, path, body, true);
      }
      throw { status: res.status, error: data.error || "Something went wrong.", errors: data.errors || {} };
    }
    return data;
  }

  return {
    get: (path) => request("GET", path),
    post: (path, body) => request("POST", path, body),
  };
})();
