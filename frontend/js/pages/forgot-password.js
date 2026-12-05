"use strict";
(async () => {
  await UI.init();
  const form = document.getElementById("forgot-form");
  const devBox = document.getElementById("dev-link");

  UI.onSubmit(form, async () => {
    devBox.replaceChildren();
    const result = await Api.post("/api/auth/forgot-password", { email: form.elements.email.value });
    UI.flash(result.message, "info");
    // Only present when the backend runs in debug mode (there is no email server in this project).
    if (result.dev_reset_link && result.dev_reset_link.startsWith(location.origin + "/")) {
      devBox.replaceChildren(
        UI.el("p", { class: "muted", text: "Development mode: open this link to reset the password." }),
        UI.el("a", { href: result.dev_reset_link, text: result.dev_reset_link })
      );
    }
  });
})();
