"""NABDH Phase 1 - synthetic referral dataset generator.
All data is synthetic. Fixed seed => identical output on every run."""
import numpy as np, pandas as pd, datetime as dt, json, sys

SEED = 20261130
N = 10000
DATA_START = dt.date(2025, 12, 1)
AS_OF = dt.date(2026, 11, 30)
OVERDUE_URGENT_TARGET = 40
rng = np.random.default_rng(SEED)

TARGETS = {"Urgent": 3, "Semi-urgent": 14, "Routine": 30}

# ---------- calendar weights ----------
days = pd.date_range(DATA_START, AS_OF, freq="D")
month_w = {12: 1.0, 1: 1.0, 2: 0.97, 3: 0.9, 4: 1.0, 5: 1.0, 6: 0.95, 7: 0.85, 8: 0.85, 9: 1.08, 10: 1.12, 11: 1.12}
dow_w = {4: 0.25, 5: 0.45}  # Friday, Saturday (Saudi weekend)
w = []
for d in days:
    x = month_w[d.month] * dow_w.get(d.weekday(), 1.0)
    if dt.date(2026, 2, 18) <= d.date() <= dt.date(2026, 3, 19): x *= 0.8      # Ramadan (approx.)
    if dt.date(2026, 3, 20) <= d.date() <= dt.date(2026, 3, 24): x *= 0.3      # Eid al-Fitr (approx.)
    if dt.date(2026, 5, 26) <= d.date() <= dt.date(2026, 5, 30): x *= 0.3      # Eid al-Adha (approx.)
    w.append(x)
w = np.array(w) / sum(w)
ref_dates = np.sort(rng.choice(len(days), size=N, p=w))
ref_dates = [days[i].date() for i in ref_dates]

# ---------- geography ----------
regions = {"Riyadh": 0.36, "Makkah": 0.26, "Eastern": 0.16, "Qassim": 0.11, "Asir": 0.11}
region_code = {"Riyadh": "RYD", "Makkah": "MKH", "Eastern": "EST", "Qassim": "QSM", "Asir": "ASR"}
n_clinics = {"Riyadh": 12, "Makkah": 10, "Eastern": 8, "Qassim": 5, "Asir": 5}
hospitals = {"Riyadh": {"H-01": .40, "H-02": .30, "H-03": .30}, "Makkah": {"H-04": .55, "H-05": .45},
             "Eastern": {"H-06": 1.0}, "Qassim": {"H-07": 1.0}, "Asir": {"H-08": 1.0}}
clinics = {}
for r, k in n_clinics.items():
    names = [f"PHC-{region_code[r]}-{i:02d}" for i in range(1, k + 1)]
    cw = rng.gamma(6, 1, size=k)
    if r == "Qassim":
        cw[1] *= 1.6  # PHC-QSM-02 busier
    clinics[r] = (names, cw / cw.sum())

specialties = {"Ophthalmology": .14, "Orthopedics": .14, "Dermatology": .10, "ENT": .10, "Cardiology": .10,
               "General Surgery": .10, "Obstetrics & Gynecology": .09, "Pediatrics": .08, "Endocrinology": .08, "Neurology": .07}
prio_by_spec = {"Cardiology": (.22, .30, .48), "Neurology": (.20, .32, .48), "Dermatology": (.07, .25, .68),
                "General Surgery": (.18, .32, .50), "Pediatrics": (.17, .30, .53)}
diag = {
    "Cardiology": [("Circulatory system (I00-I99)", 1)],
    "Orthopedics": [("Musculoskeletal system (M00-M99)", .8), ("Injury (S00-T88)", .2)],
    "Ophthalmology": [("Eye and adnexa (H00-H59)", 1)],
    "Dermatology": [("Skin (L00-L99)", 1)],
    "ENT": [("Ear and mastoid (H60-H95)", .5), ("Respiratory system (J00-J99)", .5)],
    "Neurology": [("Nervous system (G00-G99)", 1)],
    "General Surgery": [("Digestive system (K00-K95)", .7), ("Neoplasms (C00-D49)", .3)],
    "Obstetrics & Gynecology": [("Pregnancy and childbirth (O00-O9A)", .5), ("Genitourinary system (N00-N99)", .5)],
    "Pediatrics": [("Respiratory system (J00-J99)", .4), ("Endocrine and metabolic (E00-E89)", .2), ("Symptoms and signs (R00-R99)", .4)],
    "Endocrinology": [("Endocrine and metabolic (E00-E89)", 1)],
}
reasons = ["Incomplete information", "Does not meet referral criteria", "Wrong specialty", "Duplicate referral", "Service not available"]
reason_p = [.35, .25, .15, .10, .15]
reason_p_qsm02 = [.75, .10, .07, .04, .04]

def pick(d):
    k = list(d.keys()); p = np.array(list(d.values()), float); p /= p.sum()
    return k[rng.choice(len(k), p=p)]

def delay(table):
    vals, p = zip(*table); p = np.array(p) / sum(p)
    v = vals[rng.choice(len(vals), p=p)]
    return int(rng.integers(v[0], v[1] + 1)) if isinstance(v, tuple) else v

