/* AJAX bookmark toggle with micro-animation, falling back cleanly if fetch fails. */
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".js-bookmark-form").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const btn = form.querySelector(".bookmark-toggle");
      const icon = btn ? btn.querySelector("i") : null;
      const labelSpan = btn ? btn.querySelector("span") : null;
      const csrfInput = form.querySelector("input[name='csrfmiddlewaretoken']");

      try {
        const res = await fetch(form.action, {
          method: "POST",
          headers: {
            "X-Requested-With": "XMLHttpRequest",
            "X-CSRFToken": csrfInput ? csrfInput.value : "",
            "Accept": "application/json",
          },
        });
        if (!res.ok) {
          form.submit();
          return;
        }
        const data = await res.json();
        if (btn && icon) {
          btn.classList.toggle("is-active", Boolean(data.bookmarked));
          icon.classList.toggle("bi-bookmark-fill", Boolean(data.bookmarked));
          icon.classList.toggle("bi-bookmark", !data.bookmarked);
          if (labelSpan && data.label) {
            labelSpan.textContent = data.label;
          }
        }
      } catch (_err) {
        form.submit();
      }
    });
  });
});
