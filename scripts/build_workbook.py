import sys, json, datetime as dt, pandas as pd, numpy as np
from openpyxl import Workbook
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
import engine as E

df = pd.read_pickle(sys.argv[1]); OUT = sys.argv[2]
if len(sys.argv) > 3:  # optional: test another reporting date
    _R = dt.date.fromisoformat(sys.argv[3])
    E.SETTINGS = [(k, _R if k == "reporting_date" else v, u, d_) for k, v, u, d_ in E.SETTINGS]
N = len(df); LAST = N + 1
st = E.settings_values(); R = st["reporting_date"]; AS_OF = st["data_as_of_date"]
x = E.enrich(df, st)

FOREST = "1F3D2B"; SAGE = "DCE5DA"; LINEN = "F7F5EF"
HFONT = Font(bold=True, color="FFFFFF"); HFILL = PatternFill("solid", fgColor=FOREST)
TFONT = Font(bold=True, size=14, color=FOREST); SFILL = PatternFill("solid", fgColor=SAGE)
wb = Workbook()

def header(ws, row, labels, col=1):
    for i, l in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=l); c.font = HFONT; c.fill = HFILL
        c.alignment = Alignment(wrap_text=True, vertical="center")

def title(ws, text, sub=None):
    ws["A1"] = text; ws["A1"].font = TFONT
    if sub: ws["A2"] = sub; ws["A2"].font = Font(italic=True, color="555555")

def widths(ws, w):
    for i, v in enumerate(w, 1): ws.column_dimensions[get_column_letter(i)].width = v

# ---------------- Settings ----------------
ws = wb.active; ws.title = "Settings"
header(ws, 1, ["setting", "value", "unit", "description"])
CELL = {}
for i, (k, v, u, desc) in enumerate(E.SETTINGS, start=2):
    ws.cell(row=i, column=1, value=k); c = ws.cell(row=i, column=2, value=v)
    ws.cell(row=i, column=3, value=u); ws.cell(row=i, column=4, value=desc)
    if u == "date": c.number_format = "yyyy-mm-dd"
    CELL[k] = f"Settings!$B${i}"
widths(ws, [30, 14, 8, 80])
ws.freeze_panes = "A2"
Rc = CELL["reporting_date"]

# ---------------- Referrals ----------------
wr = wb.create_sheet("Referrals")
RAW = list(df.columns)
HELP = ["target_days", "status_on_reporting_date", "open_stage", "is_open", "open_age_days", "seen_in_period",
        "wait_if_seen_in_period", "wait_ratio_if_seen_in_period", "within_target_if_seen", "decided_in_period",
        "days_to_decision_if_decided", "referred_in_period", "is_overdue_urgent", "is_near_breach_urgent", "wait_ratio"]
header(wr, 1, RAW + HELP)
col = {n: get_column_letter(i + 1) for i, n in enumerate(RAW + HELP)}
assert col["referral_date"] == "L" and col["wait_days"] == "U" and col["wait_ratio"] == "AJ"
DATECOLS = {"referral_date", "decision_date", "booking_date", "appointment_date", "closed_date"}
S_ = lambda k: CELL[k]
ps, pe, NB = S_("period_start"), S_("period_end"), S_("near_breach_days")
for r_i, rec in enumerate(df.itertuples(index=False), start=2):
    for j, n in enumerate(RAW, start=1):
        v = getattr(rec, n)
        if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NA or v == "": v = None
        elif isinstance(v, (np.integer,)): v = int(v)
        c = wr.cell(row=r_i, column=j, value=v)
        if n in DATECOLS: c.number_format = "yyyy-mm-dd"
    r = r_i
    F = {
     "target_days": f'=IF(J{r}="Urgent",{S_("target_urgent_days")},IF(J{r}="Semi-urgent",{S_("target_semi_urgent_days")},{S_("target_routine_days")}))',
     "status_on_reporting_date": f'=IF(L{r}>{Rc},"Not yet referred",IF(AND(Q{r}<>"",Q{r}<={Rc}),R{r},IF(AND(O{r}<>"",O{r}<={Rc}),"Scheduled",IF(AND(M{r}<>"",M{r}<={Rc}),"Accepted","Pending review"))))',
     "open_stage": f'=IF(W{r}="Pending review","Awaiting review",IF(W{r}="Accepted","Accepted, awaiting appointment",IF(W{r}="Scheduled","Scheduled, awaiting date",IF(W{r}="Not yet referred","Not yet referred","Closed"))))',
     "is_open": f'=IF(OR(W{r}="Pending review",W{r}="Accepted",W{r}="Scheduled"),1,0)',
     "open_age_days": f'=IF(Y{r}=1,{Rc}-L{r},"")',
     "seen_in_period": f'=IF(OR(W{r}="Completed",W{r}="No-show"),IF(AND(P{r}>={ps},P{r}<=MIN({pe},{Rc})),1,0),0)',
     "wait_if_seen_in_period": f'=IF(AA{r}=1,U{r},"")',
     "wait_ratio_if_seen_in_period": f'=IF(AA{r}=1,U{r}/V{r},"")',
     "within_target_if_seen": f'=IF(AA{r}=1,IF(U{r}<=V{r},1,0),"")',
     "decided_in_period": f'=IF(M{r}="",0,IF(AND(M{r}>={ps},M{r}<=MIN({pe},{Rc})),1,0))',
     "days_to_decision_if_decided": f'=IF(AE{r}=1,T{r},"")',
     "referred_in_period": f'=IF(AND(L{r}>={ps},L{r}<=MIN({pe},{Rc})),1,0)',
     "is_overdue_urgent": f'=IF(AND(Y{r}=1,J{r}="Urgent"),IF(Z{r}>V{r},1,0),0)',
     "is_near_breach_urgent": f'=IF(AND(Y{r}=1,J{r}="Urgent"),IF(Z{r}<=V{r},IF(OR(AND(O{r}<>"",O{r}<={Rc},U{r}>V{r}),AND(Z{r}>=V{r}-{NB},NOT(AND(O{r}<>"",O{r}<={Rc},U{r}<=V{r})))),1,0),0),0)',
     "wait_ratio": f'=IF(U{r}="","",U{r}/V{r})',
    }
    for n in HELP: wr[f"{col[n]}{r}"] = F[n]
