#!/usr/bin/env python3
"""parsed.json + mt.json in the current folder (written by run.py) -> ideapad.csv  (one chip per model line + generation; Intel/AMD twins merged when RAM + storage layout match)"""
import json,re,csv,collections,sys
from names import info,INTEL
READ='2026-12-25'
P=json.load(open('parsed.json'))
OVR={ # read by eye from the PSREF sheet where the layout defeats the parser
 'ideapad_110_15_110_Touch_15':{'max':['Up to 8GB'],'slots':['Memory soldered to systemboard, no slots','One SO-DIMM slot'],'mtype':['DDR3L-1600','DDR4-1866','DDR4-2133'],'_onb':[],'optonb':False},
 'ideapad_C340_14IWL':{'bat':['Integrated Li-Polymer 45Wh battery'],'pwr':['45W 65W round tip AC adapter']},
}
for k in P:
    P[k].update(OVR.get(k.split('/')[-1],{}))
import pathlib
HDR=open(pathlib.Path(__file__).resolve().parents[2]/'inspiron.csv',encoding='utf-8').readline().strip().split(',')
RESN={'1366x768':'HD','1600x900':'HD+','1920x1080':'FHD','1920x1200':'WUXGA','2160x1440':'2K','2240x1400':'2.2K','2560x1440':'QHD','2560x1600':'2.5K','2880x1620':'2.8K','2880x1800':'2.8K','2880x1920':'2.8K','2944x1840':'2.9K','3000x2000':'3K','3072x1920':'3K','3200x1800':'QHD+','3200x2000':'3.2K','3840x2160':'UHD','3840x2400':'UHD+','1280x800':'WXGA'}
warn=[]
def cpuname(c):
    c=re.sub(r'\b(Intel|AMD|Qualcomm|Processor|processor|Mobile)\b','',c); c=re.sub(r'\bCore (i\d|m\d)','\\1',c)
    return re.sub(r'\s+',' ',c).strip(' ,')
def w11cpu(c):
    if re.search(r'\bi[3579]-(1[0-4]\d{2,3}|[89]\d{3})',c): return 1
    if re.search(r'\bi[3579]-[2-7]\d{3}',c): return 0
    if re.search(r'\bm3-8|Pentium Gold (44[012]7|54|65|64|75|85)|Pentium Gold 4425|Celeron (3867|42|43|52|53|59|63|73|N4|N5|N6|J4)|Celeron 6|Celeron 7|Celeron 5|Pentium (Silver )?N[56]|Core Ultra|Core [3579] |N[125]\d\d\b|i3-N3|U300|Snapdragon (850|8c|7c|X|8cx)|SQ|Intel U',c): return 1
    if re.search(r'\bm[3579]-[67]|\bM-5|Pentium (Gold )?4415|Pentium (4405|3|N3|N4)|Celeron (3[2-9]|N[23])|Atom|^Z\d{4}|x[57]-|E[12]-|\bA\d+-|A(4|6|8|9|10|12) |FX|Snapdragon 835',c): return 0
    if re.search(r'Ryzen [357] [3-4]0$|Ryzen (AI|Z)|Ryzen [3579] (PRO )?[2-9]\d{3}|Ryzen [3579] (PRO )?[12]\d\d\b|Athlon|\b30[125]\d[eU]|AMD 3|^30\d\d',c): return 1
    return None
def rng(ns,u=''):
    ns=sorted(set(ns)); return '' if not ns else f'{ns[0]:g}{u}' if len(ns)==1 else f'{ns[0]:g}–{ns[-1]:g}{u}'
