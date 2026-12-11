"""NABDH Phase 2 - build the website's data files from the approved Phase 1 files.

Nothing on the website is typed by hand: every number comes from the approved
referrals CSV and settings run through engine.py (the Phase 1 Python rulebook),
and every KPI, alert and methodology statement is copied word for word from the
approved specification snapshot (data/spec/nabdh_spec_snapshot.json).

The script stops with an error if:
  * any approved Phase 1 file has changed (SHA-256 checksum),
  * the settings JSON and engine.py disagree,
  * the Arabic KPI names in the spec and in build_workbook.py disagree,
  * an alert threshold in the spec wording differs from the settings,
  * any of the 12 KPI values differs from the approved Phase 1 results.

Usage (from the repository root):
  python scripts/build_site_data.py          write site/data/*.json and the generated page sections
  python scripts/build_site_data.py --check  verify only; fail if committed files are out of date
"""
import ast, csv, datetime as dt, hashlib, html, json, re, sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import engine as E  # noqa: E402  (the approved Phase 1 rulebook, unchanged)

P1 = ROOT / "data" / "phase1"
SITE = ROOT / "site"
SPEC_FILE = ROOT / "data" / "spec" / "nabdh_spec_snapshot.json"
CHECK = "--check" in sys.argv

# ---------------------------------------------------------------- 1. checksums
# Approved Phase 1 files, SHA-256 recorded from the project files on 11 Dec 2026.
APPROVED_SHA256 = {
    "data/phase1/NABDH_Phase1_Workbook.xlsx": "46358e464c0e8e5200f59358606b5aad122a7642725fc56bedb5bf03f551d733",
    "data/phase1/nabdh_data_dictionary.csv": "95427fe26f90f7bc84e1a1367f07add1a40d2778d9c216a145427e2027391457",
    "data/phase1/nabdh_phase1_scripts.zip": "2c54fee5c4e68d8139c318392714ded6d6a0757156692ac6f1096516273fa3e9",
    "data/phase1/nabdh_referrals.csv": "ff3da3030258965281adbfb61c789495c6a75372bba391550c50728d64feed41",
    "data/phase1/nabdh_settings.json": "356ed01f424211c0ae49a22308e81e885b74a0f990fb75996bfc699ad01275ec",
    "scripts/build_workbook.py": "0d89661cf85ed0bd6e6ac1b390cec8036e853ed0e1cb518ce8740255ada297dd",
    "scripts/dictionary.json": "81b04794bcd9035f3aca98be5cd6ed6f5b105a013b448c21b432297bab60e9de",
    "scripts/engine.py": "a173148a8df720c34c4ec95a644b8362bc5d5b17d81b33ac8b77666e41a62a16",
    "scripts/generate.py": "e1e16ed02be70bfddf9864b4c32175f49da2bf85c6a58e885f3d1e41dd05d09b",
    # byte-identical copies served by the website
    "site/downloads/nabdh_referrals.csv": "ff3da3030258965281adbfb61c789495c6a75372bba391550c50728d64feed41",
    "site/downloads/NABDH_Phase1_Workbook.xlsx": "46358e464c0e8e5200f59358606b5aad122a7642725fc56bedb5bf03f551d733",
    "site/data/nabdh_settings.json": "356ed01f424211c0ae49a22308e81e885b74a0f990fb75996bfc699ad01275ec",
}
# Approved after Phase 1 (11 Dec 2026): Arabic KPI explanations, revision 2. Checksum added once the file was saved.
APPROVED_SHA256["data/spec/arabic_kpi_explanations_rev2.json"] = "7bb420f91e006fd67d2aee9760d4adbfaa7abd55ff278a6bd83c43aef2a312da"

# Approved KPI results: Phase 1 validation report, "KPI results" table (11 Dec 2026),
# default period 1 Dec 2025 - 30 Nov 2026, compared after rounding to 1 decimal.
APPROVED_KPIS = {1: 10000, 2: 94.0, 3: 6.0, 4: 1, 5: 17, 6: 42, 7: 68.6, 8: 645, 9: 40, 10: 79.0, 11: 5.6, 12: 4.1}
HEADLINE = [1, 8, 9]  # Home page tiles, per the approved Phase 2 plan

errors = []


def fail(msg):
    errors.append(msg)
    print("FAIL:", msg)


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