wr.freeze_panes = "B2"
widths(wr, [16, 10, 6, 16, 8, 9, 13, 10, 22, 12, 34, 12, 12, 10, 12, 12, 12, 15, 28, 8, 8] + [11] * len(HELP))

def rng_(n): return f"Referrals!${col[n]}$2:${col[n]}${LAST}"
L_, M_, N_, O_, P_, Q_, T_, U_, V_, W_, Y_, AH_, AJ_ = [rng_(n) for n in ["referral_date", "decision_date", "decision_outcome", "booking_date", "appointment_date", "closed_date", "days_to_decision", "wait_days", "target_days", "status_on_reporting_date", "is_open", "is_overdue_urgent", "wait_ratio"]]
H_, I_, J_, F_, G_, Rs_, X_ = [rng_(n) for n in ["receiving_hospital", "specialty", "priority", "region", "referring_facility", "status", "open_stage"]]
SEEN = f'(({W_}="Completed")+({W_}="No-show"))'

def match(r, a, b):
    return f'=IF(AND(ISNUMBER({a}{r}),ISNUMBER({b}{r})),IF(ABS({a}{r}-{b}{r})<0.000001,"Match","MISMATCH"),IF({a}{r}&""={b}{r}&"","Match","MISMATCH"))'

def num(v):
    if v is None: return ""
    if isinstance(v, (np.floating, float)): return float(v)
    if isinstance(v, (np.integer, int)): return int(v)
    return v

def arr(ws, ref, f): ws[ref] = ArrayFormula(ref, f)

MATCH_CELLS = []  # (sheet, column range) to summarise

# ---------------- KPIs ----------------
wk = wb.create_sheet("KPIs")
title(wk, "NABDH KPIs - default period, all referrals", "Uses the helper columns in Referrals and the period in Settings. Synthetic data only.")
header(wk, 4, ["KPI", "Arabic", "Google Sheets value", "Expected (Python rulebook)", "Check"])
AR = {"1": "إجمالي الإحالات", "2": "معدل قبول الإحالات", "3": "معدل رفض الإحالات", "4": "الوسيط لزمن البت في الإحالة",
      "5": "الوسيط لمدة الانتظار", "6": "المئين التسعون لمدة الانتظار", "7": "نسبة المواعيد ضمن المدة المستهدفة",
      "8": "الإحالات المفتوحة", "9": "الإحالات العاجلة المتأخرة", "10": "معدل إكمال الإحالات", "11": "معدل عدم الحضور", "12": "معدل الإلغاء"}
H = lambda n: rng_(n)
kf = {
 "1 Total referrals": f'=SUM({H("referred_in_period")})',
 "2 Acceptance rate %": f'=COUNTIFS({H("decided_in_period")},1,{N_},"Accepted")/SUM({H("decided_in_period")})*100',
 "3 Rejection rate %": f'=COUNTIFS({H("decided_in_period")},1,{N_},"Rejected")/SUM({H("decided_in_period")})*100',
 "4 Median time to decision (days)": f'=MEDIAN({H("days_to_decision_if_decided")})',
 "5 Median waiting time (days)": f'=MEDIAN({H("wait_if_seen_in_period")})',
 "6 90th-percentile wait (days)": f'=PERCENTILE({H("wait_if_seen_in_period")},0.9)',
 "7 % seen within target": f'=SUM({H("within_target_if_seen")})/SUM({H("seen_in_period")})*100',
 "8 Open backlog": f'=SUM({Y_})',
 "9 Overdue urgent referrals": f'=SUM({AH_})',
 "10 Completion rate %": f'=COUNTIFS({H("referred_in_period")},1,{W_},"Completed")/SUM({H("referred_in_period")})*100',
 "11 No-show rate %": f'=COUNTIFS({H("seen_in_period")},1,{W_},"No-show")/SUM({H("seen_in_period")})*100',
 "12 Cancellation rate %": f'=COUNTIFS({H("referred_in_period")},1,{W_},"Cancelled")/SUM({H("referred_in_period")})*100',
}
exp = E.kpis(x, R, st["period_start"], st["period_end"])
r = 5
for k, f in kf.items():
    wk[f"A{r}"] = k; wk[f"B{r}"] = AR[k.split()[0]]; wk[f"C{r}"] = f; wk[f"D{r}"] = num(exp[k]); wk[f"E{r}"] = match(r, "C", "D")
    wk[f"C{r}"].number_format = wk[f"D{r}"].number_format = "0.0"; r += 1
