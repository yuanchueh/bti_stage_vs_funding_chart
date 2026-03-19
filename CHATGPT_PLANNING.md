I am developing a project to create this graph automatically from a set of logos and input data. We've made this map by hand in the past, and but I'd like an interactive, and dynamic version that builds automatically, and allows you to view companies by all year, or individual years with the ability to output high quality graphs and images of the graphs. 

the chart has an x-axis of the funding raised by the company, and a y-axis of the stage of development of the company.



I have uploaded a picture of an existing chart that was made by hand. You can ignore the colors, fonts and formatting for now. 



The exact location of each company logo should be fuzzy, and ensure they are not overlapping. It should be more pretty and clear with no overlaps, than have companies exactly where they are in the data. 



One major challenge is that the Y axis is only 4 levels, so we will need to be able to shift companies appropriately within their box area.



Tell me:

1\) what we should develop this in?

2\) what do you need to know to help write this program?





Thought for 16s

Here’s how I’d think about it.



1\) What should we develop this in?

You basically have two problems to solve:



Layout: place a bunch of logo images in 4 “bands” (Concept / Prototype / Beta / Paying Customers) along an x-axis (funding), with collision avoidance and “fuzzy” placement so it’s readable.



Product/UI: filter by year(s), hover/click details, search, and export high-quality images.



Best default choice (fastest path to a real product)

Python + Plotly + Dash (or Plotly + a small web wrapper)



Why: you get interactivity (hover, zoom, filters) very quickly, and export to high-quality PNG/SVG/PDF is very doable (Plotly supports static export via Kaleido).



How logos work: Plotly can render images as layout “images” (or as scatter markers via overlays). You can compute final (x,y) positions in Python, then render them.



Layout algorithm: easiest to implement in Python (collision avoidance, jitter within each band, constraints).



If you want something you can run locally, on a server, or deploy to a simple web host, this is the most pragmatic.



If you want maximum control / “fancy” layout (best-looking, most flexible)

TypeScript/JavaScript + D3 (SVG/Canvas) + d3-force



Why: D3’s force simulation is made for “pack things without overlaps,” and you can constrain nodes into rectangular bins (each stage band).



Export: you can export SVG directly (great for print), or render to canvas and export PNG. For “publication quality,” SVG is gold.



Tradeoff: more engineering time vs Python/Dash.



Hybrid that often works really well

Python for data + layout → JS for rendering



Compute positions in Python (reproducible, testable), then render in D3 or Plotly.



This is great if you want the layout algorithm to be the “core IP” and keep the UI flexible.



My recommendation: start with Python + Plotly/Dash to prove the workflow end-to-end (data → layout → filter → export). If you later want more beautiful/controlled layout, you can port the renderer to D3 without throwing away your layout logic.



2\) What do I need to know to help write this program?

If you answer these, I can design the data model + layout algorithm + rendering approach cleanly.



A) Inputs and data model

What’s the minimum input row? (Example)



company\_name



year (or cohort)



equity\_raised\_musd (number)



stage (one of 4)



logo\_filename (local path)



optional: website, description, city, category, etc.



Are there multiple records per company across years (e.g., funding changes year to year), or is “year” just cohort membership?



How do you want “All years” to work?



show everyone ever accepted?



or show a selected year range (2021–2023) but using each company’s data for that year?



B) Axes and scaling rules (super important)

Your x-axis in the image looks piecewise/log-ish (0, 0.25, 0.5, 1, 2.5, 5, 10, >20).

Do you want a true log scale (recommended), or a custom bucketed scale like the labels shown?



How do you want to treat 0 / unknown funding?



Do you want x-axis max to be fixed (e.g., cap at 20 and put “>20” at the edge), or auto-scale?



C) Logo rendering constraints

What’s the max logo size (in pixels) you want on screen, and separately for exports?



Are logos transparent PNGs? Any that are not (white boxes)?



Do you want a consistent bounding box for all logos (e.g., max 60×30) or preserve aspect ratio with a max width/height?



D) Collision avoidance / “fuzzy but constrained” layout

For each stage band, do you want:



free movement within the entire rectangle for that band, OR



limited vertical jitter around the band’s “center line”?



When two companies have the same x (or very close), should we:



spread them more vertically first, or



allow slight x-jitter too (usually looks better)?



Do you want results to be deterministic (same input → same layout every time), or can it randomize each run?



E) Interactivity requirements

What interactions matter?



hover tooltip with name + funding + year + stage



click to open website



search box



filters (year, stage, category)



Do you want a year toggle (buttons), a slider, or multi-select?



F) Output / export requirements

Export formats: PNG only or also SVG/PDF?



Required resolution: e.g., “fits keynote slide” (1920×1080) vs print (300 DPI letter/A4).



G) Deployment / environment

Where will it run?



local desktop app



internal web app



public webpage



Any constraints on tech (must be Python-only, must be JS-only, etc.)?



If you want to move immediately (no extra back-and-forth)

If you can paste a sample CSV (10–20 rows) plus a folder of logo PNGs, I can outline:



the exact layout algorithm (bin constraints + collision resolution),



the plotting/export pipeline,



and a minimal working prototype structure (files, requirements, run commands).



And if you already know your answer to #4 (log scale vs custom bucket scale), that’s the single biggest design choice for the x-axis.





1\) company\_name, year, equity\_raised, stage, logo\_filename (relative path)

2\) 1 record per company, no changes

3\) We have years 2021 to 2025 of cohort companies (i.e. those accepted) and a total of 94 companies so far across those years. 

4\) I think this depends on how the data flows and if we have too many companies in a certain area. It doesn't have to be true log scale.

5\) It would just sit at the edge of the y axis.

6\) Autoscale is okay. 

7\) It depends on the resolution and what's visible. It should be adjustable, but all the logos coming in should be sized equally.

8\) Some have white logos, some are transparent. Can we build a script to remove the white background?

9\) They can have different aspect ratios. Perhaps only one axis should be equal sized

10\) Free movement is okay for Y axis

11\) Spread vertical first and then horizontal. Please allow slight jitter.

12\) It can randomize each run.

13\) Embeddable in website is important. Hover tip is important. Click to open website is a nice to have. Search Box not important. Filters not necessary at the moment.

14\) Filter for years (togglable multiselect with all on by default).

15\) PNG and SVG output

16\) custom and adjustable.

17\) Local desktop app to start. Eventually may be put on a public webpage.

18\) I prefer python



Don't write code yet. Write a prompt I can start in Codex to start building.



Here’s a Codex-ready prompt you can paste as the first message to kick off the build. It’s written to keep scope tight, start with a working MVP, and leave room for iteration—without writing code yet.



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

If you want, I can also give you a second prompt for Codex that’s “Iteration 2” (once the MVP runs) focused on improving layout quality and exports.









