/* Render Academic Ledger Chart.js visualizations from json_script payloads. */
document.addEventListener("DOMContentLoaded", () => {
  if (typeof Chart === "undefined") return;

  const styles = getComputedStyle(document.documentElement);
  const ink = styles.getPropertyValue("--color-ink").trim() || "#1B2E23";
  const accent = styles.getPropertyValue("--color-accent").trim() || "#2F6F4E";
  const seal = styles.getPropertyValue("--color-seal").trim() || "#A8322D";
  const ochre = styles.getPropertyValue("--color-ochre").trim() || "#B8872B";
  const line = styles.getPropertyValue("--color-line").trim() || "#D8CFB8";

  const palette = [accent, ink, ochre, seal, "#4C8C68", "#7A6A53", "#5B7D6A", "#8E5B3E"];

  const catEl = document.getElementById("categoryChartData");
  const catCanvas = document.getElementById("categoryChart");
  if (catEl && catCanvas) {
    const payload = JSON.parse(catEl.textContent);
    new Chart(catCanvas, {
      type: "doughnut",
      data: {
        labels: payload.labels,
        datasets: [
          {
            label: payload.datasetLabel,
            data: payload.values,
            backgroundColor: palette,
            borderColor: "#ffffff",
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom" },
        },
      },
    });
  }

  const yearEl = document.getElementById("yearChartData");
  const yearCanvas = document.getElementById("yearChart");
  if (yearEl && yearCanvas) {
    const payload = JSON.parse(yearEl.textContent);
    new Chart(yearCanvas, {
      type: "bar",
      data: {
        labels: payload.labels,
        datasets: [
          {
            label: payload.datasetLabel,
            data: payload.values,
            backgroundColor: accent,
            borderColor: ink,
            borderWidth: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: {
            beginAtZero: true,
            ticks: { precision: 0 },
            grid: { color: line },
          },
          x: {
            grid: { display: false },
          },
        },
        plugins: {
          legend: { display: false },
        },
      },
    });
  }

  const prodiEl = document.getElementById("prodiChartData");
  const prodiCanvas = document.getElementById("prodiChart");
  if (prodiEl && prodiCanvas) {
    const payload = JSON.parse(prodiEl.textContent);
    new Chart(prodiCanvas, {
      type: "bar",
      data: {
        labels: payload.labels,
        datasets: [
          {
            label: payload.datasetLabel,
            data: payload.values,
            backgroundColor: ink,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: {
            beginAtZero: true,
            ticks: { precision: 0 },
            grid: { color: line },
          },
          x: { grid: { display: false } },
        },
        plugins: {
          legend: { display: false },
        },
      },
    });
  }
});
