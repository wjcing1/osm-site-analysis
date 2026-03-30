# Data Sources and Validation Order

## Purpose

Use this reference when deciding where data should come from and when to escalate beyond the primary OSM-oriented source.

## Primary OSM-Oriented Interfaces

### Place Resolution

Use an OSM-compatible geocoding source to convert:

- address to point or area
- place name to point or area
- ambiguous location strings to candidates for clarification

Expected use:

- resolve the site before analysis
- derive a working boundary when a polygon is available
- request clarification when multiple plausible matches exist

### Feature Querying

Use an OSM-oriented feature query interface to fetch:

- roads and paths
- water bodies and channels
- buildings
- land-use polygons
- POIs and transport stops
- green areas and infrastructure proxies

Expected use:

- fetch only the layers needed for the active analysis module
- store query assumptions and extent alongside the result

### Visual Reference

Use map tiles or visual references only as supporting evidence, not as the sole source of geometry creation.

Expected use:

- shape plausibility checks
- continuity checks
- sanity checks for major missing features

## Validation Escalation Order

When the OSM-oriented data is insufficient, use this order:

1. Official open data
2. Map platform or imagery reference
3. Limited rule-based inference

Do not skip directly from low-quality OSM output to inference unless no stronger source is available.

## When to Escalate

Escalate when any of these conditions appear:

- a core thematic layer is incomplete
- topology or spatial continuity is implausible
- source coverage is too sparse for the requested confidence level
- cross-source comparison reveals a conflict large enough to affect conclusions

## Decision Examples

### Broken Road Network

If the road graph contains suspicious breaks, disconnected stubs, or isolated segments that undermine access or connectivity analysis:

1. mark the anomaly
2. check official transport or base-map sources if available
3. compare with map or imagery reference
4. only perform limited reconnection when supported by evidence
5. downgrade confidence if continuity still cannot be defended

### Incomplete Water Body or Watercourse

If a river, canal, lake edge, or drainage feature appears discontinuous or missing:

1. check official hydrography or environmental open data first
2. compare with visual or map reference
3. avoid inventing new hydrographic geometry
4. report uncertainty if continuity remains unresolved

### Weak Land-Use Support

If land-use polygons or POIs are too sparse to support strong functional conclusions:

1. use official planning/open land-use data if available
2. compare with secondary map references
3. keep conclusions qualitative if evidence is still weak

## Source Handling Rules

- Record which source was primary and which source was used for validation.
- Record why escalation happened.
- Distinguish observed geometry from inferred interpretation.
- Prefer partial but honest output over unsupported completeness.
