---
name: osm-site-analysis
description: Use when doing site analysis from a place, boundary, or coordinates and the work needs OpenStreetMap-first geospatial data, cross-source validation, confidence-aware conclusions, or static map output for traffic, hydrology, land use, or surrounding context.
---

# OSM Site Analysis

## Overview

Use this skill for early-stage site analysis that starts with the OpenStreetMap ecosystem but does not blindly trust fetched data. The core pattern is: resolve the site, fetch OSM-first data, check quality, validate externally when needed, then produce a structured result before writing the report or drawing the map.

## When to Use

- The user asks for traffic, hydrology, land use, facilities, or general site-context analysis.
- The input is an address, place name, coordinates, bounding box, or boundary geometry.
- The output should include structured findings, a written analysis, or a QGIS-like static visualization.
- Data quality may be uncertain and conclusions need confidence labels or validation notes.

Do not use this skill for survey-grade deliverables, legal/regulatory determinations, or unsupported feature invention.

## Workflow

1. Resolve the site geometry and analysis extent.
2. Route only to the module required by the user request.
3. Fetch primary data from the OSM ecosystem.
4. Run completeness, topology/plausibility, and cross-source checks before analysis.
5. If the data is weak or contradictory, validate in this order: official open data, map/imagery reference, limited rule-based inference.
6. Apply only bounded cleaning or repair. Do not invent major geography without evidence.
7. Build the canonical structured result.
8. Generate the written analysis and static map from that same result.

## Module Routing

- Traffic: road hierarchy, network continuity, access, transit, walkability proxies
- Hydrology: water bodies, channels, drainage-related features, continuity, water-risk hints
- Land use: building footprints, land-use tags, development intensity, functional mix
- Site context: boundary, adjacent roads, nearby buildings, green areas, key infrastructure

Run the minimum necessary module set. Do not default to full-package analysis unless the user explicitly asks for it.

## Required Behaviors

- Treat fetched data as candidate evidence, not ground truth.
- Separate findings from confidence.
- Leave an audit trail of sources, anomalies, validation actions, and repairs.
- Downgrade output when evidence is insufficient.
- Keep report claims consistent with the structured result.

## References

- Read [references/data-sources.md](references/data-sources.md) when selecting interfaces or escalation order.
- Read [references/quality-rules.md](references/quality-rules.md) before making analytical claims from fetched layers.
- Read [references/output-contract.md](references/output-contract.md) before formatting the result, report, or map.
- Read [references/pressure-scenarios.md](references/pressure-scenarios.md) to validate the skill against failure cases.

## Scripts

- Use [scripts/fetch_osm_context.py](scripts/fetch_osm_context.py) to fetch OSM-first context into a structured JSON payload.
- Use [scripts/check_quality.py](scripts/check_quality.py) to run lightweight anomaly checks and derive a confidence level.
- Use [scripts/render_static_map.py](scripts/render_static_map.py) to turn a structured result into an SVG static map.
- Use [scripts/run_site_analysis.py](scripts/run_site_analysis.py) to run the end-to-end pipeline and write structured output, quality notes, report, and map artifacts.
- Use [scripts/smoke_test_live_api.py](scripts/smoke_test_live_api.py) when you need a real-network smoke check against live geocoding and Overpass responses.

## Common Mistakes

- Pulling OSM data and treating it as final without quality checks
- Running unrelated modules instead of task-based routing
- Repairing missing networks or water systems without external support
- Writing a confident report when the evidence should be labeled medium or low confidence
