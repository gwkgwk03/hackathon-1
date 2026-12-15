/* Local rule-based smart suggestions client helper for Campus Skill Exchange */
document.addEventListener("DOMContentLoaded", function () {
  const suggestBtn = document.getElementById("skill-suggest-btn");
  const freeText = document.getElementById("skill-helper-input");
  const previewBox = document.getElementById("skill-suggest-preview");
  const teachInput = document.getElementById("sk-can-teach");
  const learnInput = document.getElementById("sk-want-learn");
  const expInput = document.getElementById("sk-exp-notes");

  if (!suggestBtn || !freeText || !previewBox) {
    return;
  }

  function mergeTags(existingValue, newTags) {
    const current = existingValue
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const seen = new Set(current.map((s) => s.toLowerCase()));
    newTags.forEach((tag) => {
      if (!seen.has(tag.toLowerCase())) {
        seen.add(tag.toLowerCase());
        current.push(tag);
      }
    });
    return current.join(", ");
  }

  suggestBtn.addEventListener("click", async function () {
    const csrfInput = document.querySelector('input[name="csrf_token"]');
    const csrf = csrfInput ? csrfInput.value : "";
    const url = suggestBtn.getAttribute("data-suggest-url");

    try {
      const resp = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrf,
        },
        body: JSON.stringify({ text: freeText.value }),
      });
      if (!resp.ok) {
        previewBox.innerHTML = '<div class="alert alert-warning">Could not compute suggestions right now. You can still enter tags manually below.</div>';
        return;
      }
      const data = await resp.json();
      const teachList = data.can_teach || [];
      const learnList = data.want_to_learn || [];
      const levels = data.stated_levels || [];

      let html = '<div class="alert alert-info">';
      html += "<strong>Local Rule-Based Suggestions (Review before saving):</strong><br>";
      html += "<span>" + (data.note || "") + "</span><br>";
      html += "<div style='margin-top:0.5rem;'><strong>Suggested Can teach:</strong> " + (teachList.length ? teachList.join(", ") : "None detected") + "</div>";
      html += "<div><strong>Suggested Want to learn:</strong> " + (learnList.length ? learnList.join(", ") : "None detected") + "</div>";
      if (levels.length) {
        html += "<div><strong>Explicit level mentioned:</strong> " + levels.join(", ") + "</div>";
      }
      if (teachList.length || learnList.length) {
        html += '<div class="actions-row" style="margin-top:0.6rem;">';
        html += '<button type="button" id="apply-suggestions-btn" class="btn btn-primary btn-sm">Copy Suggestions into Form Below</button>';
        html += "</div>";
      }
      html += "</div>";
      previewBox.innerHTML = html;

      const applyBtn = document.getElementById("apply-suggestions-btn");
      if (applyBtn) {
        applyBtn.addEventListener("click", function () {
          if (teachInput && teachList.length) {
            teachInput.value = mergeTags(teachInput.value, teachList);
          }
          if (learnInput && learnList.length) {
            learnInput.value = mergeTags(learnInput.value, learnList);
          }
          if (expInput && levels.length && !expInput.value.trim()) {
            expInput.value = levels.join("; ");
          }
        });
      }
    } catch (_err) {
      previewBox.innerHTML = '<div class="alert alert-warning">Local helper unavailable. Enter your skill tags manually below.</div>';
    }
  });
});
