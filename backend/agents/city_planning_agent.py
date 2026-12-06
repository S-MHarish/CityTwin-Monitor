"""Rule-based cross-domain planning over validated agent findings."""

import time
from typing import Any, Dict, Iterable, List, Tuple

from backend.agents.base_agent import base_output
from backend.models import STATUS_SYNTHETIC, STATUS_UNAVAILABLE

DOMAIN_LABELS = {
    "traffic": "Traffic Intelligence Agent",
    "flood": "Flood Intelligence Agent",
    "energy": "Energy Intelligence Agent",
}


def _zone_key(zone: Dict[str, Any]) -> str:
    zone_id = zone.get("zone_id")
    name = zone.get("zone_name")
    return str(zone_id or name or "").strip().casefold()


def _domain_zones(output: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    zones = {}
    for zone in output.get("affected_zones", []):
        if not isinstance(zone, dict):
            continue
        key = _zone_key(zone)
        if key:
            zones[key] = zone
    return zones


def _findings_for_zone(output: Dict[str, Any], zone_name: str) -> List[str]:
    needle = zone_name.casefold()
    return [
        finding
        for finding in output.get("key_findings", [])
        if isinstance(finding, str) and needle in finding.casefold()
    ]


class CityPlanningAgent:
    name = "City Planning Agent"

    def run(
        self,
        traffic: Dict[str, Any],
        flood: Dict[str, Any],
        energy: Dict[str, Any],
    ) -> Dict[str, Any]:
        started = time.perf_counter()
        inputs = {"traffic": traffic, "flood": flood, "energy": energy}
        usable = {
            domain: output
            for domain, output in inputs.items()
            if isinstance(output, dict)
            and output.get("status") in {"success", "partial", "degraded"}
        }
        zone_maps = {
            domain: _domain_zones(output)
            for domain, output in usable.items()
        }
        all_keys = set().union(*(set(zones) for zones in zone_maps.values())) if zone_maps else set()
        shared_keys = sorted(
            key for key in all_keys
            if sum(key in zones for zones in zone_maps.values()) >= 2
        )

        cross_domain: List[Dict[str, Any]] = []
        for key in shared_keys:
            domains = [domain for domain, zones in zone_maps.items() if key in zones]
            representative = zone_maps[domains[0]][key]
            zone_name = representative.get("zone_name", key)
            evidence = {
                domain: {
                    "data_status": usable[domain].get("data_status", STATUS_UNAVAILABLE),
                    "findings": _findings_for_zone(
                        usable[domain],
                        zone_maps[domain][key].get("zone_name", zone_name),
                    ),
                }
                for domain in domains
            }
            cross_domain.append({
                "zone_id": representative.get("zone_id"),
                "zone_name": zone_name,
                "related_domains": domains,
                "priority": "High" if len(domains) == 3 else "Medium",
                "evidence": evidence,
                "limitations": [
                    "Shared geographic findings identify an investigation priority, not a causal relationship.",
                    "Synthetic, approximate, and modelled inputs retain their source limitations.",
                    "Flood-risk indicators do not confirm inundation or a flood event.",
                ],
                "missing_data": [
                    f"Validated {domain} measurements are unavailable."
                    for domain in ("traffic", "flood", "energy")
                    if domain not in usable
                ],
                "interpretation": (
                    "Multiple domain findings identify this zone for further investigation; "
                    "overlap does not establish causation."
                ),
            })

        recommendations: List[Dict[str, Any]] = []
        domain_pairs: Iterable[Tuple[str, str, str, str]] = (
            ("traffic", "energy", "Coordinate mobility and energy-efficiency investigations",
             "Review these separate priorities together without inferring that traffic causes energy demand."),
            ("traffic", "flood", "Coordinate mobility and drainage field investigations",
             "Assess operational planning needs together; modelled flood risk is not a confirmed flood."),
            ("flood", "energy", "Review infrastructure resilience across flood and energy planning",
             "Consider site surveys for resilience planning; shared indicators do not establish exposure or failure."),
        )
        for left, right, title, description in domain_pairs:
            pair_zones = [
                finding for finding in cross_domain
                if left in finding["related_domains"] and right in finding["related_domains"]
            ]
            if not pair_zones:
                continue
            supporting = sorted({
                statement
                for finding in pair_zones
                for domain in (left, right)
                for statement in finding["evidence"][domain]["findings"]
            })
            if not supporting:
                supporting = [
                    f"Validated {domain} findings overlap in {finding['zone_name']}."
                    for finding in pair_zones
                    for domain in (left, right)
                ]
            recommendations.append({
                "title": title,
                "description": description,
                "affected_zones": [finding["zone_name"] for finding in pair_zones],
                "related_domains": [left, right],
                "priority": "High" if any(item["priority"] == "High" for item in pair_zones) else "Medium",
                "supporting_findings": supporting,
                "limitations": (
                    "Evidence may include synthetic or modelled indicators; verify conditions with "
                    "field measurements before intervention."
                ),
            })

        known_gaps = []
        if "traffic" not in usable or usable.get("traffic", {}).get("data_status") in {
            STATUS_SYNTHETIC, STATUS_UNAVAILABLE
        }:
            known_gaps.append("Verified live or historical traffic observations.")
        if "flood" not in usable or usable.get("flood", {}).get("data_status") == STATUS_UNAVAILABLE:
            known_gaps.append("Verified zone-level rainfall gauges and flood observations.")
        if "flood" in usable:
            flood_provenance = usable["flood"].get("data_provenance", {})
            if flood_provenance.get("terrain_elevation") == STATUS_UNAVAILABLE:
                known_gaps.append("Verified Digital Elevation Model and elevation data.")
        if "energy" not in usable or usable.get("energy", {}).get("data_status") in {
            STATUS_SYNTHETIC, STATUS_UNAVAILABLE
        }:
            known_gaps.append("Verified utility meter data and a regional carbon-emission factor.")
        for domain in inputs:
            if domain not in usable:
                known_gaps.append(f"{DOMAIN_LABELS[domain]} did not provide usable validated findings.")

        if known_gaps:
            supporting_gaps = [
                f"No usable {domain} measurements were available for this analysis."
                for domain in inputs
                if domain not in usable
            ]
            if not supporting_gaps:
                supporting_gaps = [
                    finding
                    for output in usable.values()
                    for finding in output.get("key_findings", [])
                    if isinstance(finding, str)
                ][:3]
            recommendations.append({
                "title": "Close priority city data gaps",
                "description": "Collect and validate missing observations before committing to cross-domain interventions.",
                "affected_zones": [],
                "related_domains": [domain for domain in inputs if domain not in usable],
                "priority": "Medium",
                "supporting_findings": supporting_gaps or ["Current data limitations are documented in this report."],
                "limitations": "Data collection recommendations do not imply that any hazard or service failure has occurred.",
            })

        findings = [
            f"{len(cross_domain)} zone(s) have findings in multiple validated domains."
            if cross_domain
            else "No overlapping affected zones were established from the available validated findings."
        ]
        if known_gaps:
            findings.append(f"{len(known_gaps)} data limitation(s) require follow-up.")

        provenance = {
            domain: output.get("data_status", STATUS_UNAVAILABLE)
            for domain, output in usable.items()
        }
        data_status = (
            STATUS_SYNTHETIC
            if STATUS_SYNTHETIC in provenance.values()
            else STATUS_UNAVAILABLE
            if not usable
            else next(iter(provenance.values()))
        )
        affected = [
            {
                "zone_id": item["zone_id"],
                "zone_name": item["zone_name"],
                "related_domains": item["related_domains"],
            }
            for item in cross_domain
        ]
        return base_output(
            self.name,
            "partial" if len(usable) < len(inputs) else "success",
            "Rule-based cross-domain analysis completed using validated findings only.",
            affected,
            findings,
            recommendations,
            [DOMAIN_LABELS[domain] for domain in usable],
            data_status,
            "Qualitative planning synthesis only; overlap is not causation or statistical validation",
            execution_duration_ms=(time.perf_counter() - started) * 1000,
            data_provenance=provenance,
        ) | {
            "cross_domain_findings": cross_domain,
            "missing_data": sorted(set(known_gaps)),
            "limitations": [
                "No causal inference or statistical validation is performed.",
                "Flood findings are modelled risk indicators, not confirmed flooding.",
                "Traffic and energy source data may be synthetic demonstrations.",
            ],
        }