def ordered(a): return list(dict.fromkeys(a))
def fact(k,p):
    I=info(p['name']); r={h:'' for h in HDR}; n=I['n']
    r.update(brand='ideapad',series=I['tab'],year=str(I['year'] or ''),url='https://psref.lenovo.com'+k)
    # size: from the panel table
    sz=[]
    for d in p['disp']:
        m=re.match(r'(?:2 ?x ?)?(\d\d?(?:\.\d+)?)',d[0])
        if m: sz.append(m[1].replace('.0',''))
    sz=ordered(sz)
    if not sz and I['size']: sz=[{'11':'11.6','13':'13.3','15':'15.6','17':'17.3'}.get(I['size'],I['size'])]; 
    r['size']='/'.join(sz[:2])+'″' if sz else ''
    # cpu
    cp=ordered(cpuname(c) for c in p['cpu']); r['cpu']=' · '.join(cp)
    if not cp and p['fam']: r['cpu']=p['fam'].replace(' Processor','')+' (exact CPU list not on Lenovo’s sheet)'
    cw=[c for c in cp if 'Snapdragon 8+' not in c]   # the Android tablet half of the ThinkBook Plus G5
    ws=[w11cpu(c) for c in cw]
    for c,w in zip(cw,ws):
        if w is None: warn.append(f'w11? {c} [{n}]')
    if cp and None not in ws and len(set(ws))==1: r['w11']=str(ws[0])
    if not cp and re.search(r'1[0-4]th Gen|8th Gen|Ultra|7000 Series|Ryzen AI|300 Series',p['fam']): r['w11']='1'
    if r['w11']=='1' and I['year'] and I['year']<=2016: r['w11']=''; warn.append('w11 old '+n)
    mixed=len(set(ws))>1 and None not in ws
    # memory
    mt=ordered(re.search(r'(LPDDR\dx?|DDR\dL?)(?:[- ]?(\d{4}))?',x,re.I)[0].replace('X','x') for x in p['mtype'] if re.search(r'DDR\d',x))
    if not mt: warn.append('no memtype '+n+' '+str(p['mtype']))
    gens=sorted({'ddr'+re.search(r'DDR(\d)',x)[1] for x in mt}); r['gen']='/'.join(gens) or 'unk'
    sl=' | '.join(p['slots'])
    both=bool(re.search(r'(memory soldered[^|]*(?:one|1)[^|]*(slot|socket))',sl,re.I) and re.search(r'soldered[^|]*(?:one|1x?|a) [^|]*(?:SO-?DIMM|DDR)[^|]*(slot|socket)',sl,re.I))
    none=bool(re.search(r'no slots?|not upgrad',sl,re.I))
    parts=[x for x in p['slots'] if not re.search('soldered',x,re.I)]
    num={'one':1,'two':2,'four':4,'1':1,'2':2,'4':4}
    pure=ordered(num[m[1].lower()] for x in parts for m in [re.search(r'\b(one|two|four|1|2|4)\b[^|]*(slot|socket)',x,re.I)] if m)
    onb=sorted({int(x) for l in p['max'] for x in re.findall(r'(\d+) ?GB (?:memory )?(?:soldered|onboard|on board|on-board)',l)}|set(p.get('_onb') or []))
    ty=' or '.join(mt)
    obt=('/'.join(map(str,onb))+' GB onboard') if onb else 'onboard'
    if both and p.get('optonb') and not pure and not none: r['slots']='1× SODIMM + optional onboard'; r['ram']=f'{ty} · SODIMM, '+(f'plus {"/".join(map(str,onb))} GB onboard on some versions' if onb else 'plus onboard RAM on some versions')
    elif both and not pure and not none: r['slots']='onboard + 1× SODIMM'; r['ram']=f'{ty} · {obt} + SODIMM'
    elif none and not both and not pure: r['slots']='soldered, no slots'; r['sold']='1'; r['ram']=f'{ty} soldered'+(f' · {"/".join(map(str,onb))} GB' if onb else '')
    elif pure and not both and not none: r['slots']='/'.join(f'{x}×' for x in pure)+' SODIMM'; r['ram']=ty+' SODIMM'
    elif both and (pure or none): r['slots']='onboard + 1× SODIMM ('+('some versions: SODIMM only' if pure else 'some versions: no slot')+' — by CPU)'; r['ram']=f'{ty} · {obt} + SODIMM'
    elif pure and none: r['slots']='by version: soldered or 1× SODIMM'; r['ram']=f'{ty} · soldered or SODIMM, by version'
    else: r['slots']='not stated'; r['ram']=ty; warn.append('slots? '+n+' '+sl)
    tot=[int(x) for l in p['max'] for x in re.findall(r'(?:^|[Uu]p to |: )(\d+) ?GB',l)]
    r['_max']=max(tot) if tot else 0
    r['_off']=bool(re.search('offering',' '.join(p['max']))) and r['sold']!='1'
    if not tot: warn.append('max? '+n+' '+str(p['max']))
    # storage
    A=p['ssup']; T=p['sto']; alltxt=' | '.join(A+[' '.join(t) for t in T])
    r['st_25sata']='1' if re.search(r'2\.5"|2\.5″|2\.5-inch|HDD',alltxt) else ''
    r['st_m2nvme']='1' if re.search(r'NVMe|M\.2[^|]*PCIe|PCIe[^|]*M\.2',alltxt) else ''
    r['st_m2sata']='1' if any('M.2' in t[0]+t[1] and 'SATA' in t[1] and 'PCIe' not in t[1] for t in T) else ''
    r['st_emmc']='1' if 'eMMC' in alltxt else ''
    ufs='UFS' in alltxt
    lens=sorted(set(re.findall(r'\b(2230|2242|2260|2280)\b',alltxt)))
    if lens in(['2242'],['2230'],['2230','2242']): r['st_m2len']=lens[-1]
    tag=[]
    if r['st_emmc']: tag.append('eMMC')
    if ufs: tag.append('UFS')
    if r['st_25sata'] or r['st_m2sata']: tag.append('SATA')
    if r['st_m2nvme']: tag.append('NVMe')
    r['tag']='/'.join(tag) or '?'
    if not tag: warn.append('storage? '+n+' '+alltxt[:200])
    N=[]
    if len(lens)>1: N.append('M.2 '+'/'.join(lens))
    # 2.5" bay only with the small battery
    S=[x[5:] for x in A if x.startswith('SLOT ')] or A
    byb=[(re.search(r'(\d+)Wh',x),bool(re.search(r'2\.5',x))) for x in S if re.search(r'\d+Wh battery:',x)]
    y=sorted({int(m[1]) for m,b in byb if m and b}); q=sorted({int(m[1]) for m,b in byb if m and not b})
    if y and q: N.append(f'2.5″ bay only with the small {rng(y)} Wh battery (the {rng(q)} Wh version has no bay)')
    two=bool(re.search(r'[Tt]wo M\.2|2x M\.2',alltxt)); three=bool(re.search(r'[Tt]hree M\.2|3x M\.2',alltxt)); four='Four M.2' in alltxt
    mode='Dual SSD mode' in alltxt
    if mode: N.append('either 2.5″ + M.2, or 2× M.2 (no bay) — by version')
    elif four: N.append('4× M.2 slots')
    elif three: N.append('up to 3× M.2')
    elif two: N.append('2× M.2 slots')
    pg=ordered(re.findall(r'PCIe (?:Gen ?)?(\d)(?:\.0)?',' '.join(S)))
    if pg: N.append('PCIe '+'/'.join(x+'.0' for x in sorted(pg)))
    if 'Optane' in alltxt: N.append('Optane option')
    if r['st_emmc']: N.append('eMMC versions exist')
    if ufs: N.append('UFS versions exist')
    if r.get('st_m2len')=='2242': N.append('M.2 2242 (short) only')
    if any('DVD' in o or 'Blu' in o for o in p['opt']): N.append('DVD drive option')
    if any(t[1]=='?' and 'M.2' in t[0] for t in T) and not r['st_m2nvme'] and not r['st_m2sata']: N.append('has an M.2 slot — Lenovo’s sheet does not say SATA or NVMe')
    r['st_note']=' · '.join(N)
    r['_m2']=3 if three else 2 if (two or mode) else 1
    # gpu
    ig=ordered(re.sub(r'\b(Graphics|GPU)$','',re.sub(r'\bAMD (?=Radeon)','',g[0])).strip() for g in p['gpu'] if g[1]!='Discrete') or ordered(x for x in p['igpu'] if x and x!='-')
    dg=[]
    for g in p['gpu']:
        if g[1]=='Discrete':
            a=re.sub(r'\b(NVIDIA|AMD|Laptop GPU|Graphics|with Max-Q Design)\b','',g[0]); a=re.sub(r'\s+',' ',a).strip(' ,')
            v=re.search(r'(\d+(?:/\d+)*) ?GB',g[2]); dg.append(a+(f' {v[1]} GB' if v else ''))
    dg=ordered(dg); it=', '.join(ig)
    if dg: r['gpu']=(it+' (UMA) · ' if it else '')+' · '.join(dg)
    elif it: r['gpu']='UMA only — '+it
    # screen
    rs=[];nits=[];hz=[];touch=oled=non=False
    for d in p['disp']:
        m=re.search(r'(\d{3,4}) ?x ?(\d{3,4})',d[1])
        if m:
            k2=f'{m[1]}x{m[2]}'; rs.append((RESN.get(k2,'')+' '+k2.replace('x','×')).strip())
        if re.search('touch',d[2],re.I) and not re.search('non',d[2],re.I): touch=True
        else: non=True
        if 'OLED' in d[3]: oled=True
        nits+= [int(x) for x in re.findall(r'(\d{3,4}) ?nit',d[4])]
        hz+= [int(x) for x in re.findall(r'(\d{2,3}) ?Hz',d[5]+' '+d[3]+' '+d[1])]
    if rs:
        e=[]
        if touch: e.append('touch option' if non else 'touch')
        if oled: e.append('OLED' if all('OLED' in d[3] for d in p['disp']) else 'OLED option')
        if nits: e.append(rng(nits)+' nits')
        h=sorted({x for x in hz if x>60})
        if h: e.append('/'.join(map(str,h))+' Hz option' if (60 in hz or len(hz)<len(p['disp'])) else '/'.join(map(str,h))+' Hz')
        r['scr']=(r['size']+' '+' · '.join(ordered(rs))+(' · '+', '.join(e) if e else ''))
    else: warn.append('scr? '+n)
    # battery
    wh=ordered(float(x) for l in p['bat'] for x in re.findall(r'(\d+(?:\.\d+)?) ?Wh',l))
    if wh:
        r['bat']='removable' if re.search('removable|front battery|rear battery',' '.join(p['bat']),re.I) and not re.search('Integrated',' '.join(p['bat'])) else 'internal'
        r['bat_note']=' or '.join(f'{x:g} Wh' for x in sorted(wh))
        if re.search('UltraBay',' '.join(p['bat']),re.I): r['bat_note']+=' · optional second battery in the DVD bay (UltraBay)'
    # charger
    plug=collections.OrderedDict()
    for l in p['pwr']:
        w=[int(x) for x in re.findall(r'(\d+) ?W\b',l)]
        if not w: continue
        t='usb' if re.search(r'USB-?C|USB Type-?C|Type-C',l) else 'slim' if 'slim tip' in l else 'round' if 'round tip' in l else 'q'
        plug.setdefault(t,[]).extend(w)
    pd=any(re.search(r'(USB-?C|Type-?C|Thunderbolt|USB4)[^|]*(Power Delivery|\bPD\b|charging)',x) for x in p['ports'])
    NM={'round':'Lenovo 4.0mm round tip','slim':'slim tip (rectangular)','usb':'USB-C PD','q':'?'}
    if plug:
        bits=[(f'{NM[t]} · {rng(w,"W")}' if t!='q' else f'{rng(w,"W")} adapter') for t,w in plug.items()]
        s=' or '.join(bits)
        if pd and 'usb' not in plug: s+=' + USB-C PD'
        if 'q' in plug and len(plug)==1: s+='|>Lenovo’s sheet gives the wattage only — check the plug on the unit.'
        elif pd and 'usb' not in plug: s+='|>Lenovo’s sheet lists Power Delivery on the USB-C port next to the barrel jack; weak phone chargers will not run it.'
        r['pwr']=s
    ow=ordered(x for l in p['os'] for x in re.findall(r'Windows (7|8\.1|10|11)\b',l))
    r['os']='Windows '+' / '.join(sorted(ow,key=float)) if ow else ''
    r['_fill']=p.get('filled') or []
    r['_mix']=mixed; r['_I']=I; r['_name']=p['name']; r['_kind']=p['kind']; r['_maxl']=p['max']
    return r