checksums = {}
for rel, want in APPROVED_SHA256.items():
    got = sha256(ROOT / rel)
    checksums[rel] = got
    if got != want:
        fail(f"{rel} checksum {got} differs from approved {want}")
print(f"Checksums: {len(APPROVED_SHA256) - len(errors)} of {len(APPROVED_SHA256)} match the approved Phase 1 files")

# ---------------------------------------------------------------- 2. settings
settings_doc = json.loads((P1 / "nabdh_settings.json").read_text(encoding="utf-8"))
ST = settings_doc["settings"]
for k, v, unit, desc in E.SETTINGS:
    if k in ("period_start", "period_end"):
        continue  # expressions, derived from reporting_date in both places
    j = ST[k]
    jv = dt.date.fromisoformat(j) if unit == "date" else j
    if jv != v:
        fail(f"setting {k}: settings JSON {j!r} vs engine.py {v!r}")
    if settings_doc["descriptions"][k] != desc:
        fail(f"setting {k}: description differs between settings JSON and engine.py")
R = dt.date.fromisoformat(ST["reporting_date"])
st = E.settings_values(R)

# ---------------------------------------------------------------- 3. data + rulebook
df = pd.read_csv(P1 / "nabdh_referrals.csv", dtype=str, keep_default_na=False)
for c in ["referral_date", "decision_date", "booking_date", "appointment_date", "closed_date"]:
    df[c] = [dt.date.fromisoformat(v) if v else None for v in df[c]]
for c in ["days_to_decision", "wait_days"]:
    df[c] = pd.array([int(v) if v else pd.NA for v in df[c]], dtype="Int64")
df["patient_age"] = df["patient_age"].astype(int)
x = E.enrich(df, st)
kp = E.kpis(x, R, st["period_start"], st["period_end"])
KP = {int(k.split()[0]): (k, v) for k, v in kp.items()}
for n, want in APPROVED_KPIS.items():
    got = KP[n][1]
    if got is None or round(float(got), 1) != float(want):
        fail(f"KPI {n} {KP[n][0]} = {got} differs from approved {want}")
quality = E.quality(df, dt.date.fromisoformat(ST["data_as_of_date"]))
for name, n, kind in quality:
    if kind.startswith("Integrity") and n != 0:
        fail(f"data-quality check '{name}' returned {n}, expected 0")

# ---------------------------------------------------------------- 4. spec snapshot
SPEC = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
BLOCKS = SPEC["blocks"]
SPEC_REF = f"{SPEC['document']} (approved {SPEC['approved']}, revision {SPEC['revision']})"


def find(kind, section, start=None, header0=None):
    """Return (index, block) for a spec block by section heading and its opening text or first header cell."""
    for i, b in enumerate(BLOCKS):
        if kind not in b or b.get("section") != section:
            continue
        if kind == "p" and b["p"].startswith(start):
            return i, b
        if kind == "table" and b["table"][0][0] == header0:
            return i, b
        if kind == "list" and b["list"][0].startswith(start):
            return i, b
    raise KeyError(f"spec block not found: {kind} / {section} / {start or header0}")


def src(section, i):
    return {"document": SPEC_REF, "section": section, "block": i}


def para(section, start):
    i, b = find("p", section, start)
    return {"text": b["p"], "source": src(section, i)}


def table(section, header0):
    i, b = find("table", section, header0=header0)
    return {"rows": b["table"], "source": src(section, i)}


def lst(section, start):
    i, b = find("list", section, start)
    return {"items": b["list"], "source": src(section, i)}


# KPI definitions -----------------------------------------------------------
kt = table("KPI definitions", "#")
hdr = kt["rows"][0]
assert hdr == ["#", "KPI", "المؤشر", "Formula", "Eligible referrals (denominator)", "Date window"], hdr
wb_src = (ROOT / "scripts" / "build_workbook.py").read_text(encoding="utf-8")
AR_WB = next(ast.literal_eval(n.value) for n in ast.walk(ast.parse(wb_src))
             if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "AR")
kpi_defs = []
for row in kt["rows"][1:]:
    n = int(row[0])
    if AR_WB[str(n)] != row[2]:
        fail(f"KPI {n} Arabic name differs: spec '{row[2]}' vs build_workbook.py '{AR_WB[str(n)]}'")
    engine_key = KP[n][0]
    if not engine_key.split(" ", 1)[1].startswith(row[1]):
        fail(f"KPI {n}: spec name '{row[1]}' does not line up with engine key '{engine_key}'")
    kpi_defs.append({"id": n, "name": row[1], "name_ar": row[2], "formula": row[3], "denominator": row[4],
                     "date_window": row[5], "engine_key": engine_key})

