"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;

  const idText = new URLSearchParams(location.search).get("id") || "";
  if (!/^\d+$/.test(idText)) { UI.flash("No report selected.", "danger"); return; }
  const isAdmin = user.role === "admin";

  const $ = (id) => document.getElementById(id);
  const card = $("report-card");
  const list = $("assistance-list");
  const form = $("assistance-form");
  let statuses = [];

  try {
    statuses = (await Api.get("/api/reports/options")).assistance_statuses;
    UI.fillSelect(form.elements.status, statuses.map((s) => ({ value: s, text: UI.label(s) })));
  } catch (e) {
    UI.flash(e.error, "danger");
    return;
  }
  if (isAdmin) $("assistance-admin").classList.remove("hidden");

  async function act(path, body, message) {
    try {
      const result = await Api.post(path, body || {});
      await load();
      UI.flash(message || result.message, "success");
    } catch (e) {
      UI.flash(e.error, "danger");
    }
  }

  function row(term, value) {
    return [UI.el("dt", { text: term }), UI.el("dd", {}, value)];
  }

  function renderReport(r) {
    const canChange = isAdmin || (r.user_id === user.id && r.status === "pending");
    const actions = UI.el("div", { class: "toolbar" });
    if (canChange) {
      actions.append(UI.el("a", { class: "btn btn-small", href: "report-form.html?id=" + r.id, text: "Edit" }));
    }
    if (isAdmin) {
      const next = r.status === "pending" ? "resolved" : "pending";
      actions.append(UI.el("button", { type: "button", class: "btn btn-small",
        text: next === "resolved" ? "Mark as resolved" : "Reopen",
        onclick: () => act("/api/reports/" + r.id + "/status", { status: next }) }));
    }
    if (canChange) {
      actions.append(UI.el("button", { type: "button", class: "btn btn-small btn-danger", text: "Delete",
        onclick: async () => {
          if (!confirm("Delete report #" + r.id + "? This cannot be undone.")) return;
          try {
            const result = await Api.post("/api/reports/" + r.id + "/delete", {});
            UI.flashNext(result.message, "success");
            location.href = "reports.html";
          } catch (e) { UI.flash(e.error, "danger"); }
        } }));
    }
    actions.append(UI.el("a", { class: "btn btn-small btn-light", href: "reports.html", text: "Back to reports" }));

    card.replaceChildren(
      UI.el("div", { class: "item-head" }, UI.el("h2", { text: "Report #" + r.id }), UI.badge(r.status), UI.badge(r.urgency)),
      UI.el("dl", { class: "details" },
        row("Village", r.village), row("Need", UI.label(r.need_type)), row("Urgency", UI.label(r.urgency)),
        row("Reporter", r.reporter), row("Submitted", UI.fmtDate(r.created_at)),
        r.resolved_at ? row("Resolved", UI.fmtDate(r.resolved_at)) : null,
        row("Description", UI.el("span", { class: "pre", text: r.description }))),
      UI.el("div", { class: "section-gap" }),
      actions);
  }

  function renderAssistance(r) {
    if (!r.assistance.length) {
      list.replaceChildren(UI.el("p", { class: "muted", text: "No assistance has been recorded yet." }));
      return;
    }
    list.replaceChildren(...r.assistance.map((a) => {
      let controls = null;
      if (isAdmin) {
        const select = UI.el("select", { "aria-label": "Progress" },
          statuses.map((s) => UI.el("option", { value: s, text: UI.label(s), selected: s === a.status })));
        controls = UI.el("div", { class: "actions" }, select,
          UI.el("button", { type: "button", class: "btn btn-small", text: "Update",
            onclick: () => act("/api/reports/" + r.id + "/assistance/" + a.id, { status: select.value }, "Progress updated.") }));
      }
      return UI.el("div", { class: "item" },
        UI.el("div", { class: "item-head" }, UI.el("strong", { text: a.assistance_type }), UI.badge(a.status),
          UI.el("span", { class: "muted", text: UI.fmtDate(a.created_at) + " - " + a.admin })),
        a.notes ? UI.el("p", { class: "pre", text: a.notes }) : null,
        controls);
    }));
  }

  async function load() {
    try {
      const { report } = await Api.get("/api/reports/" + idText);
      renderReport(report);
      renderAssistance(report);
    } catch (e) {
      card.replaceChildren(UI.el("p", { text: e.status === 404 ? "Report not found." : e.error }),
        UI.el("a", { class: "btn btn-small btn-light", href: "reports.html", text: "Back to reports" }));
      list.replaceChildren();
    }
  }

  UI.onSubmit(form, async () => {
    const result = await Api.post("/api/reports/" + idText + "/assistance", {
      assistance_type: form.elements.assistance_type.value,
      status: form.elements.status.value,
      notes: form.elements.notes.value,
    });
    form.reset();
    await load();
    UI.flash(result.message, "success");
  });

  load();
})();