r += 1; wk[f"A{r}"] = "Breakdowns"; wk[f"A{r}"].font = Font(bold=True); r += 1
for p in ["Urgent", "Semi-urgent", "Routine"]:
    m = x.priority == p
    seen = m & x.seen & E.between(x.appointment_date, st["period_start"], R)
    e = 100 * (seen & (x.wait_days.astype(float) <= x.target_days)).sum() / seen.sum()
    wk[f"A{r}"] = f"7 % seen within target - {p}"
    wk[f"C{r}"] = f'=COUNTIFS({J_},"{p}",{H("within_target_if_seen")},1)/COUNTIFS({J_},"{p}",{H("seen_in_period")},1)*100'
    wk[f"D{r}"] = float(e); wk[f"E{r}"] = match(r, "C", "D"); wk[f"C{r}"].number_format = wk[f"D{r}"].number_format = "0.0"; r += 1
for stg in ["Awaiting review", "Accepted, awaiting appointment", "Scheduled, awaiting date"]:
    wk[f"A{r}"] = f"8 Open backlog - {stg}"; wk[f"C{r}"] = f'=COUNTIF({X_},"{stg}")'
    wk[f"D{r}"] = int((x.open_stage == stg).sum()); wk[f"E{r}"] = match(r, "C", "D"); r += 1
wk[f"A{r}"] = "A2 Near-breach urgent referrals"; wk[f"C{r}"] = f'=SUM({H("is_near_breach_urgent")})'
wk[f"D{r}"] = int(x.is_near_breach_urgent.sum()); wk[f"E{r}"] = match(r, "C", "D"); r += 1
MATCH_CELLS.append(("KPIs", f"E5:E{r-1}"))
widths(wk, [44, 34, 20, 24, 10])

# ---------------- KPI_Check ----------------
wc = wb.create_sheet("KPI_Check")
title(wc, "KPI reconciliation - 12 KPIs x 4 filter combinations", "Independent array formulas on the raw columns. Every row must say Match.")
header(wc, 4, ["Combination", "Period start", "Effective period end"])
combos = [("Full year (default period)", f"={S_('period_start')}", f"=MIN({S_('period_end')},{Rc})", None, st["period_start"], R),
          ("Urgent only", f"={S_('period_start')}", f"=MIN({S_('period_end')},{Rc})", ("J", "Urgent"), st["period_start"], R),
          ("Orthopedics at H-03", f"={S_('period_start')}", f"=MIN({S_('period_end')},{Rc})", ("IH", None), st["period_start"], R),
          ("Riyadh, Jul-Aug 2026", "=DATE(2026,7,1)", f"=MIN(DATE(2026,8,31),{Rc})", ("F", "Riyadh"), dt.date(2026, 7, 1), dt.date(2026, 8, 31))]
for i, (nm, s0, e0, *_rest) in enumerate(combos):
    rr = 5 + i; wc[f"A{rr}"] = nm; wc[f"B{rr}"] = s0; wc[f"C{rr}"] = e0
    wc[f"B{rr}"].number_format = wc[f"C{rr}"].number_format = "yyyy-mm-dd"
header(wc, 10, ["Combination", "KPI", "Google Sheets value", "Expected (Python rulebook)", "Check"])
r = 11
for i, (nm, s0, e0, filt, ds, de) in enumerate(combos):
    s, e = f"$B${5+i}", f"$C${5+i}"
    if filt is None: mask = f'({rng_("referral_id")}<>"")'; pm = None
    elif filt[0] == "J": mask = f'({J_}="Urgent")'; pm = x.priority == "Urgent"
    elif filt[0] == "F": mask = f'({F_}="Riyadh")'; pm = x.region == "Riyadh"
    else: mask = f'({I_}="Orthopedics")*({H_}="H-03")'; pm = (x.specialty == "Orthopedics") & (x.receiving_hospital == "H-03")
    REF = f"{mask}*({L_}>={s})*({L_}<={e})"
    DEC = f'{mask}*({M_}<>"")*({M_}>={s})*({M_}<={e})'
    SN = f"{mask}*{SEEN}*({P_}>={s})*({P_}<={e})"
    fs = {
     "1 Total referrals": f"=SUMPRODUCT({REF})",
     "2 Acceptance rate %": f'=SUMPRODUCT({DEC}*({N_}="Accepted"))/SUMPRODUCT({DEC})*100',
     "3 Rejection rate %": f'=SUMPRODUCT({DEC}*({N_}="Rejected"))/SUMPRODUCT({DEC})*100',
     "4 Median time to decision (days)": ("A", f"=MEDIAN(IF({DEC},{T_}))"),
     "5 Median waiting time (days)": ("A", f"=MEDIAN(IF({SN},{U_}))"),
     "6 90th-percentile wait (days)": ("A", f"=PERCENTILE(IF({SN},{U_}),0.9)"),
     "7 % seen within target": f"=SUMPRODUCT({SN}*({U_}<={V_}))/SUMPRODUCT({SN})*100",
     "8 Open backlog": f"=SUMPRODUCT({mask}*{Y_})",
     "9 Overdue urgent referrals": f"=SUMPRODUCT({mask}*{AH_})",
     "10 Completion rate %": f'=SUMPRODUCT({REF}*({W_}="Completed"))/SUMPRODUCT({REF})*100',
     "11 No-show rate %": f'=SUMPRODUCT({SN}*({W_}="No-show"))/SUMPRODUCT({SN})*100',
     "12 Cancellation rate %": f'=SUMPRODUCT({REF}*({W_}="Cancelled"))/SUMPRODUCT({REF})*100',
    }
    ex = E.kpis(x, R, ds, de, pm)
    for k, f in fs.items():
        wc[f"A{r}"] = nm; wc[f"B{r}"] = k
        if isinstance(f, tuple): arr(wc, f"C{r}", f[1])
        else: wc[f"C{r}"] = f
        wc[f"D{r}"] = num(ex[k]); wc[f"E{r}"] = match(r, "C", "D")
        wc[f"C{r}"].number_format = wc[f"D{r}"].number_format = "0.0"; r += 1
