"use strict";
(async () => {
  const user = await UI.init({ require: "login" });
  if (!user) return;

  const box = document.getElementById("chat-box");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const WELCOME = "Hello " + user.full_name.split(" ")[0] + "! I can help with flood safety and with using SafeNet. Pick a question below or type your own.";
  const QUESTIONS = ["What should I do during a flood?", "How do I prepare for a flood?", "What is the flood risk in my village?",
                     "How do I submit a relief report?", "Is the water safe to drink after a flood?", "What are the emergency numbers?"];

  function add(sender, message) {
    box.append(UI.el("div", { class: "bubble " + (sender === "user" ? "user" : "assistant"), text: message }));
    box.scrollTop = box.scrollHeight;
  }

  async function send(message) {
    const text = message.trim();
    if (!text) return;
    input.disabled = true;
    try {
      const result = await Api.post("/api/chat", { message: text });
      result.messages.forEach((m) => add(m.sender, m.message));
      input.value = "";
    } catch (e) {
      UI.flash(e.error, "danger");
    } finally {
      input.disabled = false;
      input.focus();
    }
  }

  async function showHistory() {
    box.replaceChildren();
    try {
      const { messages } = await Api.get("/api/chat");
      if (!messages.length) add("assistant", WELCOME);
      messages.forEach((m) => add(m.sender, m.message));
    } catch (e) {
      UI.flash(e.error, "danger");
    }
  }

  document.getElementById("chips").replaceChildren(...QUESTIONS.map((q) =>
    UI.el("button", { type: "button", class: "chip", text: q, onclick: () => send(q) })));

  form.addEventListener("submit", (event) => { event.preventDefault(); send(input.value); });
  document.getElementById("clear-chat").addEventListener("click", async () => {
    try { await Api.post("/api/chat/clear", {}); await showHistory(); }
    catch (e) { UI.flash(e.error, "danger"); }
  });

  showHistory();
})();
