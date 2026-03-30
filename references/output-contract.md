# Output Contract

## Canonical Order

Always produce outputs in this order:

1. Structured result
2. Written analysis
3. Static map specification or rendered map output

The report and map must be derived from the same structured result.

## Structured Result

Use a schema with at least these fields:

```json
{
  "task_type": "",
  "site_input": {},
  "resolved_geometry": {},
  "analysis_extent": {},
  "source_layers": [],
  "quality_checks": [],
  "validation_actions": [],
  "derived_metrics": {},
  "confidence_level": "",
  "warnings": [],
  "report_payload": {},
  "map_payload": {}
}
```

### Required Semantics

- `task_type`: traffic, hydrology, land-use, site-context, or another named module
- `site_input`: the original user input and any clarification assumptions
- `resolved_geometry`: the working point, line, polygon, or bounding box used
- `analysis_extent`: the actual extent used for the module
- `source_layers`: primary and validation sources, including why they were used
- `quality_checks`: checks performed and what they found
- `validation_actions`: external comparisons, repairs, or downgrade decisions
- `derived_metrics`: module-specific summaries and key measurements
- `confidence_level`: high, medium, or low
- `warnings`: what should be treated cautiously

## Written Analysis

Include these sections:

### Scope

- what was analyzed
- what geometry and extent were used
- what main sources were consulted

### Findings

- the main analytical observations for the requested module
- only claim what the structured result supports

### Evidence Quality

- data coherence
- anomaly summary
- confidence level

### Validation and Repair

- what was checked externally
- what was cleaned or repaired
- what was left unresolved

### Risks and Limits

- which statements are reliable
- which statements are directional only

## Static Map

At minimum, the map output should specify or include:

- title
- site boundary or working geometry
- active thematic layers
- legend
- labels or annotations when helpful
- a clear visual hierarchy

The static map should feel like a professional GIS export, not a casual screenshot.

## Output Discipline

- Never provide a polished narrative without the confidence context.
- Never let the map imply more certainty than the structured result supports.
- If evidence is weak, the downgrade must appear in both the report and the map notes.
