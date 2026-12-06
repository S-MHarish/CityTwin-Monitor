/**
 * Renders backend-reported operations diagnostics without inventing metrics.
 */
(function () {
  "use strict";

  const ids = [
    "opsAppStatus", "opsVersion", "opsBackendStatus", "opsCheckedAt",
    "opsReadinessStatus",
    "opsDatabaseStatus", "opsAiStatus", "opsWeatherStatus", "opsGeoStatus",
    "opsAgentStatus", "opsSimulationStatus", "opsAvgLatency", "opsP95Latency",
    "opsRequestCount", "opsExternalCalls", "opsRecentErrors", "opsDiagnostics",
    "operationsError", "operationsRefreshBtn", "healthOutput", "infoOutput",
    "statusOutput",
  ];
  const elements = {};
  ids.forEach((id) => {
    elements[id] = document.getElementById(id);
  });

  function setText(id, value) {
    const element = elements[id];
    if (element) {
      element.textContent = value === null || value === undefined || value === ""
        ? "NOT_AVAILABLE"
        : String(value);
    }
  }

  function displayLatency(value) {
    return typeof value === "number" && Number.isFinite(value)
      ? `${value.toFixed(2)} ms`
      : "NOT_AVAILABLE";
  }

  function renderErrorList(errors) {
    const list = elements.opsRecentErrors;
    if (!list) return;
    list.replaceChildren();
    if (!Array.isArray(errors) || errors.length === 0) {
      const item = document.createElement("li");
      item.className = "module-item";
      item.textContent = "No recent server errors reported.";
      list.appendChild(item);
      return;
    }
    errors.slice(-10).reverse().forEach((error) => {
      const item = document.createElement("li");
      item.className = "module-item";
      item.textContent = `${error.checked_at || "NOT_AVAILABLE"} — ${error.method || "?"} ${error.path || "?"} — HTTP ${error.status_code || "NOT_AVAILABLE"}`;
      list.appendChild(item);
    });
  }

  function renderDiagnostics(diagnostics) {
    const list = elements.opsDiagnostics;
    if (!list) return;
    list.replaceChildren();
    (Array.isArray(diagnostics) ? diagnostics : []).forEach((diagnostic) => {
      const item = document.createElement("li");
      item.className = "module-item ops-diagnostic";
      const title = document.createElement("strong");
      title.textContent = `${diagnostic.component}: ${diagnostic.status}`;
      const message = document.createElement("span");
      message.textContent = diagnostic.message || "No diagnostic message.";
      const remediation = document.createElement("small");
      remediation.textContent = `Suggested action: ${diagnostic.suggested_remediation || "NOT_AVAILABLE"}`;
      item.append(title, message, remediation);
      list.appendChild(item);
    });
    if (list.children.length === 0) {
      const item = document.createElement("li");
      item.className = "module-item";
      item.textContent = "No component diagnostics returned.";
      list.appendChild(item);
    }
  }

  async function fetchJson(url) {
    const response = await fetch(url, { headers: { Accept: "application/json" } });
    const payload = await response.json();
    if (!response.ok || !payload.success) {
      throw new Error(payload.message || `Request failed (${response.status}).`);
    }
    return payload;
  }

  async function refresh() {
    if (elements.operationsError) {
      elements.operationsError.textContent = "";
      elements.operationsError.classList.add("hidden");
    }
    try {
      const [health, readiness, info, operations] = await Promise.all([
        fetchJson("/health"),
        fetchJson("/ready").catch(() => ({ data: { ready: false } })),
        fetchJson("/api/system/info"),
        fetchJson("/api/operations/status"),
      ]);
      const status = operations.data || {};
      const dataHealth = health.data || {};
      const perf = status.performance || {};
      const sources = status.external_data_status || {};

      setText("opsAppStatus", status.status || "NOT_AVAILABLE");
      setText("opsVersion", status.application && status.application.version);
      setText("opsBackendStatus", dataHealth.status || "NOT_AVAILABLE");
      setText("opsReadinessStatus", readiness.data && readiness.data.ready ? "READY" : "NOT_READY");
      setText("opsCheckedAt", `Last check: ${status.checked_at || "NOT_AVAILABLE"}`);
      setText("opsDatabaseStatus", status.database_status);
      setText("opsAiStatus", status.gemini_status);
      setText("opsWeatherStatus", sources.weather);
      setText("opsGeoStatus", sources.geographic);
      setText("opsAgentStatus", status.agent_system_status);
      setText("opsSimulationStatus", status.simulation_system_status);
      setText("opsAvgLatency", displayLatency(perf.average_response_ms_window));
      setText("opsP95Latency", displayLatency(perf.p95_response_ms_window));
      setText("opsRequestCount", typeof perf.request_count_window === "number"
        ? perf.request_count_window
        : "NOT_AVAILABLE");
      setText("opsExternalCalls", typeof perf.external_call_count_window === "number"
        ? perf.external_call_count_window
        : "NOT_AVAILABLE");
      renderErrorList(status.recent_errors);
      renderDiagnostics(status.diagnostics);
      setText("healthOutput", JSON.stringify(health, null, 2));
      setText("infoOutput", JSON.stringify(info, null, 2));
      setText("statusOutput", JSON.stringify(operations, null, 2));
    } catch (error) {
      if (elements.operationsError) {
        elements.operationsError.textContent = `Operations status unavailable: ${error.message}`;
        elements.operationsError.classList.remove("hidden");
      }
      setText("opsBackendStatus", "UNAVAILABLE");
    }
  }

  function init() {
    if (elements.operationsRefreshBtn) {
      elements.operationsRefreshBtn.addEventListener("click", refresh);
    }
    const section = document.getElementById("section-monitoring");
    if (section && section.classList.contains("active")) {
      refresh();
    }
  }

  window.CityTwinOperations = { init, refresh };
})();
