# Quality Rules

## Purpose

Use this reference before turning fetched geospatial layers into analytical conclusions.

## Core Principle

Every fetched layer is provisional until it passes quality checks. This applies to roads, water, buildings, land use, POIs, green areas, and derived site boundaries.

## Required Check Families

### Completeness

Ask:

- Are key objects present inside the analysis extent?
- Is coverage dense enough for the requested task?
- Are important attributes missing at a rate that undermines interpretation?

Common signals:

- missing major roads or water features
- empty or near-empty land-use coverage in a dense urban area
- POI sparsity that contradicts visible built context

### Topology and Plausibility

Ask:

- Does the geometry behave like the phenomenon it represents?
- Are networks connected where they should plausibly connect?
- Are there isolated fragments, overlaps, gaps, or abrupt breaks that look wrong?

Common signals:

- broken transport networks
- fragmented water systems
- impossible overlaps or slivers
- abrupt boundary jumps that would change the conclusion
- invalid or unclosed site-boundary geometry

### Cross-Source Consistency

Ask:

- Does another credible source disagree in a way that matters?
- Are the mismatches small and tolerable, or material to the analysis?

Common signals:

- OSM indicates a major corridor missing from official data, or vice versa
- water extents differ enough to alter water-risk interpretation
- boundary mismatch changes adjacency or access conclusions
- land-use or POI evidence is too sparse to justify strong functional claims

## First-Line Rule Checks

At minimum, the skill should be able to check these cases before stronger analysis:

- `network_connectivity`: road-line continuity for traffic tasks
- `water_continuity`: water-line continuity for hydrology tasks
- `site_boundary_validity`: missing or unclosed polygon rings for site boundaries
- `land_use_support`: sparse land-use / building / amenity support for land-use interpretation

## Severity Levels

### Minor

Examples:

- minor field inconsistency
- duplicate features
- small geometry noise

Required behavior:

- allow bounded cleaning
- keep normal confidence if the issue is not conclusion-changing
- log the cleanup

### Moderate

Examples:

- local discontinuity
- partial feature absence
- conflicting classifications

Required behavior:

- validate externally
- allow only evidence-backed repair
- reduce confidence if uncertainty remains

### Severe

Examples:

- core network unusable
- large thematic gaps
- contradictions that overturn the analysis narrative

Required behavior:

- stop strong conclusions
- return partial findings plus explicit risk notes
- do not mask the problem with speculative repair

## Repair Boundaries

### Safe Automatic Cleaning

- normalize fields
- remove duplicates
- clean minor geometry artifacts
- merge tiny fragments when clearly part of one feature

### Validation-Required Repair

- reconnecting networks
- extending water continuity
- completing boundaries
- reclassifying major features

### Forbidden Invention

- adding new major roads without evidence
- adding new water bodies without evidence
- generating authoritative parcel boundaries from guesswork
- changing geometry enough to materially alter the conclusion without a source-backed reason

## Confidence Rules

- High confidence: core layers are coherent and any cleanup is minor.
- Medium confidence: analysis is usable, but validation or moderate repair was needed.
- Low confidence: evidence gaps remain large enough that conclusions are only directional.

Always separate the conclusion from the confidence statement.
