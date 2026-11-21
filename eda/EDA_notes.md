# EDA Progress Report — draft notes (due Sun 2026-11-22)

Data: `s3://dsan6000-final/healthcare/FHIR/` (public, 22 NDJSON files, ~27.5 MB).
Reproduce: `python3 eda/build_tables.py && python3 eda/plots.py` → `eda/figures/eda_overview.png`.

## Size
| Table | Rows |
|---|---|
| Patient | 109 |
| Encounter (visit) | 4,513 (1950–2022) |
| MedicationRequest | 3,570 |

All resources together are ~21k rows. **This does not exceed node RAM** — scale must come from elsewhere (see "Implications").

## Data quality (all checks passed — synthetic data is very clean)
- 0 duplicate IDs in any table; 0 requests pointing to a missing visit or patient.
- 0 requests whose patient differs from the visit's patient (no guardian cases).
- 0 visits with end < start; 0 negative ages; 0 visits missing a provider; 0 name+DOB duplicate patients.
- All visits `finished`; requests are `stopped` (3,366) or `active` (204); all `intent = order`.
- 95% of requests are authored on the same day the visit starts.

## Outcome: distinct med requests per visit
- 60% of visits have zero requests; mean 0.79, variance 1.50 → **var/mean ≈ 1.9 (over-dispersed)**, so negative binomial is likely needed over Poisson.
- Heavily clustered by patient: 9 patients have no requests; the top 5 patients account for 28% of all requests; visits per patient range 3–152 (median 34). Patient-clustered SEs are essential.
- Medications are dominated by hypertension drugs (lisinopril, amlodipine, HCTZ ≈ 54% of requests), then asthma inhalers.

## Comparison groups
- **Hospitals: not feasible as planned.** 144 providers; only 9 have ≥100 visits and only **3 have ≥10 distinct patients**. Within the big hospitals one patient makes up 22–30% of visits. Hospitals and primary-care clinics also see entirely different visit types (general exams happen only at PCP clinics). With 109 patients, a "hospital effect" would be indistinguishable from a "patient effect".
- **Visit type / class: feasible.** AMB 4,230 / EMER 185 / IMP 98 visits (means 0.80 / 0.45 / 1.19). Visit type alone ranges from 0.00 (vaccination) to 1.53 (general exam).

## Composition effects already visible in raw data (motivates the adjusted model)
1. **Time:** mean requests per visit drop from ~1.2 (≤2010) to ~0.55 (after 2010). But *within general exams* the rate is flat at ~1.53 in every era. The drop is entirely because general exams fell from ~55% to ~20% of visits.
2. **Sex:** raw male 1.01 vs female 0.64. Excluding prenatal visits narrows it to 1.01 vs 0.74; within general exams it's 1.67 vs 1.37.
3. **Age:** 0.44 (≤18), 0.79 (19–40), 0.84 (41–65), 1.74 (66–80).

## Implications / decisions
- Switch the main comparison from hospitals to **visit type (or class)**, as the proposal's fallback allows.
- Model: NB regression of `n_medreq` on comparison group + age + sex + era, patient-clustered SEs. Show raw vs adjusted means.
- **Scale is the open problem**: this extract fits easily in memory. Options to raise with staff: (a) OMOP `s3://synthea-omop/` (up to 2.8M patients; outcome becomes `drug_exposure`), or (b) generate a larger Synthea FHIR population ourselves.
