#!/usr/bin/env python3
"""Pre-publish check. Run before EVERY push:

    python tools/check_site.py           # data, pages, generators, search
    python tools/check_site.py --sync    # + is this folder identical to GitHub main?

Changes nothing. Exit code 0 = OK to publish, 1 = something is wrong (listed as FAIL).
Standard library only; the search cases also need node (reported as a WARN if it is missing).
"""
import csv, hashlib, io, json, pathlib, re, shutil, subprocess, sys, tempfile, urllib.request
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = 'Regular-2000/laptop-specs'
CORE = ('brand series model year col size cpu gen ram slots max sold w11 tag').split()
EXTRA = set('gpu gpu_note gpu_mxm gpu_mxm_note scr scr_note gpu_typ gpu_typ_note'.split())
SERIES = {'dell': {''}, 'thinkpad': set('T X X1 L E P Z'.split()), 'hp': set('PB E7 E8 U Z'.split()),
          'getac': set('FSVT'), 'panasonic': set('FCST'), 'precision': set('ESWX'), 'inspiron': set('BMPCVD'),
          'ideapad': set('IFYGTV')}
GEN = {'sdr', 'ddr1', 'ddr2', 'ddr3', 'ddr4', 'ddr5', 'unk'}
ALLOWED = {'sold': '01', 'w11': '01', 'rs232': '012', 'repaste': '1234', 'gpu_mxm': '012',
           **{k: '012' for k in ('st_25sata', 'st_msata', 'st_m2sata', 'st_m2nvme', 'st_ide', 'st_emmc')}}
fails, warns = [], []
fail, warn = fails.append, warns.append


def text(name):
    return (ROOT / name).read_bytes().decode('utf-8-sig')


def check_csvs():
    base, total = None, 0
    for b in SERIES:
        rows = list(csv.reader(io.StringIO(text(b + '.csv'), newline='')))
        head, body = rows[0], [r for r in rows[1:] if r]
        base = base or head                       # dell.csv = the reference column order
        if head[:len(CORE)] != CORE or head[:len(base)] != base or set(head[len(base):]) - EXTRA:
            fail(f'{b}.csv: header differs from the shared schema')
        seen = Counter()
        for n, r in enumerate(body, 2):
            if len(r) != len(head):
                fail(f'{b}.csv row {n}: {len(r)} cells, header has {len(head)}'); continue
            d = {k: v.strip() for k, v in zip(head, r)}
            at = f"{b}.csv row {n} ({d['model']})"
            seen[(d['series'], d['model'].lower(), d['year'])] += 1
            if d['brand'] != b: fail(f"{at}: brand is '{d['brand']}'")
            if not d['model']: fail(f'{at}: empty model')
            if d['series'] not in SERIES[b]: fail(f"{at}: unknown series '{d['series']}' — no tab would show it")
            if not re.fullmatch(r'(19|20)\d\d', d['year']): fail(f"{at}: year '{d['year']}'"); continue
            if not d['gen'] or set(d['gen'].split('/')) - GEN: fail(f"{at}: gen '{d['gen']}'")
            for k, ok in ALLOWED.items():
                if d.get(k) and (len(d[k]) != 1 or d[k] not in ok): fail(f"{at}: {k} = '{d[k]}' (allowed: {ok} or blank)")
            if d['w11'] == '1' and int(d['year']) <= 2016: fail(f'{at}: marked Windows 11 eligible but is from {d["year"]}')
            if d.get('typ') and not d.get('typ_note'): fail(f'{at}: likely config without its evidence (typ_note)')
            if d.get('price') and not d.get('price_note'): fail(f'{at}: price without price_note')
        for k, c in seen.items():
            if c > 1: fail(f'{b}.csv: {c} identical rows for {k}')
        total += len(body)
    return f'{total} rows in {len(SERIES)} CSVs'


def check_bench():
    """owner_bench.csv: every test must point at exactly one existing row (or at none: both cells blank)."""
    rows = list(csv.DictReader(io.StringIO(text('owner_bench.csv'), newline='')))
    names = {b: Counter(r['model'].strip() for r in csv.DictReader(io.StringIO(text(b + '.csv'), newline=''))) for b in SERIES}
    hit = set()
    for n, r in enumerate(rows, 2):
        pg, m, at = r['site_page'], r['site_model'], f"owner_bench.csv row {n} ({r['model']})"
        for k in ('speedometer31', 'webxprt5', 'passmark'):
            if r[k] and not re.fullmatch(r'\d+(\.\d+)?', r[k]): fail(f"{at}: {k} = '{r[k]}' is not a number")
        if not pg and not m: continue
        c = names.get(pg, {}).get(m, 0)
        if c != 1: fail(f"{at}: site_page/site_model '{pg}' / '{m}' matches {c} rows, must be exactly 1")
        hit.add((pg, m))
    return f'{len(rows)} tests on {len(hit)} site rows'


