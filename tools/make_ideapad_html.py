#!/usr/bin/env python3
"""Generate ideapad.html (Lenovo consumer + small business) from precision.html (same renderer: GPU + screen rows, filters, report view).

Chain: getac.html --make_precision_html.py--> precision.html --this script--> ideapad.html
Re-run after a renderer fix in getac.html:
    python3 tools/make_precision_html.py && python3 tools/make_inspiron_html.py && python3 tools/make_ideapad_html.py
"""
import re, sys, pathlib

root = pathlib.Path(__file__).resolve().parent.parent
out = (root / 'precision.html').read_text(encoding='utf-8')

def sub(old, new, count=1):
    global out
    if out.count(old) == 0:
        sys.exit('pattern not found: ' + old[:90])
    out = out.replace(old, new) if count == 0 else out.replace(old, new, count)

def rsub(pat, new):
    global out
    out2, n = re.subn(pat, lambda m: new, out, count=1, flags=re.S)
    if n == 0:
        sys.exit('regex not found: ' + pat[:90])
    out = out2

sub('<title>Dell Precision Timeline — RAM, GPU, Screens & Storage Reference</title>',
    '<title>Lenovo IdeaPad · Yoga · Legion · ThinkBook · V Timeline — RAM, Storage, GPU & Screens</title>')
sub('--accent:#4ea1ff', '--accent:#ef6a5a')
sub('<h1>Dell Precision <small>· mobile workstations · RAM, GPU, screens &amp; storage by year</small></h1>',
    '<h1>Lenovo consumer <small>· IdeaPad · Flex · Yoga · Legion / LOQ · ThinkBook · V-series · RAM, storage, GPU &amp; screens by year</small></h1>')
sub('placeholder="Model or GPU, e.g. 7540 / rtx a2000"', 'placeholder="Model, e.g. 15IIL05 / Yoga 7 / mx350"')
rsub(r'<div class="laddercap">tabs = product line.*?</div>',
     '<div class="laddercap">tabs = product line · <span style="text-transform:none;letter-spacing:0">Lenovo code: 15 = size · IIL / ALC… = CPU platform (I = Intel, A = AMD) · last digits = generation (05 = 2020, 6 = 2021, 7 = 2022, 8 = 2023, 9 = 2024, 10 = 2025) · blank = not verified, never a guess</span></div>')
rsub(r'<footer>Dell Precision mobile workstations.*?</footer>',
     '<footer>Lenovo consumer &amp; small-business laptops ~2015 → 2025: IdeaPad, Flex and other 2-in-1s, Yoga (incl. the US “Slim” names), Legion / LOQ / IdeaPad Gaming, ThinkBook and the V-series. '
     'Specs from Lenovo’s own PSREF platform-specification sheets (psref.lenovo.com), read Dec 2026 — the link on every panel opens the sheet. '
     'CPU versions of the same line and generation share one chip when RAM and storage layout match (15IIL05 / 15ARE05…); each code is searchable. '
     '<b>RAM “as sold”</b> = biggest factory configuration Lenovo lists, not a tested ceiling. '
     'Not included: Chromebooks, education-only models (100e / 300e / 500w / 14w…), 2026 models, handhelds and tablets.</footer>')

sub('// ===== Data lives in precision.csv', '// ===== Data lives in ideapad.csv')
sub("const ALL=await loadCSV('precision.csv');", "const ALL=await loadCSV('ideapad.csv');")
YO = {str(y): o for y, o in [(2015, 'Windows 10'), (2016, 'Windows 10'), (2017, 'Windows 10'), (2018, 'Windows 10'), (2019, 'Windows 10'),
                             (2020, 'Windows 10'), (2021, 'Windows 10 / 11'), (2022, 'Windows 11'), (2023, 'Windows 11'), (2024, 'Windows 11'),
                             (2025, 'Windows 11')]}
rsub(r'const YEAROS=\{.*?\};', 'const YEAROS=' + str(YO).replace("'", '"') + ';')
meta = '''const META={
"I": {
"label": "IdeaPad",
"note": "The volume Lenovo consumer line: IdeaPad 1 / 3 / 5 / Slim / Pro, and before 2020 the 100–700 numbers and S145 / S340 / S540 / L340. Budget years mix 4–8 GB onboard with one SODIMM slot; from 2022–23 the IdeaPad 1 (AMD Mendocino) and Slim 3 / Slim 5 are often fully soldered — check the 🔒. Many 05–7 generation units have a 2.5″ bay only when they carry the small battery."
},
"F": {
"label": "Flex · 2-in-1",
"note": "Convertibles and detachables sold under the IdeaPad / Flex names: Flex 3 → Flex 7, C340, IdeaPad 5 2-in-1, Duet, D330. Flex 5 onward is soldered RAM. In Europe the same Flex machines were often sold as IdeaPad C340 or Yoga 5x0."
},
"Y": {
"label": "Yoga · Slim",
"note": "The premium line: Yoga convertibles (510 → 9), Yoga Slim / Pro clamshells, Yoga Book, and the US-market “Lenovo Slim 7 / 9 / Pro” twins. Almost everything from 2018 on is soldered RAM with one M.2 slot."
},
"G": {
"label": "Legion · LOQ · Gaming",
"note": "Gaming machines: IdeaPad Y700 / Y900, Legion Y-numbers, Legion 5 / 7 / 9 / Pro / Slim, LOQ and IdeaPad Gaming 3. Mostly 2× SODIMM and two M.2 slots (the Slim models are the exceptions). Code endings: H = higher-power GPU version, g / A / E / R = GPU or CPU variants."
},
"T": {
"label": "ThinkBook",
"note": "Small-business line between IdeaPad and ThinkPad, 2019 →. ThinkBook 14 / 15 / 16 usually keep a SODIMM slot (or two); 13s / 13x / 14s / Plus / “+” models are soldered. Nearly all charge over USB-C."
},
"V": {
"label": "V-series",
"note": "Lenovo's budget business line (V110 → V15 G6, plus K14 / S14 / BS145 sold in some markets) — close to an IdeaPad 1 / 3 inside, plainer outside. Common in bulk lots."
}
};'''
rsub(r'const META=\{.*?\n\};', meta)
sub('let curSeries=dq?"ALL":"W"', 'let curSeries=dq?"ALL":"I"')
rsub(r'const order=\[.*?\];\nconst TIER=\{.*?\};\nconst POS =\{.*?\};',
     'const order=["I", "F", "Y", "G", "T", "V"];\nconst TIER={"I": "Ⓘ", "F": "⟲", "Y": "Ⓨ", "G": "🎮", "T": "Ⓣ", "V": "Ⓥ"};\n'
     'const POS ={"I": "Mainstream consumer — the most common in lots", "F": "Budget and mid-range convertibles", "Y": "Premium convertibles and thin-and-lights", '
     '"G": "Gaming — discrete GPU, big charger", "T": "Small business, sleeker than V", "V": "Budget business"};')
