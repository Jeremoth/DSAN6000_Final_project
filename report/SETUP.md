# DSAN 6000 manuscript starter

This is an outline, not a finished report. Follow the professor's official
manuscript template at https://github.com/jpowerj/dsan6000-template.
Use the green **Use this template** button on that repository itself (the
example manuscript has a link that points to a different course template).

1. Create a new report-only GitHub repository from that template. Keep the
   existing team project private and unchanged. Choose public visibility
   only after your team agrees that the manuscript content may be shared.
2. Clone the new repository with GitHub Desktop. Unzip these starter files
   directly into the new repo root; replace index.qmd and _quarto.yml.
   This starter includes a minimal style.css to satisfy its configuration.
   Use the professor's style.css when adopting the official template.
   Leave old sample assets alone for now.
3. Install Quarto from https://quarto.org/docs/get-started/ and open a fresh
   terminal in the repo root. Run:
       quarto --version
       quarto check
   If LaTeX is not available, run:
       quarto install tinytex
4. Render all formats:
       quarto render
   Check docs/index.html in a browser and verify that its Other Formats
   PDF link opens a newly rendered PDF. Do not deploy the sample manuscript
   or the unfinished outline as the final report.
5. Fill the draft placeholders, copy only approved aggregate figures into
   the repo and use relative paths in index.qmd. Do not copy raw data,
   credentials, or the entire private project. Replace or supplement the
   starter bibliography with verified references for all factual claims.
6. When ready, render again. Confirm docs/index.html and docs/index.pdf (or
   the actual PDF linked in Other Formats) contain your finished report.
   Add an empty docs/.nojekyll file if one is not already present.
7. In GitHub Desktop, inspect changes, commit manuscript source and rendered
   docs/ together and push. Do not commit confidential materials.
8. In GitHub on the new report repository, Settings > Pages > Build and
   deployment > Deploy from a branch > main > /docs > Save.
9. Confirm the published page and PDF work in an incognito window (or via
   instructor-authorized access). Submit the GitHub Pages URL, not the
   repository URL, to Canvas.

Official references:
- Course report requirements: https://jjacobs.me/dsan6000/final-project/
- Quarto manuscripts: https://quarto.org/docs/manuscripts/
- Publishing: https://quarto.org/docs/publishing/github-pages.html

No live AWS connection or Spark rerun is needed during manuscript rendering.
Local verification (2026-12-13):
- Quarto 1.8.26 and TinyTeX / TeX Live 2026 are installed.
- HTML and PDF renders succeeded from report/ using:
      quarto render --to html -M latex-auto-install:false
      quarto render --to pdf -M latex-auto-install:false
  A final combined render also succeeded:
      quarto render -M latex-auto-install:false
  Use the combined command to retain both formats and the HTML PDF link;
  separate format renders can clean the previous format's output.
  Outputs are docs/index.html and docs/index.pdf. No additional LaTeX
  packages were installed for these tests. Rendering is limited to index.qmd
  so these setup instructions are not rendered as a separate page.
- `quarto check` passed its core installation, LaTeX, and basic Markdown
  checks, but its Jupyter test failed because a kernel references the missing
  executable C:/Users/Drago/AppData/Local/Programs/Python/Python311/python.exe.
  Repair or select a working Jupyter kernel before enabling Python execution.
  This does not block the starter, which has execution disabled.
- Quarto-managed Chromium is absent, but system Chrome was detected. Neither
  requires installation for the HTML and PDF renders tested here.
- The report remains an unfinished outline; no report content was added.