# Arabic KPI explanations (approved revision 2) --------------------------------
AR_FILE = ROOT / "data" / "spec" / "arabic_kpi_explanations_rev2.json"
AREX = json.loads(AR_FILE.read_text(encoding="utf-8"))
if [k["id"] for k in AREX["kpis"]] != list(range(1, 13)):
    fail("Arabic explanations must cover KPIs 1-12 in order")
for d, a in zip(kpi_defs, AREX["kpis"]):
    if (a["name"], a["name_ar"]) != (d["name"], d["name_ar"]):
        fail(f"KPI {d['id']}: Arabic explanation names {a['name']!r}/{a['name_ar']!r} differ from the spec")
    d["explanation_ar"] = {"measures": a["measures"], "calculation": a["calculation"], "meaning": a["meaning"],
                           "source": f"data/spec/arabic_kpi_explanations_rev2.json (approved {AREX['approved']})"}
# Targets quoted in the Arabic wording must equal the settings
_t = AREX["kpis"][6]["calculation"]
for word, key in [("عاجلة %d أيام", "target_urgent_days"), ("شبه عاجلة %d يوماً", "target_semi_urgent_days"), ("روتينية %d يوماً", "target_routine_days")]:
    if word % ST[key] not in _t:
        fail(f"KPI 7 Arabic wording does not state {key} = {ST[key]}")
if "(%d أيام)" % ST["target_urgent_days"] not in AREX["kpis"][8]["calculation"]:
    fail("KPI 9 Arabic wording does not state the urgent target from settings")

# Alert rules -----------------------------------------------------------------
at = table("Alert rules and recommendations", "#")
assert at["rows"][0] == ["#", "Alert", "Rule (when it fires)", "Severity", "Recommendation shown"], at["rows"][0]
ALERT_SETTINGS = {  # which settings each rule reads (engine.py / build_workbook.py)
    "A1": ["target_urgent_days"],
    "A2": ["target_urgent_days", "near_breach_days"],
    "A3": ["a3_warning_ratio", "a3_critical_ratio", "a3_window_days", "a3_min_appointments", "a3_min_priority_appointments"],
    "A4": ["a4_growth", "a4_min_increase", "a4_min_baseline"],
    "A5": ["a5_median_days", "a5_window_days", "a5_min_decisions"],
    "A6": ["a6_ratio", "a6_window_days", "a6_min_decisions", "a6_min_rejections"],
    "A7": ["a7_rate", "a7_window_days", "a7_min_appointments", "a7_min_noshows"],
}
# Each threshold must appear in the approved wording exactly as the settings hold it.
WORDING = {
    "A1": ["> 3"], "A3": ["> 1.5", "90 days", "at least 20", "> 2.0"],
    "A4": ["more than 20%", "at least 10", "at least 20"], "A5": ["> 2 days", "30 days", "at least 20"],
    "A6": ["> 2 ×", "90 days", "at least 30", "5 rejections"], "A7": ["> 15%", "30 days", "at least 30", "5 no-shows"],
}
EXPECT = {"A1": [ST["target_urgent_days"]],
          "A3": [ST["a3_warning_ratio"], ST["a3_window_days"], ST["a3_min_appointments"], ST["a3_critical_ratio"]],
          "A4": [ST["a4_growth"] * 100, ST["a4_min_increase"], ST["a4_min_baseline"]],
          "A5": [ST["a5_median_days"], ST["a5_window_days"], ST["a5_min_decisions"]],
          "A6": [ST["a6_ratio"], ST["a6_window_days"], ST["a6_min_decisions"], ST["a6_min_rejections"]],
          "A7": [ST["a7_rate"] * 100, ST["a7_window_days"], ST["a7_min_appointments"], ST["a7_min_noshows"]]}
alerts = []
for row in at["rows"][1:]:
    a = row[0]
    text = row[2] + " " + row[3]
    for phrase, val in zip(WORDING.get(a, []), EXPECT.get(a, [])):
        num = float(re.search(r"[\d.]+", phrase).group())
        if phrase not in text or abs(num - float(val)) > 1e-9:
            fail(f"{a}: spec wording '{phrase}' does not match setting value {val}")
    alerts.append({"id": a, "name": row[1], "rule": row[2], "severity": row[3], "recommendation": row[4],
                   "settings": {k: ST[k] for k in ALERT_SETTINGS[a]}})
