"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;

  const form = document.getElementById("change-form");
  UI.onSubmit(form, async () => {
    const result = await Api.post("/api/auth/change-password", {
      current_password: form.elements.current_password.value,
      new_password: form.elements.new_password.value,
      confirm: form.elements.confirm.value,
    });
    UI.flashNext(result.message, "success");
    location.href = "dashboard.html";
  });
})();
