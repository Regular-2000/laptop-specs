#!/usr/bin/env python3
"""Convert pdf_results.jsonl (one JSON object per model, read from Dell PDF manuals via an extraction prompt)
into the parsed.json schema that build_csv.py already understands.  Output: parsed_pdf.json"""
import json, re

GEN_IG = [(r'UHD (Graphics )?6[0-9]{2}|UHD 620', 8), (r'\bHD Graphics 5[123]0\b|\bHD 5[123]0\b|Iris 540', 6),
          (r'\b5500\b|\b6000\b|5x00', 5), (r'\b4[2-6]00\b|\b5100\b|\b5200\b|Iris Pro', 4), (r'\b4000\b|2500', 3), (r'\b3000\b|2000', 2)]

def gen_of(rec):
    gs = []
    for c in rec.get('cpus') or []:
        for m in re.finditer(r'(\d{1,2})(?:st|nd|rd|th)\s*gen', c, re.I):
            gs.append(int(m.group(1)))
        for m in re.finditer(r'(\d)(?:st|nd|rd|th)/(\d)(?:st|nd|rd|th)', c):
            gs += [int(m.group(1)), int(m.group(2))]
    for g in rec.get('igpu') or []:
        for pat, n in GEN_IG:
            if re.search(pat, g):
                gs.append(n); break
    return gs

def norm_res(r):
    m = re.search(r'(\d{3,4})\s*[x×]\s*(\d{3,4})', str(r))
    return f'{m.group(1)}x{m.group(2)}' if m else None

out = {}
for line in open('pdf_results.jsonl'):
    d = json.loads(line)
    code = d['code']
    st = [s.lower() for s in (d.get('storage') or [])]
    has = lambda *ws: any(any(w in s for w in ws) for s in st)
    sto = {'25': has('2.5', 'sata hdd', 'hard drive', 'hdd', 'sshd', 'sata drive', 'sata ssd', 'hybrid', '7 mm'),
           'm2': has('m.2'), 'nvme': has('nvme', 'pcie'), 'm2sata': has('m.2 sata'), 'msata': has('msata'),
           'emmc': has('emmc'), 'lens': [x for x in (d.get('m2_len') or []) if x in ('2230', '2242', '2280')] if isinstance(d.get('m2_len'), list) else [],
           'optane': has('optane'), 'odd': has('optical'), 'n_m2': 1 if has('m.2') else 0}
    mt = d.get('mem_type') or ''
    mt = re.sub(r'\s*SO-?DIMM', '', mt, flags=re.I).strip()
    types = sorted(set(re.findall(r'LPDDR\d+X?|DDR\d+L?', mt)))
    mem = {'type': mt or None, 'types': types, 'speed': d.get('mem_speed') if isinstance(d.get('mem_speed'), int) else None,
           'max': d.get('mem_max') if isinstance(d.get('mem_max'), int) else None,
           'slots': d.get('mem_slots') if isinstance(d.get('mem_slots'), int) else None,
           'onboard': bool(d.get('mem_onboard')), 'mixed': False}
    res = [x for x in (norm_res(r) for r in (d.get('res') or [])) if x]
    res = sorted(set(res), key=lambda s: int(s.split('x')[0]) * int(s.split('x')[1]))
    t = d.get('touch')
    disp = {'res': res, 'touch': bool(t) and t is not False, 'nits': [], 'hz': [], 'oled': False,
            'sizes': [str(s) for s in (d.get('sizes') or [])]}
    conn = []
    ac = (d.get('adapter_conn') or '').lower()
    if '7.4' in ac: conn.append('7.4mm')
    if '4.5' in ac: conn.append('4.5mm')
    if 'usb-c' in ac or 'type-c' in ac: conn.append('USB-C')
    gens = gen_of(d)
    ig = max(gens) if gens else None
    vram = d.get('vram') or {}
    out[code] = {
        'doc': d['src'], 'pdf': True, 'flag': d.get('flag', ''),
        'cpus': d.get('cpus') or [], 'gens': [str(g) for g in sorted(set(gens))], 'ig_gen': ig,
        'mem': mem, 'sto': sto, 'gpus': d.get('dgpu') or [], 'igpu': d.get('igpu') or [],
        'disp': disp, 'pwr': {'w': sorted(set(d.get('adapter_w') or [])), 'conn': conn},
        'bat': d.get('battery') or [], 'vram': {k: v for k, v in vram.items() if k in (d.get('dgpu') or [])},
        'has': {'cpu': bool(d.get('cpus')), 'mem': bool(mt), 'sto': bool(st), 'gpu': bool(d.get('igpu') or d.get('dgpu')),
                'dis': bool(res), 'pw': bool(d.get('adapter_w')), 'bat': bool(d.get('battery'))},
    }
json.dump(out, open('parsed_pdf.json', 'w'), indent=0)
print('pdf models:', len(out), ' with mem type:', sum(1 for v in out.values() if v['mem']['type']))
