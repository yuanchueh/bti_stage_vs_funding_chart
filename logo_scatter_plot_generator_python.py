"""Logo scatter plot generator

Goal
----
Given a table with:
  - total_equity_funding_m (float)
  - development_stage (categorical string)
  - logo_path (path or URL to an image file)
(optionally: company name, website URL)

Create an X,Y scatter plot where each point is the company logo, and adjust
logo positions to reduce overlap (the final logo position can deviate from
its exact table location).

This script uses matplotlib only (no external overlap libraries).

Input CSV example
-----------------
company,total_equity_funding_m,development_stage,logo_path,website
GenNext,0.18,Beta,logos/gennext.png,https://...
...

Run
---
python logo_scatter.py --csv data.csv --out out.png

Notes
-----
- Funding is plotted on a pseudo-log axis that supports 0.
- Development stage is mapped to discrete horizontal bands.
- The overlap reducer runs after initial placement; tune iterations/strength.
"""

from __future__ import annotations

import argparse
import io
import math
import os
import random
from pathlib import Path
from PIL import Image
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.offsetbox import OffsetImage, AnnotationBbox


# ------------------------------
# Axis mapping helpers
# ------------------------------

def funding_to_x(funding_m: float, eps: float = 0.02) -> float:
    """Map funding ($M) to an x-coordinate.

    We want something like a log scale, but must support 0.
    Use log10(funding + eps) and plot in that transformed space.

    eps determines how far 0 appears from negative infinity.
    """
    f = max(0.0, float(funding_m))
    return math.log10(f + eps)


def x_ticks_and_labels(eps: float = 0.02) -> Tuple[List[float], List[str]]:
    """Ticks roughly matching: 0, 0.25, 0.5, 1, 2.5, 5, 10, >20"""
    tick_vals = [0, 0.25, 0.5, 1, 2.5, 5, 10, 20]
    ticks = [funding_to_x(v, eps=eps) for v in tick_vals]
    labels = ["0", "0.25", "0.5", "1", "2.5", "5", "10", ">20"]
    return ticks, labels


# ------------------------------
# Logo loading (LOCAL FILES)
# ------------------------------


def _resolve_logo_path(logo_path: str, logo_dir: Optional[str] = None) -> str:
    """Resolve a logo path.

    - If logo_path is absolute, use it.
    - If logo_path is relative and logo_dir is provided, join logo_dir / logo_path.
    - Otherwise, treat logo_path as relative to the current working directory.
    """
    p = Path(str(logo_path))
    if p.is_absolute():
        return str(p)
    if logo_dir:
        return str(Path(logo_dir) / p)
    return str(p)


_logo_cache: Dict[str, np.ndarray] = {}


def load_logo_image(
    logo_path: str,
    *,
    logo_dir: Optional[str] = None,
    max_logo_px: Optional[int] = 120,
    fallback_text: str = "",
) -> np.ndarray:
    """Load a logo image from a local file and cap its pixel size.

    max_logo_px caps the *longest side* (width or height) in pixels.
    - Larger images are downscaled (aspect preserved).
    - Smaller images are left as-is (no upscaling).

    This makes logos appear more uniform even when original PNG dimensions vary.
    """
    resolved = _resolve_logo_path(logo_path, logo_dir=logo_dir)
    if resolved in _logo_cache:
        return _logo_cache[resolved]

    try:
        with Image.open(resolved) as im:
            im = im.convert("RGBA")
            if max_logo_px is not None:
                w, h = im.size
                m = max(w, h)
                if m > max_logo_px:
                    scale = float(max_logo_px) / float(m)
                    new_w = max(1, int(round(w * scale)))
                    new_h = max(1, int(round(h * scale)))
                    im = im.resize((new_w, new_h), Image.LANCZOS)
            arr = np.asarray(im)
        _logo_cache[resolved] = arr
        return arr
    except Exception:
        arr = _placeholder_logo(fallback_text)
        _logo_cache[resolved] = arr
        return arr


# ------------------------------
# Duplicate-point seeding (helps when multiple companies share the same x/y)
# ------------------------------