mins = table("Alert rule details", "Alert")
boundaries = table("Alert rule details", "open_age_days on R")

# Data dictionary (approved Phase 1 CSV; must equal scripts/dictionary.json) ---
dd = list(csv.DictReader(open(P1 / "nabdh_data_dictionary.csv", encoding="utf-8-sig")))
dj = json.loads((ROOT / "scripts" / "dictionary.json").read_text(encoding="utf-8"))
if [dict(r) for r in dd] != [{k: str(v) for k, v in r.items()} for r in dj]:
    fail("nabdh_data_dictionary.csv and scripts/dictionary.json disagree")

# Generator seed (for the reproducibility statement)
gen_src = (ROOT / "scripts" / "generate.py").read_text(encoding="utf-8")
SEED = next(ast.literal_eval(n.value) for n in ast.walk(ast.parse(gen_src))
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "SEED")

# ---------------------------------------------------------------- 5. JSON outputs
def fmt(n, v):
    if v is None:
        return "n/a"
    key = KP[n][0]
    if "%" in key:
        return f"{v:.1f}%"
    if "(days)" in key:
        return f"{v:.0f} day" + ("" if round(v) == 1 else "s") if float(v).is_integer() else f"{v:.1f} days"
    return f"{int(v):,}"


GEN_NOTE = "Generated by scripts/build_site_data.py. Do not edit by hand."
kpi_summary = {
    "_note": GEN_NOTE + " Synthetic data only.",
    "reporting_date": ST["reporting_date"], "data_as_of_date": ST["data_as_of_date"],
    "period_start": st["period_start"].isoformat(), "period_end": st["period_end"].isoformat(),
    "source": {"data": "data/phase1/nabdh_referrals.csv", "settings": "data/phase1/nabdh_settings.json",
               "rulebook": "scripts/engine.py kpis()", "approved_values": "Phase 1 validation report, KPI results (11 Dec 2026)"},
    "headline": HEADLINE,
    "kpis": [{"id": n, "name": d["name"], "name_ar": d["name_ar"], "value": None if KP[n][1] is None else round(float(KP[n][1]), 6),
              "display": fmt(n, KP[n][1]), "approved": APPROVED_KPIS[n]} for n, d in zip(range(1, 13), kpi_defs)],
    "data_quality": [{"check": a, "result": b, "kind": c} for a, b, c in quality],
}
kpi_definitions = {
    "_note": GEN_NOTE, "source": SPEC_REF + ", section 'KPI definitions', KPI table (block %d)" % kt["source"]["block"],
    "arabic_names_cross_checked_with": "scripts/build_workbook.py (AR)",
    "terms": para("KPI definitions", "Terms used below."),
    "targets": para("KPI definitions", "Waiting-time targets"),
    "kpis": kpi_defs,
}
alert_rules = {
    "_note": GEN_NOTE, "source": SPEC_REF + ", section 'Alert rules and recommendations' (block %d)" % at["source"]["block"],
    "settings_source": "data/phase1/nabdh_settings.json",
    "alerts": alerts, "minimums": mins, "a1_a2_boundaries": boundaries,
    "responsible_use": para("Alert rules and recommendations", "Responsible use"),
}
data_dictionary = {"_note": GEN_NOTE, "source": "data/phase1/nabdh_data_dictionary.csv (identical to scripts/dictionary.json)",
                   "columns": dd}

OUT = {
    "site/data/kpi_summary.json": kpi_summary,
    "site/data/kpi_definitions.json": kpi_definitions,
    "site/data/alert_rules.json": alert_rules,
    "site/data/data_dictionary.json": data_dictionary,
}

# ---------------------------------------------------------------- 6. generated page sections
e = html.escape


def cite(s):
    return f'<p class="source">Source: {e(s["document"])}, section “{e(s["section"])}”.</p>'


def p_html(b, lead=None):
    t = b["text"]
    if lead and t.startswith(lead):
        return f"<p><strong>{e(lead)}</strong>{e(t[len(lead):])}</p>"
    return f"<p>{e(t)}</p>"