MATCH_CELLS.append(("KPI_Check", f"E11:E{r-1}"))
widths(wc, [28, 36, 20, 24, 10])

# ---------------- Alerts ----------------
wa = wb.create_sheet("Alerts")
title(wa, "NABDH alert evaluation on the reporting date", "Suggested actions are for human review. Thresholds, windows and minimums come from Settings.")
wa["A4"] = "Reporting date"; wa["B4"] = f"={Rc}"
wa["A5"] = "A3 window start"; wa["B5"] = f"={Rc}-{S_('a3_window_days')}+1"
wa["A6"] = "A4 baseline date"; wa["B6"] = f"=EOMONTH({Rc},-1)"
wa["A7"] = "A5 / A7 window start"; wa["B7"] = f"={Rc}-{S_('a5_window_days')}+1"
wa["A8"] = "A6 window start"; wa["B8"] = f"={Rc}-{S_('a6_window_days')}+1"
wa["C7"] = f"={Rc}-{S_('a7_window_days')}+1"; wa["D7"] = "A7 window start (own setting)"
for c in ["B4", "B5", "B6", "B7", "B8", "C7"]: wa[c].number_format = "yyyy-mm-dd"
r = 10
wa[f"A{r}"] = "A1 and A2 - urgent referrals"; wa[f"A{r}"].font = Font(bold=True); r += 1
header(wa, r, ["Alert", "Google Sheets count", "Expected", "Check", "How to list them"]); r += 1
a12 = r
for nm, colname, ev in [("A1 Overdue urgent (Critical)", "is_overdue_urgent", int(x.is_overdue_urgent.sum())),
                        ("A2 Near breach urgent (Warning)", "is_near_breach_urgent", int(x.is_near_breach_urgent.sum()))]:
    wa[f"A{r}"] = nm; wa[f"B{r}"] = f"=SUM({rng_(colname)})"; wa[f"C{r}"] = ev; wa[f"D{r}"] = match(r, "B", "C")
    wa[f"E{r}"] = f"Filter Referrals column {col[colname]} ({colname}) = 1"; r += 1
MATCH_CELLS.append(("Alerts", f"D{a12}:D{r-1}"))

# A3
r += 1; wa[f"A{r}"] = "A3 Specialty bottleneck - priority-adjusted median wait ratio, last 90 days"; wa[f"A{r}"].font = Font(bold=True); r += 1
header(wa, r, ["Hospital", "Specialty", "n (all priorities)", "Median wait ratio", "Urgent n", "Urgent median wait (days)",
               "Semi-urgent n", "Semi-urgent median wait (days)", "Routine n", "Routine median wait (days)",
               "Result", "Expected result", "Expected ratio", "Check result", "Check ratio"]); r += 1
a3s = r; A3RES = {}
def a3_row(ws, r, h, s, Rref, w0ref, sts, xx, status_col):
    SEEN_ = f'(({status_col}="Completed")+({status_col}="No-show"))'
    base = f'({H_}="{h}")*({I_}="{s}")*{SEEN_}*({P_}>={w0ref})*({P_}<={Rref})'
    ws[f"A{r}"] = h; ws[f"B{r}"] = s
    ws[f"C{r}"] = f"=SUMPRODUCT({base})"
    arr(ws, f"D{r}", f'=IF(C{r}<{S_("a3_min_appointments")},"",MEDIAN(IF({base},{AJ_})))')
    for (pn, nc, mc) in [("Urgent", "E", "F"), ("Semi-urgent", "G", "H"), ("Routine", "I", "J")]:
        ws[f"{nc}{r}"] = f'=SUMPRODUCT({base}*({J_}="{pn}"))'
        arr(ws, f"{mc}{r}", f'=IF({nc}{r}>={S_("a3_min_priority_appointments")},MEDIAN(IF({base}*({J_}="{pn}"),{U_})),"fewer than "&{S_("a3_min_priority_appointments")})')
    ws[f"K{r}"] = f'=IF(C{r}<{S_("a3_min_appointments")},"Not evaluated: fewer than "&{S_("a3_min_appointments")}&" appointments",IF(D{r}>{S_("a3_critical_ratio")},"Critical",IF(D{r}>{S_("a3_warning_ratio")},"Warning","No alert")))'
    a = E.a3(xx, sts, h, s)
    ws[f"L{r}"] = a["result"]; ws[f"M{r}"] = num(a["ratio"])
    ws[f"N{r}"] = match(r, "K", "L"); ws[f"O{r}"] = match(r, "D", "M")
    ws[f"D{r}"].number_format = ws[f"M{r}"].number_format = "0.00"
    if a["result"] in ("Warning", "Critical"):
        for c in "ABCDK": ws[f"{c}{r}"].fill = PatternFill("solid", fgColor="F3D9D1")
    return a
for h in sorted(df.receiving_hospital.unique()):
    for s in sorted(df.specialty.unique()):
        A3RES[(h, s)] = a3_row(wa, r, h, s, "$B$4", "$B$5", st, x, W_); r += 1
MATCH_CELLS.append(("Alerts", f"N{a3s}:O{r-1}"))

