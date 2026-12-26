from pathlib import Path


def test_dashboard_entrypoint_exists():
    dashboard = Path(__file__).parents[1] / "dashboard" / "app.py"
    assert dashboard.exists()


def test_dashboard_compiles():
    source = (Path(__file__).parents[1] / "dashboard" / "app.py").read_text(encoding="utf-8")
    compile(source, "dashboard/app.py", "exec")
