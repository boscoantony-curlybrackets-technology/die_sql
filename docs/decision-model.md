# Decision Model

DIE is intended to produce a decision-grade analytical foundation:
- Consistent dimensions for stable joins
- Facts with explicit grain and timestamps
- BI views that reflect business-friendly semantics

In v0.1, the planner is:
- Deterministic and sample-aware for the bundled dataset
- Heuristics-driven for generic schemas (low-cardinality dimension inference)

Future extensions can add:
- Functional dependency discovery
- Join inference across tables
- Incremental sync / CDC