# A4
r += 1; wa[f"A{r}"] = "A4 Growing backlog - open referrals now vs end of previous month"; wa[f"A{r}"].font = Font(bold=True); r += 1
header(wa, r, ["Specialty", "Open on reporting date", "Open on baseline date", "Change", "Result", "Expected result", "Check"]); r += 1
a4s = r; A4RES = {}
for s in sorted(df.specialty.unique()):
    wa[f"A{r}"] = s
    wa[f"B{r}"] = f'=SUMPRODUCT(({I_}="{s}")*{Y_})'
    wa[f"C{r}"] = f'=SUMPRODUCT(({I_}="{s}")*({L_}<=$B$6)*((({Q_}="")+({Q_}>$B$6))>0))'
    wa[f"D{r}"] = f"=B{r}-C{r}"
    wa[f"E{r}"] = (f'=IF($B$6<{S_("data_start_date")},"Not evaluated: no baseline period in the data",IF(C{r}<{S_("a4_min_baseline")},"Not evaluated: baseline below "&{S_("a4_min_baseline")},'
                   f'IF(AND((B{r}-C{r})/C{r}>{S_("a4_growth")},B{r}-C{r}>={S_("a4_min_increase")}),"Warning","No alert")))')
    a = E.a4(x, st, s, st["data_start_date"]); A4RES[s] = a
    wa[f"F{r}"] = a["result"]; wa[f"G{r}"] = match(r, "E", "F"); r += 1
MATCH_CELLS.append(("Alerts", f"G{a4s}:G{r-1}"))

# A5
r += 1; wa[f"A{r}"] = "A5 Slow triage - median days to decision, last 30 days"; wa[f"A{r}"].font = Font(bold=True); r += 1
header(wa, r, ["Hospital", "Decisions (n)", "Median days to decision", "Result", "Expected result", "Check"]); r += 1
a5s = r
for h in sorted(df.receiving_hospital.unique()):
    base = f'({H_}="{h}")*({M_}<>"")*({M_}>=$B$7)*({M_}<={Rc})'
    wa[f"A{r}"] = h; wa[f"B{r}"] = f"=SUMPRODUCT({base})"
    arr(wa, f"C{r}", f'=IFERROR(MEDIAN(IF({base},{T_})),"")')
    wa[f"D{r}"] = f'=IF(B{r}<{S_("a5_min_decisions")},"Not evaluated: fewer than "&{S_("a5_min_decisions")}&" decisions",IF(C{r}>{S_("a5_median_days")},"Warning","No alert"))'
    wa[f"E{r}"] = E.a5(x, st, h)["result"]; wa[f"F{r}"] = match(r, "D", "E"); r += 1
MATCH_CELLS.append(("Alerts", f"F{a5s}:F{r-1}"))

# A6
r += 1; wa[f"A{r}"] = "A6 Referral quality - clinic rejection rate vs network, last 90 days"; wa[f"A{r}"].font = Font(bold=True); r += 1
NET = f'({M_}<>"")*({M_}>=$B$8)*({M_}<={Rc})'
wa[f"A{r}"] = "Network decisions"; wa[f"B{r}"] = f"=SUMPRODUCT({NET})"; netn = f"$B${r}"; r += 1
wa[f"A{r}"] = "Network rejection rate"; wa[f"B{r}"] = f'=IF({netn}=0,0,SUMPRODUCT({NET}*({N_}="Rejected"))/{netn})'; netr = f"$B${r}"; wa[f"B{r}"].number_format = "0.0%"; r += 1
header(wa, r, ["Clinic", "Decisions (n)", "Rejections", "Rejection rate", "Result", "Expected result", "Check"]); r += 1
a6s = r
for c_ in sorted(df.referring_facility.unique()):
    base = f'({G_}="{c_}")*{NET}'
    wa[f"A{r}"] = c_; wa[f"B{r}"] = f"=SUMPRODUCT({base})"; wa[f"C{r}"] = f'=SUMPRODUCT({base}*({N_}="Rejected"))'
    wa[f"D{r}"] = f'=IF(B{r}=0,"",C{r}/B{r})'; wa[f"D{r}"].number_format = "0.0%"
    wa[f"E{r}"] = (f'=IF(B{r}<{S_("a6_min_decisions")},"Not evaluated: fewer than "&{S_("a6_min_decisions")}&" decisions",IF({netr}=0,"Not evaluated: network baseline is zero",'
                   f'IF(C{r}<{S_("a6_min_rejections")},"No alert: fewer than "&{S_("a6_min_rejections")}&" rejections",IF(D{r}>{S_("a6_ratio")}*{netr},"Info alert","No alert"))))')
    wa[f"F{r}"] = E.a6(x, st, c_)["result"]; wa[f"G{r}"] = match(r, "E", "F"); r += 1
MATCH_CELLS.append(("Alerts", f"G{a6s}:G{r-1}"))

# A7
r += 1; wa[f"A{r}"] = "A7 No-show spike - by specialty, last 30 days"; wa[f"A{r}"].font = Font(bold=True); r += 1
header(wa, r, ["Specialty", "Appointments due (n)", "No-shows", "No-show rate", "Result", "Expected result", "Check"]); r += 1
a7s = r
for s in sorted(df.specialty.unique()):
    base = f'({I_}="{s}")*{SEEN}*({P_}>=$C$7)*({P_}<={Rc})'
    wa[f"A{r}"] = s; wa[f"B{r}"] = f"=SUMPRODUCT({base})"; wa[f"C{r}"] = f'=SUMPRODUCT({base}*({W_}="No-show"))'
    wa[f"D{r}"] = f'=IF(B{r}=0,"",C{r}/B{r})'; wa[f"D{r}"].number_format = "0.0%"
    wa[f"E{r}"] = (f'=IF(B{r}<{S_("a7_min_appointments")},"Not evaluated: fewer than "&{S_("a7_min_appointments")}&" appointments",'
                   f'IF(C{r}<{S_("a7_min_noshows")},"No alert: fewer than "&{S_("a7_min_noshows")}&" no-shows",IF(D{r}>{S_("a7_rate")},"Info alert","No alert")))')
    wa[f"F{r}"] = E.a7(x, st, s)["result"]; wa[f"G{r}"] = match(r, "E", "F"); r += 1
