from die.generate import generate_sql

def test_generate_sql(tmp_path):
    plan = {
        "version": 1,
        "source_schema": "public",
        "target_schema": "norm",
        "bi_schema": "bi",
        "dimensions": [{"name": "dim_x", "natural_key": ["x"], "columns": {"x": "text"}}],
        "facts": [],
        "views": [],
    }
    files = generate_sql(plan, str(tmp_path))
    assert any(p.endswith("00_schemas.sql") for p in files)
    assert any(p.endswith("10_dimensions.sql") for p in files)
