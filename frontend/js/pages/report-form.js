"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;

  const idText = new URLSearchParams(location.search).get("id");
  const editing = idText !== null;
  if (editing && !/^\d+$/.test(idText)) { UI.flash("That report link is not valid.", "danger"); return; }

  const form = document.getElementById("report-form");
  try {
    const [options, villageData] = await Promise.all([Api.get("/api/reports/options"), Api.get("/api/villages")]);
    const toItems = (list) => list.map((v) => ({ value: v, text: UI.label(v) }));
    UI.fillSelect(form.elements.village_id, villageData.villages.map((v) => ({ value: v.id, text: v.name + " (" + v.district + ")" })), "Choose a village");
    UI.fillSelect(form.elements.need_type, toItems(options.need_types), "Choose...");
    UI.fillSelect(form.elements.urgency, toItems(options.urgencies), "Choose...");
    if (user.village_id) form.elements.village_id.value = String(user.village_id);
  } catch (e) {
    UI.flash(e.error, "danger");
    return;
  }

  if (editing) {
    document.getElementById("form-title").textContent = "Edit report #" + idText;
    document.getElementById("save-btn").textContent = "Save changes";
    try {
      const { report } = await Api.get("/api/reports/" + idText);
      form.elements.village_id.value = String(report.village_id);
      form.elements.need_type.value = report.need_type;
      form.elements.urgency.value = report.urgency;
      form.elements.description.value = report.description;
    } catch (e) {
      UI.flash(e.status === 404 ? "Report not found." : e.error, "danger");
      form.classList.add("hidden");
      return;
    }
  }

  UI.onSubmit(form, async () => {
    const payload = {
      village_id: form.elements.village_id.value ? Number(form.elements.village_id.value) : null,
      need_type: form.elements.need_type.value,
      urgency: form.elements.urgency.value,
      description: form.elements.description.value,
    };
    const result = await Api.post(editing ? "/api/reports/" + idText : "/api/reports", payload);
    UI.flashNext(result.message, "success");
    location.href = "report.html?id=" + result.report.id;
  });
})();
