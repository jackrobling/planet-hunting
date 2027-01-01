"""Build the public TIC index after build.py and attach_release.py.

Run python src/build_tic_index.py [--readme PATH/TO/main/README.md].
Only the two published catalogues feed the table. Refuse silent roster changes.
"""
import argparse
from collections import Counter
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://jackrobling.github.io/planet-hunting/"
LABELS = {
    "Repeated": "repeat", "Source unclear": "unclear", "Likely planet": "likely",
    "Open": "open", "Off target": "off",
}
NEW = {
    "435924571": ("Repeated", "repeat1", "All four predicted dips appeared. Eumemic and Claybrook reported it earlier."),
    "278410520": ("Repeated", "repeat2", "The dip repeated, but its depth varied. Eumemic flagged it earlier."),
    "73349772": ("Source unclear", "west", "Two stars just 3.57″ apart could produce the dip."),
    "418961506": ("Source unclear", "south", "The apparent shift toward a neighbour depends on one sector."),
}
NOTES = {
    "154904433": "A 21.7-hour candidate. The dip also appeared in two older data sets.",
    "32032816": "The dip fits a planet about 1.4 times Earth’s radius.",
    "264003924": "An 8-hour candidate. Its classification depends on the dip location.",
    "154809195": "Montalto’s DIAmante survey reported this signal in 2022.",
    "9066956": "Survey 4.1 recovered the signal reported by Edwards.",
    "167088080": "The dip fits an Earth-sized planet orbiting in 23.5 hours.",
    "286763141": "TOI-6284.02 has the shallowest dip in the 25 checked signals.",
    "372784556": "Survey 4.1 also found this 12-hour signal.",
    "289623211": "The dip fits a planet about 0.8 times Earth’s radius.",
    "416713645": "Lafarga and colleagues reported this signal in the RAVEN survey.",
    "31703582": "Survey 4.1 recovered the signal reported by Goyal.",
    "198079261": "The dip removes about 0.69% of the measured light.",
    "356199013": "The deepest of the 25 checked dips. A nearby source remains possible.",
    "118244692": "A dip every 10.2 hours. The source still needs checking.",
    "399726097": "The measured dip lies about two standard deviations from the target.",
    "456905345": "Survey 4.1 recovered the dip. A nearby source remains possible.",
    "186700494": "The source remains uncertain. The search found no earlier report.",
    "232623462": "Transit Trials recorded an earlier peak at this period.",
    "79490453": "The longest period among the 25 checked signals.",
    "142615362": "Transit Trials recorded an earlier peak at this period.",
    "306635997": "An earlier report lists this signal as HERESY Lab case H-004.",
    "346444896": "A dip every 6.5 hours. The search found no earlier report.",
    "101653309": "A dip every 16.9 hours. A nearby source remains possible.",
    "167723381": "The dip is centred on a neighbouring star.",
    "229479346": "The dip is centred on a neighbouring star.",
}


def read_csv(name):
    with (ROOT / "data" / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


def catalogue():
    checked = read_csv("checked_signals.csv")
    newer = read_csv("v41/screened.csv")
    imaged = {r["tic"] for r in read_csv("v41/hosts.csv")}
    selected = [r for r in newer if r["result"] == "Repeat" or r["tic"] in imaged]
    by_tic = {r["tic"]: r for r in selected}
    if len(selected) != len(NEW) or by_tic.keys() != NEW.keys():
        raise ValueError("Review the Survey 4.1 roster")
    if len(checked) != len(NOTES) or {r["tic"] for r in checked} != NOTES.keys() or NOTES.keys() & NEW.keys():
        raise ValueError("Review the checked roster")
    rows = []
    for tic, (status, anchor, note) in NEW.items():
        r = by_tic[tic]
        if (status == "Repeated") != (r["result"] == "Repeat"):
            raise ValueError(tic)
        rows.append((tic, r["period_d"], status, note, "survey-v41.html#" + anchor))
    for r in checked:
        tic = r["tic"]
        link = ("tic-" + tic + ".html" if tic in ("154904433", "264003924")
                else "checked-signals.html#tic-" + tic)
        rows.append((tic, r["period_d"], r["status"], NOTES[tic], link))
    return rows


def link_rows():
    path = ROOT / "checked-signals.html"
    text = path.read_text(encoding="utf-8")
    mark = ('<style id="tic-highlight">tbody tr:target{scroll-margin-top:4rem;'
            'background:#394f60;color:#fff;box-shadow:inset 3px 0 #88c0d0}</style>')
    if mark not in text:
        text = text.replace("</head>", mark + "</head>")
    for row in read_csv("checked_signals.csv"):
        tic = row["tic"]
        key = '<td>' + row["status"] + '</td><td class="r" data-v="' + tic + '">'
        anchor = '<tr id="tic-' + tic + '">' + key
        text = text.replace("<tr>" + key, anchor)
        if text.count(anchor) != 1:
            raise ValueError("Missing row for " + tic)
    write(path, text)


def make_page(rows):
    home, overview = ROOT / "index.html", ROOT / "overview.html"
    old = home.read_text(encoding="utf-8")
    if 'id="tic-list"' not in old:
        if 'id="overview-v41"' not in old:
            raise ValueError("Run attach_release.py first")
        write(overview, old.replace('href="index.html" class=cur', 'href="overview.html" class=cur'))
    if not overview.is_file():
        raise ValueError("Missing survey overview")
    link_rows()
    counts = Counter(row[2] for row in rows)
    opts = [f'<option value="{key}">{status} ({counts[status]})</option>' for status, key in LABELS.items()]
    lines = []
    for tic, period, status, note, href in rows:
        lines.append(f'<tr id="tic-{tic}" data-group="{LABELS[status]}">'
                     f'<td data-v="{tic}"><a href="{href}">{tic}</a></td>'
                     f'<td class="period" data-v="{period}">{float(period):.5f}</td>'
                     f'<td><span class="status">{status}</span></td><td>{escape(note)}</td></tr>')
    template = (ROOT / "src" / "tic-index.html").read_text(encoding="utf-8")
    write(home, template.replace("@OPTIONS@", "\n".join(opts)).replace("@ROWS@", "\n".join(lines))
          .replace("@COUNT@", str(len(rows))))
    with (ROOT / "data/tic-index.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["tic", "period_d", "finding", "note", "evidence"])
        w.writerows([*row[:-1], BASE + row[-1]] for row in rows)


def make_readme(rows, path):
    old = path.read_text(encoding="utf-8")
    start, end = "<!-- tic-index -->", "<!-- end tic-index -->"
    if start in old:
        old = old.split(start)[0] + old.split(end + "\n\n", 1)[1]
    split = old.index("**Results:")
    lines = [start, "## TESS signals of interest", "",
             f"[Search {len(rows)} stars]({BASE}) · [Download CSV]({BASE}data/tic-index.csv) · "
             f"[All 90 Survey 4.1 signals]({BASE}survey-v41.html#catalogue)", "",
             "Select a TIC number for the evidence. None of these signals is confirmed as a planet.", "",
             "| TIC | Period (days) | Finding | What we saw |", "|---|---:|---|---|"]
    for tic, period, status, note, href in rows:
        lines.append(f"| [{tic}]({BASE}{href}) | {float(period):.5f} | {status} | {note} |")
    lines.extend(["", end, "", ""])
    write(path, old[:split] + "\n".join(lines) + old[split:])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readme", type=Path)
    args = parser.parse_args()
    data = catalogue()
    make_page(data)
    if args.readme:
        make_readme(data, args.readme)