def check_pages():
    stamps = {}
    for p in sorted(ROOT.glob('*.html')):
        for s in re.findall(r"specdata\.js\?b=([^'\"]+)", p.read_text(encoding='utf-8')): stamps[p.name] = s
    if len(set(stamps.values())) != 1: fail(f'specdata.js cache stamps differ between pages: {stamps}')
    m = re.search(r'id="ver" data-v="([\d.]+)".*?Version <b>([\d.]+)</b>', text('index.html'), re.S)
    if not m or m[1] != m[2]: fail('index.html: version line missing, or data-v differs from the visible version')
    return f'version {m and m[1]}, stamp {next(iter(stamps.values()), "?")}'


def check_generators():
    """precision.html, inspiron.html and ideapad.html must be exactly what their generators produce."""
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t); (t / 'tools').mkdir()
        shutil.copy(ROOT / 'getac.html', t)
        for page in ('precision', 'inspiron', 'ideapad'):
            script = shutil.copy(ROOT / 'tools' / f'make_{page}_html.py', t / 'tools')
            r = subprocess.run([sys.executable, '-X', 'utf8', str(script)], capture_output=True, text=True, encoding='utf-8')
            if r.returncode: fail(f'make_{page}_html.py stopped: {(r.stderr or r.stdout).strip()[-200:]}'); return 'broken'
            if (t / f'{page}.html').read_text(encoding='utf-8') != (ROOT / f'{page}.html').read_text(encoding='utf-8'):
                fail(f'{page}.html was edited by hand or is out of date — put the change in tools/make_{page}_html.py '
                     f'(or getac.html) and re-run it, otherwise the next run wipes it')
    return 'precision + inspiron + ideapad pages match their generators'


def check_search():
    node = shutil.which('node')
    if not node: warn('node not installed here — search cases skipped'); return 'skipped'
    r = subprocess.run([node, str(ROOT / 'tools' / 'check_search.mjs'), str(ROOT)], capture_output=True, text=True, encoding='utf-8')
    if r.returncode: fail('search check crashed: ' + r.stderr.strip()[-400:]); return 'crashed'
    o = json.loads(r.stdout.strip().splitlines()[-1])
    for b in o['bad']: fail(b)
    return f"{o['cases']} searches over {o['rows']} rows; {len(o['unknown'])} rows honestly show Windows 11 as unverified"


def check_sync():
    """Compare this folder with GitHub main, file by file (git's own fingerprints; nothing is downloaded or changed)."""
    url = f'https://api.github.com/repos/{REPO}/git/trees/main?recursive=1'
    req = urllib.request.Request(url, headers={'User-Agent': 'check_site', 'Accept': 'application/vnd.github+json'})
    tree = {x['path']: x['sha'] for x in json.load(urllib.request.urlopen(req, timeout=30))['tree'] if x['type'] == 'blob'}
    sha = lambda b: hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest()
    for p, want in sorted(tree.items()):
        f = ROOT / p
        if not f.exists(): fail(f'sync: {p} is on GitHub but not in this folder'); continue
        raw = f.read_bytes()
        if sha(raw) == want: continue
        if sha(raw.replace(b'\r\n', b'\n')) == want: warn(f'sync: {p} differs only in line endings')
        else: fail(f'sync: {p} differs from GitHub')
    return f'{len(tree)} GitHub files compared'


if __name__ == '__main__':
    try: sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError: pass
    steps = [('Data', check_csvs), ('Speed tests', check_bench), ('Pages', check_pages), ('Generators', check_generators), ('Search', check_search)]
    if '--sync' in sys.argv: steps.append(('Sync', check_sync))
    for name, fn in steps:
        n = len(fails)
        try: info = fn()
        except Exception as e: fail(f'{name}: {type(e).__name__}: {e}'); info = ''
        print(f"{'ok  ' if len(fails) == n else 'FAIL'} {name}: {info}")
    for w in warns: print('WARN', w)
    for f in fails: print('FAIL', f)
    print('\nOK to publish.' if not fails else f'\nDo NOT publish: {len(fails)} problem(s).')
    sys.exit(bool(fails))
