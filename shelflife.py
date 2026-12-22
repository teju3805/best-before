"""ShelfLife: per-person expiry dates for algorithmic recourse.

A deployed classifier is retrained every period. A rejected person at period t gets
recourse x' (accepted by model f_t). T = number of FURTHER updates for which x' stays
accepted without interruption, capped at H. We issue a promise L ("valid for the next
L updates"; L = 0 means no date). Marginal methods target P(T >= L) >= 1 - alpha; ShelfLife
targets the same rate among people actually given a date (L >= 1).
"""
import numpy as np, pandas as pd, os
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

H = 10          # longest promise, in model updates
PAST = 5        # past models consulted as evidence
TRAIN_W = 3     # periods of data each deployed model is trained on
K_CAL = 20      # completed cohorts used for calibration
MIN_FIT = 30    # cohorts needed before the first survival model is fitted
REFIT = 5       # cohorts between survival-model refits
GAMMA = 0.05    # step size of the delayed-feedback variant (ablation)

BASE = "https://raw.githubusercontent.com/scikit-multiflow/streaming-datasets/master/"

# ------------------------------------------------------------------ data
def load_stream(name, cache=".cache", seed=0, shock=0.0, W=150):
    """Return a list of (X, y) periods in time order; y = 1 is the wanted outcome."""
    if name == "synthetic":
        r = np.random.default_rng(1000 + seed); d = 6
        w = r.normal(size=d); w /= np.linalg.norm(w); b = 0.0; out = []
        for _ in range(W):
            w = w + r.normal(scale=0.03, size=d)
            if r.random() < 0.10:                       # a shock hits everybody at once
                w = w + shock * r.normal(size=d) / np.sqrt(d); b = shock * r.normal() * 0.5
            w /= np.linalg.norm(w)
            X = r.normal(size=(300, d))
            out.append((X, (r.random(300) < 1 / (1 + np.exp(-4 * (X @ w - b)))).astype(int)))
        return out
    os.makedirs(cache, exist_ok=True)
    if name == "sba":                                   # put SBAnational.csv in the cache folder
        d = pd.read_csv(f"{cache}/SBAnational.csv", low_memory=False)
        d["date"] = pd.to_datetime(d.ApprovalDate, format="%d-%b-%y", errors="coerce")
        d = d[d.MIS_Status.notna() & d.date.between("1990-01-01", "2010-12-31")].sort_values("date")
        money = lambda s: np.log1p(s.replace(r"[$, ]", "", regex=True).astype(float))
        X = np.c_[d.Term, np.log1p(d.NoEmp), money(d.GrAppv), money(d.SBA_Appv),
                  np.log1p(d.CreateJob), np.log1p(d.RetainedJob), d.NewExist.fillna(1)]
        y = (d.MIS_Status == "P I F").astype(int).values
        m = d.date.dt.to_period("M").astype(str).values
        return [(X[m == k], y[m == k]) for k in sorted(set(m)) if (m == k).sum() > 100]
    f = f"{cache}/{name}.csv"
    if not os.path.exists(f):
        import urllib.request; urllib.request.urlretrieve(BASE + name + ".csv", f)
    d = pd.read_csv(f); n = len(d) // W
    if name == "airlines":
        d["period"] = np.minimum(np.arange(len(d)) // n, W - 1)
        good = 1 - d.Delay
        cols = [d.DayOfWeek, d.Time, d.Length]
        for c in ["Airline", "AirportFrom", "AirportTo"]:   # on-time rate in EARLIER periods only
            g = good.groupby([d[c], d.period]).agg(["sum", "count"]).unstack(fill_value=0)
            s = g["sum"].cumsum(axis=1).shift(1, axis=1).fillna(0)
            k = g["count"].cumsum(axis=1).shift(1, axis=1).fillna(0)
            rate = ((s + 10 * 0.55) / (k + 10)).stack()
            cols.append(pd.Series(rate.loc[list(zip(d[c], d.period))].values))
        X = np.column_stack([np.asarray(c, float) for c in cols]); y = good.values
        r = np.random.default_rng(seed)                 # thin the very large periods
        return [(X[i], y[i]) for i in (np.sort(r.choice(np.where(d.period == p)[0], 600, replace=False)) for p in range(W))]
    X, y = d.iloc[:, :-1].values.astype(float), d.iloc[:, -1].values.astype(int)
    return [(X[i * n:(i + 1) * n], y[i * n:(i + 1) * n]) for i in range(W)]

# ------------------------------------------------------------------ deployed model + recourse
def fit_model(kind, X, y, seed):
    if kind == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(X, y)
    return RandomForestClassifier(60, min_samples_leaf=5, random_state=seed, n_jobs=1).fit(X, y)

def recourse(model, X0, Xtr, margin, sc):
    """Model-agnostic: walk toward the nearest accepted training case, stop at the margin."""
    ok = Xtr[model.predict_proba(Xtr)[:, 1] >= 0.5 + margin]
    if len(ok) < 5: return None
    idx = NearestNeighbors(n_neighbors=1).fit(sc.transform(ok)).kneighbors(sc.transform(X0))[1][:, 0]
    tgt = ok[idx]; lo = np.zeros(len(X0)); hi = np.ones(len(X0))
    for _ in range(8):
        mid = (lo + hi) / 2
        good = model.predict_proba(X0 + mid[:, None] * (tgt - X0))[:, 1] >= 0.5 + margin
        hi = np.where(good, mid, hi); lo = np.where(good, lo, mid)
    return X0 + hi[:, None] * (tgt - X0)

FEATS = ["score", "score_before", "cost", "density", "nbr_label", "past_valid", "past_min",
         "past_slope", "past_std", "recent_break"]

def simulate(periods, kind, margin, seed=0, n_people=60):
    """Replay deployment; one row per person with features known at issue time and T (capped at H)."""
    r = np.random.default_rng(seed); W = len(periods)
    models, scal, trains = {}, {}, {}
    for t in range(TRAIN_W - 1, W):
        X = np.vstack([periods[s][0] for s in range(t - TRAIN_W + 1, t + 1)])
        y = np.concatenate([periods[s][1] for s in range(t - TRAIN_W + 1, t + 1)])
        if len(set(y)) < 2: raise ValueError("one class only")
        models[t] = fit_model(kind, X, y, seed); scal[t] = StandardScaler().fit(X); trains[t] = (X, y)
    first = TRAIN_W - 1 + PAST; cohorts = {}
    for t in range(first, W - H):
        X = periods[t][0]; p = models[t].predict_proba(X)[:, 1]; rej = np.where(p < 0.5)[0]
        if len(rej) < 5: continue
        rej = r.choice(rej, min(n_people, len(rej)), replace=False)
        Xc = recourse(models[t], X[rej], trains[t][0], margin, scal[t])
        if Xc is None: continue
        Z = scal[t].transform(trains[t][0]); zc = scal[t].transform(Xc)
        dist, nb = NearestNeighbors(n_neighbors=10).fit(Z).kneighbors(zc)
        cohorts[t] = dict(Xc=Xc, p0=p[rej], cost=np.linalg.norm(zc - scal[t].transform(X[rej]), axis=1),
                          density=dist.mean(1), nbr=trains[t][1][nb].mean(1), P={})
    for s, m in models.items():                         # score every live recourse under model s
        ts = [t for t in cohorts if t - PAST <= s <= t + H]
        if ts:
            pr = m.predict_proba(np.vstack([cohorts[t]["Xc"] for t in ts]))[:, 1]; i = 0
            for t in ts: n = len(cohorts[t]["Xc"]); cohorts[t]["P"][s] = pr[i:i + n]; i += n
    rows = []
    for t, c in cohorts.items():
        past = np.column_stack([c["P"][s] for s in range(t - PAST, t)]); now = c["P"][t]
        fut = np.column_stack([c["P"][s] for s in range(t + 1, t + H + 1)]) >= 0.5
        T = np.where(fut.all(1), H, np.argmin(fut, axis=1))
        q = cohorts.get(t - 1); rb = np.mean(q["P"][t] < 0.5) if q else np.nan  # known at issue time
        full = np.column_stack([past, now]); k = np.arange(PAST + 1) - PAST / 2
        rows.append(pd.DataFrame(dict(cohort=t, T=T, score=now, score_before=c["p0"], cost=c["cost"],
            density=c["density"], nbr_label=c["nbr"], past_valid=(past >= 0.5).mean(1), past_min=past.min(1),
            past_slope=full @ k / (k @ k), past_std=full.std(1), recent_break=rb)))
    return pd.concat(rows, ignore_index=True)

# ------------------------------------------------------------------ survival model + calibration
def person_period(d, now):
    """Discrete-time survival rows, using only outcomes already visible at period `now`."""
    seen = np.minimum(now - d.cohort.values, H); T = d["T"].values
    n = np.minimum(T + 1, seen); keep = np.repeat(np.arange(len(d)), n)
    k = np.concatenate([np.arange(1, m + 1) for m in n]) if len(n) else np.array([])
    return keep, k, (k == T[keep] + 1).astype(int)

def fit_hazard(d, now, feats):
    i, k, e = person_period(d, now)
    X = np.column_stack([d[feats].values[i], k]) if feats else k[:, None].astype(float)
    if e.min() == e.max(): return None
    return HistGradientBoostingClassifier(max_iter=80, learning_rate=0.08, max_leaf_nodes=8,
        min_samples_leaf=100, l2_regularization=1.0, early_stopping=False, random_state=0).fit(X, e)

def survival(m, d, feats):
    n = len(d); k = np.tile(np.arange(1, H + 1), n)
    X = np.column_stack([np.repeat(d[feats].values, H, axis=0), k]) if feats else k[:, None].astype(float)
    return np.cumprod(1 - m.predict_proba(X)[:, 1].reshape(n, H), axis=1)     # S[:,k-1] = P(T >= k)

def promise(S, c):                     # largest k with S(k) > c (S is non-increasing)
    return (S > c).sum(1)

def scores(S, T):                      # promise breaks iff S(T+1) > c, so the score is S(T+1)
    return np.where(T >= H, -1.0, S[np.arange(len(T)), np.minimum(T, H - 1)])

def threshold(v, w, level):            # weighted quantile; leftover mass sits at +infinity
    if level >= 1: return np.inf
    if level <= 0: return -1.0
    o = np.argsort(v); cw = np.cumsum(w[o]); j = np.searchsorted(cw, level - 1e-12)
    return v[o][j] if j < len(v) else np.inf

GRID = np.r_[np.linspace(0, 0.98, 99), 0.99, 0.995]

def selective_threshold(S, T, coh, level):
    """Smallest cut c whose broken share AMONG ISSUED promises is <= level on calibration cohorts.
    Cohorts count equally, and one extra cohort is added whose promises all break."""
    if level <= 0: return np.inf
    K = len(np.unique(coh)); w = 1 / pd.Series(coh).map(pd.Series(coh).value_counts()).values
    for c in GRID:
        L = promise(S, c); q = (w * (L > 0)).sum(); b = (w * (T < L)).sum()
        if q > 0 and (b + q / K) / (q + q / K) <= level: return c
    return np.inf

METHODS = ["one_date", "uncalibrated", "pooled", "cohort", "shelflife", "shelflife_fb"]

def evaluate(d, alpha=0.1, feats=FEATS, gamma=GAMMA):
    """Walk forward in time. Every quantity used at period t was observable at period t."""
    co = np.sort(d.cohort.unique()); by = {t: g for t, g in d.groupby("cohort")}
    out = []; m = None; since = 0; a = alpha; issued = {}; credited = set(); credit = 0.0
    for t in co:
        done = co[co <= t - H]
        if len(done) < MIN_FIT + K_CAL: continue
        cal, fit = done[-K_CAL:], done[:-K_CAL]
        if m is None or since >= REFIT:
            m = fit_hazard(d[d.cohort.isin(fit)], t, feats); since = 0
            if m is None: continue
        since += 1
        for s in [s for s in issued if s <= t - H and s not in credited]:   # delayed feedback
            q, b, real = issued[s]                      # (promised share, broken share, truly issued?)
            step = gamma * (alpha * q - b)
            if not real: step = max(step, 0.0); credit += step   # shadow promises may only restore trust
            a += step; credited.add(s)
        dc = d[d.cohort.isin(cal)]; Tc = dc["T"].values; Sc = survival(m, dc, feats); v = scores(Sc, Tc)
        n_c = dc.groupby("cohort")["T"].transform("size").values
        g = by[t]; S = survival(m, g, feats); T = g["T"].values; n = len(dc)
        wp = np.full(n, 1 / (n + 1)); wc = 1 / ((len(cal) + 1) * n_c)
        L = dict(one_date=np.full(len(g), max([0] + [k for k in range(1, H + 1) if (Tc >= k).mean() >= 1 - alpha])),
                 uncalibrated=promise(S, 1 - alpha - 1e-12),
                 pooled=promise(S, threshold(v, wp, 1 - alpha)),
                 cohort=promise(S, threshold(v, wc, 1 - alpha)),
                 shelflife=promise(S, selective_threshold(Sc, Tc, dc.cohort.values, alpha)))
        real = a > 0                                    # trust used up: issue nothing, keep a shadow record
        ls = promise(S, selective_threshold(Sc, Tc, dc.cohort.values, a if real else alpha))
        L["shelflife_fb"] = ls if real else np.zeros(len(g), int)
        issued[t] = ((ls > 0).mean(), np.mean(T < ls), real)
        for k, l in L.items():
            out.append(dict(cohort=t, method=k, n=len(g), miss=np.mean(T < l), length=l.mean(), given=(l > 0).mean(),
                            broken=(T < l).sum(), promised=(l > 0).sum(), oracle=T.mean(), alpha_t=a, credit=credit))
        S5 = S[:, 4]; out[-1].update(s5=S5, t5=(T >= 5).astype(int), margin=g.score.values)
    return pd.DataFrame(out)

def summarise(e, alpha=0.1):
    rows = []
    for k, g in e.groupby("method"):
        roll = g.miss.rolling(20).mean()
        rows.append(dict(method=k, kept=1 - g.miss.mean(), length=g.length.mean(), given=g.given.mean(),
            broken_if_given=g.broken.sum() / g.promised.sum() if g.promised.sum() else np.nan, bad_cohorts=(g.miss > 2 * alpha).mean(),
            worst_20=1 - roll.max(), oracle=g.oracle.mean(), cohorts=len(g)))
    return pd.DataFrame(rows)
