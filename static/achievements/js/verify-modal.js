/* Populate and configure the admin verification approve/reject modal. */
document.addEventListener("DOMContentLoaded", () => {
  const modalEl = document.getElementById("verifyActionModal");
  if (!modalEl) return;

  const form = document.getElementById("verifyActionForm");
  const actionInput = document.getElementById("verifyActionType");
  const targetName = document.getElementById("verifyTargetName");
  const noteInput = document.getElementById("verifyAdminNote");
  const submitBtn = document.getElementById("verifySubmitBtn");

  modalEl.addEventListener("show.bs.modal", (event) => {
    const trigger = event.relatedTarget;
    if (!trigger) return;

    const url = trigger.getAttribute("data-verify-url") || "";
    const action = trigger.getAttribute("data-verify-action") || "approve";
    const name = trigger.getAttribute("data-verify-name") || "";

    form.setAttribute("action", url);
    actionInput.value = action;
    targetName.textContent = name;
    noteInput.value = "";

    if (action === "reject") {
      submitBtn.className = "btn btn-sm btn-ledger-seal";
      submitBtn.textContent = submitBtn.getAttribute("data-reject-label") || "Reject";
    } else {
      submitBtn.className = "btn btn-sm btn-ledger-primary";
      submitBtn.textContent = submitBtn.getAttribute("data-approve-label") || "Approve";
    }
  });
});