MATCH_CELLS.append(("Alerts", f"G{a7s}:G{r-1}"))
widths(wa, [30, 22, 16, 14, 30, 16, 12, 16, 10, 16, 36, 36, 12, 12, 12])

# ---------------- Pattern evidence ----------------
wp = wb.create_sheet("Pattern_Evidence")
title(wp, "Evidence that the four planted patterns are detectable", "Each block shows the measure, the expected value from the Python rulebook, and a check.")
r = 4
wp[f"A{r}"] = "Pattern 1 - Orthopedics at H-03: capacity bottleneck (A3, reporting date from Settings)"; wp[f"A{r}"].font = Font(bold=True); r += 1
wp[f"B{r}"] = f"={Rc}"; wp[f"A{r}"] = "Reporting date"; wp[f"B{r}"].number_format = "yyyy-mm-dd"; p1R = f"$B${r}"; r += 1
wp[f"A{r}"] = "Window start"; wp[f"B{r}"] = f"={p1R}-{S_('a3_window_days')}+1"; wp[f"B{r}"].number_format = "yyyy-mm-dd"; p1w = f"$B${r}"; r += 1
header(wp, r, ["Hospital", "Specialty", "n", "Median wait ratio", "Urgent n", "Urgent median", "Semi-urgent n", "Semi-urgent median",
               "Routine n", "Routine median", "Result", "Expected result", "Expected ratio", "Check result", "Check ratio"]); r += 1
p1s = r
for h in sorted(df.receiving_hospital.unique()):
    a3_row(wp, r, h, "Orthopedics", p1R, p1w, st, x, W_); r += 1
MATCH_CELLS.append(("Pattern_Evidence", f"N{p1s}:O{r-1}"))

r += 1
wp[f"A{r}"] = "Pattern 2 - Ophthalmology summer gap: median wait ratio by referral month (appointments held by the reporting date)"; wp[f"A{r}"].font = Font(bold=True); r += 1
header(wp, r, ["Referral month", "Ophthalmology n", "Ophthalmology median ratio", "Other specialties median ratio", "Expected ophthalmology ratio", "Expected other ratio", "Check ophth.", "Check other"]); r += 1
p2s = r
months = pd.date_range("2025-12-01", "2026-11-01", freq="MS")
xs = x[x.seen].copy(); xs["ratio"] = xs.wait_days.astype(float) / xs.target_days
for mstart in months:
    m0 = mstart.date(); m1 = (mstart + pd.offsets.MonthEnd(0)).date()
    wp[f"A{r}"] = m0; wp[f"A{r}"].number_format = "yyyy-mm"
    base = f'{SEEN}*({L_}>=A{r})*({L_}<=EOMONTH(A{r},0))'
    wp[f"B{r}"] = f'=SUMPRODUCT({base}*({I_}="Ophthalmology"))'
    arr(wp, f"C{r}", f'=IFERROR(MEDIAN(IF({base}*({I_}="Ophthalmology"),{AJ_})),"")')
    arr(wp, f"D{r}", f'=IFERROR(MEDIAN(IF({base}*({I_}<>"Ophthalmology"),{AJ_})),"")')
    sel = xs[(xs.referral_date >= m0) & (xs.referral_date <= m1)]
    wp[f"E{r}"] = num(E.median(sel[sel.specialty == "Ophthalmology"].ratio)); wp[f"F{r}"] = num(E.median(sel[sel.specialty != "Ophthalmology"].ratio))
    wp[f"G{r}"] = match(r, "C", "E"); wp[f"H{r}"] = match(r, "D", "F")
    for c in "CDEF": wp[f"{c}{r}"].number_format = "0.00"
    r += 1
MATCH_CELLS.append(("Pattern_Evidence", f"G{p2s}:H{r-1}"))
r += 1
D2 = dt.date(2026, 9, 15)
wp[f"A{r}"] = "Pattern 2 - A3 for Ophthalmology on a look-back reporting date"; wp[f"A{r}"].font = Font(bold=True); r += 1
wp[f"A{r}"] = "Look-back reporting date (scenario input)"; wp[f"B{r}"] = D2; wp[f"B{r}"].number_format = "yyyy-mm-dd"; p2R = f"$B${r}"; r += 1
wp[f"A{r}"] = "Window start"; wp[f"B{r}"] = f"={p2R}-{S_('a3_window_days')}+1"; wp[f"B{r}"].number_format = "yyyy-mm-dd"; p2w = f"$B${r}"; r += 1
header(wp, r, ["Hospital", "Specialty", "n", "Median wait ratio", "Urgent n", "Urgent median", "Semi-urgent n", "Semi-urgent median",
               "Routine n", "Routine median", "Result", "Expected result", "Expected ratio", "Check result", "Check ratio"]); r += 1
