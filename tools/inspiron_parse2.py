#!/usr/bin/env python3
"""Parse harvested Dell HTML spec text (raw/harvest_html2.json) into structured per-model facts."""
import json, re, sys, collections

R = json.load(open('raw/harvest_html2.json'))

def secs(t):
    out = collections.OrderedDict()
    for m in re.finditer(r'^## (.+)\n([\s\S]*?)(?=^## |\Z)', t, re.M):
        body = m.group(2).replace('Data is not available for the Topic', '').replace('<div', '')
        out.setdefault(m.group(1).lower(), []).append(body)
    return out

def pick(S, *keys):
    out = []
    for k, v in S.items():
        if any(re.search(p, k) for p in keys):
            out += v
    return '\n'.join(out)

CPU_RES = [
    r'\bi[3579]-\d{4,5}[A-Z]{0,2}\d?\b', r'\bi3-N\d{3}\b',
    r'Core Ultra [579] \d{3}[A-Z]{0,2}\b', r'Core [357] \d{3}[A-Z]{1,2}\b',
    r'Pentium (?:Gold |Silver )?[A-Z]?\d{4}[A-Z]?\b', r'Celeron (?:Processor )?[A-Z]?\d{4}[A-Z]?\b',
    r'\bIntel (?:Processor )?N\d{3}\b', r'\bN\d{3}\b(?= processor)',
    r'Ryzen (?:AI )?[3579] (?:PRO )?\d{3,4}[A-Z]{0,2}\b', r'Athlon (?:Silver |Gold )?\d{4}[A-Z]\b',
    r'\bA[469]-\d{4}[A-Z]?\b', r'\bE2-\d{4}\b', r'Snapdragon X (?:Plus|Elite)[ \w-]*?\bX\d[A-Z0-9-]+',
    r'Core m[357]-\w+', r'\bm3-\d{4}Y\b', r'Atom x5-Z\d{4}',
]

def cpus(t):
    found = []
    for p in CPU_RES:
        for m in re.finditer(p, t):
            s = re.sub(r'\s+', ' ', m.group(0)).replace('Processor ', '')
            if s not in found:
                found.append(s)
    return found

def intel_gen(c):
    m = re.match(r'i[3579]-(\d{4,5})', c)
    if m:
        n = m.group(1)
        if len(n) == 5: return int(n[:2])
        return int(n[0])
    if c.startswith('Core Ultra'):
        m = re.search(r' (\d)(\d\d)', c); return 'U' + m.group(1)
    if re.match(r'Core [357] \d', c):
        m = re.search(r' (\d)\d\d', c); return 'C' + m.group(1)
    return None

GEN_RX = [(r'(?<!U)HD Graphics 5[0-9]{2}\b', 6), (r'(?<!U)HD Graphics 6[0-9]{2}\b', 7), (r'UHD Graphics 6[0-9]{2}\b', 8),
          (r'Iris Plus Graphics 6[0-9]{2}', 8), (r'Iris Xe', 11), (r'HD Graphics (5500|5300|6000)', 5),
          (r'HD Graphics (4400|4200|5000|4600)', 4)]

def memory(t):
    ty = None
    for p, g in [(r'LPDDR5x|LPDDR5X', 'LPDDR5x'), (r'LPDDR5', 'LPDDR5'), (r'LPDDR4x|LPDDR4X', 'LPDDR4x'), (r'LPDDR4', 'LPDDR4'),
                 (r'LPDDR3', 'LPDDR3'), (r'DDR5', 'DDR5'), (r'DDR4', 'DDR4'), (r'DDR3L', 'DDR3L'), (r'DDR3', 'DDR3')]:
        if re.search(p, t):
            ty = g; break
    types = [g for p, g in [(r'DDR5(?!x)', 'DDR5'), (r'(?<!LP)DDR4', 'DDR4')] if re.search(p, t)]
    sp = [int(x) for x in re.findall(r'(\d{4})\s*(?:MHz|MT/s)', t)]
    mx = re.search(r'Maximum memory(?: configuration| supported)?\s*\|?\s*\n?\s*(?:Up to )?(\d+)\s*GB', t, re.I)
    mxv = int(mx.group(1)) if mx else None
    if not mxv:
        allgb = [int(x) for x in re.findall(r'\b(\d{1,3})\s*GB\b', t)]
        mxv = max(allgb) if allgb else None
    tl = t.lower()
    slots = None
    m = re.search(r'(two|one|2|1)\s*x?[\s-]*(?:dual-channel |single-channel )?(?:so-?dimm|sodimm|slots?|so dimm)', tl)
    onboard = bool(re.search(r'on-?board|soldered|integrated memory|memory on (?:the )?system board|lpddr|on-package|on package', tl))
    if m:
        n = 2 if m.group(1) in ('two', '2') else 1
        slots = n
    if re.search(r'no (?:memory )?slots|not upgradeable|non-upgradeable', tl): slots = 0
    if re.search(r'slots\s*\|?\s*\n?\s*\|?\s*\n?\s*onboard', tl) and slots is None: slots = 0
    if ty and ty.startswith('LP'): slots = 0 if slots is None else slots
    mixed = bool(re.search(r'(?<!lp)ddr4', tl)) and bool(re.search(r'lpddr5', tl)) and slots != 0
    if mixed:
        ty = 'DDR4'
    return dict(type=ty, types=types, speed=max(sp) if sp else None, max=mxv, slots=slots, onboard=onboard, mixed=mixed)

