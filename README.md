# NABDH (نبض)

An independent Healthcare Intelligence Platform for referral analytics, waiting-time performance monitoring, intelligent alerts, and AI-assisted operational insights.

> **Synthetic data only.** No real patient, person or facility appears in this repository. Waiting-time targets (Urgent 3, Semi-urgent 14, Routine 30 days) are illustrative, not Saudi Ministry of Health (MOH) standards.

## What is here

```
netlify.toml            Netlify settings: publish folder, security headers, caching, 404
site/                   the public website (Netlify publishes only this folder, no build step)
  *.html                Home, Platform, Methodology, About, Dashboard/Alerts/Integration (placeholders), 404
  assets/css/           tokens.css (design system), base.css, components.css
  assets/js/nav.js      mobile menu
  assets/img/           logo, favicon, social preview
  data/                 JSON generated from the Phase 1 files (do not edit by hand)
  downloads/            referrals CSV and Phase 1 workbook (identical to data/phase1)
data/phase1/            the approved Phase 1 files, unchanged
data/spec/              word-for-word snapshot of the approved specification, and the approved Arabic KPI explanations
scripts/                Phase 1 scripts (unchanged) + build_site_data.py + extract_spec_snapshot.py
docs/TRACEABILITY.md    the exact source of every definition, number and statement on the site
```

## Rebuilding the site data

```
pip install pandas numpy
python scripts/build_site_data.py          # writes site/data/*.json and the generated page sections
python scripts/build_site_data.py --check  # verifies only; fails if anything is out of date
```

The script stops with an error if a Phase 1 file has changed, if the settings and the rulebook disagree, if an alert threshold in the spec differs from the settings, or if any KPI differs from the approved Phase 1 result.

## Approved Phase 1 files (SHA-256)

| File | SHA-256 |
|---|---|
| data/phase1/NABDH_Phase1_Workbook.xlsx | `46358e464c0e8e5200f59358606b5aad122a7642725fc56bedb5bf03f551d733` |
| data/phase1/nabdh_data_dictionary.csv | `95427fe26f90f7bc84e1a1367f07add1a40d2778d9c216a145427e2027391457` |
| data/phase1/nabdh_phase1_scripts.zip | `2c54fee5c4e68d8139c318392714ded6d6a0757156692ac6f1096516273fa3e9` |
| data/phase1/nabdh_referrals.csv | `ff3da3030258965281adbfb61c789495c6a75372bba391550c50728d64feed41` |
| data/phase1/nabdh_settings.json | `356ed01f424211c0ae49a22308e81e885b74a0f990fb75996bfc699ad01275ec` |
| scripts/build_workbook.py | `0d89661cf85ed0bd6e6ac1b390cec8036e853ed0e1cb518ce8740255ada297dd` |
| scripts/dictionary.json | `81b04794bcd9035f3aca98be5cd6ed6f5b105a013b448c21b432297bab60e9de` |
| scripts/engine.py | `a173148a8df720c34c4ec95a644b8362bc5d5b17d81b33ac8b77666e41a62a16` |
| scripts/generate.py | `e1e16ed02be70bfddf9864b4c32175f49da2bf85c6a58e885f3d1e41dd05d09b` |

## Headline values (reporting date 30 Nov 2026, from settings)

Total referrals 10,000 · Open backlog 645 · Overdue urgent referrals 40. All 12 KPIs are listed in `site/data/kpi_summary.json`.

## Project phases

0 Spec (approved) · 1 Dataset and workbook (approved) · **2 Design system and website (this branch)** · 3 Dashboard · 4 Alerts · 5 Integration · 6 Polish
