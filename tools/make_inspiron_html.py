#!/usr/bin/env python3
"""Generate inspiron.html from precision.html (same renderer: GPU + screen rows, filters, report view).

Chain: getac.html --make_precision_html.py--> precision.html --this script--> inspiron.html
Re-run both after a renderer fix in getac.html:
    python3 tools/make_precision_html.py && python3 tools/make_inspiron_html.py
"""
import re, sys, pathlib

root = pathlib.Path(__file__).resolve().parent.parent
out = (root / 'precision.html').read_text(encoding='utf-8')

def sub(old, new, count=1):
    global out
    n = out.count(old)
    if n == 0:
        sys.exit('pattern not found: ' + old[:90])
    out = out.replace(old, new) if count == 0 else out.replace(old, new, count)

def rsub(pat, new):
    global out
    out2, n = re.subn(pat, lambda m: new, out, count=1, flags=re.S)
    if n == 0:
        sys.exit('regex not found: ' + pat[:90])
    out = out2

sub('<title>Dell Precision Timeline — RAM, GPU, Screens & Storage Reference</title>',
    '<title>Dell Inspiron · Vostro · Dell 14/16 Timeline — RAM, Storage, GPU & Screens</title>')
sub('--accent:#4ea1ff', '--accent:#3cc6c2')
sub('<h1>Dell Precision <small>· mobile workstations · RAM, GPU, screens &amp; storage by year</small></h1>',
    '<h1>Dell Inspiron <small>· + Vostro · + 2025 Dell 14/15/16 · RAM, storage, GPU &amp; screens by year</small></h1>')
sub('placeholder="Model or GPU, e.g. 7540 / rtx a2000"', 'placeholder="Model, e.g. 3511 / 5570 / mx550"')
rsub(r'<div class="laddercap">tabs = product line.*?</div>',
     '<div class="laddercap">tabs = product line · <span style="text-transform:none;letter-spacing:0">grey chip = specs not harvested yet (listed so search finds it) · blank = not verified, never a guess</span></div>')
rsub(r'<footer>Dell Precision mobile workstations.*?</footer>',
     '<footer>Dell consumer &amp; small-business laptops ~2010 → 2026: Inspiron (3000 budget / 5000 mainstream / 7000 premium + Plus + Gaming / 2-in-1), '
     'Vostro (small-business twins of the Inspiron chassis) and the 2025–26 consumer “Dell 14 / 15 / 16 / Plus / S” rename. '
     'Specs from Dell’s own Setup &amp; Specifications / Owner’s Manual pages on dell.com/support — each panel row says which document. '
     'Siblings that share a chassis and the same memory/storage layout (Intel / AMD / Celeron versions, e.g. 3520 / 3525) share one chip; the other numbers are searchable. '
     '<b>Grey chips</b> are not harvested yet — the next pass fills them from Dell’s manuals. <b>Prices</b> = real eBay sold IQR (Dec 2026, US, used/refurb single units, excl. shipping) on 108 chips; n &lt; 5 left blank.</footer>')

sub('// ===== Data lives in precision.csv', '// ===== Data lives in inspiron.csv')
sub("const ALL=await loadCSV('precision.csv');", "const ALL=await loadCSV('inspiron.csv');")
YO = {str(y): o for y, o in [(2010, 'Windows 7'), (2011, 'Windows 7'), (2012, 'Windows 7 / 8'), (2013, 'Windows 8 / 8.1'), (2014, 'Windows 8.1'),
                             (2015, 'Windows 8.1 / 10'), (2016, 'Windows 10'), (2017, 'Windows 10'), (2018, 'Windows 10'), (2019, 'Windows 10'),
                             (2020, 'Windows 10'), (2021, 'Windows 10 / 11'), (2022, 'Windows 11'), (2023, 'Windows 11'), (2024, 'Windows 11'),
                             (2025, 'Windows 11'), (2026, 'Windows 11')]}
