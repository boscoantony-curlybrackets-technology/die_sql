# Architecture

DIE implements a non-destructive modeling pipeline:

1. **Source layer** (`public` or user-specified)
   - Operational tables remain unchanged.

2. **Decision layer** (`norm`)
   - Dimension tables (`dim_*`) and fact tables (`fact_*`)
   - Surrogate keys for join stability
   - Natural keys retained as unique constraints for traceability

3. **Intelligence layer** (`bi`)
   - Read-friendly views (`v_*`) for BI tools and external AI applications

## Pipeline
- `inspect`: information_schema + catalog metadata
- `profile`: pg_stats-based lightweight column statistics
- `plan`: heuristics-first model inference (optional ML hooks can be added)
- `generate`: idempotent SQL migrations
- `apply`: executes migrations in order

## Design principles
- Parallel schemas (no destructive changes)
- Explainability: every inference is derived from deterministic signals
- Auditability: lineage columns and keys maintained in facts
