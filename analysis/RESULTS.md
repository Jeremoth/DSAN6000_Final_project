# Main model results (2026-12-05)

Reproduce: `uv run eda/build_tables.py && uv run analysis/model.py && uv run analysis/figures.py`
Tables in `analysis/results/`, figures in `analysis/figures/`.

## Setup
- **Sample:** 4,494 visits from 109 patients (19 "Other" visits excluded: death certification, rest-home evaluation).
- **Outcome:** distinct medication requests per visit (zero-request visits kept).
- **Comparison groups:** 8 broad visit categories, fixed before fitting (check-up, chronic follow-up, problem/symptom, inpatient, emergency, well child, pre/postnatal, procedure/vaccine).
- **Adjustment:** age band (0–17, 18–39, 40–64, 65+), sex, era (≤2000, 2001–10, 2011–15, 2016–20, 2021+).
- **Model:** negative binomial (NB2), standard errors clustered by patient.
- **Adjusted mean:** g-computation. Every visit is assigned the group in question and everything else stays as observed, so all groups share the same patient/era mix.
- **CIs:** 95%, from a 500-replicate patient-level cluster bootstrap.

## Model choice
| Model | AIC | Notes |
|---|---|---|
| Poisson (full) | 9,835 | Pearson dispersion 1.51 → over-dispersed |
| NB (group only) | 9,812 | α = 0.52 |
| **NB (full)** | **9,637** | α = 0.42; best AIC and BIC |

Age is the strongest covariate: visits at 65+ have 2.7x the requests of visits at 0–17 (IRR 2.68, 95% CI 1.59–4.51). Sex has no independent effect (IRR 1.03, CI 0.73–1.45).

## Key findings
1. **The sex gap is entirely composition.** Raw: men 1.02 vs women 0.64 requests per visit (gap 0.38). Adjusted: 0.81 vs 0.79 (gap 0.02, CI −0.26 to 0.33). Women's visits include all 462 pre/postnatal visits, which rarely involve prescriptions; once visit type, age and era are held equal, there is no sex difference.
2. **The era drop is partly composition.** Raw 2001–10 vs 2016–20 gap is 0.64; adjusted it is 0.36 (CI 0.18–0.56), so 57% remains and the drop is still clearly above zero.
3. **Visit-type differences are mostly real.** Check-up vs problem/symptom: raw gap 0.92, adjusted 0.74 (CI 0.49–0.97), 80% remains. Who the patients are does not explain why check-ups generate more requests (chronic-medication renewals).
4. **Inpatient estimates are too uncertain to interpret** (98 visits; CI 0.12–1.31).

## Checks
- **Robustness:** restricting to ambulatory visits gives the same picture. Sex gap: raw 1.00 vs 0.66, adjusted 0.80 vs 0.81. Era gap: raw 1.28 vs 0.58, adjusted 1.00 vs 0.61.
- **Patient hold-out:** fit on 80% of patients, predict the other 21 patients (800 visits). Mean observed 0.68 vs predicted 0.62; share of zero-request visits observed 0.68 vs predicted 0.63. Calibration is good for large categories (check-up 1.46 vs 1.23; pre/postnatal 0.09 vs 0.11). Small categories (inpatient, chronic follow-up) are unreliable with so few held-out patients.

## Caveats
Synthetic data (Synthea): the results show how the method works, not how real hospitals behave. With only 109 patients, patient-level clustering dominates the uncertainty. Hospitals could not be compared (only 3 providers serve ≥10 patients). An unexplained difference is not evidence of better or worse care.
