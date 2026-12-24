#!/usr/bin/env python3
"""Build inspiron.csv from parsed.json (harvested Dell HTML specs) + catalog for the not-yet-harvested models."""
import json, csv, re, collections

P = json.load(open('parsed.json'))
import os
if os.path.exists('parsed_html2.json'):          # 2026-12-13 sequential re-harvest of the models Dell blocked on 12-12
    for k, v in json.load(open('parsed_html2.json')).items():
        old = P.get(k)
        if not old or not (old['mem']['type'] and old['disp']['res']):
            v['read'] = '2026-12-13'; P[k] = v
PDF = json.load(open('parsed_pdf.json')) if os.path.exists('parsed_pdf.json') else {}
for k, v in PDF.items():                           # Dell PDF manuals (2010-2016 + service-manual-only models)
    old = P.get(k)
    if not old or not (old['mem']['type'] and old['disp']['res']):
        P[k] = v
cat = [l.rstrip('\n').split('\t') for l in open('catalog.tsv') if l.strip()]
NAME = {}
for g, s, n, c in cat:
    NAME.setdefault(c.lower(), n.replace(' (End of Life)', ''))
models = [r for r in csv.reader(open('models.tsv'), delimiter='\t') if r[3] != 'inspiron-x200']
HDR = open('/home/claude/laptop-specs/precision.csv').readline().strip().split(',')

SIZE = {'1': '11.6″', '2': '12.5″', '3': '13.3″', '4': '14″', '5': '15.6″', '6': '16″', '7': '17.3″'}
TODAY = '2026-12-12'

def num(name):
    m = re.search(r'\b([357]\d{3})\b', name)
    return m.group(1) if m else None

def year_of(name, code, cpus, gens, ig):
    m = re.search(r'\b[A-Z]{1,2}(\d{2})(\d)(\d)(\d)\b', name)  # Dell DC15250 style: size(2) year(2) ...
    m2 = re.search(r'\bD[A-Z]?\d{2}(2\d)\d\b', name.replace(' ', ''))
    dm = re.search(r'\b(?:DC|DB|DS|D|DA)(\d{2})(\d{2})\d\b', name)
    if dm:
        return min(2026, 2000 + int(dm.group(2)))
    n = num(name)
    if not n:
        return None
    d3 = int(n[2])
    allc = ' '.join(cpus)
    # disambiguate 2014 vs 2024 (d3 == 4) and 2010s vs 2020s
    newer = bool(re.search(r'Core Ultra|Core [357] \d{3}|Ryzen [357] [78]\d{3}|Ryzen AI|Snapdragon|i[3579]-1[34]\d{2}', allc)) or 'DDR5' in allc
    if d3 >= 5:
        return 2010 + d3
    if d3 in (0, 1, 2, 3):
        return 2020 + d3
    # d3 == 4
    if newer or (ig and ig >= 11):
        return 2024
    if ig and ig <= 5:
        return 2014
    return 2014 if n in ('3441','3442','3443','3541','3542','3543','5442','5443','5447','5448','5542','5543','5545','5547','5548','5748','5749','7347','7348','7447','7547','7548','7746') else 2024

def size_of(name, code):
    m = re.search(r'(?:Inspiron|Vostro|Dell) (1[1-7])(?:S| Plus)?\b', name)
    if m:
        return {'11': '11.6″', '12': '12.5″', '13': '13.3″', '14': '14″', '15': '15.6″', '16': '16″', '17': '17.3″'}[m.group(1)]
    dm = re.search(r'\bD[A-Z]?(\d{2})\d{3}\b', name)
    if dm:
        s = dm.group(1)
        return {'04': '14″', '06': '16″', '14': '14″', '15': '15.6″', '16': '16″'}.get(s, s + '″')
    n = num(name)
    if n:
        return SIZE.get(n[1])
    return ''

