"""
chart.py – Build a Plotly go.Figure from placed logo positions.

Rendering strategy:
  - Stage bands:    Plotly shapes (filled rectangles, paper-ref x, data-ref y)
  - Stage dividers: Plotly shapes (horizontal lines)
  - Logos:          layout.images (base64 PNG, positioned in data coordinates)
  - Hover tooltips: invisible go.Scatter trace (opacity-0 square markers)
                    placed at the same centres as each logo.

Note: autosize=False and dragmode=False keep the canvas at the configured
pixel size and prevent zoom, which would distort logo sizes.
"""

from __future__ import annotations

import math
from typing import Tuple

import plotly.graph_objects as go
import pandas as pd

import config
from placement import compute_axis_ranges, _to_x_data


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_figure(
    df_placed: pd.DataFrame,
    axis_ranges: Tuple[float, float, float, float] | None = None,
) -> go.Figure:
    """
    Build and return the interactive Plotly figure.

    Parameters
    ----------
    df_placed   : output of placement.run_placement() – must have
                  x_placed, y_placed, sizex, sizey columns.
    axis_ranges : (x_min, x_max, y_min, y_max) in data coords.
                  Computed automatically if None.
    """
    fig = go.Figure()

    if axis_ranges is None:
        # Use full axis even for empty or small subsets for consistent UX
        x_data_min, x_data_max, y_data_min, y_data_max = compute_axis_ranges(df_placed)
    else:
        x_data_min, x_data_max, y_data_min, y_data_max = axis_ranges

    # ------------------------------------------------------------------
    # Stage band fills (per-stage tint, cool→warm progression)
    # ------------------------------------------------------------------
    for i, stage in enumerate(config.STAGE_ORDER):
        fig.add_shape(
            type="rect",
            xref="paper", yref="y",
            x0=0, x1=1,
            y0=stage - 0.5, y1=stage + 0.5,
            fillcolor=config.BAND_COLORS[i % len(config.BAND_COLORS)],
            line_width=0,
            layer="below",
        )

    # Stage band separator lines
    for stage in config.STAGE_ORDER[:-1]:
        fig.add_shape(
            type="line",
            xref="paper", yref="y",
            x0=0, x1=1,
            y0=stage + 0.5, y1=stage + 0.5,
            line=dict(color=config.SEPARATOR_LINE_COLOR, width=1),
            layer="below",
        )

    # ------------------------------------------------------------------
    # Logo images (layout.images)
    # ------------------------------------------------------------------
    images = []
    hover_x, hover_y = [], []
    hover_custom = []

    has_placed = (
        len(df_placed) > 0
        and "x_placed" in df_placed.columns
        and not df_placed["x_placed"].isna().all()
    )

    if has_placed:
        for _, row in df_placed.iterrows():
            # Plotly layout.images: x/y is the TOP-LEFT corner of the image
            # (default xanchor='left', yanchor='top').
            img_x = float(row["x_placed"]) - float(row["sizex"]) / 2.0
            img_y = float(row["y_placed"]) + float(row["sizey"]) / 2.0

            images.append(dict(
                source  = row["logo_b64"],
                xref    = "x",
                yref    = "y",
                x       = img_x,
                y       = img_y,
                sizex   = float(row["sizex"]),
                sizey   = float(row["sizey"]),
                sizing  = "stretch",
                layer   = "above",
                opacity = 1.0,
            ))

            hover_x.append(float(row["x_placed"]))
            hover_y.append(float(row["y_placed"]))

            stage_label = config.STAGE_LABELS.get(int(row["stage"]), str(row["stage"]))
            equity = float(row["equity_raised"])
            equity_str = f"${equity:,.2f}M" if equity > 0 else "$0 (not disclosed)"
            hover_custom.append((
                str(row["company"]),
                int(row["year"]),
                equity_str,
                stage_label,
            ))

    # ------------------------------------------------------------------
    # Invisible scatter trace for hover tooltips
    # ------------------------------------------------------------------
    # Per-logo marker size covers the actual logo area (wide logos need wide
    # hover zones; use the rendered width since most logos are landscape).
    if has_placed:
        hover_sizes = [
            max(int(row["logo_w_px"]), int(row["logo_h_px"])) + config.LOGO_PADDING_PX * 2
            for _, row in df_placed.iterrows()
        ]
    else:
        hover_sizes = [config.LOGO_MAX_DIM_PX]

    fig.add_trace(go.Scatter(
        x    = hover_x if hover_x else [None],
        y    = hover_y if hover_y else [None],
        mode = "markers",
        marker = dict(
            size    = hover_sizes,
            opacity = 0,
            symbol  = "square",
        ),
        customdata    = hover_custom if hover_custom else [[None]*4],
        hovertemplate = (
            "<b>%{customdata[0]}</b><br>"
            "Cohort Year: %{customdata[1]}<br>"
            "Equity Raised: %{customdata[2]}<br>"
            "Stage: %{customdata[3]}"
            "<extra></extra>"
        ),
        showlegend = False,
        name       = "",
    ))

    # ------------------------------------------------------------------
    # X-axis tick positions and labels
    # ------------------------------------------------------------------
    tick_vals  = [_to_x_data(v) for v in config.X_TICK_VALUES_M]
    tick_text  = config.X_TICK_LABELS

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    fig.update_layout(
        width     = config.CHART_WIDTH_PX,
        height    = config.CHART_HEIGHT_PX,
        autosize  = False,
        paper_bgcolor = config.BG_COLOR,
        plot_bgcolor  = config.PLOT_BG_COLOR,
        images    = images,
        margin    = dict(
            l = config.MARGIN_LEFT_PX,
            r = config.MARGIN_RIGHT_PX,
            t = config.MARGIN_TOP_PX,
            b = config.MARGIN_BOTTOM_PX,
        ),
        xaxis = dict(
            range     = [x_data_min, x_data_max],
            tickvals  = tick_vals,
            ticktext  = tick_text,
            tickfont  = dict(color=config.TEXT_COLOR, size=10),
            title     = dict(
                text = "TOTAL EQUITY RAISED",
                font = dict(color=config.AXIS_LABEL_COLOR, size=12,
                            family="'Inter', 'Helvetica Neue', sans-serif"),
            ),
            gridcolor  = config.GRIDLINE_COLOR,
            gridwidth  = 1,
            showgrid   = True,
            zeroline   = False,
            showline   = True,
            linecolor  = "rgba(0,0,0,0.15)",
            linewidth  = 1,
            fixedrange = True,
        ),
        yaxis = dict(
            range     = [y_data_min, y_data_max],
            tickvals  = list(config.STAGE_ORDER),
            ticktext  = [config.STAGE_LABELS[s] for s in config.STAGE_ORDER],
            tickfont  = dict(color=config.TEXT_COLOR, size=11,
                             family="'Inter', 'Helvetica Neue', sans-serif"),
            title     = dict(
                text = "DEVELOPMENTAL STAGE",
                font = dict(color=config.AXIS_LABEL_COLOR, size=12,
                            family="'Inter', 'Helvetica Neue', sans-serif"),
            ),
            showgrid   = False,
            zeroline   = False,
            showline   = True,
            linecolor  = "rgba(0,0,0,0.15)",
            linewidth  = 1,
            fixedrange = True,
        ),
        title = dict(
            text = (
                f"<b style='color:{config.TEXT_COLOR}'>{config.CHART_TITLE}</b>"
                f"<br><span style='font-size:11px;color:{config.CHART_SUBTITLE_COLOR}'>"
                f"{config.CHART_SUBTITLE}</span>"
            ),
            font    = dict(color=config.TEXT_COLOR, size=16,
                           family="'Inter', 'Helvetica Neue', sans-serif"),
            x       = 0.5,
            xanchor = "center",
            y       = 0.98,
            yanchor = "top",
        ),
        hovermode  = "closest",
        dragmode   = False,
        hoverlabel = dict(
            bgcolor      = config.TEXT_COLOR,
            bordercolor  = config.TEXT_COLOR,
            font_size    = 13,
            font_color   = "white",
            font_family  = "'Inter', 'Helvetica Neue', sans-serif",
        ),
    )

    return fig
