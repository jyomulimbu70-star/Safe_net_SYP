"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;

  const list = document.getElementById("notification-list");

  function updateBell(unread) {
    const bell = document.getElementById("notif-count");
    if (!bell) return;
    bell.textContent = String(unread);
    bell.classList.toggle("hidden", unread === 0);
  }

  async function load() {
    let items;
    try {
      items = (await Api.get("/api/notifications")).notifications;
    } catch (e) {
      UI.flash(e.error, "danger");
      return;
    }
    updateBell(items.filter((n) => !n.is_read).length);
    if (!items.length) {
      list.replaceChildren(UI.el("p", { class: "muted", text: "No notifications yet." }));
      return;
    }
    list.replaceChildren(...items.map((n) => {
      const markRead = n.is_read ? null : UI.el("button", { type: "button", class: "btn btn-small btn-light", text: "Mark as read",
        onclick: async () => {
          try { await Api.post("/api/notifications/" + n.id + "/read", {}); await load(); }
          catch (e) { UI.flash(e.error, "danger"); }
        } });
      const item = UI.alertItem(n.alert, markRead);
      if (!n.is_read) item.classList.add("unread");
      return item;
    }));
  }

  document.getElementById("read-all").addEventListener("click", async () => {
    try { await Api.post("/api/notifications/read-all", {}); await load(); }
    catch (e) { UI.flash(e.error, "danger"); }
  });

  load();
})();