def seed_duplicate_points(
    fig: plt.Figure,
    ax: plt.Axes,
    placed: List[PlacedLogo],
    *,
    dup_jitter_px: float = 18.0,
    dup_jitter_y_scale: float = 0.55,
    round_decimals: int = 8,
) -> None:
    """Give logos that share the same target (x,y) a small initial offset.

    This prevents perfect stacking (e.g., two companies both at $5M + Prototype)
    from getting stuck in a symmetric configuration.

    Offsets are applied in *pixel space* around a small ellipse, then converted
    back into data coordinates.

    Set dup_jitter_px to 0 to disable.
    """
    if dup_jitter_px <= 0:
        return

    fig.canvas.draw()
    to_px = ax.transData.transform
    to_data = ax.transData.inverted().transform

    # Group by rounded target positions
    groups: Dict[Tuple[float, float], List[PlacedLogo]] = {}
    for p in placed:
        key = (round(float(p.target_xy[0]), round_decimals), round(float(p.target_xy[1]), round_decimals))
        groups.setdefault(key, []).append(p)

    for _, g in groups.items():
        n = len(g)
        if n <= 1:
            continue

        base_px = to_px(g[0].target_xy)
        rx = float(dup_jitter_px)
        ry = float(dup_jitter_px) * float(dup_jitter_y_scale)

        # Place around an ellipse
        for k, p in enumerate(g):
            ang = 2.0 * math.pi * (k / n)
            offset = np.array([rx * math.cos(ang), ry * math.sin(ang)], dtype=float)
            new_xy = to_data(base_px + offset)
            p.xy = np.array(new_xy, dtype=float)
            p.ab.xy = tuple(new_xy)


# ------------------------------
# Overlap reduction
# ------------------------------

@dataclass
class PlacedLogo:
    ab: AnnotationBbox
    target_xy: np.ndarray
    xy: np.ndarray


def _boxes_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> bool:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    return not (ax1 <= bx0 or bx1 <= ax0 or ay1 <= by0 or by1 <= ay0)


def _expand_box(box: Tuple[float, float, float, float], pad: float) -> Tuple[float, float, float, float]:
    x0, y0, x1, y1 = box
    return (x0 - pad, y0 - pad, x1 + pad, y1 + pad)


