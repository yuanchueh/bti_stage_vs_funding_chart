"""
placement.py – Collision-aware logo placement engine.

All collision detection and avoidance runs in pre-computed pixel space,
completely decoupled from any renderer. The algorithm:

  1. Map each logo's (equity_raised, stage) to a pixel center in a virtual
     canvas whose dimensions match config.CHART_*_PX.
  2. Smart initialization: within each band, sort logos by target_x and
     stagger their initial y into two alternating rows, giving the solver
     a near-solved starting point for dense bands.
  3. Vectorised iterative relaxation (numpy broadcasting):
       - Compute all pairwise AABB overlaps in one matrix operation.
       - Prefer Y-axis push (spread within band) over X-axis push
         (deviate from funding position).
       - Apply weak X spring toward target x.
       - Hard-clamp Y to band boundaries. Soft-clamp X within jitter limit.
  4. Convert final pixel positions back to Plotly data coordinates.
  5. Compute each logo's sizex / sizey in data coordinates for
     Plotly layout.images.

Typical runtime: < 0.3 s for 94 logos on a modern CPU.
"""

from __future__ import annotations

import math
from typing import Tuple

import numpy as np
import pandas as pd

import config


# ---------------------------------------------------------------------------
# Axis coordinate helpers
# ---------------------------------------------------------------------------

def _to_x_data(equity_m: float) -> float:
    """Pseudo-log transform: x_data = log10(max(0, equity_m) + eps)."""
    return math.log10(max(0.0, float(equity_m)) + config.PSEUDO_LOG_EPS)


def compute_axis_ranges(df: pd.DataFrame) -> Tuple[float, float, float, float]:
    """
    Return (x_data_min, x_data_max, y_data_min, y_data_max) for the Plotly
    axis range.  X is always the full pseudo-log scale (0 → X_CAP_M) with a
    small margin so tick labels don't clip.  Y spans all 5 stage bands.
    """
    x_lo   = _to_x_data(0.0)
    x_hi   = _to_x_data(config.X_CAP_M)
    x_span = x_hi - x_lo

    # Asymmetric padding: more space on the right so logos at the $20M cap
    # have room to spread without crowding the axis edge.
    x_pad_l = x_span * config.X_AXIS_LEFT_PAD_FRAC
    x_pad_r = x_span * config.X_AXIS_RIGHT_PAD_FRAC

    # Stages are integers 1-5; each band spans [n-0.5, n+0.5]
    y_lo = min(config.STAGE_ORDER) - 0.5
    y_hi = max(config.STAGE_ORDER) + 0.5

    return (x_lo - x_pad_l, x_hi + x_pad_r, y_lo, y_hi)


# ---------------------------------------------------------------------------
# Main placement entry point
# ---------------------------------------------------------------------------

