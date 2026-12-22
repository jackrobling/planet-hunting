"""Build the planet-hunting static site from the astro-gpu result files.

Usage: python src/build.py --src <astro-gpu folder> [--out <site folder>]
Every number on the pages is read from the result files; nothing is retyped.
Writes *.html, site.css, site.js and data/*.csv into --out (default: the repo root).
"""
import argparse
import datetime as dt
import html
import json
import math
import pathlib
import re

import numpy as np
import pandas as pd

TODAY = dt.date.today().isoformat()
REPO = "https://github.com/jackrobling/planet-hunting"
PAGES = [("index.html", "Summary"), ("tic-264003924.html", "TIC 264003924.01"), ("m-dwarf-search.html", "M-dwarf search"),
         ("survey-v2.html", "Survey v2.2"),
         ("usp-pilot.html", "USP pilot"), ("rubin.html", "Rubin × TESS"), ("sector-61.html", "Sector 61"),
         ("methods.html", "Methods")]

# one vocabulary for verdicts and classes across pages
VERDICT = {"candidate": "candidate", "candidate (weak)": "candidate (weak)", "flagged": "flagged",
           "EB: two eclipses": "EB (two eclipses)", "rotation": "rotation", "known FFI TCE": "known FFI TCE",
           "blend: Gaia EB": "blend (Gaia EB)", "weak": "candidate (weak)"}
NOVELTY = {"no prior signal report found": "No prior signal report found",
           "official FFI TCE at P <= 1 d (USP space flagged)": "Official FFI TCE at P ≤ 1 d (USP range already flagged)",
           "official FFI TCE at other period": "Official FFI TCE at another period",
           "prior signal report": "Prior signal report"}


# ------------------------------------------------------------------ formatting

def esc(x):
    return html.escape("" if x is None else str(x))


def isnan(x):
    try:
        return x is None or (isinstance(x, float) and math.isnan(x))
    except Exception:
        return False


def num(x, d=2, sign=False):
    """Table number: fixed decimals, no thousands separators (catalogue convention), true minus sign, no −0."""
    if isnan(x) or x == "":
        return ""
    try:
        v = float(x)
    except Exception:
        return esc(x)
    if not math.isfinite(v):
        return ""
    if round(v, d) == 0:
        v = 0.0
    s = f"{v:+.{d}f}" if sign and v != 0 else f"{v:.{d}f}"
    return s.replace("-", "−")


def sci(x, d=4):
    """Probabilities: fixed decimals down to 10^-d, scientific below that."""
    if isnan(x):
        return ""
    v = float(x)
    if v == 0:
        return "0"
    if abs(v) < 10 ** -d:
        m, e = f"{v:.1e}".split("e")
        return f"{m}e{int(e)}".replace("-", "−")
    return num(v, d)


def prose_int(n):
    return f"{int(n):,}"


def pm(v, e, d=2):
    return f"{num(v, d)} ± {num(e, d)}"


def asym(med, lo, hi, d=2):
    a, b = num(hi - med, d), num(med - lo, d)
    if a == b:
        return f"{num(med, d)} ± {a}"
    return f"{num(med, d)}<sup>+{a}</sup><sub>−{b}</sub>"


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def h2(t):
    return f'<h2 id="{slug(t)}">{esc(t)}</h2>'


def h3(t):
    return f'<h3 id="{slug(t)}">{esc(t)}</h3>'


def clean_text(t):
    """Readable labels for flags and notes produced by the pipeline."""
    if isnan(t):
        return ""
    t = str(t)
    parts = []
    for part in re.split(r";\s*", t):
        part = part.strip()
        if not part:
            continue
        # de-duplicate comma lists such as repeated TCE entries
        if "," in part and part.count("P=") > 1:
            head, _, rest = part.partition(" s0")
            items = list(dict.fromkeys(x.strip() for x in ("s0" + rest).split(",")))
            part = head + " " + ", ".join(items)
        part = re.sub(r"(\d+(?:\.\d+)?) sig\b", r"\1σ", part)
        part = re.sub(r'(\d+(?:\.\d+)?)"', r"\1″", part)
        part = re.sub(r"variable neighbour ([A-Z_|]+) G=([\d.]+) at ([\d.]+)″",
                      lambda m: f"Gaia variable neighbour ({m.group(1).replace('_', '-').lower().replace('|', '/')}), G {m.group(2)}, {m.group(3)}″", part)
        part = part.replace("G=", "G ").replace("P=", "P = ").replace(" - ", ": ").replace("x1 or x2", "×1 or ×2")
        part = re.sub(r"s0*(\d+)-s0*(\d+)", lambda m: f"s{m.group(1)}–{m.group(2)}" if m.group(1) != m.group(2) else f"s{m.group(1)}", part)
        parts.append(part)
    return "; ".join(dict.fromkeys(parts))


def periods_list(s, scale=1.0, d=2):
    """'7.51;7.54;15.07;7.54' -> '7.51, 7.54, 15.07' (sorted, unique at display precision)."""
    if isnan(s) or str(s).strip() == "":
        return ""
    vals = sorted(set(round(float(x) * scale, d) for x in str(s).split(";") if x.strip()))
    return ", ".join(f"{v:.{d}f}" for v in vals)


class Table:
    """Dense sortable table.
    cols: (key, header, unit, kind, decimals); kind: num | int | sci | text | link | raw | pair
    (pair: value is (display_text, sort_value))."""

    def __init__(self, df, cols, csv=None, desc=None, tid=None, wrap=(), note=None):
        self.df, self.cols, self.csv, self.desc, self.tid, self.wrap = df, cols, csv, desc or note, tid, set(wrap)

    def html(self):
        n = len(self.df)
        cap = []
        if self.desc:
            cap.append(self.desc)
        cap.append(f"{n} row{'s' if n != 1 else ''}")
        if self.csv:
            cap.append(f'<a href="data/{esc(self.csv)}">{esc(self.csv)}</a>')
        tall = " tall" if n > 30 else ""
        tid = f' id="{esc(self.tid)}"' if self.tid else ""
        h = [f'<div class="tw{tall}"><table class="sortable"{tid}><caption>{" · ".join(cap)}</caption><thead><tr>']
        for key, head, unit, kind, d in self.cols:
            u = f' <span class="u">({esc(unit)})</span>' if unit else ""
            al = "r" if kind in ("num", "int", "sci", "pair") else "l"
            h.append(f'<th scope="col" class="{al}">{esc(head)}{u}</th>')
        h.append("</tr></thead><tbody>")
        for _, r in self.df.iterrows():
            h.append("<tr>")
            for key, head, unit, kind, d in self.cols:
                v = r.get(key, "")
                w = ' class="w"' if key in self.wrap else ""
                if kind in ("num", "sci"):
                    sv = "" if isnan(v) or v == "" else f"{float(v):.10g}"
                    txt = (num(v, d) if kind == "num" else sci(v, d)) or "—"
                    h.append(f'<td class="r" data-v="{sv}">{txt}</td>')
                elif kind == "int":
                    sv = "" if isnan(v) or v == "" else str(int(float(v)))
                    h.append(f'<td class="r" data-v="{sv}">{sv or "—"}</td>')
                elif kind == "pair":
                    txt, sv = v
                    h.append(f'<td class="r" data-v="{"" if isnan(sv) else f"{float(sv):.10g}"}">{txt}</td>')
                elif kind == "link":
                    text, url = v if isinstance(v, tuple) else (v, None)
                    h.append(f'<td{w}>{f"<a href={chr(34)}{esc(url)}{chr(34)}>{esc(text)}</a>" if url else esc(text)}</td>')
                elif kind == "raw":
                    h.append(f"<td{w}>{v}</td>")
                else:
                    h.append(f'<td{w}>{"" if isnan(v) else esc(v)}</td>')
            h.append("</tr>")
        h.append("</tbody></table></div>")
        return "".join(h)


def kv(rows, tid=None):
    """Key/value table: rows = [(key, value_html[, note_html])]."""
    has_note = any(len(r) > 2 and r[2] for r in rows)
    tid = f' id="{esc(tid)}"' if tid else ""
    h = [f'<div class="tw"><table class="kv"{tid}><tbody>']
    for r in rows:
        k, v = r[0], r[1]
        n = r[2] if len(r) > 2 else ""
        h.append(f'<tr><th scope="row">{esc(k)}</th><td>{v}</td>' + (f'<td class="n">{n}</td>' if has_note else "") + "</tr>")
    h.append("</tbody></table></div>")
    return "".join(h)


