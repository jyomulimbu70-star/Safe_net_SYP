"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;
  const isAdmin = user.role === "admin";

  const list = document.getElementById("alert-list");
  const form = document.getElementById("alert-form");
  document.getElementById("alerts-title").textContent = isAdmin ? "All alerts" : "Alerts for your village";
  let formReady = false;

  async function load() {
    let data;
    try {
      data = await Api.get("/api/alerts");
    } catch (e) {
      UI.flash(e.error, "danger");
      return;
    }

    if (isAdmin && !formReady) {
      formReady = true;
      document.getElementById("alert-form-card").classList.remove("hidden");
      UI.fillSelect(form.elements.level, data.levels.map((l) => ({ value: l, text: UI.label(l) })));
      const { villages } = await Api.get("/api/villages");
      UI.fillSelect(form.elements.village_id, villages.map((v) => ({ value: v.id, text: v.name })), "Choose a village");
    }

    if (!data.alerts.length) {
      list.replaceChildren(UI.el("p", { class: "muted", text: "No alerts yet." }));
      return;
    }
    list.replaceChildren(...data.alerts.map((a) => UI.alertItem(a,
      isAdmin && a.is_active
        ? UI.el("button", { type: "button", class: "btn btn-small btn-light", text: "Close alert", onclick: async () => {
            try {
              const result = await Api.post("/api/alerts/" + a.id + "/deactivate", {});
              await load();
              UI.flash(result.message, "success");
            } catch (e) { UI.flash(e.error, "danger"); }
          } })
        : null)));
  }

  UI.onSubmit(form, async () => {
    const result = await Api.post("/api/alerts", {
      village_id: form.elements.village_id.value ? Number(form.elements.village_id.value) : null,
      level: form.elements.level.value,
      message: form.elements.message.value,
    });
    form.elements.message.value = "";
    await load();
    UI.flash(result.message, "success");
  });

  load();
})();
