/* Print & copy-public-link interactions on the public portfolio page. */
document.addEventListener("DOMContentLoaded", () => {
  const printBtn = document.getElementById("printPortfolioBtn");
  if (printBtn) {
    printBtn.addEventListener("click", () => window.print());
  }

  const copyBtn = document.getElementById("copyPortfolioLinkBtn");
  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      const url = copyBtn.getAttribute("data-url") || window.location.href;
      const span = copyBtn.querySelector("span");
      const copiedLabel = copyBtn.getAttribute("data-copied-label") || "Copied!";
      const defaultLabel = copyBtn.getAttribute("data-default-label") || "Copy Link";
      try {
        await navigator.clipboard.writeText(url);
        if (span) span.textContent = copiedLabel;
        setTimeout(() => {
          if (span) span.textContent = defaultLabel;
        }, 1800);
      } catch (_err) {
        window.prompt(defaultLabel, url);
      }
    });
  }
});
