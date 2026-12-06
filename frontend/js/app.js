/**
 * CityTwin AI — Frontend Application Controller
 * Handles navigation, date display, Phase 1 diagnostics, and Phase 2 map lifecycle.
 */

(function () {
  "use strict";

  const navItems = document.querySelectorAll(".nav-item");
  const sections = document.querySelectorAll(".view-section");
  const sidebar = document.getElementById("sidebar");
  const menuToggle = document.getElementById("menuToggle");

  const projectNameEl = document.getElementById("projectName");
  const appVersionEl = document.getElementById("appVersion");
  const envBadgeEl = document.getElementById("envBadge");
  const currentDateEl = document.getElementById("currentDate");
  const statusIndicatorEl = document.getElementById("statusIndicator");
  const statusTextEl = document.getElementById("statusText");
  const moduleOverviewListEl = document.getElementById("moduleOverviewList");
  const activityListEl = document.getElementById("activityList");

  const healthOutputEl = document.getElementById("healthOutput");
  const infoOutputEl = document.getElementById("infoOutput");
  const statusOutputEl = document.getElementById("statusOutput");

  const refreshBtn = document.getElementById("refreshBtn");

  function formatCurrentDate() {
    const now = new Date();
    const date = now.toLocaleDateString(undefined, {
      weekday: "short",
      year: "numeric",
      month: "short",
      day: "numeric",
    });
    const time = now.toLocaleTimeString(undefined, {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
    currentDateEl.textContent = date + " • " + time;
  }

  function addActivity(message) {
    const now = new Date();
    const timeStr = now.toTimeString().slice(0, 8);
    const li = document.createElement("li");
    li.className = "activity-item";

    const timeSpan = document.createElement("span");
    timeSpan.className = "activity-time";
    timeSpan.textContent = timeStr;

    const msgSpan = document.createElement("span");
    msgSpan.className = "activity-msg";
    msgSpan.textContent = message;

    li.appendChild(timeSpan);
    li.appendChild(msgSpan);

    activityListEl.prepend(li);
    while (activityListEl.children.length > 6) {
      activityListEl.removeChild(activityListEl.lastChild);
    }
  }

  window.addCityTwinActivity = addActivity;

  function setStatusIndicator(state, label) {
    statusIndicatorEl.className = "status-indicator " + state;
    statusTextEl.textContent = label;
  }

  async function fetchJson(url, options) {
    const response = await fetch(url, Object.assign({
      headers: { Accept: "application/json" },
    }, options || {}));
    const payload = await response.json();
    if (!response.ok || !payload.success) {
      throw new Error(payload.message || "Request failed with status " + response.status);
    }
    return payload;
  }

  function renderModules(modules) {
    moduleOverviewListEl.innerHTML = "";
    if (!Array.isArray(modules) || modules.length === 0) {
      const li = document.createElement("li");
      li.className = "module-item";
      li.textContent = "No modules reported by backend.";
      moduleOverviewListEl.appendChild(li);
      return;
    }

    modules.forEach((mod) => {
      const li = document.createElement("li");
      li.className = "module-item";

      const nameSpan = document.createElement("span");
      nameSpan.textContent = mod.name;

      const statusSpan = document.createElement("span");
      const isActive = mod.status === "active";
      statusSpan.className = "module-status " + (isActive ? "active" : "planned");
      statusSpan.textContent = isActive ? `Active (${mod.phase || "Live"})` : "Planned";

      li.appendChild(nameSpan);
      li.appendChild(statusSpan);
      moduleOverviewListEl.appendChild(li);
    });
  }

  function setOverviewCard(prefix, value, note, status) {
    const valueEl = document.getElementById(prefix + "Status");
    const noteEl = document.getElementById(prefix + "Note");
    const pillEl = document.getElementById(prefix + "Pill");
    if (valueEl) valueEl.textContent = value || "NOT_AVAILABLE";
    if (noteEl) noteEl.textContent = note || "No data source reported";
    if (pillEl) {
      pillEl.textContent = status || "NOT_AVAILABLE";
      pillEl.className = "source-pill status-" + String(status || "unavailable").toLowerCase();
    }
  }

  function updateOverviewStatus(operations, traffic, flood, energy) {
    traffic = traffic && (traffic.data || traffic);
    flood = flood && (flood.data || flood);
    energy = energy && (energy.data || energy);
    if (traffic) {
      const total = traffic.total_zones ?? traffic.monitored_zones;
      const high = traffic.high_or_severe_zones ?? traffic.priority_zones;
      setOverviewCard(
        "overviewTraffic",
        typeof high === "number" ? high + " Priority Zones" : "Monitoring",
        typeof total === "number" ? total + " demo zones analyzed" : "Traffic analytics available",
        traffic.status || "SYNTHETIC"
      );
    }
    if (flood) {
      const priority = flood.priority_zones ?? flood.high_risk_zones;
      setOverviewCard(
        "overviewFlood",
        typeof priority === "number" ? priority + " Priority Zones" : "Modelled",
        "Risk assessment — not a certified flood warning",
        flood.status || "MODELLED"
      );
    }
    if (energy) {
      const consumption = energy.total_consumption_kwh ?? energy.total_consumption;
      setOverviewCard(
        "overviewEnergy",
        typeof consumption === "number" ? consumption.toLocaleString() + " kWh" : "Synthetic",
        "Configured demonstration energy dataset",
        energy.status || "SYNTHETIC"
      );
    }
    if (operations) {
      const data = operations.data || operations;
      setOverviewCard(
        "overviewAgent",
        data.agent_system_status || "AVAILABLE",
        data.simulation_system_status ? "Simulation: " + data.simulation_system_status : "No execution counter reported",
        data.status || "HEALTHY"
      );
      const weather = data.external_data_status && data.external_data_status.weather;
      const geo = data.external_data_status && data.external_data_status.geographic;
      const topDataStatus = document.getElementById("topDataStatus");
      if (topDataStatus) {
        topDataStatus.textContent = "Data: Weather " + (weather || "NOT_AVAILABLE") + " • Geo " + (geo || "NOT_AVAILABLE");
      }
    }
  }

  async function syncWithBackend() {
    setStatusIndicator("checking", "Checking API...");
    try {
      const [healthRes, infoRes, operationsRes, trafficRes, floodRes, energyRes] = await Promise.all([
        fetchJson("/health"),
        fetchJson("/api/system/info"),
        fetchJson("/api/operations/status").catch(() => null),
        fetchJson("/api/traffic/overview").catch(() => null),
        fetchJson("/api/flood/overview").catch(() => null),
        fetchJson("/api/energy/overview").catch(() => null),
      ]);

      const info = infoRes.data || {};

      projectNameEl.textContent = info.project_name || "CityTwin AI";
      appVersionEl.textContent = "Version: " + (info.version || "0.1.0-phase1");
      envBadgeEl.textContent = info.environment || "development";

      renderModules(info.available_modules || []);

      healthOutputEl.textContent = JSON.stringify(healthRes, null, 2);
      infoOutputEl.textContent = JSON.stringify(infoRes, null, 2);
      statusOutputEl.textContent = "Open CITY OPERATIONS CENTER to view live dependency diagnostics.";

      const backendOnline = healthRes.data && healthRes.data.status === "healthy";
      setStatusIndicator(
        backendOnline ? "online" : "offline",
        backendOnline ? "System Online" : "System Degraded"
      );

      updateOverviewStatus(operationsRes, trafficRes, floodRes, energyRes);

      addActivity("Synced with backend API (/health, /api/system/info).");
    } catch (err) {
      setStatusIndicator("offline", "API Unreachable");
      envBadgeEl.textContent = "offline";
      healthOutputEl.textContent = "Error: " + err.message;
      infoOutputEl.textContent = "Error: " + err.message;
      statusOutputEl.textContent = "Error: " + err.message;
      addActivity("Backend sync failed: " + err.message);
    }
  }

  function switchSection(sectionId) {
    navItems.forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.section === sectionId);
    });
    sections.forEach((sec) => {
      sec.classList.toggle("active", sec.id === "section-" + sectionId);
    });
    sidebar.classList.remove("open");

    if (sectionId === "overview" && window.CityTwinMap) {
      window.CityTwinMap.invalidateMapSize();
    }
    if (sectionId === "monitoring" && window.CityTwinOperations) {
      window.CityTwinOperations.refresh();
    }
  }

  navItems.forEach((btn) => {
    btn.addEventListener("click", () => {
      switchSection(btn.dataset.section);
    });
  });

  if (menuToggle) {
    menuToggle.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }

  if (refreshBtn) {
    refreshBtn.addEventListener("click", syncWithBackend);
  }

  formatCurrentDate();
  setInterval(formatCurrentDate, 1000);

  function initSimulationLab() {
    const form = document.getElementById("simLabForm");
    if (!form) return;
    let domain = "traffic";
    let chart = null;
    const tabs = document.querySelectorAll(".simulator-tab");
    const zoneSelect = document.getElementById("simLabZone");
    const title = document.getElementById("simLabTitle");
    const historyList = document.getElementById("scenarioHistoryList");
    const historyCount = document.getElementById("scenarioHistoryCount");

    async function loadZones() {
      try {
        const response = await fetch("/api/city/zones", { headers: { Accept: "application/json" } });
        const payload = await response.json();
        const zonePayload = payload.data || {};
        const zones = Array.isArray(zonePayload) ? zonePayload : (zonePayload.zones || []);
        zoneSelect.innerHTML = "";
        (Array.isArray(zones) ? zones : []).forEach((zone) => {
          const option = document.createElement("option");
          option.value = zone.zone_id;
          option.textContent = zone.zone_name;
          zoneSelect.appendChild(option);
        });
      } catch (error) {
        zoneSelect.innerHTML = '<option value="">Zone API unavailable</option>';
      }
    }

    function history() {
      try {
        return JSON.parse(localStorage.getItem("citytwin_scenarios") || "[]");
      } catch (error) {
        return [];
      }
    }

    function renderHistory() {
      const items = history();
      historyCount.textContent = items.length + " Saved";
      historyList.replaceChildren();
      if (!items.length) {
        const item = document.createElement("li");
        item.className = "module-item";
        item.textContent = "No browser-local scenario history.";
        historyList.appendChild(item);
        return;
      }
      items.slice(-8).reverse().forEach((item) => {
        const li = document.createElement("li");
        li.className = "module-item";
        li.innerHTML =
          "<div><strong>" + item.domain.toUpperCase() + " — " + item.zone + "</strong><br>" +
          "<span style=\"color:var(--text-secondary)\">" + item.timestamp + "</span></div>" +
          "<span class=\"module-status active\">SIMULATED</span>";
        historyList.appendChild(li);
      });
    }

    function setDomain(next) {
      domain = next;
      tabs.forEach((tab) => tab.classList.toggle("active", tab.dataset.simDomain === next));
      document.getElementById("simLabTrafficFields").classList.toggle("hidden", next !== "traffic");
      document.getElementById("simLabFloodFields").classList.toggle("hidden", next !== "flood");
      document.getElementById("simLabEnergyFields").classList.toggle("hidden", next !== "energy");
      title.textContent =
        next === "traffic" ? "Traffic Stress Scenario" :
        next === "flood" ? "Rainfall / Flood Scenario" :
        "Energy Transition Scenario";
      document.getElementById("simLabStatus").textContent = "READY";
    }

    tabs.forEach((tab) => tab.addEventListener("click", () => setDomain(tab.dataset.simDomain)));

    document.getElementById("clearScenarioHistoryBtn").addEventListener("click", () => {
      localStorage.removeItem("citytwin_scenarios");
      renderHistory();
      addActivity("Cleared browser-local scenario history.");
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const zoneId = zoneSelect.value || null;
      const zoneName = zoneId ? zoneSelect.options[zoneSelect.selectedIndex].text : "Citywide";
      const status = document.getElementById("simLabStatus");
      const result = document.getElementById("simLabResult");
      status.textContent = "RUNNING";
      result.textContent = "Running the " + domain + " simulation engine...";
      try {
        let payload;
        let endpoint;
        if (domain === "traffic") {
          endpoint = "/api/traffic/simulate";
          payload = {
            zone_id: zoneId,
            demand_change_pct: Number(document.getElementById("simLabDemand").value),
            capacity_change_pct: Number(document.getElementById("simLabCapacity").value),
          };
        } else if (domain === "flood") {
          endpoint = "/api/flood/simulate";
          payload = {
            zone_id: zoneId,
            rainfall_multiplier: Number(document.getElementById("simLabMultiplier").value),
            additional_rainfall_mm: Number(document.getElementById("simLabRainfall").value),
          };
        } else {
          endpoint = "/api/energy/simulate";
          payload = {
            zone_id: zoneId,
            demand_change_pct: Number(document.getElementById("simLabEnergyDemand").value),
            renewable_contribution_pct: Number(document.getElementById("simLabRenewable").value),
            efficiency_improvement_pct: Number(document.getElementById("simLabEfficiency").value),
          };
        }
        const responsePayload = await fetchJson(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = responsePayload.data || responsePayload;
        status.textContent = "SIMULATED";
        result.innerHTML =
          "<div class=\"zone-detail-card\"><h4>" + (data.zone_name || zoneName) + " — Simulated Result</h4>" +
          "<pre style=\"white-space:pre-wrap;color:var(--text-secondary);font-size:.78rem\">" +
          JSON.stringify(data, null, 2).replace(/[<>&]/g, (character) => ({
            "<": "&lt;", ">": "&gt;", "&": "&amp;",
          }[character])) +
          "</pre></div>";

        const items = history();
        items.push({
          domain,
          zone: data.zone_name || zoneName,
          timestamp: new Date().toLocaleString(),
        });
        localStorage.setItem("citytwin_scenarios", JSON.stringify(items.slice(-50)));
        renderHistory();
        addActivity("Ran a " + domain + " simulated scenario.");

        if (typeof Chart !== "undefined") {
          const canvas = document.getElementById("chartSimLab");
          if (chart) chart.destroy();
          let labels = ["Baseline", "SIMULATED"];
          let values = [];
          let chartLabel = domain.toUpperCase();
          if (domain === "traffic") {
            values = [
              data.baseline_scenario && data.baseline_scenario.congestion_score,
              data.modified_scenario && data.modified_scenario.modelled_congestion_score,
            ];
            chartLabel = "Congestion Score (0–100)";
          } else if (domain === "flood") {
            const scenarios = Array.isArray(data.scenarios) ? data.scenarios : [];
            labels = scenarios.map((scenario) => scenario.scenario_name);
            values = scenarios.map((scenario) => scenario.modelled_risk_score);
            chartLabel = "Modelled Flood Risk (0–100)";
          } else {
            values = [
              data.baseline_scenario && data.baseline_scenario.consumption_kwh,
              data.modified_scenario && data.modified_scenario.estimated_consumption_kwh,
            ];
            chartLabel = "Consumption (kWh)";
          }
          chart = new Chart(canvas.getContext("2d"), {
            type: "bar",
            data: {
              labels,
              datasets: [{
                label: chartLabel,
                data: values,
                backgroundColor: ["#3b82f6", "#00d4ff"],
                borderRadius: 6,
              }],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { labels: { color: "#94a8c8" } } },
              scales: {
                x: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,.08)" } },
                y: { ticks: { color: "#94a8c8" }, grid: { color: "rgba(148,168,200,.08)" } },
              },
            },
          });
        }
      } catch (error) {
        status.textContent = "FAILED";
        result.innerHTML = '<div style="color:#fb7185">' + error.message + '</div>';
        addActivity("Scenario simulation failed: " + error.message);
      }
    });

    loadZones();
    renderHistory();
  }

  initSimulationLab();
  syncWithBackend();

  if (window.CityTwinMap) {
    window.CityTwinMap.init();
  }

  if (window.CityTwinData) {
    window.CityTwinData.init();
  }

  if (window.CityTwinTraffic) {
    window.CityTwinTraffic.init();
  }

  if (window.CityTwinFlood) {
    window.CityTwinFlood.init();
  }
  if (window.CityTwinEnergy) {
    window.CityTwinEnergy.init();
  }
  if (window.CityTwinAgents) {
    window.CityTwinAgents.init();
  }
  if (window.CityTwinOperations) {
    window.CityTwinOperations.init();
  }
})();
