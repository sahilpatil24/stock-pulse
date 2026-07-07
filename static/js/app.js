document.addEventListener("DOMContentLoaded", () => {
  // Prevent accidental double-submission on POST forms
  document.querySelectorAll("form[method='post'], form[method='POST']").forEach((form) => {
    form.addEventListener("submit", () => {
      const submitBtn = form.querySelector("button[type='submit'], input[type='submit']");
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.dataset.originalText = submitBtn.textContent || submitBtn.value || "";
        submitBtn.disabled = true;
      }
    });
  });

  // Native <dialog> confirmation support for destructive actions
  document.querySelectorAll("[data-confirm-dialog]").forEach((trigger) => {
    trigger.addEventListener("click", (event) => {
      const dialogId = trigger.getAttribute("data-confirm-dialog");
      const dialog = dialogId ? document.getElementById(dialogId) : null;
      if (dialog && typeof dialog.showModal === "function") {
        event.preventDefault();
        dialog.showModal();
      }
    });
  });

  document.querySelectorAll("dialog[data-close-on-cancel]").forEach((dialog) => {
    dialog.addEventListener("click", (event) => {
      const rect = dialog.getBoundingClientRect();
      const outside =
        event.clientX < rect.left ||
        event.clientX > rect.right ||
        event.clientY < rect.top ||
        event.clientY > rect.bottom;
      if (outside) {
        dialog.close();
      }
    });
  });
});
