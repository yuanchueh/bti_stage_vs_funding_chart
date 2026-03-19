"""
export.py – Static image export via Kaleido.

Usage from code:
    from export import export_figure
    export_figure(fig, "out/chart.png", scale=3.0)
    export_figure(fig, "out/chart.svg")

Usage from CLI:
    python export.py --format png --scale 3 --out exports/chart.png
    python export.py --format svg --out exports/chart.svg

SVG limitation: logos are embedded as base64 raster blobs, not true
vector paths.  Fonts and shapes (bands, axes, text) ARE vector.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import plotly.graph_objects as go

import config


def export_figure(
    fig:        go.Figure,
    output_path: str | Path,
    scale:       float = 1.0,
    width:       int   | None = None,
    height:      int   | None = None,
) -> str:
    """
    Write fig to output_path as PNG or SVG.

    Parameters
    ----------
    fig         : Plotly Figure to export.
    output_path : Target file path.  Extension determines format (.png / .svg).
    scale       : Pixel multiplier for PNG (e.g. 3.0 → ~300 DPI equivalent).
                  Ignored for SVG.
    width/height: Override chart dimensions. Defaults to config values.

    Returns
    -------
    Absolute path of the saved file (str).
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    w = width  or config.CHART_WIDTH_PX
    h = height or config.CHART_HEIGHT_PX
    fmt = output_path.suffix.lower().lstrip(".")

    kwargs: dict = dict(width=w, height=h)
    if fmt == "png":
        kwargs["scale"] = scale

    try:
        fig.write_image(str(output_path), **kwargs)
    except Exception as exc:
        # Common cause: kaleido not installed or version mismatch
        print(f"[export] ERROR: {exc}", file=sys.stderr)
        print(
            "[export] Install kaleido:  pip install kaleido  (or kaleido==0.2.1)",
            file=sys.stderr,
        )
        raise

    abs_path = str(output_path.resolve())
    print(f"[export] Saved {fmt.upper()} → {abs_path}")
    return abs_path


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
def _cli():
    """Run as:  python export.py --format png --scale 3 --out exports/chart.png"""
    ap = argparse.ArgumentParser(description="Export the full dataset chart to PNG or SVG.")
    ap.add_argument("--format", choices=["png", "svg"], default="png")
    ap.add_argument("--scale",  type=float, default=config.EXPORT_SCALE,
                    help="Pixel scale for PNG (default: %(default)s)")
    ap.add_argument("--out",    default=None,
                    help="Output file path (auto-named if omitted)")
    ap.add_argument("--width",  type=int, default=None)
    ap.add_argument("--height", type=int, default=None)
    ap.add_argument("--seed",   type=int, default=config.PLACEMENT_SEED)
    args = ap.parse_args()

    # Lazy imports so CLI works without Dash installed
    from pathlib import Path as _Path
    import data as data_module
    import placement as placement_module
    import chart as chart_module

    out_dir = _Path(__file__).parent / "exports"
    out_dir.mkdir(exist_ok=True)
    out_path = args.out or str(out_dir / f"chart_export.{args.format}")

    csv_path = _Path(__file__).parent / "logos" / "logos.csv"
    print("[export-cli] Loading data…")
    df_all    = data_module.load_data(csv_path)
    df_placed = placement_module.run_placement(df_all, seed=args.seed)
    ax        = placement_module.compute_axis_ranges(df_all)
    fig       = chart_module.build_figure(df_placed, axis_ranges=ax)

    export_figure(
        fig,
        out_path,
        scale  = args.scale,
        width  = args.width,
        height = args.height,
    )


if __name__ == "__main__":
    _cli()
