"use strict";
/* Rotates the photos on the login page. Without JavaScript the first photo simply stays visible. */
(() => {
  const hero = document.getElementById("hero");
  const dotsBox = document.getElementById("hero-dots");
  if (!hero || !dotsBox) return;

  const slides = Array.from(hero.querySelectorAll(".slide"));
  if (slides.length < 2) return;

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let current = 0;
  let timer = null;

  const dots = slides.map((slide, index) => {
    const dot = document.createElement("button");
    dot.type = "button";
    dot.className = "dot";
    dot.setAttribute("aria-label", "Show photo " + (index + 1));
    dot.addEventListener("click", () => { show(index); restart(); });
    dotsBox.append(dot);
    return dot;
  });

  function show(index) {
    current = index;
    slides.forEach((slide, n) => {
      slide.classList.toggle("active", n === index);
      slide.setAttribute("aria-hidden", n === index ? "false" : "true");
    });
    dots.forEach((dot, n) => {
      dot.classList.toggle("active", n === index);
      dot.setAttribute("aria-current", n === index ? "true" : "false");
    });
  }

  function restart() {
    clearInterval(timer);
    if (!reduceMotion) timer = setInterval(() => show((current + 1) % slides.length), 5000);
  }

  show(0);
  restart();
})();
