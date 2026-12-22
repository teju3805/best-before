"""Reproduce every number: python run_experiments.py [--sba]   (writes raw_results.csv, cohort_results.csv.gz, people.csv.gz)"""
import sys, itertools, numpy as np, pandas as pd
from joblib import Parallel, delayed
from sklearn.metrics import roc_auc_score
import shelflife as sl

CACHE = ".cache"
FEATURE_SETS = {"all": sl.FEATS, "score_only": ["score"],
                "no_history": ["score", "score_before", "cost", "density", "nbr_label"]}

def job(stream, kind, margin, seed, shock):
    P = sl.load_stream(stream, CACHE, seed, shock)
    d = sl.simulate(P, kind, margin, seed); tag = dict(stream=stream, model=kind, margin=margin, seed=seed, shock=shock)
    out, runs = [], []
    for fs, feats in FEATURE_SETS.items():
        if stream == "synthetic" and fs != "all": continue
        for alpha in ([0.1, 0.2] if fs == "all" and stream != "synthetic" else [0.1]):
            e = sl.evaluate(d, alpha, feats)
            if e.empty: continue
            r = e.dropna(subset=["s5"]); y = np.concatenate(r.t5.values); s = np.concatenate(r.s5.values)
            auc = roc_auc_score(y, s) if 0 < y.mean() < 1 else np.nan
            out.append(sl.summarise(e, alpha).assign(features=fs, alpha=alpha, auc5=auc,
                       auc5_score=roc_auc_score(y, np.concatenate(r.margin.values)) if 0 < y.mean() < 1 else np.nan, **tag))
            runs.append(e.drop(columns=["s5", "t5", "margin"]).assign(features=fs, alpha=alpha, **tag))
    return pd.concat(out), pd.concat(runs), d.assign(**tag)

if __name__ == "__main__":
    real = ["elec", "weather", "airlines"] + (["sba"] if "--sba" in sys.argv else [])
    jobs = [(s, k, m, r, 0.0) for s, k, m, r in itertools.product(real, ["logistic", "forest"], [0.0, 0.1, 0.2], range(3))]
    jobs += [("synthetic", "logistic", m, r, h) for m, r, h in itertools.product([0.0, 0.1, 0.2], range(100, 105), [0.0, 1.0, 2.0])]
    for s in real: sl.load_stream(s, CACHE)
    res = Parallel(n_jobs=2, verbose=1)(delayed(job)(*j) for j in jobs)
    pd.concat([r[0] for r in res]).to_csv("raw_results.csv", index=False)
    pd.concat([r[1] for r in res]).to_csv("cohort_results.csv.gz", index=False)
    pd.concat([r[2] for r in res]).to_csv("people.csv.gz", index=False)
    print("done", len(res))