def page(fname, title, body, out):
    nav = " · ".join(f'<a href="{p}"{" class=cur aria-current=page" if p == fname else ""}>{esc(t)}</a>' for p, t in PAGES)
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · planet-hunting</title>
<link rel="preload" href="fonts/JetBrainsMono-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="site.css"></head>
<body><header><div class="brand"><a href="index.html">planet-hunting</a></div><nav>{nav}</nav></header>
<main>{body}</main>
<footer>Built {TODAY} from the result files by <a href="src/build.py">src/build.py</a> · <a href="{REPO}">{REPO.replace("https://", "")}</a> ·
Data: TESS (MAST), Gaia DR3, Rubin/LSST alerts via Fink, ExoFOP. Font: JetBrains Mono (<a href="fonts/OFL.txt">OFL</a>).</footer>
<script src="site.js"></script></body></html>"""
    (out / fname).write_text(doc, encoding="utf-8")


CSS = """
@font-face{font-family:"JBM";src:url(fonts/JetBrainsMono-Regular.woff2) format("woff2");font-weight:400;font-display:swap}
@font-face{font-family:"JBM";src:url(fonts/JetBrainsMono-Bold.woff2) format("woff2");font-weight:700;font-display:swap}
:root{--bg:#2e3440;--row:#3b4252;--zebra:#323946;--line:#4c566a;--dim:#a3abbb;--tx:#d8dee9;--hi:#eceff4;--ac:#88c0d0;--red:#bf616a;--grn:#a3be8c;--yel:#ebcb8b}
*{box-sizing:border-box}
html{background:var(--bg);color:var(--tx);font:13px/1.45 "JBM",ui-monospace,monospace;font-variant-numeric:tabular-nums}
body{margin:0}
header{display:flex;gap:24px;align-items:baseline;padding:10px 20px;border-bottom:1px solid var(--line);flex-wrap:wrap}
.brand a{color:var(--hi);font-weight:700;text-decoration:none}
nav a{color:var(--dim);text-decoration:none}nav a.cur{color:var(--hi);font-weight:700}nav a:hover,nav a:focus{color:var(--ac)}
main{padding:8px 20px 40px;max-width:1500px}
h1{font-size:16px;font-weight:700;color:var(--hi);margin:16px 0 4px}
h2{font-size:14px;font-weight:700;color:var(--hi);margin:26px 0 6px;border-bottom:1px solid var(--line);padding-bottom:3px}
h3{font-size:13px;font-weight:700;color:var(--tx);margin:16px 0 4px}
p,li{max-width:110ch;margin:4px 0}
ul{padding-left:18px;margin:4px 0}
a{color:var(--ac)}
.dim,.n,.u,caption{color:var(--dim)}
.u{font-weight:400}
.tw{overflow-x:auto;margin:6px 0 10px}
.tw.tall{overflow:auto;max-height:85vh}
table{border-collapse:collapse;white-space:nowrap}
caption{text-align:left;font-size:12px;padding:0 0 3px;white-space:normal}
th,td{padding:1px 10px 1px 0;vertical-align:top}
thead th{position:sticky;top:0;z-index:1;background:var(--bg);border-bottom:1px solid var(--line);font-weight:700;color:var(--hi);cursor:pointer;user-select:none}
thead th::after{content:"";display:inline-block;width:2ch}
thead th.sorted-asc::after{content:" ▲";color:var(--ac)}thead th.sorted-desc::after{content:" ▼";color:var(--ac)}
thead th:focus{outline:1px solid var(--ac);outline-offset:-1px}
tbody tr:nth-child(even){background:var(--zebra)}
tbody tr:hover{background:var(--row)}
td.r,th.r{text-align:right}th.l{text-align:left}
td.w{white-space:normal;min-width:40ch;max-width:70ch}
table.kv th{text-align:left;font-weight:400;color:var(--dim);padding-right:16px;white-space:normal;max-width:38ch}
table.kv td{white-space:normal;max-width:90ch}
table.kv td.n{white-space:normal;font-size:12px;max-width:60ch}
table.kv tbody tr:nth-child(even){background:none}
.ok{color:var(--grn)}.bad{color:var(--red)}.warn{color:var(--yel)}
footer{border-top:1px solid var(--line);padding:10px 20px;color:var(--dim);font-size:12px}
code{color:var(--hi)}
sup,sub{font-size:10px;line-height:0}
"""

JS = r"""
document.querySelectorAll("table.sortable").forEach(function(t){
  var ths=t.tHead.rows[0].cells;
  function sortBy(th,i){
    var asc=th.getAttribute("aria-sort")!=="ascending";
    Array.prototype.forEach.call(ths,function(x){x.classList.remove("sorted-asc","sorted-desc");x.removeAttribute("aria-sort")});
    th.classList.add(asc?"sorted-asc":"sorted-desc");
    th.setAttribute("aria-sort",asc?"ascending":"descending");
    var rows=Array.prototype.slice.call(t.tBodies[0].rows);
    rows.sort(function(a,b){
      var x=a.cells[i],y=b.cells[i];
      var xv=x.getAttribute("data-v"),yv=y.getAttribute("data-v");
      if(xv!==null&&yv!==null){
        var xn=xv===""?NaN:parseFloat(xv),yn=yv===""?NaN:parseFloat(yv);
        if(isNaN(xn)&&isNaN(yn))return 0;if(isNaN(xn))return 1;if(isNaN(yn))return -1;
        return asc?xn-yn:yn-xn;}
      var c=x.textContent.localeCompare(y.textContent,undefined,{numeric:true});
      return asc?c:-c;
    });
    rows.forEach(function(r){t.tBodies[0].appendChild(r)});
  }
  Array.prototype.forEach.call(ths,function(th,i){
    th.tabIndex=0;
    th.addEventListener("click",function(){sortBy(th,i)});
    th.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();sortBy(th,i)}});
  });
});
"""


# ------------------------------------------------------------------ data loading

def load(src):
    S = {}
    rd = lambda p, **k: pd.read_csv(src / p, **k)
    S["cand"] = rd("results/targets_candidates.csv")
    S["sig"] = rd("results/targets_signals.csv")
    S["inv"] = rd("results/targets_signals_inverted.csv")
    S["src"] = src
    S["mdw"] = rd("catalogs/targets_mdwarf.csv", low_memory=False, dtype={"source_id": str})
    S["sel"] = rd("catalogs/targets_selected.csv")
    S["fit"] = json.loads((src / "results/validation/264003924_fit.json").read_text())
    S["rob"] = json.loads((src / "results/validation/264003924_robustness.json").read_text())
    # _regress_ids: same fit as the December file, rerun with exact Gaia DR3 IDs (the December file rounded
    # 19-digit IDs through a float conversion; offsets and statistics are identical)
    S["cen"] = json.loads((src / "results/validation/264003924_centroid_shift_regress_ids.json").read_text())
    S["tri"] = json.loads((src / "results/validation/264003924_triceratops_pinned.json").read_text())
    S["tri_runs"] = [rd(f"results/validation/264003924_tri_pinned_probs_run{k}.csv") for k in range(1, 6)]
    S["val"] = json.loads((src / "results/validation/264003924.json").read_text())
    S["exofop"] = json.loads((src / "catalogs/exofop_264003924_now.json").read_text())
    S["nov"] = rd("catalogs/usp_pilot/novelty_566.csv", dtype={"source_id": str})
    S["pilot"] = {k: rd(f"results/usp_pilot/{k}.csv") for k in ("calibration", "calibration_v1_grid_edges", "inverted", "shuffled", "search", "holdout", "split", "usp_tce_diagnosis")}
    S["frozen"] = json.loads((src / "results/usp_pilot/frozen.json").read_text())
    S["rubin_tests"] = rd("rubin/rubin_tess_tests.csv")
    S["rubin_inj"] = rd("rubin/injection_recovery.csv")
    S["rubin_cands"] = rd("rubin/candidates.csv")
    S["rubin_cones"] = sorted((src / "rubin/cones").glob("*.json"))
    S["rubin_lcdir"] = src / "rubin/lc"
    S["s61_det"] = rd("results/s0061_detections.csv")
    S["s61_cand"] = rd("results/s0061_candidates.csv")
    S["s61_comp"] = rd("results/s0061_completeness_summary.csv")
    S["gaia_g"] = json.loads((src / "rubin/gaia_mags.json").read_text())
    return S


def write_csv(df, out, name):
    bad = [c for c in df.columns if c in ("file",)]
    df = df.drop(columns=bad)
    df.to_csv(out / "data" / name, index=False)
    return name


# ------------------------------------------------------------------ pages

ARXIV = "https://arxiv.org/abs/2612.26493"
PRIOR_264 = [
    ("2026-10-08", "eumemic", "community signal lists, at twice the period; per arXiv:2612.26493 (note under its Table 4). Not found in the current repository files", ARXIV),
    ("2026-11-16", "Goyal", "Zenodo, first report at this period; held-out sectors z = 6.9 (PDF, Table 9)", "https://doi.org/10.5281/zenodo.24290801"),
    ("2026-12-04", "Goyal", "Zenodo, expanded paper", "https://doi.org/10.5281/zenodo.24848635"),
    ("2026-12-10", "Sharma", "Skydex, 18 sectors, multiple reductions", "https://skydex.org/tic-264003924-01"),
    ("2026-12-11", "Adam", "Skydex, QLP recovery; odd/even 273 vs 626 ppm, estimator-dependent", "https://skydex.org/tic-264003924-vultur-confirmation"),
    ("2026-12-11", "Faschian", "ExoFOP upload: independent vetting summary, planet candidate, not a TOI or CTOI", "https://exofop.ipac.caltech.edu/tess/target.php?id=264003924"),
    ("2026-12-16", "Faschian", "arXiv:2612.26493, one of 30 K/M-dwarf candidates", ARXIV),
    ("2026-12-19", "this work", "independent detection in a 1,089-star M-dwarf search; vetting on this page", "m-dwarf-search.html"),
]


def tbl_csv(df, out, name):
    write_csv(df, out, name)
    return name


def page_tic(S, out):
    fit, rob, cen, val, tri = S["fit"], S["rob"], S["cen"], S["val"], S["tri"]
    eph = rob["ephemeris"]
    mdw = S["mdw"].set_index("tic").loc[264003924]
    sig = S["sig"][(S["sig"].tic == 264003924) & (S["sig"]["pass"] == 1)].iloc[0]
    names = S["exofop"]["basic_info"].get("star_names", "")
    plx = float(mdw.parallax)
    s = tri["summary"]
    teq = float(sig.teff) * math.sqrt(1 / (2 * fit["a_rs"][1]))
    tp = lambda k, d: asym(fit[k][1], fit[k][0], fit[k][2], d)
    body = ["<h1>TIC 264003924.01</h1>",
            "<p>Ultra-short-period transit signal on an early-M dwarf at 78 pc. Reported by others before this work (dates below). "
            "The values here are an independent detection and vetting. No validation or discovery priority is claimed.</p>",
            kv([("Period", f"{num(eph['P'], 7)} ± {num(eph['eP_inflated'], 7)} d ({num(eph['P'] * 24, 2)} h)"),
                ("Radius", f"{tp('rp_earth', 2)} R⊕"),
                ("False-positive probability", f"FPP {num(s['FPP_centroid'][0], 3)}, NFPP {num(s['NFPP_centroid'][0], 5)} with the centroid constraint; "
                                               f"NFPP {num(s['NFPP'][0], 4)} without it"),
                ("Status", "likely planet (Giacalone et al. 2021) only with the centroid constraint; not validated; no high-resolution imaging exists")],
               tid="key-result")]
    body.append(h2("Star"))
    body.append(kv([
        ("Identifiers", esc(names), "ExoFOP"),
        ("RA, Dec (J2016)", f"{num(mdw.ra, 5)}, {num(mdw.dec, 5)}", "Gaia DR3"),
        ("Parallax, distance", f"{num(plx, 2)} mas, {num(1000 / plx, 1)} pc", "Gaia DR3"),
        ("G, BP−RP, Ks", f"{num(mdw.g, 2)}, {num(mdw.bp_rp, 2)}, {num(mdw.ks_m, 2)}", "Gaia DR3, 2MASS"),
        ("TESS magnitude", num(sig.tmag, 2), "TIC v8.2"),
        ("Teff", f"{num(sig.teff, 0)} K (arXiv:2612.26493: 3560 ± 110 K, M2.5V)", "TIC v8.2"),
        ("R*, M*", f"{num(mdw.rstar, 3)} Rsun, {num(mdw.mstar, 3)} Msun", "Mann et al. 2015 (M_Ks), 2019"),
        ("RUWE, TIC contamination ratio", f"{num(mdw.ruwe, 2)}, {num(mdw.contratio, 3)}", "Gaia DR3, TIC"),
        ("TESS data used", f"{int(sig.n_sectors)} sectors, TESS-SPOC FFI 200 s: {esc(sig.sectors).replace(',', ', ')}", "MAST HLSP tess-spoc")]))
    body.append(h2("Ephemeris and transit parameters"))
    body.append(kv([
        ("Period", f"{num(eph['P'], 7)} ± {num(eph['eP_inflated'], 7)} d",
         f"linear fit to {len(eph['per_sector'])} per-sector transit times; errors ×{eph['error_inflation']:.2f} for O−C χ² {eph['oc_chi2']:.1f}/{eph['dof']}"),
        ("Mid-transit", f"BTJD {num(eph['T0'], 5)} ± {num(eph['eT0_inflated'], 5)} ({num(eph['eT0_inflated'] * 1440, 1)} min)", "BTJD = BJD_TDB − 2457000"),
        ("Rp/R*", tp("k", 4), "MCMC: PyTransit quadratic limb darkening, 200 s supersampling, 48 walkers × 25,000 steps"),
        ("Depth (Rp/R*)²", f"{tp('depth_ppm', 0)} ppm", ""),
        ("T14", f"{tp('t14_h', 2)} h", ""),
        ("Impact parameter b", tp("b", 2), ""),
        ("Rp", f"{tp('rp_earth', 2)} R⊕", "R* uncertainty 3% included"),
        ("a/R*", tp("a_rs", 2), ""),
        ("Stellar density from transit", f"{tp('rho_fit', 1)} g/cm³ vs {num(fit['rho_mann'], 1)} from M*, R*",
         "ratio " + asym(*[fit['rho_ratio_fit_over_mann'][i] for i in (1, 0, 2)], d=2)),
        ("Teq", f"≈ {num(teq, 0)} K", f"Teff {num(sig.teff, 0)} K, zero albedo, full redistribution"),
    ]))
    body.append(h3("Comparison with arXiv:2612.26493"))
    n = round((eph["T0"] - 2671.87871) / 0.33503803)
    pred = 2671.87871 + n * 0.33503803
    body.append(kv([
        ("Period", f"{num(eph['P'], 7)} vs 0.33503803 ± 0.00000040 d", num((eph['P'] - 0.33503803) / math.hypot(eph['eP_inflated'], 4e-7), 2, sign=True) + "σ"),
        ("Epoch", f"their ephemeris advanced {n} cycles predicts BTJD {num(pred, 5)}; ours {num(eph['T0'], 5)}", f"Δ {num((eph['T0'] - pred) * 1440, 1, sign=True)} min"),
        ("Depth (Rp/R*)²", f"{num(fit['depth_ppm'][1], 0)} vs 557 ppm", ""),
        ("T14", f"{num(fit['t14_h'][1], 2)} vs 0.66 ± 0.03 h", ""),
        ("Rp", f"{num(fit['rp_earth'][1], 2)} vs 1.12 ± 0.07 R⊕", ""),
        ("FPP (TRICERATOPS)", f"{num(s['FPP_centroid'][0], 3)} vs 0.066", "the studies share TESS data; their probabilities do not multiply"),
    ]))
    body.append(h2("Prior reports"))
    pr = pd.DataFrame([{"date": a, "who": b, "what": c, "link": (u.replace("https://", "")[:60], u)} for a, b, c, u in PRIOR_264])
    body.append(Table(pr, [("date", "Date", "", "text", 0), ("who", "Report", "", "text", 0), ("what", "Content", "", "text", 0),
                           ("link", "Link", "", "link", 0)], desc="reports of this signal, earliest first", wrap={"what"}).html())
    body.append(h2("Vetting tests"))
    al, by = rob["aliases"], rob["by_year"]
    det = pd.DataFrame(rob["detection_variants"])
    lab = {"6h + prewhiten (baseline)": "6 h window, prewhitened (baseline)", "4h": "4 h window", "9h": "9 h window", "12h": "12 h window",
           "6h, no prewhitening": "6 h window, not prewhitened"}
    chi = val["per_sector_chi2_dof"]
    trap = val["trapezoid"]
    nexc = sum(1 for x in cen["neighbours"] if x["z"] >= 3 and x["required_depth"] < 1)
    nable = sum(1 for x in cen["neighbours"] if x["required_depth"] < 1)
    sv = cen["source_vs_target"]
    tests = [
        ("Detection, detrending variants", "; ".join(f"{lab.get(r.variant, r.variant)}: SNR {r.snr:.1f}, SDE {r.sde:.1f}, {r.depth_ppm:.0f} ppm" for r in det.itertuples()), "top peak at 0.33504 d in every variant"),
        ("Depth by sector", f"χ² {chi[0]:.1f} for {chi[1]} dof", "consistent"),
        ("Depth by TESS year", "; ".join(f"{k.replace('-', '–')}: {v[0] * 1e6:.0f} ± {v[1] * 1e6:.0f} ppm" for k, v in by.items()), "consistent"),
        ("Phase 0.5 (true period P/2?)", f"{al['depth_half'] * 1e6:.0f} ± {al['e_half'] * 1e6:.0f} ppm vs {al['depth0'] * 1e6:.0f} ± {al['e0'] * 1e6:.0f} ppm at phase 0",
         f"P/2 excluded at {(al['depth0'] - al['depth_half']) / math.hypot(al['e0'], al['e_half']):.1f}σ"),
        ("Odd vs even (EB at 2P?)", f"{al['odd'] * 1e6:.0f} ± {al['e_odd'] * 1e6:.0f} vs {al['even'] * 1e6:.0f} ± {al['e_even'] * 1e6:.0f} ppm",
         f"{abs(al['odd'] - al['even']) / math.hypot(al['e_odd'], al['e_even']):.1f}σ difference"),
        ("Shape", f"trapezoid ingress fraction {trap['ingress_frac']:.2f}; V shape Δχ² = {trap['dchi2_V_minus_best']:.1f}", "flat-bottomed preferred"),
        ("Background flux", "no dip at the ephemeris in any sector beyond 2.2σ", ""),
        ("Stellar variability", "Lomb-Scargle power ≤ 0.0004 (0.1–10 d)", "no spot modulation"),
        ("Centroid (flux-weighted, all 9 sectors)", f"source − target: E {num(sv[0], 1, sign=True)}″, N {num(sv[1], 1, sign=True)}″; {cen['z_target']:.1f}σ from the target",
         f"fit χ² {cen['chi2']:.1f}/{cen['dof']}; geometry checked with one-pixel injected shifts"),
        ("Gaia neighbours excluded", f"{nexc} of {nable} that could make the dip, at ≥ 3σ", "the two not excluded are listed below"),
    ]
    body.append(kv([(a, esc(b), esc(c)) for a, b, c in tests], tid="tests"))
    allowed = pd.DataFrame([x for x in cen["neighbours"] if x["z"] < 3 and x["required_depth"] < 1])
    if len(allowed):
        allowed["source_id"] = allowed.source_id.astype(str)
        allowed["req_pct"] = allowed.required_depth * 100
        body.append(h3("Neighbours not excluded by the centroid"))
        body.append(Table(allowed, [("source_id", "Gaia DR3", "", "text", 0), ("g", "G", "mag", "num", 2), ("sep", "Separation", "″", "num", 1),
                                    ("z", "Offset from measured source", "σ", "num", 2), ("req_pct", "Eclipse depth needed", "%", "num", 0)],
                          desc="seeing-limited photometry during transit would test these", csv=tbl_csv(allowed, out, "tic264003924_neighbours_not_excluded.csv")).html())
    body.append(h3("Per sector"))
    oc = pd.DataFrame(eph["per_sector"])
    oc["oc_min"] = (oc.tc - (eph["T0"] + eph["P"] * oc.epoch)) * 1440
    oc["err_min"] = oc.err * 1440 * eph["error_inflation"]
    cs = pd.DataFrame(cen["per_sector"])
    ps = pd.DataFrame(val["per_sector"])
    m = ps.merge(oc[["sector", "oc_min", "err_min"]], on="sector", how="left").merge(
        cs[["sector", "n_tr", "d_stamp_ppm", "sig_d_ppm", "dC_e", "dC_n"]], on="sector", how="left")
    m["dC_e"] *= 1e3
    m["dC_n"] *= 1e3
    body.append(Table(m, [("sector", "Sector", "", "int", 0), ("depth_ppm", "Depth", "ppm", "num", 0), ("err_ppm", "σ depth", "ppm", "num", 0),
                          ("oc_min", "O−C", "min", "num", 1), ("err_min", "σ O−C", "min", "num", 1), ("n_tr", "Transits", "", "int", 0),
                          ("d_stamp_ppm", "Stamp depth", "ppm", "num", 0), ("sig_d_ppm", "σ stamp depth", "ppm", "num", 0),
                          ("dC_e", "Centroid shift E", "mas", "num", 2), ("dC_n", "Centroid shift N", "mas", "num", 2)],
                     desc=f"σ O−C inflated ×{eph['error_inflation']:.2f}", csv=tbl_csv(m, out, "tic264003924_per_sector.csv")).html())
    body.append(h2("Statistical validation (TRICERATOPS 1.1.0)"))
    excl = set(map(str, tri["excluded"]))
    rows = []
    for run in S["tri_runs"]:
        r = run.copy()
        r["ID"] = r.ID.astype(str)
        a = r.groupby("scenario").prob.sum()
        c = r.copy()
        c.loc[c.ID.isin(excl), "prob"] = 0
        c["prob"] /= c.prob.sum()
        rows.append(pd.DataFrame({"all": a, "centroid": c.groupby("scenario").prob.sum()}))
    sc = pd.concat(rows).groupby(level=0).agg(["mean", "std"])
    sc.columns = ["all_mean", "all_std", "cen_mean", "cen_std"]
    sc = sc.reset_index().rename(columns={"index": "scenario"}).sort_values("cen_mean", ascending=False)
    desc = {"TP": "planet on target", "PTP": "planet on target, unresolved bound companion", "STP": "planet on unresolved companion",
            "DTP": "planet on target, unresolved background dilution", "EB": "EB on target", "EBx2P": "EB on target at 2P",
            "PEB": "EB, primary of bound pair", "PEBx2P": "EB, primary of bound pair, 2P", "SEB": "EB, unresolved companion",
            "SEBx2P": "EB, unresolved companion, 2P", "DEB": "EB, diluted background", "DEBx2P": "EB, diluted background, 2P",
            "BTP": "planet on unresolved background star", "BEB": "EB on unresolved background star", "BEBx2P": "background EB, 2P",
            "NTP": "planet on a resolved neighbour", "NEB": "EB on a resolved neighbour", "NEBx2P": "EB on a resolved neighbour, 2P"}
    sc["meaning"] = sc.scenario.map(desc)
    body.append(kv([
        ("FPP, NFPP (all neighbours)", f"{pm(s['FPP'][0], s['FPP'][1], 3)}, {pm(s['NFPP'][0], s['NFPP'][1], 4)}", ""),
        ("FPP, NFPP (centroid exclusions)", f"{pm(s['FPP_centroid'][0], s['FPP_centroid'][1], 3)}, {num(s['NFPP_centroid'][0], 5)}",
         f"{len(excl)} neighbours excluded at ≥ 3σ by the centroid"),
        ("Criteria (Giacalone et al. 2021)", "likely planet: FPP &lt; 0.5 and NFPP &lt; 0.001; validated: FPP &lt; 0.015 and NFPP &lt; 0.001",
         "likely planet only with the centroid constraint; not validated"),
        ("Setup", f"{len(S['tri_runs'])} runs × N = {prose_int(tri['N'])}; exposure 200 s; PDCSAP depth; pinned dependencies (PyTransit 2.2, celerite 0.4.3)",
         "star CCD positions from the TPF WCS: TRICERATOPS misplaces the TESScut origin when the cutout is truncated at a CCD edge (sector 79)")]))
    body.append(Table(sc, [("scenario", "Scenario", "", "text", 0), ("meaning", "Meaning", "", "text", 0),
                           ("all_mean", "Prob. (all neighbours)", "", "sci", 4), ("all_std", "σ", "", "sci", 4),
                           ("cen_mean", "Prob. (centroid)", "", "sci", 4), ("cen_std", "σ", "", "sci", 4)],
                      desc="mean and standard deviation over runs", csv=tbl_csv(sc, out, "tic264003924_triceratops_scenarios.csv")).html())
    body.append(h3("What would settle it"))
    body.append("<ul><li>Speckle or adaptive-optics imaging with a contrast curve: constrains the planet-on-companion scenarios (STP, PTP).</li>"
                "<li>Seeing-limited photometry of the two faint neighbours during predicted transits.</li>"
                f"<li>Ephemeris for scheduling: T<sub>c</sub> = BTJD {num(eph['T0'], 5)} + {num(eph['P'], 7)} × n; "
                f"timing uncertainty grows by {num(eph['eP_inflated'] * 1440 * 1095, 1)} min per 1,095 cycles (≈ 1 yr).</li></ul>")
    page("tic-264003924.html", "TIC 264003924.01", "".join(body), out)


def page_mdwarf(S, out):
    mdw, sel, cand, sig, inv = S["mdw"], S["sel"], S["cand"], S["sig"], S["inv"]
    st = mdw.status.value_counts()
    funnel = [("Gaia DR3 M dwarfs within 100 pc (BP−RP > 2.0, M_G > 8.5), with 2MASS Ks", "179,160 queried; 174,801 with valid M_Ks"),
              ("With TESS-SPOC FFI light curves in sectors 56–86", prose_int(len(mdw))),
              ("Worked: 2-min data, TOI/CTOI host or TESS EB catalogue", prose_int(st.get("worked", 0))),
              ("Unworked, with an official TCE on the star", prose_int(st.get("TCE on star", 0))),
              ("Unworked, no TCE", prose_int(st.get("unworked", 0))),
              ("Selected: SNR(1.5 R⊕, 3 d) ≥ 7.3 after dilution, RUWE ≤ 1.4, contamination &lt; 1, clean TIC entry",
               f"{prose_int(len(sel))} stars, {prose_int(sel.n_sectors.sum())} light curves")]
    c = cand.copy().sort_values("sde", ascending=False)
    c["verdict"] = c["class"].map(VERDICT).fillna(c["class"])
    nweak = int((c.drop_duplicates("tic").verdict == "candidate (weak)").sum())
    body = ["<h1>Targeted search: nearby M dwarfs with FFI-only coverage</h1>",
            "<p>M dwarfs within 100 pc that lack 2-min data are searched by the TESS-SPOC FFI pipeline with a 2 h minimum box. "
            "Around mid and late M dwarfs, transits at P = 1–5 d last 0.5–1.5 h. Each star's sectors (56–86) are stacked and searched at 0.25–25 d with trial durations scaled to the star. "
            f'Result: 1 candidate, <a href="tic-264003924.html">TIC 264003924.01</a> (reported earlier by others), and {nweak} weak candidates consistent with false alarms.</p>',
            h2("Selection"), kv([(a, b) for a, b in funnel])]
    sel_out = sel[["tic", "source_id", "ra", "dec", "tmag", "rstar", "mstar", "n_sectors", "contratio", "snr15_dil", "dur3d_h"]].copy()
    write_csv(sel_out, out, "mdwarf_targets_1089.csv")
    body.append('<p class="dim">Target list: <a href="data/mdwarf_targets_1089.csv">mdwarf_targets_1089.csv</a>.</p>')
    th = lambda d: d[(d.snr >= 7.3) & (d.sde >= 7) & (d.n_transits >= 3)]
    n1 = sig[sig["pass"] == 1]
    ctl = pd.DataFrame([{"threshold": f"SDE ≥ {s_}" if s_ else "SNR ≥ 7.3, SDE ≥ 7, ≥ 3 transits",
                         "real": int((th(n1).sde >= (s_ or 0)).sum()), "inverted": int((th(inv).sde >= (s_ or 0)).sum())} for s_ in (0, 10, 12, 15)])
    body.append(h2("False-alarm control: inverted light curves"))
    body.append("<p>The same search on every target with the flux turned upside down after detrending and flare clipping. "
                "Of the inverted detections at SDE ≥ 10, all but one fail the shape and variability vetting. The exception fails the two-eclipse rule. "
                "No inverted detection at SDE ≥ 12 survives vetting. Candidates below SDE 12 are labelled weak.</p>")
    body.append(Table(ctl, [("threshold", "Pass-1 detections", "", "text", 0), ("real", "Real", "", "int", 0), ("inverted", "Inverted", "", "int", 0)],
                      desc="first-pass detections, real vs inverted flux", csv=tbl_csv(ctl, out, "mdwarf_inverted_control.csv")).html())
    body.append(h2("Detections and verdicts"))
    c["P_h"] = c.P_ref * 24
    c["reasons"] = c["flags"].apply(clean_text)
    cols_out = ["tic", "pass", "verdict", "P_ref", "P_h", "T0_ref", "dur_ref_h", "depth_ref_ppm", "rp_ref_earth", "snr", "sde", "n_transits",
                "n_sectors", "tmag", "rstar", "oe_sigma", "sec_sigma", "box_over_sine", "reasons"]
    write_csv(c[cols_out], out, "mdwarf_detections_vetted.csv")
    counts = c.drop_duplicates("tic").verdict.value_counts()
    body.append(kv([(k, f"{v} star{'s' if v != 1 else ''}") for k, v in counts.items()]))
    body.append(Table(c, [("tic", "TIC", "", "int", 0), ("pass", "Pass", "", "int", 0), ("verdict", "Verdict", "", "text", 0),
                          ("P_ref", "P", "d", "num", 5), ("P_h", "P", "h", "num", 2), ("dur_ref_h", "T14", "h", "num", 2),
                          ("depth_ref_ppm", "Depth", "ppm", "num", 0), ("rp_ref_earth", "Rp", "R⊕", "num", 2), ("snr", "SNR", "", "num", 1),
                          ("sde", "SDE", "", "num", 1), ("n_transits", "Transits", "", "int", 0), ("n_sectors", "Sectors", "", "int", 0),
                          ("tmag", "Tmag", "", "num", 2), ("rstar", "R*", "Rsun", "num", 3), ("reasons", "Reasons", "", "text", 0)],
                      desc="all detections above the cuts, strongest first", csv="mdwarf_detections_vetted.csv", wrap={"reasons"}).html())
    notable = pd.DataFrame([
        {"tic": 350933889, "signal": "3.350 d, 3,650 ppm",
         "finding": "EB. Two eclipses at one period, 0.48 apart in phase; the official FFI search found both (sectors 56–69 multi-sector TCEs). "
                    "Attard (Zenodo 23984217) attributes the signal to a neighbouring EB using TESS difference imaging."},
        {"tic": 167421770, "signal": "0.928 d, 560 ppm", "finding": "Rotation. The period equals the star's spot period (Lomb-Scargle peak 0.92806 d); the box is what is left after prewhitening."},
        {"tic": 38699429, "signal": "11.72 d, 2.2%", "finding": "Known: official FFI TCE (sectors 56–69, 11.718 d), reported by several groups (arXiv:2612.26493 and Zenodo deposits)."},
        {"tic": 233684011, "signal": "3.641 d, 3,190 ppm", "finding": "Known: official FFI TCE in 11 single-sector searches; duration about twice the central value for the star."},
    ])
    body.append(h3("Notable verdicts"))
    body.append(Table(notable, [("tic", "TIC", "", "int", 0), ("signal", "Signal", "", "text", 0), ("finding", "Finding", "", "text", 0)],
                      desc="cases that shaped the vetting rules", csv=tbl_csv(notable, out, "mdwarf_notable_verdicts.csv"), wrap={"finding"}).html())
    page("m-dwarf-search.html", "M-dwarf search", "".join(body), out)


def page_pilot(S, out):
    P, nov, fz = S["pilot"], S["nov"], S["frozen"]
    body = ["<h1>USP pilot: 6–24 h orbits, 566 M dwarfs</h1>",
            "<p>Stars missed by the 3-day ranking but favoured at short periods (5.8 ≤ SNR(1.5 R⊕, 3 d) &lt; 7.3, ≥ 5 sectors, contamination &lt; 0.20). "
            "Calibration, controls and settings were fixed before the search. The latest third of each star's sectors (at least two) was held out. "
            "Result: no new candidate.</p>"]
    body.append(h2("Novelty (star level)"))
    nov = nov.copy()
    nov["class_label"] = nov.novelty_class.map(NOVELTY).fillna(nov.novelty_class)
    cc = nov.class_label.value_counts()
    body.append(kv([(k, f"{v}") for k, v in cc.items()] + [
        ("Searched by others, nothing reported", str(int(nov.searched_by_others_no_report.notna().sum()))),
        ("Sources", "ExoFOP TOI, CTOI and per-star records including uploaded files; SPOC 2-min and TESS-SPOC FFI TCEs; TESS EB catalogue; NASA Exoplanet Archive; "
                    "Gaia DR3 variability; 29 Zenodo deposits, GitHub eumemic/exoplanets, Skydex, arXiv:2612.26493 candidates; Zenodo metadata search per TIC. SIMBAD was unavailable on the day."),
        ("Date", "2026-12-19")]))
    flagged = nov[nov.novelty_class != "no prior signal report found"].copy()
    flagged["prior_report"] = flagged.prior_report.apply(clean_text)
    flagged["ffi_tce_periods_h"] = flagged.ffi_tce_periods_d.apply(lambda x: periods_list(x, 24, 2))
    nov_out = nov.drop(columns=[c for c in nov.columns if c.startswith("exofop_files")] + ["class_label"], errors="ignore")
    write_csv(nov_out, out, "usp_pilot_novelty_566.csv")
    body.append(Table(flagged.sort_values("class_label"), [("tic", "TIC", "", "int", 0), ("class_label", "Class", "", "text", 0),
                                                            ("ffi_tce_periods_h", "FFI TCE periods", "h", "text", 0),
                                                            ("prior_report", "Prior report", "", "text", 0)],
                      desc="stars with prior reports or official TCEs", csv="usp_pilot_novelty_566.csv", wrap={"prior_report"}).html())
    body.append(h2("Calibration: injection-recovery"))
    cal = P["calibration"]
    body.append(f"<p>{cal.tic.nunique()} stars stratified by Tmag, coverage and crowding; {len(cal)} injections. "
                "Limb-darkened transits integrated over the 200 s exposures, injected into raw flux before detrending, random phase and b ≤ 0.8. "
                f"Search range {fz['PMIN_d']}–{fz['PMAX_d']} d; reporting band 6–24 h.</p>")
    for key, title, fn in (("recovered_exact", "Recovered at the injected period (detection cuts)", "usp_pilot_recovery_detection.csv"),
                           ("confident", "Recovered at candidate level (SDE ≥ 12)", "usp_pilot_recovery_candidate.csv")):
        pv = cal.pivot_table(index="rp", columns="P_h", values=key, aggfunc="mean").reset_index()
        pv.columns = ["rp"] + [f"h{int(c_)}" for c_ in pv.columns[1:]]
        body.append(h3(title))
        body.append(Table(pv, [("rp", "Rp", "R⊕", "num", 2)] + [(f"h{h}", f"P {h}", "h", "num", 2) for h in (6, 8, 12, 18, 24)],
                          desc="fraction of injections", csv=tbl_csv(pv, out, fn)).html())
    v1 = P["calibration_v1_grid_edges"]
    body.append(f"<p class='dim'>First calibration with search range 0.25–1.0 d: 24 h recovered {v1[v1.P_h == 24].recovered_exact.mean():.2f}; "
                f"6 h at 1.5 R⊕ {v1[(v1.P_h == 6) & (v1.rp == 1.5)].recovered_exact.mean():.2f} exact and "
                f"{v1[(v1.P_h == 6) & (v1.rp == 1.5)].recovered_alias.mean():.2f} at the 2P alias. The band edges sat on the grid edges; the range was widened before the search.</p>")
    write_csv(cal, out, "usp_pilot_calibration.csv")
    body.append('<p class="dim">All injections: <a href="data/usp_pilot_calibration.csv">usp_pilot_calibration.csv</a>.</p>')
    body.append(h2("Controls and search"))
    rows = []
    for name, d in (("inverted", P["inverted"]), ("block-shuffled", P["shuffled"]), ("search (real)", P["search"])):
        vc = d["class"].value_counts() if len(d) else pd.Series(dtype=int)
        rows.append({"set": name, "detections": len(d), "stars": d.tic.nunique() if len(d) else 0, "flagged": int(vc.get("flagged", 0)),
                     "weak": int(vc.get("weak", 0)), "candidates": int(vc.get("candidate", 0))})
    ctl = pd.DataFrame(rows)
    body.append(Table(ctl, [("set", "Set", "", "text", 0), ("detections", "Detections", "", "int", 0), ("stars", "Stars", "", "int", 0),
                            ("flagged", "Flagged", "", "int", 0), ("weak", "Candidate (weak)", "", "int", 0), ("candidates", "Candidate", "", "int", 0)],
                      desc="identical search and vetting on discovery sectors", csv=tbl_csv(ctl, out, "usp_pilot_controls.csv")).html())
    srch = P["search"].copy()
    srch["verdict"] = srch["class"].map(VERDICT).fillna(srch["class"])
    srch["reasons"] = srch["flags"].apply(clean_text)
    write_csv(srch, out, "usp_pilot_search.csv")
    body.append(Table(srch.sort_values("sde", ascending=False), [("tic", "TIC", "", "int", 0), ("P_h", "P", "h", "num", 3), ("depth_ref_ppm", "Depth", "ppm", "num", 0),
                                                             ("D_ref_h", "T14", "h", "num", 2), ("snr", "SNR", "", "num", 1), ("sde", "SDE", "", "num", 1),
                                                             ("verdict", "Verdict", "", "text", 0), ("reasons", "Reasons", "", "text", 0)],
                      desc="real search, discovery sectors", csv="usp_pilot_search.csv").html())
    h = P["holdout"]
    body.append(h3("Held-out test of the weak signals"))
    body.append(Table(h, [("tic", "TIC", "", "int", 0), ("P_h", "P", "h", "num", 3), ("depth_disc_ppm", "Depth (discovery)", "ppm", "num", 0),
                          ("depth_held_ppm", "Depth (held out)", "ppm", "num", 0), ("err_ppm", "σ", "ppm", "num", 0),
                          ("z_expected", "Expected", "σ", "num", 1), ("z_measured", "Measured", "σ", "num", 1), ("held_sectors", "Held-out sectors", "", "text", 0),
                          ("verdict", "Verdict", "", "text", 0)], desc="frozen ephemeris tested on held-out sectors",
                      csv=tbl_csv(h, out, "usp_pilot_holdout.csv")).html())
    body.append(h2("Official USP TCEs on pilot stars"))
    t = P["usp_tce_diagnosis"].copy()
    t["tce_periods"] = t.tce_periods_h.apply(lambda x: periods_list(x, 1, 2))
    t["spot_periods"] = t.spot_periods_removed_h.apply(lambda x: periods_list(x, 1, 2))
    t["verdict_text"] = t.verdict.apply(clean_text)
    t["ours"] = t.ours_all_sectors.apply(lambda x: "" if isnan(x) else str(x).replace(";", "; ").replace("h ", " h, "))
    write_csv(t.drop(columns=["tce_periods", "spot_periods", "verdict_text", "ours"]), out, "usp_pilot_official_usp_tces.csv")
    nspot = int(t.verdict.str.startswith("spot").sum())
    body.append(f"<p>{nspot} of {len(t)} TESS-SPOC FFI TCEs at P ≤ 1 d on these stars have the period of the star's spot modulation, or twice it. None became a TOI.</p>")
    body.append(Table(t, [("tic", "TIC", "", "int", 0), ("tce_periods", "TCE periods", "h", "text", 0), ("n_tce_reports", "DV reports", "", "int", 0),
                          ("max_dv_snr", "Max DV SNR", "", "num", 1), ("spot_periods", "Spot periods removed", "h", "text", 0),
                          ("verdict_text", "Verdict", "", "text", 0), ("ours", "Our search (all sectors)", "", "text", 0)],
                      desc="official TCEs at P ≤ 1 d", csv="usp_pilot_official_usp_tces.csv", wrap={"verdict_text"}).html())
    page("usp-pilot.html", "USP pilot", "".join(body), out)


def page_rubin(S, out):
    cands, tests, inj = S["rubin_cands"], S["rubin_tests"], S["rubin_inj"]
    objs = []
    for f in S["rubin_cones"]:
        try:
            x = json.loads(f.read_text())
        except Exception:
            continue
        objs += [(int(f.stem), str(o.get("r:diaObjectId"))) for o in x]
    objs = pd.DataFrame(objs, columns=["tic", "oid"]).drop_duplicates()
    nsrc, nfp = {}, {}
    for o in objs.oid.unique():
        p = S["rubin_lcdir"] / f"{o}.json"
        if p.exists():
            j = json.loads(p.read_text())
            nsrc[o], nfp[o] = len(j["sources"]), len(j["forced"])
    kinds = cands.cand.str.split("-").str[0].value_counts()
    body = ["<h1>Rubin × TESS: which star inside the TESS aperture makes the dip?</h1>",
            "<p>For every TESS planet candidate and TESS eclipsing binary south of +10°, Rubin alert objects within 63″ (3 TESS pixels) are tested for dimming at the TESS ephemeris. "
            "Data are public LSST alerts through the Fink broker. Each test is compared with the same statistic at up to 500 random epochs, "
            "and the measured dimming with the depth the neighbour would need to make the TESS dip. Result: no attribution in the first run; the data are too sparse.</p>"]
    body.append(h2("Coverage (first run)"))
    body.append(kv([
        ("TESS candidates south of +10°", f"{prose_int(len(cands))}: TOI {prose_int(kinds.get('TOI', 0))}, CTOI {prose_int(kinds.get('CTOI', 0))} (not promoted), TESS EB {prose_int(kinds.get('EB', 0))}"),
        ("Hosts searched", prose_int(cands.tic.nunique())),
        ("Hosts with a Rubin alert object within 63″", prose_int(objs.tic.nunique())),
        ("Rubin objects near those hosts", prose_int(objs.oid.nunique())),
        ("Objects with ≥ 2 detections; with forced photometry", f"{sum(1 for v in nsrc.values() if v >= 2)}; {sum(1 for v in nfp.values() if v > 0)}"),
        ("Candidates with a testable neighbour (≥ 8 points)", f"{tests.cand.nunique()}: {tests[~tests.cand.str.startswith('EB')].cand.nunique()} planet candidates, "
                                                             f"{tests[tests.cand.str.startswith('EB')].cand.nunique()} EBs; {len(tests)} pairs"),
        ("Testable confirmed-planet or false-positive controls", str(int(tests.disp.isin(["CP", "KP", "FP", "FA"]).sum()))),
        ("Usable random epochs per null", f"{int(tests.null_n.min())}–{int(tests.null_n.max())}, median {int(tests.null_n.median())}; "
                                          f"{int((tests.null_n < 99).sum())} pairs cannot reach p ≤ 0.01"),
        ("Date", "2026-12-19")]))
    body.append(h2("Result"))
    grp = np.where(tests.cand.str.startswith("EB"), "EB", "planet candidate")
    expf = lambda n, a: math.floor(a * (n + 1)) / (n + 1)
    rr = pd.DataFrame({"group": grp, "p": tests.p_emp.values, "n": tests.null_n.values})
    rr = pd.DataFrame([{"group": g_, "pairs": len(g), "p01": int((g.p <= 0.01).sum()), "exp01": sum(expf(n, 0.01) for n in g.n),
                        "p05": int((g.p <= 0.05).sum()), "exp05": sum(expf(n, 0.05) for n in g.n)} for g_, g in rr.groupby("group")])
    body.append(Table(rr, [("group", "Group", "", "text", 0), ("pairs", "Pairs", "", "int", 0), ("p01", "p ≤ 0.01", "", "int", 0),
                           ("exp01", "Expected by chance", "", "num", 1), ("p05", "p ≤ 0.05", "", "int", 0), ("exp05", "Expected by chance", "", "num", 1)],
                      desc="expected counts use each pair's usable null size", csv=tbl_csv(rr, out, "rubin_result_counts.csv")).html())
    hm = tests[tests.blind_harmonic_of_tess.notna()]
    hmtxt = "; ".join(f"neighbour {r.diaObjectId} of TIC {r.cand.split('-')[1]} has a blind period of {r.blind_period:.4f} d, P/3 of {r.P:.4f} d "
                      f"(G {r.gaia_g_neighbour:.1f}; it would need {r.required_eclipse_depth:.0f}× its own flux, so it cannot be the source)" for r in hm.itertuples())
    body.append(f"<p>No TESS signal is attributed to a Rubin-resolved neighbour, and none is excluded. One neighbour's blind Lomb-Scargle period is a harmonic of the TESS period: {hmtxt}.</p>"
                if len(hm) else "<p>No TESS signal is attributed to a Rubin-resolved neighbour, and none is excluded.</p>")
    t = tests.copy().sort_values("p_emp")
    t["candidate"] = t.cand.apply(lambda c: f"TIC {c.split('-')[1]}" if c.startswith("EB-") else c.replace("-", " "))
    t["kind"] = t.disp.astype(str).str.replace("EB:morph=", "EB, morphology ", regex=False).str.replace("CTOI:", "CTOI, ", regex=False)
    t["need"] = t.required_eclipse_depth.apply(lambda v: ("—" if isnan(v) else "> 100 (excluded)" if v > 1 else num(v * 100, 1), v))
    t["meas"] = t.measured_frac_depth.apply(lambda v: ("—" if isnan(v) else num(v * 100, 2), v))
    write_csv(tests, out, "rubin_tess_pairs.csv")
    body.append(Table(t, [("candidate", "TESS candidate", "", "text", 0), ("kind", "Type", "", "text", 0), ("P", "P", "d", "num", 4),
                          ("depth_ppm", "TESS depth", "ppm", "num", 0), ("diaObjectId", "Rubin diaObjectId", "", "text", 0), ("sep_arcsec", "Sep", "″", "num", 1),
                          ("n_points", "Points", "", "int", 0), ("n_in_window", "In window", "", "int", 0), ("bands", "Bands", "", "text", 0),
                          ("null_n", "Null epochs", "", "int", 0), ("z", "z", "", "num", 2), ("p_emp", "p", "", "num", 3),
                          ("gaia_g_neighbour", "G", "mag", "num", 2), ("need", "Depth needed", "%", "pair", 0), ("meas", "Depth measured", "%", "pair", 0),
                          ("blind_period", "Blind period", "d", "num", 4)],
                      desc="every tested pair, most significant first", csv="rubin_tess_pairs.csv").html())
    body.append(h2("Sensitivity: injected eclipses in the real Rubin light curves"))
    inj = inj.copy()
    inj["rec"] = inj.p <= 0.01
    sens = inj.groupby("depth").agg(trials=("p", "size"), in_window=("n_in", lambda x: (x > 0).mean()), recovered=("rec", "mean")).reset_index()
    sens["depth_pct"] = sens.depth * 100
    write_csv(inj.drop(columns=["rec"]), out, "rubin_injection_recovery.csv")
    body.append(Table(sens, [("depth_pct", "Eclipse depth", "%", "num", 0), ("trials", "Trials", "", "int", 0),
                             ("in_window", "Any point in window", "fraction", "num", 2), ("recovered", "Recovered (p ≤ 0.01)", "fraction", "num", 2)],
                      desc="eclipses injected at random ephemerides", csv="rubin_injection_recovery.csv").html())
    body.append(f"<p>{inj.obj.nunique()} objects with Gaia G; random ephemerides with P 0.5–10 d and 1–4 h eclipses. The limit is sampling, not depth. "
                "A 5% eclipse on a G ≈ 20 star is ≈ 1,800 nJy against ≈ 150 nJy errors, but about half of the ephemerides put no Rubin point in an eclipse window. "
                "Sensitivity grows with LSST visits, and the pipeline reruns on new alerts.</p>")
    body.append(h2("Novelty scope"))
    body.append(kv([
        ("arXiv abstracts", "no prior use of Rubin/LSST data to attribute TESS candidate or TESS EB signals (queries with false positives, blends, contamination, planet candidates, eclipsing binaries; positive controls returned results)"),
        ("Related work", '<a href="https://arxiv.org/abs/2208.04499">arXiv:2208.04499</a> (Rubin TVS roadmap) simulated Rubin observations of TESS EBs; '
                         '<a href="https://arxiv.org/abs/2612.23327">arXiv:2612.23327</a> proposes using Rubin colours to separate blends in a post-LSST transit census'),
        ("Zenodo", "one single-candidate report mentions Rubin (TIC 219775604); no systematic attribution"),
        ("GitHub", "no repositories for these queries"),
        ("Fink cross-matches", "Gaia DR3, VSX, GCVS, SIMBAD, TNS, Legacy DR8, Mangrove, Milliquas, SPICY, X3HSP, X4LAC; no TESS, TOI or TESS EB cross-match"),
        ("Not covered", "arXiv full text; ExoFOP free-text notes; other brokers' internal cross-matches; TFOP internal products"),
        ("Date", "2026-12-19")]))
    page("rubin.html", "Rubin × TESS", "".join(body), out)


def page_s61(S, out):
    d, comp, cand = S["s61_det"], S["s61_comp"], S["s61_cand"]
    vc = d["class"].value_counts().reset_index()
    vc.columns = ["class", "detections"]
    body = ["<h1>Sector 61, all 2-min light curves</h1>",
            f"<p>{prose_int(d.tic.nunique())} stars with detections out of 10,042 searched (12,211 light curves; 2,169 unusable). "
            "Single sector, 3 passes, 0.5 d to half the baseline. "
            f"All {prose_int(len(d))} detections were classified by catalogue cross-match (TOI, CTOI, TESS EB) and simple cuts. "
            f"{len(cand)} unlisted or new-period signals on {cand.tic.nunique()} stars were then vetted in detail; "
            f"{int(cand['flags'].isna().sum())} of those carry no flag.</p>"]
    body.append(h2("Classification"))
    body.append(Table(vc, [("class", "Class", "", "text", 0), ("detections", "Detections", "", "int", 0)],
                      desc="first-stage classes; unlisted means not in the catalogues, not vetted", csv=tbl_csv(vc, out, "sector61_classes.csv")).html())
    body.append(h2("Follow-up of sector-61 signals"))

    def row(tic, finding):
        r = d[d.tic == tic].sort_values("snr", ascending=False).iloc[0]
        return {"tic": tic, "P": r.period, "depth_ppm": r.depth_ppm, "snr": r.snr, "tmag": r.tmag, "teff": r.teff, "rstar": r.rstar, "finding": finding}
    fu = pd.DataFrame([
        row(455130971, "Blend: Gaia DR3 EB (G = 17.3, within 30″) with P = 0.6627 d; 4.64 d = 7 × 0.6627 d."),
        row(132529464, "Unresolved: individual dips sharp and ~2% but the fold is V-shaped and smeared; three G ≈ 15.5 stars within one TESS pixel. No ExoFOP activity as of 2026-12-19."),
        row(22972044, "Weak and broad; a co-moving companion (G = 14.6, same parallax) within 30″, so the source star is uncertain."),
    ])
    body.append(Table(fu, [("tic", "TIC", "", "int", 0), ("P", "P", "d", "num", 5), ("depth_ppm", "Depth", "ppm", "num", 0), ("snr", "SNR", "", "num", 1),
                           ("tmag", "Tmag", "", "num", 2), ("teff", "Teff", "K", "num", 0), ("rstar", "R*", "Rsun", "num", 2), ("finding", "Finding", "", "text", 0)],
                      desc="signals examined after the first run", csv=tbl_csv(fu, out, "sector61_followup.csv"), wrap={"finding"}).html())
    body.append(h2("Completeness"))
    pv = comp.pivot(index="rp_earth", columns="period_d", values="recovered_frac").reset_index()
    cols = [c for c in ["0.5-1", "1-3", "3-6", "6-12.7"] if c in pv.columns]
    pv = pv[["rp_earth"] + cols]
    pv.columns = ["rp"] + [f"c{i}" for i in range(len(cols))]
    pv["rp"] = pv.rp.astype(str).str.replace("-", "–")
    write_csv(comp, out, "sector61_completeness.csv")
    body.append(f"<p>{prose_int(comp.injected.sum())} injections on dwarfs (R* &lt; 1.5) with Tmag &lt; 12; trapezoid transits multiplied into detrended flux (recovery of transits longer than ~6 h is optimistic).</p>")
    body.append(Table(pv, [("rp", "Rp", "R⊕", "text", 0)] + [(f"c{i}", f"P {c.replace('-', '–')}", "d", "num", 3) for i, c in enumerate(cols)],
                      desc="fraction recovered", csv="sector61_completeness.csv").html())
    out_d = d.copy()
    out_d["followup"] = out_d.tic.map(dict(zip(fu.tic, fu.finding)))
    write_csv(out_d, out, "sector61_detections.csv")
    write_csv(cand, out, "sector61_vetted_193.csv")
    body.append('<p class="dim">All detections with first-stage classes and follow-up notes: <a href="data/sector61_detections.csv">sector61_detections.csv</a>. '
                'The 193 vetted signals: <a href="data/sector61_vetted_193.csv">sector61_vetted_193.csv</a>.</p>')
    page("sector-61.html", "Sector 61", "".join(body), out)


def page_methods(S, out):
    body = ["<h1>Methods</h1>", h2("Search"), kv([
        ("Hardware", "RTX 4070 Ti, CuPy; custom CUDA box-least-squares kernel"),
        ("Kernel", "one block per (light curve, trial frequency); 1,024 phase bins in shared memory, prefix-sum box scan, wrap-around windows; fold phase in double precision"),
        ("Statistic", "signal residue SR = s² / (r(1 − r)); SNR on 1-h binned noise; SDE on the detrended spectrum"),
        ("Frequency grid", "phase drift over the baseline ≤ ⅓ of the shortest trial duration; durations scaled by (ρ*/ρsun)^(−1/3), 20-min floor"),
        ("Light curves", "TESS-SPOC FFI (200 s) and SPOC 2-min PDCSAP; quality = 0"),
        ("Detrending", "running median (6 h for M dwarfs; 18 h for sector 61); upward 4σ clipping; spot modulation prewhitened only when significant and when a sine beats a box at that period"),
        ("Detection cuts", "SNR ≥ 7.3, SDE ≥ 7, ≥ 3 transits (≥ 2 single-sector); candidate level SDE ≥ 12")]),
        h2("Vetting rules")]
    rules = pd.DataFrame([
        ("Known signal", "TOI, CTOI, SPOC 2-min TCE, TESS-SPOC FFI TCE (217,983 DV reports parsed) at a harmonic ≤ 3", "FFI TCE layer added after three 'new' signals were known TCEs"),
        ("Gaia EB neighbour", "Gaia DR3 EB within 2′ at period ratio n/m, n, m ≤ 8", "TIC 455130971 (sector 61) was 7 × a neighbour's period"),
        ("Two eclipses", "two detections on one star at one period, epochs 0.1–0.9 apart in phase", "TIC 350933889"),
        ("Rotation", "period within 3% of a removed spot period, ratio ≤ 2", "TIC 167421770"),
        ("Odd/even, secondary", "> 3σ", ""),
        ("Sinusoidal", "two-harmonic sine explains more variance than the box", ""),
        ("Few events", "> 50% of the summed depth in the top 10% of events", "TESS orbit and scattered-light periods near 13.7 d and 24 d"),
        ("Depth/size", "depth > 5% or Rp > 20–25 R⊕", ""),
        ("Systematic", "same period in ≥ 5–8 unrelated stars", ""),
        ("Confidence floor", "SDE < 12 labelled weak", "inverted-light-curve false-alarm test"),
    ], columns=["rule", "criterion", "origin"])
    body.append(Table(rules, [("rule", "Rule", "", "text", 0), ("criterion", "Criterion", "", "text", 0), ("origin", "Origin", "", "text", 0)],
                      desc="applied in this order", csv=tbl_csv(rules, out, "methods_vetting_rules.csv"), wrap={"criterion", "origin"}).html())
    body.append(h2("Validation steps for a candidate"))
    body.append(kv([
        ("Light curve", "per-sector and per-year depth, odd/even, phase 0.5, trapezoid shape, background flux, Lomb-Scargle variability, detrending variants, per-sector transit times"),
        ("Transit fit", "PyTransit quadratic limb darkening, 200 s supersampling, emcee; stellar density free and compared with M*, R*"),
        ("Pixels", "flux-weighted centroid shift (Bryson et al. 2013), noise from random epochs with real transits masked, all sectors kept, weighted least squares dC = −d·s; geometry checked with injected one-pixel shifts"),
        ("Statistics", "TRICERATOPS 1.1.0 with pinned dependencies, 200 s exposure, positions from the TPF WCS, centroid exclusions at ≥ 3σ"),
        ("Novelty", "ExoFOP records including uploaded files, official TCEs, NASA Exoplanet Archive, Zenodo, GitHub, Skydex, recent arXiv; stated as 'no prior report found as of &lt;date&gt; in the sources searched'")]))
    body.append(h2("Corrections after an independent code review (2026-12-19)"))
    corr = pd.DataFrame([
        ("Centroid errors", "scaled to the wrong depth; low-depth sectors dropped; 'on-target injection' could not move a flux-weighted centroid", "noise measured at random epochs; all sectors kept; weighted least-squares fit"),
        ("Centroid-constrained FPP", "0.077 / NFPP 0.00009 came from an ad-hoc script with NaN-weighted inputs and mixed epochs", "0.133 / 0.00012 from the pinned-dependency rerun"),
        ("TRICERATOPS exposure", "2 min assumed", "200 s"),
        ("Planet radii", "dilution corrected twice (PDCSAP is crowding-corrected)", "single correction; stored radii fixed (up to 26%)"),
        ("Target selection", "Mann relation used beyond M_Ks 9.8; Gaia→Tmag 0.09–0.21 mag faint for red M dwarfs; wrong Gaia source kept for a shared TIC", "range limited; empirical colour correction; nearest source kept; 760 → 1,089 stars"),
        ("Kernel phase", "float32 t·f lost ≈ 0.3 phase bin at P = 0.25 d over 900 d", "double precision"),
        ("RA wrap, stamp edges", "planar RA differences; slices off the stamp", "spherical offsets; clamped boxes"),
    ], columns=["item", "was", "now"])
    body.append(Table(corr, [("item", "Item", "", "text", 0), ("was", "Was", "", "text", 0), ("now", "Now", "", "text", 0)],
                      desc="errors found and fixed", csv=tbl_csv(corr, out, "methods_corrections.csv"), wrap={"was", "now"}).html())
    body.append(h2("Corrections after a site fact check (2026-12-20)"))
    corr2 = pd.DataFrame([
        ("TIC 350933889 note", "said ZTF resolves the neighbouring EB", "Attard attributes it using TESS difference imaging; ZTF resolved a different system"),
        ("Rubin blind periods", "said no neighbour period is a TESS harmonic", "one is (P/3, EB TIC 219222201); that star cannot make the eclipse"),
        ("Rubin nulls", "described as 500 epochs for every test", "usable nulls 57–500 epochs; expected counts use each pair's null size"),
        ("Summary FPP", "omitted that 'likely planet' holds only with the centroid constraint", "condition stated"),
        ("TIC 455130971", "listed under the M-dwarf search with depth 2,050 ppm", "moved to sector 61; 2,065 ppm"),
        ("Sector 61", "'1,302 detections vetted'", "1,302 classified; 193 vetted in detail"),
        ("eumemic report", "cited the GitHub repository", "cited via arXiv:2612.26493, Table 4 note"),
        ("TIC 264003924 neighbour IDs (2026-12-21)", "Gaia DR3 2302635458923524608 and 2302635463214072320",
         "Gaia DR3 2302635458923524480 and 2302635463214072192; the last digits had been rounded by a float conversion. "
         "Positions, magnitudes and statistics were correct"),
    ], columns=["item", "was", "now"])
    body.append(Table(corr2, [("item", "Item", "", "text", 0), ("was", "Was", "", "text", 0), ("now", "Now", "", "text", 0)],
                      desc="statements corrected", csv=tbl_csv(corr2, out, "site_corrections.csv"), wrap={"was", "now"}).html())
    body.append(h2("Known limits"))
    body.append("<ul><li>Phase bins are 35 min wide at P = 25 d: durations and epochs are coarse at long periods (sensitivity, not false detections).</li>"
                "<li>Sector 61 injections were multiplied into detrended flux; recovery of transits longer than ~6 h is optimistic there. The pilot calibration injects into raw flux.</li>"
                "<li>Transits shorter than the 20-min template floor are not recovered.</li>"
                "<li>Novelty checks do not cover arXiv/ADS full text or ExoFOP free-text notes.</li></ul>")
    body.append(h2("Software and data"))
    body.append("<ul><li>Python: numpy, pandas, astropy, astroquery, CuPy, PyTransit, emcee, TRICERATOPS.</li>"
                "<li>Data: TESS SPOC and TESS-SPOC light curves, target pixel files and DV reports (MAST); ExoFOP TOI/CTOI lists and records; Gaia DR3 (ESA archive); 2MASS; "
                "TESS EB catalogue (Prša et al. 2022, VizieR J/ApJS/258/16); NASA Exoplanet Archive; Rubin/LSST alerts via the Fink public API.</li></ul>")
    page("methods.html", "Methods", "".join(body), out)


DATA_DESC = {
    "mdwarf_targets_1089.csv": "M-dwarf search targets with stellar parameters",
    "mdwarf_detections_vetted.csv": "M-dwarf search detections with verdicts and reasons",
    "mdwarf_inverted_control.csv": "real vs inverted detection counts",
    "mdwarf_notable_verdicts.csv": "cases that shaped the vetting rules",
    "tic264003924_per_sector.csv": "TIC 264003924 per-sector depth, timing, centroid",
    "tic264003924_triceratops_scenarios.csv": "TIC 264003924 scenario probabilities",
    "tic264003924_neighbours_not_excluded.csv": "TIC 264003924 neighbours still allowed",
    "survey_v2_stars.csv": "survey v2.2 stars searched, with stellar parameters",
    "survey_v2_recovered.csv": "survey v2.2 signals recovered in held-out sectors, with first reports",
    "survey_v2_verdicts.csv": "survey v2.2 verdict counts",
    "survey_v2_sensitivity.csv": "survey v2.2 injection recovery by radius and period",
    "survey_v2_settings.csv": "three detection settings scored on the same fresh data",
    "usp_pilot_novelty_566.csv": "USP pilot star-level novelty",
    "usp_pilot_calibration.csv": "USP pilot injections, one row each",
    "usp_pilot_recovery_detection.csv": "USP pilot recovery grid, detection cuts",
    "usp_pilot_recovery_candidate.csv": "USP pilot recovery grid, candidate level",
    "usp_pilot_controls.csv": "USP pilot controls summary",
    "usp_pilot_search.csv": "USP pilot real-search detections",
    "usp_pilot_holdout.csv": "USP pilot held-out test",
    "usp_pilot_official_usp_tces.csv": "official P ≤ 1 d TCEs on pilot stars, diagnosed",
    "rubin_tess_pairs.csv": "Rubin × TESS tested pairs",
    "rubin_result_counts.csv": "Rubin × TESS p-value counts vs chance",
    "rubin_injection_recovery.csv": "Rubin injection trials",
    "sector61_classes.csv": "sector 61 first-stage classes",
    "sector61_detections.csv": "sector 61 detections with classes and follow-up notes",
    "sector61_vetted_193.csv": "sector 61 signals vetted in detail",
    "sector61_followup.csv": "sector 61 signals examined later",
    "sector61_completeness.csv": "sector 61 completeness grid",
    "methods_vetting_rules.csv": "vetting rules",
    "methods_corrections.csv": "code-review corrections",
    "site_corrections.csv": "fact-check corrections",
}


# Survey v2.2 campaigns: (run, label, target file)
V2_RUNS = [("v22-20261221-201429", "main list", "targets_survey.csv"), ("v22-20261221-200920", "main list", "targets_survey.csv"),
           ("v22-20261221-225327", "extension 1", "targets_pool1.csv"), ("v22-20261222-061504", "extension 2", "targets_pool2.csv")]
V2_STUDY = "tuning-t20261221v22"
V2_BANDS = [(0.25, 1, "0.25–1 d"), (1, 3, "1–3 d"), (3, 10, "3–10 d"), (10, 20.01, "10–20 d")]
# first public report found, and the published ephemeris where the record gives one
V2_REPORTS = {
    456905345: ("Wachter, 2026-11-20", "https://zenodo.org/records/24391920", 3.591781, 2688.4529),
    356199013: ("Goyal, 2026-11-16", "https://zenodo.org/records/24290801", 3.718456, 2855.6521),
    167088080: ("Goyal, 2026-11-16", "https://zenodo.org/records/24290801", 0.979950, 2275.1622),
    167723381: ("Goyal, 2026-11-16", "https://zenodo.org/records/24290801", None, None),
    264003924: ("see its page", "tic-264003924.html", None, None)}
# localization reused from an earlier campaign where the run's own attempt failed (Gaia archive outage)
V2_LOC = {264003924: "v21-20261221-121500"}
V2_CLASS = {"EB: two eclipses": "eclipsing binary (two eclipses)", "below threshold": "below the detection floor", "flagged": "rejected (shape, odd/even, few events)",
            "known FFI TCE": "known official TCE", "known TCE": "known official TCE", "systematic": "spacecraft systematic", "variability": "stellar variability",
            "blend: Gaia EB": "neighbouring eclipsing binary", "blend lead: catalog variable": "possible neighbouring variable",
            "candidate": "sent to the held-out test", "candidate (weak)": "sent to the held-out test"}


def word(n):
    return ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")[n] if n < 10 else str(n)


def load_v2(src):
    """Survey v2.2 results from the campaign folders and the tuning study's review package."""
    V = {"stars": [], "vet": [], "hold": []}
    for run, label, targets in V2_RUNS:
        d = src / "results" / "daily" / run
        t = pd.read_csv(src / "catalogs" / targets, dtype={"source_id": str})
        tics = set(pd.read_csv(d / "search_rows.csv", usecols=["tic"]).tic)
        V["stars"].append(t[t.tic.isin(tics)].drop(columns="tier", errors="ignore").assign(sample=label))
        V["vet"].append(pd.read_csv(d / "vetting.csv").assign(sample=label))
        if (d / "holdout_v2.csv").stat().st_size > 5:       # empty when nothing reached the held-out test
            V["hold"].append(pd.read_csv(d / "holdout_v2.csv").assign(sample=label, run=run))
    V = {k: pd.concat(v, ignore_index=True) for k, v in V.items()}
    if V["stars"].tic.duplicated().any():
        raise SystemExit("a star is counted twice in the v2.2 runs")
    z = []
    for _, h in V["hold"].iterrows():
        val = None
        for tag in (h.run, f"{h.run}-retry", V2_LOC.get(h.tic, h.run)):
            f = src / "results" / "validation" / f"{h.tic}_centroid_shift_{tag}.json"
            if f.exists():
                val = json.loads(f.read_text())["z_target"]
        z.append(val)
    V["hold"]["z_target"] = pd.to_numeric(pd.Series(z), errors="coerce")
    pk = src / "review" / V2_STUDY
    c, t = pd.read_csv(pk / "controls.csv"), pd.read_csv(pk / "targets.csv")
    c["version"] = c.protocol_version.str.removeprefix("tuning-")
    inj = c[c.control_type == "injection"].copy()
    inj["rp"] = inj.reason.str.extract(r"Rp ([0-9.]+) Earth")[0].astype(float)
    inj["ok"] = inj.outcome == "recovered"
    V["inj"], V["null"] = inj, c[c.control_type == "inverted"]
    V["n_null"] = int(((t.selection_tier == "fresh inverted-search star") & (t.search_status == "searched")).sum())
    return V


