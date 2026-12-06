/** CityTwin AI — Phase 6 Energy Intelligence Controller */

window.CityTwinEnergy = (function () {
  "use strict";

  const loadingBanner = document.getElementById("energyLoadingBanner");
  const errorBanner = document.getElementById("energyErrorBanner");
  const refreshBtn = document.getElementById("refreshEnergyBtn");
  const statusPill = document.getElementById("energyStatusPill");
  const kpiStatus = document.getElementById("energyKpiStatus");
  const simForm = document.getElementById("energySimForm");
  const simZoneSelect = document.getElementById("energySimZoneSelect");
  const charts = {};

  function setPill(el, status) {
    if (!el) return;
    el.textContent = status || "UNAVAILABLE";
    el.className = "source-pill status-" + (status || "UNAVAILABLE").toLowerCase();
  }

  function renderChart(id, config) {
    if (typeof Chart === "undefined") return;
    const canvas = document.getElementById(id);
    if (!canvas) return;
    if (charts[id]) charts[id].destroy();
    charts[id] = new Chart(canvas.getContext("2d"), config);
  }

  function chartOptions() {
    return {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#94a8c8" } } },
      scales: {
        x: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
        y: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,0.08)" } },
      },
    };
  }

  function renderCharts(analytics) {
    const labels = analytics.labels || [];
    renderChart("chartEnergyConsumption", {
      type: "bar",
      data: { labels, datasets: [{ label: "Consumption (kWh)", data: analytics.consumption_by_zone, backgroundColor: "#00d4ff", borderRadius: 6 }] },
      options: chartOptions(),
    });
    renderChart("chartEnergyRenewable", {
      type: "bar",
      data: { labels, datasets: [
        { label: "Renewable (kWh)", data: analytics.renewable_by_zone, backgroundColor: "#22c55e", borderRadius: 6 },
        { label: "Non-Renewable (kWh)", data: analytics.nonrenewable_by_zone, backgroundColor: "#647a9c", borderRadius: 6 },
      ] },
      options: chartOptions(),
    });
    renderChart("chartEnergyDemand", {
      type: "bar",
      data: { labels, datasets: [{ label: "Peak Demand (kW)", data: analytics.peak_demand_by_zone, backgroundColor: "#f97316", borderRadius: 6 }] },
      options: chartOptions(),
    });
    renderChart("chartEnergyEmissions", {
      type: "line",
      data: { labels, datasets: [{ label: "Estimated Emissions (kg CO2e)", data: analytics.emissions_by_zone, borderColor: "#ef4444", backgroundColor: "rgba(239,68,68,.15)", fill: true, tension: 0.3 }] },
      options: chartOptions(),
    });
  }

  function renderZones(zones) {
    const table = document.getElementById("energyZoneTableBody");
    table.innerHTML = "";
    simZoneSelect.innerHTML = '<option value="">All CityTwin Demo Zones</option>';
    zones.forEach((z) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `<td><strong>${z.zone_name}</strong></td><td>${z.energy_consumption_kwh ?? "--"}</td><td>${z.peak_demand_kw ?? "--"}</td><td>${z.renewable_contribution_pct ?? "--"}</td><td>${z.estimated_carbon_emissions_kg ?? "--"}</td><td>${z.demand_category}</td><td>${z.data_status}</td>`;
      table.appendChild(tr);
      const option = document.createElement("option");
      option.value = z.zone_id;
      option.textContent = z.zone_name;
      simZoneSelect.appendChild(option);
    });
  }

  function renderHighDemand(data) {
    const zones = data.high_demand_zones || [];
    document.getElementById("energyHighDemandBadge").textContent = zones.length + " Zones";
    const list = document.getElementById("energyHighDemandList");
    list.innerHTML = "";
    if (!zones.length) {
      list.innerHTML = '<li class="module-item"><span>No High or Very High zones.</span></li>';
      return;
    }
    zones.forEach((z) => {
      const li = document.createElement("li");
      li.className = "module-item";
      li.innerHTML = `<div><strong>${z.zone_name}</strong><br><span style="color:var(--text-secondary)">${z.energy_consumption_kwh} kWh • Peak ${z.peak_demand_kw} kW</span></div><span class="module-status planned">${z.demand_category}</span>`;
      list.appendChild(li);
    });
  }

  function renderRecommendations(data) {
    const list = document.getElementById("energyRecommendationsList");
    list.innerHTML = "";
    (data.recommendations || []).forEach((r) => {
      const li = document.createElement("li");
      li.className = "module-item";
      li.innerHTML = `<div><strong>${r.recommendation_title}</strong><br><span style="color:var(--text-secondary)">${r.zone_name}: ${r.reason}</span><br><small>${r.expected_benefit}</small></div><span class="module-status ${r.priority === "High" ? "planned" : "active"}">${r.priority}</span>`;
      list.appendChild(li);
    });
  }

  async function fetchJson(url, options) {
    const response = await fetch(url, options);
    const payload = await response.json();
    if (!response.ok || !payload.success) throw new Error(payload.message || "Energy API request failed");
    return payload.data;
  }

  async function runSimulation(event) {
    if (event) event.preventDefault();
    try {
      const data = await fetchJson("/api/energy/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          zone_id: simZoneSelect.value || null,
          demand_change_pct: Number(document.getElementById("energyDemandInput").value),
          renewable_contribution_pct: Number(document.getElementById("energyRenewableInput").value),
          efficiency_improvement_pct: Number(document.getElementById("energyEfficiencyInput").value),
        }),
      });
      const baseline = data.baseline_scenario;
      const modified = data.modified_scenario;
      document.getElementById("energySimComparisonBox").innerHTML = `
        <div class="zone-detail-card"><h4>${data.zone_name} — Hypothetical Estimate</h4>
        <div class="zone-meta-row"><strong>Baseline:</strong> ${baseline.consumption_kwh} kWh • Renewable ${baseline.renewable_contribution_pct}% • ${baseline.estimated_emissions_kg} kg estimated emissions</div>
        <div class="zone-meta-row"><strong>Modified:</strong> ${modified.estimated_consumption_kwh} kWh • Energy saved ${modified.estimated_energy_saved_kwh} kWh</div>
        <div class="zone-meta-row"><strong>Renewable / Emissions:</strong> ${modified.renewable_contribution_pct}% • ${modified.estimated_emissions_kg} kg (${modified.change_in_estimated_emissions_kg} kg change)</div>
        <div class="zone-meta-row" style="color:var(--text-muted)">${data.disclaimer}</div></div>`;
      renderChart("chartEnergySim", {
        type: "bar",
        data: { labels: ["Consumption (kWh)", "Estimated Emissions (kg)"], datasets: [
          { label: "Baseline", data: [baseline.consumption_kwh, baseline.estimated_emissions_kg], backgroundColor: "#3b82f6", borderRadius: 6 },
          { label: "Hypothetical", data: [modified.estimated_consumption_kwh, modified.estimated_emissions_kg], backgroundColor: "#22c55e", borderRadius: 6 },
        ] },
        options: chartOptions(),
      });
    } catch (err) {
      document.getElementById("energySimComparisonBox").innerHTML = `<div style="color:#fca5a5;">${err.message}</div>`;
    }
  }

  async function loadEnergyDashboard() {
    loadingBanner.classList.remove("hidden");
    errorBanner.classList.add("hidden");
    try {
      const [overview, analytics, zones, high, recommendations] = await Promise.all([
        fetchJson("/api/energy/overview"),
        fetchJson("/api/energy/analytics"),
        fetchJson("/api/energy/zones"),
        fetchJson("/api/energy/high-demand"),
        fetchJson("/api/energy/recommendations"),
      ]);
      setPill(statusPill, overview.data_status);
      setPill(kpiStatus, overview.data_status);
      document.getElementById("energyTotalConsumption").textContent = overview.total_energy_consumption_kwh.toLocaleString(undefined, { maximumFractionDigits: 0 }) + " kWh";
      document.getElementById("energyPeakDemand").textContent = overview.peak_demand_kw.toLocaleString() + " kW";
      document.getElementById("energyRenewablePct").textContent = overview.renewable_energy_percentage + "%";
      document.getElementById("energyEmissions").textContent = overview.estimated_carbon_emissions_kg.toLocaleString() + " kg";
      renderCharts(analytics);
      renderZones(zones.zones);
      renderHighDemand(high);
      renderRecommendations(recommendations);
      await runSimulation();
    } catch (err) {
      errorBanner.textContent = "Energy Intelligence error: " + err.message;
      errorBanner.classList.remove("hidden");
    } finally {
      loadingBanner.classList.add("hidden");
    }
  }

  function init() {
    if (refreshBtn) refreshBtn.addEventListener("click", loadEnergyDashboard);
    if (simForm) simForm.addEventListener("submit", runSimulation);
    loadEnergyDashboard();
  }

  return { init, refresh: loadEnergyDashboard };
})();
