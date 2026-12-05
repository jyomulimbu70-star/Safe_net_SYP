"use strict";
(async () => {
  await UI.init();
  const form = document.getElementById("reset-form");
  const token = new URLSearchParams(location.search).get("token") || "";
  const url = "/api/auth/reset-password/" + encodeURIComponent(token);

  // Check the link first so people don't fill in a form that can never work.
  try {
    await Api.get(url);
  } catch (e) {
    form.classList.add("hidden");
    UI.flash("That reset link is invalid or has expired.", "danger");
    return;
  }

  UI.onSubmit(form, async () => {
    const result = await Api.post(url, {
      password: form.elements.password.value,
      confirm: form.elements.confirm.value,
    });
    UI.flashNext(result.message, "success");
    location.href = "index.html";
  });
})();