rsub(r'const YEAROS=\{.*?\};', 'const YEAROS=' + str(YO).replace("'", '"') + ';')
meta = '''const META={
"B": {
"label": "3000 · budget",
"note": "The cheapest Inspiron line: 11″ 3000 (3152 → 3195), 14″ 34xx, 15″ 35xx and 17″ 37xx, plus the older N4010 / N5010 / N7010 / N4050 / N5050 / 1464 / 1564 / 1764 / M-series AMD of 2010–2011. Mostly socketed RAM, 2.5″ bay on many years, 4.5 mm barrel or USB-C."
},
"M": {
"label": "5000 · mainstream",
"note": "The volume Inspiron line: 14R / 15R / 17R (2010–2013), then 54xx / 55xx / 57xx (2014–2020), 13″ 53xx, 16″ 56xx (2022+). Many 2020+ models have soldered LPDDR — check the 🔒."
},
"P": {
"label": "7000 · premium / Plus / Gaming",
"note": "The top Inspiron line: 7xxx thin-and-lights, 14 / 16 Plus (H-series CPUs, RTX options), the 7466 / 7467 / 7566 / 7567 / 7577 Gaming models, and the older 14z / 15z / 13z / 14R SE / 15R SE / 17R SE."
},
"C": {
"label": "2-in-1",
"note": "Every Inspiron 2-in-1 convertible (11″ 3000 → 16″ 7000). Pen and touch standard; RAM is often soldered from 2019 on."
},
"V": {
"label": "Vostro",
"note": "Dell's small-business line — usually the same chassis as an Inspiron of the same number (Vostro 3510 ≈ Inspiron 3510), with business software and warranty options. 2010–2012 Vostro 1x40/1x50, 2420/2520, 3x50/3x60, V13/V130/V131 are listed too."
},
"D": {
"label": "Dell 14 / 15 / 16 (2025+)",
"note": "The 2025 rename that replaced Inspiron: Dell 14 / 15 / 16 (DC… = 2025, D… = 2026), Dell 14 / 16 Plus (DB…) incl. 2-in-1, and Dell 14S / 16S (DS…). The model code's 3rd–4th digits are Dell's model year (DC15250 → 2025)."
}
};'''
rsub(r'const META=\{.*?\n\};', meta)
sub('let curSeries=dq?"ALL":"W"', 'let curSeries=dq?"ALL":"M"')
rsub(r'const order=\[.*?\];\nconst TIER=\{.*?\};\nconst POS =\{.*?\};',
     'const order=["B", "M", "P", "C", "V", "D"];\nconst TIER={"B": "③", "M": "⑤", "P": "⑦", "C": "⟲", "V": "Ⓥ", "D": "Ⓓ"};\n'
     'const POS ={"B": "Budget Inspiron — cheapest, most common in lots", "M": "Mainstream Inspiron — the volume seller", "P": "Premium Inspiron / Plus / Gaming", '
     '"C": "Convertible 2-in-1s", "V": "Small-business Vostro (Inspiron twins)", "D": "2025+ Dell 14 / 15 / 16 consumer laptops"};')
sub("return 'https://www.dell.com/support/search/en-us#q='+encodeURIComponent('Precision '+nm)",
    "return 'https://www.dell.com/support/search/en-us#q='+encodeURIComponent(nm)")
sub("const q=encodeURIComponent('Dell Precision '+nm+' laptop');", "const q=encodeURIComponent('Dell '+nm+' laptop');")
sub("' · Dell Precision '+SERIES[sk].label+", "' · '+(SERIES[sk].label.startsWith('Dell')?'':'Dell ')+SERIES[sk].label+")
sub("brandLabel:'Dell Precision'", "brandLabel:'Dell Inspiron / Vostro'")
# 4.5 mm plug thumbnail (Dell small barrel) — same image the Latitude page uses for USB-C/7.4mm; 4.5mm has none yet, so text only.
sub("const PWRFAMS=[[/7\\.4mm barrel/i,'7.4mm barrel'],[/4\\.5mm small barrel/i,'Dell 4.5mm small barrel'],[/legacy dell barrel/i,'legacy Dell barrel'],[/usb-c/i,'USB-C']];",
    "const PWRFAMS=[[/7\\.4mm barrel/i,'7.4mm barrel'],[/4\\.5mm small barrel/i,'Dell 4.5mm small barrel'],[/legacy dell barrel/i,'legacy Dell barrel'],[/usb-c/i,'USB-C']];")
sub("lr.innerHTML='<td colspan=\"'+span+'\">▲ 2018+ (8th gen Core / Xeon E-2100) Windows 11 eligible · ▼ 2017 and older not eligible (7th gen / Xeon E3 v6 are off Microsoft\\'s list)</td>';",
    "lr.innerHTML='<td colspan=\"'+span+'\">▲ 2018+ mostly Windows 11 eligible (8th gen Core / Ryzen 2000 and newer) · 2017–2019 mixed — check the CPU · ▼ older not eligible</td>';")
# the cross-page battery link block is Latitude/Precision specific — harmless here (no bat_fam rows), keep.
left = [l for l in out.splitlines() if re.search(r'Precision', l) and 'Latitude and Precision' not in l]
if left:
    print('NOTE lines still mentioning Precision:', *[l.strip()[:120] for l in left[:6]], sep='\n  ')
out = out.replace('💰 eBay sold (mid-2026)*', '💰 eBay sold (Dec 2026)*')
(root / 'inspiron.html').write_text(out, encoding='utf-8', newline='\n')
print('wrote inspiron.html', len(out))
