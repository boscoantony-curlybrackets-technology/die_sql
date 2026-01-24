# Normalization Rules (v0.1)

The planner uses deterministic heuristics:

## Dimension candidates
- Text / varchar columns with low distinct ratio (based on `pg_stats.n_distinct`)
- "Code + name" pairs where code has low distinct count and name correlates
- Stable enumerations (small most-common-values list)

## Fact candidates
- Tables with timestamps and numeric measures
- Log/event tables are treated as facts at their primary key grain

## Keys
- Surrogate keys are generated for dimensions for BI join stability.
- Natural keys are preserved with `UNIQUE` constraints.

## Integrity
- Source schema is never modified.
- Derived schemas contain internal foreign keys and indexes for performance.

This version includes a canonical plan for the bundled `public.raw_*` sample tables.
