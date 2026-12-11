"""NABDH rulebook - reference implementation of KPI, alert and data-quality rules (Python)."""
import numpy as np, pandas as pd, datetime as dt

SETTINGS = [  # key, value, unit, description
    ("reporting_date", dt.date(2026, 11, 30), "date", "Date KPIs and alerts are calculated for (MVP: fixed)"),
    ("data_as_of_date", dt.date(2026, 11, 30), "date", "Latest date the data covers"),
    ("period_start", "=B2-364", "date", "Default period start: rolling 12 months ending on the reporting date"),
    ("period_end", "=B2", "date", "Default period end"),
    ("target_urgent_days", 3, "days", "Illustrative target, synthetic data only, not an MOH standard"),
    ("target_semi_urgent_days", 14, "days", "Illustrative target, synthetic data only, not an MOH standard"),
    ("target_routine_days", 30, "days", "Illustrative target, synthetic data only, not an MOH standard"),
    ("near_breach_days", 1, "days", "A2 window: days before the urgent target"),
    ("a3_warning_ratio", 1.5, "ratio", "A3 Warning when median wait ratio is above this"),
    ("a3_critical_ratio", 2.0, "ratio", "A3 Critical when median wait ratio is above this"),
    ("a3_window_days", 90, "days", "A3 window (appointments in the last N days)"),
    ("a3_min_appointments", 20, "count", "A3 minimum appointments per hospital and specialty"),
    ("a3_min_priority_appointments", 10, "count", "Minimum appointments to show a priority's median"),
    ("a4_growth", 0.20, "share", "A4 growth threshold vs previous month end"),
    ("a4_min_increase", 10, "count", "A4 minimum absolute increase"),
    ("a4_min_baseline", 20, "count", "A4 minimum open referrals at baseline"),
    ("a5_median_days", 2, "days", "A5 fires when median time to decision is above this"),
    ("a5_window_days", 30, "days", "A5 window"),
    ("a5_min_decisions", 20, "count", "A5 minimum decisions"),
    ("a6_ratio", 2.0, "ratio", "A6 fires when clinic rejection rate is above this multiple of the network rate"),
    ("a6_window_days", 90, "days", "A6 window"),
    ("a6_min_decisions", 30, "count", "A6 minimum decisions at the clinic"),
    ("a6_min_rejections", 5, "count", "A6 minimum rejections for an alert"),
    ("a7_rate", 0.15, "share", "A7 fires when no-show rate is above this"),
    ("a7_window_days", 30, "days", "A7 window"),
    ("a7_min_appointments", 30, "count", "A7 minimum appointments due"),
    ("a7_min_noshows", 5, "count", "A7 minimum no-shows for an alert"),
    ("data_start_date", dt.date(2025, 12, 1), "date", "First date the data covers (used for baseline availability)"),
]

def S(key):
    for k, v, *_ in SETTINGS:
        if k == key:
            return v
    raise KeyError(key)

def settings_values(R=None):
    v = {k: val for k, val, *_ in SETTINGS}
    v["reporting_date"] = R or v["reporting_date"]
    v["period_start"] = v["reporting_date"] - dt.timedelta(days=364)
    v["period_end"] = v["reporting_date"]
    return v

OPEN = ["Pending review", "Accepted", "Scheduled"]
STAGE = {"Pending review": "Awaiting review", "Accepted": "Accepted, awaiting appointment",
         "Scheduled": "Scheduled, awaiting date", "Not yet referred": "Not yet referred"}

def d(x):
    return x if isinstance(x, dt.date) else None

def status_on(row, R):
    """Five-step rule: only events dated on or before R are used."""
    if row.referral_date > R: return "Not yet referred"
    if d(row.closed_date) and row.closed_date <= R: return row.status
    if d(row.booking_date) and row.booking_date <= R: return "Scheduled"
    if d(row.decision_date) and row.decision_date <= R: return "Accepted"
    return "Pending review"

def enrich(df, st):
    R = st["reporting_date"]
    t = {"Urgent": st["target_urgent_days"], "Semi-urgent": st["target_semi_urgent_days"], "Routine": st["target_routine_days"]}
    x = df.copy()
    x["target_days"] = x.priority.map(t)
    x["status_on_R"] = [status_on(r, R) for r in x.itertuples()]
    x["open_stage"] = x.status_on_R.map(lambda s: STAGE.get(s, "Closed"))
    x["is_open"] = x.status_on_R.isin(OPEN)
    x["open_age_days"] = [(R - r).days if o else None for r, o in zip(x.referral_date, x.is_open)]
    x["seen"] = x.status_on_R.isin(["Completed", "No-show"])
    booked = [bool(d(b)) and b <= R for b in x.booking_date]
    appt_wait = x.wait_days.astype("float")
    x["booked_inside_target"] = [b and w <= tt for b, w, tt in zip(booked, appt_wait, x.target_days)]
    x["booked_after_target"] = [b and w > tt for b, w, tt in zip(booked, appt_wait, x.target_days)]
    urg_open = x.is_open & (x.priority == "Urgent")
    age = x.open_age_days.astype("float")
    x["is_overdue_urgent"] = urg_open & (age > x.target_days)
    x["is_near_breach_urgent"] = urg_open & (age <= x.target_days) & (
        x.booked_after_target | ((age >= x.target_days - st["near_breach_days"]) & ~x.booked_inside_target))
    return x

