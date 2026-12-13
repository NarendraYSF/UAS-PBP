/* Populate and open the shared Bootstrap delete confirmation modal. */
document.addEventListener("DOMContentLoaded", () => {
  const modalEl = document.getElementById("ledgerDeleteModal");
  if (!modalEl) return;
  const form = document.getElementById("ledgerDeleteForm");
  const targetName = document.getElementById("ledgerDeleteTargetName");

  modalEl.addEventListener("show.bs.modal", (event) => {
    const trigger = event.relatedTarget;
    if (!trigger) return;
    const url = trigger.getAttribute("data-delete-url") || "";
    const name = trigger.getAttribute("data-delete-name") || "";
    if (form) form.setAttribute("action", url);
    if (targetName) targetName.textContent = name;
  });
});
