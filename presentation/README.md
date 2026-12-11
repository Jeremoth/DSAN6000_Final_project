# Final presentation (5 minutes, 10 slides)

- `slides.pdf`: the deck as presented (1920×1080 per page)
- `speaker_notes.md`: the script for each slide, with rough timings (about 5 minutes in all)
- `slides_with_script.pdf`: each slide with its script beside it, for rehearsal
- `slides.html`: the same deck as one standalone page (open in a browser)
- Source: `deck.json` (slide order), `deck.css` (shared style), `slides/*.html` (one file per slide), `img/` (figures)

The live, editable deck is a claude.ai Slides artifact. These files are a copy of it.
After changing the slide files, rebuild the HTML, PDF and notes:

```bash
uv run presentation/make_spark_figure.py   # only if spark/results changed
uv run presentation/build.py               # needs Google Chrome for the PDF
```