def between(s, a, b):
    return pd.Series([bool(d(v)) and a <= v <= b for v in s], index=s.index)

def median(v):
    v = pd.Series(v, dtype="float").dropna()
    return float(np.median(v)) if len(v) else None

def p90(v):
    v = pd.Series(v, dtype="float").dropna()
    return float(np.percentile(v, 90)) if len(v) else None  # linear = PERCENTILE.INC

def kpis(x, R, start, end, mask=None):
    m = mask if mask is not None else pd.Series(True, index=x.index)
    e = min(end, R)
    ref = m & between(x.referral_date, start, e)
    dec = m & between(x.decision_date, start, e)
    seen = m & x.seen & between(x.appointment_date, start, e)
    n_ref, n_dec, n_seen = int(ref.sum()), int(dec.sum()), int(seen.sum())
    out = {
        "1 Total referrals": n_ref,
        "2 Acceptance rate %": 100 * (dec & (x.decision_outcome == "Accepted")).sum() / n_dec if n_dec else None,
        "3 Rejection rate %": 100 * (dec & (x.decision_outcome == "Rejected")).sum() / n_dec if n_dec else None,
        "4 Median time to decision (days)": median(x.days_to_decision[dec]),
        "5 Median waiting time (days)": median(x.wait_days[seen]),
        "6 90th-percentile wait (days)": p90(x.wait_days[seen]),
        "7 % seen within target": 100 * (seen & (x.wait_days.astype(float) <= x.target_days)).sum() / n_seen if n_seen else None,
        "8 Open backlog": int((m & x.is_open).sum()),
        "9 Overdue urgent referrals": int((m & x.is_overdue_urgent).sum()),
        "10 Completion rate %": 100 * (ref & (x.status_on_R == "Completed")).sum() / n_ref if n_ref else None,
        "11 No-show rate %": 100 * (seen & (x.status_on_R == "No-show")).sum() / n_seen if n_seen else None,
        "12 Cancellation rate %": 100 * (ref & (x.status_on_R == "Cancelled")).sum() / n_ref if n_ref else None,
    }
    return out

def a3(x, st, hospital, specialty):
    R = st["reporting_date"]; w0 = R - dt.timedelta(days=st["a3_window_days"] - 1)
    m = (x.receiving_hospital == hospital) & (x.specialty == specialty) & x.seen & between(x.appointment_date, w0, R)
    n = int(m.sum())
    ratio = median((x.wait_days.astype(float) / x.target_days)[m]) if n >= st["a3_min_appointments"] else None
    res = {"n": n, "ratio": ratio}
    for p in ["Urgent", "Semi-urgent", "Routine"]:
        mp = m & (x.priority == p)
        res[f"{p}_n"] = int(mp.sum())
        res[f"{p}_median"] = median(x.wait_days[mp]) if mp.sum() >= st["a3_min_priority_appointments"] else None
    if n < st["a3_min_appointments"]:
        res["result"] = f"Not evaluated: fewer than {st['a3_min_appointments']} appointments"
    elif ratio > st["a3_critical_ratio"]: res["result"] = "Critical"
    elif ratio > st["a3_warning_ratio"]: res["result"] = "Warning"
    else: res["result"] = "No alert"
    return res

def open_at(x, D):
    return pd.Series([r <= D and (not d(c) or c > D) for r, c in zip(x.referral_date, x.closed_date)], index=x.index)

def a4(x, st, specialty, data_start):
    R = st["reporting_date"]
    D = (R.replace(day=1) - dt.timedelta(days=1))
    now = int((x.is_open & (x.specialty == specialty)).sum())
    if D < data_start:
        return {"now": now, "base": None, "result": "Not evaluated: no baseline period in the data"}
    base = int((open_at(x, D) & (x.specialty == specialty)).sum())
    if base < st["a4_min_baseline"] or base == 0:
        res = f"Not evaluated: baseline below {st['a4_min_baseline']}"
    elif (now - base) / base > st["a4_growth"] and now - base >= st["a4_min_increase"]:
        res = "Warning"
    else:
        res = "No alert"
    return {"now": now, "base": base, "result": res}

