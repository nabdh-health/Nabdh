/* NABDH mobile menu: toggles the navigation on phone and iPad portrait widths. */
(function () {
  "use strict";
  document.documentElement.classList.add("js");
  var btn = document.querySelector(".nav-toggle");
  var list = document.getElementById("nav-list");
  if (!btn || !list) return;
  function setOpen(open) {
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    list.classList.toggle("is-open", open);
  }
  btn.addEventListener("click", function () {
    setOpen(btn.getAttribute("aria-expanded") !== "true");
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && btn.getAttribute("aria-expanded") === "true") { setOpen(false); btn.focus(); }
  });
  list.addEventListener("click", function (e) { if (e.target.closest("a")) setOpen(false); });
})();
