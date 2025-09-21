import typer
from .runner import snap_baseline, run_tests, approve_current, init_project

app = typer.Typer(add_completion=False, help="UIpix Checker: Visual Regression Testing CLI")

@app.command()
def init():
    """Create sample config and folders."""
    ok = init_project()
    raise typer.Exit(code=0 if ok else 2)

@app.command()
def snap(config: str = "visreg.config.yaml"):
    """Capture baseline screenshots for all tests."""
    ok = snap_baseline(config_path=config)
    raise typer.Exit(code=0 if ok else 2)

@app.command()
def test(config: str = "visreg.config.yaml", report: str = "reports/index.html"):
    """Compare current screenshots vs baseline, output HTML report."""
    ok, failures = run_tests(config_path=config, report_path=report)
    raise typer.Exit(code=0 if ok else 1)

@app.command()
def approve(config: str = "visreg.config.yaml", all: bool = typer.Option(False, help="Approve all current as baseline")):
    """Promote current screenshots to baseline (for passing tests by default)."""
    ok = approve_current(config_path=config, approve_all=all)
    raise typer.Exit(code=0 if ok else 2)

if __name__ == "__main__":
    app()
