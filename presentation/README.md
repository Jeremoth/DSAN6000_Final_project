# Final presentation (5 minutes, 10 slides)

- `slides.pdf`: the deck as presented (1920×1080 per page)
- `speaker_notes.md`: what to say on each slide, with rough timings (about 4 minutes in all)
- `slides.html`: the same deck as one standalone page (open in a browser)
- Source: `deck.json` (slide order), `deck.css` (shared style), `slides/*.html` (one file per slide), `img/` (figures)

The live, editable deck is a claude.ai Slides artifact. These files are a copy of it.
After changing the slide files, rebuild the HTML, PDF and notes:

```bash
uv run presentation/make_spark_figure.py   # only if spark/results changed
uv run presentation/build.py               # needs Google Chrome for the PDF
```