def series_of(name, code):
    if name.startswith('Vostro'): return 'V'
    if name.startswith('Dell'): return 'D'
    if '2-in-1' in name or '2-in-1' in code: return 'C'
    if re.search(r'\b1[34]z\b|\b1[345]z\b|15Z|\bSE\b|10z|11z|M102z|1370|1470|1570|M301Z', name): return 'P'
    if re.search(r'\bN\d{4}|\(N\d{4}\)|\bM\d{4}\b|M\d{3}R|\b1[4-7]64\b|Mini', name): return 'B' if not re.search(r'M[4-7]\d{2}R', name) else 'M'
    n = num(name)
    if n: return {'3': 'B', '5': 'M', '7': 'P'}[n[0]]
    return 'M'

def gen_key(mem):
    t = mem.get('type') or ''
    ts = mem.get('types') or []
    if mem.get('mixed') or ('DDR4' in ts and 'DDR5' in ts and not t.startswith('LP')): return 'ddr4/ddr5'
    if 'DDR5' in t or 'LPDDR5' in t: return 'ddr5'
    if 'DDR4' in t or 'LPDDR4' in t: return 'ddr4'
    if 'DDR3' in t: return 'ddr3'
    return 'unk'

def w11(cpus, gens, ig, year):
    c = ' '.join(cpus)
    if re.search(r'i[3579]-[67]\d{3}|Ryzen [357] 1\d{3}|A[469]-|E2-|Pentium (?:Silver )?N[34]\d{3}|Celeron N3', c): bad = True
    else: bad = False
    good = bool(re.search(r'i[3579]-(?:8|9|10|11|12|13|14)\d{2,3}|Core Ultra|Core [357] \d|Ryzen [3579] [2-9]\d{3}|Ryzen AI|Snapdragon|Celeron N4\d{3}|Pentium Silver N5|Intel N\d{3}|i3-N3', c))
    if cpus:
        if good and not bad: return '1'
        if bad and not good: return '0'
        return ''
    if ig:
        return '1' if ig >= 8 else '0'
    if year and year >= 2019: return ''
    if year and year <= 2016: return '0'
    return ''

def cpu_text(cpus, ig, words=None):
    if cpus:
        return ' · '.join(cpus[:8]) + (' …' if len(cpus) > 8 else '')
    if words:
        gs = ' / '.join(f'{g}th' for g in sorted(words))
        return f'Intel {gs} gen Core (Dell spec table; exact CPU models not listed there)'
    if ig:
        return f'Intel {ig}th gen Core / Pentium / Celeron (per Dell\'s graphics table — CPU list not harvested yet)'
    return ''

RESN = {'1366x768': 'HD 1366×768', '1600x900': 'HD+ 1600×900', '1920x1080': 'FHD 1920×1080', '1920x1200': 'FHD+ 1920×1200',
        '2240x1400': '2.2K 2240×1400', '2560x1440': 'QHD 2560×1440', '2560x1600': 'QHD+ 2560×1600', '2880x1800': '2.8K 2880×1800',
        '3072x1920': '3K 3072×1920', '3200x1800': 'QHD+ 3200×1800', '3840x2160': 'UHD 3840×2160', '3840x2400': 'UHD+ 3840×2400',
        '2160x1440': '2K 2160×1440', '1920x1280': '1920×1280'}

def scr_text(d, size):
    rs = [RESN.get(r) for r in d['res'] if RESN.get(r)]
    if not rs: return ''
    s = (size + ' ' if size else '') + ' · '.join(rs)
    extra = []
    if d['touch']: extra.append('touch option')
    if d['oled']: extra.append('OLED option')
    if d['nits']: extra.append(f"{d['nits'][0]}–{d['nits'][-1]} nits" if len(d['nits']) > 1 else f"{d['nits'][0]} nits")
    hz = [h for h in d['hz'] if h > 60]
    if hz: extra.append('/'.join(str(h) for h in hz) + ' Hz option')
    return s + (' · ' + ', '.join(extra) if extra else '')

def pwr_text(p):
    w = p['w']; c = p['conn']
    if not w and not c: return ''
    ws = (f"{w[0]}W" if len(w) == 1 else f"{w[0]}–{w[-1]}W") if w else '?W'
    if '7.4mm' in c:
        base = '7.4mm barrel (big round tip) · ' + ws
        return base + (' + USB-C PD' if 'USB-C' in c else '')
    if '4.5mm' in c:
        return 'Dell 4.5mm small barrel · ' + ws + (' + USB-C PD' if 'USB-C' in c else '')
    if 'USB-C' in c:
        return 'USB-C PD only · ' + ws
    return ws + ' adapter|>Dell’s document gives the wattage only — check the plug on the unit.'