def a5(x, st, hospital):
    R = st["reporting_date"]; w0 = R - dt.timedelta(days=st["a5_window_days"] - 1)
    m = (x.receiving_hospital == hospital) & between(x.decision_date, w0, R)
    n = int(m.sum()); med = median(x.days_to_decision[m])
    if n < st["a5_min_decisions"]: res = f"Not evaluated: fewer than {st['a5_min_decisions']} decisions"
    elif med > st["a5_median_days"]: res = "Warning"
    else: res = "No alert"
    return {"n": n, "median": med, "result": res}

def a6(x, st, clinic):
    R = st["reporting_date"]; w0 = R - dt.timedelta(days=st["a6_window_days"] - 1)
    win = between(x.decision_date, w0, R)
    net_n = int(win.sum()); net_rej = int((win & (x.decision_outcome == "Rejected")).sum())
    net_rate = net_rej / net_n if net_n else 0
    m = win & (x.referring_facility == clinic)
    n = int(m.sum()); rej = int((m & (x.decision_outcome == "Rejected")).sum())
    rate = rej / n if n else None
    if n < st["a6_min_decisions"]: res = f"Not evaluated: fewer than {st['a6_min_decisions']} decisions"
    elif net_rate == 0: res = "Not evaluated: network baseline is zero"
    elif rej < st["a6_min_rejections"]: res = f"No alert: fewer than {st['a6_min_rejections']} rejections"
    elif rate > st["a6_ratio"] * net_rate: res = "Info alert"
    else: res = "No alert"
    return {"n": n, "rej": rej, "rate": rate, "net_rate": net_rate, "result": res}

def a7(x, st, specialty):
    R = st["reporting_date"]; w0 = R - dt.timedelta(days=st["a7_window_days"] - 1)
    m = (x.specialty == specialty) & x.seen & between(x.appointment_date, w0, R)
    n = int(m.sum()); ns = int((m & (x.status_on_R == "No-show")).sum())
    rate = ns / n if n else None
    if n < st["a7_min_appointments"]: res = f"Not evaluated: fewer than {st['a7_min_appointments']} appointments"
    elif ns < st["a7_min_noshows"]: res = f"No alert: fewer than {st['a7_min_noshows']} no-shows"
    elif rate > st["a7_rate"]: res = "Info alert"
    else: res = "No alert"
    return {"n": n, "noshows": ns, "rate": rate, "result": res}

def quality(df, as_of):
    q = []
    def add(name, n, kind="Integrity: must be 0"):
        q.append((name, int(n), kind))
    dd = lambda c: df[c].map(d)
    add("Duplicate referral_id", df.referral_id.duplicated().sum())
    add("referral_date outside data range", (~between(df.referral_date, dt.date(2025, 12, 1), as_of)).sum())
    add("decision_date before referral_date", sum(1 for a, b in zip(dd("decision_date"), df.referral_date) if a and a < b))
    add("booking_date before decision_date", sum(1 for a, b in zip(dd("booking_date"), dd("decision_date")) if a and (not b or a < b)))
    add("appointment_date before booking_date", sum(1 for a, b in zip(dd("appointment_date"), dd("booking_date")) if a and (not b or a < b)))
    add("decision_date and decision_outcome not filled together", sum(1 for a, b in zip(dd("decision_date"), df.decision_outcome) if bool(a) != bool(b)))
    final = df.status.isin(["Completed", "No-show", "Rejected", "Cancelled"])
    add("Final status without closed_date", sum(f and not c for f, c in zip(final, dd("closed_date"))))
    add("Open status with closed_date", sum((not f) and bool(c) for f, c in zip(final, dd("closed_date"))))
    add("Completed/No-show where closed_date is not appointment_date", ((df.status.isin(["Completed", "No-show"])) & (df.closed_date != df.appointment_date)).sum())
    add("Rejected where closed_date is not decision_date", ((df.status == "Rejected") & (df.closed_date != df.decision_date)).sum())
    add("Scheduled with appointment_date on or before data as-of date", sum(1 for s, a in zip(df.status, dd("appointment_date")) if s == "Scheduled" and a and a <= as_of))
    add("Status disagrees with the five-step rule on the data as-of date", sum(status_on(r, as_of) != r.status for r in df.itertuples()))
    add("Blank diagnosis_group", (df.diagnosis_group == "").sum(), "Completeness: informational (planted ~1%)")
    add("Rejected without rejection_reason", ((df.status == "Rejected") & (df.rejection_reason == "")).sum(), "Completeness: informational (planted ~3% of rejections)")
    return q
