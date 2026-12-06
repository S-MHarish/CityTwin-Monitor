/**
 * CityTwin AI — Phase 5 Flood Intelligence Controller
 * Connects overview cards, rainfall & risk Chart.js charts, hotspot table,
 * hypothetical rainfall simulator, and rule-based mitigation recommendations.
 */

window.CityTwinFlood = (function () {
  "use strict";

  const loadingBanner = document.getElementById("floodLoadingBanner");
  const errorBanner = document.getElementById("floodErrorBanner");
  const refreshBtn = document.getElementById("refreshFloodBtn");
  const statusPill = document.getElementById("floodStatusPill");
  const rainPill = document.getElementById("floodRainPill");

  const rainCountEl = document.getElementById("floodRainCount");
  const zonesCountEl = document.getElementById("floodZonesCount");
  const highCountEl = document.getElementById("floodHighCount");
  const rainSourceBadge = document.getElementById("floodRainSourceBadge");

  const hotspotTableBody = document.getElementById("floodHotspotTableBody");
  const recommendationsList = document.getElementById("floodRecommendationsList");

  const simForm = document.getElementById("floodSimForm");
  const simZoneSelect = document.getElementById("floodSimZoneSelect");
  const simMultInput = document.getElementById("floodSimMultInput");
  const simAddInput = document.getElementById("floodSimAddInput");
  const simComparisonBox = document.getElementById("floodSimComparisonBox");

  const charts = {};

  function setPill(el, status) {
    if (!el) return;
    const norm = (status || "UNAVAILABLE").toLowerCase();
    el.textContent = status || "UNAVAILABLE";
    el.className = "source-pill status-" + norm;
  }

  function renderChart(canvasId, config) {
    if (typeof Chart === "undefined") return;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    if (charts[canvasId]) {
      charts[canvasId].destroy();
    }
    charts[canvasId] = new Chart(canvas.getContext("2d"), config);
  }

  function renderCharts(analytics) {
    const baseOptions = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#94a8c8" } } },
      scales: {
        x: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
        y: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
      },
    };

    const timeline = analytics.rainfall_timeline || {};
    renderChart("chartFloodRainfall", {
      type: "line",
      data: {
        labels: timeline.labels || [],
        datasets: [{
          label: "Precipitation (mm)",
          data: timeline.precipitation_mm || [],
          borderColor: "#06b6d4",
          backgroundColor: "rgba(6, 182, 212, 0.2)",
          fill: true,
          tension: 0.3,
        }],
      },
      options: baseOptions,
    });

    renderChart("chartFloodRiskByZone", {
      type: "bar",
      data: {
        labels: analytics.zone_labels || [],
        datasets: [{
          label: "Modelled Risk Indicator (0–100)",
          data: analytics.risk_score_by_zone || [],
          backgroundColor: "#f97316",
          borderRadius: 6,
        }],
      },
      options: baseOptions,
    });

    const dist = analytics.risk_category_distribution || {};
    const distLabels = Object.keys(dist).filter((k) => dist[k] > 0);
    renderChart("chartFloodDist", {
      type: "doughnut",
      data: {
        labels: distLabels,
        datasets: [{
          data: distLabels.map((k) => dist[k]),
          backgroundColor: ["#22c55e", "#eab308", "#f97316", "#ef4444", "#647a9c"],
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: "#94a8c8" } } },
      },
    });
  }

  function renderHotspots(hotspotData) {
    const hotspots = hotspotData.hotspots || [];
    hotspotTableBody.innerHTML = "";
    if (hotspots.length === 0) {
      hotspotTableBody.innerHTML = '<tr><td colspan="6">No flood assessment records available.</td></tr>';
      return;
    }

    hotspots.forEach((h) => {
      const tr = document.createElement("tr");
      const factors = (h.contributing_factors || []).slice(0, 2).join("; ");
      tr.innerHTML = `
        <td>${h.rank}</td>
        <td><strong>${h.zone_name}</strong></td>
        <td>${h.risk_score !== null ? h.risk_score : "N/A"}</td>
        <td>${h.risk_category}</td>
        <td>${factors}</td>
        <td>${h.confidence}</td>
      `;
      hotspotTableBody.appendChild(tr);
    });
  }

  function renderRecommendations(recData) {
    const recs = recData.recommendations || [];
    recommendationsList.innerHTML = "";
    recs.forEach((r) => {
      const li = document.createElement("li");
      li.className = "module-item";
      li.innerHTML = `
        <div>
          <strong>${r.zone_name}</strong> <small style="color:var(--accent-cyan)">(${r.trigger})</small><br>
          <span style="color:var(--text-secondary)">${r.recommendation}</span>
        </div>
        <span class="module-status ${r.priority === "High" ? "planned" : "active"}">${r.priority}</span>
      `;
      recommendationsList.appendChild(li);
    });
  }

  function populateZoneSelect(zones) {
    if (!simZoneSelect) return;
    const prev = simZoneSelect.value;
    simZoneSelect.innerHTML = "";
    (zones || []).forEach((z) => {
      const opt = document.createElement("option");
      opt.value = z.zone_id;
      opt.textContent = z.zone_name;
      simZoneSelect.appendChild(opt);
    });
    if (prev) simZoneSelect.value = prev;
  }

  async function runSimulation(event) {
    if (event) event.preventDefault();
    if (!simZoneSelect.value) return;

    try {
      const resp = await fetch("/api/flood/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          zone_id: simZoneSelect.value,
          rainfall_multiplier: Number(simMultInput.value),
          additional_rainfall_mm: Number(simAddInput.value),
        }),
      });
      const payload = await resp.json();
      if (!resp.ok || !payload.success) {
        throw new Error(payload.message || "Simulation failed.");
      }

      const d = payload.data;
      const scenarios = d.scenarios || [];
      simComparisonBox.innerHTML = `
        <div class="zone-detail-card">
          <h4>${d.zone_name} — Hypothetical Rainfall Scenarios</h4>
          ${scenarios.map((s) => `
            <div class="zone-meta-row">
              <strong>${s.scenario_name}:</strong> ${s.scenario_rainfall_mm} mm &rarr; Score ${s.modelled_risk_score ?? "N/A"} (${s.risk_category})
              ${s.difference_from_baseline !== null ? `[${s.difference_from_baseline >= 0 ? "+" : ""}${s.difference_from_baseline}]` : ""}
            </div>
          `).join("")}
          <div class="zone-meta-row" style="color:var(--text-muted)">${d.disclaimer}</div>
        </div>
      `;

      renderChart("chartFloodSim", {
        type: "bar",
        data: {
          labels: scenarios.map((s) => s.scenario_name),
          datasets: [{
            label: "Modelled Risk Indicator (Hypothetical)",
            data: scenarios.map((s) => s.modelled_risk_score ?? 0),
            backgroundColor: ["#22c55e", "#f97316", "#ef4444"],
            borderRadius: 6,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: "#94a8c8" } } },
          scales: {
            x: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
            y: { min: 0, max: 100, ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
          },
        },
      });
    } catch (err) {
      simComparisonBox.innerHTML = `<div class="zone-empty-state" style="color:#fca5a5;">${err.message}</div>`;
    }
  }

  async function loadFloodDashboard() {
    loadingBanner.classList.remove("hidden");
    errorBanner.classList.add("hidden");

    try {
      const [ovRes, anRes, hsRes, recRes, zonesRes] = await Promise.all([
        fetch("/api/flood/overview").then((r) => r.json()),
        fetch("/api/flood/analytics").then((r) => r.json()),
        fetch("/api/flood/hotspots").then((r) => r.json()),
        fetch("/api/flood/recommendations").then((r) => r.json()),
        fetch("/api/flood/zones").then((r) => r.json()),
      ]);

      if (!ovRes.success) throw new Error(ovRes.message || "Flood overview failed");

      const ov = ovRes.data;
      setPill(statusPill, ov.current_data_availability);
      setPill(rainPill, ov.current_data_availability);

      rainCountEl.textContent = ov.available_rainfall_observations ?? 0;
      zonesCountEl.textContent = ov.zones_analyzed ?? 0;
      highCountEl.textContent = ov.high_indicator_zones_count ?? 0;
      rainSourceBadge.textContent = ov.data_source || "Open-Meteo";

      if (anRes.success) renderCharts(anRes.data);
      if (hsRes.success) renderHotspots(hsRes.data);
      if (recRes.success) renderRecommendations(recRes.data);
      if (zonesRes.success) {
        populateZoneSelect(zonesRes.data.zones);
        await runSimulation();
      }
    } catch (err) {
      errorBanner.textContent = "Flood Intelligence error: " + err.message;
      errorBanner.classList.remove("hidden");
    } finally {
      loadingBanner.classList.add("hidden");
    }
  }

  function init() {
    if (refreshBtn) {
      refreshBtn.addEventListener("click", loadFloodDashboard);
    }
    if (simForm) {
      simForm.addEventListener("submit", runSimulation);
    }
    loadFloodDashboard();
  }

  return {
    init,
    refresh: loadFloodDashboard,
  };
})();
