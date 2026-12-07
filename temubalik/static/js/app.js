/* Pencegah pengiriman formulir ganda (double-submit) yang aman dengan tombol Back. */
(function () {
  "use strict";

  function lockFormSubmit(event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement)) {
      return;
    }

    var submitButtons = form.querySelectorAll('button[type="submit"], input[type="submit"]');
    submitButtons.forEach(function (btn) {
      if (btn.getAttribute("data-loading") === "true") {
        event.preventDefault();
        return;
      }
      btn.setAttribute("data-loading", "true");
      btn.disabled = true;
      if (btn.tagName === "BUTTON") {
        btn.setAttribute("data-original-label", btn.textContent || "");
        var loadingText = btn.getAttribute("data-loading-text") || "Memproses...";
        btn.textContent = loadingText;
      }
    });
  }

  function unlockForms() {
    var buttons = document.querySelectorAll('[data-loading="true"]');
    buttons.forEach(function (btn) {
      btn.removeAttribute("data-loading");
      btn.disabled = false;
      var original = btn.getAttribute("data-original-label");
      if (original && btn.tagName === "BUTTON") {
        btn.textContent = original;
      }
    });
  }

  document.addEventListener("submit", lockFormSubmit);
  window.addEventListener("pageshow", unlockForms);
})();