D1_URG = [(0, .55), (1, .35), (2, .10)]
D1_STD = [(0, .28), (1, .28), (2, .14), (3, .08), ((4, 7), .10), ((8, 20), .05), ((21, 60), .07)]
D2_URG = [(0, .60), (1, .30), (2, .10)]
D2_STD = [(0, .26), (1, .24), (2, .13), (3, .09), ((4, 7), .10), ((8, 20), .08), ((21, 50), .10)]

rows = []
for i, rd in enumerate(ref_dates):
    region = pick(regions)
    cn, cp = clinics[region]
    clinic = cn[rng.choice(len(cn), p=cp)]
    spw = dict(specialties)
    hosp = pick(hospitals[region])
    spec = pick(spw)
    if hosp == "H-03" and spec != "Orthopedics" and rng.random() < 0.12:
        spec = "Orthopedics"  # H-03 is a high-volume orthopedic centre
    pu, ps, pr = prio_by_spec.get(spec, (.15, .30, .55))
    prio = ["Urgent", "Semi-urgent", "Routine"][rng.choice(3, p=[pu, ps, pr])]
    # patient
    if spec == "Pediatrics" or (spec in ("ENT", "Ophthalmology", "Dermatology", "General Surgery") and rng.random() < .06):
        age = int(rng.integers(0, 18))
    elif spec == "Obstetrics & Gynecology":
        age = int(rng.integers(16, 49))
    else:
        mu = 58 if spec in ("Cardiology", "Endocrinology") else 46
        age = int(np.clip(round(rng.normal(mu, 16)), 18, 95))
    gender = "Female" if spec == "Obstetrics & Gynecology" else ("Female" if rng.random() < .49 else "Male")
    age_group = "Pediatric (0-17)" if age < 18 else "18-44" if age < 45 else "45-64" if age < 65 else "65+"
    dg = diag[spec]; dgroup = dg[rng.choice(len(dg), p=[x[1] for x in dg])][0]
    # timeline (uncensored)
    T = TARGETS[prio]
    d1 = delay(D1_URG if prio == "Urgent" else D1_STD)
    d2 = delay(D2_URG if prio == "Urgent" else D2_STD)
    mult = 1.0
    if hosp == "H-03" and spec == "Orthopedics":
        mult = 2.7                                               # planted pattern 1
    if spec == "Ophthalmology" and dt.date(2026, 6, 15) <= rd <= dt.date(2026, 8, 31):
        mult = 3.0                                               # planted pattern 2
    m = {"Urgent": .75, "Semi-urgent": .70, "Routine": .72}[prio]
    sig = .35 if prio == "Urgent" else .42
    wait = max(int(round(T * m * mult * np.exp(rng.normal(0, sig)))), d1 + d2, 1)
    reject_p = 0.20 if clinic == "PHC-QSM-02" else 0.055       # planted pattern 3
    rejected = rng.random() < reject_p
    rp = reason_p_qsm02 if clinic == "PHC-QSM-02" else reason_p
    reason = reasons[rng.choice(len(reasons), p=rp)] if rejected else ""
    ns_p = {"Dermatology": .09, "Pediatrics": .08}.get(spec, .055) * (0.5 if prio == "Urgent" else 1)
    noshow = rng.random() < ns_p
    cancel = (not rejected) and rng.random() < 0.042
    cancel_frac = rng.random()
    rows.append(dict(i=i, referral_date=rd, region=region, referring_facility=clinic, receiving_hospital=hosp,
                     specialty=spec, priority=prio, patient_age=age, age_group=age_group, gender=gender,
                     diagnosis_group=dgroup, d1=d1, d2=d2, wait=wait, rejected=rejected, reason=reason,
                     noshow=noshow, cancel=cancel, cancel_frac=cancel_frac, inject=None))
df = pd.DataFrame(rows)

def derive(r):
    rd = r.referral_date
    dec = rd + dt.timedelta(days=int(r.d1))
    book = dec + dt.timedelta(days=int(r.d2))
    appt = rd + dt.timedelta(days=int(r.wait))
    if r.inject == "pending":
        dec = AS_OF + dt.timedelta(days=5); book = dec + dt.timedelta(days=1); appt = book + dt.timedelta(days=3)
    elif r.inject == "accepted":
        book = AS_OF + dt.timedelta(days=3); appt = book + dt.timedelta(days=4)
    elif r.inject == "scheduled":
        appt = AS_OF + dt.timedelta(days=int(r.d2) + 2)
    elif r.inject == "late":       # booked, but for a date after the urgent target
        dec = rd; book = rd; appt = rd + dt.timedelta(days=6)
    out = dict(decision_date=None, decision_outcome="", booking_date=None, appointment_date=None,
               closed_date=None, status="", rejection_reason="")
    cancel_date = None
    if r.cancel and r.inject is None:
        span = (appt - rd).days if not r.rejected else (dec - rd).days
        cancel_date = rd + dt.timedelta(days=int(r.cancel_frac * max(span - 1, 0)))
        if cancel_date > AS_OF:
            cancel_date = None
    def ok(d):  # event happened by as-of and before any cancellation
        return d <= AS_OF and (cancel_date is None or d <= cancel_date)
    if ok(dec) and not (cancel_date is not None and dec == cancel_date and r.cancel_frac < 0.25):
        out["decision_date"] = dec
        out["decision_outcome"] = "Rejected" if r.rejected else "Accepted"
        if r.rejected:
            out.update(closed_date=dec, status="Rejected", rejection_reason=r.reason)
            return out
        if ok(book) and book < (cancel_date or dt.date.max):
            out["booking_date"] = book
            out["appointment_date"] = appt
            if cancel_date is None and appt <= AS_OF:
                out.update(closed_date=appt, status="No-show" if r.noshow else "Completed")
                return out
    if cancel_date is not None:
        out.update(closed_date=cancel_date, status="Cancelled")
        if out["appointment_date"] is not None and cancel_date >= out["appointment_date"]:
            out.update(appointment_date=None, booking_date=None)
        return out
    out["status"] = "Scheduled" if out["booking_date"] else ("Accepted" if out["decision_date"] else "Pending review")
    return out

