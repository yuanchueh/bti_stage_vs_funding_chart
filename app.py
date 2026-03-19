"""
app.py – Dash application entry point.

Run:
    python app.py

Then open http://localhost:8050 in your browser.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import dash
import dash_auth
from dash import Input, Output, State, callback_context
import plotly.graph_objects as go

# Ensure project root is on the path when run directly
sys.path.insert(0, str(Path(__file__).parent))

import config
import data as data_module
import placement as placement_module
import chart as chart_module
from layout import build_layout
from export import export_figure

# ---------------------------------------------------------------------------
# 1.  Pre-load all logos at startup (cached as base64; never re-read from disk)
# ---------------------------------------------------------------------------
CSV_PATH = Path(__file__).parent / "logos" / "logos.csv"

print("[app] Loading data and encoding logos (one-time startup)…")
df_all = data_module.load_data(CSV_PATH)
years  = sorted(df_all["year"].unique().tolist())
print(f"[app] Ready – {len(df_all)} companies, cohort years: {years}")

# Compute the full axis range once; all figures share these bounds
_FULL_AXIS = placement_module.compute_axis_ranges(df_all)

# ---------------------------------------------------------------------------
# 2.  Dash app
# ---------------------------------------------------------------------------
app = dash.Dash(
    __name__,
    title = "BTI Portfolio Map",
    suppress_callback_exceptions = True,
)

# ---------------------------------------------------------------------------
# Basic auth — credentials are read from environment variables so they are
# never committed to source control.  Set DASH_USERNAME and DASH_PASSWORD in
# your hosting environment (e.g. Render dashboard → Environment).
#
# Local dev: the env vars are optional; if unset the app runs without auth so
# you don't have to set them just to run locally.
# ---------------------------------------------------------------------------
_username = os.environ.get("DASH_USERNAME")
_password = os.environ.get("DASH_PASSWORD")
if _username and _password:
    dash_auth.BasicAuth(app, {_username: _password})

app.layout = build_layout(years)


# ---------------------------------------------------------------------------
# 3.  Callbacks
# ---------------------------------------------------------------------------

@app.callback(
    Output("logo-scatter",  "figure"),
    Output("company-count", "children"),
    Input("year-filter",    "value"),
)
def update_chart(selected_years: list[int]):
    """Re-run placement and rebuild figure whenever year filter changes."""
    if not selected_years:
        empty_fig = chart_module.build_figure(
            df_all.iloc[0:0].copy(),
            axis_ranges=_FULL_AXIS,
        )
        return empty_fig, "0 companies shown"

    df_filtered = df_all[df_all["year"].isin(selected_years)].copy()
    df_placed   = placement_module.run_placement(df_filtered)
    fig         = chart_module.build_figure(df_placed, axis_ranges=_FULL_AXIS)

    count_label = f"{len(df_filtered)} companies shown"
    return fig, count_label


@app.callback(
    Output("export-status", "children"),
    Input("btn-png",        "n_clicks"),
    Input("btn-svg",        "n_clicks"),
    State("logo-scatter",   "figure"),
    prevent_initial_call   = True,
)
def handle_export(n_png: int, n_svg: int, figure_dict: dict):
    """Export the currently displayed figure to PNG or SVG."""
    ctx = callback_context
    if not ctx.triggered or figure_dict is None:
        return ""

    trigger = ctx.triggered[0]["prop_id"].split(".")[0]
    fig     = go.Figure(figure_dict)

    output_dir = Path(__file__).parent / "exports"
    output_dir.mkdir(exist_ok=True)

    if trigger == "btn-png":
        out_path = export_figure(fig, output_dir / "chart_export.png", scale=config.EXPORT_SCALE)
        return f"Saved → {out_path}"
    elif trigger == "btn-svg":
        out_path = export_figure(fig, output_dir / "chart_export.svg")
        return f"Saved → {out_path}"

    return ""


# ---------------------------------------------------------------------------
# 4.  Run
# ---------------------------------------------------------------------------

# Expose the underlying Flask server so gunicorn can find it:
#   gunicorn app:server
server = app.server

if __name__ == "__main__":
    app.run(debug=True, port=8050)