p2b = r
st2 = E.settings_values(D2); x2 = E.enrich(df, st2)
OPH = {}
for h in sorted(df.receiving_hospital.unique()):
    # status on the look-back date for appointments already held = stored final status (closed on appointment date)
    OPH[h] = a3_row(wp, r, h, "Ophthalmology", p2R, p2w, st2, x2, Rs_); r += 1
MATCH_CELLS.append(("Pattern_Evidence", f"N{p2b}:O{r-1}"))

r += 1
wp[f"A{r}"] = "Pattern 3 - PHC-QSM-02 referral quality (A6, last 90 days)"; wp[f"A{r}"].font = Font(bold=True); r += 1
header(wp, r, ["Measure", "Google Sheets value", "Expected", "Check"]); r += 1
p3s = r
a6q = E.a6(x, st, "PHC-QSM-02")
QB = f'({G_}="PHC-QSM-02")*({M_}<>"")*({M_}>={Rc}-{S_("a6_window_days")}+1)*({M_}<={Rc})'
NB2 = f'({M_}<>"")*({M_}>={Rc}-{S_("a6_window_days")}+1)*({M_}<={Rc})'
for lab, f, ev in [("PHC-QSM-02 decisions", f"=SUMPRODUCT({QB})", a6q["n"]),
                   ("PHC-QSM-02 rejection rate", f'=SUMPRODUCT({QB}*({N_}="Rejected"))/SUMPRODUCT({QB})', a6q["rate"]),
                   ("Network rejection rate", f'=SUMPRODUCT({NB2}*({N_}="Rejected"))/SUMPRODUCT({NB2})', a6q["net_rate"]),
                   ("Times the network rate", f"=B{r+1}/B{r+2}", a6q["rate"] / a6q["net_rate"])]:
    wp[f"A{r}"] = lab; wp[f"B{r}"] = f; wp[f"C{r}"] = float(ev); wp[f"D{r}"] = match(r, "B", "C")
    wp[f"B{r}"].number_format = wp[f"C{r}"].number_format = "0.000"; r += 1
header(wp, r, ["Rejection reason (full year)", "PHC-QSM-02", "Expected", "Check", "All other clinics", "Expected", "Check"]); r += 1
for reason in ["Incomplete information", "Does not meet referral criteria", "Wrong specialty", "Duplicate referral", "Service not available"]:
    wp[f"A{r}"] = reason
    wp[f"B{r}"] = f'=COUNTIFS({G_},"PHC-QSM-02",{Rs_},"Rejected",{rng_("rejection_reason")},"{reason}")'
    wp[f"C{r}"] = int(((df.referring_facility == "PHC-QSM-02") & (df.status == "Rejected") & (df.rejection_reason == reason)).sum())
    wp[f"D{r}"] = match(r, "B", "C")
    wp[f"E{r}"] = f'=COUNTIFS({G_},"<>PHC-QSM-02",{Rs_},"Rejected",{rng_("rejection_reason")},"{reason}")'
    wp[f"F{r}"] = int(((df.referring_facility != "PHC-QSM-02") & (df.status == "Rejected") & (df.rejection_reason == reason)).sum())
    wp[f"G{r}"] = match(r, "E", "F"); r += 1
MATCH_CELLS.append(("Pattern_Evidence", f"D{p3s}:D{p3s+3}")); MATCH_CELLS.append(("Pattern_Evidence", f"D{p3s+5}:D{r-1}")); MATCH_CELLS.append(("Pattern_Evidence", f"G{p3s+5}:G{r-1}"))

r += 1
wp[f"A{r}"] = "Pattern 4 - overdue urgent referrals on the reporting date (A1)"; wp[f"A{r}"].font = Font(bold=True); r += 1
header(wp, r, ["Open stage", "Overdue urgent (A1)", "Expected", "Check"]); r += 1
p4s = r
for stg in ["Awaiting review", "Accepted, awaiting appointment", "Scheduled, awaiting date"]:
    wp[f"A{r}"] = stg; wp[f"B{r}"] = f'=COUNTIFS({AH_},1,{X_},"{stg}")'
    wp[f"C{r}"] = int((x.is_overdue_urgent & (x.open_stage == stg)).sum()); wp[f"D{r}"] = match(r, "B", "C"); r += 1
wp[f"A{r}"] = "Total"; wp[f"B{r}"] = f"=SUM({AH_})"; wp[f"C{r}"] = int(x.is_overdue_urgent.sum()); wp[f"D{r}"] = match(r, "B", "C"); r += 1
MATCH_CELLS.append(("Pattern_Evidence", f"D{p4s}:D{r-1}"))
widths(wp, [44, 22, 16, 16, 16, 16, 14, 16, 10, 16, 36, 36, 12, 12, 12])

