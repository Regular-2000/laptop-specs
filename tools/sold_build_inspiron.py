#!/usr/bin/env python3
"""eBay SOLD comps -> `price` / `price_note` for inspiron.csv (Inspiron / Vostro / Dell 14-16 chips).

    python3 tools/sold_build_inspiron.py ebay_raw/2026-12-13_inspiron_sold.json            # dry run + audit CSVs
    python3 tools/sold_build_inspiron.py ebay_raw/2026-12-13_inspiron_sold.json --write    # also writes inspiron.csv + ebay_prices.csv

Same rules as tools/sold_build.py (classify / quartiles / labels are imported from it), but the rows are
generated from the chips themselves instead of a hand list:
  * a title matches a chip when it names the chip's line (Inspiron / Vostro / "Dell 14|15|16 [Plus]")
    and one of the chip's model numbers (all numbers in `model` + `aliases`);
  * a title naming a second model number of the same line that is NOT in the chip -> multi_model (dropped);
  * 2-in-1 chips need a 2-in-1 word in the title; a clamshell chip whose number also has a 2-in-1 chip
    drops titles with a 2-in-1 word;
  * 2025+ Dell 14/15/16 chips also take code-less titles ("Dell 14 Plus ... Core Ultra") split Intel vs AMD.
"""
import csv, io, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sold_build import classify, q, strip_old, REAL_N, THIN_N
from typ_build import title_gen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TWO = re.compile(r'\b2[- ]?in[- ]?1\b|\b2in1\b|\b2/1\b|\bx360\b|\bconvertible\b|\bflip\b|\b360\b', re.I)
NUM = re.compile(r'\b(?:D[A-Z]?\d{5}|\d{4})\b', re.I)
OTHER_BRAND = r'\blatitude\b|\bprecision\b|\boptiplex\b|\bxps\b|\balienware\b|\bchromebook\b|\bpro\s*1[346]\b|\bdell\s*pro\b'

def chip_numbers(r):
    nums = set(x.upper() for x in NUM.findall(r['model'] + ' ' + r.get('aliases', '')))
    return sorted(nums)

def line_re(r):
    s = r['series']
    if s == 'V': return r'\bvostro\b', r'\binspiron\b|' + OTHER_BRAND
    if s == 'D': return r'\bdell\b', r'\binspiron\b|\bvostro\b|' + OTHER_BRAND
    return r'\binspiron\b', r'\bvostro\b|' + OTHER_BRAND

def d_codeless(r):
    """Code-less title pattern for a 2025+ chip, e.g. DB14255 -> 'dell 14 plus' + AMD."""
    m = re.match(r'(D[BCS]?)(\d\d)(\d)(\d\d)$', r['model'].split()[-1].upper())
    if not m: return None
    fam, size, _, last = m.groups()
    size = {'04': '14', '06': '16'}.get(size, size)
    amd = last[-1] in '56'
    plus = fam == 'DB'; s = fam == 'DS'
    two = '2-in-1' in r['model']
    word = r'\bdell\s*%s\s*plus\b|\bdell\s*plus\s*%s\b' % (size, size) if plus else (r'\bdell\s*%s\s*s\b' % size if s else r'\bdell\s*%s\b(?!\s*(plus|s\b|pro|premium|max))' % size)
    cpu = r'\bryzen\b|\bamd\b' if amd else r'\bintel\b|\bcore\b|\bultra\b|\bi[3579]\b'
    return word, cpu, two

def era(t):
    """'new' (2019+ CPU), 'old' (2015- CPU) or None, from the title's CPU."""
    tg = title_gen(t)
    if tg: return 'new' if tg >= 8 else 'old'          # the stated CPU wins over "Win 11" / "NVMe" (refurbs reinstall)
    if re.search(r'\b[NJ][45]\d{3}\b|\bpentium\s*(silver|gold)\b|\bathlon\b', t, re.I): return 'new'
    if re.search(r'\bryzen\b|\bcore\s*ultra\b|\bultra\s*[579]\b|\bn[12]00\b|\bwindows\s*11\b|\bwin\s*11\b|\bddr[45]\b|\bnvme\b', t, re.I) or (tg and tg >= 8): return 'new'
    if (tg and tg <= 6) or re.search(r'\bwindows\s*(7|vista|xp)\b|\bwin\s*7\b|\bddr3\b|\bpentium\s*[bp]\d|\bcore\s*2\b|\bcore\s*i[357]\b(?!-?\d)', t, re.I): return 'old'
    return None

