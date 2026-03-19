"""
data.py – CSV loading, validation, logo path resolution, and base64 encoding.

All logo images are pre-loaded and encoded once at startup so the solver
and chart builder never need to touch the filesystem again.
"""

from __future__ import annotations

import base64
import io
import warnings
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

import config

# ---------------------------------------------------------------------------
# Internal column mapping: CSV column name → internal name used everywhere
# ---------------------------------------------------------------------------
_CSV_RENAME = {
    "company":                       "company",
    "Development Stage":             "stage",
    "Total Funding (Millions USD)":  "equity_raised",
    "year":                          "year",
    "png_path":                      "logo_filename",
}

# Directory where logo PNGs actually live (resolved relative to this file)
_LOGOS_DIR = Path(__file__).parent / "logos"


# ---------------------------------------------------------------------------
# Logo loading helpers
# ---------------------------------------------------------------------------

_logo_cache: dict[str, tuple[str, int, int]] = {}   # path:w:h:scale → (b64_data_uri, display_w_px, display_h_px)


def _remap_logo_path(raw_path: str) -> Path:
    """
    The CSV stores Windows-style paths like 'logos_png\\advemto-ltd.png'.
    Extract the filename and look it up in the local logos/ directory.
    """
    filename = Path(raw_path.replace("\\", "/")).name
    return _LOGOS_DIR / filename


def _encode_logo(
    path: Path,
    max_w_px: int,
    max_h_px: int,
    render_scale: int = 1,
) -> tuple[str, int, int]:
    """
    Load a PNG and return (data-URI, display_w_px, display_h_px).

    display_w/h  – the size Plotly/placement use for layout and collision.
                   Always fits within max_w_px × max_h_px.

    The PNG is encoded at up to (render_scale × display) pixels so the
    browser has enough source resolution to stay sharp when zoomed.
    The encode size is capped at the original source dimensions – we never
    upscale past the source, since that adds no information.

    render_scale=1 reproduces the old behaviour exactly.
    """
    cache_key = f"{path}:{max_w_px}:{max_h_px}:{render_scale}"
    if cache_key in _logo_cache:
        return _logo_cache[cache_key]

    try:
        with Image.open(path) as im:
            im = im.convert("RGBA")
            src_w, src_h = im.size

            # Display dimensions: fit in max_w × max_h, never upscale
            display_scale = min(max_w_px / src_w, max_h_px / src_h, 1.0)
            display_w = max(1, int(round(src_w * display_scale)))
            display_h = max(1, int(round(src_h * display_scale)))

            # Encode at up to render_scale × display, but cap at source size
            encode_scale = min(
                max_w_px * render_scale / src_w,
                max_h_px * render_scale / src_h,
                1.0,   # never upscale past source
            )
            encode_w = max(1, int(round(src_w * encode_scale)))
            encode_h = max(1, int(round(src_h * encode_scale)))

            if (encode_w, encode_h) != (src_w, src_h):
                im = im.resize((encode_w, encode_h), Image.LANCZOS)

            buf = io.BytesIO()
            im.save(buf, format="PNG", optimize=True)
            b64 = base64.b64encode(buf.getvalue()).decode()
            result = (f"data:image/png;base64,{b64}", display_w, display_h)

    except Exception as exc:
        warnings.warn(f"Could not load logo '{path}': {exc}. Using placeholder.")
        result = _make_placeholder(path.stem, min(max_w_px, max_h_px))

    _logo_cache[cache_key] = result
    return result


def _make_placeholder(name: str, size_px: int) -> tuple[str, int, int]:
    """Generate a colored rectangle with up-to-2-letter initials as fallback."""
    parts = name.replace("-", " ").split()
    initials = "".join(p[0].upper() for p in parts[:2]) if parts else "?"
    sz = size_px

    im = Image.new("RGBA", (sz, sz), (70, 40, 130, 220))
    draw = ImageDraw.Draw(im)
    # Rough center text without a custom font
    draw.text((sz // 2 - 7, sz // 2 - 8), initials, fill="white")

    buf = io.BytesIO()
    im.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return (f"data:image/png;base64,{b64}", sz, sz)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_data(
    csv_path:     str | Path,
    max_w_px:     Optional[int] = None,
    max_h_px:     Optional[int] = None,
    render_scale: Optional[int] = None,
) -> pd.DataFrame:
    """
    Load and validate the companies CSV. Returns a clean DataFrame with columns:

        company         str   – display name
        stage           int   – 1-5
        equity_raised   float – $M, NaN filled to 0, capped at X_CAP_M
        year            int
        logo_filename   str   – original path string from CSV
        logo_b64        str   – data-URI PNG string
        logo_w_px       int   – actual rendered width in pixels
        logo_h_px       int   – actual rendered height in pixels

    Raises ValueError for missing required columns or entirely unknown stages.
    """
    if max_w_px is None:
        max_w_px = config.LOGO_MAX_WIDTH_PX
    if max_h_px is None:
        max_h_px = config.LOGO_MAX_HEIGHT_PX
    if render_scale is None:
        render_scale = config.LOGO_RENDER_SCALE

    df = pd.read_csv(csv_path)

    # --- Column validation ------------------------------------------------
    missing_cols = [c for c in _CSV_RENAME if c not in df.columns]
    if missing_cols:
        raise ValueError(
            f"CSV is missing required columns: {missing_cols}\n"
            f"Found: {df.columns.tolist()}"
        )

    df = df.rename(columns=_CSV_RENAME)
    df = df[list(_CSV_RENAME.values())].copy()

    # --- Stage validation -------------------------------------------------
    valid_stages = set(config.STAGE_ORDER)
    df["stage"] = pd.to_numeric(df["stage"], errors="coerce")
    bad_stage = df[~df["stage"].isin(valid_stages)]
    if len(bad_stage):
        bad_vals = bad_stage["stage"].unique().tolist()
        warnings.warn(
            f"Dropping {len(bad_stage)} row(s) with unknown stage value(s): {bad_vals}"
        )
        df = df[df["stage"].isin(valid_stages)].copy()
    df["stage"] = df["stage"].astype(int)

    # --- Funding ----------------------------------------------------------
    null_count = df["equity_raised"].isna().sum()
    if null_count:
        warnings.warn(
            f"{null_count} company/companies have no funding data – treating as $0M."
        )
    df["equity_raised"] = (
        df["equity_raised"]
        .fillna(0.0)
        .clip(lower=0.0, upper=config.X_CAP_M)
        .astype(float)
    )

    # --- Year -------------------------------------------------------------
    df["year"] = pd.to_numeric(df["year"], errors="coerce").fillna(0).astype(int)

    # --- Logo encoding ----------------------------------------------------
    logos_b64, logo_w, logo_h = [], [], []
    for raw_path in df["logo_filename"]:
        resolved = _remap_logo_path(str(raw_path))
        b64, w, h = _encode_logo(resolved, max_w_px, max_h_px, render_scale)
        logos_b64.append(b64)
        logo_w.append(w)
        logo_h.append(h)

    df["logo_b64"]  = logos_b64
    df["logo_w_px"] = logo_w
    df["logo_h_px"] = logo_h

    df = df.reset_index(drop=True)

    print(
        f"[data] Loaded {len(df)} companies, "
        f"years {sorted(df['year'].unique().tolist())}, "
        f"stages {sorted(df['stage'].unique().tolist())}"
    )
    return df