def table_html(rows, caption, cls="def-table", first_col_head=False):
    h = "".join(f'<th scope="col">{e(c)}</th>' for c in rows[0])
    body = ""
    for r in rows[1:]:
        cells = "".join((f'<th scope="row">{e(c)}</th>' if (j == 0 and first_col_head) else f"<td>{e(c)}</td>") for j, c in enumerate(r))
        body += f"<tr>{cells}</tr>"
    return (f'<div class="table-wrap" role="region" aria-label="{e(caption)}" tabindex="0"><table class="{cls}">'
            f"<caption>{e(caption)}</caption><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>")


def ar(t):
    return f'<span lang="ar" dir="rtl" class="ar">{e(t)}</span>'


def kpi_table():
    rows = ""
    for d in kpi_defs:
        rows += (f'<tr><td class="num">{d["id"]}</td><th scope="row">{e(d["name"])}<br>{ar(d["name_ar"])}</th>'
                 f'<td>{e(d["formula"])}</td><td>{e(d["denominator"])}</td><td>{e(d["date_window"])}</td></tr>')
    return ('<div class="table-wrap" role="region" aria-label="KPI definitions" tabindex="0"><table class="def-table">'
            "<caption>The 12 KPI definitions</caption><thead><tr><th scope=\"col\">#</th><th scope=\"col\">KPI</th>"
            "<th scope=\"col\">Formula</th><th scope=\"col\">Eligible referrals (denominator)</th><th scope=\"col\">Date window</th>"
            f"</tr></thead><tbody>{rows}</tbody></table></div>")


def arabic_explanations():
    terms = "".join(f"<li>{('<strong>' + e(t['term']) + ':</strong> ') if t['term'] else ''}{e(t['text'])}</li>" for t in AREX["terms"])
    cards = ""
    for d in kpi_defs:
        x = d["explanation_ar"]
        cards += (f'<article class="ar-card" lang="ar" dir="rtl"><h3><span class="num">{d["id"]}.</span> {e(d["name_ar"])}'
                  f'<span class="en" lang="en" dir="ltr">{e(d["name"])}</span></h3><dl>'
                  f'<dt>ماذا يقيس</dt><dd>{e(x["measures"])}</dd><dt>الحساب</dt><dd>{e(x["calculation"])}</dd>'
                  f'<dt>معناه تشغيلياً</dt><dd>{e(x["meaning"])}</dd></dl></article>')
    return (f'<div class="ar-terms" lang="ar" dir="rtl"><h3>مصطلحات مشتركة</h3><ul>{terms}</ul></div>'
            f'<div class="ar-grid">{cards}</div>'
            f'<p class="source">Source: {e(AREX["document"])}, revision {AREX["revision"]}, approved {AREX["approved"]}. '
            "Each explanation restates the approved formula, denominator and date window above; English definitions remain the reference.</p>")


SEV = {"Critical": "critical", "Warning": "warning", "Info": "info"}


def sev_badge(s):
    icon = {"critical": "!", "warning": "▲", "info": "i"}
    out = []
    for word, cls in SEV.items():
        if word in s:
            out.append(f'<span class="badge badge-{cls}"><span class="badge-icon" aria-hidden="true">{icon[cls]}</span>{word}</span>')
    return " ".join(out) + (f'<span class="badge-note">{e(s)}</span>' if s not in SEV else "")


def alert_table():
    rows = ""
    for a in alerts:
        rows += (f'<tr><td class="num">{e(a["id"])}</td><th scope="row">{e(a["name"])}</th><td>{e(a["rule"])}</td>'
                 f'<td>{sev_badge(a["severity"])}</td><td>{e(a["recommendation"])}</td></tr>')
    return ('<div class="table-wrap" role="region" aria-label="Alert rules" tabindex="0"><table class="def-table">'
            "<caption>Alert rules A1 to A7</caption><thead><tr><th scope=\"col\">#</th><th scope=\"col\">Alert</th>"
            "<th scope=\"col\">Rule (when it fires)</th><th scope=\"col\">Severity</th><th scope=\"col\">Recommendation shown</th>"
            f"</tr></thead><tbody>{rows}</tbody></table></div>")


def headline_tiles():
    out = []
    window = {d["id"]: d["date_window"] for d in kpi_defs}
    rd = dt.date.fromisoformat(ST["reporting_date"]).strftime("%-d %b %Y")
    for n in HEADLINE:
        d = kpi_defs[n - 1]
        note = (f"Point in time on {rd}" if window[n].startswith("Point in time")
                else f"Referrals dated {st['period_start'].strftime('%-d %b %Y')} to {rd}")
        out.append(f'<article class="kpi-tile" data-kpi="{n}"><p class="kpi-label">{e(d["name"])}</p>'
                   f'<p class="kpi-value">{e(fmt(n, KP[n][1]))}</p>{ar(d["name_ar"])}'
                   f'<p class="kpi-note">{e(note)}</p></article>')
    return "\n".join(out)


