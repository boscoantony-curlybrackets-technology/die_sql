from die.planner import build_plan

def test_build_plan_minimal():
    schema = {"schema": "public", "tables": []}
    profile = {"schema": "public", "tables": []}
    plan = build_plan(schema, profile)
    assert plan["target_schema"] == "norm"
    assert plan["bi_schema"] == "bi"