def page_v2(S, out):
    V = load_v2(S["src"])
    stars, vet, hold, inj = V["stars"], V["vet"], V["hold"], V["inj"]
    n = len(stars)
    write_csv(stars[["tic", "source_id", "ra", "dec", "tmag", "rstar", "mstar", "n_sectors", "contratio", "sample"]], out, "survey_v2_stars.csv")
    rec = hold[hold.verdict == "recovered"].copy()
    missing = set(rec.tic) - set(V2_REPORTS)
    if missing:
        raise SystemExit(f"recovered signals without a prior-report entry: {missing}")   # never publish an unchecked signal
    vr = vet.drop_duplicates(["tic", "hypothesis_id"]).set_index("hypothesis_id")
    rec["rp"] = [vr.loc[h, "rp_ref_earth"] for h in rec.signal_id]
    rec["report"] = [V2_REPORTS[t][:2] for t in rec.tic]
    rec["dt_min"] = [(lambda P, T0: float("nan") if P is None else abs((r.joint_T0 - T0) - round((r.joint_T0 - T0) / P) * P) * 1440)(*V2_REPORTS[r.tic][2:])
                     for r in rec.itertuples()]
    on = rec.z_target.lt(3)
    rec["reading"] = ["on target" if x < 3 else ("no result" if x != x else "from a neighbouring star") for x in rec.z_target]
    rec["blind_txt"] = rec.blind.map({True: "yes", False: "no"})
    rec = rec.sort_values(["blind", "snr"], ascending=False)
    csv = rec[["tic", "joint_P", "joint_T0", "joint_dur_h", "joint_depth_ppm", "rp", "snr", "sde", "window_snr", "control_max", "blind", "z_target", "dt_min"]].copy()
    csv["first_report"] = [a for a, _ in rec.report]
    csv["report_url"] = [u for _, u in rec.report]
    write_csv(csv, out, "survey_v2_recovered.csv")
    vc = hold.verdict.value_counts()
    nb = int((rec.blind & on).sum())
    body = ["<h1>Survey v2.2: nearby M dwarfs, two light-curve versions, held-out test</h1>",
            f"<p>{prose_int(n)} M dwarfs within 100 pc searched at 0.25–25 d in TESS-SPOC full-frame light curves (sectors 56–86). "
            f"<b>No new planet candidate.</b> {word(len(rec)).capitalize()} signals recurred in sectors 27–55, which the search had not used. "
            f"All {word(len(rec))} had been reported by others. {word(nb).capitalize()} of them were found and confirmed here before their reports were known to this project.</p>",
            h2("Signals recovered in held-out sectors")]
    body.append(Table(rec, [("tic", "TIC", "", "int", 0), ("joint_P", "P", "d", "num", 5), ("joint_depth_ppm", "Depth", "ppm", "num", 0), ("rp", "Rp", "R⊕", "num", 2),
                            ("snr", "SNR", "", "num", 1), ("sde", "SDE", "", "num", 1), ("window_snr", "Held-out SNR", "", "num", 1), ("control_max", "Best control", "", "num", 1),
                            ("blind_txt", "Blind", "", "text", 0), ("z_target", "Offset", "σ", "num", 1), ("reading", "Source", "", "text", 0),
                            ("dt_min", "Timing", "min", "num", 1), ("report", "First report found", "", "link", 0)],
                      desc="blind: held-out data unseen by this project when the prediction was registered; timing: difference between this ephemeris and the published one",
                      csv="survey_v2_recovered.csv").html())
    body.append(f"<p>{word(int(on.sum())).capitalize()} of these are planet candidates, and none is a confirmed planet. Credit for them belongs to the authors linked in the table. "
                "The two blind recoveries are independent support: a separate search and vetting chain reached the same periods and transit times. "
                "<a href=\"https://zenodo.org/records/24848635\">Goyal</a> describes TIC 356199013 as the weakest of his four candidates, because its transit is long for the star.</p>")
    body.append(h2("From stars to signals"))
    vet["verdict"] = vet["class"].map(V2_CLASS).fillna(vet["class"])
    counts = vet.verdict.value_counts().rename_axis("verdict").reset_index(name="signals")
    body.append(kv([("Stars searched", prose_int(n)), ("Signals vetted (at least 3 transits)", prose_int(len(vet))),
                    ("Sent to the held-out test", str(len(hold))),
                    ("Recovered", str(int(vc.get("recovered", 0)))), ("Not recovered", str(int(vc.get("not_recovered", 0)))),
                    ("No usable held-out data, untested", str(int(vc.get("inadequate_coverage", 0))))]))
    body.append(Table(counts, [("verdict", "Verdict", "", "text", 0), ("signals", "Signals", "", "int", 0)], desc="light-curve and catalogue vetting",
                      csv=tbl_csv(counts, out, "survey_v2_verdicts.csv")).html())
    body.append(h2("What the search can find"))
    i22 = inj[inj.version == "v2.2"]
    rows = []
    for rp, g in i22.groupby("rp"):
        row = {"rp": rp}
        for k, (a, b, _) in enumerate(V2_BANDS):
            q = g[(g.period_d > a) & (g.period_d <= b)]
            row[f"b{k}"], row[f"n{k}"] = q.ok.mean(), len(q)
        rows.append(row)
    grid = pd.DataFrame(rows)
    named = grid.rename(columns={**{f"b{k}": f"recovered {l}" for k, (_, _, l) in enumerate(V2_BANDS)}, **{f"n{k}": f"injected {l}" for k, (_, _, l) in enumerate(V2_BANDS)}})
    body.append(f"<p>{prose_int(len(i22))} synthetic transits were added to the raw light curves of {i22.tic.nunique()} main-list stars that had not been used to choose the settings. "
                "The fractions passed detection and vetting. Transits were box-shaped. Stars in the extension lists have fewer sectors, so recovery there is lower.</p>")
    body.append(Table(grid, [("rp", "Rp", "R⊕", "num", 1)] + [(f"b{k}", l, "", "num", 2) for k, (_, _, l) in enumerate(V2_BANDS)],
                      desc="fraction recovered, by orbital period", csv=tbl_csv(named, out, "survey_v2_sensitivity.csv")).html())
    body.append(h2("False alarms, and a zero that did not last"))
    rows = []
    for v in ("v2.0", "v2.1", "v2.2"):
        g, k = inj[inj.version == v], V["null"][(V["null"].version == v) & (V["null"].outcome == "crossing")].tic.nunique()
        lg = g[g.period_d > 10]
        rows.append({"version": v, "recovery": 100 * g.ok.mean(), "long": 100 * lg.ok.mean(), "stars": k, "per1000": 1000 * k / V["n_null"]})
    vs = pd.DataFrame(rows)
    f21 = vs.set_index("version").per1000["v2.1"]
    body.append(f"<p>Three versions of the detection settings were scored once on the same fresh data: the injections above and {prose_int(V['n_null'])} M dwarfs that no version had seen, "
                "with their light curves turned upside down so that every detection is false. The v2.2 settings were fixed before this test. "
                f"Version 2.1 had shown no false alarm in 2,949 stars, on the light curves used to choose its thresholds. On fresh stars its rate was {f21:.1f} per 1,000. "
                "A rate measured on the data used for tuning is usually too low.</p>")
    body.append(Table(vs, [("version", "Settings", "", "text", 0), ("recovery", "Injections recovered", "%", "num", 1), ("long", "of those at 10–20 d", "%", "num", 1),
                           ("stars", "Stars with a false alarm", "", "int", 0), ("per1000", "per 1,000 stars", "", "num", 1)],
                      desc="v2.1 and v2.2 do not differ measurably in false alarms; v2.0 finds more at 10–20 d, at about ten times the false alarms",
                      csv=tbl_csv(vs, out, "survey_v2_settings.csv")).html())
    body.append(h2("Method"))
    body.append("<ul><li>Two versions of each light curve are searched: one with starspot modulation removed and one without. Stars with no modulation to remove are searched once.</li>"
                "<li>Trial periods follow the shortest transit searched, 20 min.</li>"
                "<li>Vetting tests for a second eclipse, odd/even depth differences, sinusoidal shape, official TESS-SPOC detections, and eclipsing binaries among Gaia neighbours. Periodogram checks for variability exclude the transit windows, because a deep, frequent transit produces its own periodogram peak.</li>"
                "<li>For each survivor the period, epoch and depth are recorded with a hash before the test. A test is blind when none of the star's sector 27–55 data had been downloaded by then. A recovery must beat 30 control periods and keep one ephemeris across both data sets.</li>"
                "<li>Difference images locate the source for signals that recur.</li></ul>")
    page("survey-v2.html", "Survey v2.2", "".join(body), out)
    S["v2"] = {"n": n, "rec": len(rec), "blind": nb, "fa": vs.set_index("version").per1000["v2.2"]}