def run_placement(
    df: pd.DataFrame,
    chart_w: int | None = None,
    chart_h: int | None = None,
    seed:    int | None = None,
) -> pd.DataFrame:
    """
    Run the collision-aware placement solver on a filtered subset of companies.

    Input  df must have columns: equity_raised, stage, logo_w_px, logo_h_px.
    Output df gains four new columns:
        x_placed  – logo center x in Plotly data coords
        y_placed  – logo center y in Plotly data coords
        sizex     – logo width  in Plotly data coords  (for layout.images)
        sizey     – logo height in Plotly data coords  (for layout.images)
    """
    if chart_w is None: chart_w = config.CHART_WIDTH_PX
    if chart_h is None: chart_h = config.CHART_HEIGHT_PX
    if seed    is None: seed    = config.PLACEMENT_SEED

    rng = np.random.default_rng(seed)

    df = df.copy().reset_index(drop=True)
    n  = len(df)

    if n == 0:
        for col in ("x_placed", "y_placed", "sizex", "sizey"):
            df[col] = pd.Series([], dtype=float)
        return df

    # ------------------------------------------------------------------
    # 1. Coordinate system setup
    # ------------------------------------------------------------------
    ml = config.MARGIN_LEFT_PX
    mr = config.MARGIN_RIGHT_PX
    mt = config.MARGIN_TOP_PX
    mb = config.MARGIN_BOTTOM_PX

    plot_w = chart_w - ml - mr   # usable pixel width
    plot_h = chart_h - mt - mb   # usable pixel height

    x_data_min, x_data_max, y_data_min, y_data_max = compute_axis_ranges(df)
    x_span = x_data_max - x_data_min
    y_span = y_data_max - y_data_min

    px_per_x = plot_w / x_span   # pixels per x data unit
    px_per_y = plot_h / y_span   # pixels per y data unit

    def x_to_px(xd: np.ndarray) -> np.ndarray:
        return (xd - x_data_min) * px_per_x

    def y_to_px(yd: np.ndarray) -> np.ndarray:
        return (yd - y_data_min) * px_per_y

    def px_to_x(xp: np.ndarray) -> np.ndarray:
        return x_data_min + xp / px_per_x

    def px_to_y(yp: np.ndarray) -> np.ndarray:
        return y_data_min + yp / px_per_y

    # ------------------------------------------------------------------
    # 2. Per-logo sizes and band constraints (pixel space)
    # ------------------------------------------------------------------
    pad = float(config.LOGO_PADDING_PX)

    half_w = df["logo_w_px"].to_numpy(dtype=float) / 2.0 + pad
    half_h = df["logo_h_px"].to_numpy(dtype=float) / 2.0 + pad

    # Band geometry in pixels
    # Each stage band spans 1 data unit; usable fraction of that.
    band_h_px     = 1.0 * px_per_y                               # full band height in px
    usable_half   = band_h_px * config.BAND_USAGE_FRAC / 2.0    # half of usable range

    stages       = df["stage"].to_numpy(dtype=float)
    band_cy_px   = y_to_px(stages)                               # band centre px
    band_min_y   = band_cy_px - usable_half
    band_max_y   = band_cy_px + usable_half

    # Target x positions in pixel space
    x_data_vals  = np.array([_to_x_data(v) for v in df["equity_raised"]], dtype=float)
    target_cx    = x_to_px(x_data_vals)

    # ------------------------------------------------------------------
    # 3. Multi-row grid initialization
    #
    # For dense stage bands (e.g. 39 logos), placing all logos at their
    # exact target positions produces massive initial overlap that the
    # force solver can't fully resolve.  Instead we:
    #   a) Determine how many rows fit in the usable band height.
    #   b) Sort logos within the band by target_cx.
    #   c) Assign them to rows round-robin (0,1,2,0,1,2,...).
    #   d) Within each row, place logos L→R with minimum-required spacing,
    #      centred around the x-centroid of the row's targets.
    #   e) The spring force then pulls logos back toward their targets
    #      during the relaxation phase.
    # ------------------------------------------------------------------
    cx = target_cx.copy()
    cy = band_cy_px.copy()

    for stage_val in config.STAGE_ORDER:
        mask = stages == stage_val
        idx  = np.where(mask)[0]
        n_band = len(idx)
        if n_band == 0:
            continue

        # How many rows can fit in the usable band?
        avg_logo_h_px = half_h[idx].mean() * 2.0       # avg logo box height
        max_rows      = max(1, int(2.0 * usable_half / avg_logo_h_px))

        # Row centres in pixel y (evenly distributed within ±usable_half)
        if max_rows == 1:
            row_centres = [0.0]
        else:
            step = (2.0 * usable_half) / max_rows
            row_centres = [
                -usable_half + step * 0.5 + k * step
                for k in range(max_rows)
            ]

        # Sort band logos by target x
        order = idx[np.argsort(target_cx[idx])]

        # Assign to rows (round-robin to preserve x-order within each row)
        rows: list[list[int]] = [[] for _ in range(max_rows)]
        for rank, i in enumerate(order):
            rows[rank % max_rows].append(i)

        # For each row: space logos out so adjacent pair separation ≥ logo box width
        row_y = band_cy_px[idx[0]]   # all logos in band share same band_cy
        for r_idx, row_logos in enumerate(rows):
            if not row_logos:
                continue
            r_logos = np.array(row_logos)
            # Place logos left-to-right; push right to avoid overlap
            min_sep = (half_w[r_logos] + np.roll(half_w[r_logos], 1))
            min_sep[0] = 0.0    # no left-neighbour for first logo

            # Compute spread positions preserving relative order
            positions = target_cx[r_logos].copy()
            for k in range(1, len(r_logos)):
                left_edge  = positions[k - 1] + half_w[r_logos[k - 1]] + half_w[r_logos[k]]
                if positions[k] < left_edge + 1.0:
                    positions[k] = left_edge + 1.0

            # Centre the row around the original centre of targets
            original_centre  = target_cx[r_logos].mean()
            placed_centre    = positions.mean()
            positions       += (original_centre - placed_centre)

            # Clamp to plot area
            positions = np.clip(
                positions,
                half_w[r_logos],
                plot_w - half_w[r_logos],
            )

            cx[r_logos] = positions
            cy[r_logos] = (
                row_y
                + row_centres[r_idx]
                + rng.uniform(-0.5, 0.5, len(r_logos))   # tiny y noise
            )

    # ------------------------------------------------------------------
    # 4. Vectorised iterative relaxation
    # ------------------------------------------------------------------
    x_jitter    = float(config.X_JITTER_MAX_PX)
    repel       = float(config.REPEL_STRENGTH)
    spring_x    = float(config.SPRING_STRENGTH_X)
    max_step    = float(config.MAX_STEP_PX)
    iterations  = int(config.PLACEMENT_ITERATIONS)

    for it in range(iterations):
        # --- pairwise overlap matrix  (n × n) ---
        dx       = cx[:, None] - cx[None, :]   # signed x separation
        dy       = cy[:, None] - cy[None, :]   # signed y separation
        min_sx   = half_w[:, None] + half_w[None, :]
        min_sy   = half_h[:, None] + half_h[None, :]

        overlap_x = min_sx - np.abs(dx)
        overlap_y = min_sy - np.abs(dy)

        # Both axes must overlap (and exclude self-pairs)
        colliding = (overlap_x > 0) & (overlap_y > 0)
        np.fill_diagonal(colliding, False)

        if not colliding.any():
            print(f"[placement] Converged at iteration {it}.")
            break

        # Push direction signs (avoid zero by nudging)
        sign_x = np.where(dx != 0, np.sign(dx), rng.choice([-1.0, 1.0], size=(n, n)))
        sign_y = np.where(dy != 0, np.sign(dy), rng.choice([-1.0, 1.0], size=(n, n)))

        # Prefer Y push when vertical overlap < horizontal overlap
        prefer_y = (overlap_y <= overlap_x) & colliding
        prefer_x = (overlap_y  > overlap_x) & colliding

        push_y = np.where(prefer_y, overlap_y * 0.5 * repel, 0.0) * sign_y
        push_x = np.where(prefer_x, overlap_x * 0.5 * repel, 0.0) * sign_x

        # Aggregate forces: each logo i gets sum of pushes from all j
        force_y = push_y.sum(axis=1)
        force_x = push_x.sum(axis=1)

        # X spring toward target
        force_x += spring_x * (target_cx - cx)

        # Tiny noise to break symmetry
        force_x += rng.uniform(-0.12, 0.12, n)
        force_y += rng.uniform(-0.12, 0.12, n)

        # Clamp per-logo step to MAX_STEP_PX to prevent oscillation
        # (without this, a logo with 5 overlapping neighbours can fly off)
        magnitudes = np.sqrt(force_x**2 + force_y**2)
        scale_down = np.where(magnitudes > max_step, max_step / (magnitudes + 1e-9), 1.0)
        force_x *= scale_down
        force_y *= scale_down

        cx += force_x
        cy += force_y

        # --- Constraints ---

        # Hard clamp Y to usable band (account for logo half-height)
        cy_lo = np.maximum(band_min_y, band_cy_px - usable_half + half_h)
        cy_hi = np.minimum(band_max_y, band_cy_px + usable_half - half_h)
        # If logo is taller than usable band, just centre it
        too_tall = (half_h * 2.0) >= (band_max_y - band_min_y)
        cy_lo[too_tall] = band_cy_px[too_tall]
        cy_hi[too_tall] = band_cy_px[too_tall]
        cy = np.clip(cy, cy_lo, cy_hi)

        # X: only keep within plot bounds during iteration.
        # The x_jitter limit is applied AFTER the solver so overlapping
        # logos can spread past the jitter boundary to find a valid position
        # before being gently snapped back at the end.
        cx = np.clip(cx, half_w, plot_w - half_w)

    # Post-solve x-jitter clamp: now that overlaps are resolved, snap logos
    # back toward their targets if they drifted further than x_jitter.
    # This is a gentle nudge (doesn't guarantee overlap-free after snap).
    cx = np.clip(cx, target_cx - x_jitter, target_cx + x_jitter)
    cx = np.clip(cx, half_w, plot_w - half_w)

    # Final check – report any remaining overlaps
    dx        = cx[:, None] - cx[None, :]
    dy        = cy[:, None] - cy[None, :]
    min_sx    = half_w[:, None] + half_w[None, :]
    min_sy    = half_h[:, None] + half_h[None, :]
    remaining = ((min_sx - np.abs(dx) > 0) & (min_sy - np.abs(dy) > 0))
    np.fill_diagonal(remaining, False)
    n_overlap = remaining.sum() // 2
    if n_overlap > 0:
        print(f"[placement] WARNING: {n_overlap} overlapping pair(s) remain after {iterations} iterations.")

    # ------------------------------------------------------------------
    # 5. Convert back to Plotly data coordinates
    # ------------------------------------------------------------------
    df["x_placed"] = px_to_x(cx)
    df["y_placed"] = px_to_y(cy)

    # Logo size in data coordinates (Plotly layout.images sizex / sizey)
    df["sizex"] = df["logo_w_px"].astype(float) / px_per_x
    df["sizey"] = df["logo_h_px"].astype(float) / px_per_y

    return df
