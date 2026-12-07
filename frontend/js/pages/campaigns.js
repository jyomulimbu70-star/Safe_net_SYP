"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;
  const isAdmin = user.role === "admin";

  const list = document.getElementById("campaign-list");
  const form = document.getElementById("campaign-form");
  const npr = (n) => "NPR " + Number(n).toLocaleString();

  if (isAdmin) {
    document.getElementById("campaign-form-card").classList.remove("hidden");
    try {
      const { villages } = await Api.get("/api/villages");
      UI.fillSelect(form.elements.village_id, villages.map((v) => ({ value: v.id, text: v.name })), "Not tied to one village");
    } catch (e) {
      UI.flash(e.error, "danger");
    }
  }

  function progressBar(percent) {
    const fill = UI.el("div");
    fill.style.width = Math.min(100, Math.max(0, percent)) + "%";
    return UI.el("div", { class: "progress" }, fill);
  }

  async function load() {
    let campaigns;
    try {
      campaigns = (await Api.get("/api/campaigns")).campaigns;
    } catch (e) {
      UI.flash(e.error, "danger");
      return;
    }
    if (!campaigns.length) {
      list.replaceChildren(UI.el("p", { class: "muted", text: "No campaigns yet." }));
      return;
    }
    list.replaceChildren(...campaigns.map((c) => UI.el("div", { class: "item" },
      UI.el("div", { class: "item-head" },
        UI.el("a", { class: "inline", href: "campaign.html?id=" + c.id }, UI.el("strong", { text: c.title })),
        UI.badge(c.status), c.village ? UI.el("span", { class: "muted", text: c.village }) : null),
      progressBar(c.percent),
      UI.el("p", { class: "muted", text: npr(c.raised) + " raised of " + npr(c.goal_amount) + " (" + c.percent + "%) - " + c.donors + " donation" + (c.donors === 1 ? "" : "s") }))));
  }

  UI.onSubmit(form, async () => {
    const result = await Api.post("/api/campaigns", {
      title: form.elements.title.value,
      village_id: form.elements.village_id.value ? Number(form.elements.village_id.value) : null,
      goal_amount: form.elements.goal_amount.value,
      description: form.elements.description.value,
    });
    form.reset();
    await load();
    UI.flash(result.message, "success");
  });

  load();
})();
