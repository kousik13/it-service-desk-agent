document.addEventListener("DOMContentLoaded", function () {
  // Dashboard category chart
  const chartCanvas = document.getElementById("categoryDistributionChart");
  if (chartCanvas && typeof Chart !== "undefined") {
    const rawCounts = chartCanvas.getAttribute("data-counts");
    try {
      const counts = JSON.parse(rawCounts || "{}");
      const labels = Object.keys(counts);
      const values = Object.values(counts);
      new Chart(chartCanvas.getContext("2d"), {
        type: "doughnut",
        data: {
          labels: labels,
          datasets: [
            {
              data: values,
              backgroundColor: ["#2563eb", "#0ea5e9", "#10b981", "#f59e0b", "#64748b"],
              borderWidth: 1,
              borderColor: "#ffffff"
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: {
              position: "bottom",
              labels: { boxWidth: 12, padding: 14 }
            }
          }
        }
      });
    } catch (err) {
      console.warn("Unable to render category chart", err);
    }
  }

  // Override reason validation
  const overrideForm = document.getElementById("overrideForm");
  if (overrideForm) {
    overrideForm.addEventListener("submit", function (event) {
      const reasonInput = document.getElementById("override_reason");
      if (reasonInput && reasonInput.value.trim().length < 5) {
        event.preventDefault();
        reasonInput.classList.add("is-invalid");
        reasonInput.focus();
      }
    });
  }

  // Loading indicator when analyzing a ticket
  const analyzeForm = document.getElementById("analyzeTicketForm");
  if (analyzeForm) {
    analyzeForm.addEventListener("submit", function () {
      const btn = analyzeForm.querySelector("button[type='submit']");
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Running Triage & RAG...';
      }
    });
  }
});