rows = []
harvested = set()
for g, s, name, code, *_ in models:
    name = NAME.get(code.lower(), name)
    key = code if code in P else (code + '%20' if code + '%20' in P else (code + '%20%20' if code + '%20%20' in P else None))
    if key is None:
        key = next((k for k in P if k.lower() == code.lower()), None)
    v = P.get(key) if key else None
    ser = series_of(name, code)
    size = size_of(name, code)
    nm = re.sub(r'^(Inspiron|Vostro|Dell) ', '', name)
    nm = re.sub(r'^(1[1-7])S? (?=(Plus |Gaming )?(2-in-1 )?([0-9]{4}|D[A-Z]?[0-9]))', '', nm)
    row = {h: '' for h in HDR}
    row.update(brand='inspiron', series=ser, model=nm, size=size,
               url=f'https://www.dell.com/support/home/en-us/product-support/product/{code}/overview')
    ok = False
    if v and v['mem']['type'] and (v['sto']['25'] or v['sto']['m2'] or v['sto']['emmc'] or v['sto'].get('msata')) and v['disp']['res']:
        ok = True
    if 'legacy' in s:
        row['_legacy'] = '1'
    if v:
        cpus = v['cpus']; ig = v['ig_gen']
        yr = year_of(name, code, cpus, v['gens'], ig)
        if v.get('pdf'):
            fy = re.search(r'\b(20[01]\d)\b', v.get('flag', ''))
            gs = [int(g) for g in v['gens'] if str(g).isdigit()]
            if fy: yr = int(fy.group(1))
            elif yr and yr >= 2019 and gs and max(gs) <= 7:
                yr = {2: 2011, 3: 2012, 4: 2014, 5: 2015, 6: 2016, 7: 2017}[max(gs)]
            elif yr and yr >= 2017 and re.search(r'(?<!LP)DDR3', v['mem']['type'] or ''):
                yr = None                           # DDR3 can't be a 2017+ Inspiron: let the catalogue year table place it
        row['year'] = str(yr or '')
        m = v['mem']
        row['gen'] = gen_key(m) if ok else 'unk'
        if m['type']:
            row['ram'] = f"{m['type']}-{m['speed']}" if m['speed'] else m['type']
            if m.get('mixed'):
                row['ram'] = 'DDR4-3200 SODIMM or LPDDR5/5x onboard — depends on the CPU'; row['slots'] = 'by CPU: SODIMM or soldered (check the unit)'
            elif row['gen'] == 'ddr4/ddr5':
                row['ram'] = 'DDR4 or DDR5 SODIMM (Dell lists both — check the stick)'
                row['slots'] = f"{m['slots']}× SODIMM" if m['slots'] else ''
            elif m['slots'] == 0:
                row['ram'] += ' onboard'; row['slots'] = 'soldered, no slots'; row['sold'] = '1'
            elif m['slots'] and m['onboard'] and not m['type'].startswith('LP') and m['slots'] == 1 and re.search(r'onboard|on-board|soldered', json.dumps(m)):
                row['slots'] = 'onboard + 1× SODIMM'
            elif m['slots']:
                row['slots'] = f"{m['slots']}× SODIMM"
            if m['max']: row['max'] = f"{m['max']} GB"
        st = v['sto']
        row['st_25sata'] = '1' if st['25'] else ''
        if st['m2']:
            row['st_m2nvme'] = '1' if st['nvme'] else ''
            row['st_m2sata'] = '1' if st['m2sata'] else ''
        row['st_emmc'] = '1' if st['emmc'] else ''
        row['st_msata'] = '1' if st.get('msata') else ''
        if st['lens'] == ['2230']: row['st_m2len'] = '2230'
        notes = []
        if len(st['lens']) > 1: notes.append('M.2 ' + '/'.join(st['lens']))
        if st['optane']: notes.append('Intel Optane option')
        if st['odd']: notes.append('optical bay')
        row['st_note'] = ' · '.join(notes)
        tag = []
        if st['emmc']: tag.append('eMMC')
        if st['25'] or st['m2sata'] or st.get('msata'): tag.append('SATA')
        if st['nvme']: tag.append('NVMe')
        row['tag'] = '/'.join(tag) or ('?' if not ok else 'SATA')
        row['w11'] = w11(cpus, v['gens'], ig, yr)
        wg = v.get('gen_words') or []
        if not cpus and wg:                       # Dell's "Nth Generation Intel Core" line decides (mixed list -> check the CPU)
            row['w11'] = '1' if min(wg) >= 8 else ('0' if max(wg) <= 7 else '')
        row['cpu'] = cpu_text(cpus, ig, v.get('gen_words'))
        ig_txt = ', '.join(dict.fromkeys(x.strip() for x in v['igpu']))
        dg = []
        for gname in v['gpus']:
            vr = (v.get('vram') or {}).get(gname)
            dg.append(gname + (f' {vr}' if vr else ''))
        if v['has']['gpu'] or v['gpus']:
            row['gpu'] = (('UMA only — ' + ig_txt) if not dg else ((ig_txt + ' (UMA) · ' if ig_txt else 'UMA · ') + ' · '.join(dg))) if (ig_txt or dg) else ''
        row['scr'] = scr_text(v['disp'], size)
        row['pwr'] = pwr_text(v['pwr'])
        row['bat'] = 'internal' if v['bat'] else ''
        row['bat_note'] = ' · '.join(v['bat'])
        doc = v['doc'].split('/')[1] if '/' in v['doc'] else v['doc']
        rd = v.get('read', TODAY)
        row['note'] = f"Source: Dell {('Setup & Specifications' if re.search('s(etup)?[-_]?(and)?[-_]?spec|_ss|sns|ss$', doc, re.I) else 'Owner’s Manual')} on dell.com/support (HTML manual “{doc}”, read {rd})."
        row['gpu_note'] = f'Dell spec page ({doc}), read {rd}. Inspiron/Vostro discrete GPUs are normally soldered, but the removable/soldered flag stays blank until a service manual is checked.'
        row['scr_note'] = f'Dell spec page ({doc}), read {rd}. The panel actually fitted varies unit to unit — check the service-tag config.'
        if v.get('pdf'):
            row['note'] = f"Source: Dell {v['doc']} on dl.dell.com (read 2026-12-13; values pulled from the PDF by an automated extraction — spot-check odd ones)." + (f" Note: {v['flag']}." if v.get('flag') else '')
            row['gpu_note'] = f"Dell {v['doc']}, read 2026-12-13. Soldered/removable GPU flag not checked."
            row['scr_note'] = f"Dell {v['doc']}, read 2026-12-13. The panel actually fitted varies unit to unit."
            gs = [int(g) for g in v['gens'] if str(g).isdigit()]
            if yr and yr <= 2017: row['w11'] = '0'
            elif gs and min(gs) >= 8: row['w11'] = '1'
        if not ok:
            row['note'] = 'Partly harvested: Dell’s documents for this model gave only part of the specs — blank fields are not verified yet. ' + row['note']
        harvested.add(code)
    else:
        n4 = num(name)
        if n4 and 'legacy' not in s:
            d3 = int(n4[2])
            Y14 = {'3441','3442','3443','3541','3542','3543','5442','5447','5448','5542','5543','5545','5547','5548','5748','5749','7347','7348','7447','7547','7548','7746','5443','3445','3446','3449','3546','3549'}
            row['year'] = str(2014 if n4 in Y14 else (2010 + d3 if d3 >= 5 else 2020 + d3))
        row['gen'] = 'unk'; row['tag'] = '?'
        row['note'] = 'Not harvested yet — listed so it is findable; specs come in the next pass from Dell’s own PDF/HTML manuals (see TODO §19). Blank = not verified, never a guess.'
    row['aliases'] = name + (' ' + code.replace('-', ' ') if code else '')
    rows.append(row)

