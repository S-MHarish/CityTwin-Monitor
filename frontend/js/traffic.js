/**
 * CityTwin AI — Phase 4 Traffic Intelligence Controller
 * Connects overview cards, Chart.js analytics, hotspot table, scenario simulator, and recommendations.
 */

window.CityTwinTraffic = (function () {
  "use strict";

  const loadingBanner = document.getElementById("trafficLoadingBanner");
  const errorBanner = document.getElementById("trafficErrorBanner");
  const refreshBtn = document.getElementById("refreshTrafficBtn");
  const statusPill = document.getElementById("trafficStatusPill");
  const zonesPill = document.getElementById("trafficZonesPill");

  const totalZonesEl = document.getElementById("trafficTotalZones");
  const highZonesEl = document.getElementById("trafficHighZones");
  const avgScoreEl = document.getElementById("trafficAvgScore");
  const obsCountEl = document.getElementById("trafficObsCount");
  const sourceNoteEl = document.getElementById("trafficSourceNote");

  const hotspotCountBadge = document.getElementById("hotspotCountBadge");
  const hotspotTableBody = document.getElementById("hotspotTableBody");
  const recommendationsList = document.getElementById("trafficRecommendationsList");

  const simForm = document.getElementById("trafficSimForm");
  const simZoneSelect = document.getElementById("simZoneSelect");
  const simDemandInput = document.getElementById("simDemandInput");
  const simCapacityInput = document.getElementById("simCapacityInput");
  const simComparisonBox = document.getElementById("simComparisonBox");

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

  function renderAnalyticsCharts(analytics) {
    const labels = analytics.labels || [];
    const baseOptions = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#94a8c8" } } },
      scales: {
        x: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
        y: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
      },
    };

    renderChart("chartCongestionByZone", {
      type: "bar",
      data: {
        labels,
        datasets: [{
          label: "Congestion Score (0–100)",
          data: analytics.congestion_by_zone || [],
          backgroundColor: "#00d4ff",
          borderRadius: 6,
        }],
      },
      options: baseOptions,
    });

    renderChart("chartVehiclesByZone", {
      type: "bar",
      data: {
        labels,
        datasets: [{
          label: "Vehicle Count (Demo)",
          data: analytics.vehicle_count_by_zone || [],
          backgroundColor: "#3b82f6",
          borderRadius: 6,
        }],
      },
      options: baseOptions,
    });

    const dist = analytics.category_distribution || {};
    const distLabels = Object.keys(dist).filter((k) => dist[k] > 0);
    renderChart("chartCategoryDist", {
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

    renderChart("chartSpeedByZone", {
      type: "line",
      data: {
        labels,
        datasets: [{
          label: "Avg Speed (km/h)",
          data: analytics.average_speed_by_zone || [],
          borderColor: "#22c55e",
          backgroundColor: "rgba(34, 197, 94, 0.18)",
          fill: true,
          tension: 0.3,
        }],
      },
      options: baseOptions,
    });
  }

  function renderHotspots(hotspotData) {
    const hotspots = hotspotData.hotspots || [];
    hotspotCountBadge.textContent = `${hotspots.length} Hotspots`;
    hotspotTableBody.innerHTML = "";

    if (hotspots.length === 0) {
      hotspotTableBody.innerHTML = '<tr><td colspan="6">No zones exceed the current congestion threshold.</td></tr>';
      return;
    }

    hotspots.forEach((h) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${h.rank}</td>
        <td><strong>${h.zone_name}</strong></td>
        <td>${h.congestion_category}</td>
        <td>${h.congestion_score}</td>
        <td>${(h.observation_time || "").slice(0, 16).replace("T", " ")}</td>
        <td>${h.data_status}</td>
      `;
      hotspotTableBody.appendChild(tr);
    });
  }

  function renderRecommendations(recData) {
    const recs = recData.recommendations || [];
    recommendationsList.innerHTML = "";
    if (recs.length === 0) {
      recommendationsList.innerHTML = '<li class="module-item"><span>No recommendations available.</span></li>';
      return;
    }

    recs.forEach((r) => {
      const li = document.createElement("li");
      li.className = "module-item";
      li.innerHTML = `
        <div>
          <strong>${r.zone_name}</strong> <small style="color:var(--accent-cyan)">(${r.trigger_metric})</small><br>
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
      const resp = await fetch("/api/traffic/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          zone_id: simZoneSelect.value,
          demand_change_pct: Number(simDemandInput.value),
          capacity_change_pct: Number(simCapacityInput.value),
        }),
      });
      const payload = await resp.json();
      if (!resp.ok || !payload.success) {
        throw new Error(payload.message || "Simulation failed.");
      }

      const d = payload.data;
      const base = d.baseline_scenario;
      const mod = d.modified_scenario;

      simComparisonBox.innerHTML = `
        <div class="zone-detail-card">
          <h4>${d.zone_name} — Scenario Estimate</h4>
          <div class="zone-meta-row"><strong>Baseline:</strong> Demand ${base.demand_vehicles}, Utilization ${base.road_utilization_pct}%, Score ${base.congestion_score} (${base.congestion_category})</div>
          <div class="zone-meta-row"><strong>Modified:</strong> Demand ${mod.estimated_demand_vehicles}, Utilization ${mod.estimated_road_utilization_pct}%, Score ${mod.modelled_congestion_score} (${mod.congestion_category})</div>
          <div class="zone-meta-row"><strong>Category Changed:</strong> ${mod.category_changed ? "Yes" : "No"}</div>
          <div class="zone-meta-row" style="color:var(--text-muted)">${d.disclaimer}</div>
        </div>
      `;

      renderChart("chartSimComparison", {
        type: "bar",
        data: {
          labels: ["Road Utilization (%)", "Congestion Score"],
          datasets: [
            {
              label: "Baseline (Synthetic)",
              data: [base.road_utilization_pct, base.congestion_score],
              backgroundColor: "#3b82f6",
              borderRadius: 6,
            },
            {
              label: "Modified Estimate",
              data: [mod.estimated_road_utilization_pct, mod.modelled_congestion_score],
              backgroundColor: "#00d4ff",
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: "#94a8c8" } } },
          scales: {
            x: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
            y: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
          },
        },
      });
    } catch (err) {
      simComparisonBox.innerHTML = `<div class="zone-empty-state" style="color:#fca5a5;">${err.message}</div>`;
    }
  }

  async function loadTrafficDashboard() {
    loadingBanner.classList.remove("hidden");
    errorBanner.classList.add("hidden");

    try {
      const [ovRes, anRes, hsRes, recRes, zonesRes] = await Promise.all([
        fetch("/api/traffic/overview").then((r) => r.json()),
        fetch("/api/traffic/analytics").then((r) => r.json()),
        fetch("/api/traffic/hotspots").then((r) => r.json()),
        fetch("/api/traffic/recommendations").then((r) => r.json()),
        fetch("/api/traffic/zones").then((r) => r.json()),
      ]);

      if (!ovRes.success) throw new Error(ovRes.message || "Traffic overview failed");

      const ov = ovRes.data;
      setPill(statusPill, ov.data_status);
      setPill(zonesPill, ov.data_status);

      totalZonesEl.textContent = ov.total_monitored_zones ?? 0;
      highZonesEl.textContent = ov.high_congestion_zones_count ?? 0;
      avgScoreEl.textContent = ov.average_congestion_score !== null ? ov.average_congestion_score : "Unavailable";
      obsCountEl.textContent = ov.available_observations_count ?? 0;
      sourceNoteEl.textContent = ov.data_source || "Synthetic demonstration dataset";

      if (anRes.success) renderAnalyticsCharts(anRes.data);
      if (hsRes.success) renderHotspots(hsRes.data);
      if (recRes.success) renderRecommendations(recRes.data);
      if (zonesRes.success) {
        populateZoneSelect(zonesRes.data.zones);
        await runSimulation();
      }
    } catch (err) {
      errorBanner.textContent = "Traffic Intelligence error: " + err.message;
      errorBanner.classList.remove("hidden");
    } finally {
      loadingBanner.classList.add("hidden");
    }
  }

  function init() {
    if (refreshBtn) {
      refreshBtn.addEventListener("click", loadTrafficDashboard);
    }
    if (simForm) {
      simForm.addEventListener("submit", runSimulation);
    }
    loadTrafficDashboard();
  }

  return {
    init,
    refresh: loadTrafficDashboard,
  };
})();
