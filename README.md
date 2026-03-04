\# Logo Scatter Plot Generator



Generate a portfolio-style \*\*X/Y scatter plot\*\* where each point is a \*\*company logo\*\*.  

Designed for charts like “Total Equity Funding ($M)” vs. “Development Stage”, with automatic collision-avoidance so logos don’t sit on top of each other.



This repo contains a single script: `logo\_scatter.py`.



---



\## Features



\- \*\*Logo markers\*\* (PNG or any raster format Pillow can open)

\- \*\*Pseudo-log funding axis\*\* that supports \*\*0 funding\*\* (no `-inf`)

\- \*\*Categorical stage bands\*\* (e.g., Concept → Prototype → Beta → Paying customers)

\- \*\*Overlap reduction\*\* solver:

&nbsp; - pushes overlapping logos apart (in pixel space)

&nbsp; - weakly pulls logos back toward their original point (so layout stays faithful)

\- \*\*Duplicate-point handling\*\* (e.g., two companies at the exact same funding + stage)

&nbsp; - seeds duplicates with a small initial spread so they don’t “stack” forever

\- \*\*Uniform logo sizing\*\*

&nbsp; - caps the \*\*longest pixel side\*\* of each logo (`--max-logo-px`) so wildly different PNG sizes look consistent



---



\## Requirements



\- Python 3.9+

\- Packages:

&nbsp; - `matplotlib`

&nbsp; - `pandas`

&nbsp; - `numpy`

&nbsp; - `Pillow`



Install dependencies:



```bash

pip install matplotlib pandas numpy pillow

