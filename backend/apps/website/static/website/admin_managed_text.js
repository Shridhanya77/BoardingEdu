(function () {
  function bindCounter(field) {
    const limit = parseInt(field.getAttribute("maxlength") || field.dataset.charLimit || "0", 10);
    if (!limit) return;
    let counter = field.closest(".form-row")?.querySelector("[data-cms-char-counter] .cms-char-count");
    if (!counter) {
      counter = field.parentElement?.querySelector(".cms-char-count");
    }
    const limitMsg = field.closest(".form-row")?.querySelector(".cms-char-limit-msg");

    function update() {
      const used = field.value.length;
      if (counter) {
        counter.textContent = used + " / " + limit;
      }
      if (limitMsg) {
        limitMsg.hidden = used < limit;
      }
      if (used > limit) {
        field.value = field.value.slice(0, limit);
      }
    }

    field.addEventListener("input", function () {
      if (field.value.length > limit) {
        field.value = field.value.slice(0, limit);
      }
      update();
    });
    field.addEventListener("keydown", function (event) {
      const allowed = ["Backspace", "Delete", "ArrowLeft", "ArrowRight", "Tab", "Home", "End"];
      if (allowed.includes(event.key) || event.ctrlKey || event.metaKey) {
        return;
      }
      if (field.value.length >= limit && field.selectionStart === field.selectionEnd) {
        event.preventDefault();
      }
    });
    update();
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-char-limit]").forEach(bindCounter);
  });
})();