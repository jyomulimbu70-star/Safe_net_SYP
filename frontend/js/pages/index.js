"use strict";
// Only allow redirecting to one of our own pages, e.g. "dashboard.html" (blocks open redirects).
function safeNext() {
  const next = new URLSearchParams(location.search).get("next");
  return next && /^[a-z0-9-]+\.html$/i.test(next) ? next : "dashboard.html";
}

(async () => {
  const user = await UI.init();
  if (user) { location.replace("dashboard.html"); return; }

  const form = document.getElementById("login-form");
  UI.onSubmit(form, async () => {
    await Api.post("/api/auth/login", {
      email: form.elements.email.value,
      password: form.elements.password.value,
      remember: form.elements.remember.checked,
    });
    location.href = safeNext();
  });
})();