def build(df):
    d = df.apply(derive, axis=1, result_type="expand")
    return pd.concat([df.drop(columns=[c for c in d.columns if c in df.columns]), d], axis=1)

full = build(df)
def overdue_count(f):
    open_ = f.status.isin(["Pending review", "Accepted", "Scheduled"])
    age = f.referral_date.map(lambda x: (AS_OF - x).days)
    return int(((f.priority == "Urgent") & open_ & (age > 3)).sum())
natural = overdue_count(full)
need = OVERDUE_URGENT_TARGET - natural
cand = df[(df.priority == "Urgent") & (df.referral_date >= dt.date(2026, 11, 2)) & (df.referral_date <= dt.date(2026, 11, 26))
          & (~df.cancel) & (~df.rejected)]
cand = cand[~cand.index.isin(full[(full.priority == "Urgent") & full.status.isin(["Pending review", "Accepted", "Scheduled"])].index)]
chosen = cand.sample(n=need, random_state=SEED).index
kinds = (["pending"] * round(need * .4) + ["accepted"] * round(need * .25))
kinds += ["scheduled"] * (need - len(kinds))
df.loc[chosen, "inject"] = kinds
# near-breach examples (A2): urgent referrals 2-3 days old without a booking, and 0-1 days old booked after target
near = df[(df.referral_date >= dt.date(2026, 11, 27)) & (~df.cancel) & (~df.rejected) & df.inject.isna()]
n23 = near[near.referral_date <= dt.date(2026, 11, 28)].sample(n=6, random_state=SEED + 1).index
df.loc[n23, "priority"] = "Urgent"   # weekend referrals re-labelled urgent so A2 has examples
n01 = near[(near.priority == "Urgent") & (near.referral_date >= dt.date(2026, 11, 29))].sample(n=3, random_state=SEED + 2).index
df.loc[n23, "inject"] = ["pending", "pending", "pending", "accepted", "accepted", "pending"]
df.loc[n01, "inject"] = "late"
full = build(df)
assert overdue_count(full) == OVERDUE_URGENT_TARGET, overdue_count(full)

# ---------- final columns ----------
full = full.sort_values(["referral_date", "i"]).reset_index(drop=True)
seq = {}
ids = []
for d in full.referral_date:
    seq[d.year] = seq.get(d.year, 0) + 1
    ids.append(f"REF-{d.year}-{seq[d.year]:05d}")
full["referral_id"] = ids
pids = rng.choice(np.arange(100000, 1000000), size=N, replace=False)
full["patient_id"] = [f"P-{p}" for p in pids]
# completeness gaps (informational): 1% diagnosis_group, ~3% of rejection reasons
blank = rng.random(N) < 0.01
full.loc[blank, "diagnosis_group"] = ""
rej = full.index[full.status == "Rejected"]
full.loc[rng.choice(rej, size=max(1, round(len(rej) * .03)), replace=False), "rejection_reason"] = ""
full["days_to_decision"] = [(d - r).days if isinstance(d, dt.date) else None for d, r in zip(full.decision_date, full.referral_date)]
full["wait_days"] = [(a - r).days if isinstance(a, dt.date) else None for a, r in zip(full.appointment_date, full.referral_date)]
COLS = ["referral_id", "patient_id", "patient_age", "age_group", "gender", "region", "referring_facility",
        "receiving_hospital", "specialty", "priority", "diagnosis_group", "referral_date", "decision_date",
        "decision_outcome", "booking_date", "appointment_date", "closed_date", "status", "rejection_reason",
        "days_to_decision", "wait_days"]
out = full[COLS].copy()
for c in ["decision_date", "booking_date", "appointment_date", "closed_date"]:
    out[c] = [x if isinstance(x, dt.date) else None for x in out[c]]
for c in ["days_to_decision", "wait_days"]:
    out[c] = out[c].astype("Int64")
out.to_pickle(sys.argv[1])
print("natural overdue:", natural, "injected:", need)
print(out.status.value_counts(normalize=True).round(3))
print(out.priority.value_counts(normalize=True).round(3))
