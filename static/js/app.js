document.addEventListener("DOMContentLoaded", () => {
  // Restore submit button state if restored from browser back/forward cache
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    document.querySelectorAll("button[type='submit'][disabled], input[type='submit'][disabled]").forEach((btn) => {
      btn.disabled = false;
    });
  });

  // Shared native <dialog> confirmation for forms marked with data-confirm-message
  const confirmDialog = document.getElementById("confirmActionDialog");
  const confirmMsg = document.getElementById("confirmDialogMessage");
  const confirmBtn = confirmDialog ? confirmDialog.querySelector("[data-dialog-confirm]") : null;
  const cancelBtn = confirmDialog ? confirmDialog.querySelector("[data-dialog-cancel]") : null;
  let pendingForm = null;

  if (confirmDialog && confirmBtn && cancelBtn) {
    cancelBtn.addEventListener("click", () => {
      pendingForm = null;
      confirmDialog.close();
    });
    confirmBtn.addEventListener("click", () => {
      const formToSubmit = pendingForm;
      pendingForm = null;
      confirmDialog.close();
      if (formToSubmit) {
        formToSubmit.dataset.confirmed = "true";
        formToSubmit.requestSubmit();
      }
    });
  }

  // Confirmation + double-submit guard on POST forms
  document.querySelectorAll("form[method='post'], form[method='POST']").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm-message");
      if (
        message &&
        form.dataset.confirmed !== "true" &&
        confirmDialog &&
        typeof confirmDialog.showModal === "function"
      ) {
        event.preventDefault();
        pendingForm = form;
        if (confirmMsg) confirmMsg.textContent = message;
        confirmDialog.showModal();
        return;
      }

      const submitBtn = form.querySelector("button[type='submit'], input[type='submit']");
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.dataset.originalText = submitBtn.textContent || submitBtn.value || "";
        submitBtn.disabled = true;
      }
    });
  });

  // Native <dialog> confirmation support for explicit dialog triggers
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
        pendingForm = null;
        dialog.close();
      }
    });
  });
});
