"""
preprocess/remove_bg.py  –  White-background removal for logo PNGs.

Run this ONCE as a preprocessing step before launching the Dash app.
The script overwrites originals in logos/ (with optional backup to logos/originals/).

Algorithm: BFS flood-fill from all 4 corners in RGB distance space.
  • Seeds from each corner of the ORIGINAL image.
  • Expands to 4-connected neighbours whose RGB distance from the seed colour
    is <= tolerance.
  • Pixels marked as background have their alpha channel set to 0.
  • No ML dependencies; pure NumPy + Pillow.

Usage:
    # Preview what would be processed (no writes):
    python preprocess/remove_bg.py --dry-run

    # Process with defaults (tolerance=30, creates backup in logos/originals/):
    python preprocess/remove_bg.py

    # Tighter tolerance (fewer pixels removed) or looser:
    python preprocess/remove_bg.py --tolerance 20
    python preprocess/remove_bg.py --tolerance 50

    # Skip the automatic backup (logos are already version-controlled):
    python preprocess/remove_bg.py --no-backup

    # Verbose per-pixel stats:
    python preprocess/remove_bg.py --verbose
"""

from __future__ import annotations

import argparse
import shutil
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

# ---------------------------------------------------------------------------
# Logos to skip unconditionally (non-white backgrounds that would be damaged)
# ---------------------------------------------------------------------------
SKIP_ALWAYS: set[str] = {
    "exodiscovery.png",   # mixed dark/white bg – corners not representative
    "tissuelabs.png",     # mid-grey/coloured background, not white
}

# Default tolerance (RGB Euclidean distance from seed colour).
# 0-441 range (max = sqrt(3 * 255²)).  30 handles JPEG fringe artefacts.
DEFAULT_TOLERANCE = 30


# ---------------------------------------------------------------------------
# Core algorithm
# ---------------------------------------------------------------------------

def _flood_fill_bg_mask(arr: np.ndarray, tol: float) -> np.ndarray:
    """
    BFS flood-fill from all 4 corners.  Returns a boolean mask where
    True = background pixel (should become transparent).

    Parameters
    ----------
    arr  : RGBA uint8 array, shape (H, W, 4)
    tol  : RGB Euclidean distance threshold for expanding the fill

    Notes
    -----
    Each corner seeds a separate fill using that corner's own RGB colour as
    the reference.  This handles logos whose background isn't pure white
    (e.g. slight cream or light-grey).  Skips corners that are already
    transparent (alpha < 128).
    """
    h, w = arr.shape[:2]
    visited = np.zeros((h, w), dtype=bool)
    bg_mask = np.zeros((h, w), dtype=bool)

    seeds = [(0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)]

    for sy, sx in seeds:
        if visited[sy, sx]:
            continue
        # Skip corners that are already transparent
        if arr[sy, sx, 3] < 128:
            visited[sy, sx] = True
            continue

        seed_rgb = arr[sy, sx, :3].astype(np.float32)

        queue: deque[tuple[int, int]] = deque()
        queue.append((sy, sx))
        visited[sy, sx] = True

        while queue:
            y, x = queue.popleft()
            bg_mask[y, x] = True

            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx]:
                    dist = float(
                        np.sqrt(
                            np.sum(
                                (arr[ny, nx, :3].astype(np.float32) - seed_rgb) ** 2
                            )
                        )
                    )
                    if dist <= tol:
                        visited[ny, nx] = True
                        queue.append((ny, nx))

    return bg_mask


def remove_background(img: Image.Image, tol: float = DEFAULT_TOLERANCE) -> Image.Image:
    """
    Remove the background from a PIL Image using corner-seeded flood fill.

    Returns a new RGBA image with the background set to transparent.
    The original image is not modified.
    """
    rgba = img.convert("RGBA")
    arr  = np.array(rgba, dtype=np.uint8)

    bg_mask          = _flood_fill_bg_mask(arr, tol)
    result           = arr.copy()
    result[bg_mask, 3] = 0          # set alpha to 0 for background pixels

    return Image.fromarray(result, "RGBA")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _already_transparent(img: Image.Image) -> bool:
    """Return True if the image already contains transparent pixels."""
    if img.mode != "RGBA":
        return False
    arr = np.array(img)
    return bool((arr[:, :, 3] < 255).any())


def _is_white_bg(img: Image.Image, threshold: float = 240.0) -> bool:
    """
    Heuristic: check whether all 4 corners look like a light/white background.
    Returns True only if we expect flood fill to be safe.
    """
    rgba = img.convert("RGBA")
    arr  = np.array(rgba)
    h, w = arr.shape[:2]

    patch = 5  # look at a 5x5 corner patch
    corners = [
        arr[:patch, :patch],
        arr[:patch, -patch:],
        arr[-patch:, :patch],
        arr[-patch:, -patch:],
    ]
    for c in corners:
        if c[:, :, 3].mean() < 200:   # corner is transparent – no white bg
            return False
        if c[:, :, :3].mean() < threshold:
            return False
    return True


