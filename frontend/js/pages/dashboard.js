"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;

  const isAdmin = user.role === "admin";
  document.getElementById("title").textContent = isAdmin ? "Admin Dashboard" : "Reporter Dashboard";

  const where = user.village ? " (" + user.village + ")" : "";
  const welcome = document.getElementById("welcome");
  welcome.textContent = isAdmin
    ? "Welcome, " + user.full_name + ". Village risk map and relief report management will appear here."
    : "Welcome, " + user.full_name + where + ". Relief report submission will appear here.";

  if (isAdmin) {
    document.getElementById("actions").append(UI.el("a", { class: "btn", href: "admin-users.html", text: "Manage users" }));
  }
})();
