"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;
  const isAdmin = user.role === "admin";

  const form = document.getElementById("filters");
  const table = document.getElementById("report-table");
  const count = document.getElementById("count");
  const pager = document.getElementById("pager");
  document.getElementById("reports-title").textContent = isAdmin ? "All relief reports" : "My relief reports";

  try {
    const options = (await Api.get("/api/reports/options"));
    const toItems = (list) => list.map((v) => ({ value: v, text: UI.label(v) }));
    UI.fillSelect(form.elements.status, toItems(options.statuses), "Any status");
    UI.fillSelect(form.elements.need_type, toItems(options.need_types), "Any need");
    UI.fillSelect(form.elements.urgency, toItems(options.urgencies), "Any urgency");
    if (isAdmin) {
      const { villages } = await Api.get("/api/villages");
      UI.fillSelect(form.elements.village_id, villages.map((v) => ({ value: v.id, text: v.name })), "All villages");
      document.getElementById("village-filter").classList.remove("hidden");
    }
  } catch (e) {
    UI.flash(e.error, "danger");
    return;
  }

  async function load(page) {
    const params = {
      q: form.elements.q.value.trim(), status: form.elements.status.value, need_type: form.elements.need_type.value,
      urgency: form.elements.urgency.value, village_id: form.elements.village_id.value,
      sort: form.elements.sort.value, page: page,
    };
    try {
      const data = await Api.get("/api/reports" + UI.query(params));
      count.textContent = data.total + (data.total === 1 ? " report" : " reports");
      table.replaceChildren(UI.reportsTable(data.reports, isAdmin));
      UI.pager(pager, data.page, data.pages, load);
    } catch (e) {
      UI.flash(e.error, "danger");
    }
  }

  form.addEventListener("submit", (event) => { event.preventDefault(); load(1); });
  form.querySelectorAll("select").forEach((s) => s.addEventListener("change", () => load(1)));
  document.getElementById("f-reset").addEventListener("click", () => { form.reset(); load(1); });
  load(1);
})();
