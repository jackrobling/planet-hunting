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
PAGES = [("index.html", "Overview"), ("tic-154904433.html", "New candidate"), ("survey-v2.html", "Main survey"), ("checked-signals.html", "25 signals checked"), ("tic-264003924.html", "TIC 264003924"),
         ("rubin.html", "Rubin and TESS"), ("m-dwarf-search.html", "Earlier: M dwarfs"), ("usp-pilot.html", "Earlier: short orbits"),
         ("sector-61.html", "Earlier: Sector 61"), ("methods.html", "Methods"), ("glossary.html", "Glossary")]
DESCRIPTION = ("A home search of public NASA TESS data for planets around nearby red dwarfs: star lists, signals, "
               "error rates and what was found.")
SUPERSEDED = ('<p>Earlier search. All of these stars were searched again in the <a href="survey-v2.html">main survey</a>, '
              "whose results replace these.</p>")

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
<meta name="description" content="{esc(DESCRIPTION)}">
<link rel="preload" href="fonts/JetBrainsMono-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="site.css"></head>
<body><header><div class="brand"><a href="index.html">planet-hunting</a></div><nav>{nav}</nav></header>
<main>{body}</main>
<footer>Jack Robling · tables <a href="{REPO}/blob/main/LICENSE.md">CC BY 4.0</a> · <a href="{REPO}/blob/main/CITATION.cff">cite</a> · <a href="{REPO}/issues">report an error</a><br>
Built {TODAY} from the result files by <a href="src/build.py">src/build.py</a> · <a href="{REPO}">{REPO.replace("https://", "")}</a> ·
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
EUM = "https://github.com/eumemic/exoplanets/tree/main/results_public"   # public tables of 2026-10-08; compressed, so search inside the .csv.gz files
PRIOR_264 = [
    ("2026-10-08", "eumemic", "community signal lists, at twice the period; per arXiv:2612.26493 (note under its Table 4). In the compressed table all_signals_faint_t2.csv.gz of the public repository", EUM),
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
            "<p>A possible planet slightly larger than Earth that circles a red dwarf 255 light-years (78 parsecs) away every 8 hours. "
            "Others reported it first (dates below). An independent search found the same signal and tested it. It is a candidate: "
            f"the calculated chance that something other than a planet on this star causes the dip is about {100 * s['FPP_centroid'][0]:.0f}%.</p>",
            kv([("Period", f"{num(eph['P'], 7)} ± {num(eph['eP_inflated'], 7)} d ({num(eph['P'] * 24, 2)} h)"),
                ("Radius", f"{tp('rp_earth', 2)} R⊕ from the full transit model; the search tables give the quicker box-fit value of about 1.12"),
                ("False-positive probability", f"FPP {num(s['FPP_centroid'][0], 3)}, NFPP {num(s['NFPP_centroid'][0], 5)} with the centroid constraint; "
                                               f"NFPP {num(s['NFPP'][0], 4)} without it"),
                ("Status", "likely planet (Giacalone et al. 2021) only with the centroid constraint; not validated; no high-resolution imaging exists")],
               tid="key-result")]
    body.append(h2("What would settle it"))
    body.append("<ul><li>Speckle or adaptive-optics imaging with a contrast curve: constrains the planet-on-companion scenarios (STP, PTP).</li>"
                "<li>Seeing-limited photometry of the two faint neighbours during predicted transits.</li>"
                f"<li>Ephemeris for scheduling: T<sub>c</sub> = BTJD {num(eph['T0'], 5)} + {num(eph['P'], 7)} × n; "
                f"timing uncertainty grows by {num(eph['eP_inflated'] * 1440 * 1095, 1)} min per 1,095 cycles (≈ 1 yr).</li></ul>")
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
        *([("Older data, sectors 27–55", f"SNR {S['v2_264']['window_snr']:.1f} at the predicted period; best of 30 false periods {S['v2_264']['control_max']:.1f}",
            "the dip recurs in data the search had not used")] if S.get("v2_264") else []),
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
         f"{len(excl)} of the neighbours that TRICERATOPS considers are excluded at ≥ 3σ by the centroid"),
        ("Criteria (Giacalone et al. 2021)", "likely planet: FPP &lt; 0.5 and NFPP &lt; 0.001; validated: FPP &lt; 0.015 and NFPP &lt; 0.001",
         "likely planet only with the centroid constraint; not validated"),
        ("Setup", f"{len(S['tri_runs'])} runs × N = {prose_int(tri['N'])}; exposure 200 s; PDCSAP depth; pinned dependencies (PyTransit 2.2, celerite 0.4.3)",
         "star CCD positions from the TPF WCS: TRICERATOPS misplaces the TESScut origin when the cutout is truncated at a CCD edge (sector 79)")]))
    body.append(Table(sc, [("scenario", "Scenario", "", "text", 0), ("meaning", "Meaning", "", "text", 0),
                           ("all_mean", "Prob. (all neighbours)", "", "sci", 4), ("all_std", "σ", "", "sci", 4),
                           ("cen_mean", "Prob. (centroid)", "", "sci", 4), ("cen_std", "σ", "", "sci", 4)],
                      desc="mean and standard deviation over runs", csv=tbl_csv(sc, out, "tic264003924_triceratops_scenarios.csv")).html())
    page("tic-264003924.html", "TIC 264003924", "".join(body), out)


def page_mdwarf(S, out):
    mdw, sel, cand, sig, inv = S["mdw"], S["sel"], S["cand"], S["sig"], S["inv"]
    st = mdw.status.value_counts()
    funnel = [("Gaia DR3 M dwarfs within 100 pc (BP−RP > 2.0, M_G > 8.5), with 2MASS Ks", "179,160 queried; 174,801 with valid M_Ks"),
              ("With TESS-SPOC FFI light curves in sectors 56–86", prose_int(len(mdw))),
              ("Already covered: 2-min data, TOI/CTOI host or TESS EB catalogue", prose_int(st.get("worked", 0))),
              ("Not yet covered, with an official TCE on the star", prose_int(st.get("TCE on star", 0))),
              ("Not yet covered, no TCE", prose_int(st.get("unworked", 0))),
              ("Selected: SNR(1.5 R⊕, 3 d) ≥ 7.3 after dilution, RUWE ≤ 1.4, contamination &lt; 1, clean TIC entry",
               f"{prose_int(len(sel))} stars, {prose_int(sel.n_sectors.sum())} light curves")]
    c = cand.copy().sort_values("sde", ascending=False)
    c["verdict"] = c["class"].map(VERDICT).fillna(c["class"])
    nweak = int((c.drop_duplicates("tic").verdict == "candidate (weak)").sum())
    body = ["<h1>Earlier search: 1,089 nearby M dwarfs</h1>", SUPERSEDED,
            "<p>NASA's automatic search of the full-frame images looks only for dips of 2 hours or longer. Planets with orbits of 1–5 days around small red dwarfs cross in 0.5–1.5 hours, "
            "so some can be missed. Each star's sectors (56–86) are stacked and searched at 0.25–25 d with trial durations scaled to the star. "
            f'Result: one candidate, <a href="tic-264003924.html">TIC 264003924.01</a>, reported earlier by others, and {nweak} stars with a weak signal. '
            f"Signals this weak are about as common in light curves turned upside down. One of the {nweak}, TIC 167088080, recurred in older data in the main survey; Goyal had reported it on 2026-11-16.</p>",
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
                      desc="all detections above the cuts, strongest first; a star counts under the verdict of its strongest signal", csv="mdwarf_detections_vetted.csv", wrap={"reasons"}).html())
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
    page("m-dwarf-search.html", "Earlier: M dwarfs", "".join(body), out)