# ---------------- Data quality ----------------
wq = wb.create_sheet("Data_Quality")
title(wq, "Data-quality checks", "Integrity checks must be 0. Completeness checks are informational (gaps were planted on purpose).")
header(wq, 4, ["Check", "Type", "Google Sheets result", "Expected (Python)", "Check"])
A_ = rng_("referral_id")
RS = Rs_
FINAL = f'(({RS}="Completed")+({RS}="No-show")+({RS}="Rejected")+({RS}="Cancelled"))'
OPENS = f'(({RS}="Pending review")+({RS}="Accepted")+({RS}="Scheduled"))'
qf = {
 "Duplicate referral_id": f"=SUMPRODUCT(--(Referrals!$A$2:$A${LAST-1}=Referrals!$A$3:$A${LAST}))",
 "referral_date outside data range": f'=SUMPRODUCT(({L_}<{S_("data_start_date")})+({L_}>{S_("data_as_of_date")}))',
 "decision_date before referral_date": f'=SUMPRODUCT(({M_}<>"")*({M_}<{L_}))',
 "booking_date before decision_date": f'=SUMPRODUCT(({O_}<>"")*((({M_}="")+({O_}<{M_}))>0))',
 "appointment_date before booking_date": f'=SUMPRODUCT(({P_}<>"")*((({O_}="")+({P_}<{O_}))>0))',
 "decision_date and decision_outcome not filled together": f'=SUMPRODUCT(--(({M_}<>"")<>({N_}<>"")))',
 "Final status without closed_date": f'=SUMPRODUCT({FINAL}*({Q_}=""))',
 "Open status with closed_date": f'=SUMPRODUCT({OPENS}*({Q_}<>""))',
 "Completed/No-show where closed_date is not appointment_date": f'=SUMPRODUCT((({RS}="Completed")+({RS}="No-show"))*({Q_}<>{P_}))',
 "Rejected where closed_date is not decision_date": f'=SUMPRODUCT(({RS}="Rejected")*({Q_}<>{M_}))',
 "Scheduled with appointment_date on or before data as-of date": f'=SUMPRODUCT(({RS}="Scheduled")*({P_}<>"")*({P_}<={S_("data_as_of_date")}))',
 "Status disagrees with the five-step rule on the data as-of date": f'=IF({Rc}<>{S_("data_as_of_date")},"Set reporting_date = data_as_of_date",SUMPRODUCT(--({W_}<>{RS})))',
 "Blank diagnosis_group": f'=COUNTBLANK({rng_("diagnosis_group")})',
 "Rejected without rejection_reason": f'=SUMPRODUCT(({RS}="Rejected")*({rng_("rejection_reason")}=""))',
}
r = 5
QRES = E.quality(df, AS_OF)
for name, n, kind in QRES:
    wq[f"A{r}"] = name; wq[f"B{r}"] = kind; wq[f"C{r}"] = qf[name]; wq[f"D{r}"] = n; wq[f"E{r}"] = match(r, "C", "D"); r += 1
MATCH_CELLS.append(("Data_Quality", f"E5:E{r-1}"))
widths(wq, [62, 44, 20, 18, 10])

# ---------------- Data dictionary ----------------
wd = wb.create_sheet("Data_Dictionary")
title(wd, "Data dictionary - قاموس البيانات")
DD = json.load(open("dictionary.json"))
header(wd, 3, ["Column", "Sheet column", "Kind", "Type", "Example", "Description"])
r = 4
for item in DD:
    wd[f"A{r}"] = item["column"]; wd[f"B{r}"] = col.get(item["column"], ""); wd[f"C{r}"] = item["kind"]
    wd[f"D{r}"] = item["type"]; wd[f"E{r}"] = item["example"]; wd[f"F{r}"] = item["description"]; r += 1
widths(wd, [30, 12, 26, 8, 22, 90])

# ---------------- README (first) ----------------
wm = wb.create_sheet("README", 0)
title(wm, "NABDH Phase 1 - synthetic referral dataset workbook", "All data is synthetic. No real patient, clinician or facility appears in it.")
lines = [
 ("What this is", "10,000 synthetic healthcare referrals, 1 Dec 2025 to 30 Nov 2026, with every NABDH KPI, alert and data-quality rule calculated by spreadsheet formulas."),
 ("Reporting date", "Settings!B2 (fixed at 2026-11-30 for the MVP). No date or target is typed inside the calculation formulas; they all read Settings."),
 ("Self-check", "Every tab has an 'Expected (Python rulebook)' column and a Check column. Expected values come from an independent Python implementation of the same rules."),
 ("Overall result", "=IF(B12=0,\"All checks match\",B12&\" checks need review\")"),
 ("Tabs", "Settings, Referrals (raw + formula columns), KPIs, KPI_Check, Alerts, Pattern_Evidence, Data_Quality, Data_Dictionary."),
 ("Targets", "Urgent 3, Semi-urgent 14, Routine 30 days: configurable, illustrative targets for synthetic data only. Not official Saudi Ministry of Health (MOH) standards."),
 ("Recommendations", "Alert actions are suggestions for human review. NABDH never changes clinical priority or transfers patients."),
 ("Reproducibility", "Generated by generate.py with fixed seed 20261130. Running it again produces the identical file."),
]
r = 4
for k, v in lines:
    wm[f"A{r}"] = k; wm[f"A{r}"].font = Font(bold=True); wm[f"B{r}"] = v; wm[f"B{r}"].alignment = Alignment(wrap_text=True); r += 1
wm["A12"] = "Checks not matching"; wm["A12"].font = Font(bold=True)
wm["B12"] = "=" + "+".join(f'COUNTIF({s}!{rg},"MISMATCH")' for s, rg in MATCH_CELLS)
wm["A13"] = "Checks matching"; wm["A13"].font = Font(bold=True)
wm["B13"] = "=" + "+".join(f'COUNTIF({s}!{rg},"Match")' for s, rg in MATCH_CELLS)
widths(wm, [22, 120])
for wsx in wb.worksheets:
    wsx.sheet_properties.tabColor = FOREST if wsx.title in ("README", "Settings") else "8FA98F"
wb.save(OUT)
json.dump({"a3": {f"{h}|{s}": v for (h, s), v in A3RES.items()}, "a4": A4RES, "oph": OPH}, open("alerts_cache.json", "w"), default=str)
print("saved", OUT, "match ranges", MATCH_CELLS)
