/* Campus Skill Exchange — Accessible Navigation & Local Rule-Based Tag Helper */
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

  document.querySelectorAll("[data-confirm]").forEach(function (el) {
    el.addEventListener("click", function (ev) {
      const msg = el.getAttribute("data-confirm");
      if (msg && !window.confirm(msg)) {
        ev.preventDefault();
      }
    });
  });

  function mergeTag(existingVal, tag) {
    const items = existingVal.split(",").map((s) => s.trim()).filter(Boolean);
    const exists = items.some((s) => s.toLowerCase() === tag.toLowerCase());
    if (!exists) {
      items.push(tag);
    }
    return items.join(", ");
  }

  // Quick manual tag buttons on Profile Editor
  document.querySelectorAll("[data-add-tag-target]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const targetId = btn.getAttribute("data-add-tag-target");
      const tag = btn.getAttribute("data-tag-value");
      const input = document.getElementById(targetId);
      if (input && tag) {
        input.value = mergeTag(input.value, tag);
      }
    });
  });

  // Local deterministic smart suggestions helper
  const suggestBtn = document.getElementById("skill-suggest-btn");
  const helperInput = document.getElementById("skill-helper-input");
  const preview = document.getElementById("skill-suggest-preview");
  const teachInput = document.getElementById("can-teach");
  const learnInput = document.getElementById("want-learn");
  const expInput = document.getElementById("exp-notes");

  if (suggestBtn && helperInput && preview) {
    suggestBtn.addEventListener("click", async function () {
      const csrf = document.querySelector('input[name="csrf_token"]');
      const url = suggestBtn.getAttribute("data-suggest-url");
      try {
        const res = await fetch(url, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": csrf ? csrf.value : "",
          },
          body: JSON.stringify({ text: helperInput.value }),
        });
        if (!res.ok) {
          preview.innerHTML = '<div class="alert alert-warning">Local helper could not run right now. Enter tags manually below.</div>';
          return;
        }
        const data = await res.json();
        const teach = data.can_teach || [];
        const learn = data.want_to_learn || [];
        const levels = data.stated_levels || [];

        let html = '<div class="alert alert-info">';
        html += "<strong>Local Demo Helper Suggestions (Rule-Based — review before saving):</strong><br>";
        html += "<span>" + (data.note || "") + "</span>";
        html += "<div style='margin-top:0.45rem;'><strong>Can teach:</strong> " + (teach.length ? teach.join(", ") : "None detected") + "</div>";
        html += "<div><strong>Want to learn:</strong> " + (learn.length ? learn.join(", ") : "None detected") + "</div>";
        if (levels.length) {
          html += "<div><strong>Explicit level stated:</strong> " + levels.join(", ") + "</div>";
        }
        if (teach.length || learn.length) {
          html += '<div style="margin-top:0.6rem;"><button type="button" id="apply-tags-btn" class="btn btn-primary btn-sm">Add Suggestions to Form</button></div>';
        }
        html += "</div>";
        preview.innerHTML = html;

        const applyBtn = document.getElementById("apply-tags-btn");
        if (applyBtn) {
          applyBtn.addEventListener("click", function () {
            teach.forEach((t) => { if (teachInput) teachInput.value = mergeTag(teachInput.value, t); });
            learn.forEach((l) => { if (learnInput) learnInput.value = mergeTag(learnInput.value, l); });
            if (expInput && levels.length && !expInput.value.trim()) {
              expInput.value = levels.join("; ");
            }
          });
        }
      } catch (_e) {
        preview.innerHTML = '<div class="alert alert-warning">Helper unavailable—you can still choose or type tags manually below.</div>';
      }
    });
  }
});
