from langchain_core.tools import tool
from pydantic import BaseModel, Field


class MLOpsInput(BaseModel):
    check_type: str = Field(default="drift", description="Type of metric to fetch: 'drift', 'accuracy', or 'system'")


def _accuracy_text() -> str:
    from backend.analytics import load_model_metrics, model_status

    metrics = load_model_metrics()
    if not metrics:
        return "Model accuracy: not measured yet. The model has not completed a training run with backtesting."
    baseline = metrics["baseline"]["accuracy_pct"]
    lines = [
        f"Forecast model: method {metrics['method']}, status {model_status(metrics)}, "
        f"last trained {str(metrics.get('trained_at', 'unknown'))[:10]} on sales through {metrics['data_through']}.",
        f"Backtested accuracy: {metrics['accuracy_pct']}% (error, WAPE: {metrics['wape'] * 100:.1f}%). "
        f"Repeating last month's sales would reach {baseline}%.",
    ]
    recent = metrics.get("backtest", [])[-6:]
    if recent:
        months = ", ".join(f"{point['period']}: {point['accuracy_pct']}%" for point in recent)
        lines.append(f"Accuracy in the last tested months: {months}.")
    return "\n".join(lines)


def _drift_text() -> str:
    from backend.routers.mlops import _compute_drift

    results = _compute_drift()
    if not results:
        return "Data drift: not enough data to compare."
    lines = ["Data drift, the last 90 days of data against the year before (KS test):"]
    for result in results:
        verdict = "changed" if result["status"] == "warning" else "stable"
        lines.append(f"- {result['feature']}: {verdict} (difference {result['drift']}, p = {result['p_value']})")
    return "\n".join(lines)


def _system_text() -> str:
    from backend.routers.mlops import _compute_system_metrics

    values = _compute_system_metrics()
    shown = [f"{name.upper()}: {value}%" for name, value in values.items() if value is not None]
    return "Server load now: " + (", ".join(shown) if shown else "not available on this server.")


def mlops_summary() -> str:
    """Accuracy and drift; server load is left out because it is only true for a moment."""
    return f"{_accuracy_text()}\n{_drift_text()}"


@tool("get_mlops_metrics", args_schema=MLOpsInput)
def get_mlops_metrics(check_type: str = "drift") -> str:
    """Fetches the measured accuracy of the forecast model, data drift, or current server load."""
    checks = {"accuracy": _accuracy_text, "drift": _drift_text, "system": _system_text}
    if check_type not in checks:
        return f"Unknown check_type '{check_type}'. Valid options are 'accuracy', 'drift', 'system'."
    try:
        return checks[check_type]()
    except Exception as exc:
        return f"Could not read the {check_type} metrics: {type(exc).__name__}"
