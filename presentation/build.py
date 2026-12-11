"""Build a standalone copy of the slides: presentation/slides.html, slides.pdf and speaker_notes.md.

  uv run presentation/build.py

The live deck is a claude.ai Slides artifact; this folder keeps its source
(deck.json, deck.css, slides/*.html) so the repo has a copy. Images on the
slides point at uploaded blobs; BLOBS maps them to the files in img/.
The PDF is printed with headless Google Chrome (1920x1080 per page).
"""
import html
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
BLOBS = {
    "0686a04019b084b3dd65bce39a6ce1ba": "img/gap_shrinkage.png",
    "c6f7d6d8ec59616c28b1ecf8628c068c": "img/category_raw_vs_adjusted.png",
    "669c728431abafa3e0ac069543a8254a": "img/spark_before_after.png",
    "c64d1d5f762a5874f40faab713bf183e": "img/renewal_by_category.png",
}
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

deck = json.loads((HERE / "deck.json").read_text())
fonts = sorted({f["href"] for f in deck["faces"].values() if "href" in f})
sections, notes = [], [f"# {deck['title']}: speaker notes\n"]
for i, sid in enumerate(deck["order"], 1):
    s = (HERE / "slides" / f"{sid}.html").read_text()
    s = re.sub(r"/_blob/([0-9a-f]+)", lambda m: BLOBS[m.group(1)], s)
    aside = re.search(r"<aside>(.*?)</aside>", s, re.S)
    title = re.sub(r"<[^>]+>", "", re.search(r"<h[12][^>]*>(.*?)</h[12]>", s, re.S).group(1))
    words = len(aside.group(1).split()) if aside else 0
    notes.append(f"## {i}. {html.unescape(title)}  (~{round(words / 2.3)} s)\n\n{aside.group(1).strip() if aside else ''}\n")
    sections.append(s)

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{deck['title']}</title>
{''.join(f'<link rel="stylesheet" href="{h}">' for h in fonts)}
<style>
{(HERE / 'deck.css').read_text()}
@page {{ size: 1920px 1080px; margin: 0; }}
html, body {{ margin: 0; background: #555; }}
section {{ width: 1920px; height: 1080px; box-sizing: border-box; overflow: hidden;
          break-after: page; margin: 0 auto; }}
@media screen {{ section {{ margin: 0 auto 24px; }} }}
aside {{ display: none; }}
.rise {{ animation: none; }}
</style></head><body>
{chr(10).join(sections)}
</body></html>"""
(HERE / "slides.html").write_text(page)
(HERE / "speaker_notes.md").write_text("\n".join(notes))
subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                "--virtual-time-budget=8000", f"--print-to-pdf={HERE / 'slides.pdf'}",
                (HERE / "slides.html").as_uri()], check=True, capture_output=True)
print("wrote slides.html, slides.pdf, speaker_notes.md")