def main():
    paths = [a for a in sys.argv[1:] if not a.startswith('--')]; write = '--write' in sys.argv
    pool = {}; dates = []; npulls = 0
    for path in paths:
        d = json.load(open(path, encoding='utf-8')); dates.append(d['date'])
        for p in d['pulls']:
            npulls += 1
            if p.get('status') != 200: continue
            for it in p['items']:
                if it.get('fw') or it.get('price') is None: continue
                pool.setdefault(it['id'], dict(it, q=p['q']))
    date = max(dates); path = paths[-1]
    mon = {'01':'Jan','02':'Feb','03':'Mar','04':'Apr','05':'May','06':'Jun','07':'Jul','08':'Aug','09':'Sep','10':'Oct','11':'Nov','12':'Dec'}[date[5:7]] + ' ' + date[:4]
    items = list(pool.values())
    print('files:', len(paths), ' pulls:', npulls, ' unique sold items:', len(items))

    txt = open(os.path.join(ROOT, 'inspiron.csv'), encoding='utf-8', newline='').read()
    rows = list(csv.reader(io.StringIO(txt))); Hh = rows[0]
    recs = [dict(zip(Hh, r)) for r in rows[1:]]
    # numbers known per line, and which numbers have a 2-in-1 chip
    line_nums = collections.defaultdict(set); two_nums = collections.defaultdict(set)
    for c in recs:
        L = 'V' if c['series'] == 'V' else ('D' if c['series'] == 'D' else 'I')
        for n in chip_numbers(c):
            line_nums[L].add(n)
            if '2-in-1' in c['model']: two_nums[L].add(n)

    owners = collections.defaultdict(list)          # (line, number, is2in1) -> chip years
    dgroups = collections.Counter()
    for c in recs:
        L = 'V' if c['series'] == 'V' else ('D' if c['series'] == 'D' else 'I')
        for n in chip_numbers(c): owners[(L, n, '2-in-1' in c['model'])].append(int(c['year'] or 0))
        if L == 'D':
            dc = d_codeless(c)
            if dc: dgroups[dc] += 1
    audit = []; summ = []
    for ri, c in enumerate(recs):
        L = 'V' if c['series'] == 'V' else ('D' if c['series'] == 'D' else 'I')
        nums = chip_numbers(c)
        if not nums: continue
        lw, lex = line_re(c); lre = re.compile(lw, re.I); lexr = re.compile(lex, re.I)
        nre = re.compile(r'(?<![\w.-])(%s)(?![\w])' % '|'.join(nums), re.I)
        is2 = '2-in-1' in c['model']
        clash2 = (not is2) and any(n in two_nums[L] for n in nums)
        dc = d_codeless(c) if L == 'D' else None
        if dc and dgroups[dc] > 1: dc = None          # e.g. DC16250 vs DC16251, DC14250 vs D14260: code-less titles are ambiguous
        yr = int(c['year'] or 0)
        shared = {n for n in nums if len(set(owners[(L, n, is2)])) > 1}
        cls = collections.Counter(); ok = []
        for it in items:
            t = it['t']
            if not lre.search(t) or lexr.search(t): continue
            hit = nre.search(t)
            if not hit and dc:
                word, cpu, two = dc
                if re.search(word, t, re.I) and re.search(cpu, t, re.I) and not NUM.search(t) and (two or not TWO.search(t)): hit = True
            if not hit: continue
            if is2 and not TWO.search(t): continue
            if hit is not True and shared and hit.group(1).upper() in shared and not (set(x.upper() for x in nre.findall(t)) - shared):
                e = era(t)                             # number reused across eras (Vostro 3400 2010 vs 2020, Inspiron 3521 2013 vs 2022)
                if e is None or (e == 'new') != (yr >= 2017): continue
            if clash2 and TWO.search(t): continue
            others = {x.upper() for x in NUM.findall(t)} & line_nums[L] - set(nums)
            cc = 'multi_model' if others else classify(it, 'inspiron', c['model'], c['cpu'])
            cls[cc] += 1
            audit.append([date, c['series'], c['year'], c['model'], cc, it['price'], it.get('ship'), it['sold'], it.get('cond', ''), it['id'], it['q'], t])
            if cc == 'ok': ok.append(it['price'])
        n = len(ok)
        row = dict(series=c['series'], model=c['model'], year=c['year'], n=n, p25='', median='', p75='', seen=sum(cls.values()),
                   classes=' '.join('%s=%d' % kv for kv in sorted(cls.items())))
        if n: row.update(p25=round(q(ok, .25)), median=round(q(ok, .5)), p75=round(q(ok, .75)))
        if cls: summ.append(row)
        if cls: print('%s %-4s %-32s n=%-3d IQR %s–%s med %s | %s' % (c['series'], c['year'], c['model'][:32], n, row['p25'], row['p75'], row['median'], row['classes']))
        if write and n >= THIN_N:
            r = rows[ri + 1]; iP, iN = Hh.index('price'), Hh.index('price_note')
            tail = strip_old(r[iN]); thin = ', thin sample' if n < REAL_N else ''
            head = 'Real eBay sold IQR, %s (n=%d%s, median $%d; used/refurb single units, excl. shipping)' % (mon, n, thin, row['median'])
            if len(nums) > 1: head += ' (titles naming %s)' % ' / '.join(nums)
            r[iP] = '$%d–%d' % (row['p25'], row['p75'])
            r[iN] = head + '. ' + tail if tail else head + '.'
    base = path[:-5]
    with open(base + '_classified.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['date', 'series', 'year', 'chip', 'class', 'price', 'ship', 'sold', 'cond', 'item_id', 'query', 'title']); w.writerows(audit)
    with open(base + '_summary.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0].keys()), lineterminator='\n'); w.writeheader(); w.writerows(summ)
    priced = [s for s in summ if s['n'] >= THIN_N]
    print('chips with a sample:', len(summ), ' priced (n>=%d):' % THIN_N, len(priced), ' real (n>=%d):' % REAL_N, sum(s['n'] >= REAL_N for s in summ))
    if write:
        out = io.StringIO(); csv.writer(out, lineterminator='\n').writerows(rows)
        open(os.path.join(ROOT, 'inspiron.csv'), 'w', encoding='utf-8', newline='').write(out.getvalue())
        pp = os.path.join(ROOT, 'ebay_prices.csv')
        keep = [x for x in csv.reader(open(pp, encoding='utf-8', newline='')) if not (x and x[0] == date and x[1] == 'inspiron')]
        with open(pp, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n'); w.writerows(keep)
            for s in priced: w.writerow([date, 'inspiron', 'sold pool ' + date, s['model'], s['n'], s['p25'], s['median'], s['p75']])
        print('written')

if __name__ == '__main__': main()
