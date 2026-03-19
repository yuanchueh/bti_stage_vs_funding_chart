"""
layout.py – Dash UI structure.

Builds the complete page layout: year-filter checklist, the chart,
and export buttons.  No callbacks live here; all wiring is in app.py.
"""

from __future__ import annotations

from dash import dcc, html
import config

# Shared button style (light theme)
_BTN = dict(
    padding         = "7px 18px",
    backgroundColor = config.AXIS_LABEL_COLOR,
    color           = "#ffffff",
    border          = "none",
    borderRadius    = "4px",
    cursor          = "pointer",
    fontWeight      = "600",
    fontSize        = "13px",
    marginRight     = "10px",
    fontFamily      = "'Inter', 'Helvetica Neue', sans-serif",
)


def build_layout(years: list[int]) -> html.Div:
    """
    Parameters
    ----------
    years : sorted list of unique year values present in the full dataset.
    """
    year_options = [{"label": str(y), "value": y} for y in sorted(years)]

    return html.Div(
        style={
            "backgroundColor" : config.BG_COLOR,
            "fontFamily"      : "'Inter', 'Helvetica Neue', sans-serif",
            "minHeight"       : "100vh",
        },
        children=[

            # ── Title bar (dark navy – anchors the page) ───────────────
            html.Div(
                style={
                    "padding"         : "16px 28px 12px",
                    "backgroundColor" : config.TEXT_COLOR,
                    "borderBottom"    : f"3px solid {config.AXIS_LABEL_COLOR}",
                },
                children=[
                    html.H2(
                        config.CHART_TITLE,
                        style={
                            "color"      : "white",
                            "margin"     : "0 0 3px",
                            "fontSize"   : "17px",
                            "fontWeight" : "700",
                            "letterSpacing": "0.04em",
                        },
                    ),
                    html.P(
                        config.CHART_SUBTITLE,
                        style={
                            "color"    : "rgba(255,255,255,0.55)",
                            "margin"   : "0",
                            "fontSize" : "12px",
                            "letterSpacing": "0.06em",
                        },
                    ),
                ],
            ),

            # ── Controls bar ───────────────────────────────────────────
            html.Div(
                style={
                    "display"         : "flex",
                    "alignItems"      : "center",
                    "flexWrap"        : "wrap",
                    "gap"             : "10px",
                    "padding"         : "10px 28px",
                    "backgroundColor" : "#eef2f7",
                    "borderBottom"    : "1px solid rgba(0,0,0,0.10)",
                },
                children=[
                    html.Span(
                        "Cohort year:",
                        style={
                            "color"       : config.TEXT_COLOR,
                            "fontSize"    : "13px",
                            "fontWeight"  : "600",
                            "marginRight" : "6px",
                            "opacity"     : "0.75",
                        },
                    ),
                    dcc.Checklist(
                        id      = "year-filter",
                        options = year_options,
                        value   = sorted(years),
                        inline  = True,
                        style   = {"color": config.TEXT_COLOR, "fontSize": "13px"},
                        inputStyle = {
                            "marginRight" : "4px",
                            "accentColor" : config.AXIS_LABEL_COLOR,
                        },
                        labelStyle = {"marginRight": "16px", "cursor": "pointer"},
                    ),
                    html.Div(
                        id    = "company-count",
                        style = {
                            "color"      : config.TEXT_COLOR,
                            "fontSize"   : "12px",
                            "marginLeft" : "auto",
                            "opacity"    : "0.5",
                        },
                    ),
                ],
            ),

            # ── Chart ──────────────────────────────────────────────────
            dcc.Loading(
                id    = "loading-chart",
                type  = "circle",
                color = config.AXIS_LABEL_COLOR,
                children = dcc.Graph(
                    id     = "logo-scatter",
                    config = {
                        "displayModeBar" : False,
                        "scrollZoom"     : False,
                        "doubleClick"    : False,
                        "staticPlot"     : False,
                    },
                    style = {"display": "block"},
                ),
            ),

            # ── Export bar ─────────────────────────────────────────────
            html.Div(
                style={
                    "display"         : "flex",
                    "alignItems"      : "center",
                    "padding"         : "10px 28px",
                    "backgroundColor" : "#eef2f7",
                    "borderTop"       : "1px solid rgba(0,0,0,0.10)",
                },
                children=[
                    html.Button("Export PNG", id="btn-png", n_clicks=0, style=_BTN),
                    html.Button("Export SVG", id="btn-svg", n_clicks=0,
                                style={**_BTN, "marginRight": "0"}),
                    html.Span(
                        id    = "export-status",
                        style = {
                            "color"      : config.AXIS_LABEL_COLOR,
                            "fontSize"   : "12px",
                            "marginLeft" : "16px",
                            "fontWeight" : "500",
                        },
                    ),
                ],
            ),

            # Hidden stores
            dcc.Store(id="figure-store"),
        ],
    )
