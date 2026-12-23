"""Recomputes the neighbour test for TIC 154904433.01 from two CSV files. Needs numpy and pandas only.
Put pixel_test_images_full_precision.csv and pixel_test_covariance.csv in the same folder.
Model per sector: light lost (49 pixels) = depth x star image; one depth for all sectors.
Pixel index n = 7*row + column. The covariance file holds the upper triangle."""
import pathlib, numpy as np, pandas as pd
H = pathlib.Path(__file__).resolve().parent
im = pd.read_csv(H / "pixel_test_images_full_precision.csv"); cv = pd.read_csv(H / "pixel_test_covariance.csv")
data = {}
for s, q in im.groupby("sector"):
    c = np.zeros((49, 49)); u = cv[cv.sector == s]
    c[u.pixel_i, u.pixel_j] = u.covariance; c[u.pixel_j, u.pixel_i] = u.covariance
    q = q.sort_values(["row", "column"])
    data[s] = (q.light_lost_e_per_s.to_numpy(), q.target_image_e_per_s.to_numpy(), q.target_image_moved_to_neighbour_e_per_s.to_numpy(), np.linalg.inv(c))
def fit(sectors, k):
    A = sum(data[s][k] @ data[s][3] @ data[s][k] for s in sectors); B = sum(data[s][k] @ data[s][3] @ data[s][0] for s in sectors)
    return sum(data[s][0] @ data[s][3] @ data[s][0] for s in sectors) - B * B / A, B / A, A ** -.5
S = list(data); t, d, e = fit(S, 1); n, _, _ = fit(S, 2)
print(f"target:    chi2 {t:.1f} for {49 * len(S)} pixels, depth {d * 1e6:.0f} +- {e * 1e6:.0f} ppm, SNR {d / e:.1f}")
print(f"neighbour: chi2 {n:.1f}, difference {n - t:+.1f} (pass mark 9)")
print("one sector left out:", {int(x): round(float(fit([s for s in S if s != x], 2)[0] - fit([s for s in S if s != x], 1)[0]), 1) for x in S})
print("chi2 by sector at the target:", {int(s): round(float(data[s][0] @ data[s][3] @ data[s][0] - 2 * d * (data[s][1] @ data[s][3] @ data[s][0]) + d * d * (data[s][1] @ data[s][3] @ data[s][1])), 1) for s in S})