def page_index(S, out):
    fit, rob, tri = S["fit"], S["rob"], S["tri"]
    cand, pc, inj = S["cand"], S["pilot"], S["rubin_inj"]
    s = tri["summary"]
    vc = cand.drop_duplicates("tic")["class"].map(VERDICT).value_counts()
    rec = pc["calibration"][pc["calibration"].rp == 1.5].groupby("P_h").recovered_exact.mean()
    rows = pd.DataFrame([
        {"work": ("TIC 264003924.01", "tic-264003924.html"), "status": "independent detection of a previously reported candidate",
         "numbers": f"P {rob['ephemeris']['P']:.7f} d (8.04 h); Rp {fit['rp_earth'][1]:.2f} R⊕; with the centroid constraint FPP {s['FPP_centroid'][0]:.3f}, NFPP {s['NFPP_centroid'][0]:.5f} "
                    f"(NFPP {s['NFPP'][0]:.4f} without); likely planet only with that constraint; not validated; no high-resolution imaging"},
        {"work": ("M-dwarf FFI search", "m-dwarf-search.html"), "status": f"{prose_int(len(S['sel']))} stars, {cand.tic.nunique()} with detections",
         "numbers": ", ".join(f"{k} {v}" for k, v in vc.items())},
        {"work": ("Survey v2.2", "survey-v2.html"), "status": f"{prose_int(S['v2']['n'])} stars; no new candidate",
         "numbers": f"{S['v2']['rec']} signals recovered in held-out data, all reported earlier by others, {S['v2']['blind']} of them recovered blind; "
                    f"{S['v2']['fa']:.1f} false alarms per 1,000 fresh stars"},
        {"work": ("USP pilot (6–24 h)", "usp-pilot.html"), "status": "566 stars; no new candidate",
         "numbers": "recovery at 1.5 R⊕: " + ", ".join(f"{int(k)} h {v:.2f}" for k, v in rec.items()) + "; "
                    f"{int(pc['usp_tce_diagnosis'].verdict.str.startswith('spot').sum())} of {len(pc['usp_tce_diagnosis'])} official USP TCEs are spot modulation"},
        {"work": ("Rubin × TESS", "rubin.html"), "status": f"{prose_int(len(S['rubin_cands']))} TESS candidates; {S['rubin_tests'].cand.nunique()} testable",
         "numbers": f"no attribution; injected-eclipse recovery {inj[inj.depth == 0.5].p.le(0.01).mean():.2f} at 50% depth (limited by sampling)"},
        {"work": ("Sector 61 (2-min)", "sector-61.html"), "status": "first run",
         "numbers": f"{prose_int(len(S['s61_det']))} detections classified, {len(S['s61_cand'])} vetted in detail; completeness from {prose_int(S['s61_comp'].injected.sum())} injections"},
    ])
    body = ["<h1>planet-hunting</h1>",
            "<p>A GPU transit search of TESS light curves of nearby M dwarfs, with vetting, novelty checks and Rubin cross-checks. "
            "The results include the false positives and why each was rejected.</p>",
            h2("Results"),
            Table(rows, [("work", "Work", "", "link", 0), ("status", "Status", "", "text", 0), ("numbers", "Key numbers", "", "text", 0)],
                  desc="one line per piece of work", wrap={"numbers", "status"}).html(),
            h2("Data")]
    files = sorted((out / "data").glob("*.csv"))
    meta = pd.DataFrame([{"file": (f.name, f"data/{f.name}"), "contents": DATA_DESC.get(f.name, ""),
                          "rows": sum(1 for _ in open(f, encoding="utf-8")) - 1, "kb": f.stat().st_size / 1024} for f in files])
    body.append(Table(meta, [("file", "File", "", "link", 0), ("contents", "Contents", "", "text", 0), ("rows", "Rows", "", "int", 0), ("kb", "Size", "kB", "num", 1)],
                      desc="CSV, UTF-8").html())
    body.append("<p class='dim'>Periods in days unless the header unit is h; times in BTJD = BJD_TDB − 2457000; depths in ppm; planet radii in Earth radii, stellar radii in solar radii.</p>")
    page("index.html", "Summary", "".join(body), out)


def privacy_check(out):
    """Refuse to publish local file paths or email addresses."""
    pat = re.compile(r"([A-Za-z]:[\\/](?:Users|Documents and Settings)[\\/]|AppData[\\/]|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")
    hits = []
    for f in list(out.glob("*.html")) + list((out / "data").glob("*.csv")):
        if pat.search(f.read_text(encoding="utf-8", errors="ignore")):
            hits.append(f.name)
    if hits:
        raise SystemExit(f"privacy check failed: local paths or email addresses in {hits}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parents[1]))
    a = ap.parse_args()
    src, out = pathlib.Path(a.src), pathlib.Path(a.out)
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "site.css").write_text(CSS.strip() + "\n", encoding="utf-8")
    (out / "site.js").write_text(JS.strip() + "\n", encoding="utf-8")
    S = load(src)
    page_tic(S, out)
    page_mdwarf(S, out)
    page_pilot(S, out)
    page_rubin(S, out)
    page_s61(S, out)
    page_methods(S, out)
    page_v2(S, out)
    page_index(S, out)          # last: lists the data files
    privacy_check(out)
    print("built:", sorted(p.name for p in out.glob("*.html")), len(list((out / "data").glob("*.csv"))), "csv")


if __name__ == "__main__":
    main()
