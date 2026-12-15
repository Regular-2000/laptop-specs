#!/usr/bin/env python3
"""`typ` / `typ_note` ("📦 Likely config — random unit") for inspiron.csv, from the eBay SOLD pool.

    python3 tools/typ_build_inspiron.py ebay_raw/2026-12-13_inspiron_sold_classified.csv            # dry run
    python3 tools/typ_build_inspiron.py ebay_raw/2026-12-13_inspiron_sold_classified.csv --write    # writes inspiron.csv

Input is the audit file written by tools/sold_build_inspiron.py (every matched sold title + the chip it matched
+ its class), so title-to-chip matching is exactly the price builder's. Run sold_build_inspiron.py first after
any chip change (merges rename chips).

Rules (same parsing and rounding as tools/typ_build.py):
  * only chips from MIN_YEAR on (SM 2026-12-15: newer models only);
  * used/refurb single units: classes ok, best_offer, stripped, nobatt, defect; parts, lots, spec ranges,
    new/open-box, multi-model and older-CPU look-alikes dropped; identical titles counted once;
  * odds rounded to 5 %, shares under 5 % hidden; "none" = sold without RAM / without a drive;
  * fewer than MIN_SHOW usable titles -> blank; fewer than THIN -> "(thin sample)".
"""
import csv, io, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from typ_build import ram_of, ssd_of, odds, fmt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_YEAR = 2017
MIN_SHOW = 10
THIN = 50
KEEP = {'ok', 'best_offer', 'stripped', 'nobatt', 'defect'}

def main():
    src = [a for a in sys.argv[1:] if not a.startswith('--')][0]; write = '--write' in sys.argv
    aud = list(csv.DictReader(open(src, encoding='utf-8')))
    date = aud[0]['date'] if aud else ''
    mon = {'01':'Jan','02':'Feb','03':'Mar','04':'Apr','05':'May','06':'Jun','07':'Jul','08':'Aug','09':'Sep','10':'Oct','11':'Nov','12':'Dec'}[date[5:7]] + ' ' + date[:4]
    by = collections.defaultdict(dict)                       # (series, year, chip) -> {title: row}
    for a in aud:
        if a['class'] in KEEP:
            by[(a['series'], a['year'], a['chip'])].setdefault(a['title'].strip().lower(), a)
    p = os.path.join(ROOT, 'inspiron.csv')
    rows = list(csv.reader(io.StringIO(open(p, encoding='utf-8', newline='').read())))
    H = rows[0]; iT, iN, iM, iS, iY = H.index('typ'), H.index('typ_note'), H.index('model'), H.index('series'), H.index('year')
    filled = blank_thin = 0
    for r in rows[1:]:
        if not r[iY] or int(r[iY]) < MIN_YEAR:
            continue
        titles = by.get((r[iS], r[iY], r[iM]), {})
        ram = collections.Counter(); ssd = collections.Counter()
        for t in titles:
            a = ram_of(t); s = ssd_of(t)
            if a is not None: ram[a] += 1
            if s is not None: ssd[s] += 1
        n = len(titles)
        if n < MIN_SHOW or (not ram and not ssd):
            if n: blank_thin += 1
            r[iT], r[iN] = '', ('eBay sold (US), %s: only %d usable titles — too few to show odds.' % (mon, n) if n else '')
            continue
        ro, rn = odds(ram); so, sn = odds(ssd)
        thin = ' (thin sample)' if n < THIN else ''
        parts = []
        if ro: parts.append('RAM ' + fmt(ro))
        if so: parts.append('SSD ' + fmt(so))
        r[iT] = '<br>'.join(parts) + thin
        r[iN] = ('eBay sold listings (US), %s: %d used/refurb single-unit titles for this chip (identical titles once; '
                 'parts, lots, spec ranges, new/open-box and older-CPU look-alikes dropped), RAM stated in %d, drive in %d. '
                 '"none" = sold without RAM / without a drive. What sold, not what was listed; 32 GB+ and 1 TB+ are mostly '
                 'refurbisher upgrades.' % (mon, n, rn, sn))
        filled += 1
        print('%s %s %-34s n=%-3d %s' % (r[iS], r[iY], r[iM][:34], n, r[iT].replace('<br>', '  |  ')))
    print('chips filled:', filled, ' too few titles:', blank_thin, '(written)' if write else '(dry run)')
    if write:
        out = io.StringIO(); csv.writer(out, lineterminator='\n').writerows(rows)
        open(p, 'w', encoding='utf-8', newline='').write(out.getvalue())

if __name__ == '__main__': main()
