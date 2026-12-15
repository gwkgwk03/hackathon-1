/* Shared accessible interactions for CampusOne */
document.addEventListener("DOMContentLoaded", function () {
  // Mobile menu toggle
  const toggleBtn = document.getElementById("nav-toggle-btn");
  const navMenu = document.getElementById("nav-collapse");
  if (toggleBtn && navMenu) {
    toggleBtn.addEventListener("click", function () {
      const expanded = toggleBtn.getAttribute("aria-expanded") === "true";
      toggleBtn.setAttribute("aria-expanded", String(!expanded));
      navMenu.classList.toggle("open");
    });
  }

  // Confirmation prompts for critical actions (e.g. rejecting complaints, cancelling)
  document.querySelectorAll("[data-confirm]").forEach(function (el) {
    el.addEventListener("click", function (event) {
      const msg = el.getAttribute("data-confirm");
      if (msg && !window.confirm(msg)) {
        event.preventDefault();
      }
    });
  });

  // Demo credential quick-fill buttons on Login page
  document.querySelectorAll("[data-demo-email]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const emailInput = document.getElementById("login-email");
      const pwInput = document.getElementById("login-password");
      if (emailInput && pwInput) {
        emailInput.value = btn.getAttribute("data-demo-email") || "";
        pwInput.value = btn.getAttribute("data-demo-password") || "";
        emailInput.focus();
      }
    });
  });
});