def dictionary_table():
    rows = [["Column", "Kind", "Type", "Example", "Description"]] + [[r["column"], r["kind"], r["type"], r["example"], r["description"]] for r in dd]
    return table_html(rows, "Data dictionary: every column, stored or calculated", first_col_head=True)


def quality_table():
    rows = [["Check", "Result", "Kind"]] + [[a, f"{b:,}", c] for a, b, c in quality]
    return table_html(rows, f"Data-quality checks on the data as-of date ({ST['data_as_of_date']})", first_col_head=True)


def settings_table():
    rows = [["Setting", "Value", "Description"]] + [[k, str(v), settings_doc["descriptions"][k]] for k, v in ST.items()]
    return table_html(rows, "Settings table (nabdh_settings.json)", first_col_head=True)


def downloads():
    items = []
    for rel, label in [("site/downloads/nabdh_referrals.csv", "Referrals dataset (CSV)"),
                       ("site/downloads/NABDH_Phase1_Workbook.xlsx", "Phase 1 workbook with formulas (Excel / Google Sheets)"),
                       ("site/data/nabdh_settings.json", "Settings table (JSON)")]:
        p = ROOT / rel
        size = p.stat().st_size
        sz = f"{size / 1_048_576:.1f} MB" if size > 100_000 else f"{size / 1024:.1f} KB"
        items.append(f'<li><a href="/{e(rel[5:])}" download>{e(label)}</a> <span class="meta">{sz} · SHA-256 '
                     f'<code class="hash">{checksums[rel]}</code></span></li>')
    return '<ul class="downloads">' + "".join(items) + "</ul>"


