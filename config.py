"""
config.py – Single source of truth for all tunable parameters.
Edit these values to adjust layout, styling, and solver behavior.
"""

# ---------------------------------------------------------------------------
# Chart canvas dimensions (pixels)
# ---------------------------------------------------------------------------
CHART_WIDTH_PX  = 1400
CHART_HEIGHT_PX = 750

# Margins (pixels) – must match what Plotly actually allocates
MARGIN_LEFT_PX   = 130
MARGIN_RIGHT_PX  = 60
MARGIN_TOP_PX    = 90
MARGIN_BOTTOM_PX = 80

# ---------------------------------------------------------------------------
# Logo sizing  (rectangle bounding box – handles wide wordmark logos)
# ---------------------------------------------------------------------------
# Each logo is scaled to fit within this W×H rectangle while preserving
# aspect ratio. Never upscaled.
#   • Wide wordmarks (e.g. 8:1)  → max width  limited by LOGO_MAX_WIDTH_PX
#   • Square / tall logos        → max height limited by LOGO_MAX_HEIGHT_PX
LOGO_MAX_WIDTH_PX  = 75
LOGO_MAX_HEIGHT_PX = 30

# Convenience alias: largest of the two (used for hover marker sizing)
LOGO_MAX_DIM_PX = max(LOGO_MAX_WIDTH_PX, LOGO_MAX_HEIGHT_PX)

# Extra pixels of clearance added around each logo's bounding box
# during collision detection. Increase for more breathing room.
LOGO_PADDING_PX = 5

# HiDPI render multiplier.
# Logos are encoded at (LOGO_RENDER_SCALE × display size) so the browser has
# enough source pixels to stay sharp when the page is zoomed.
# Placement / collision math always uses the display size – this only affects
# the resolution of the embedded PNG.
#   1 = current (blurry at >100% zoom)
#   2 = good for 1× retina / 150% browser zoom
#   3 = sharp up to ~3× browser zoom (recommended)
LOGO_RENDER_SCALE = 3

# ---------------------------------------------------------------------------
# Placement / collision-avoidance solver
# ---------------------------------------------------------------------------
# Fraction of each stage band's height that logos may occupy (0–1).
BAND_USAGE_FRAC = 0.95

# Maximum horizontal deviation (pixels) from a logo's exact equity x-position.
# Larger values allow more spreading when logos cluster at the same funding level.
X_JITTER_MAX_PX = 160

# Solver iteration budget. More iterations → cleaner separation, slower start.
PLACEMENT_ITERATIONS = 500

# Repulsion multiplier applied to the overlap distance each iteration.
# Higher = logos separate faster but may overshoot; clamped by MAX_STEP_PX.
REPEL_STRENGTH = 1.2

# Hard cap on how far any logo can move in a single iteration (pixels).
# Prevents oscillation when many overlapping logos push simultaneously.
MAX_STEP_PX = 8.0

# Strength of spring pulling each logo back toward its target x per iteration.
SPRING_STRENGTH_X = 0.0   # no spring; x_jitter clamp keeps logos near target

# Random seed. Change to get a different (equally valid) arrangement.
PLACEMENT_SEED = 42

# ---------------------------------------------------------------------------
# X-axis (pseudo-log scale)
# ---------------------------------------------------------------------------
# offset so funding=0 maps to a finite position: x_data = log10(funding + eps)
PSEUDO_LOG_EPS = 0.02

# Companies with funding above this are capped to X_CAP_M on the axis
X_CAP_M = 20.0

# Asymmetric axis padding (fraction of full x-data span).
# Extra room on the right gives logos at the $20M cap space to spread.
X_AXIS_LEFT_PAD_FRAC  = 0.04
X_AXIS_RIGHT_PAD_FRAC = 0.18

# Tick values for x-axis in raw $M
X_TICK_VALUES_M = [0, 0.25, 0.5, 1, 2.5, 5, 10, 20]
X_TICK_LABELS   = ["$0", "$0.25M", "$0.5M", "$1M", "$2.5M", "$5M", "$10M", ">$20M"]

# ---------------------------------------------------------------------------
# Stage definitions
# ---------------------------------------------------------------------------
# List of valid stage integers, ordered BOTTOM to TOP on the chart.
STAGE_ORDER = [1, 2, 3, 4]   # stage 5 (Commercial) excluded – no data yet

STAGE_LABELS = {
    1: "Concept",
    2: "Prototype",
    3: "Beta",
    4: "Paying Customers",
    5: "Commercial",
}

# ---------------------------------------------------------------------------
# Visual style  (light / white theme)
# ---------------------------------------------------------------------------
BG_COLOR      = "#f5f7fa"   # page background (very light cool grey)
PLOT_BG_COLOR = "#ffffff"   # chart plot area (pure white)
TEXT_COLOR    = "#1e2a3a"   # near-black navy for axis labels / tick text
AXIS_LABEL_COLOR = "#0369a1"   # readable blue for axis titles and UI accents
GRIDLINE_COLOR   = "rgba(0,0,0,0.07)"
SEPARATOR_LINE_COLOR = "rgba(0,0,0,0.15)"

# Subtitle text color (used in chart title HTML)
CHART_SUBTITLE_COLOR = "rgba(30,42,58,0.55)"

# Per-stage band fill colors (index 0 = stage 1, etc.).
# Subtle progressive tints: cool (early stages) → warm (later stages).
BAND_COLORS = [
    "rgba(219,234,254,0.55)",   # stage 1 – Concept:           soft blue
    "rgba(220,252,231,0.55)",   # stage 2 – Prototype:         soft green
    "rgba(254,249,195,0.55)",   # stage 3 – Beta:              soft yellow
    "rgba(254,215,170,0.55)",   # stage 4 – Paying Customers:  soft orange
    "rgba(243,232,255,0.55)",   # stage 5 – Commercial:        soft purple
]

# ---------------------------------------------------------------------------
# Chart text
# ---------------------------------------------------------------------------
CHART_TITLE    = "PORTFOLIO COMPANIES 2021–2025"
CHART_SUBTITLE = "DEVELOPMENTAL STAGE VS. EQUITY RAISED"

# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
EXPORT_SCALE = 3.0   # kaleido scale factor: 3.0 → ~4200×2250px PNG at 300 DPI equivalent