# legacy / no-number years from catalogue knowledge (placement only; flagged in note)
LEGACY_YEAR = {}
for r in rows:
    if not r['year']:
        n = r['model']
        m = re.search(r'\b(1[0-9]{3})\b', n)
        yr = ''
        if re.search(r'N3010|N40[1-3]0|N50[1-3]0|N7010|M5010|M4010|M501R|M301Z|N301z|1370|1570|1470|1464|1564|1764|M102z|1120|1121|Mini|1090|Duo|V13\b|3300|3400|3500|3700|1440|1540', n): yr = '2010'
        elif re.search(r'N4050|N5050|N4110|N5110|N7110|N411z|N311z|M411R|M511R|N4120|M4040|M5040|M5030|N5040|N4030|N5030|1450|1550|3350|3450|3550|3750|3555|V130|V131|2420|2520', n): yr = '2011'
        elif re.search(r'5420|5520|5720|7420|7520|7720|M421R|M521R|3420|3520|3721|5423|5523|5323|2421|2521|3360|3460|3560|3135|3137', n): yr = '2012'
        elif re.search(r'5421|5521|5721|5437|5537|5737|3421|3437|3521|3537|3737|7437|7537|7737|M431R|M531R|M731R|3138|5439|5425|5460|5470|5560|3146|3147', n): yr = '2013'
        elif re.search(r'3148|5442|5445|5447|5448|5547|5548|5545|5542|5543|5748|5749|7347|7348|7447|7547|7548|7746|3441|3442|3443|3541|3542|3543|3531|3445|3446|3546|3549|3449', n): yr = '2014'
        elif re.search(r'3451|3452|3458|3459|3551|3552|3555|3558|3559|5451|5452|5455|5457|5458|5459|5551|5552|5555|5557|5558|5559|5755|5758|5759|7352|7353|7359|7557|7558|7559|7568|3152|3153|3157|3158|3458|3558|3559|5459|5480|5470|3459', n): yr = '2015'
        r['year'] = yr
        if yr: r['note'] = (r['note'] + ' Year placed from the model-number series (Dell catalogue), not a Dell document.').strip()

