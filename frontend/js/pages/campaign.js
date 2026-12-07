"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;

  const idText = new URLSearchParams(location.search).get("id") || "";
  if (!/^\d+$/.test(idText)) { UI.flash("No campaign selected.", "danger"); return; }

  const $ = (id) => document.getElementById(id);
  const form = $("donate-form");
  const npr = (n) => "NPR " + Number(n).toLocaleString();

  async function load() {
    let data;
    try {
      data = await Api.get("/api/campaigns/" + idText);
    } catch (e) {
      $("campaign-card").replaceChildren(UI.el("p", { text: e.status === 404 ? "Campaign not found." : e.error }),
        UI.el("a", { class: "btn btn-small btn-light", href: "campaigns.html", text: "Back to campaigns" }));
      return;
    }
    const c = data.campaign;
    const fill = UI.el("div");
    fill.style.width = Math.min(100, Math.max(0, c.percent)) + "%";

    const actions = UI.el("div", { class: "toolbar" }, UI.el("a", { class: "btn btn-small btn-light", href: "campaigns.html", text: "All campaigns" }));
    if (user.role === "admin") {
      actions.append(UI.el("button", { type: "button", class: "btn btn-small", text: c.status === "active" ? "Close campaign" : "Reopen campaign",
        onclick: async () => {
          try { const result = await Api.post("/api/campaigns/" + c.id + "/toggle", {}); await load(); UI.flash(result.message, "success"); }
          catch (e) { UI.flash(e.error, "danger"); }
        } }));
    }

    $("campaign-card").replaceChildren(
      UI.el("div", { class: "item-head" }, UI.el("h2", { text: c.title }), UI.badge(c.status)),
      c.village ? UI.el("p", { class: "muted", text: "For " + c.village }) : null,
      c.description ? UI.el("p", { class: "pre", text: c.description }) : null,
      UI.el("div", { class: "progress" }, fill),
      UI.el("p", { text: npr(c.raised) + " raised of " + npr(c.goal_amount) + " (" + c.percent + "%) - " + c.donors + " donation" + (c.donors === 1 ? "" : "s") }),
      UI.el("p", { class: "muted", text: "Started by " + c.created_by + " on " + UI.fmtDate(c.created_at) }),
      actions);

    $("donate-card").classList.toggle("hidden", c.status !== "active");
    form.elements.amount.min = String(data.min_donation);
    form.elements.amount.max = String(data.max_donation);

    $("donation-list").replaceChildren(...(data.donations.length
      ? data.donations.map((d) => UI.el("div", { class: "item" }, UI.el("strong", { text: d.donor }),
          " donated " + npr(d.amount), UI.el("span", { class: "muted", text: " - " + UI.fmtDate(d.created_at) })))
      : [UI.el("p", { class: "muted", text: "No donations yet. Be the first (test mode)." })]));
  }

  UI.onSubmit(form, async () => {
    const result = await Api.post("/api/campaigns/" + idText + "/donate", { amount: form.elements.amount.value });
    form.reset();
    await load();
    UI.flash(result.message + " Reference: " + result.transaction_ref, "success");
  });

  load();
})();
