"""LEO-Vetter's test "inconsistent transit SNRs" (Kunimoto et al. 2025, leo-vetter 1.2.0, MIT licence) for TIC 154904433.01.
Formulas follow leo_vetter/main.py and individual.py: CHI = MES / sqrt(chi2 / (N - 1)), chi2 = sum((O - E)^2 / E). A signal fails if CHI < 7.8.
Then the same test on artificial planets with constant depth, placed at random phases in the same data.
Needs numpy, pandas, scipy and lightcurve.csv.gz in the same folder."""
import json, pathlib
import numpy as np, pandas as pd
H = pathlib.Path(__file__).resolve().parent
P, T0, DUR, LIMIT, N = 0.9036663, 2785.6686, 1.0266 / 24, 7.8, 400

def wmean(y, w): return (w * y).sum() / w.sum()
def wstd(y, w): return np.sqrt(wmean((y - wmean(y, w)) ** 2, w))

def leo(t, f, e, t0):
    ph = (t - t0 + P / 2) % P - P / 2; near = abs(ph) < DUR; inn = abs(ph) < DUR / 2; w = e ** -2.0
    zpt = wmean(f[~near], w[~near]); dep = zpt - wmean(f[inn], w[inn])
    lo, hi = np.searchsorted(t, t - DUR / 2, "left"), np.searchsorted(t, t + DUR / 2, "right"); wo = np.where(near, 0, w)
    cw, cy = np.r_[0, wo.cumsum()], np.r_[0, (wo * (f - 1)).cumsum()]; W = cw[hi] - cw[lo]; ok = ~near & (W > 0)
    b, be = 1 + (cy[hi] - cy[lo])[ok] / W[ok], W[ok] ** -0.5
    sw = wstd(f[ok], w[ok]); sr2 = wstd(b, be ** -2) ** 2 - (sw * np.sqrt((be ** 2).mean()) / np.sqrt((e[ok] ** 2).mean())) ** 2; sr = np.sqrt(max(sr2, 0))
    n = np.round((t - t0) / P).astype(int)[inn]; u, i, c = np.unique(n, return_inverse=True, return_counts=True)
    d = zpt - np.bincount(i, (w * f)[inn]) / np.bincount(i, w[inn]); err = np.sqrt(sw ** 2 / c + sr ** 2)
    mes = dep / np.sqrt(sw ** 2 / inn.sum() + sr ** 2 / len(u)); O, E = d / err, dep / err
    red = ((O - E) ** 2 / E).sum() / (len(u) - 1)
    return dict(CHI=mes / np.sqrt(red), MES=mes, transits=len(u), scatter=((O - E) ** 2).sum() / (len(u) - 1), depth=dep)

def biweight(t, y, use, width):
    """Tukey biweight running location, evaluated on a 1 h grid"""
    g = np.arange(t[0], t[-1] + 1 / 24, 1 / 24); r = np.full(len(g), np.nan); a, b = t[use], y[use]; lo, hi = np.searchsorted(a, g - width / 2), np.searchsorted(a, g + width / 2)
    for k, (i, j) in enumerate(zip(lo, hi)):
        if j - i < 6: continue
        x = b[i:j]; m = np.median(x)
        for _ in range(3):
            s = 6 * np.median(abs(x - m)) + 1e-12; v = np.clip(1 - ((x - m) / s) ** 2, 0, None) ** 2; m = (v * x).sum() / v.sum()
        r[k] = m
    q = np.isfinite(r); return np.interp(t, g[q], r[q])

def prepare(d, t0, how):
    out = []
    for _, s in d.groupby("sector"):
        t, y = s.time_btjd.to_numpy(), s.y.to_numpy(); use = abs((t - t0 + P / 2) % P - P / 2) > 0.75 * DUR
        if how == "biweight": f = y / biweight(t, y, use, 0.75)
        else:
            z = pd.Series(np.where(use, y, np.nan), index=pd.to_timedelta(t, unit="D")); f = y / z.rolling("6h", center=True, min_periods=4).median().interpolate(limit_direction="both").to_numpy()
        e = 1.4826 * np.median(abs(f[use] - np.median(f[use]))); k = (f < 1 + 4 * e) & (f > 1 - 6 * e); out.append((t[k], f[k], np.full(k.sum(), e)))
    return [np.concatenate(x) for x in zip(*out)]

def main():
    d = pd.read_csv(H / "lightcurve.csv.gz"); d["y"] = d.pdcsap_normalized; res = {}
    real = abs((d.time_btjd - T0 + P / 2) % P - P / 2) < 0.75 * DUR + d.exposure_s / 86400 / 2
    for how in ("biweight", "median"):
        o = leo(*prepare(d, T0, how), T0); q = d[~real].copy(); rng = np.random.default_rng(154904433)
        def trial(depth, t0):
            x = q.copy(); r = (x.exposure_s / 86400).to_numpy(); u = abs((x.time_btjd.to_numpy() - t0 + P / 2) % P - P / 2); r = np.minimum(r, DUR); L = (x.exposure_s / 86400).to_numpy()
            x["y"] = x.y * (1 - depth * np.clip((DUR + L) / 2 - u, 0, r) / L); return leo(*prepare(x, t0, how), t0)
        t0s = T0 + rng.uniform(0.12 * P, 0.88 * P, N); depth = o["depth"]
        for _ in range(3): depth *= o["MES"] / np.mean([trial(depth, a)["MES"] for a in t0s[:40]])     # same average strength as the real signal
        s = pd.DataFrame([trial(depth, a) for a in t0s]); s.round(4).to_csv(H / f"transit_consistency_artificial_{how}.csv", index=False)
        res[how] = dict(signal=o, artificial_depth_ppm=depth * 1e6, artificial_CHI_median=s.CHI.median(), artificial_CHI_5_95=[s.CHI.quantile(.05), s.CHI.quantile(.95)], artificial_fail_share=(s.CHI < LIMIT).mean(),
                        artificial_scatter_median=s.scatter.median(), share_scatter_at_least_signal=(s.scatter >= o["scatter"]).mean(), share_CHI_at_most_signal=(s.CHI <= o["CHI"]).mean(), trials=N, limit=LIMIT)
        r = res[how]; print(f"{how}: CHI {o['CHI']:.2f} ({'fails' if o['CHI'] < LIMIT else 'passes'}, limit {LIMIT}), MES {o['MES']:.2f}, {o['transits']} transits, scatter {o['scatter']:.2f} | constant artificial planets: median CHI {r['artificial_CHI_median']:.2f}, 5-95% {r['artificial_CHI_5_95'][0]:.2f} to {r['artificial_CHI_5_95'][1]:.2f}, mean MES {s.MES.mean():.2f}; {100 * r['artificial_fail_share']:.0f}% fail; scatter median {r['artificial_scatter_median']:.2f}, as large as the signal's in {100 * r['share_scatter_at_least_signal']:.0f}%")
    (H / "result_transit_consistency.json").write_text(json.dumps(res, indent=1, default=float))

if __name__ == "__main__":
    main()
