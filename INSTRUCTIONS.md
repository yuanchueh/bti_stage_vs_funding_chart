You are an expert Python data visualization engineer. Help me build an interactive “logo scatter map” that places company logos on an x/y chart with collision avoidance and fuzzy placement (pretty/clear > exact). Start with a minimal working prototype, then iterate.



GOAL

Create an interactive, embeddable chart that plots ~94 company logos across years 2021–2025.

\- X-axis: equity\_raised (numeric; units in $M)

\- Y-axis: stage (categorical with 4 levels: Concept, Prototype, Beta, Paying Customers)

\- Logos are placed approximately at (x, stage band), but must not overlap. The exact position can be “fuzzy” as long as it remains within the company’s stage band and close to its x value.

\- Output should support interactive viewing and export to PNG + SVG at adjustable resolution.



INPUT DATA

CSV with one row per company (no time series changes):

\- company\_name (string)

\- year (int)

\- equity\_raised (float)

\- stage (string; one of 4 values)

\- logo\_filename (relative path to PNG)

Optionally we may later add website URL for click-to-open.



FUNCTIONAL REQUIREMENTS (MVP)

1\) Render interactive chart locally as a small web app (local desktop start) but with “embeddable in a website” in mind.

2\) Hover tooltip shows: company\_name, year, equity\_raised, stage.

3\) Year filter: togglable multi-select (all years selected by default). When toggled, chart re-renders.

4\) Collision avoidance: logos should not overlap. Approach:

&nbsp;  - Constrain each logo to its stage band rectangle (free movement in Y within the band).

&nbsp;  - Prefer spreading vertically first, then horizontally; allow slight x-jitter if needed.

&nbsp;  - Randomized placement is acceptable each run.

5\) Autoscale x-axis based on selected companies. Equity\_raised of 0 or missing sits at the left edge.

6\) Logos should be normalized in size (equal “visual weight”) while preserving aspect ratio:

&nbsp;  - Use a max dimension constraint (e.g., max width or max height), and scale proportionally.

&nbsp;  - Make logo size adjustable via a parameter.

7\) Export: allow saving current view as PNG and SVG with adjustable size/resolution.



TECH CHOICE

Prefer Python. Choose the most practical stack for:

\- Interactive hover + filtering

\- Embeddable web output

\- Export to PNG and SVG



(Plotly + Dash is acceptable; if you pick Plotly, use Kaleido for export.)



BACKGROUND REMOVAL (PHASE 2)

Some logos have white backgrounds. Later, add an optional preprocessing script that can attempt to remove white backgrounds automatically, but do NOT implement this in the MVP. Just design where it would fit.



DELIVERABLES

Please proceed in this order, without writing code until we agree on the architecture:

A) Propose a concrete architecture and file/folder layout (e.g., app.py, layout.py, data.py, placement.py).

B) Describe the layout algorithm for collision avoidance in detail:

&nbsp;  - How you represent each logo’s bounding box in data coordinates

&nbsp;  - How you constrain motion within a stage band

&nbsp;  - How you resolve collisions (iterative relaxation, force simulation, grid packing, etc.)

&nbsp;  - How randomness is introduced (seedable)

&nbsp;  - Complexity expectations for ~100 logos

C) Specify exactly how you will render logos (Plotly images overlay vs scatter markers vs HTML canvas, etc.), and how you’ll implement hover tooltips.

D) Specify export approach for both PNG and SVG and any limitations.

E) Define the configuration knobs (logo size, padding, jitter limits, number of iterations, seed, chart dimensions, etc.)

F) Identify edge cases (many logos in same x-region, very wide logos, missing files, stage typos, etc.)



After A–F are agreed, then you will:

1\) Generate the MVP code (fully runnable) with a small sample CSV schema and clear instructions.

2\) Provide a requirements.txt and run steps.



IMPORTANT CONSTRAINTS

\- Optimize for “looks clear / no overlaps” rather than exact mapping.

\- Keep the MVP small and testable with a sample dataset.

\- Don’t add search box or stage filters yet.

\- Don’t implement background removal yet—just plan for it.



Now start with (A) architecture proposal and (B) layout algorithm options, and ask me any final clarifying questions only if truly necessary.

