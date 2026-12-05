"use strict";
(async () => {
  const user = await UI.init();
  if (user) { location.replace("dashboard.html"); return; }

  const form = document.getElementById("register-form");
  const select = form.elements.village_id;

  try {
    const { villages } = await Api.get("/api/villages");
    for (const v of villages) {
      select.append(UI.el("option", { value: v.id, text: v.name + " (" + v.district + ")" }));
    }
  } catch (e) {
    UI.flash(e.error, "danger");
  }

  UI.onSubmit(form, async () => {
    const result = await Api.post("/api/auth/register", {
      full_name: form.elements.full_name.value,
      email: form.elements.email.value,
      village_id: Number(select.value),
      password: form.elements.password.value,
      confirm: form.elements.confirm.value,
    });
    UI.flashNext(result.message, "success");
    location.href = "index.html";
  });
})();