def _bg_coverage(original: np.ndarray, result: np.ndarray) -> float:
    """Return fraction of pixels that were made transparent."""
    newly_transparent = (original[:, :, 3] == 255) & (result[:, :, 3] == 0)
    total_opaque      = (original[:, :, 3] == 255).sum()
    if total_opaque == 0:
        return 0.0
    return float(newly_transparent.sum()) / float(total_opaque)


# ---------------------------------------------------------------------------
# Batch processor
# ---------------------------------------------------------------------------

def process_logos(
    logos_dir:   Path,
    tolerance:   float = DEFAULT_TOLERANCE,
    dry_run:     bool  = False,
    no_backup:   bool  = False,
    verbose:     bool  = False,
) -> None:
    pngs = sorted(logos_dir.glob("*.png"))

    stats = {"skipped_always": 0, "already_transparent": 0,
             "no_white_bg": 0, "processed": 0, "errors": 0}

    to_process = []

    # ── Pass 1: classify ────────────────────────────────────────────────────
    for p in pngs:
        name = p.name

        if name in SKIP_ALWAYS:
            stats["skipped_always"] += 1
            if verbose:
                print(f"  [SKIP/always]   {name}")
            continue

        try:
            img = Image.open(p)
        except Exception as exc:
            print(f"  [ERROR] Cannot open {name}: {exc}", file=sys.stderr)
            stats["errors"] += 1
            continue

        if _already_transparent(img):
            stats["already_transparent"] += 1
            if verbose:
                print(f"  [SKIP/transp]   {name}")
            continue

        if not _is_white_bg(img):
            stats["no_white_bg"] += 1
            if verbose:
                print(f"  [SKIP/non-white]{name}")
            continue

        to_process.append(p)

    print(f"\nLogos audited:      {len(pngs)}")
    print(f"  Already transparent: {stats['already_transparent']}")
    print(f"  Skipped (always):    {stats['skipped_always']}")
    print(f"  No white bg:         {stats['no_white_bg']}")
    print(f"  To process:          {len(to_process)}")

    if dry_run:
        print("\n[DRY RUN] – no files written.  Files that would be processed:")
        for p in to_process:
            print(f"  {p.name}")
        return

    if not to_process:
        print("\nNothing to do.")
        return

    # ── Create backup ───────────────────────────────────────────────────────
    backup_dir = logos_dir / "originals"
    if not no_backup:
        backup_dir.mkdir(exist_ok=True)
        print(f"\nBacking up originals to {backup_dir.relative_to(logos_dir.parent)}/")

    # ── Pass 2: process ─────────────────────────────────────────────────────
    print(f"\nProcessing {len(to_process)} logos (tolerance={tolerance})…\n")

    for p in to_process:
        name = p.name
        try:
            img = Image.open(p)

            if not no_backup:
                shutil.copy2(p, backup_dir / name)

            result_img = remove_background(img, tol=tolerance)

            orig_arr   = np.array(img.convert("RGBA"))
            result_arr = np.array(result_img)
            coverage   = _bg_coverage(orig_arr, result_arr)

            result_img.save(p, format="PNG")
            stats["processed"] += 1

            status = f"bg_removed={coverage:.0%}"
            if coverage > 0.85:
                status += "  ⚠ high coverage – verify visually"
            print(f"  [OK] {name:45} {status}")

        except Exception as exc:
            print(f"  [ERROR] {name}: {exc}", file=sys.stderr)
            stats["errors"] += 1

    # ── Summary ─────────────────────────────────────────────────────────────
    print(f"\nDone.  Processed={stats['processed']}  Errors={stats['errors']}")
    if not no_backup and stats["processed"] > 0:
        print(f"Originals backed up to: {backup_dir}/")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Remove white backgrounds from logo PNGs (flood-fill).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument(
        "--logos-dir",
        default=None,
        type=Path,
        help="Path to logos/ directory.  Defaults to <script parent>/../logos/",
    )
    p.add_argument(
        "--tolerance", "-t",
        default=DEFAULT_TOLERANCE,
        type=float,
        help=f"RGB distance threshold for flood fill.  Default: {DEFAULT_TOLERANCE}",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="List files that would be processed without writing anything.",
    )
    p.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip creating logos/originals/ backup (use when files are in git).",
    )
    p.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Print status for every file (including skipped ones).",
    )
    return p.parse_args()


def main() -> None:
    args = _parse_args()

    if args.logos_dir is not None:
        logos_dir = args.logos_dir.resolve()
    else:
        logos_dir = (Path(__file__).parent.parent / "logos").resolve()

    if not logos_dir.is_dir():
        print(f"ERROR: logos directory not found: {logos_dir}", file=sys.stderr)
        sys.exit(1)

    process_logos(
        logos_dir  = logos_dir,
        tolerance  = args.tolerance,
        dry_run    = args.dry_run,
        no_backup  = args.no_backup,
        verbose    = args.verbose,
    )


if __name__ == "__main__":
    main()