def page_pilot(S, out):
    P, nov, fz = S["pilot"], S["nov"], S["frozen"]
    body = ["<h1>Earlier search: orbits of 6 to 24 hours, 566 red dwarfs</h1>", SUPERSEDED,
            "<p>566 red dwarfs were searched for planets that orbit in under a day. No new candidate was found. "
            "Two weak signals were tested against data kept aside for the purpose, and neither came back.</p>",
            "<p>The stars were missed by the 3-day ranking and favoured at short periods (5.8 ≤ SNR(1.5 R⊕, 3 d) &lt; 7.3, ≥ 5 sectors, contamination &lt; 0.20). "
            "Calibration, controls and settings were fixed before the search. The latest third of each star's sectors (at least two) was held out.</p>"]
    body.append(h2("Had anyone reported signals on these stars?"))
    nov = nov.copy()
    nov["class_label"] = nov.novelty_class.map(NOVELTY).fillna(nov.novelty_class)
    cc = nov.class_label.value_counts()
    body.append(kv([(k, f"{v}") for k, v in cc.items()] + [
        ("Of all 566: also searched by others, nothing reported", str(int(nov.searched_by_others_no_report.notna().sum()))),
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
                      desc=f"stars with prior reports or official TCEs; {len(flagged)} of {len(nov)} stars, the file has all", csv="usp_pilot_novelty_566.csv", wrap={"prior_report"}).html())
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
    page("usp-pilot.html", "Earlier: short orbits", "".join(body), out)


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
    body = ["<h1>Rubin and TESS: which star makes the dip?</h1>",
            "<p>TESS pixels are large, so several stars share one. The Rubin Observatory sees those stars separately. Its public data are still too sparse to say which star causes any of the dips tested.</p>"
            "<p>For every TESS planet candidate and TESS eclipsing binary south of +10°, Rubin alert objects within 63″ (3 TESS pixels) are tested for dimming at the TESS ephemeris. "
            "Data are public LSST alerts through the Fink broker. Each test is compared with the same statistic at up to 500 random epochs, "
            "and the measured dimming with the depth the neighbour would need to make the TESS dip.</p>"]
    body.append(h2("Coverage (first run)"))
    body.append(kv([
        ("TESS signals south of +10°", f"{prose_int(len(cands))}: TOI {prose_int(kinds.get('TOI', 0))}, CTOI {prose_int(kinds.get('CTOI', 0))} (not promoted), TESS EB {prose_int(kinds.get('EB', 0))}"),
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
    body.append(f"<p>No dip is traced to a neighbour by its Rubin measurements. Neighbours marked too faint would have to lose more than all of their light to cause the dip. One neighbour's blind Lomb-Scargle period is a harmonic of the TESS period: {hmtxt}.</p>"
                if len(hm) else "<p>No dip is traced to a neighbour by its Rubin measurements. Neighbours marked too faint would have to lose more than all of their light to cause the dip.</p>")
    t = tests.copy().sort_values("p_emp")
    t["candidate"] = t.cand.apply(lambda c: f"TIC {c.split('-')[1]}" if c.startswith("EB-") else c.replace("-", " "))
    t["kind"] = t.disp.astype(str).str.replace("EB:morph=", "EB, morphology ", regex=False).str.replace("CTOI:", "CTOI, ", regex=False)
    t["need"] = t.required_eclipse_depth.apply(lambda v: ("—" if isnan(v) else "> 100 (too faint)" if v > 1 else num(v * 100, 1), v))
    t["meas"] = t.measured_frac_depth.apply(lambda v: ("—" if isnan(v) else num(v * 100, 2), v))
    write_csv(tests, out, "rubin_tess_pairs.csv")
    body.append(Table(t, [("candidate", "TESS candidate", "", "text", 0), ("kind", "Type", "", "text", 0), ("P", "P", "d", "num", 4),
                          ("depth_ppm", "TESS depth", "ppm", "num", 0), ("diaObjectId", "Rubin diaObjectId", "", "text", 0), ("sep_arcsec", "Sep", "″", "num", 1),
                          ("n_points", "Points", "", "int", 0), ("n_in_window", "In window", "", "int", 0), ("bands", "Bands", "", "text", 0),
                          ("null_n", "Null epochs", "", "int", 0), ("z", "z", "", "num", 2), ("p_emp", "p", "", "num", 3),
                          ("gaia_g_neighbour", "G", "mag", "num", 2), ("need", "Depth needed", "%", "pair", 0), ("meas", "Depth measured", "%", "pair", 0),
                          ("blind_period", "Blind period", "d", "num", 4)],
                      desc="every tested pair, most significant first; negative z means dimming", csv="rubin_tess_pairs.csv").html())
    body.append(h2("Sensitivity: injected eclipses in the real Rubin light curves"))
    inj = inj.copy()
    inj["rec"] = inj.p <= 0.01
    sens = inj.groupby("depth").agg(trials=("p", "size"), in_window=("n_in", lambda x: (x > 0).mean()), recovered=("rec", "mean")).reset_index()
    sens["depth_pct"] = sens.depth * 100
    write_csv(inj.drop(columns=["rec"]), out, "rubin_injection_recovery.csv")
    body.append(Table(sens, [("depth_pct", "Eclipse depth", "%", "num", 0), ("trials", "Trials", "", "int", 0),
                             ("in_window", "Any point in window", "fraction", "num", 2), ("recovered", "Recovered (p ≤ 0.01)", "fraction", "num", 2)],
                      desc="eclipses injected at random ephemerides", csv="rubin_injection_recovery.csv").html())
    body.append(f"<p>{inj.obj.nunique()} objects with Gaia G; random ephemerides with P 0.5–10 d and 1–4 h eclipses. The limit is how often Rubin has observed each star. "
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
    page("rubin.html", "Rubin and TESS", "".join(body), out)


def page_s61(S, out):
    d, comp, cand = S["s61_det"], S["s61_comp"], S["s61_cand"]
    vc = d["class"].value_counts().reset_index()
    vc.columns = ["class", "detections"]
    body = ["<h1>Earlier search: Sector 61</h1>",
            "<p>The first search: every star with fast (2-minute) measurements in one 27-day TESS observing block, whatever its type.</p>"
            f"<p>{prose_int(d.tic.nunique())} stars with detections out of 10,042 searched (12,211 light curves; 2,169 unusable). "
            "Single sector, 3 passes, 0.5 d to half the baseline. "
            f"All {prose_int(len(d))} detections were classified by catalogue cross-match (TOI, CTOI, TESS EB) and simple cuts. "
            f"{len(cand)} unlisted or new-period signals on {cand.tic.nunique()} stars were then vetted in detail; "
            f"{int(cand['flags'].isna().sum())} of those carry no flag: the automatic checks found no fault. Only the signals listed under follow-up were examined further. "
            "The others have not been examined and are not planet candidates.</p>"]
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
    page("sector-61.html", "Earlier: Sector 61", "".join(body), out)


def page_methods(S, out):
    cmp_inj, cmp_null, cmp_n = load_study(S["src"], V2_COMPARE)
    rows = []
    for v in ("v2.0", "v2.1", "v2.2"):
        q, kbad = cmp_inj[cmp_inj.version == v], cmp_null[(cmp_null.version == v) & (cmp_null.outcome == "crossing")].tic.nunique()
        rows.append({"version": v, "recovery": 100 * q.ok.mean(), "long": 100 * q[q.period_d > 10].ok.mean(), "stars": kbad, "per1000": 1000 * kbad / cmp_n})
    vs = pd.DataFrame(rows)
    i3, n3, m3 = load_study(S["src"], "tuning-t20261222v23")
    ok = i3.pivot(index="tic", columns="version", values="ok") if i3.tic.is_unique else i3.assign(k=i3.control_id.str.extract(r"(inj\d+)")[0]).pivot(index="k", columns="version", values="ok")
    body = ["<h1>Methods</h1>",
            "<ol><li>Download the light curves and remove slow changes in brightness.</li><li>Fold each light curve at every trial period and keep the best repeating dip.</li>"
            "<li>Reject impostors: eclipsing binaries, starspots, instrument effects and neighbouring stars.</li>"
            "<li>Predict the dip in older data that the search has not used, and test it there.</li><li>Check whether anyone has reported the signal before.</li></ol>",
            "<p>The search code is not public.</p>",
            h2("Main survey"), kv([
        ("Light curves", "TESS-SPOC full-frame images, 200 s, sectors 56–86, PDCSAP flux, quality = 0; MIT QLP, SAP flux, sectors 87–98 where TESS-SPOC has none; each sector weighted by its noise"),
        ("Two versions", "running Tukey biweight, 10 h window, flares masked; with and without starspot modulation removed; a star with no modulation is searched once"),
        ("Trial periods", "0.25–25 d; drift over the baseline at most ⅓ of the shortest trial duration, which is at least 20 min; 7 durations scaled to the star"),
        ("Impostor checks", "second eclipse and odd-even depth measured against the correlated noise of the light curve, and rejected only if they are also a sizeable part of the main dip"),
        ("Detection", "SNR ≥ 7.3, at least 3 transits, and an SDE floor that is higher for long periods and for light curves with spots left in"),
        ("Variability", "a periodogram peak at P/2, P or 2P, with the transit windows removed, rejects a signal only if a sine fits the folded light curve about as well as a box; so does a similar dip in the inverted light curve"),
        ("Held-out test", "sectors 27–55; period, epoch and depth recorded with a hash first; the dip must exceed 30 control periods, agree in depth within 3σ and keep one ephemeris across both data sets"),
        ("Position", "flux-weighted centroid shift in the target pixel files of all sectors, measured against Gaia DR3 positions"),
        ("Prior reports", "Zenodo by TIC number, ExoFOP, arXiv and community signal lists for every recovered signal")]),
        h3("How the settings were chosen"),
        f"<p>Each version was scored once on data that no version had used: artificial transits, and light curves turned upside down. Version 2.1 had shown no false alarm in 2,949 stars, "
        f"on the light curves used to choose its thresholds. On {prose_int(cmp_n)} fresh stars its rate was {vs.per1000[1]:.1f} per 1,000. A rate measured on the data used for tuning is usually too low.</p>",
        Table(vs, [("version", "Settings", "", "text", 0), ("recovery", "Artificial transits recovered", "%", "num", 1), ("long", "at 10–20 d", "%", "num", 1),
                   ("stars", "Stars with a false alarm", "", "int", 0), ("per1000", "per 1,000 stars", "", "num", 1)],
              desc="v2.1 and v2.2 do not differ measurably in false alarms; v2.0 finds more at 10–20 d, at about ten times the false alarms",
              csv=tbl_csv(vs, out, "survey_v2_settings.csv")).html(),
        f"<p>Version 2.3 changed the variability rule. On a second fresh set of {prose_int(len(ok))} artificial transits it recovered {int((ok['v2.3'] & ~ok['v2.2']).sum())} more than version 2.2 and lost {int((ok['v2.2'] & ~ok['v2.3']).sum())}, "
        f"with the same number of false alarms. The idea comes from the <a href='https://arxiv.org/abs/2611.21758'>NEMESIS</a> survey.</p>",
        (lambda q: f"<p>Version 2.4 added the QLP sectors and the weights. On {prose_int(int((q[0].version == 'spoc').sum()))} artificial transits in 1,503 stars with QLP data it recovered {int(q[0][q[0].version == 'spoc_qlp'].ok.sum())}, "
                   f"against {int(q[0][q[0].version == 'spoc'].ok.sum())} for version 2.3, with 3 against 4 false alarms in {prose_int(q[2])} stars.</p>")(load_study(S["src"], V2_STUDY4)),
        (lambda q: f"<p>Version 2.5 changed the removal of slow brightness changes and the impostor checks. On {prose_int(int((q[0].version == 'v2.5').sum()))} artificial transits in stars that no version had used, it recovered {int(q[0][q[0].version == 'v2.5'].ok.sum())}, "
                   f"against {int(q[0][q[0].version == 'v2.4'].ok.sum())} for version 2.4. In {prose_int(q[2])} upside-down light curves, {q[1][(q[1].version == 'v2.5') & (q[1].outcome == 'crossing')].tic.nunique()} against {q[1][(q[1].version == 'v2.4') & (q[1].outcome == 'crossing')].tic.nunique()} stars gave a false alarm. "
                   "It masks flares, which can make the upside-down test look better than it is. A second test, with the two halves of every sector exchanged, gave 2 against 3 false alarms in 1,104 stars.</p>")(load_study(S["src"], V2_STUDY)),
        h2("Earlier searches"), kv([
        ("Hardware", "RTX 4070 Ti, CuPy; custom CUDA box-least-squares kernel"),
        ("Kernel", "one block per (light curve, trial frequency); 1,024 phase bins in shared memory, prefix-sum box scan, wrap-around windows; fold phase in double precision"),
        ("Statistic", "signal residue SR = s² / (r(1 − r)); SNR on 1-h binned noise; SDE on the detrended spectrum"),
        ("Frequency grid", "phase drift over the baseline ≤ ⅓ of the shortest trial duration; durations scaled by (ρ*/ρsun)^(−1/3), 20-min floor"),
        ("Light curves", "TESS-SPOC FFI (200 s) and SPOC 2-min PDCSAP; quality = 0"),
        ("Detrending", "running median (6 h for M dwarfs; 18 h for sector 61); upward 4σ clipping; spot modulation prewhitened only when significant and when a sine beats a box at that period"),
        ("Detection cuts", "SNR ≥ 7.3, SDE ≥ 7, ≥ 3 transits (≥ 2 single-sector); candidate level SDE ≥ 12")]),
        h3("Vetting rules")]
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
        ("Earlier reports (2026-12-22)", "'no earlier report' for TIC 154904433; Eumemic’s tables of 2026-10-08 not credited for TIC 456905345 and 167088080, and called not found for TIC 264003924",
         "all four signals are in those tables; they are compressed, and the searches did not read them"),
        ("TIC 264003924 neighbour IDs (2026-12-21)", "Gaia DR3 2302635458923524608 and 2302635463214072320",
         "Gaia DR3 2302635458923524480 and 2302635463214072192; the last digits had been rounded by a float conversion. "
         "Positions, magnitudes and statistics were correct"),
        ("Earlier reports (2026-12-28)", "TIC 32032816: nobody had proposed it as a candidate; TIC 286763141 and 416713645: Eumemic first; TIC 229479346: Gathright first; TIC 232623462: none found",
         "first reports: Lastovka et al. 2026-10-20; Tschudi 2026-07-26 and Lafarga et al. 2026-03-23; Yavuz 2026-10-27; Gathright 2026-11-28 (search peak)"),
        ("Position errors (2026-12-27)", "the dips of TIC 186700494 and TIC 232623462 come from neighbouring stars",
         "open: the errors of that measurement were too small, as a check on confirmed planets showed"),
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
    "checked_signals.csv": "25 recovered signals with status, odds and first report",
    "mdwarf_targets_1089.csv": "M-dwarf search targets with stellar parameters",
    "mdwarf_detections_vetted.csv": "M-dwarf search detections with verdicts and reasons",
    "mdwarf_inverted_control.csv": "real vs inverted detection counts",
    "mdwarf_notable_verdicts.csv": "cases that shaped the vetting rules",
    "tic264003924_per_sector.csv": "TIC 264003924 per-sector depth, timing, centroid",
    "tic264003924_triceratops_scenarios.csv": "TIC 264003924 scenario probabilities",
    "tic264003924_neighbours_not_excluded.csv": "TIC 264003924 neighbours still allowed",
    "survey_v2_stars.csv": "every star searched, with stellar parameters",
    "survey_v2_recovered.csv": "signals recovered in older data, with first reports",
    "survey_v2_later_recovered.csv": "later searches: signals recovered in older data, with first reports",
    "survey_v2_later_stars.csv": "later searches: every star searched for the first time",
    "survey_v2_verdicts.csv": "counts at each step from stars to signals",
    "survey_v2_sensitivity.csv": "fraction of artificial transits recovered, by radius and period",
    "survey_v2_settings.csv": "three earlier versions of the settings scored on one data set",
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


# Main survey campaigns, and the blind first tests of the same signals
V2_RUNS = ["v25-20261223-010439"]
V2_PREV = "v24-20261222-140754"          # found TIC 154904433.01; also tested TIC 264003924
V2_FIRST = "v22-20261221-225327"
V2_LISTS = {1: "main list", 2: "main list", 3: "extension 1", 4: "extension 2", 5: "extension 3"}
V2_STUDY, V2_VERSION = "tuning-t20261223v25", "v2.5"      # sensitivity and false alarms, on stars no version was tuned on
V2_STUDY4, V2_NOW = "tuning-t20261222v24", "2.5"            # QLP sectors: gain of version 2.4 (Methods)
NEW = 154904433
RELEASE = REPO + "/tree/v2026.12.22.4/releases/v2026.12.22.4"
DOI = "10.5281/zenodo.25547464"      # Zenodo: always the latest version
V2_COMPARE = "tuning-t20261221v22"                          # v2.0, v2.1 and v2.2 on one data set
V2_BANDS = [(0.25, 1, "0.25–1 d"), (1, 3, "1–3 d"), (3, 10, "3–10 d"), (10, 20.01, "10–20 d")]
# first public report found, and the published ephemeris where the record gives one
V2_REPORTS = {
    154904433: ("Eumemic tables, 2026-10-08, rejected there", EUM, 0.903666593368146, 1816.9360872604668),
    456905345: ("Eumemic tables, 2026-10-08; as a candidate: Wachter, 2026-11-20", EUM, 3.5917431072917188, 1765.377056498055),      # Wachter: zenodo 24391920
    356199013: ("Goyal, 2026-11-16", "https://zenodo.org/records/24290801", 3.718456, 2855.6521),
    167088080: ("Eumemic tables, 2026-10-08; as a candidate: Goyal, 2026-11-16", EUM, 0.9799488801671568, 1325.5903088319803),      # Goyal: zenodo 24290801
    372784556: ("Eumemic tables, 2026-10-08, at twice the period; then Reckling, 2026-10-23", EUM, None, None),      # Reckling: zenodo 23661563
    229479346: ("Yavuz (Planodia), 2026-10-27; on a neighbouring star: Gathright, 2026-11-28", "https://zenodo.org/records/23680741", None, None),
    167723381: ("Goyal, 2026-11-16", "https://zenodo.org/records/24290801", None, None),
    264003924: ("see its page", "tic-264003924.html", None, None)}
# localization reused from an earlier campaign where the run's own attempt failed (Gaia archive outage)
V2_LOC = {264003924: "v21-20261221-121500"}
V2_OFF = {229479346}
V2_CLASS = {"EB: two eclipses": "eclipsing binary (two eclipses)", "below threshold": "too weak", "flagged": "odd shape, alternating depths or too few events",
            "known FFI TCE": "known official TCE", "known TCE": "known official TCE", "systematic": "spacecraft systematic", "variability": "stellar variability",
            "blend: Gaia EB": "neighbouring eclipsing binary", "blend lead: catalog variable": "possible neighbouring variable",
            "candidate": "sent to the held-out test", "candidate (weak)": "sent to the held-out test"}


def word(n):
    return ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
            "sixteen", "seventeen", "eighteen", "nineteen", "twenty")[n] if n < 21 else str(n)


def load_study(src, name):
    """Injections, inverted stars and the number of inverted stars searched, from a study's review package."""
    pk = src / "review" / name
    c, t = pd.read_csv(pk / "controls.csv"), pd.read_csv(pk / "targets.csv")
    c["version"] = c.protocol_version.str.removeprefix("tuning-")
    inj = c[c.control_type == "injection"].copy()
    inj["rp"] = inj.reason.str.extract(r"Rp ([0-9.]+) Earth")[0].astype(float)
    inj["ok"] = inj.outcome == "recovered"
    return inj, c[c.control_type == "inverted"], int((t.selection_tier.str.contains("inverted-search star") & (t.search_status == "searched")).sum())


def load_v2(src):
    """Main survey results from the campaign folders."""
    V = {"tics": [], "vet": [], "hold": []}
    for run in V2_RUNS:
        d = src / "results" / "daily" / run
        if json.loads((d / "run_info.json").read_text(encoding="utf-8"))["status"] != "ok":
            raise SystemExit(f"{run} did not finish")
        V["tics"].append(pd.read_csv(d / "search_rows.csv", usecols=["tic"]).drop_duplicates())
        V["vet"].append(pd.read_csv(d / "vetting.csv"))
        if (d / "holdout_v2.csv").stat().st_size > 5:
            V["hold"].append(pd.read_csv(d / "holdout_v2.csv").assign(run=run))
    V = {k: pd.concat(v, ignore_index=True) for k, v in V.items()}
    t = pd.read_csv(src / "catalogs" / "targets_survey.csv", dtype={"source_id": str})
    if V["tics"].tic.duplicated().any():
        raise SystemExit("a star is counted twice")
    V["stars"] = t[t.tic.isin(V["tics"].tic)].assign(sample=lambda x: x.tier.map(V2_LISTS))
    first = pd.read_csv(src / "results" / "daily" / V2_FIRST / "holdout_v2.csv")
    V["blind"] = set(first[first.blind & (first.verdict == "recovered")].tic) | set(V["hold"][V["hold"].blind & (V["hold"].verdict == "recovered")].tic)
    z = []
    for _, h in V["hold"].iterrows():
        val = None
        for tag in (h.run, f"{h.run}-retry", V2_LOC.get(h.tic, h.run)):
            f = src / "results" / "validation" / f"{h.tic}_centroid_shift_{tag}.json"
            if f.exists() and val is None:
                val = json.loads(f.read_text())["z_target"]
        z.append(val)
    V["hold"]["z_target"] = pd.to_numeric(pd.Series(z), errors="coerce")
    V["inj"], V["null"], V["n_null"] = load_study(src, V2_STUDY)
    V["inj"] = V["inj"][V["inj"].version == V2_VERSION]
    V["inj_prev"] = load_study(src, V2_STUDY)[0].query("version == 'v2.4'")
    V["null"] = V["null"][V["null"].version == V2_VERSION]
    prev = pd.read_csv(src / "results" / "daily" / V2_PREV / "holdout_v2.csv")
    V["prev"] = prev[prev.verdict == "recovered"].set_index("tic")
    V["qlp"] = int(pd.read_csv(src / "review" / f"campaign-{V2_RUNS[0]}" / "observations.csv", usecols=["tic", "product_version"], dtype=str).query("product_version == 'q01'").tic.nunique())
    return V


def binomial_interval(k, n):
    from scipy.stats import beta
    return (0.0 if k == 0 else beta.ppf(0.025, k, n - k + 1)), beta.ppf(0.975, k + 1, n - k)


# Searches after version 2.5: run, list, method version
LATER = [("v26-20261223-073800", "the 7,335 stars of the main survey, again", "2.6"), ("v26-20261223-083820", "stars never searched here", "2.6"),
         ("v27-20261223-135605", "10,000 stars of these two lists, again", "2.7"),
         ("v27-20261223-134345", "stars with known planets or candidates, whose dips were masked", "2.7"),
         ("v27-20261223-151334", "stars that also have 2-min data, first half", "2.7"), ("v27-20261223-160227", "stars that also have 2-min data, second half", "2.7")]
TESSA = "https://github.com/Rishi943/tessa"
LEAD = 32032816
CHECKED = "v2026.12.27.3"              # release with the statuses of the 25 recovered signals; copy in <src>/releases
NONE_FOUND = ("none found", "")
LATER_LOC = {154809195: "ev3", 286763141: "ev3"}      # the run could not locate dips with few events per sector; repeated after the correction
LASTOVKA, RAVEN = "https://arxiv.org/abs/2610.28518", "https://arxiv.org/abs/2603.22597"
LATER_REPORTS = {
    9066956: ("Edwards (TessHunter), 2026-10-06", "https://zenodo.org/records/23541981"),
    154809195: ("Montalto, community TOI, 2022", "https://exofop.ipac.caltech.edu/tess/target.php?id=154809195"),
    286763141: ("Tschudi, TOI-6284.02, 2026-07-26", "https://arxiv.org/abs/2607.23781"), 289623211: ("Eumemic tables, 2026-10-08", EUM),
    118244692: ("Eumemic tables, 2026-10-08, at twice the period", EUM), 399726097: ("Eumemic tables, 2026-10-08", EUM),
    416713645: ("Lafarga et al. (RAVEN), 2026-03-23", RAVEN), LEAD: ("Lastovka, Barclay, Wilson and Gilbert, 2026-10-20", LASTOVKA),
    186700494: NONE_FOUND, 232623462: ("Gathright, Transit Trials, 2026-11-28, search peak only", "https://github.com/derek/transit-trials")}


def later_searches(S, out, known):
    src, seen, rows, rec, stars = S["src"], set(), [], [], []
    for run, label, version in LATER:
        q = pd.read_csv(src / "review" / f"campaign-{run}" / "targets.csv", usecols=["tic"]).tic.astype(int)
        h = pd.read_csv(src / "results" / "daily" / run / "holdout_v2.csv")
        ok = h[h.verdict == "recovered"]
        fresh = set(q) - seen - known
        rows.append({"label": label, "version": version, "stars": q.nunique(), "fresh": len(fresh), "tested": len(h), "passed": len(ok)})
        stars += [{"tic": t, "first_run": run} for t in sorted(fresh)]
        seen |= set(q)
        for r in ok.itertuples():
            tic = int(r.tic)
            if tic in V2_REPORTS or tic in {x["tic"] for x in rec}:
                continue
            if tic not in LATER_REPORTS:
                raise SystemExit(f"TIC {tic}: no prior-report entry")          # never publish an unchecked signal
            if not r.blind:
                raise SystemExit(f"TIC {tic}: the table says that all tests were blind")
            z = json.loads((src / "results" / "validation" / f"{tic}_centroid_shift_{LATER_LOC.get(tic, run)}.json").read_text())["z_target"]
            rec.append({"tic": tic, "joint_P": r.joint_P, "joint_T0": r.joint_T0, "joint_dur_h": r.joint_dur_h, "joint_depth_ppm": r.joint_depth_ppm, "snr": r.snr,
                        "window_snr": r.window_snr, "control_max": r.control_max, "z_target": z, "report": LATER_REPORTS[tic]})
    rec = pd.DataFrame(rec)
    rec["source"] = np.where(rec.z_target >= 3, "open", "this star")
    off = sorted(rec[rec.z_target >= 3].tic)
    new = sum(r["fresh"] for r in rows)
    R = json.loads((src / "results" / "followup" / str(LEAD) / "result.json").read_text())
    a, b = R["test1"], R["test2"]
    if off != [186700494, 232623462] or not (a["pass"] and b["pass"]):
        raise SystemExit("the text about the later searches disagrees with the results")
    write_csv(rec.drop(columns=["report", "source"]).assign(first_report=[x for x, _ in rec.report], report_url=[u for _, u in rec.report]), out, "survey_v2_later_recovered.csv")
    write_csv(pd.DataFrame(stars), out, "survey_v2_later_stars.csv")
    rp = math.sqrt(a["joint_depth"]) * 0.2823 * 109.08
    unreported = [t for t in rec.tic if LATER_REPORTS[t] == NONE_FOUND]
    if len(unreported) != 1:
        raise SystemExit("the text about earlier reports disagrees with the list")
    earlier = len(rec) - 1
    tri = json.loads((src / "results" / "followup" / "all_20261223" / "validation" / f"{LEAD}_triceratops_pinned.json").read_text())["summary"]
    odds = tri["FPP_centroid"][0]
    if not 0.015 <= odds < 0.5 or tri["NFPP_centroid"][0] >= 0.001:
        raise SystemExit("the text about the false-positive odds disagrees with the result")
    body = [h2("Later searches, 23 December 2026"),
            f"<p>Versions 2.6 and 2.7 repeated the main survey and added {prose_int(new)} stars, which makes {prose_int(new + len(known))} in total. Version 2.6 is faster. "
            "Version 2.7 has a new test against older data: the dip must stand out among 100 false periods, keep its timing and have the shape of a transit. The rest of this page describes version 2.5.</p>",
            Table(pd.DataFrame(rows), [("label", "Stars", "", "text", 0), ("version", "Version", "", "text", 0), ("stars", "Searched", "", "int", 0), ("fresh", "For the first time", "", "int", 0),
                                       ("tested", "Signals tested in older data", "", "int", 0), ("passed", "Passed", "", "int", 0)], desc="a star can be in more than one row", csv="survey_v2_later_stars.csv").html(),
            f"<p>{word(len(rec)).capitalize()} signals passed that are not in the list above or on their own page. Others had already reported {word(earlier)} of them; for TIC {unreported[0]} no earlier report was found. The first position measurement put the dips of TIC {off[0]} and TIC {off[1]} on neighbouring stars; its errors were too small, and both are <a href=\"checked-signals.html\">open</a> now.</p>",
            Table(rec.sort_values("tic"), [("tic", "TIC", "", "int", 0), ("report", "First report found", "", "link", 0), ("joint_P", "Period", "d", "num", 5), ("source", "Dip comes from", "", "text", 0),
                                           ("joint_depth_ppm", "Depth", "ppm", "num", 0), ("snr", "SNR", "", "num", 1), ("window_snr", "SNR in older data", "", "num", 1),
                                           ("control_max", "Best false period", "", "num", 1), ("z_target", "Offset", "σ", "num", 1)],
                  desc="all tests were blind; version 2.7 passes a signal if at most 4 of 100 false periods do as well; version 2.6 tested TIC 9066956, against 30; offset: first measurement, in units of its uncertainty, replaced on the page of the 25 signals",
                  csv="survey_v2_later_recovered.csv").html(),
            h3(f"TIC {LEAD}: a possible planet, not confirmed"),
            f"<p>This red dwarf, 208 light-years away, dims by {a['joint_depth'] * 100:.2f}% every {a['joint_P']:.4f} days. A planet of about {rp:.1f} times Earth's size would do that. "
            f'<a href="{LASTOVKA}">Lastovka, Barclay, Wilson and Gilbert</a> had already proposed it as a planet candidate on 20 October 2026, with a period of 8.0 days and the same first transit. '
            f'<a href="{TESSA}">Tessa</a>, an automated search, listed the same dip on 3 November 2026 and rejected it because it was weaker than its limit. <a href="https://zenodo.org/records/23541981">TessHunter</a> had rejected a signal on this star and does not give its period. '
            'One large catalogue, <a href="https://arxiv.org/abs/2604.18579">T16</a>, could not be opened for this check.</p>',
            f"<p>The dip passed the blind test in sectors 27–37. It was then tested in 2-min data of nine sectors from 2018 and 2019 that had not been used here, with the times written down first. "
            f"At those times the star was fainter by {b['depth'] * 1e6:,.0f} ppm, {b['z']:.1f} times the noise. A search of the same data near this period gave SNR {a['hold_snr']:.1f}, against {a['control_max']:.1f} for the best of 100 false periods, so that part was passed by a small margin. "
            "Tessa's result probably includes these nine sectors, so this second test was not fully blind.</p>",
            "<p>Odd and even dips agree in depth, and there is no sign of a second eclipse half an orbit later. Two faint stars 11″ and 12″ away are close enough to the measured position to cause the dip, and <a href=\"checked-signals.html\">need to be checked</a> with a larger telescope. "
            f"If the dip is real, the chance that something other than a planet causes it is about {100 * odds:.0f}%, calculated with TRICERATOPS. It would have to be below 1.5% to call the planet validated. The star has spots and flares, and a second dip near 13.1 days that is not explained.</p>"]
    return "".join(body), new


def page_v2(S, out):
    V = load_v2(S["src"])
    stars, vet, hold, inj = V["stars"], V["vet"], V["hold"], V["inj"]
    n = len(stars)
    for older, name in ((S["sel"].tic, "M-dwarf search"), (S["nov"].tic, "short-orbit search")):
        if not set(older) <= set(stars.tic):
            raise SystemExit(f"{name}: some stars are not in the main survey")
    write_csv(stars[["tic", "source_id", "ra", "dec", "tmag", "rstar", "mstar", "n_sectors", "contratio", "sample"]], out, "survey_v2_stars.csv")
    rec = hold[hold.verdict == "recovered"].copy()
    missing = set(rec.tic) - set(V2_REPORTS)
    if missing:
        raise SystemExit(f"recovered signals without a prior-report entry: {missing}")   # never publish an unchecked signal
    vr = vet.drop_duplicates("hypothesis_id").set_index("hypothesis_id")
    rec["rp"] = [vr.loc[h, "rp_ref_earth"] for h in rec.signal_id]
    rec["report"] = [V2_REPORTS[t][:2] for t in rec.tic]
    rec["dt_min"] = [(lambda P, T0: float("nan") if P is None else abs((r.joint_T0 - T0) - round((r.joint_T0 - T0) / P) * P) * 1440)(*V2_REPORTS[r.tic][2:])
                     for r in rec.itertuples()]
    if rec.z_target.isna().any():
        raise SystemExit("a recovered signal has no position check")
    rec["off"] = rec.z_target >= 3
    if set(rec[rec.off].tic) != V2_OFF & set(rec.tic):
        raise SystemExit("position checks disagree with the text about neighbouring stars")
    rec["source"] = np.where(rec.off, "a neighbouring star", "this star")
    rec["blind_first"] = rec.tic.isin(V["blind"])
    rec["blind_txt"] = np.where(rec.blind_first, "yes", "no")
    rec = rec.sort_values(["blind_first", "off", "snr"], ascending=[False, True, False])
    csv = rec[["tic", "joint_P", "joint_T0", "joint_dur_h", "joint_depth_ppm", "rp", "snr", "sde", "window_snr", "control_max", "blind_first", "z_target", "dt_min"]].copy()
    csv["first_report"] = [a for a, _ in rec.report]
    csv["report_url"] = [u if u.startswith("http") else f"https://jackrobling.github.io/planet-hunting/{u}" for _, u in rec.report]
    write_csv(csv, out, "survey_v2_recovered.csv")
    vc = hold.verdict.value_counts()
    k = len(rec)
    ncand, nfail, nopen = int((~rec.off).sum()), int(vc.get("not_recovered", 0)), int(vc.get("inadequate_coverage", 0))
    if ncand != k - 1 or NEW in set(rec.tic) or 264003924 in set(hold.tic) or NEW not in V["prev"].index or 264003924 not in V["prev"].index or len(hold) != k + nfail + nopen:
        raise SystemExit("the opening text assumes no new signal, one off target, and two earlier candidates not tested")
    sr = pd.read_csv(S["src"] / "results" / "daily" / V2_RUNS[0] / "search_rows.csv").query("tic == @NEW and stream == 'prewhitened'").iloc[0]
    blind = sorted(V["blind"] & set(rec.tic), reverse=True)
    W = lambda x: word(x).capitalize()  # noqa: E731
    body = [f"<h1>Main survey: {prose_int(n)} nearby red dwarfs</h1>",
            f"<p>Version {V2_NOW}, December 2026. The search covered red dwarfs within 100 parsecs (326 light-years) and orbits from 6 hours to 25 days, "
            f"using TESS images from sectors 56–98 (September 2022 to January 2026). It found no new planet candidate.</p>",
            f'<p>The previous version, 2.4, found one candidate that, as far as we know, nobody had proposed before: <a href="tic-154904433.html">TIC 154904433.01</a>. It has not been confirmed. '
            f"Version {V2_NOW} finds more planets in tests, but it did not select this one. It measures the same dip just below two of its limits: SNR {sr.snr:.2f}, where 7.3 is needed, and SDE {sr.sde:.2f}, where 9 is needed.</p>",
            f"<p>{W(len(hold))} signals passed the checks for false alarms. Each was then tested against older TESS data, sectors 27–55, that the search had not used: "
            f"the period and timing were written down first, and the older data had to show the dip at the predicted times. "
            f"{W(k)} passed{f', {word(nfail)} failed' if nfail else ''}{f', and {word(nopen)} had no usable older data' if nopen else ''}.</p>",
            f"<p>Other people had already reported all {word(k)}. {W(ncand)} are planet candidates and none is a confirmed planet. The dip of TIC 229479346 comes from a fainter star about 32″ away, as Gathright had found. "
            f"For {', '.join(f'TIC {t}' for t in blind[:-1])} and TIC {blind[-1]} the first test was blind: none of the older data had been downloaded when the prediction was written down.</p>",
            "<p>TIC 372784556 had narrowly failed in earlier versions. It passed after the older data were cleaned in the same way as the newer data. "
            "Those older data had been looked at before, so this is not an independent test. "
            "Reckling (<a href='https://zenodo.org/records/23599357'>2026-10-23</a>) and Hoyer (<a href='https://zenodo.org/records/25055686'>2026-12-10</a>) had reported it with the same period, 0.4981 days.</p>",
            f'<p><a href="tic-264003924.html">TIC 264003924</a> was not tested in this version because of an error. A rule removes dips whose period is shared by five or more stars, which points to the spacecraft. It counted dips instead of stars, and one other star had three at this period. '
            "The rule has been corrected since. Version 2.4 had confirmed this dip in the older data.</p>",
            h2(f"The {word(k)} signals")]
    body.append(Table(rec, [("tic", "TIC", "", "int", 0), ("report", "First report found", "", "link", 0), ("joint_P", "Period", "d", "num", 5), ("rp", "Radius", "R⊕", "num", 2),
                            ("source", "Dip comes from", "", "text", 0), ("blind_txt", "Blind test", "", "text", 0), ("joint_depth_ppm", "Depth", "ppm", "num", 0),
                            ("snr", "SNR", "", "num", 1), ("sde", "SDE", "", "num", 1), ("window_snr", "SNR in older data", "", "num", 1),
                            ("control_max", "Best of 30 false periods", "", "num", 1), ("z_target", "Offset", "σ", "num", 1), ("dt_min", "Timing", "min", "num", 1)],
                      desc="radius if the dip is a planet crossing this star; blind test: whether the first test of the signal, in any version, was blind; offset: distance of the dip from the star, in units of its uncertainty; "
                           "timing: difference from the published transit times", csv="survey_v2_recovered.csv").html())
    body.append("<p>A second search with separate software that reaches the same period and transit times makes a signal more credible. "
                'The author of the first report calls TIC 356199013 the weakest of <a href="https://zenodo.org/records/24848635">four new candidates</a>, because its transit is long for the star.</p>')
    later, n_later = later_searches(S, out, set(stars.tic.astype(int)))
    body.append(later)
    body.append(h2("What the search can and cannot find"))
    rows = []
    for rp, g in inj.groupby("rp"):
        row = {"rp": rp}
        for b, (lo, hi, _) in enumerate(V2_BANDS):
            q = g[(g.period_d > lo) & (g.period_d <= hi)]
            row[f"b{b}"], row[f"n{b}"] = q.ok.mean(), len(q)
        rows.append(row)
    grid = pd.DataFrame(rows)
    ns = [int(x) for b in range(len(V2_BANDS)) for x in grid[f"n{b}"]]
    named = grid.rename(columns={**{f"b{b}": f"recovered {l}" for b, (_, _, l) in enumerate(V2_BANDS)}, **{f"n{b}": f"injected {l}" for b, (_, _, l) in enumerate(V2_BANDS)}})
    g2 = grid.set_index("rp")
    lists = stars.groupby("sample").agg(stars=("tic", "size"), sectors=("n_sectors", "median")).reset_index()
    msec = lists.set_index("sample").sectors
    if min(g2.b0[2.0], g2.b1[2.0]) < 0.6 or max(g2.b0[1.0], g2.b1[1.0]) > 0.2 or min(g2.b0[3.0], g2.b1[3.0], g2.b2[3.0]) < 0.85:
        raise SystemExit("the sensitivity text disagrees with the table")
    body.append(f"<p>{prose_int(len(inj))} artificial transits were added to real light curves of {prose_int(inj.tic.nunique())} stars from the main list and extension 3 in which version 2.4 had found no signal, and the table gives the fraction that the search and its checks kept. "
                f"Most planets of twice Earth's size on orbits under 3 days are found, and nearly all of three times Earth's size on orbits under 10 days. Planets of Earth's size are almost all missed.</p>")
    body.append(Table(grid, [("rp", "Radius", "R⊕", "num", 1)] + [(f"b{b}", l, "", "num", 2) for b, (_, _, l) in enumerate(V2_BANDS)],
                      desc=f"fraction recovered by orbital period; {min(ns)}–{max(ns)} artificial transits per cell; orbits of 20–25 d were searched and not tested",
                      csv=tbl_csv(named, out, "survey_v2_sensitivity.csv")).html())
    body.append(f"<p>On the same artificial transits, version 2.4 recovered {100 * V['inj_prev'].ok.mean():.1f}% and version {V2_NOW} {100 * inj.ok.mean():.1f}%. Neither had been adjusted on these stars.</p>")
    body.append(f"<p>The extension lists have fewer TESS-SPOC sectors per star (median {msec['extension 1']:.0f}, {msec['extension 2']:.0f} and {msec['extension 3']:.0f}, against {msec['main list']:.0f}), so the search finds less there.</p>")
    body.append(h2(f"From {prose_int(n)} stars to {word(k)} signals"))
    vet = vet.copy()
    vet["verdict"] = vet["class"].map(V2_CLASS).fillna(vet["class"])
    counts = vet.verdict.value_counts()
    sent = counts.pop("sent to the held-out test")
    steps = pd.DataFrame([("Stars searched", n), ("Repeating dips with at least 3 transits", len(vet))]
                         + [(f"rejected: {a}", b) for a, b in counts.items()]
                         + [("Tested against older data", sent), ("dip confirmed at the predicted times", k), ("dip not confirmed", nfail), ("no usable older data", nopen)], columns=["step", "count"])
    if sent != len(hold):
        raise SystemExit("vetting and held-out counts disagree")
    body.append(Table(steps, [("step", "Step", "", "text", 0), ("count", "Number", "", "int", 0)], desc="in the order of the search",
                      csv=tbl_csv(steps, out, "survey_v2_verdicts.csv")).html())
    body.append(h2("How often it is fooled"))
    bad = V["null"][V["null"].outcome == "crossing"].tic.nunique()
    lo, hi = binomial_interval(bad, V["n_null"])
    rate = 1000 * bad / V["n_null"]
    body.append(f"<p>Turned upside down, a light curve contains no transits, so every signal found in it is false. In {prose_int(V['n_null'])} upside-down light curves, "
                f"none of them used to choose the settings, {word(bad)} stars gave a signal that passed all checks: {rate:.1f} per 1,000 stars (95% range {1000 * lo:.1f}–{1000 * hi:.1f}). "
                f"At that rate about {rate * n / 1000:.0f} false alarms are expected among {prose_int(n)} stars. The test against older data exists to remove them.</p>")
    body.append(h2("How the search works"))
    body.append("<ul><li>Each star's light curve is folded at hundreds of thousands of trial periods, and the best repeating dip is kept.</li>"
                "<li>Two versions of each light curve are searched: one with starspot modulation removed and one without.</li>"
                "<li>Checks look for a second eclipse, alternating depths, a wave-like shape, official TESS-SPOC detections, and eclipsing binaries among neighbouring stars.</li>"
                "<li>For each survivor the period, timing and depth are recorded before the test against older data. To pass, the dip must beat 30 false periods and keep one timing across both data sets.</li>"
                "<li>Images taken during and outside the dips show which star loses light.</li></ul>"
                '<p>Details are in <a href="methods.html">Methods</a>.</p>')
    body.append(h2("Star lists"))
    body.append(Table(lists, [("sample", "List", "", "text", 0), ("stars", "Stars", "", "int", 0), ("sectors", "Median TESS-SPOC sectors", "", "num", 0)],
                      desc="the main list holds the stars where a small planet is easiest to see; the extensions add stars with weaker or shorter data",
                      csv="survey_v2_stars.csv").html())
    page("survey-v2.html", "Main survey", "".join(body), out)
    S["v2_264"] = V["prev"].loc[264003924].to_dict()
    S["qlp"] = V["qlp"]
    S["v2"] = {"later": n_later, "n": n, "k": k, "ncand": ncand, "fa": rate, "falo": 1000 * lo, "fahi": 1000 * hi, "grid": g2, "version": V2_NOW}


GLOSSARY = [
    ("TESS", "NASA satellite that measures the brightness of stars across the sky."),
    ("Sector", "One TESS observing block of about 27 days on one patch of sky."),
    ("Light curve", "A star's brightness over time."),
    ("Transit", "The dip in brightness when a planet crosses in front of its star."),
    ("Red dwarf, M dwarf", "A small, cool star. Most stars near the Sun are red dwarfs."),
    ("TIC number", "A star's number in the TESS Input Catalog. The suffix .01 marks the first signal on that star."),
    ("Candidate", "A signal that looks like a planet and has not been confirmed."),
    ("Confirmed or validated planet", "Confirmed by other measurements, or shown statistically to be almost certainly a planet."),
    ("TOI, CTOI", "A signal on the official TESS list, and one submitted by the community."),
    ("SPOC, TESS-SPOC", "NASA's processing of TESS data, and its version for the full-frame images."),
    ("TCE", "A signal that the official processing flags automatically."),
    ("FFI, 2-min data", "Full-frame images of the whole field, and faster measurements of selected stars."),
    ("Period (P)", "The time for one orbit, in days (d) or hours (h)."),
    ("Depth, ppm", "How much light is lost, in parts per million. 1,000 ppm is 0.1%."),
    ("R⊕", "Earth's radius."),
    ("T14, BTJD", "The duration of a transit, and the TESS day count used for times (BJD − 2457000)."),
    ("Tmag", "Brightness in the TESS band, in magnitudes. A larger number is a fainter star."),
    ("SNR", "Signal-to-noise ratio: the strength of the dip compared with the noise."),
    ("SDE", "Signal detection efficiency: how far the best period stands out from all other periods tried."),
    ("Eclipsing binary (EB)", "Two stars that eclipse each other. The most common impostor."),
    ("Blend", "A dip that comes from another star in the same pixels."),
    ("Centroid test, offset", "Checks which star the lost light comes from. An offset above 3σ points to another star."),
    ("Spot modulation, rotation", "Brightness changes as a spotted star turns."),
    ("Vetting", "The checks that reject impostors."),
    ("Injection and recovery", "Adding artificial transits to real data to count how many are found."),
    ("Inverted light curve", "Data turned upside down, so that any transit found in it is false."),
    ("Held-out data, blind test", "Data kept out of the search, and a test on data that had not been seen."),
    ("FPP, NFPP", "The calculated chance that a signal is something other than a planet on this star, and that it comes from a known nearby star."),
    ("Ultra-short period (USP)", "An orbit of less than a day."),
    ("Rubin, LSST", "The Rubin Observatory in Chile and its sky survey, which separates stars that TESS sees as one."),
]
COLUMNS = [
    ("tic, source_id", "TESS Input Catalog and Gaia DR3 numbers of the star"),
    ("ra, dec", "position in degrees"), ("tmag, rstar, mstar", "TESS magnitude; radius and mass in solar units"),
    ("n_sectors, n_transits", "sectors searched; transits with data"),
    ("contratio", "light from neighbouring stars divided by the light of the star (TIC)"),
    ("snr15_dil", "expected SNR of a 1.5 R⊕ planet on a 3-day orbit, neighbouring light included"),
    ("joint_P, joint_T0", "period (d) and transit time (BTJD) fitted to the searched and older data together"),
    ("joint_dur_h, joint_depth_ppm", "duration (h) and depth (ppm) of that fit"), ("rp, rp_ref_earth", "planet radius in Earth radii"),
    ("window_snr, control_max", "SNR in the older data at the predicted period, and the best value of 30 false periods"),
    ("blind_first", "true if the older data had not been downloaded when the first prediction was recorded"),
    ("z_target", "distance of the dip from the star, in units of its uncertainty"),
    ("dt_min", "difference from the published transit times, in minutes"),
    ("oe_sigma, sec_sigma", "difference between odd and even transits, and depth of a second eclipse, in σ"),
    ("sample", "star list: main list, extension 1 or extension 2"),
]


def page_new(S, out):
    W = S["src"] / "results" / "followup" / str(NEW)
    E, J = W / "evidence", json.loads((W / "joint12.json").read_text())
    (out / "img").mkdir(exist_ok=True)
    for f in ("fig1_folded", "fig2_three_data_sets", "fig3_depth_by_sector", "fig4_registered_test", "fig6_pixel_test"):
        (out / "img" / f"tic154904433_{f}.png").write_bytes((E / f"{f}.png").read_bytes())
    t3 = json.loads((E / "result_third_test.json").read_text())
    b2 = json.loads((E / "result_blind_test.json").read_text())
    tri = json.loads((E / "triceratops_summary.json").read_text())["summary"]
    px = json.loads((E / "result_pixel_test.json").read_text())
    lt = json.loads((W / "leo" / "result_transit_consistency.json").read_text())
    if min(lt[k]["signal"]["CHI"] for k in lt) < lt["median"]["limit"]:
        raise SystemExit("the test of steady depth disagrees with the text")
    if px["delta_chi2"] < 9:
        raise SystemExit("the pixel test disagrees with the text about the neighbour")
    ps = pd.read_csv(E / "depth_by_sector.csv")
    v = lambda k, d: f"{J[k][1]:.{d}f} ± {max(J[k][2] - J[k][1], J[k][1] - J[k][0]):.{d}f}"  # noqa: E731
    fig = lambda f, alt, w: f'<p style="max-width:none"><img src="img/tic154904433_{f}.png" alt="{esc(alt)}" style="width:100%;max-width:{w}px;height:auto"></p>'  # noqa: E731
    body = ["<h1>TIC 154904433.01: a planet candidate</h1>",
            f"<p>A repeating dip in the light of a red dwarf 294 light-years away fits a planet about {J['rp'][1]:.1f} times the size of Earth that orbits every {J['P'][1] * 24:.1f} hours. "
            "<b>It is a candidate and has not been confirmed.</b></p>",
            f'<p><b>Correction, 22 December 2026:</b> this page first said that no earlier report was found. That was wrong. Eumemic’s automated search had detected the same signal earlier (<a href="{EUM}">public tables</a>, 8 October 2026) and rejected it on one of 17 tests. It is not on Eumemic’s candidate lists. We know of no earlier report that proposes it as a planet candidate.</p>',
            "<p>The dip was found in TESS data from 2022 to 2024. It was then predicted, and found, in two older sets of TESS data that had not been looked at, from 2021–2022 and 2019–2020.</p>",
            fig("fig1_folded", "Brightness of the star against time from mid-transit, all 12 sectors folded, with the fitted planet model", 860),
            f'<p>Full data, light curve, predictions and a script that checks the signal: <a href="{RELEASE}">release v2026.12.22.4</a> on GitHub, archived at Zenodo as <a href="https://doi.org/{DOI}">doi:{DOI}</a>. The first version, <a href="{REPO}/releases/tag/v2026.12.22.1">v2026.12.22.1</a>, was published on 22 December 2026 at 22:00 UTC.</p>',
            h2("The planet, if it is one"),
            kv([("Radius", v("rp", 2) + " R⊕"), ("Period", v("P", 7) + " d"), ("Mid-transit", f"BJD_TDB {J['T0'][1] + 2457000:.4f} ± {J['T0'][2] - J['T0'][1]:.4f}"),
                ("Depth, duration", f"{v('depth_ppm', 0)} ppm; {v('t14_h', 2)} h"), ("Distance from its star", v("a_au", 4) + " AU"),
                ("Temperature", f"{v('teq_K', 0)} K (about {J['teq_K'][1] - 273:.0f} °C) if it reflects no light"),
                ("Star", "Gaia DR3 1728746468608256896; M dwarf, 0.45 R☉, 0.45 M☉, 3375 K; Tmag 13.18; RA 13h 09m 18.7s, Dec +88° 01′ 46″"),
                ("Signal-to-noise ratio", f"{J['delta_chi2'] ** 0.5:.1f} in 12 sectors")]),
            h2("Why it is credible"), fig("fig2_three_data_sets", "The dip in three separate data sets: 2022 to 2024, 2021 to 2022, and 2019 to 2020", 1150),
            kv([("Found", "SNR 7.33 in sectors 59, 73, 74, 79 and 86; the search threshold is 7.3"),
                ("Blind test, 2021–2022", f"SNR {b2['window_snr']:.1f} at the predicted period; best of 30 false periods {b2['control_max']:.1f}. One timing fits both data sets"),
                ("Registered test, 2019–2020", f"SNR {t3['snr']:.2f} at the predicted times; none of 2,000 random timings reaches it (highest 3.52). Period, timing, statistic and pass mark were recorded before the download"),
                ("Every sector", f"the dip is present in all {len(ps)} sectors at a consistent depth; odd and even transits agree; there is no second eclipse"),
                ("Shape", "the length and depth of the dip fit a planet crossing this star"),
                ("Steady depth", f"passes the test that it failed in Eumemic’s search: {lt['biweight']['signal']['CHI']:.1f} and {lt['median']['signal']['CHI']:.1f} with two ways of preparing the data, pass mark {lt['median']['limit']}"),
                ("Right star", f"the light is lost where this star is, not at the faint star 17.5″ away: χ² difference {px['delta_chi2']:.0f}, with a pass mark of 9 recorded before the measurement. A later measurement with more cautious errors (checked-signals page) cannot exclude that star"),
                ("Impostors", f"calculated chance that something else causes the dip: {100 * tri['FPP'][0]:.1f}% (TRICERATOPS)")]),
            h2("Why it is not certain"),
            f"<ul><li>The dip is measured {(px['free_east'] ** 2 + px['free_north'] ** 2) ** 0.5:.1f}″ from the star, a quarter of a TESS pixel. 8% of artificial dips placed on the star land at least as far away, and 3% fit the images as poorly. A faint star too close to separate could cause this.</li>"
            "<li>There is no imaging or spectroscopy. A close companion star would make the planet larger than stated.</li>"
            f"<li>The signal was just above the threshold when it was found, and it is one of 18 that were tested. The registered test was made for this star alone.</li>"
            f"<li>An earlier automated search rejected it. That test says little about dips this faint: {100 * lt['biweight']['artificial_fail_share']:.0f}% and {100 * lt['median']['artificial_fail_share']:.0f}% of artificial planets with a constant depth also fail it.</li>"
            '<li>Another earlier report may exist. The full list of 525 signals of the <a href="https://arxiv.org/abs/2611.21758">NEMESIS</a> survey, which covers stars like this one, was not public on 22 December 2026.</li></ul>',
            fig("fig6_pixel_test", "Map of where the light is lost, with the target star and its neighbours", 560),
            h2("What would settle it"),
            "<ul><li>Sharp images of the star, to find or exclude a close companion.</li>"
            "<li>A transit seen from the ground: 0.09% deep, one hour long. The star is 2° from the north celestial pole and can be observed all year from the northern hemisphere.</li></ul>",
            f'<p><a href="{RELEASE}/evidence/transits_predicted_2027.csv">Predicted transits for 2027</a>, with a timing uncertainty of 5 to 6 minutes. '
            f'The <a href="{RELEASE}/runs/tic154904433-candidate-r3/novelty.csv">list of sources</a> searched for earlier reports.</p>']
    page("tic-154904433.html", "TIC 154904433.01", "".join(body), out)


def page_glossary(S, out):
    body = ["<h1>Glossary</h1>", kv([(a, esc(b)) for a, b in GLOSSARY], tid="glossary"), h2("Columns in the data files"),
            kv([(a, esc(b)) for a, b in COLUMNS], tid="columns")]
    page("glossary.html", "Glossary", "".join(body), out)


FILE_GROUPS = [("Main survey", "survey_v2_"), ("25 signals checked", "checked_"), ("TIC 264003924", "tic264003924_"), ("Earlier: M dwarfs", "mdwarf_"), ("Earlier: short orbits", "usp_pilot_"),
               ("Earlier: Sector 61", "sector61_"), ("Rubin and TESS", "rubin_"), ("Methods", "methods_"), ("Methods", "site_")]
FILES_FIRST = ["survey_v2_stars.csv", "survey_v2_recovered.csv", "checked_signals.csv", "survey_v2_sensitivity.csv", "mdwarf_detections_vetted.csv", "sector61_detections.csv"]


def release_rows(text):
    """TIC -> cells of the status tables in the release text."""
    head, out = None, {}
    for line in text.splitlines():
        c = [x.strip() for x in line.strip().strip("|").split("|")] if line.startswith("|") else None
        if c is None:
            head = None
        elif c[0] == "TIC":
            head = c
        elif head and head[-1].startswith("Earlier reports") and c[0].isdigit():
            out[int(c[0])] = dict(zip(head, c))
    return out


def page_checked(S, out):
    """Statuses of the 25 recovered signals, from the files of the release."""
    d = S["src"] / "releases" / CHECKED
    pk = next((d / "runs").iterdir())
    sig, loc = pd.read_csv(pk / "signals.csv"), pd.read_csv(pk / "localization.csv").set_index("signal_id")
    odds = pd.read_csv(d / "evidence" / "false_positive_odds.csv").set_index("tic")
    text = release_rows((d / "README.md").read_text(encoding="utf-8"))
    first = re.compile(r"^(.*?) \((\d{4}-\d{2}-\d{2})(, [^)]*)?\)(?:;|$)")
    rows = []
    for r in sig.itertuples():
        status = next((x for x in ("Likely planet", "Open", "Off target") if r.reason.startswith(x)), None)
        rad = re.search(r"Radius ([0-9.]+) Earth radii", r.reason)
        rep = re.search(r"Earlier reports: (.*)", r.reason)
        rep = text[r.tic]["Earlier reports, first one first"] if r.tic in text else rep.group(1) if rep else ""
        m = first.match(rep)
        if status is None or not (m or rep == "none found"):
            raise SystemExit(f"TIC {r.tic}: status or first report not readable")
        o = odds.loc[r.tic] if r.tic in odds.index else {}
        rows.append({"status": status, "tic": r.tic, "period_d": r.period_d, "radius_earth": float(rad.group(1)) if rad else np.nan, "depth_ppm": r.depth_ppm,
                     "offset_sigma": loc.offset_sigma[r.signal_id], "fpp": o.get("fpp", np.nan), "nfpp": o.get("nfpp", np.nan),
                     "nfpp_with_4_percent_position_failure": o.get("nfpp_with_4_percent_position_failure", np.nan),
                     "first_report": f"{m.group(1)}, {m.group(2)}{m.group(3) or ''}" if m else "none found"})
    t = pd.DataFrame(rows)
    t = t.iloc[np.argsort(t.status.map({"Likely planet": 0, "Open": 1, "Off target": 2}), kind="stable")]
    n = t.status.value_counts().to_dict()
    S["checked"] = {**n, "none": int((t.first_report == "none found").sum())}
    if len(t) != 25 or S["checked"]["none"] != 2:
        raise SystemExit("the text about the 25 signals disagrees with the release")
    rel = f"{REPO}/tree/{CHECKED}/releases/{CHECKED}"
    small = lambda x: ("—" if isnan(x) else "&lt;0.0001" if x < 1e-4 else f"{x:.4f}", x)  # noqa: E731
    shown = t.assign(n1=t.nfpp.map(small), n2=t.nfpp_with_4_percent_position_failure.map(small))
    body = ["<h1>25 signals checked</h1>",
            f"<p>25 signals passed at least one test in TESS data that had not been used to find them. <b>{word(n['Likely planet']).capitalize()} are likely planets, {word(n['Open'])} are open, and {word(n['Off target'])} come from a neighbouring star. None is confirmed.</b> "
            f"Other people reported {word(25 - S['checked']['none'])} of them first.</p>",
            "<p>TESS pixels are 21″ wide, so a dip can come from a fainter star nearby. The position of each dip was measured on the pixels, and the same measurement was checked on 60 confirmed planets. "
            "An open signal needs a telescope that separates the star from its neighbours.</p>",
            f'<p>Transit times and the neighbours to check are in the <a href="{rel.replace("/tree/", "/blob/")}/evidence/follow_up_targets.csv">table for observers</a>. '
            f'Methods, all earlier reports and all tests are in <a href="{rel}">release {CHECKED}</a>.</p>',
            h2("The signals"),
            Table(shown, [("status", "Status", "", "text", 0), ("tic", "TIC", "", "int", 0), ("period_d", "Period", "d", "num", 5), ("radius_earth", "Radius", "R⊕", "num", 1), ("depth_ppm", "Depth", "ppm", "num", 0),
                      ("offset_sigma", "Offset", "σ", "num", 1), ("fpp", "FPP", "", "num", 3), ("n1", "NFPP", "", "pair", 0),
                      ("n2", "NFPP, 4% allowance", "", "pair", 0), ("first_report", "First report found", "", "text", 0)],
                  desc="FPP: probability that the dip is not a planet of this star; NFPP: that it comes from a nearby star; 4% allowance: the measured position is useless in 4% of cases; "
                       "likely planet: FPP below 0.5, both NFPP below 0.001, detection χ² in the pixels of at least 40 and no undecided test; radius if the dip is a planet crossing this star", csv="checked_signals.csv", wrap={"first_report"}).html()]
    write_csv(t, out, "checked_signals.csv")
    page("checked-signals.html", "25 signals checked", "".join(body), out)


def page_index(S, out):
    v, cand = S["v2"], S["cand"]
    g = v["grid"]
    vc = cand.sort_values("snr", ascending=False).drop_duplicates("tic")["class"].map(VERDICT).value_counts()
    nweak = int(cand.drop_duplicates("tic")["class"].map(VERDICT).eq("candidate (weak)").sum())
    nstar = cand.tic.nunique()
    two = 10 * (g.b0[2.0] * g.n0[2.0] + g.b1[2.0] * g.n1[2.0]) / (g.n0[2.0] + g.n1[2.0])
    kinds = S["rubin_cands"].cand.str.split("-").str[0].value_counts()
    neb = int(kinds.get("EB", 0))
    rows = pd.DataFrame([
        {"work": ("TIC 154904433", "tic-154904433.html"), "what": "One star in detail",
         "result": "A new candidate: a possible planet 1.5 times the size of Earth on a 21.7-hour orbit; unconfirmed"},
        {"work": ("Main survey", "survey-v2.html"), "what": f"{prose_int(v['n'])} red dwarfs, orbits of 6 hours to 25 days",
         "result": f"Version 2.4: one new candidate, TIC 154904433.01. Version {v['version']}: {word(v['k'])} signals recovered in older data, all reported earlier by others"},
        {"work": ("25 signals checked", "checked-signals.html"), "what": "Every signal that passed a test in other data",
         "result": f"{S['checked']['Likely planet']} likely planets, {S['checked']['Open']} open, {S['checked']['Off target']} from a neighbouring star; none confirmed, {word(25 - S['checked']['none'])} reported first by others"},
        {"work": ("TIC 264003924", "tic-264003924.html"), "what": "One star in detail",
         "result": "A possible planet slightly larger than Earth on an 8-hour orbit, first reported by others; unconfirmed"},
        {"work": ("Rubin and TESS", "rubin.html"), "what": f"{prose_int(len(S['rubin_cands']))} TESS signals ({prose_int(len(S['rubin_cands']) - neb)} on planet-candidate lists, {prose_int(neb)} eclipsing binaries); {S['rubin_tests'].cand.nunique()} testable",
         "result": "Too little Rubin data so far to say which star causes a dip"},
        {"work": ("Earlier: M dwarfs", "m-dwarf-search.html"), "what": f"{prose_int(len(S['sel']))} red dwarfs, all included in the main survey",
         "result": f"{nstar} stars showed a signal: TIC 264003924, {nweak} weak signals, and {nstar - nweak - 1} rejected or already known"},
        {"work": ("Earlier: short orbits", "usp-pilot.html"), "what": f"{len(S['nov'])} red dwarfs, all included in the main survey", "result": "No new candidate"},
        {"work": ("Earlier: Sector 61", "sector-61.html"), "what": "10,042 stars of all types, one 27-day block",
         "result": f"{prose_int(len(S['s61_det']))} detections sorted, {len(S['s61_cand'])} checked in detail"},
    ])
    body = ["<h1>Searching for planets around nearby red dwarfs</h1>",
            "<p>NASA's TESS satellite records the brightness of stars. When a planet crosses in front of its star, the star dims slightly, and the dip repeats on every orbit. "
            f"I searched the TESS data of {prose_int(v['n'])} red dwarfs within 326 light-years (100 parsecs) for such dips, on a home PC.</p>",
            f'<p><b>One planet candidate was found that, as far as we know, nobody had proposed before: <a href="tic-154904433.html">TIC 154904433.01</a></b>, about 1.5 times the size of Earth, on a 21.7-hour orbit around a star 294 light-years away. '
            "It looks like a planet, and nobody has confirmed it. Eumemic’s automated search had detected the same signal in October 2026 and rejected it.</p>",
            f'<p>{word(v["ncand"] + 1).capitalize()} more candidates were found that other people had already reported. They are credited in the <a href="survey-v2.html">main survey</a> and on the page of <a href="tic-264003924.html">TIC 264003924</a>.</p>',
            f"<p>In tests with artificial signals, the search found about {round(two)} in 10 planets of twice Earth's size on orbits shorter than 3 days. It missed most planets of Earth's size.</p>",
            f'<p>Later searches on 23 December 2026 added {prose_int(v["later"])} stars and recovered one more possible planet, <a href="survey-v2.html">TIC {LEAD}</a>, which others had already proposed as a candidate.</p>',
            h2("Results"),
            Table(rows, [("work", "Search", "", "link", 0), ("what", "What was searched", "", "text", 0), ("result", "What came out", "", "text", 0)],
                  wrap={"what", "result"}).html(),
            h2("Why red dwarfs, and why search again"),
            "<p>Red dwarfs are small, so a small planet blocks a larger share of their light. NASA's automatic search of the full-frame images looks only for dips of 2 hours or longer, "
            "and planets close to red dwarfs often cross faster. Finding a signal a second time, with separate software, makes a real one more credible. "
            "The star lists, sensitivity and error rates let others see what has been covered.</p>",
            h2("For exoplanet searchers"),
            kv([("Data", f"TESS-SPOC full-frame light curves, 200 s, sectors 56–86, and QLP light curves of sectors 87–98 for {prose_int(S['qlp'])} stars; held-out test in sectors 27–55"),
                ("Stars", f'{prose_int(v["n"])} M dwarfs within 100 pc without 2-min data, TOI or CTOI (<a href="data/survey_v2_stars.csv">list</a>)'),
                ("Periods", "0.25–25 d, at least 3 transits, trial durations scaled to the star, 20 min minimum"),
                ("Recovery", f"2 R⊕: {g.b0[2.0]:.2f} below 1 d, {g.b1[2.0]:.2f} at 1–3 d; 1.4 R⊕: {g.b0[1.4]:.2f} below 1 d; 1 R⊕: {g.b0[1.0]:.2f} below 1 d"),
                ("False alarms", f"{v['fa']:.1f} per 1,000 stars before the held-out test (95% {v['falo']:.1f}–{v['fahi']:.1f})"),
                ("Reuse", f'tables CC BY 4.0; <a href="{REPO}/blob/main/CITATION.cff">citation</a>, <a href="https://doi.org/{DOI}">doi:{DOI}</a>; the search code is not public')]),
            '<p>Terms and column names are defined in the <a href="glossary.html">glossary</a>. Errors found and fixed are listed in <a href="methods.html">Methods</a>.</p>',
            h2("Data files")]
    files = sorted((out / "data").glob("*.csv"), key=lambda f: (FILES_FIRST.index(f.name) if f.name in FILES_FIRST else 99, f.name))
    order = {a: i for i, (a, _) in enumerate(FILE_GROUPS)}
    meta = []
    for f in files:
        grp = next((a for a, pre in FILE_GROUPS if f.name.startswith(pre)), None)
        if grp is None or f.name not in DATA_DESC:
            raise SystemExit(f"{f.name}: no group or description")
        meta.append({"group": grp, "file": (f.name, f"data/{f.name}"), "contents": DATA_DESC[f.name],
                     "rows": sum(1 for _ in open(f, encoding="utf-8")) - 1, "kb": f.stat().st_size / 1024})
    meta = pd.DataFrame(sorted(meta, key=lambda m: order[m["group"]]))
    body.append(Table(meta, [("group", "Search", "", "text", 0), ("file", "File", "", "link", 0), ("contents", "Contents", "", "text", 0), ("rows", "Rows", "", "int", 0), ("kb", "Size", "kB", "num", 1)],
                      desc="CSV, UTF-8").html())
    body.append("<p class='dim'>Periods in days unless the header unit is h; times in BTJD = BJD_TDB − 2457000; depths in ppm; planet radii in Earth radii, stellar radii in solar radii.</p>")
    page("index.html", "Overview", "".join(body), out)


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
    page_v2(S, out)
    page_tic(S, out)
    page_mdwarf(S, out)
    page_pilot(S, out)
    page_rubin(S, out)
    page_s61(S, out)
    page_methods(S, out)
    page_new(S, out)
    page_checked(S, out)
    page_glossary(S, out)
    page_index(S, out)          # last: lists the data files
    privacy_check(out)
    print("built:", sorted(p.name for p in out.glob("*.html")), len(list((out / "data").glob("*.csv"))), "csv")


if __name__ == "__main__":
    main()