rows=[]
for k,p in P.items():
    try: rows.append(fact(k,p))
    except Exception as e: print('ERR',k,repr(e)); raise
MT=json.load(open('mt.json')) if __import__('os').path.exists('mt.json') else {}
def alias(r):
    I=r['_I'];a=[r['_name'],I['full'].replace('″','')]
    if I['suf'] in INTEL and I['line'] and I['gen']:
        a.append(('IdeaPad ' if I['tab'] in 'IF' else '')+re.sub(r'(\d)( Pro| Carbon| ProX)?$',r'\1i\2',I['line'])+' '+I['code'])
    if I['line'] and I['code'] and I['tab'] in 'IFYG' and '(' not in I['line']: a.append(I['line']+'-'+I['code'])
    if I['size'] and '(' in I['n']: a.append(re.sub(r' \((\d\d)″\).*',r'-\1 ',I['n'])+' '+re.sub(r' \((\d\d)″\).*',r' \1',I['n']))
    a+=MT.get(r['url'].replace('https://psref.lenovo.com',''),{}).get('ty',[])
    return ' '.join(ordered(x.strip() for x in a)).replace('"','').replace('″','')
grp=collections.OrderedDict()
for r in rows:
    I=r['_I']
    sk='mix' if r['slots'].startswith(('onboard + 1','1× SODIMM + opt')) else r['slots']
    tk='/'.join(t for t in r['tag'].split('/') if t not in('eMMC','UFS')) or r['tag']
    key=(I['tab'],I['line'],r['size'],I['gen'] or r['year'],r['gen'],sk,r['sold'],tk) if I['line'] and I['code'] else (id(r),)
    grp.setdefault(key,[]).append(r)
