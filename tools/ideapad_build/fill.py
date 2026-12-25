"""A few PSREF sheets have empty tables (CPU, battery, screen…). Fill those facts from the same product's “Models” tab.
The tab loads in pages, so the list is what Lenovo's first models show — said so in the note."""
import re
def fill_facts(d, o):
    g = lambda k: [x.replace('®', '').replace('™', '').replace('\xa0', ' ') for x in o.get(k, [])]
    done = []
    def put(f, v):
        if v and not d.get(f): d[f] = v; done.append(f)
    cp = []
    for x in g('Processor'):
        c = re.sub(r'\s*\(.*', '', x).replace('1x ', '').strip()
        if c and c not in cp: cp.append(c)
    put('cpu', cp)
    G = []
    for x in g('Graphics'):
        for part in re.split(r'\s*\+\s*(?=NVIDIA|AMD)|; ', x):
            v = re.search(r'(\d+) ?GB', part); disc = bool(v) or bool(re.search(r'GeForce', part))
            n = re.sub(r'\b(Integrated|Discrete)\b|\d+ ?GB.*|,.*', '', part).strip()
            t = (n, 'Discrete' if disc else 'Integrated', f'{v[1]} GB' if v else 'Shared')
            if n and t not in G: G.append(t)
    put('gpu', G)
    put('bat', g('Battery')); put('pwr', [x.replace('Slim Tip', 'slim tip').replace('Round Tip', 'round tip') for x in g('Power Adapter') if 'None' not in x])
    M = g('Memory')
    put('mtype', [m[0] for x in M for m in [re.search(r'LPDDR\dx?-\d+|DDR\d-\d+', x)] if m])
    put('sto', [('M.2 ' + (re.search(r'22\d\d', x) or [''])[0] + ' SSD', 'PCIe NVMe', '') if 'NVMe' in x else ('Flash', 'eMMC', '') if 'eMMC' in x else ('2.5" SATA HDD', 'SATA 6Gb/s', '')
                for x in g('Storage') if x not in ('None', '-')])
    tot = [sum(int(n or 1) * int(q) for n, q in re.findall(r'(?:(\d)x )?(\d+) ?GB', x)) for x in M]
    put('max', [f'Up to {max(tot)}GB offering'] if any(tot) else [])
    T = g('Touchscreen'); ts = any('touch' in x.lower() for x in T); mixed = ts and 'None' in T
    D = []
    for x in g('Display'):
        r = re.search(r'\d{4} ?x ?\d{3,4}', x); s = re.search(r'(\d\d(?:\.\d)?)["″]', x)
        if r: D.append((s[1] + '"' if s else '', r[0], 'touch' if (ts and not mixed) or re.search(r'(?<!non-)touch', x, re.I) else 'None', 'OLED' if 'OLED' in x else '',
                        ' '.join(re.findall(r'\d{3,4} ?nits', x)), ' '.join(re.findall(r'\d+ ?Hz', x))))
    if mixed and D: D.append((D[0][0], D[0][1], 'touch', '', '', ''))
    put('disp', D)
    if done: d['filled'] = done
