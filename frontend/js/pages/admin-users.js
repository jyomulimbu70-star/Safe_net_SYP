"use strict";
(async () => {
  const admin = await UI.init({ require: "admin" });
  if (!admin) return;

  const body = document.getElementById("users-body");

  async function act(path, payload) {
    try {
      const result = await Api.post(path, payload);
      await load();
      UI.flash(result.message, "success");
    } catch (e) {
      UI.flash(e.error, "danger");
    }
  }

  function row(u, roles, myId) {
    const isMe = u.id === myId;
    const select = UI.el("select", { "aria-label": "Role for " + u.full_name },
      roles.map((r) => UI.el("option", { value: r, text: r, selected: r === u.role })));

    const actions = isMe
      ? UI.el("span", { class: "muted", text: "(you)" })
      : UI.el("div", { class: "actions" },
          select,
          UI.el("button", { type: "button", class: "btn btn-small", text: "Set role",
            onclick: () => act("/api/admin/users/" + u.id + "/role", { role: select.value }) }),
          UI.el("button", { type: "button", class: "btn btn-small", text: u.is_active ? "Deactivate" : "Activate",
            onclick: () => act("/api/admin/users/" + u.id + "/toggle", {}) }));

    return UI.el("tr", {},
      UI.el("td", { text: u.full_name }),
      UI.el("td", { text: u.email }),
      UI.el("td", { text: u.village || "-" }),
      UI.el("td", {}, UI.el("span", { class: "badge", text: u.role })),
      UI.el("td", { text: u.is_active ? "Active" : "Deactivated" }),
      UI.el("td", {}, actions));
  }

  async function load() {
    const data = await Api.get("/api/admin/users");
    body.replaceChildren(...data.users.map((u) => row(u, data.roles, data.current_user_id)));
  }

  try {
    await load();
  } catch (e) {
    UI.flash(e.error, "danger");
  }
})();
