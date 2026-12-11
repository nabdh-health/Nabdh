# NABDH Phase 2: where every definition comes from

Nothing on the website is written by hand where a definition, formula, number, threshold or methodology statement is concerned. `scripts/build_site_data.py` copies them from the approved Phase 1 files and the approved specification, checks them against each other, and stops with an error if anything disagrees.

**Approved specification** means *NABDH product specification and MVP plan*, approved 11 Dec 2026, revision 36. Its text is saved word for word in `data/spec/nabdh_spec_snapshot.json`. Each generated page section ends with a "Source:" line naming the spec section it came from, and the JSON files record the spec block number.

## Generated JSON files (`site/data/`)

| File | Field | Exact source | Cross-check made by the build script |
|---|---|---|---|
| `kpi_definitions.json` | `name`, `name_ar`, `formula`, `denominator`, `date_window` for KPIs 1–12 | Spec, section "KPI definitions", KPI table | Arabic names must equal `AR` in `scripts/build_workbook.py`; each name must line up with its `engine.py` KPI key |
| `kpi_definitions.json` | `explanation_ar` (measures, calculation, meaning) for KPIs 1–12 | `data/spec/arabic_kpi_explanations_rev2.json`: Arabic explanations, revision 2, approved by the project owner on 11 Dec 2026 | SHA-256 checked; each KPI's English and Arabic names must equal the spec; the targets quoted in KPIs 7 and 9 must equal the settings |
| `kpi_definitions.json` | `terms` (reporting date S, period, decided, accepted) | Spec, "KPI definitions", paragraph "Terms used below." | – |
| `kpi_definitions.json` | `targets` (3 / 14 / 30 days, not MOH standards) | Spec, "KPI definitions", paragraph "Waiting-time targets" | Targets equal `nabdh_settings.json` and `engine.py` |
| `kpi_summary.json` | `value` for KPIs 1–12 | `engine.py` `kpis()` run on `data/phase1/nabdh_referrals.csv` | Must equal the approved results in the Phase 1 validation report (10,000 · 94.0% · 6.0% · 1 day · 17 days · 42 days · 68.6% · 645 · 40 · 79.0% · 5.6% · 4.1%) |
| `kpi_summary.json` | `reporting_date`, `data_as_of_date`, period | `data/phase1/nabdh_settings.json` (reporting date is stored only here) | Settings JSON must equal `engine.py` `SETTINGS` |
| `kpi_summary.json` | `data_quality` | `engine.py` `quality()` | All 12 integrity checks must return 0 |
| `alert_rules.json` | `name`, `rule`, `severity`, `recommendation` for A1–A7 | Spec, "Alert rules and recommendations", alert table | Every threshold, window and minimum in the wording must equal the settings value |
| `alert_rules.json` | `settings` per alert | `data/phase1/nabdh_settings.json` | – |
| `alert_rules.json` | `minimums`, `a1_a2_boundaries` | Spec, "Alert rule details", both tables | – |
| `alert_rules.json` | `responsible_use` | Spec, "Alert rules and recommendations", paragraph "Responsible use" | – |
| `data_dictionary.json` | every column | `data/phase1/nabdh_data_dictionary.csv` | Must equal `scripts/dictionary.json` |
| `nabdh_settings.json` | everything | Byte-identical copy of the approved file | SHA-256 checked |

## Generated page sections

| Page section | Exact source |
|---|---|
| Home: three KPI tiles (labels, Arabic names, values, date notes) | KPI table names; `engine.py` values; date window column; settings reporting date |
| Methodology: Dataset design | Spec, "Synthetic dataset design" (paragraphs "The dataset holds", "Because every step"); seed from `scripts/generate.py` `SEED` |
| Methodology: KPI definitions, terms, targets | Spec, "KPI definitions" |
| Methodology: KPI explanations in Arabic | `data/spec/arabic_kpi_explanations_rev2.json` (approved revision 2) |
| Methodology: Why medians and event dates | Spec, "KPI definitions" ("Why the median", "Why each KPI") |
| Methodology: Open backlog stages | Spec, "KPI definitions", backlog stage table and the open_age_days paragraph |
| Methodology: Rolling periods | Spec, "Reporting date and rolling periods" |
| Methodology: Five-step status rule | Spec, "Status on any reporting date" |
| Methodology: Google Sheets and website stay identical | Spec, "How Google Sheets and the website stay identical" |
| Methodology: Alert rules, boundaries, minimums | Spec, "Alert rules and recommendations" and "Alert rule details" |
| Methodology: Responsible use | Spec, "Alert rules and recommendations" |
| Methodology: Planted patterns, emergent signal | Spec, "Synthetic dataset design" |
| Methodology: Data dictionary | `data/phase1/nabdh_data_dictionary.csv` |
| Methodology: Data-quality checks | `engine.py` `quality()` |
| Methodology: Settings table | `data/phase1/nabdh_settings.json` |
| Methodology: Downloads | Files in `site/downloads/`, with SHA-256 |

## Hand-written text (not definitions)

These parts are descriptive copy, not definitions, and do not state any number, formula or threshold beyond what the spec says: the Home hero and "How it works" steps, the Platform feature descriptions (from the spec's MVP features and integration sections), the About page, the placeholder pages, the footer and the section headings.

The Platform mock-ups are drawings of the planned layout. They contain no numbers and are labelled "Design mock-up, not live data".

## Arabic KPI explanations

The approved Phase 1 files hold the Arabic KPI names only. The Arabic explanations were drafted afterwards, revised once, and approved by the project owner on 11 Dec 2026 (revision 2). They restate the approved formulas, denominators and date windows, and change none of them. The approved Arabic headings for KPIs 4 and 7 are kept unchanged in this phase.
