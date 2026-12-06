/** CityTwin AI — Phase 7 Multi-Agent Command Center Controller */

window.CityTwinAgents = (function () {
  "use strict";

  const loading = document.getElementById("agentLoadingBanner");
  const error = document.getElementById("agentErrorBanner");
  const runButton = document.getElementById("runCityIntelligenceBtn");

  function setStatus(element, status) {
    if (!element) return;
    const value = status || "UNAVAILABLE";
    element.textContent = value;
    element.className = "source-pill status-" + value.toLowerCase();
  }

  function appendRow(parent, label, value, className) {
    const row = document.createElement("div");
    row.className = className || "zone-meta-row";
    if (label) {
      const strong = document.createElement("strong");
      strong.textContent = label + " ";
      row.appendChild(strong);
    }
    row.appendChild(document.createTextNode(value || "Not available."));
    parent.appendChild(row);
    return row;
  }

  function renderAgent(prefix, agent) {
    const status = agent.status || "failed";
    const zones = Array.isArray(agent.affected_zones) ? agent.affected_zones : [];
    const findings = Array.isArray(agent.key_findings) ? agent.key_findings : [];
    const recommendations = Array.isArray(agent.recommendations) ? agent.recommendations : [];
    const statusElement = document.getElementById(prefix + "AgentStatus");
    const summary = document.getElementById(prefix + "AgentSummary");
    const dataNote = document.getElementById(prefix + "AgentData");
    const badge = document.getElementById(prefix + "AgentBadge");
    const panel = document.getElementById(prefix + "AgentPanel");

    setStatus(statusElement, status);
    if (summary) summary.textContent = zones.length + " affected zone(s)";
    if (dataNote) {
      const sourceNames = (agent.data_sources || []).join(", ") || "No source reported";
      dataNote.textContent = "Data: " + agent.data_status + " • " + sourceNames;
    }
    if (!panel) return;

    panel.replaceChildren();
    const heading = document.createElement("h4");
    heading.textContent = agent.agent_name || prefix;
    panel.appendChild(heading);
    appendRow(panel, "Status:", status);
    appendRow(panel, "Summary:", agent.summary);
    appendRow(panel, "Data provenance:", agent.data_status);
    appendRow(panel, "Confidence:", agent.confidence);
    appendRow(panel, "Execution:", (agent.execution_duration_ms || 0) + " ms");

    const findingsTitle = document.createElement("h4");
    findingsTitle.textContent = "Key Findings";
    panel.appendChild(findingsTitle);
    findings.slice(0, 8).forEach((finding) => appendRow(panel, "", finding));
    if (!findings.length) appendRow(panel, "", "No findings returned.");

    const recommendationsTitle = document.createElement("h4");
    recommendationsTitle.textContent = "Recommendations";
    panel.appendChild(recommendationsTitle);
    recommendations.slice(0, 8).forEach((recommendation) => {
      const text = typeof recommendation === "string"
        ? recommendation
        : [recommendation.title, recommendation.description].filter(Boolean).join(": ");
      appendRow(panel, "", text);
    });
    if (!recommendations.length) appendRow(panel, "", "No recommendations returned.");

    if (agent.error) {
      appendRow(panel, "Error:", agent.error.message || agent.error.type, "zone-meta-row agent-error-text");
    }
    if (badge) badge.textContent = status;
  }

  function renderCrossDomain(report) {
    const findings = report.cross_domain_analysis || [];
    const count = document.getElementById("crossDomainCount");
    const list = document.getElementById("crossDomainList");
    count.textContent = findings.length + " Findings";
    list.replaceChildren();
    if (!findings.length) {
      const item = document.createElement("li");
      item.className = "module-item";
      item.textContent = "No shared-zone findings were established.";
      list.appendChild(item);
      return;
    }

    findings.forEach((finding) => {
      const item = document.createElement("li");
      item.className = "module-item";
      const details = document.createElement("div");
      appendRow(details, "", finding.zone_name);
      appendRow(details, "Domains:", (finding.related_domains || []).join(" + "));
      appendRow(details, "Evidence:", Object.entries(finding.evidence || {}).map(([domain, evidence]) =>
        domain + ": " + ((evidence.findings || []).join("; ") || evidence.data_status)
      ).join(" | "));
      appendRow(details, "Interpretation:", finding.interpretation);
      appendRow(details, "Limitations:", (finding.limitations || []).join(" "));
      item.appendChild(details);
      const priority = document.createElement("span");
      priority.className = "module-status planned";
      priority.textContent = finding.priority || "Review";
      item.appendChild(priority);
      list.appendChild(item);
    });
  }

  function renderRecommendations(report) {
    const panel = document.getElementById("planningAgentPanel");
    const recommendations = report.coordinated_recommendations || [];
    const heading = document.createElement("h4");
    heading.textContent = "Coordinated Recommendations";
    panel.appendChild(heading);
    if (!recommendations.length) {
      appendRow(panel, "", "No coordinated recommendations returned.");
      return;
    }
    recommendations.forEach((recommendation) => {
      const title = document.createElement("h4");
      title.textContent = recommendation.title || "Planning recommendation";
      panel.appendChild(title);
      appendRow(panel, "Priority:", recommendation.priority);
      appendRow(panel, "Description:", recommendation.description);
      appendRow(panel, "Affected zones:", (recommendation.affected_zones || []).join(", ") || "Citywide data review");
      appendRow(panel, "Supporting findings:", (recommendation.supporting_findings || []).join(" | "));
      appendRow(panel, "Limitations:", recommendation.limitations);
    });
    const badge = document.getElementById("planningAgentBadge");
    if (badge) badge.textContent = report.city_planning_findings.status || "unknown";
  }

  function renderReport(report) {
    if (!report || !report.overall_status) return;
    document.getElementById("reportOverallStatus").textContent = report.overall_status;
    document.getElementById("responseSourceValue").textContent = report.response_source || "RULE_BASED_FALLBACK";
    setStatus(document.getElementById("responseSourceStatus"), report.response_source || "RULE_BASED_FALLBACK");
    setStatus(document.getElementById("coordinatorAgentStatus"), report.overall_status);
    document.getElementById("coordinatorStatus").firstChild.textContent =
      report.execution_duration_ms + " ms • Response source: ";

    const coordinatorPanel = document.getElementById("coordinatorReport");
    coordinatorPanel.replaceChildren();
    const heading = document.createElement("h4");
    heading.textContent = "Combined City Intelligence Summary";
    coordinatorPanel.appendChild(heading);
    appendRow(coordinatorPanel, "", report.overall_summary);
    if (report.ai_explanation) appendRow(coordinatorPanel, "AI explanation:", report.ai_explanation);
    appendRow(coordinatorPanel, "Priority zones:", (report.priority_zones || []).join(", ") || "None established");
    appendRow(coordinatorPanel, "Execution status:", JSON.stringify(report.agent_execution_status || {}));
    appendRow(coordinatorPanel, "Response source:", report.response_source);
    appendRow(coordinatorPanel, "AI model:", (report.ai_model || {}).status || "RULE_BASED_FALLBACK");
    appendRow(coordinatorPanel, "Missing data:", (report.missing_data || []).join("; ") || "No new data gaps identified.");
    appendRow(coordinatorPanel, "Limitations:", (report.limitations || []).join(" "));
    appendRow(coordinatorPanel, "Provenance:", JSON.stringify((report.data_provenance || {}).source_statuses || {}));

    renderAgent("traffic", report.traffic_findings || {});
    renderAgent("flood", report.flood_findings || {});
    renderAgent("energy", report.energy_findings || {});
    renderAgent("planning", report.city_planning_findings || {});
    renderRecommendations(report);
    renderCrossDomain(report);
  }

  async function fetchJson(url, options) {
    const response = await fetch(url, options);
    const payload = await response.json();
    if (!response.ok || !payload.success) {
      throw new Error(payload.message || "Agent API request failed");
    }
    return payload.data;
  }

  async function runAnalysis() {
    loading.classList.remove("hidden");
    error.classList.add("hidden");
    runButton.disabled = true;
    try {
      const report = await fetchJson("/api/city-intelligence/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      if (report.status === "in_progress") {
        document.getElementById("coordinatorStatus").firstChild.textContent = report.message;
      } else {
        renderReport(report);
      }
    } catch (err) {
      error.textContent = "Multi-Agent analysis error: " + err.message;
      error.classList.remove("hidden");
    } finally {
      loading.classList.add("hidden");
      runButton.disabled = false;
    }
  }

  async function loadExistingReport() {
    try {
      const report = await fetchJson("/api/city-intelligence/report");
      if (report.overall_status) renderReport(report);
    } catch (err) {
      error.textContent = "Could not load the latest city intelligence report: " + err.message;
      error.classList.remove("hidden");
    }
  }

  async function loadAgentStatus() {
    try {
      const result = await fetchJson("/api/agents/status");
      (result.agents || []).forEach((agent) => {
        const prefix = agent.id === "city-planning" ? "planning" :
          agent.id === "coordinator" ? "coordinator" : agent.id;
        const element = document.getElementById(prefix + "AgentStatus");
        if (element && element.textContent === "--") setStatus(element, agent.status);
      });
      const responseSource = document.getElementById("responseSourceValue");
      if (responseSource.textContent === "Waiting") {
        responseSource.textContent = result.default_response_source || "RULE_BASED_FALLBACK";
        setStatus(document.getElementById("responseSourceStatus"), result.default_response_source);
      }
    } catch (err) {
      error.textContent = "Could not load agent status: " + err.message;
      error.classList.remove("hidden");
    }
  }

  function init() {
    if (runButton) runButton.addEventListener("click", runAnalysis);
    loadAgentStatus();
    loadExistingReport();
  }

  return { init, run: runAnalysis, renderReport };
})();
