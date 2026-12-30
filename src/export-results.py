"""Recompute problem 1 outputs and write them to ``results/*.csv``.

Usage: python src/export-results.py
The five original contest attachments must be placed under ``data/`` first.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from data import load_population, load_service_demand
from problem1 import (
    YEARS,
    constrained_demand,
    forecast_elderly,
    theoretical_demand,
)


def main():
    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)

    df_pop, p_sh, p_hd = load_population()
    df_freq, df_price, caps = load_service_demand()

    forecasts = forecast_elderly(df_pop, p_sh, p_hd)
    for year in range(1, YEARS + 1):
        forecasts[year].to_csv(
            out_dir / f"forecast-year{year}.csv", index=False, encoding="utf-8-sig"
        )

    df_theory = theoretical_demand(forecasts[YEARS], df_freq)
    df_theory.to_csv(out_dir / "theoretical-demand.csv", encoding="utf-8-sig")

    results_by_type, df_total = constrained_demand(
        forecasts[YEARS], df_freq, df_price, caps, df_pop
    )
    for abbr, df_type in results_by_type:
        name = abbr.replace("_", "-")
        df_type.to_csv(out_dir / f"constrained-{name}.csv", encoding="utf-8-sig")
    df_total.to_csv(out_dir / "constrained-total.csv", encoding="utf-8-sig")

    print(f"Wrote 5 forecast CSVs, 1 theoretical-demand CSV and 4 constrained CSVs to {out_dir}")


if __name__ == "__main__":
    main()