sub("return 'https://www.dell.com/support/search/en-us#q='+encodeURIComponent('Precision '+nm)",
    "return 'https://duckduckgo.com/?q='+encodeURIComponent('Lenovo '+nm+' PSREF specifications')")
sub("const q=encodeURIComponent('Dell Precision '+nm+' laptop');", "const q=encodeURIComponent('Lenovo '+nm+' laptop');")
sub("' · Dell Precision '+SERIES[sk].label+", "' · Lenovo '+SERIES[sk].label+")
sub("(d.url?'Dell support page (manuals, specs, drivers):':'Search Dell support'", "(d.url?'Official Lenovo spec sheet (PSREF):':'Look up on Lenovo PSREF'")
sub("brandLabel:'Dell Precision'", "brandLabel:'Lenovo IdeaPad / Yoga / Legion'")
sub("const PWRFAMS=[[/7\\.4mm barrel/i,'7.4mm barrel'],[/4\\.5mm small barrel/i,'Dell 4.5mm small barrel'],[/legacy dell barrel/i,'legacy Dell barrel'],[/usb-c/i,'USB-C']];",
    "const PWRFAMS=[[/4\\.0mm round tip/i,'Lenovo 4.0mm round tip'],[/slim tip/i,'slim tip'],[/usb-c/i,'USB-C']];")
sub("const M=[[/7\\.4mm barrel/i,'img/chg-dell74.svg'],[/legacy dell barrel/i,'img/chg-legacy-barrel.svg'],[/usb-c/i,'img/chg-usbc.svg']];",
    "const M=[[/slim tip/i,'img/chg-tp-slim.svg'],[/4\\.0mm round tip/i,''],[/usb-c/i,'img/chg-usbc.svg']];")
sub("const hit=M.find(p=>p[0].test(sh0));if(!hit)return DEEP(s);", "const hit=M.find(p=>p[0].test(sh0));if(!hit||!hit[1])return DEEP(s);")
sub("lr.innerHTML='<td colspan=\"'+span+'\">▲ 2018+ (8th gen Core / Xeon E-2100) Windows 11 eligible · ▼ 2017 and older not eligible (7th gen / Xeon E3 v6 are off Microsoft\\'s list)</td>';",
    "lr.innerHTML='<td colspan=\"'+span+'\">▲ 2018+ mostly Windows 11 eligible (8th gen Core / Ryzen 2000 and newer) · 2017–2019 mixed — check the CPU · ▼ older not eligible</td>';")
# merged chips carry per-version facts as "15IIL05: … ‖ 15ARE05: …" — show one version per line in the panel
sub("function select(d,el,sk){", "const BYV=s=>String(s||'').replace(/ ‖ | by version: /g,'<br>').replace(/(^|<br>)([A-Za-z0-9 ,\\-\\/]{2,60}): /g,'$1<b>$2</b>: ');\nfunction select(d,el,sk){")
sub("'+d.cpu+'</div></div>'", "'+BYV(d.cpu)+'</div></div>'")
sub("<div class=\"v\">'+d.ram+'<br>'", "<div class=\"v\">'+BYV(d.ram)+'<br>'")
sub("DEEP(d.gpu+", "DEEP(BYV(d.gpu)+")
sub("DEEP(d.scr+", "DEEP(BYV(d.scr)+")
sub("DEEP(d.bat_note)", "DEEP(BYV(d.bat_note))")
sub("CHG(d.pwr)", "CHG(BYV(d.pwr))")
sub("▣ = removable graphics card (MXM / Dell module) · 🔒 = soldered RAM · grey = not verified yet", "🔒 = soldered RAM · grey = not verified yet")
sub('try "rtx a2000", "mxm", "uma-only", "uhd", "oled", "touch"', 'try "mx350", "rtx 3060", "uma-only", "oled", "touch"')
out = out.replace('💰 eBay sold (mid-2026)*', '💰 eBay sold (Dec 2026)*')
for l in out.splitlines():
    if re.search(r'Precision|Dell|Inspiron|Latitude', l):
        print('NOTE still mentions Dell:', l.strip()[:170])
(root / 'ideapad.html').write_text(out, encoding='utf-8', newline='\n')
print('wrote ideapad.html', len(out))
