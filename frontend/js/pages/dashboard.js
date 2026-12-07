"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;

  let data;
  try {
    data = await Api.get("/api/dashboard");
  } catch (e) {
    UI.flash(e.error, "danger");
    return;
  }

  const $ = (id) => document.getElementById(id);
  const show = (id) => $(id).classList.remove("hidden");

  const RISK_ADVICE = {
    low: "Rainfall is low. Keep an eye on alerts if heavy rain is forecast.",
    medium: "Risk is medium. Stay alert, avoid river banks and keep your emergency bag ready.",
    high: "Risk is HIGH. Be ready to move to higher ground and follow your ward office's instructions.",
  };

  // ------------------------------------------------------------------ admin
  function renderAdmin(d) {
    show("admin-view");
    const stats = [["Users", d.stats.users], ["Villages", d.stats.villages], ["Pending reports", d.stats.pending],
                   ["Resolved reports", d.stats.resolved], ["Active alerts", d.stats.active_alerts],
                   ["High-risk villages", d.risk.high]];
    $("stats").replaceChildren(...stats.map(([name, value]) => UI.el("div", { class: "stat" },
      UI.el("div", { class: "num", text: String(value) }), UI.el("div", { class: "lbl", text: name }))));

    if (d.active_alerts.length) {
      $("active-alerts").replaceChildren(UI.el("div", { class: "card" }, UI.el("h3", { text: "Active alerts" }),
        d.active_alerts.map((a) => UI.alertItem(a))), UI.el("div", { class: "section-gap" }));
    }

    $("at-risk").replaceChildren(d.at_risk.length
      ? UI.el("table", {}, UI.el("thead", {}, UI.el("tr", {}, ["Village", "District", "Risk", "Last checked"].map((h) => UI.el("th", { text: h })))),
          UI.el("tbody", {}, d.at_risk.map((v) => UI.el("tr", {},
            UI.el("td", { text: v.name }), UI.el("td", { text: v.district }),
            UI.el("td", {}, UI.badge(v.current_risk)), UI.el("td", { text: UI.fmtDate(v.last_checked) })))))
      : UI.el("p", { class: "muted", text: "No villages are at medium or high risk." }));

    $("recent-admin").replaceChildren(UI.reportsTable(d.recent_reports, true));

    $("check-all").addEventListener("click", async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      try {
        const result = await Api.post("/api/risk/check-all", {});
        UI.flashNext(result.message, "success");
        location.reload();
      } catch (e) {
        UI.flash(e.error, "danger");
        button.disabled = false;
      }
    });

    if (typeof Chart === "undefined") { show("chart-warning"); return; }
    drawCharts(d);
    setupRain(d.villages);
  }

  function drawCharts(d) {
    const GREEN = "#43a047", ORANGE = "#fb8c00", RED = "#e53935", BLUE = "#2F5597";
    const noLegend = { plugins: { legend: { display: false } }, maintainAspectRatio: false,
                       scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } };

    new Chart($("chart-need"), { type: "bar",
      data: { labels: Object.keys(d.by_need).map(UI.label),
              datasets: [{ data: Object.values(d.by_need), backgroundColor: [BLUE, GREEN, RED, "#8e24aa", "#757575"] }] },
      options: noLegend });

    new Chart($("chart-risk"), { type: "doughnut",
      data: { labels: ["Low", "Medium", "High"],
              datasets: [{ data: [d.risk.low, d.risk.medium, d.risk.high], backgroundColor: [GREEN, ORANGE, RED] }] },
      options: { maintainAspectRatio: false } });

    new Chart($("chart-days"), { type: "line",
      data: { labels: d.per_day.labels.map((day) => day.slice(5)),
              datasets: [{ data: d.per_day.values, borderColor: BLUE, backgroundColor: "rgba(47,85,151,.15)", fill: true, tension: 0.25 }] },
      options: noLegend });

    new Chart($("chart-urgency"), { type: "bar",
      data: { labels: Object.keys(d.by_urgency).map(UI.label),
              datasets: [{ data: Object.values(d.by_urgency), backgroundColor: [GREEN, ORANGE, RED] }] },
      options: noLegend });
  }

  let rainChart = null;
  function setupRain(villages) {
    const select = $("rain-village");
    if (!villages.length) { $("rain-note").textContent = "No villages yet."; return; }
    UI.fillSelect(select, villages.map((v) => ({ value: v.id, text: v.name })));
    select.addEventListener("change", () => loadRain(select.value));
    loadRain(select.value);
  }

  async function loadRain(villageId) {
    const note = $("rain-note");
    try {
      const res = await Api.get("/api/risk/villages/" + Number(villageId) + "/readings?limit=24");
      const rows = res.readings;
      note.textContent = rows.length
        ? "Expected rainfall over the following 24 hours, per reading (mm)."
        : "No readings yet. Use \"Check weather\" or add a manual reading on the Villages page.";
      if (rainChart) rainChart.destroy();
      rainChart = new Chart($("chart-rain"), { type: "line",
        data: { labels: rows.map((r) => new Date(r.recorded_at).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })),
                datasets: [{ data: rows.map((r) => r.rainfall_mm), borderColor: "#2F5597", backgroundColor: "rgba(47,85,151,.15)", fill: true, tension: 0.25 }] },
        options: { plugins: { legend: { display: false } }, maintainAspectRatio: false,
                   scales: { y: { beginAtZero: true, title: { display: true, text: "mm" } } } } });
    } catch (e) {
      note.textContent = e.error;
    }
  }

  // ---------------------------------------------------------------- reporter
  function renderReporter(d) {
    show("reporter-view");
    $("welcome").textContent = "Welcome, " + user.full_name;

    if (d.village) {
      $("my-village").replaceChildren(
        UI.el("p", {}, UI.el("strong", { text: d.village.name + " (" + d.village.district + ")" }), " ", UI.badge(d.village.current_risk)),
        UI.el("p", { text: RISK_ADVICE[d.village.current_risk] || "" }),
        UI.el("p", { class: "muted", text: "Last checked: " + UI.fmtDate(d.village.last_checked) }));
    } else {
      $("my-village").replaceChildren(UI.el("p", { class: "muted", text: "No village is set on your account." }));
    }

    $("my-counts").replaceChildren(
      UI.el("p", {}, UI.badge("pending"), " " + d.my_reports.pending + " waiting for help"),
      UI.el("p", {}, UI.badge("resolved"), " " + d.my_reports.resolved + " resolved"),
      UI.el("a", { class: "btn btn-small", href: "reports.html", text: "All my reports" }));

    if (d.active_alerts.length) {
      $("my-alerts").replaceChildren(UI.el("div", { class: "card" }, UI.el("h3", { text: "Active alerts for your village" }),
        d.active_alerts.map((a) => UI.alertItem(a))));
    }
    $("recent-mine").replaceChildren(UI.reportsTable(d.recent_reports, false));
  }

  if (data.role === "admin") renderAdmin(data);
  else renderReporter(data);
})();