MS = "Synthetic dataset design"
methodology = {
    "dataset": p_html(para(MS, "The dataset holds")) + p_html(para(MS, "Because every step"))
    + f"<p>The generator (<code>scripts/generate.py</code>) uses a fixed random seed ({SEED}), so the same file can be rebuilt exactly.</p>"
    + cite(para(MS, "The dataset holds")["source"]),
    "targets": p_html(para("KPI definitions", "Waiting-time targets"), "Waiting-time targets (assumed for this project).")
    + cite(para("KPI definitions", "Waiting-time targets")["source"]),
    "terms": p_html(para("KPI definitions", "Terms used below."), "Terms used below."),
    "kpi-table": kpi_table() + p_html(para("KPI definitions", "The other filters"))
    + cite(kt["source"]) + '<p class="source">Arabic names cross-checked with the Phase 1 workbook script (scripts/build_workbook.py).</p>',
    "kpi-arabic": arabic_explanations(),
    "why": p_html(para("KPI definitions", "Why the median"), "Why the median, not the average.")
    + p_html(para("KPI definitions", "Why each KPI"), "Why each KPI has its own date window.")
    + cite(para("KPI definitions", "Why the median")["source"]),
    "backlog": p_html(para("KPI definitions", "Open backlog stages"), "Open backlog stages (مراحل الإحالات المفتوحة).")
    + table_html(table("KPI definitions", "Stage on reporting date S")["rows"], "Open backlog stages", first_col_head=True)
    + p_html(para("KPI definitions", "open_age_days")) + cite(table("KPI definitions", "Stage on reporting date S")["source"]),
    "identical": p_html(para("How Google Sheets and the website stay identical", "Both tools"))
    + '<ul class="plain">' + "".join(f"<li>{e(t)}</li>" for t in lst("How Google Sheets and the website stay identical", "One rulebook")["items"]) + "</ul>"
    + cite(lst("How Google Sheets and the website stay identical", "One rulebook")["source"]),
    "periods": p_html(para("Reporting date and rolling periods", "Every KPI"))
    + table_html(table("Reporting date and rolling periods", "Period")["rows"], "Rolling periods, all ending on the reporting date R", first_col_head=True)
    + cite(table("Reporting date and rolling periods", "Period")["source"]),
    "status-rule": p_html(para("Status on any reporting date", "A referral's status"))
    + '<ol class="steps-rule">' + "".join(f"<li>{e(t)}</li>" for t in lst("Status on any reporting date", "referral_date after R")["items"]) + "</ol>"
    + p_html(para("Status on any reporting date", "Step 4 is safe")) + cite(lst("Status on any reporting date", "referral_date after R")["source"]),
    "alerts": alert_table() + p_html(para("Alert rule details", "A1 and A2 boundaries"), "A1 and A2 boundaries (urgent target T = 3 days).")
    + table_html(boundaries["rows"], "A1 and A2 boundaries") + p_html(para("Alert rule details", "Booked inside target"))
    + p_html(para("Alert rule details", "A3, how waits"), "A3, how waits are compared to different targets.")
    + p_html(para("Alert rule details", "Minimum sample sizes"), "Minimum sample sizes.")
    + table_html(mins["rows"], "Minimum sample sizes", first_col_head=True)
    + '<ul class="plain">' + "".join(f"<li>{e(t)}</li>" for t in lst("Alert rule details", "Too small")["items"]) + "</ul>"
    + p_html(para("Alert rule details", "All thresholds")) + cite(at["source"]),
    "responsible": p_html(para("Alert rules and recommendations", "Responsible use"), "Responsible use (الاستخدام المسؤول).")
    + cite(para("Alert rules and recommendations", "Responsible use")["source"]),
    "patterns": p_html(para(MS, "Planted patterns."), "Planted patterns.")
    + '<ol class="plain">' + "".join(f"<li>{e(t)}</li>" for t in lst(MS, "Orthopedics at H-03")["items"]) + "</ol>"
    + cite(lst(MS, "Orthopedics at H-03")["source"]),
    "emergent": p_html(para(MS, "Emergent signal"), "Emergent signal (not planted).") + cite(para(MS, "Emergent signal")["source"]),
    "dictionary": dictionary_table() + '<p class="source">Source: data/phase1/nabdh_data_dictionary.csv (approved Phase 1 file).</p>',
    "quality": p_html(para(MS, "About 1% of optional")) + quality_table()
    + '<p class="source">Calculated by the Phase 1 rulebook (scripts/engine.py, quality()) from the approved referrals CSV.</p>',
    "settings": settings_table() + '<p class="source">Source: data/phase1/nabdh_settings.json (approved Phase 1 file, served unchanged).</p>',
    "downloads": downloads(),
}
home = {"kpi-headline": headline_tiles(),
        "kpi-asof": e(f"Synthetic data. Values calculated by the Phase 1 rulebook for the reporting date "
                      f"{dt.date.fromisoformat(ST['reporting_date']).strftime('%-d %b %Y')}, read from the settings file.")}

PAGES = {"site/methodology.html": methodology, "site/index.html": home}
MARK = re.compile(r"(<!-- BEGIN generated:([a-z0-9-]+) -->)(.*?)(<!-- END generated:\2 -->)", re.S)


def render(path, parts):
    src_html = (ROOT / path).read_text(encoding="utf-8")
    seen = set()

    def sub(m):
        seen.add(m.group(2))
        return m.group(1) + "\n" + parts[m.group(2)] + "\n" + m.group(4)
    out = MARK.sub(sub, src_html)
    missing = set(parts) - seen
    if missing:
        fail(f"{path}: no marker for {sorted(missing)}")
    return out


rendered = {p: render(p, parts) for p, parts in PAGES.items()}
json_text = {p: json.dumps(v, ensure_ascii=False, indent=1, default=str) + "\n" for p, v in OUT.items()}

if errors:
    print(f"\n{len(errors)} problem(s). Nothing written.")
    sys.exit(1)

stale = []
for p, t in list(json_text.items()) + list(rendered.items()):
    f = ROOT / p
    if CHECK:
        if not f.exists() or f.read_text(encoding="utf-8") != t:
            stale.append(p)
    else:
        f.write_text(t, encoding="utf-8")

print("\nApproved KPI values reproduced (reporting date %s):" % ST["reporting_date"])
for n in range(1, 13):
    print(f"  {n:>2} {KP[n][0]:<36} {fmt(n, KP[n][1]):>10}   approved {APPROVED_KPIS[n]}")
print("Integrity checks: all %d return 0" % sum(1 for q in quality if q[2].startswith("Integrity")))
if CHECK:
    if stale:
        print("Out of date (re-run without --check):", ", ".join(stale))
        sys.exit(1)
    print("All generated files are up to date.")
else:
    print("Wrote:", ", ".join(list(json_text) + list(rendered)))
