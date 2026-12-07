/* =========================================================
   Data Engineering Field Guide — page behaviour
   * copy buttons on code blocks
   * checkpoint progress (localStorage)
   * sidebar scrollspy + mobile toggle
   ========================================================= */
(function () {
  "use strict";

  var STORAGE_KEY = "de-field-guide:progress:v1";

  function readProgress() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    } catch (err) {
      return {};
    }
  }

  function writeProgress(state) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (err) {
      /* storage can be blocked; progress just won't persist */
    }
  }

  /* ---------- copy buttons ---------- */
  document.querySelectorAll("figure.code").forEach(function (figure) {
    var button = figure.querySelector(".copy");
    var code = figure.querySelector("pre code");
    if (!button || !code) return;

    button.addEventListener("click", function () {
      var text = code.textContent;
      var done = function () {
        button.textContent = "Copied";
        button.setAttribute("data-copied", "true");
        setTimeout(function () {
          button.textContent = "Copy";
          button.removeAttribute("data-copied");
        }, 1600);
      };

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, fallback);
      } else {
        fallback();
      }

      function fallback() {
        var area = document.createElement("textarea");
        area.value = text;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        try { document.execCommand("copy"); done(); } catch (err) { /* ignore */ }
        document.body.removeChild(area);
      }
    });
  });

  /* ---------- checkpoints ---------- */
  var steps = Array.prototype.slice.call(document.querySelectorAll("section.step"));
  if (!steps.length) return;

  var boxes = Array.prototype.slice.call(document.querySelectorAll(".checkpoint input[type=checkbox]"));
  var state = readProgress();
  var progressFill = document.querySelector(".progress-fill");
  var progressText = document.querySelector(".progress-text");
  var tocLinks = Array.prototype.slice.call(document.querySelectorAll(".toc a[data-step]"));

  function stepDone(step) {
    var own = Array.prototype.slice.call(step.querySelectorAll(".checkpoint input[type=checkbox]"));
    if (!own.length) return false;
    return own.every(function (input) { return input.checked; });
  }

  function render() {
    var done = 0;

    steps.forEach(function (step) {
      var isDone = stepDone(step);
      if (isDone) done += 1;

      var link = tocLinks.filter(function (a) { return a.getAttribute("data-step") === step.id; })[0];
      if (link) link.setAttribute("data-done", isDone ? "true" : "false");
    });

    var total = steps.length;
    var pct = total ? Math.round((done / total) * 100) : 0;
    if (progressFill) progressFill.style.width = pct + "%";
    if (progressText) progressText.textContent = done + " / " + total + " steps";
  }

  boxes.forEach(function (input) {
    var id = input.getAttribute("data-id");
    if (id && state[id]) input.checked = true;

    input.addEventListener("change", function () {
      if (id) {
        if (input.checked) state[id] = true;
        else delete state[id];
        writeProgress(state);
      }
      render();
    });
  });

  render();

  /* ---------- scrollspy ---------- */
  function setActive(id) {
    tocLinks.forEach(function (link) {
      var active = link.getAttribute("data-step") === id;
      link.classList.toggle("active", active);
      if (active) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    });
  }

  if ("IntersectionObserver" in window) {
    var visible = new Map();
    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          visible.set(entry.target.id, entry.isIntersecting ? entry.boundingClientRect.top : null);
        });
        var candidates = Array.from(visible.entries())
          .filter(function (pair) { return pair[1] !== null; })
          .sort(function (a, b) { return a[1] - b[1]; });
        if (candidates.length) setActive(candidates[0][0]);
      },
      { rootMargin: "-140px 0px -55% 0px", threshold: [0, 0.01, 0.5] }
    );
    steps.forEach(function (step) { observer.observe(step); });
  }

  /* ---------- mobile table of contents ---------- */
  var toggle = document.querySelector(".toc-toggle");
  var toc = document.querySelector(".toc");

  if (toggle && toc) {
    toggle.addEventListener("click", function () {
      var open = toc.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });

    toc.addEventListener("click", function (event) {
      if (event.target.closest("a")) {
        toc.classList.remove("open");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
  }
})();