def reduce_logo_overlaps(
    fig: plt.Figure,
    ax: plt.Axes,
    placed: List[PlacedLogo],
    *,
    iterations: int = 250,
    repel_strength: float = 0.015,
    spring_strength: float = 0.004,
    box_pad_px: float = 2.0,
    jitter_px: float = 0.25,
) -> None:
    """Iteratively nudge logos to reduce overlaps.

    Strategy (simple, robust):
    - Compute each logo bounding box in display (pixel) coordinates.
    - If two boxes overlap, push them apart along the smallest-axis overlap.
    - Add a weak spring back to the target position so logos don't drift away.

    Tunables:
    - iterations: more = better separation, slower.
    - repel_strength: bigger = push apart faster.
    - spring_strength: bigger = stay closer to target.
    - box_pad_px: extra padding when checking overlap.
    - jitter_px: tiny noise to break symmetry.
    """

    # We operate mostly in pixel space for stable overlap checks.
    fig.canvas.draw()  # ensure renderer exists
    renderer = fig.canvas.get_renderer()

    # Helpers for converting between data and pixel coords
    to_px = ax.transData.transform
    to_data = ax.transData.inverted().transform

    # Cache axis bounds in pixel space (to keep logos inside)
    ax_bbox_px = ax.get_window_extent(renderer=renderer)
    xmin_px, ymin_px, xmax_px, ymax_px = ax_bbox_px.x0, ax_bbox_px.y0, ax_bbox_px.x1, ax_bbox_px.y1

    # Initialize current positions
    for p in placed:
        p.xy = np.array(p.ab.xy, dtype=float)

    for it in range(iterations):
        moved_any = False

        # Draw once per loop so extents reflect current positions
        fig.canvas.draw()

        boxes = []
        centers = []
        for p in placed:
            ext = p.ab.get_window_extent(renderer=renderer)
            box = _expand_box((ext.x0, ext.y0, ext.x1, ext.y1), box_pad_px)
            boxes.append(box)
            centers.append(np.array([(box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0], dtype=float))

        # Pairwise repel in pixel coordinates
        disp_px = [np.zeros(2, dtype=float) for _ in placed]
        for i in range(len(placed)):
            for j in range(i + 1, len(placed)):
                if not _boxes_overlap(boxes[i], boxes[j]):
                    continue

                moved_any = True

                # Compute overlap amounts in x and y
                ax0, ay0, ax1, ay1 = boxes[i]
                bx0, by0, bx1, by1 = boxes[j]

                overlap_x = min(ax1, bx1) - max(ax0, bx0)
                overlap_y = min(ay1, by1) - max(ay0, by0)

                # Push along the smaller overlap axis
                if overlap_x < overlap_y:
                    direction = np.array([1.0, 0.0])
                    sign = 1.0 if centers[i][0] <= centers[j][0] else -1.0
                    push = np.array([sign * overlap_x, 0.0])
                else:
                    direction = np.array([0.0, 1.0])
                    sign = 1.0 if centers[i][1] <= centers[j][1] else -1.0
                    push = np.array([0.0, sign * overlap_y])

                # Convert overlap pixels to a small step (scaled)
                step = repel_strength * push
                disp_px[i] -= step / 2.0
                disp_px[j] += step / 2.0

        # Apply spring-to-target (in data space, then to pixel)
        for idx, p in enumerate(placed):
            cur_px = to_px(p.xy)
            tgt_px = to_px(p.target_xy)
            spring = spring_strength * (tgt_px - cur_px)
            noise = np.array([
                (random.random() - 0.5) * 2.0 * jitter_px,
                (random.random() - 0.5) * 2.0 * jitter_px,
            ])
            disp_px[idx] += spring + noise

        # Keep inside the axes bbox (soft clamp)
        for idx, p in enumerate(placed):
            ext = p.ab.get_window_extent(renderer=renderer)
            x0, y0, x1, y1 = ext.x0, ext.y0, ext.x1, ext.y1
            cur = to_px(p.xy)

            # If logo drifts outside, push it back by the exceeded amount
            if x0 < xmin_px:
                disp_px[idx][0] += (xmin_px - x0)
            if x1 > xmax_px:
                disp_px[idx][0] -= (x1 - xmax_px)
            if y0 < ymin_px:
                disp_px[idx][1] += (ymin_px - y0)
            if y1 > ymax_px:
                disp_px[idx][1] -= (y1 - ymax_px)

            new_px = cur + disp_px[idx]
            new_xy = to_data(new_px)
            p.xy = new_xy
            p.ab.xy = tuple(new_xy)

        # If nothing overlaps anymore, stop early
        if not moved_any:
            break


# ------------------------------
# Main plotting
# ------------------------------

def make_logo_scatter(
    df: pd.DataFrame,
    *,
    stage_order: Optional[List[str]] = None,
    eps: float = 0.02,
    logo_zoom: float = 0.12,
    logo_dir: Optional[str] = None,
    max_logo_px: Optional[int] = 120,
    stage_gap: float = 1.0,
    dup_jitter_px: float = 18.0,
    dup_jitter_y_scale: float = 0.55,
    overlap_iterations: int = 280,
    overlap_repel_strength: float = 0.03,
    overlap_spring_strength: float = 0.006,
    overlap_box_pad_px: float = 2.0,
    overlap_jitter_px: float = 0.4,
    figsize: Tuple[float, float] = (12.5, 6.5),
    bg_color: str = "#1a0b3d",
    title: str = "PORTFOLIO COMPANIES 2021–2024",
    subtitle: str = "(AS OF PROGRAM START DATE)",
    ) -> Tuple[plt.Figure, plt.Axes]:
    """Create the figure and return (fig, ax)."""

    required = {"total_equity_funding_m", "development_stage", "logo_path"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    # Determine stage order (top-to-bottom like the example)
    if stage_order is None:
        # If stages are numeric, assume larger number = later stage and put on top.
        if pd.api.types.is_numeric_dtype(df["development_stage"]):
            uniq = sorted([v for v in df["development_stage"].dropna().unique().tolist()])
            stage_order = uniq[::-1]
        else:
            preferred = ["Paying customers", "Beta", "Prototype", "Concept"]
            stages = [s for s in preferred if s in set(df["development_stage"]) ]
            for s in df["development_stage"].unique().tolist():
                if s not in stages:
                    stages.append(s)
            stage_order = stages

    stage_to_y = {stage: (len(stage_order) - 1 - i) * float(stage_gap) for i, stage in enumerate(stage_order)}

    # Build plotting coordinates
    df = df.copy()
    df["x"] = df["total_equity_funding_m"].apply(lambda v: funding_to_x(v, eps=eps))
    df["y"] = df["development_stage"].map(stage_to_y)

    # Handle funding > 20 as "capped" at 20 tick position (still labeled >20)
    cap_x = funding_to_x(20, eps=eps)
    df.loc[df["total_equity_funding_m"] > 20, "x"] = cap_x

    # Create figure
    fig, ax = plt.subplots(figsize=figsize, dpi=400)
    fig.patch.set_facecolor(bg_color)
    ax.set_facecolor(bg_color)

    # Title text
    ax.text(0.5, 1.06, title, transform=ax.transAxes, ha="center", va="bottom",
            color="white", fontsize=16, fontweight="bold")
    ax.text(0.5, 1.02, subtitle, transform=ax.transAxes, ha="center", va="bottom",
            color="white", fontsize=9)

    # Axes styling
    ticks, labels = x_ticks_and_labels(eps=eps)
    ax.set_xticks(ticks)
    ax.set_xticklabels(labels, color="white", fontsize=9)

    ax.set_yticks([stage_to_y[s] for s in stage_order])
    ax.set_yticklabels([str(s) for s in stage_order], color="white", fontsize=10)

    # Add horizontal band separators
    for y in range(len(stage_order)):
        ax.axhline(y=(y * float(stage_gap)) - (float(stage_gap) / 2.0), color="white", alpha=0.25, linewidth=1)

    ax.grid(True, axis="x", color="white", alpha=0.18, linewidth=1)

    ax.tick_params(colors="white")
    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.set_xlim(min(ticks) - 0.2, cap_x + 0.35)
    ax.set_ylim(-0.8, (len(stage_order) - 1) * float(stage_gap) + 0.8)

    ax.set_xlabel("TOTAL EQUITY FUNDING ($M)", color="#2dd4bf", fontsize=10, fontweight="bold", labelpad=10)
    ax.set_ylabel("DEVELOPMENTAL STAGE", color="white", fontsize=10, fontweight="bold", labelpad=10)

    # Place logos
    placed: List[PlacedLogo] = []
    for _, row in df.iterrows():
        if pd.isna(row["x"]) or pd.isna(row["y"]) or pd.isna(row["logo_path"]):
            continue

        # Allow per-row logo scaling via optional column `logo_zoom` (multiplier).
        zoom_mult = 1.0
        if "logo_zoom" in df.columns and not pd.isna(row.get("logo_zoom")):
            try:
                zoom_mult = float(row.get("logo_zoom"))
            except Exception:
                zoom_mult = 1.0

        img = load_logo_image(
            str(row["logo_path"]),
            logo_dir=logo_dir,
            max_logo_px=max_logo_px,
            fallback_text=str(row.get("company", "")),
        )
        # OffsetImage zoom is the main knob for logo size.
        # Typical useful range: 0.06–0.16 depending on your PNG pixel sizes.
        oi = OffsetImage(img, zoom=logo_zoom * zoom_mult)
        ab = AnnotationBbox(
            oi,
            (float(row["x"]), float(row["y"])),
            frameon=False,
            box_alignment=(0.5, 0.5),
            pad=0.0,
            zorder=3,
        )
        ax.add_artist(ab)
        placed.append(PlacedLogo(ab=ab, target_xy=np.array([float(row["x"]), float(row["y"])], dtype=float), xy=np.array([float(row["x"]), float(row["y"])], dtype=float)))

    # Seed duplicates (companies with identical x/y) so they don't start perfectly stacked
    seed_duplicate_points(
        fig,
        ax,
        placed,
        dup_jitter_px=float(dup_jitter_px),
        dup_jitter_y_scale=float(dup_jitter_y_scale),
    )

    # Reduce overlaps (you can tune these)
    reduce_logo_overlaps(
        fig,
        ax,
        placed,
        iterations=int(overlap_iterations),
        repel_strength=float(overlap_repel_strength),
        spring_strength=float(overlap_spring_strength),
        box_pad_px=float(overlap_box_pad_px),
        jitter_px=float(overlap_jitter_px),
    )

    return fig, ax


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, help="CSV with columns: total_equity_funding_m, development_stage, logo_path")
    ap.add_argument("--out", required=True, help="Output image path (png recommended)")
    ap.add_argument("--logo-zoom", type=float, default=0.12, help="Logo zoom (bigger = larger logos)")
    ap.add_argument(
        "--logo-dir",
        default="",
        help="Optional base directory for relative logo_path values in the CSV (e.g. ./logos)",
    )
    ap.add_argument(
        "--max-logo-px",
        type=int,
        default=120,
        help="Cap the longest side of each logo to this many pixels (0 disables)",
    )
    ap.add_argument(
        "--stage-gap",
        type=float,
        default=1.0,
        help="Increase vertical spacing between stage rows (e.g. 1.3 for more room)",
    )
    ap.add_argument(
        "--dup-jitter-px",
        type=float,
        default=18.0,
        help="Initial pixel offset radius for companies with identical x/y (0 disables)",
    )
    ap.add_argument(
        "--dup-jitter-y-scale",
        type=float,
        default=0.55,
        help="Vertical scale for the duplicate jitter ellipse (smaller = stay closer to the stage row)",
    )
    ap.add_argument(
        "--overlap-iterations",
        type=int,
        default=280,
        help="More iterations = more separation (slower)",
    )
    ap.add_argument(
        "--repel-strength",
        type=float,
        default=0.03,
        help="Stronger repulsion pushes overlapping logos apart faster",
    )
    ap.add_argument(
        "--spring-strength",
        type=float,
        default=0.006,
        help="Stronger spring keeps logos closer to their original point",
    )
    ap.add_argument(
        "--box-pad-px",
        type=float,
        default=2.0,
        help="Extra padding (pixels) added to each logo's bounding box when checking overlap",
    )
    ap.add_argument(
        "--jitter-px",
        type=float,
        default=0.4,
        help="Tiny random motion to help the solver escape perfect symmetry",
    )
    ap.add_argument("--eps", type=float, default=0.02, help="Funding epsilon for pseudo-log mapping")
    ap.add_argument("--stage-order", default="", help="Comma-separated y-axis order, e.g. 'Paying customers,Beta,Prototype,Concept'")
    args = ap.parse_args()

    df = pd.read_csv(args.csv)

    stage_order = None
    if args.stage_order.strip():
        stage_order = [s.strip() for s in args.stage_order.split(",") if s.strip()]

    fig, _ = make_logo_scatter(
        df,
        stage_order=stage_order,
        eps=args.eps,
        logo_zoom=args.logo_zoom,
        logo_dir=(args.logo_dir.strip() or None),
        max_logo_px=(None if args.max_logo_px <= 0 else args.max_logo_px),
        stage_gap=args.stage_gap,
        overlap_iterations=args.overlap_iterations,
        overlap_repel_strength=args.repel_strength,
        overlap_spring_strength=args.spring_strength,
        overlap_box_pad_px=args.box_pad_px,
        dup_jitter_px=args.dup_jitter_px,
        dup_jitter_y_scale=args.dup_jitter_y_scale,
        overlap_jitter_px=args.jitter_px,
    )

    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    fig.savefig(args.out, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    main()
