"""Check the TIC 154904433 signal from lightcurve.csv.gz alone. Needs Python 3 with numpy and pandas.

    python check_signal.py

1. Depth and signal-to-noise ratio of the dip at the published period in the detrended flux, for all
   sectors and for the three data sets.
2. The same statistic at 2,000 random phases.
3. The registered test: sectors 19, 20, 25 and 26, with the period, time, statistic and pass mark of
   registration_third_test.json, starting from the archive flux (pdcsap_normalized).
"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
P, T0, DUR = 0.9036663, 2785.669, 1.0266 / 24            # d, BTJD, d
SETS = {"2019-2020 (registered test)": (19, 20, 25, 26), "2021-2022 (blind test)": (40, 47, 52),
        "2022-2024 (discovery)": (59, 73, 74, 79, 86)}


def snr(d, t0):
    exposure = d.exposure_s.values / 86400
    phase = np.abs(((d.time_btjd.values - t0) / P + 0.5) % 1 - 0.5) * P
    inside = phase < 0.5 * (DUR + exposure)
    outside = (phase > 1.2 * DUR + exposure) & (phase < 4 * DUR)
    w, f = d.flux_err.values ** -2, d.flux_detrended.values
    depth = np.average(f[outside], weights=w[outside]) - np.average(f[inside], weights=w[inside])
    err = np.sqrt(1 / w[inside].sum() + 1 / w[outside].sum())
    return depth * 1e6, err * 1e6


def registered(d, reg, controls=2000):
    p0, t0, dur = reg["P"], reg["T0_btjd"], reg["dur_h"] / 24
    half = 0.5 * (dur + 0.5 / 24)
    sectors = [(g.time_btjd.values, g.pdcsap_normalized.values) for _, g in d.groupby("sector")]

    def best(center):
        rows = []
        for t, x in sectors:
            m = np.abs(((t - center) / p0 + 0.5) % 1 - 0.5) * p0 < half
            s = pd.Series(np.where(m, np.nan, x), index=pd.to_timedelta(t, unit="D"))
            flat = x / s.rolling("6h", center=True, min_periods=4).median().interpolate(limit_direction="both").to_numpy()
            q = flat[~m]
            noise = 1.4826 * np.median(np.abs(q - np.median(q)))
            keep = flat < 1 + 4 * noise
            rows.append((t[keep], flat[keep], noise))
        out = -np.inf
        for p in np.linspace(p0 - 1.5e-5, p0 + 1.5e-5, 31):
            a = b = 0
            for t, f, noise in rows:
                ph = np.abs(((t - center) / p + 0.5) % 1 - 0.5) * p
                i, o = ph < half, (ph > dur) & (ph < 4 * dur)
                if i.sum() >= 3:
                    v = noise ** 2 * (1 / i.sum() + 1 / o.sum())
                    a, b = a + (f[o].mean() - f[i].mean()) / v, b + 1 / v
            out = max(out, a / np.sqrt(b))
        return out
    rng = np.random.default_rng(reg["tic"])
    ctrl = []
    while len(ctrl) < controls:
        shift = rng.uniform(0, p0)
        if min(shift, p0 - shift) > 1.5 * dur:
            ctrl.append(best(t0 + shift))
    return best(t0), np.array(ctrl)


def main():
    d = pd.read_csv(HERE / "lightcurve.csv.gz")
    good = d[d.flux_detrended.notna()]
    for name, g in [("all 12 sectors", good)] + [(k, good[good.sector.isin(v)]) for k, v in SETS.items()]:
        depth, err = snr(g, T0)
        print(f"{name:28s} depth {depth:5.0f} +- {err:3.0f} ppm   SNR {depth / err:4.1f}")
    rng = np.random.default_rng(1)
    c = [np.divide(*snr(good, T0 + x)) for x in rng.uniform(0.1 * P, 0.9 * P, 2000)]
    print(f"2,000 random phases, all sectors: highest SNR {max(c):.1f}")
    reg = json.loads((HERE / "registration_third_test.json").read_text())
    obs, ctrl = registered(d[d.sector.isin(SETS["2019-2020 (registered test)"])], reg)
    print(f"registered test: SNR {obs:.2f} at the predicted times; {int((ctrl >= obs).sum())} of {len(ctrl)} random timings reach it "
          f"(highest {ctrl.max():.2f}); p = {(1 + (ctrl >= obs).sum()) / (len(ctrl) + 1):.4f}, pass mark {0.01}")


if __name__ == "__main__":
    main()
