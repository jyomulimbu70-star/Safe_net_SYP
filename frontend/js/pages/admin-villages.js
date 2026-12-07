"use strict";
(async () => {
  const admin = await UI.init({ require: "admin" });
  if (!admin) return;

  const form = document.getElementById("village-form");
  const body = document.getElementById("villages-body");
  const title = document.getElementById("form-title");
  const saveBtn = document.getElementById("save-btn");
  const cancelBtn = document.getElementById("cancel-btn");
  let editingId = null; // null = the form adds a new village

  function resetForm() {
    editingId = null;
    form.reset();
    UI.setErrors(form, {});
    title.textContent = "Add a village";
    saveBtn.textContent = "Add village";
    cancelBtn.classList.add("hidden");
  }

  function startEdit(v) {
    editingId = v.id;
    form.elements.name.value = v.name;
    form.elements.district.value = v.district;
    form.elements.latitude.value = v.latitude;
    form.elements.longitude.value = v.longitude;
    UI.setErrors(form, {});
    title.textContent = "Edit village";
    saveBtn.textContent = "Save changes";
    cancelBtn.classList.remove("hidden");
    form.scrollIntoView({ behavior: "smooth" });
  }

  async function remove(v) {
    if (!confirm("Delete " + v.name + "? This cannot be undone.")) return;
    try {
      const result = await Api.post("/api/admin/villages/" + v.id + "/delete", {});
      if (editingId === v.id) resetForm();
      await load();
      UI.flash(result.message, "success");
    } catch (e) {
      UI.flash(e.error, "danger");
    }
  }

  // Run a weather action, then refresh the table and show the result.
  async function weather(path, body, button) {
    if (button) button.disabled = true;
    try {
      const result = await Api.post(path, body);
      await load();
      UI.flash(result.message, "success");
    } catch (e) {
      UI.flash(e.error, "danger");
    } finally {
      if (button) button.disabled = false;
    }
  }

  function addReading(v) {
    const answer = prompt("Expected rainfall in the next 24 hours for " + v.name + ", in mm (for example 75):");
    if (answer === null || answer.trim() === "") return;
    weather("/api/risk/villages/" + v.id + "/manual", { rainfall_mm: answer.trim() });
  }

  function row(v) {
    return UI.el("tr", {},
      UI.el("td", { text: v.name }),
      UI.el("td", { text: v.district }),
      UI.el("td", { text: String(v.latitude) }),
      UI.el("td", { text: String(v.longitude) }),
      UI.el("td", {}, UI.badge(v.current_risk)),
      UI.el("td", { text: UI.fmtDate(v.last_checked) }),
      UI.el("td", {}, UI.el("div", { class: "actions" },
        UI.el("button", { type: "button", class: "btn btn-small", text: "Check weather",
          onclick: (e) => weather("/api/risk/villages/" + v.id + "/check", {}, e.currentTarget) }),
        UI.el("button", { type: "button", class: "btn btn-small btn-light", text: "Add reading", onclick: () => addReading(v) }),
        UI.el("button", { type: "button", class: "btn btn-small btn-light", text: "Edit", onclick: () => startEdit(v) }),
        UI.el("button", { type: "button", class: "btn btn-small btn-danger", text: "Delete", onclick: () => remove(v) }))));
  }

  async function load() {
    const data = await Api.get("/api/admin/villages");
    if (data.villages.length === 0) {
      body.replaceChildren(UI.el("tr", {}, UI.el("td", { colspan: "7", class: "muted", text: "No villages yet. Add one above." })));
      return;
    }
    body.replaceChildren(...data.villages.map(row));
  }

  UI.onSubmit(form, async () => {
    const payload = {
      name: form.elements.name.value,
      district: form.elements.district.value,
      latitude: form.elements.latitude.value,
      longitude: form.elements.longitude.value,
    };
    const path = editingId ? "/api/admin/villages/" + editingId : "/api/admin/villages";
    const result = await Api.post(path, payload);
    resetForm();
    await load();
    UI.flash(result.message, "success");
  });

  cancelBtn.addEventListener("click", resetForm);
  document.getElementById("check-all").addEventListener("click", (e) => weather("/api/risk/check-all", {}, e.currentTarget));

  try {
    await load();
  } catch (e) {
    UI.flash(e.error, "danger");
  }
})();
