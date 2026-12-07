"use strict";
/* Shared page helpers: navigation bar, flash messages, form errors, badges, dates, login guard. */
const UI = (() => {
  // Build DOM elements with textContent only, so user data can never become HTML.
  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2), value);
      else if (value === true) node.setAttribute(key, "");
      else if (value !== false && value != null) node.setAttribute(key, value);
    }
    for (const child of children.flat()) {
      if (child == null || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  function flash(message, category) {
    const box = document.getElementById("flash");
    if (!box) return;
    box.replaceChildren(el("div", { class: "flash " + (category || "info"), text: message }));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // A message to show on the NEXT page (e.g. "Account created" after redirecting to login).
  function flashNext(message, category) {
    try { sessionStorage.setItem("flash", JSON.stringify({ message, category })); } catch (e) { /* ignore */ }
  }

  function showStoredFlash() {
    try {
      const raw = sessionStorage.getItem("flash");
      if (!raw) return;
      sessionStorage.removeItem("flash");
      const { message, category } = JSON.parse(raw);
      flash(message, category);
    } catch (e) { /* ignore */ }
  }

  // Show per-field messages from the API's {errors: {field: "message"}} response.
  function setErrors(form, errors) {
    form.querySelectorAll("[data-error-for]").forEach((n) => { n.textContent = ""; });
    for (const [field, message] of Object.entries(errors || {})) {
      if (!/^\w+$/.test(field)) continue;
      const target = form.querySelector('[data-error-for="' + field + '"]');
      if (target) target.textContent = message;
    }
  }

  // ---------- small formatting helpers ----------
  const TONES = {
    low: "good", medium: "warn", high: "bad",
    pending: "warn", resolved: "good",
    watch: "info", warning: "warn", danger: "bad",
    planned: "info", in_progress: "warn", delivered: "good",
    active: "good", closed: "info",
  };

  function label(value) {
    const text = String(value == null ? "" : value).replace(/_/g, " ");
    return text.charAt(0).toUpperCase() + text.slice(1);
  }

  function badge(value) {
    return el("span", { class: "badge tone-" + (TONES[value] || "info"), text: label(value) });
  }

  function fmtDate(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    return isNaN(d) ? "-" : d.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  }

  // Build "?a=1&b=2" from an object, skipping empty values.
  function query(params) {
    const q = new URLSearchParams();
    for (const [key, value] of Object.entries(params || {})) {
      if (value !== "" && value != null) q.set(key, value);
    }
    const text = q.toString();
    return text ? "?" + text : "";
  }

  function fillSelect(select, items, firstLabel) {
    // items: [{value, text}] ; firstLabel adds an empty first option
    const options = [];
    if (firstLabel != null) options.push(el("option", { value: "", text: firstLabel }));
    for (const item of items) options.push(el("option", { value: item.value, text: item.text }));
    select.replaceChildren(...options);
  }

  function pager(container, page, pages, onPage) {
    if (pages <= 1) { container.replaceChildren(); return; }
    container.replaceChildren(
      el("button", { type: "button", class: "btn btn-small", text: "Previous", disabled: page <= 1, onclick: () => onPage(page - 1) }),
      el("span", { class: "muted", text: " Page " + page + " of " + pages + " " }),
      el("button", { type: "button", class: "btn btn-small", text: "Next", disabled: page >= pages, onclick: () => onPage(page + 1) }));
  }

  // A table of relief reports (used by the dashboard and the reports page).
  function reportsTable(reports, showReporter) {
    if (!reports.length) return el("p", { class: "muted", text: "No reports found." });
    const head = ["ID", "Village", "Need", "Urgency", "Status"].concat(showReporter ? ["Reporter"] : [], ["Created", ""]);
    const rows = reports.map((r) => el("tr", {},
      el("td", {}, el("a", { class: "inline", href: "report.html?id=" + r.id, text: "#" + r.id })),
      el("td", { text: r.village }),
      el("td", { text: label(r.need_type) }),
      el("td", {}, badge(r.urgency)),
      el("td", {}, badge(r.status)),
      showReporter ? el("td", { text: r.reporter }) : null,
      el("td", { text: fmtDate(r.created_at) }),
      el("td", {}, el("a", { class: "btn btn-small", href: "report.html?id=" + r.id, text: "View" }))));
    return el("table", {}, el("thead", {}, el("tr", {}, head.map((h) => el("th", { text: h })))), el("tbody", {}, rows));
  }

  // One flood alert as a list item. `extra` is an optional element (e.g. a button) shown under the message.
  function alertItem(a, extra) {
    return el("div", { class: "item" },
      el("div", { class: "item-head" },
        badge(a.level), badge(a.is_active ? "active" : "closed"), el("strong", { text: a.village }),
        el("span", { class: "muted", text: fmtDate(a.created_at) + " - " + a.created_by })),
      el("p", { class: "pre", text: a.message }),
      extra);
  }

  // ---------- navigation ----------
  function renderNav(user) {
    const nav = document.getElementById("nav");
    if (!nav) return;
    const link = (href, text) => el("a", { href, text });
    const items = [el("a", { class: "brand", href: user ? "dashboard.html" : "index.html", text: "SafeNet Nepal" })];
    items.push(link("map.html", "Risk map"));

    if (user) {
      items.push(link("dashboard.html", "Dashboard"));
      items.push(link("reports.html", "Reports"));
      items.push(link("alerts.html", "Alerts"));
      items.push(link("campaigns.html", "Fundraising"));
      items.push(link("chat.html", "Chatbot"));
      if (user.role === "admin") {
        items.push(link("admin-users.html", "Users"));
        items.push(link("admin-villages.html", "Villages"));
      }
      const count = el("span", { class: "count hidden", id: "notif-count" });
      items.push(el("a", { href: "notifications.html" }, "Notifications", count));
      items.push(link("change-password.html", "Password"));
      items.push(el("button", {
        type: "button",
        text: "Log out (" + user.full_name + ")",
        onclick: async () => {
          try { await Api.post("/api/auth/logout"); } catch (e) { /* already logged out */ }
          flashNext("You have been logged out.", "info");
          location.href = "index.html";
        },
      }));
      Api.get("/api/notifications/unread-count").then((data) => {
        if (data.count > 0) { count.textContent = String(data.count); count.classList.remove("hidden"); }
      }).catch(() => { /* the bell is a nicety, never block the page */ });
    } else {
      items.push(link("index.html", "Log in"));
      items.push(link("register.html", "Register"));
    }
    nav.replaceChildren(...items);
  }

  /* Call once per page. require: null (public) | "login" | "admin".
     Returns the logged-in user, or null (and redirects) if the guard fails. */
  async function init(options) {
    const require = options && options.require;
    let user = null;
    try {
      user = (await Api.get("/api/auth/me")).user;
    } catch (e) {
      if (e.status !== 401) flash(e.error, "danger");
    }

    if (require && !user) {
      const page = location.pathname.split("/").pop() || "dashboard.html";
      location.replace("index.html?next=" + encodeURIComponent(page));
      return null;
    }
    if (require === "admin" && user.role !== "admin") {
      flashNext("You do not have permission to open that page.", "danger");
      location.replace("dashboard.html");
      return null;
    }

    renderNav(user);
    showStoredFlash();
    return user;
  }

  // Wire a form: runs handler(), shows API errors, and disables the button while waiting.
  function onSubmit(form, handler) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      setErrors(form, {});
      const button = form.querySelector("button[type=submit]");
      if (button) button.disabled = true;
      try {
        await handler();
      } catch (err) {
        setErrors(form, err.errors);
        flash(err.error || "Something went wrong.", "danger");
      } finally {
        if (button) button.disabled = false;
      }
    });
  }

  return { el, flash, flashNext, setErrors, label, badge, fmtDate, query, fillSelect, pager, reportsTable, alertItem, init, onSubmit };
})();