out=[]
for key,rs in grp.items():
    b=dict(rs[0]); I=b['_I']
    codes=[x['_I']['code'] for x in rs]
    tag=lambda x:re.sub(r'^1\d(?=[A-Z])','',x['_I']['code'] or '')
    if len(rs)>1:
        rest=[];bs={codes[0].split(' ')[0]}
        for c in codes[1:]:
            if ' ' in c and c.split(' ')[0] in bs: continue
            bs.add(c.split(' ')[0]); rest.append(re.sub(r'^1\d(?=[A-Z])','',c))
        jn='-' if f"{I['line']}-{codes[0]}" in I['n'] else ' '
        sep='' if I['tab'] in 'TV' else ''
        b['model']=(I['line']+jn+codes[0]).strip()+''.join(' / '+x for x in rest)
        tag=lambda x:re.sub(r'^1\d(?=[A-Z])','',x['_I']['code'])
        for f in('cpu','gpu','scr','pwr','bat_note','ram','os'):
            by=collections.OrderedDict()
            for x in rs: by.setdefault(x[f],[]).append(tag(x))
            by.pop('',None)
            if len(by)>1 and f!='os': b[f]=' ‖ '.join(f"{', '.join(t)}: {v.split('|>')[0]}" for v,t in by.items())
            elif len(by)>1: b[f]='Windows '+' / '.join(sorted({w for v in by for w in re.findall(r'7|8\.1|10|11',v)},key=float))
            elif by: b[f]=list(by)[0]
        pt=[x['st_note'].split(' · ') if x['st_note'] else [] for x in rs]
        com=[q for q in pt[0] if all(q in z for z in pt)]
        dif=collections.OrderedDict()
        for x,z in zip(rs,pt):
            for q in z:
                if q not in com: dif.setdefault(q,[]).append(tag(x))
        b['st_note']=' · '.join(com+[f"{e} ({', '.join(t)})" for e,t in dif.items()])
        if len({x['st_m2len'] for x in rs})>1: b['st_m2len']=''
        if len({x['slots'] for x in rs})>1: b['slots']='onboard + 1× SODIMM (some versions: SODIMM only)'
        if ' ‖ ' in b['ram']:
            tys=[]
            for x in rs:
                for t in re.findall(r'(LPDDR\dx?|DDR\dL?)(?:-(\d+))?',x['ram']):
                    if t not in tys: tys.append(t)
            fam=ordered(t[0] for t in tys); sp=sorted({int(t[1]) for t in tys if t[1]})
            lead='/'.join(fam)+(f'-{sp[0]}'+(f'…{sp[-1]}' if len(sp)>1 else '') if sp and len(fam)==1 else '')
            b['ram']=lead+' by version: '+b['ram']
        T2=[t for t in('eMMC','UFS','SATA','NVMe') if any(t in x['tag'].split('/') for x in rs)]; b['tag']='/'.join(T2) or b['tag']
        ws={x['w11'] for x in rs}; b['w11']=ws.pop() if len(ws)==1 else ''
        b['year']=min(x['year'] for x in rs)
        for f in('st_25sata','st_m2sata','st_m2nvme','st_emmc'): b[f]='1' if any(x[f] for x in rs) else ''
    else: b['model']=I['n']
    pre={'T':'ThinkBook ','I':'IdeaPad '}.get(b['series'],'')
    if b['series']=='F' and not re.match('Flex',b['model']): pre='IdeaPad '
    b['model']=pre+re.sub(r'^IdeaPad ','',b['model']) if pre else b['model']
    ms=sorted({x['_max'] for x in rs if x['_max']})
    b['max']=(f'{ms[0]} GB' if len(ms)==1 else f'{ms[0]}–{ms[-1]} GB (by version)' if ms else 'not stated')+(' as sold' if any(x['_off'] for x in rs) else '')
    b['aliases']=' '.join(ordered(alias(x) for x in rs))
    nt=[]
    if len(rs)>1: nt.append('One model line and generation, several CPU versions with the same memory and storage layout on Lenovo’s sheets.')
    if len(ms)>1: nt.append('Max RAM by version: '+', '.join(f"{tag(x)} {x['_max']} GB" for x in rs)+'.')
    if any(x['_off'] for x in rs): nt.append('“As sold” = the biggest factory configuration Lenovo lists, not a tested ceiling — the SODIMM slot may take a bigger stick.')
    yes=[tag(x) for x in rs if x['w11']=='1'] if len(rs)>1 else []; no=[tag(x) for x in rs if x['w11']=='0'] if len(rs)>1 else []; mx2=[tag(x) for x in rs if x['_mix']] if len(rs)>1 else []
    if len(rs)==1 and rs[0]['_mix']: nt.append('Windows 11: depends on the CPU — this model was sold with both eligible and non-eligible chips.')
    elif b['w11']=='' and (mx2 or (yes and no)): nt.append('Windows 11 by CPU version: '+'; '.join(p for p in[(', '.join(yes)+' eligible') if yes else '',(', '.join(no)+' not eligible') if no else '',(', '.join(mx2)+' depends on the chip (8th gen and newer yes, older no)') if mx2 else ''] if p)+'.')
    mt=[(tag(x) or x['_name'],MT.get(x['url'].replace('https://psref.lenovo.com',''),{}).get('ty',[])) for x in rs]
    if any(t for _,t in mt): nt.append('Machine type on the label (first 4 characters of the model number): '+(', '.join(f"{n} {'/'.join(t)}" for n,t in mt if t) if len(rs)>1 else '/'.join(mt[0][1]))+'.')
    if any(x['_fill'] for x in rs): nt.append('Lenovo’s sheet leaves some tables empty for '+', '.join((tag(x) or x['_name']) for x in rs if x['_fill'])+' — those facts come from the first models on its PSREF “Models” tab, so other configurations may exist.')
    nt.append(f"Source: Lenovo PSREF platform specifications ({', '.join(x['_name'].replace(chr(34),'″') for x in rs)}), read {READ}. Year placed from Lenovo’s generation number.")
    b['note']=' '.join(nt)
    if b['gpu']: b['gpu_note']=f'Lenovo PSREF, read {READ}. Discrete GPUs in this class are normally soldered; the flag stays blank until a service manual is checked.'
    if b['scr']: b['scr_note']=f'Lenovo PSREF, read {READ}. The panel actually fitted varies unit to unit.'
    b['_n']=len(rs); out.append(b)
bad=[b['model'] for b in out if not b['year']]
if bad: print('NO YEAR',bad)
order='IFYGTV'
out.sort(key=lambda r:(order.index(r['series']),-int(r['year'] or 0),r['model']))
seen=collections.Counter((r['series'],r['model'],r['year']) for r in out)
for k,c in seen.items():
    if c>1:
        print('DUP',k)
        for r in out:
            if (r['series'],r['model'],r['year'])==k: r['model']+=' · '+r['gen'].upper()
if '-v' in sys.argv:
    g2=collections.defaultdict(list)
    for k,v in grp.items():
        if len(k)>1: g2[k[:4]].append((k[4:],[x['_I']['code'] for x in v]))
    for k,v in g2.items():
        if len(v)>1: print('SPLIT',k,*v,sep='\n    ')
with open('ideapad.csv','w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=HDR,lineterminator='\n',extrasaction='ignore'); w.writeheader(); w.writerows(out)
print(len(rows),'models →',len(out),'chips',collections.Counter(r['series'] for r in out))
print('\n'.join(ordered(warn))[:6000])
