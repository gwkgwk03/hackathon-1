/* CampusFix Vanilla JS interactions */
document.addEventListener("DOMContentLoaded", function () {
  const toggleBtn = document.getElementById("nav-toggle-btn");
  const navCollapse = document.getElementById("nav-collapse");
  if (toggleBtn && navCollapse) {
    toggleBtn.addEventListener("click", function () {
      const expanded = toggleBtn.getAttribute("aria-expanded") === "true";
      toggleBtn.setAttribute("aria-expanded", String(!expanded));
      navCollapse.classList.toggle("open");
    });
  }

  document.querySelectorAll("[data-demo-email]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const emailEl = document.getElementById("login-email");
      const pwEl = document.getElementById("login-password");
      if (emailEl && pwEl) {
        emailEl.value = btn.getAttribute("data-demo-email") || "";
        pwEl.value = btn.getAttribute("data-demo-password") || "";
      }
    });
  });
});
