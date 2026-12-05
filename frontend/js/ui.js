"use strict";
/* Shared page helpers: navigation bar, flash messages, form errors, login guard. */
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

  function renderNav(user) {
    const nav = document.getElementById("nav");
    if (!nav) return;
    const items = [el("a", { class: "brand", href: user ? "dashboard.html" : "index.html", text: "SafeNet Nepal" })];
    if (user) {
      items.push(el("a", { href: "dashboard.html", text: "Dashboard" }));
      if (user.role === "admin") items.push(el("a", { href: "admin-users.html", text: "Manage users" }));
      items.push(el("a", { href: "change-password.html", text: "Change password" }));
      items.push(el("button", {
        type: "button",
        text: "Log out (" + user.full_name + ")",
        onclick: async () => {
          try { await Api.post("/api/auth/logout"); } catch (e) { /* already logged out */ }
          flashNext("You have been logged out.", "info");
          location.href = "index.html";
        },
      }));
    } else {
      items.push(el("a", { href: "index.html", text: "Log in" }));
      items.push(el("a", { href: "register.html", text: "Register" }));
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

  return { el, flash, flashNext, setErrors, init, onSubmit };
})();
