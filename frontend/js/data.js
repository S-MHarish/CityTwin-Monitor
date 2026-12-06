/**
 * CityTwin AI — Phase 3 Data Intelligence Controller
 * Fetches /api/data/overview and /api/data/weather/forecast, and triggers /api/data/collect.
 */

window.CityTwinData = (function () {
  "use strict";

  const loadingBanner = document.getElementById("dataLoadingBanner");
  const errorBanner = document.getElementById("dataErrorBanner");
  const refreshBtn = document.getElementById("refreshDataBtn");
  const collectBtn = document.getElementById("collectDataBtn");

  const weatherStatusPill = document.getElementById("weatherStatusPill");
  const weatherTempValue = document.getElementById("weatherTempValue");
  const weatherDetailsText = document.getElementById("weatherDetailsText");

  const rainfallStatusPill = document.getElementById("rainfallStatusPill");
  const rainfallValue = document.getElementById("rainfallValue");
  const rainfallDetailsText = document.getElementById("rainfallDetailsText");

  const geoStatusPill = document.getElementById("geoStatusPill");
  const geoCountValue = document.getElementById("geoCountValue");
  const geoDetailsText = document.getElementById("geoDetailsText");

  const dbStatusPill = document.getElementById("dbStatusPill");
  const dbModeValue = document.getElementById("dbModeValue");
  const dbDetailsText = document.getElementById("dbDetailsText");

  const lastUpdateBadge = document.getElementById("lastUpdateBadge");
  const dataSourcesList = document.getElementById("dataSourcesList");
  const forecastStatusBadge = document.getElementById("forecastStatusBadge");
  const forecastList = document.getElementById("forecastList");

  function setPill(el, status) {
    const normalized = (status || "UNAVAILABLE").toLowerCase();
    el.textContent = status || "UNAVAILABLE";
    el.className = "source-pill status-" + normalized;
  }

  function showLoading(show) {
    loadingBanner.classList.toggle("hidden", !show);
  }

  function showError(msg) {
    if (!msg) {
      errorBanner.classList.add("hidden");
      errorBanner.textContent = "";
    } else {
      errorBanner.textContent = msg;
      errorBanner.classList.remove("hidden");
    }
  }

  function renderWeather(weather) {
    const status = weather.status || "UNAVAILABLE";
    const obs = weather.observation;

    setPill(weatherStatusPill, status);
    setPill(rainfallStatusPill, status);

    if (!obs) {
      weatherTempValue.textContent = "Unavailable";
      weatherDetailsText.textContent = weather.error || "Open-Meteo weather data unavailable.";
      rainfallValue.textContent = "Unavailable";
      rainfallDetailsText.textContent = weather.error || "Precipitation data unavailable.";
      return;
    }

    weatherTempValue.textContent = `${obs.temperature} °C`;
    weatherDetailsText.textContent =
      `${obs.weather_condition} • Humidity: ${obs.humidity}% • Wind: ${obs.wind_speed} km/h • Source: ${obs.source}`;

    const rainMm = obs.rainfall !== null && obs.rainfall !== undefined ? obs.rainfall : obs.precipitation;
    rainfallValue.textContent = `${rainMm ?? 0} mm`;
    rainfallDetailsText.textContent =
      `Precipitation: ${obs.precipitation ?? 0} mm • Observed: ${obs.observation_time || "--"} • Source: ${obs.source}`;
  }

  function renderGeographic(geo) {
    setPill(geoStatusPill, geo.status);
    geoCountValue.textContent = `${geo.total_count || 0} Features`;

    const types = geo.counts_by_type || {};
    const summary = Object.keys(types)
      .map((k) => `${k}: ${types[k]}`)
      .join(", ");

    if (geo.error && geo.total_count === 0) {
      geoDetailsText.textContent = geo.error;
    } else {
      geoDetailsText.textContent = summary
        ? `${summary} • ${geo.source}`
        : `No features cached yet • ${geo.source}`;
    }
  }

  function renderDatabase(db) {
    setPill(dbStatusPill, db.status);
    dbModeValue.textContent = db.connected ? "Connected" : "Local Fallback";
    dbDetailsText.textContent = db.message || "Supabase PostgreSQL";
  }

  function renderSources(sources) {
    dataSourcesList.innerHTML = "";
    if (!Array.isArray(sources) || sources.length === 0) {
      dataSourcesList.innerHTML = '<li class="module-item"><span>No data sources registered.</span></li>';
      return;
    }

    sources.forEach((src) => {
      const li = document.createElement("li");
      li.className = "module-item";

      const left = document.createElement("div");
      left.innerHTML = `<strong>${src.source_name}</strong><br><small style="color:var(--text-muted)">${src.description}</small>`;

      const pill = document.createElement("span");
      setPill(pill, src.data_status);

      li.appendChild(left);
      li.appendChild(pill);
      dataSourcesList.appendChild(li);
    });
  }

  function renderForecast(forecastRes) {
    forecastStatusBadge.textContent = forecastRes.status || "UNAVAILABLE";
    forecastList.innerHTML = "";

    const forecast = forecastRes.forecast;
    if (!forecast || !Array.isArray(forecast.hourly_forecast) || forecast.hourly_forecast.length === 0) {
      forecastList.innerHTML = `<li class="activity-item"><span class="activity-msg">${forecastRes.error || "Forecast unavailable."}</span></li>`;
      return;
    }

    forecast.hourly_forecast.slice(0, 6).forEach((entry) => {
      const li = document.createElement("li");
      li.className = "activity-item";
      const timeLabel = (entry.time || "").slice(11, 16) || entry.time;
      li.innerHTML = `
        <span class="activity-time">${timeLabel}</span>
        <span class="activity-msg">${entry.temperature ?? "--"} °C • Rain Prob: ${entry.precipitation_probability ?? "--"}% • Precip: ${entry.precipitation ?? 0} mm</span>
      `;
      forecastList.appendChild(li);
    });
  }

  async function loadDataOverview() {
    showLoading(true);
    showError("");
    try {
      const [overviewRes, forecastRes] = await Promise.all([
        fetch("/api/data/overview").then((r) => r.json()),
        fetch("/api/data/weather/forecast").then((r) => r.json()),
      ]);

      if (!overviewRes.success) {
        throw new Error(overviewRes.message || "Failed to load data overview.");
      }

      const data = overviewRes.data;
      renderWeather(data.weather || {});
      renderGeographic(data.geographic_features || {});
      renderDatabase(data.database || {});
      renderSources(data.data_sources || []);

      const ts = (data.last_update_timestamps || {}).weather_retrieved_at;
      lastUpdateBadge.textContent = ts ? "Updated: " + ts.slice(0, 19).replace("T", " ") + " UTC" : "Updated: --";

      if (forecastRes && forecastRes.success) {
        renderForecast(forecastRes.data || {});
      }
    } catch (err) {
      showError("Data Intelligence error: " + err.message);
    } finally {
      showLoading(false);
    }
  }

  async function collectNow() {
    showLoading(true);
    showError("");
    try {
      const resp = await fetch("/api/data/collect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ targets: ["weather", "geographic"], force: true }),
      });
      const payload = await resp.json();
      if (!resp.ok || !payload.success) {
        throw new Error(payload.message || "Collection failed.");
      }
      if (typeof window.addCityTwinActivity === "function") {
        window.addCityTwinActivity("Triggered Phase 3 data collection (/api/data/collect).");
      }
      await loadDataOverview();
    } catch (err) {
      showError("Collection failed: " + err.message);
      showLoading(false);
    }
  }

  function init() {
    if (refreshBtn) {
      refreshBtn.addEventListener("click", loadDataOverview);
    }
    if (collectBtn) {
      collectBtn.addEventListener("click", collectNow);
    }
    loadDataOverview();
  }

  return {
    init,
    refresh: loadDataOverview,
  };
})();