def storage(t):
    tl = t.lower()
    d = {}
    d['25'] = bool(re.search(r'2\.5[- ]?(?:inch|in\.|”|")', tl)) and not re.search(r'2\.5[- ]?inch[^\n]{0,40}not supported', tl)
    d['m2'] = 'm.2' in tl
    d['nvme'] = bool(re.search(r'nvme|pcie|pci express', tl))
    d['m2sata'] = bool(re.search(r'm\.2[^\n|]{0,40}sata|sata[^\n|]{0,40}m\.2|m\.2 2280 sata|sata ssd|sata solid', tl)) and d['m2']
    d['emmc'] = 'emmc' in tl
    lens = sorted(set(re.findall(r'\b(2230|2242|2280)\b', t)))
    d['lens'] = lens
    d['optane'] = 'optane' in tl
    d['odd'] = bool(re.search(r'optical|dvd', tl))
    d['n_m2'] = None
    m = re.search(r'(one|two|three|1|2|3)\s+m\.2[^\n]{0,30}(?:ssd|storage|solid)', tl)
    if m:
        d['n_m2'] = {'one': 1, 'two': 2, 'three': 3}.get(m.group(1), m.group(1))
    return d

GPU_RX = r'(?:NVIDIA )?GeForce (?:RTX |GTX |MX ?)?\d{3,4}(?: Ti)?(?: Max-Q)?M?|GeForce \d{3}MX|GeForce MX\d{3}|(?:AMD )?Radeon (?:RX |R[57] |Pro |HD )?[A-Z]?\d{3,4}[A-Z]?\d?M?(?: XT)?|Intel Arc A\d{3}M|NVIDIA (?:RTX )?\d{4}\b'

def gpus(t):
    out = []
    for m in re.finditer(GPU_RX, t):
        s = m.group(0).strip()
        s = s.replace('NVIDIA ', '').replace('AMD ', '')
        if re.match(r'Radeon (Graphics|Vega)', s): continue
        if s not in out: out.append(s)
    return out

def vram_near(t, name):
    i = t.find(name)
    if i < 0: return None
    seg = t[i:i + 400]
    m = re.search(r'(\d{1,2})\s*GB\s*(GDDR\d\w*|DDR\d\w*)?', seg)
    return (m.group(1) + ' GB' + (' ' + m.group(2) if m.group(2) else '')) if m else None

RES = {'1366x768': 'HD', '1600x900': 'HD+', '1920x1080': 'FHD', '1920x1200': 'FHD+', '2560x1440': 'QHD', '2560x1600': 'QHD+ (2.5K)',
       '2880x1800': '3K', '2880x1620': '3K', '3200x1800': 'QHD+', '3840x2160': 'UHD 4K', '3840x2400': 'UHD+', '2240x1400': '2.2K', '2048x1280': '2K', '2160x1440': '2K', '2240x1400': '2.2K'}

