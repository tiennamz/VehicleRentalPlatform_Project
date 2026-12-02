(function () {
  var slides = Array.prototype.slice.call(document.querySelectorAll(".slide"));
  var total = slides.length;
  var current = 0;

  var counterEl = document.getElementById("slideCounter");
  var progressEl = document.getElementById("progressFill");
  var dotsEl = document.getElementById("dotsNav");
  var prevBtn = document.getElementById("prevSlideBtn");
  var nextBtn = document.getElementById("nextSlideBtn");
  var overviewModal = document.getElementById("overviewModal");
  var overviewGrid = document.getElementById("overviewGrid");
  var openOverviewBtn = document.getElementById("openOverviewBtn");
  var closeOverviewBtn = document.getElementById("closeOverviewBtn");
  var fullscreenBtn = document.getElementById("fullscreenBtn");
  var themeToggleBtn = document.getElementById("themeToggleBtn");
  var printDeckBtn = document.getElementById("printDeckBtn");
  var erdZoomBtn = document.getElementById("erdZoomBtn");
  var erdZoomModal = document.getElementById("erdZoomModal");
  var closeErdZoomBtn = document.getElementById("closeErdZoomBtn");
  var erdZoomSlot = document.getElementById("erdZoomSlot");

  // Theme initialization (Light default per presentation readability, toggleable)
  try {
    var savedTheme = localStorage.getItem("vrp_slide_theme") || "light";
    if (savedTheme === "dark") {
      document.documentElement.setAttribute("data-theme", "dark");
    }
  } catch (e) {}

  function syncThemeBtn() {
    if (!themeToggleBtn) return;
    var isDark = document.documentElement.getAttribute("data-theme") === "dark";
    themeToggleBtn.setAttribute("aria-pressed", isDark ? "true" : "false");
    var lbl = themeToggleBtn.querySelector(".theme-label");
    if (lbl) lbl.textContent = isDark ? "Nền sáng" : "Nền tối";
  }
  syncThemeBtn();

  if (themeToggleBtn) {
    themeToggleBtn.addEventListener("click", function () {
      var isDark = document.documentElement.getAttribute("data-theme") === "dark";
      if (isDark) {
        document.documentElement.removeAttribute("data-theme");
        try { localStorage.setItem("vrp_slide_theme", "light"); } catch (e) {}
      } else {
        document.documentElement.setAttribute("data-theme", "dark");
        try { localStorage.setItem("vrp_slide_theme", "dark"); } catch (e) {}
      }
      syncThemeBtn();
    });
  }

  slides.forEach(function (slide, idx) {
    var dot = document.createElement("button");
    dot.type = "button";
    dot.className = "dot-btn";
    dot.setAttribute("aria-label", "Chuyển tới slide " + (idx + 1));
    dot.addEventListener("click", function () { goTo(idx); });
    dotsEl.appendChild(dot);

    var title = slide.getAttribute("data-title") || ("Slide " + (idx + 1));
    var card = document.createElement("button");
    card.type = "button";
    card.className = "overview-card";
    card.innerHTML = "<small>SLIDE " + String(idx + 1).padStart(2, "0") + "</small><strong>" + title + "</strong>";
    card.addEventListener("click", function () {
      goTo(idx);
      toggleOverview(false);
    });
    overviewGrid.appendChild(card);
  });

  function goTo(index) {
    if (index < 0) index = 0;
    if (index >= total) index = total - 1;
    current = index;

    slides.forEach(function (s, idx) {
      s.classList.toggle("is-active", idx === current);
      s.classList.toggle("is-prev", idx < current);
    });
    dotsEl.querySelectorAll(".dot-btn").forEach(function (d, idx) {
      d.classList.toggle("is-active", idx === current);
    });
    overviewGrid.querySelectorAll(".overview-card").forEach(function (c, idx) {
      c.classList.toggle("is-active", idx === current);
    });

    if (counterEl) counterEl.textContent = String(current + 1).padStart(2, "0") + " / " + String(total).padStart(2, "0");
    if (progressEl) progressEl.style.width = (((current + 1) / total) * 100).toFixed(2) + "%";
    if (prevBtn) prevBtn.disabled = current === 0;
    if (nextBtn) nextBtn.disabled = current === total - 1;

    try { history.replaceState(null, "", "#slide-" + (current + 1)); } catch (e) {}
  }

  function toggleOverview(force) {
    if (!overviewModal) return;
    var next = typeof force === "boolean" ? force : !overviewModal.classList.contains("is-open");
    overviewModal.classList.toggle("is-open", next);
  }

  function toggleErdZoom(force) {
    if (!erdZoomModal) return;
    var next = typeof force === "boolean" ? force : !erdZoomModal.classList.contains("is-open");
    if (next && erdZoomSlot) {
      var srcSvg = document.getElementById("erdMainSvg");
      if (srcSvg) erdZoomSlot.innerHTML = srcSvg.outerHTML;
    }
    erdZoomModal.classList.toggle("is-open", next);
  }

  if (prevBtn) prevBtn.addEventListener("click", function () { goTo(current - 1); });
  if (nextBtn) nextBtn.addEventListener("click", function () { goTo(current + 1); });
  if (openOverviewBtn) openOverviewBtn.addEventListener("click", function () { toggleOverview(true); });
  if (closeOverviewBtn) closeOverviewBtn.addEventListener("click", function () { toggleOverview(false); });
  if (erdZoomBtn) erdZoomBtn.addEventListener("click", function () { toggleErdZoom(true); });
  if (closeErdZoomBtn) closeErdZoomBtn.addEventListener("click", function () { toggleErdZoom(false); });
  if (printDeckBtn) printDeckBtn.addEventListener("click", function () { window.print(); });
  if (fullscreenBtn) {
    fullscreenBtn.addEventListener("click", function () {
      if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(function () {});
      else document.exitFullscreen().catch(function () {});
    });
  }

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      if (erdZoomModal && erdZoomModal.classList.contains("is-open")) {
        toggleErdZoom(false);
        return;
      }
      if (overviewModal && overviewModal.classList.contains("is-open")) {
        toggleOverview(false);
        return;
      }
    }
    if (e.key === "g" || e.key === "G") { toggleOverview(); return; }
    if (e.key === "t" || e.key === "T") { if (themeToggleBtn) themeToggleBtn.click(); return; }
    if (e.key === "f" || e.key === "F") { if (fullscreenBtn) fullscreenBtn.click(); return; }
    if (e.key === "ArrowRight" || e.key === " " || e.key === "PageDown") {
      e.preventDefault();
      goTo(current + 1);
    } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
      e.preventDefault();
      goTo(current - 1);
    } else if (e.key === "Home") {
      goTo(0);
    } else if (e.key === "End") {
      goTo(total - 1);
    }
  });

  // Touch swipe support for mobile/tablet
  var touchStartX = null;
  document.addEventListener("touchstart", function (e) {
    if (e.changedTouches && e.changedTouches[0]) touchStartX = e.changedTouches[0].clientX;
  }, { passive: true });
  document.addEventListener("touchend", function (e) {
    if (touchStartX === null || !e.changedTouches || !e.changedTouches[0]) return;
    var dx = e.changedTouches[0].clientX - touchStartX;
    touchStartX = null;
    if (Math.abs(dx) > 50) goTo(current + (dx < 0 ? 1 : -1));
  }, { passive: true });

  var m = /^#slide-(\d+)$/.exec(window.location.hash || "");
  goTo(m ? (parseInt(m[1], 10) - 1) : 0);
})();
