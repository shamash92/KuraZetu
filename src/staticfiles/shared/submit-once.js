document.querySelectorAll("form[data-submit-once]").forEach((form) => {
  const button = form.querySelector("button[type=submit]");
  const label = button.textContent;
  form.addEventListener("submit", () => {
    button.disabled = true;
    button.textContent = button.dataset.busyLabel;
  });
  // The Back button can restore this page with the button still disabled.
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    button.disabled = false;
    button.textContent = label;
  });
});