for r in rows: r.pop('_legacy', None)
# merge Intel/AMD/low-end siblings that share a chassis AND the same memory/storage facts
grp = collections.OrderedDict()
for r in rows:
    m = re.search(r'([357]\d{2})\d\b', r['model'])
    k = (r['series'], r['year'], r['size'], m.group(1) if m else r['model'], '2-in-1' in r['model'], r['gen'], r['slots'], r['max'], r['tag'], r['sold']) if (r['gen'] != 'unk' and m and r['series'] != 'D') else (id(r),)
    grp.setdefault(k, []).append(r)
rows = []
for k, rs in grp.items():
    if len(rs) == 1:
        rows.append(rs[0]); continue
    base = dict(rs[0])
    base['model'] = ' / '.join(x['model'] for x in rs)
    cp = []
    for x in rs:
        for c in x['cpu'].split(' · '):
            if c and c not in cp: cp.append(c)
    base['cpu'] = ' · '.join(cp[:10])
    base['aliases'] = ' '.join(x['aliases'] for x in rs)
    ws = set(x['w11'] for x in rs); base['w11'] = ws.pop() if len(ws) == 1 else ''
    for f in ('gpu', 'scr', 'pwr', 'bat_note'):
        vals = [x[f] for x in rs if x[f]]
        if len(set(vals)) > 1:
            base[f] = ' ‖ '.join(f"{x['model']}: {x[f].split('|>')[0]}" for x in rs if x[f])
    base['note'] = 'One chassis, several model numbers (Intel / AMD / entry CPU versions) with the same memory and storage layout per Dell. ' + base['note']
    base['url'] = rs[0]['url']
    rows.append(base)
out = [r for r in rows if r['year']]
skipped = [r['model'] for r in rows if not r['year']]
order = {'B': 0, 'M': 1, 'P': 2, 'C': 3, 'V': 4, 'D': 5}
out.sort(key=lambda r: (order[r['series']], -int(r['year']), r['model']))
with open('inspiron.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=HDR, lineterminator='\n')
    w.writeheader(); w.writerows(out)
c = collections.Counter((r['series'], r['gen'] != 'unk') for r in out)
print(len(out), 'rows; skipped (no year):', skipped)
print(sorted(c.items()))