def display(t):
    res = []
    for m in re.finditer(r'(\d{4})\s*[x×X]\s*(\d{3,4})', t):
        r = m.group(1) + 'x' + m.group(2)
        if r not in res: res.append(r)
    tl = t.lower()
    touch = 'touch' in tl.replace('non-touch', '').replace('non touch', '').replace('nontouch', '')
    nits = sorted(set(int(x) for x in re.findall(r'(\d{3})\s*nits', tl)))
    hz = sorted(set(int(x) for x in re.findall(r'(\d{2,3})\s*hz', tl) if 30 <= int(x) <= 240))
    oled = 'oled' in tl
    sizes = sorted(set(re.findall(r'(1[0-8](?:\.\d)?)[- ]?(?:inch|in\b|")', t)))
    return dict(res=res, touch=touch, nits=nits, hz=hz, oled=oled, sizes=sizes)

def power(t, ports):
    w = sorted(set(int(x) for x in re.findall(r'\b(\d{2,3})\s*W\b', t) if 30 <= int(x) <= 360))
    tl = (t + '\n' + ports).lower()
    conn = []
    if re.search(r'7\.4\s*mm', tl): conn.append('7.4mm')
    if re.search(r'4\.5\s*mm|4\.5 x 2\.9|4\.5mm', tl): conn.append('4.5mm')
    usbc = bool(re.search(r'(type-c|usb-c|usb c)[^\n]{0,120}(power delivery|power-delivery|\bpd\b|charging|power in)', tl)) or bool(re.search(r'(type-c|usb-c)[^\n|]{0,15}power adapter', tl))
    if usbc: conn.append('USB-C')
    return dict(w=w, conn=conn)

def battery(t):
    out = []
    for m in re.finditer(r'(\d)[- ]cell[^\n|]{0,40}?(\d{2,3})\s*W\s?h', t, re.I):
        s = m.group(1) + '-cell ' + m.group(2) + ' Wh'
        if s not in out: out.append(s)
    for m in re.finditer(r'(\d{2,3})\s*W\s?h[r]?[^\n|]{0,20}?(\d)[- ]cell', t, re.I):
        s = m.group(2) + '-cell ' + m.group(1) + ' Wh'
        if s not in out: out.append(s)
    return out

res = {}
for code, v in R.items():
    S = secs(v['txt'])
    cpu_t = pick(S, r'processor', r'system-info', r'system-spec', r'^spec')
    mem_t = pick(S, r'^memory')
    sto_t = pick(S, r'storage', r'internal-slot', r'ports-and-con')
    gpu_t = pick(S, r'gpu', r'video', r'graphic')
    dis_t = pick(S, r'^display', r'video-screen')
    pw_t = pick(S, r'power-adapter', r'power-req', r'power-adapter-req')
    port_t = pick(S, r'port', r'slot')
    bat_t = pick(S, r'^battery')
    allt = v['txt']
    c = cpus(cpu_t) or cpus(allt)
    gens = sorted(set(str(intel_gen(x)) for x in c if intel_gen(x)))
    ig_gen = None
    for p, g in GEN_RX:
        if re.search(p, gpu_t or allt):
            ig_gen = g; break
    # Dell's own words win: "8th Generation Intel Core i5/i7" in the processor table (2026-12-24 fix)
    wg = sorted({int(x) for x in re.findall(r'(\d{1,2})(?:st|nd|rd|th)\s+Gen(?:eration)?\s+(?:Intel\s+)?Core', cpu_t or allt, re.I)})
    if wg and not gens:
        gens = [str(x) for x in wg]; ig_gen = min(wg)
    res[code] = dict(doc=v['doc'], cpus=c, gens=gens, ig_gen=ig_gen, gen_words=wg, mem=memory(mem_t), sto=storage(sto_t),
                     gpus=gpus(gpu_t), igpu=re.findall(r'(Intel (?:Iris Xe|Iris Plus|UHD|HD|Arc)[ \w]*?Graphics(?: \d{3,4})?|AMD Radeon(?: \w+)? Graphics|Radeon Vega \d+|Intel Graphics|Qualcomm Adreno)', gpu_t)[:3],
                     disp=display(dis_t), pwr=power(pw_t, port_t), bat=battery(bat_t or allt),
                     has=dict(cpu=bool(cpu_t), mem=bool(mem_t), sto=bool(sto_t), gpu=bool(gpu_t), dis=bool(dis_t), pw=bool(pw_t), bat=bool(bat_t)))
    for g in res[code]['gpus']:
        res[code].setdefault('vram', {})[g] = vram_near(gpu_t, g)

json.dump(res, open('parsed_html2.json', 'w'), indent=1)
print(len(res))
