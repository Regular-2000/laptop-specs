#!/usr/bin/env python3
"""lenovo_raw/2026-12-25_psref.json.gz -> ideapad.csv (see README.md here)."""
import csv, gzip, json, os, pathlib, subprocess, sys, tempfile
here = pathlib.Path(__file__).resolve().parent; root = here.parents[1]
sys.path.insert(0, str(here))
from parse_html import parse
from pdf_adapt import adapt
from fill import fill_facts
KEEP = 'price price_note typ typ_note repaste repaste_note gpu_mxm gpu_mxm_note bat_fam'.split()
raw = json.load(gzip.open(root / 'lenovo_raw' / '2026-12-25_psref.json.gz', 'rt', encoding='utf-8'))
P = {}; MT = {}
for k, v in raw.items():
    P[k] = adapt(v['name'], v['sections'], v.get('st')) if v['kind'] == 'pdf' else parse(v)
    if v.get('models_tab'): fill_facts(P[k], v['models_tab'])
    if v.get('mt'): MT[k] = {'ty': v['mt']}
old = {}
if (root / 'ideapad.csv').exists():
    for r in csv.DictReader(open(root / 'ideapad.csv', encoding='utf-8')):
        old[(r['series'], r['model'], r['year'])] = {c: r[c] for c in KEEP if r[c]}
with tempfile.TemporaryDirectory() as t:
    json.dump(P, open(f'{t}/parsed.json', 'w', encoding='utf-8')); json.dump(MT, open(f'{t}/mt.json', 'w', encoding='utf-8'))
    subprocess.run([sys.executable, str(here / 'build.py'), *sys.argv[1:]], cwd=t, check=True)
    rows = list(csv.DictReader(open(f'{t}/ideapad.csv', encoding='utf-8')))
kept = 0
for r in rows:
    o = old.get((r['series'], r['model'], r['year']), {}); r.update(o); kept += bool(o)
with open(root / 'ideapad.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
print(len(rows), 'rows written; carried over hand/price data on', kept, 'of', sum(bool(v) for v in old.values()))
