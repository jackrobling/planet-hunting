"""Apply the 31 December tables, article and navigation after the existing site build.
Run python src/attach_release.py --release PATH/TO/v2026.12.31.1 --out PATH/TO/SITE
on a clean copy of the site after verifying the release with verify_release.py.
Only the article, navigation, overview note and data/v41 subdirectory are added.
"""
import argparse
from pathlib import Path
import shutil
import zipfile

VER = 'v2026.12.31.1'
ARTICLE = 'survey-v41.html'
LINK = ' · <a href="survey-v41.html">Survey 4.1</a>'


def write(path, text):
    path.write_text(text, encoding='utf-8', newline='\n')


def archive(root, target):
    with zipfile.ZipFile(target, 'w') as z:
        for f in sorted(root.rglob('*')):
            if f.is_file():
                name = VER + '/' + f.relative_to(root).as_posix()
                info = zipfile.ZipInfo(name, (2026, 12, 31, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                z.writestr(info, f.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def attach(release, out):
    if release.name != VER or not (out/'index.html').is_file():
        raise ValueError('Expected the specified release and a built site')
    assets = release/'site'
    teaser = (assets/'overview.html').read_text(encoding='utf-8').strip()
    for p in sorted(out.glob('*.html')):
        if p.name == ARTICLE:
            continue
        old = p.read_bytes().decode('utf-8')
        top, end, body = old.partition('</header>')
        if not end or top.count('>Overview</a>') != 1:
            raise ValueError('Check navigation on ' + p.name)
        if LINK not in top:
            top = top.replace('>Overview</a>', '>Overview</a>' + LINK)
        if p.name in ('survey-v2.html', 'tic-264003924.html') and 'id="citation-update-20261231"' not in body:
            if '24848635' not in body or body.count('</h1>') != 1:
                raise ValueError('Check the historical citation on ' + p.name)
            note = ('<aside id="citation-update-20261231" style="border-left:3px solid var(--yel);padding:0 1em;margin:1em 0">'
                    '<strong>Source update · 31 December 2026.</strong> The owner withdrew '
                    '<a href="https://zenodo.org/records/24848635">Zenodo record 24848635</a> on 30 December. '
                    'The original reference below is retained for attribution only. '
                    '<a href="survey-v41.html#source-update">See the citation notes.</a></aside>')
            body = body.replace('</h1>', '</h1>' + note)
        if p.name == 'index.html' and teaser not in body:
            if 'id="overview-v41"' in body or body.count('</h1>') != 1:
                raise ValueError('Review overview markup before applying this update')
            body = body.replace('</h1>', '</h1>\n' + teaser + '\n')
            results = '<h2 id="results">Results</h2>'
            downloads = '<h2 id="data-files">Data files</h2>'
            before, anchor, rest = body.partition(results)
            table, files, tail = rest.partition(downloads)
            if not anchor or not files or '<caption>8 rows</caption>' not in table or '<tbody>' not in table:
                raise ValueError('Reconcile the results index before adding this release')
            row = ('<tr><td><a href="survey-v41.html">Survey 4.1</a></td>'
                   '<td class="w">12,682 stars in two batches</td>'
                   '<td class="w">90 signals passed screening. Two of 81 follow-ups repeated, both reported previously.</td></tr>')
            table = table.replace('<caption>8 rows</caption>', '<caption>9 rows</caption>', 1)
            table = table.replace('<tbody>', '<tbody>' + row, 1)
            note = ('<p><a href="survey-v41.html#files">Survey 4.1 downloads</a> · 24 tables, methods and full release. '
                    'The table below covers earlier searches.</p>')
            body = before + anchor + table + files + note + tail
        p.write_bytes((top + end + body).encode('utf-8'))
    for f in (ARTICLE, 'survey-v41.js', 'survey-v41.css'):
        shutil.copyfile(assets/f, out/f)
    dst = out/'data'/'v41'
    dst.mkdir(parents=True, exist_ok=True)
    for f in (release/'evidence').iterdir():
        if f.suffix in ('.csv', '.md'):
            shutil.copyfile(f, dst/f.name)
    shutil.copyfile(release/'release.json', dst/'release.json')
    info = (release/'README.md').read_text(encoding='utf-8').replace('](evidence/', '](')
    write(dst/'README.md', info)
    archive(release, dst/(VER + '.zip'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    attach(args.release.resolve(), args.out.resolve())
