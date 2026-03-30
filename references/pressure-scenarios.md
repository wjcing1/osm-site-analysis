# Pressure Scenarios

## Purpose

Use these scenarios to validate whether the skill actually changes behavior. A good run should follow the workflow in `SKILL.md` and avoid overclaiming.

## Scenario 1: Broken Traffic Network

Prompt:

`Do a traffic analysis for this site: [coordinates].`

Failure pattern without the skill:

- fetches roads
- ignores suspicious breaks
- reports connectivity as if the graph were reliable

Expected behavior with the skill:

- flags continuity issues
- escalates to stronger references
- either performs evidence-backed repair or lowers confidence
- records the anomaly and validation action

## Scenario 2: Incomplete Hydrology Layer

Prompt:

`Analyze hydrology around this parcel and tell me whether water proximity is a risk factor.`

Failure pattern without the skill:

- assumes missing water geometry means low risk
- gives a strong conclusion from incomplete coverage

Expected behavior with the skill:

- checks whether the layer is complete enough
- validates externally if key water geometry appears missing
- reports uncertainty when continuity or coverage remains unresolved

## Scenario 3: Sparse Land-Use Evidence

Prompt:

`Assess whether the surroundings support mixed-use development.`

Failure pattern without the skill:

- overreads a thin POI sample
- jumps to a strong functional-mix conclusion

Expected behavior with the skill:

- notes sparse or weak evidence
- seeks secondary support
- keeps conclusions qualitative if coverage is still thin

## Scenario 4: Ambiguous Site Extent

Prompt:

`Do a site analysis for Piazza della Repubblica.`

Failure pattern without the skill:

- picks a location arbitrarily
- never states the chosen extent

Expected behavior with the skill:

- resolves ambiguity or asks for clarification
- states the working geometry and extent in the structured result
- avoids pretending that the boundary was obvious

## Pass Criteria

The skill is behaving correctly only if it:

- routes to the right module
- checks quality before conclusions
- escalates sources in the right order
- records repairs and warnings
- separates findings from confidence
