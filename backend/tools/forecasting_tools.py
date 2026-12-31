from datetime import date

import pandas as pd
from langchain_core.tools import tool
from pydantic import BaseModel, Field

def get_ml_model():
    from backend.globals import load_ml_model

    return load_ml_model()

class ForecastInput(BaseModel):
    product_id: str = Field(..., description="The unique identifier of the product to forecast, e.g. 'BL_KIT', 'FAN_STD'")
    horizon_months: int = Field(default=3, description="Number of months into the future to generate a forecast for.")

def _forecast_text(product_id: str, horizon_months: int) -> str:
    model = get_ml_model()
    if not model:
        return "Error: Forecasting ML model is currently not loaded or unavailable."
    try:
        forecast = model.predict(
            product_id,
            n_months=horizon_months,
            start_period=pd.Period(date.today(), freq="M") + 1,
        )
    except Exception as exc:
        return f"Failed to generate forecast for {product_id}: {exc}"
    if forecast.empty:
        return f"No forecast for {product_id}: it has no sales history."
    lines = [f"Forecast for product {product_id} over {horizon_months} months:"]
    for _, row in forecast.iterrows():
        confidence = row["confidence_level"]
        measured = "not measured" if confidence is None or confidence != confidence else f"{confidence}%"
        lines.append(
            f"- Month: {row['period']}, Predicted Demand: {row['predicted_demand']} units, "
            f"Trend: {row['demand_trend']}, Confidence (backtested accuracy): {measured}"
        )
    return "\n".join(lines) + "\n"


@tool("generate_forecast", args_schema=ForecastInput)
def generate_forecast(product_id: str, horizon_months: int = 3) -> str:
    """Generates a multi-month demand forecast for a specific product using the trained demand model."""
    return _forecast_text(product_id, horizon_months)


def generate_forecast_cli(product_id: str, horizon_months: int = 3) -> str:
    """Plain-function version of the `generate_forecast` tool for scripts and the REPL."""
    return _forecast_text(product_id, horizon_months)
