# Making Sense of Differences in Medication Requests

DSAN 6000 Final Project (Fall 2026). Why do medication-request counts per visit differ across groups of visits, and how much of the gap remains after adjusting for who the patients are and what kinds of visits they have?

Data: course Synthetic FHIR Healthcare Records, `s3://dsan6000-final/healthcare/FHIR/` (public).

## Reproduce the EDA

```bash
bash eda/download_data.sh        # ~28 MB into data/raw/FHIR (not tracked by git)
python3 eda/build_tables.py      # flatten -> data/processed/*.csv
python3 eda/plots.py             # -> eda/figures/eda_overview.png
python3 eda/make_1pager.py       # -> deliverables/DSAN6000_EDA_Progress_Report.docx
```

Requires Python 3 with `pandas`, `matplotlib`, `python-docx`.

## Layout

```
eda/            data download, flattening, plots, EDA notes
deliverables/   submitted reports (EDA 1-pager, ...)
data/           local only (gitignored)
```

## Schedule

| Date | Deliverable |
|---|---|
| Sun 11/22 | EDA 1-pager |
| Sun 11/29 | Spark cluster 1-pager |
| Mon 11/30 | Informal technical presentation |
| Sun 12/6 | Formal slides on Canvas |
| 12/7, 12/10 | Formal presentations |
| Sun 12/13 | Final report (Quarto Manuscript on GitHub Pages + PDF) |
