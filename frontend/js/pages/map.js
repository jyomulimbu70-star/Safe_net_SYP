"use strict";
(async () => {
  await UI.init();

  const COLORS = { low: "#43a047", medium: "#fb8c00", high: "#e53935" };
  let data;
  try {
    data = await Api.get("/api/risk/map");
  } catch (e) {
    UI.flash(e.error, "danger");
    return;
  }

  for (const level of ["low", "medium", "high"]) {
    document.getElementById("n-" + level).textContent = String(data.summary[level] || 0);
  }

  // Table of all villages (works even if the map cannot load).
  const table = document.getElementById("village-table");
  table.replaceChildren(data.villages.length
    ? UI.el("table", {},
        UI.el("thead", {}, UI.el("tr", {}, ["Village", "District", "Risk", "Expected rain (24 h)", "Last checked", "Active alerts"].map((h) => UI.el("th", { text: h })))),
        UI.el("tbody", {}, data.villages.map((v) => UI.el("tr", {},
          UI.el("td", { text: v.name }), UI.el("td", { text: v.district }),
          UI.el("td", {}, UI.badge(v.current_risk)),
          UI.el("td", { text: v.rainfall_mm == null ? "-" : v.rainfall_mm + " mm" }),
          UI.el("td", { text: UI.fmtDate(v.last_checked) }),
          UI.el("td", { text: String(v.active_alerts) })))))
    : UI.el("p", { class: "muted", text: "No villages have been added yet." }));

  const box = document.getElementById("map");
  if (typeof L === "undefined") {
    box.replaceChildren(UI.el("p", { class: "banner", text: "The map needs an internet connection to load Leaflet. The village list below still works." }));
    return;
  }

  const map = L.map(box).setView([28.3, 84.1], 7); // centre of Nepal
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  function popup(v) {
    return UI.el("div", {},
      UI.el("strong", { text: v.name }), UI.el("br"),
      UI.el("span", { text: v.district + " district" }), UI.el("br"),
      UI.badge(v.current_risk), UI.el("br"),
      UI.el("span", { text: "Expected rain (24 h): " + (v.rainfall_mm == null ? "no data" : v.rainfall_mm + " mm") }), UI.el("br"),
      UI.el("span", { text: "Last checked: " + UI.fmtDate(v.last_checked) }), UI.el("br"),
      UI.el("span", { text: "Active alerts: " + v.active_alerts }));
  }

  const points = [];
  for (const v of data.villages) {
    L.circleMarker([v.latitude, v.longitude], {
      radius: 12, color: "#222", weight: 1, fillColor: COLORS[v.current_risk] || "#757575", fillOpacity: 0.85,
    }).addTo(map).bindPopup(popup(v));
    points.push([v.latitude, v.longitude]);
  }
  if (points.length) map.fitBounds(points, { padding: [40, 40], maxZoom: 10 });
})();
