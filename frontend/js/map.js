/**
 * CityTwin AI — Phase 2 Interactive City Map Module
 * Integrates Leaflet + OpenStreetMap with Flask /api/city/* endpoints.
 */

window.CityTwinMap = (function () {
  "use strict";

  const CATEGORY_COLORS = {
    traffic: "#f97316",
    flood: "#06b6d4",
    energy: "#22c55e",
    general: "#8b5cf6",
  };

  const CATEGORY_LABELS = {
    traffic: "Traffic Observation Point",
    flood: "Flood Monitoring Point",
    energy: "Energy Infrastructure Point",
    general: "General City Location",
  };

  let map = null;
  let osmLayer = null;
  let zonesLayerGroup = null;
  let markersLayerGroup = null;
  let trafficLayerGroup = null;
  let floodLayerGroup = null;
  let energyLayerGroup = null;

  let cityOverview = null;
  let zonesData = [];
  let zoneLayersById = {};
  let selectedZoneId = null;

  // DOM Elements
  const mapContainer = document.getElementById("cityMapContainer");
  const loadingOverlay = document.getElementById("mapLoadingState");
  const errorOverlay = document.getElementById("mapErrorState");
  const errorMsgEl = document.getElementById("mapErrorMessage");
  const emptyOverlay = document.getElementById("mapEmptyState");
  const mapStatsBadge = document.getElementById("mapStatsBadge");

  const zoneDetailsBody = document.getElementById("zoneDetailsBody");
  const zoneChipsEl = document.getElementById("zoneChips");
  const zoneSuggestionsEl = document.getElementById("zoneSuggestions");
  const zoneSearchForm = document.getElementById("zoneSearchForm");
  const zoneSearchInput = document.getElementById("zoneSearchInput");
  const searchFeedback = document.getElementById("searchFeedback");

  const resetMapBtn = document.getElementById("resetMapBtn");
  const resetZoneBtn = document.getElementById("resetZoneBtn");
  const fullscreenMapBtn = document.getElementById("fullscreenMapBtn");
  const filterAllCheckbox = document.getElementById("filterAll");
  const categoryCheckboxes = document.querySelectorAll(".category-filter");
  const toggleTrafficOverlay = document.getElementById("toggleTrafficOverlay");
  const toggleFloodOverlay = document.getElementById("toggleFloodOverlay");
  const toggleEnergyOverlay = document.getElementById("toggleEnergyOverlay");
  const transparencyText = document.getElementById("transparencyText");

  function logActivity(msg) {
    if (typeof window.addCityTwinActivity === "function") {
      window.addCityTwinActivity(msg);
    }
  }

  async function fetchApi(url) {
    const res = await fetch(url, { headers: { Accept: "application/json" } });
    const payload = await res.json();
    if (!res.ok || !payload.success) {
      throw new Error(payload.message || "API request failed");
    }
    return payload.data;
  }

  function setSearchFeedback(message, isError) {
    searchFeedback.textContent = message || "";
    searchFeedback.classList.toggle("error", Boolean(isError));
  }

  function getZoneStyle(isSelected) {
    return isSelected
      ? {
          color: "#00d4ff",
          weight: 3,
          fillColor: "#00d4ff",
          fillOpacity: 0.28,
        }
      : {
          color: "#3b82f6",
          weight: 1.75,
          dashArray: "4 4",
          fillColor: "#3b82f6",
          fillOpacity: 0.1,
        };
  }

  function renderZonePanel(zone) {
    if (!zone) {
      zoneDetailsBody.innerHTML =
        '<div class="zone-empty-state"><p>Click any highlighted zone polygon on the map or use the zone search bar to inspect details.</p></div>';
      return;
    }

    zoneDetailsBody.innerHTML = `
      <div class="zone-detail-card">
        <h4>${zone.zone_name}</h4>
        <div class="zone-meta-row"><strong>Zone ID:</strong> ${zone.zone_id}</div>
        <div class="zone-meta-row"><strong>Zone Type:</strong> ${zone.zone_type}</div>
        <div class="zone-meta-row"><strong>Coordinates:</strong> ${zone.latitude.toFixed(4)}, ${zone.longitude.toFixed(4)}</div>
        <div class="zone-meta-row"><strong>Description:</strong> ${zone.zone_description}</div>
        <div class="zone-meta-row"><strong>Data Status:</strong> ${zone.data_status}</div>
      </div>
    `;
  }

  function updateZoneChips(activeId) {
    const chips = zoneChipsEl.querySelectorAll(".zone-chip");
    chips.forEach((chip) => {
      chip.classList.toggle("active", chip.dataset.zoneId === activeId);
    });
  }

  function selectZone(zoneId, panToZone) {
    if (selectedZoneId && zoneLayersById[selectedZoneId]) {
      zoneLayersById[selectedZoneId].setStyle(getZoneStyle(false));
    }

    const zone = zonesData.find((z) => z.zone_id === zoneId);
    if (!zone) {
      selectedZoneId = null;
      renderZonePanel(null);
      updateZoneChips(null);
      return;
    }

    selectedZoneId = zone.zone_id;
    const layer = zoneLayersById[zone.zone_id];
    if (layer) {
      layer.setStyle(getZoneStyle(true));
      layer.bringToFront();
      if (panToZone && map) {
        map.flyTo([zone.latitude, zone.longitude], 13, { duration: 0.6 });
      }
    }

    renderZonePanel(zone);
    updateZoneChips(zone.zone_id);
    setSearchFeedback(`Selected zone: ${zone.zone_name}`, false);
    logActivity(`Selected Chennai demo zone: ${zone.zone_name}.`);
  }

  function resetZoneSelection() {
    if (selectedZoneId && zoneLayersById[selectedZoneId]) {
      zoneLayersById[selectedZoneId].setStyle(getZoneStyle(false));
    }
    selectedZoneId = null;
    renderZonePanel(null);
    updateZoneChips(null);
    setSearchFeedback("", false);
  }

  function renderZones(zones) {
    zonesLayerGroup.clearLayers();
    zoneLayersById = {};
    zoneChipsEl.innerHTML = "";
    zoneSuggestionsEl.innerHTML = "";

    zones.forEach((zone) => {
      const geoFeature = {
        type: "Feature",
        properties: zone,
        geometry: zone.geometry,
      };

      const layer = L.geoJSON(geoFeature, {
        style: () => getZoneStyle(zone.zone_id === selectedZoneId),
      });

      layer.on("click", () => {
        selectZone(zone.zone_id, false);
      });

      layer.bindTooltip(`${zone.zone_name} (Demo Zone)`, { sticky: true });
      layer.addTo(zonesLayerGroup);
      zoneLayersById[zone.zone_id] = layer;

      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "zone-chip";
      chip.dataset.zoneId = zone.zone_id;
      chip.textContent = zone.zone_name;
      chip.addEventListener("click", () => selectZone(zone.zone_id, true));
      zoneChipsEl.appendChild(chip);

      const opt = document.createElement("option");
      opt.value = zone.zone_name;
      zoneSuggestionsEl.appendChild(opt);
    });
  }

  function getActiveCategories() {
    const active = [];
    categoryCheckboxes.forEach((cb) => {
      if (cb.checked) {
        active.push(cb.value);
      }
    });
    return active;
  }

  async function loadAndRenderMarkers() {
    const activeCategories = getActiveCategories();
    markersLayerGroup.clearLayers();

    if (activeCategories.length === 0) {
      emptyOverlay.classList.remove("hidden");
      mapStatsBadge.textContent = `${zonesData.length} Demo Zones • 0 Markers`;
      return;
    }

    emptyOverlay.classList.add("hidden");

    try {
      let markers = [];
      if (activeCategories.length === categoryCheckboxes.length) {
        const res = await fetchApi("/api/city/markers");
        markers = res.markers || [];
      } else {
        const results = await Promise.all(
          activeCategories.map((cat) => fetchApi(`/api/city/markers?category=${encodeURIComponent(cat)}`))
        );
        results.forEach((r) => {
          if (Array.isArray(r.markers)) {
            markers = markers.concat(r.markers);
          }
        });
      }

      if (markers.length === 0) {
        emptyOverlay.classList.remove("hidden");
      } else {
        markers.forEach((m) => {
          const color = CATEGORY_COLORS[m.category] || "#3b82f6";
          const icon = L.divIcon({
            className: "custom-marker-wrapper",
            html: `<div class="custom-marker-pin" style="background:${color};"></div>`,
            iconSize: [16, 16],
            iconAnchor: [8, 8],
          });

          const marker = L.marker([m.latitude, m.longitude], { icon });
          marker.bindPopup(`
            <div class="popup-card">
              <h4>${m.name}</h4>
              <p><strong>Zone:</strong> ${m.zone_name}</p>
              <p><strong>Category:</strong> ${CATEGORY_LABELS[m.category] || m.category}</p>
              <p><strong>Coordinates:</strong> ${m.latitude.toFixed(4)}, ${m.longitude.toFixed(4)}</p>
              <p><strong>Data Status:</strong> ${m.data_status}</p>
            </div>
          `);
          marker.addTo(markersLayerGroup);
        });
      }

      mapStatsBadge.textContent = `${zonesData.length} Demo Zones • ${markers.length} Demo Markers`;
    } catch (err) {
      errorMsgEl.textContent = "Failed to load markers: " + err.message;
      errorOverlay.classList.remove("hidden");
    }
  }

  function resetMapToCenter() {
    if (!map || !cityOverview) return;
    map.flyTo([cityOverview.center_latitude, cityOverview.center_longitude], cityOverview.default_zoom, {
      duration: 0.6,
    });
    setSearchFeedback("Map reset to Chennai center.", false);
    logActivity("Map viewport reset to Chennai center.");
  }

  function handleZoneSearch(event) {
    event.preventDefault();
    const query = zoneSearchInput.value.trim().toLowerCase();
    if (!query) {
      setSearchFeedback("Please enter a zone name to search.", true);
      return;
    }

    const match = zonesData.find(
      (z) => z.zone_name.toLowerCase() === query || z.zone_name.toLowerCase().includes(query)
    );

    if (!match) {
      setSearchFeedback(`No demonstration zone matched "${zoneSearchInput.value.trim()}".`, true);
      return;
    }

    selectZone(match.zone_id, true);
  }

  const CONGESTION_COLORS = {
    "Low congestion": "#22c55e",
    "Moderate congestion": "#eab308",
    "High congestion": "#f97316",
    "Severe congestion": "#ef4444",
  };

  async function loadAndRenderTrafficOverlay() {
    if (!trafficLayerGroup) return;
    trafficLayerGroup.clearLayers();
    if (toggleTrafficOverlay && !toggleTrafficOverlay.checked) {
      return;
    }

    try {
      const data = await fetchApi("/api/traffic/map");
      const zoneSummaryById = {};
      (data.zone_summaries || []).forEach((z) => {
        zoneSummaryById[z.zone_id] = z;
      });

      (data.observations || []).forEach((obs) => {
        const zSum = zoneSummaryById[obs.zone_id] || {};
        const cat = zSum.congestion_category || "Moderate congestion";
        const color = CONGESTION_COLORS[cat] || "#00d4ff";

        const circle = L.circleMarker([obs.latitude, obs.longitude], {
          radius: 7,
          color: "#ffffff",
          weight: 1.5,
          fillColor: color,
          fillOpacity: 0.88,
        });

        circle.bindPopup(`
          <div class="popup-card">
            <h4>${obs.location_name}</h4>
            <p><strong>Zone:</strong> ${zSum.zone_name || obs.zone_id}</p>
            <p><strong>Zone Congestion:</strong> ${cat} (${zSum.congestion_score ?? "--"})</p>
            <p><strong>Vehicles / Capacity:</strong> ${obs.vehicle_count} / ${obs.road_capacity}</p>
            <p><strong>Avg Speed:</strong> ${obs.average_speed ?? "--"} km/h</p>
            <p><strong>Status:</strong> ${obs.data_status} (Synthetic Demo)</p>
          </div>
        `);
        circle.addTo(trafficLayerGroup);
      });

      (data.hotspots || []).forEach((h) => {
        const ring = L.circleMarker([h.latitude, h.longitude], {
          radius: 14,
          color: "#ef4444",
          weight: 2.5,
          fillColor: "#ef4444",
          fillOpacity: 0.14,
          dashArray: "4 3",
        });
        ring.bindTooltip(`Hotspot #${h.rank}: ${h.zone_name} (${h.congestion_score}) — Synthetic Demo`);
        ring.addTo(trafficLayerGroup);
      });
    } catch (err) {
      logActivity("Traffic map overlay unavailable: " + err.message);
    }
  }

  const FLOOD_RISK_COLORS = {
    Low: "#22c55e",
    Moderate: "#eab308",
    High: "#f97316",
    "Very High": "#ef4444",
    Unavailable: "#647a9c",
  };

  async function loadAndRenderFloodOverlay() {
    if (!floodLayerGroup) return;
    floodLayerGroup.clearLayers();
    if (toggleFloodOverlay && !toggleFloodOverlay.checked) {
      return;
    }

    try {
      const data = await fetchApi("/api/flood/map");
      (data.zone_assessments || []).forEach((z) => {
        const color = FLOOD_RISK_COLORS[z.risk_category] || "#647a9c";
        const zonePolygon = zonesData.find((zd) => zd.zone_id === z.zone_id);
        if (zonePolygon && zonePolygon.geometry) {
          const poly = L.geoJSON(
            { type: "Feature", properties: z, geometry: zonePolygon.geometry },
            {
              style: {
                color,
                weight: 2,
                fillColor: color,
                fillOpacity: 0.25,
              },
            }
          );
          poly.bindPopup(`
            <div class="popup-card">
              <h4>${z.zone_name} — Modelled Flood Risk</h4>
              <p><strong>Risk Category:</strong> ${z.risk_category} (${z.risk_score ?? "N/A"})</p>
              <p><strong>Context:</strong> ${z.geographic_context}</p>
              <p><strong>Confidence:</strong> ${z.confidence}</p>
              <p><strong>Note:</strong> Modelled risk indicator only — not inundation depth.</p>
            </div>
          `);
          poly.addTo(floodLayerGroup);
        }
      });

      (data.water_bodies || []).forEach((wb) => {
        const marker = L.circleMarker([wb.latitude, wb.longitude], {
          radius: 6,
          color: "#ffffff",
          weight: 1.5,
          fillColor: "#06b6d4",
          fillOpacity: 0.9,
        });
        marker.bindPopup(`
          <div class="popup-card">
            <h4>${wb.feature_name}</h4>
            <p><strong>Type:</strong> Water Body (${wb.source})</p>
          </div>
        `);
        marker.addTo(floodLayerGroup);
      });
    } catch (err) {
      logActivity("Flood map overlay unavailable: " + err.message);
    }
  }

  const ENERGY_DEMAND_COLORS = {
    Low: "#22c55e",
    Moderate: "#eab308",
    High: "#f97316",
    "Very High": "#ef4444",
    Unavailable: "#647a9c",
  };

  async function loadAndRenderEnergyOverlay() {
    if (!energyLayerGroup) return;
    energyLayerGroup.clearLayers();
    if (toggleEnergyOverlay && !toggleEnergyOverlay.checked) return;

    try {
      const data = await fetchApi("/api/energy/map");
      (data.zone_summaries || []).forEach((z) => {
        const zonePolygon = zonesData.find((zd) => zd.zone_id === z.zone_id);
        if (!zonePolygon || !zonePolygon.geometry) return;
        const color = ENERGY_DEMAND_COLORS[z.demand_category] || "#647a9c";
        const poly = L.geoJSON(
          { type: "Feature", properties: z, geometry: zonePolygon.geometry },
          {
            style: {
              color,
              weight: 2,
              fillColor: color,
              fillOpacity: 0.26,
            },
          }
        );
        poly.bindPopup(`
          <div class="popup-card">
            <h4>${z.zone_name} — Synthetic Energy</h4>
            <p><strong>Consumption:</strong> ${z.energy_consumption_kwh ?? "--"} kWh</p>
            <p><strong>Peak Demand:</strong> ${z.peak_demand_kw ?? "--"} kW</p>
            <p><strong>Renewable:</strong> ${z.renewable_contribution_pct ?? "--"}%</p>
            <p><strong>Estimated Emissions:</strong> ${z.estimated_carbon_emissions_kg ?? "--"} kg</p>
            <p><strong>Demand Category:</strong> ${z.demand_category}</p>
            <p><strong>Status:</strong> SYNTHETIC — not live grid data</p>
          </div>
        `);
        poly.addTo(energyLayerGroup);

        const marker = L.circleMarker([z.latitude, z.longitude], {
          radius: 7,
          color: "#ffffff",
          weight: 1.5,
          fillColor: color,
          fillOpacity: 0.95,
        });
        marker.bindTooltip(`${z.zone_name}: ${z.demand_category} synthetic demand`);
        marker.on("click", () => selectZone(z.zone_id, false));
        marker.addTo(energyLayerGroup);
      });
    } catch (err) {
      logActivity("Energy map overlay unavailable: " + err.message);
    }
  }

  function setupFilterListeners() {
    if (toggleTrafficOverlay) {
      toggleTrafficOverlay.addEventListener("change", loadAndRenderTrafficOverlay);
    }
    if (toggleFloodOverlay) {
      toggleFloodOverlay.addEventListener("change", loadAndRenderFloodOverlay);
    }
    if (toggleEnergyOverlay) {
      toggleEnergyOverlay.addEventListener("change", loadAndRenderEnergyOverlay);
    }
    filterAllCheckbox.addEventListener("change", () => {
      const checked = filterAllCheckbox.checked;
      categoryCheckboxes.forEach((cb) => {
        cb.checked = checked;
      });
      loadAndRenderMarkers();
    });

    categoryCheckboxes.forEach((cb) => {
      cb.addEventListener("change", () => {
        const allChecked = Array.from(categoryCheckboxes).every((item) => item.checked);
        filterAllCheckbox.checked = allChecked;
        loadAndRenderMarkers();
      });
    });
  }

  function setupFullscreenControl() {
    if (!fullscreenMapBtn || !mapContainer) return;
    fullscreenMapBtn.addEventListener("click", () => {
      if (!document.fullscreenElement) {
        if (mapContainer.requestFullscreen) {
          mapContainer.requestFullscreen();
        }
      } else if (document.exitFullscreen) {
        document.exitFullscreen();
      }
    });

    document.addEventListener("fullscreenchange", () => {
      if (map) {
        setTimeout(() => map.invalidateSize(), 200);
      }
    });
  }

  async function init() {
    if (typeof L === "undefined") {
      loadingOverlay.classList.add("hidden");
      errorMsgEl.textContent = "Leaflet library failed to load. Check internet connectivity.";
      errorOverlay.classList.remove("hidden");
      return;
    }

    try {
      const [overview, zonesRes, metadata] = await Promise.all([
        fetchApi("/api/city/overview"),
        fetchApi("/api/city/zones"),
        fetchApi("/api/city/metadata"),
      ]);

      cityOverview = overview;
      zonesData = zonesRes.zones || [];

      if (metadata && metadata.demonstration_data_disclosure) {
        transparencyText.innerHTML =
          `<strong>${metadata.map_provider}:</strong> Geographic map data (${metadata.map_attribution}). ` +
          `<strong>Demonstration data:</strong> ${metadata.demonstration_data_disclosure}`;
      }

      map = L.map("cityMap", {
        center: [overview.center_latitude, overview.center_longitude],
        zoom: overview.default_zoom,
        zoomControl: true,
      });

      osmLayer = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors",
      });
      osmLayer.addTo(map);

      zonesLayerGroup = L.layerGroup().addTo(map);
      markersLayerGroup = L.layerGroup().addTo(map);
      trafficLayerGroup = L.layerGroup().addTo(map);
      floodLayerGroup = L.layerGroup().addTo(map);
      energyLayerGroup = L.layerGroup().addTo(map);

      renderZones(zonesData);
      await loadAndRenderMarkers();
      await loadAndRenderTrafficOverlay();
      await loadAndRenderFloodOverlay();
      await loadAndRenderEnergyOverlay();

      loadingOverlay.classList.add("hidden");
      logActivity(`Loaded Chennai interactive map (${zonesData.length} demo zones).`);
    } catch (err) {
      loadingOverlay.classList.add("hidden");
      errorMsgEl.textContent = "Map initialization error: " + err.message;
      errorOverlay.classList.remove("hidden");
      logActivity("Map initialization failed: " + err.message);
    }

    zoneSearchForm.addEventListener("submit", handleZoneSearch);
    resetMapBtn.addEventListener("click", resetMapToCenter);
    resetZoneBtn.addEventListener("click", resetZoneSelection);
    setupFilterListeners();
    setupFullscreenControl();
  }

  function invalidateMapSize() {
    if (map) {
      setTimeout(() => map.invalidateSize(), 150);
    }
  }

  return {
    init,
    invalidateMapSize,
  };
})();
