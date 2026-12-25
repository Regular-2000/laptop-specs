"""PDF label sections -> the same dict shape as parse_html.parse()"""
import re,json
def uniq(a): return list(dict.fromkeys(x for x in a if x))
CPU=re.compile(r'(?<![\w-])((?:Core )?i[3579]-\d{4,5}[A-Z]{0,2}\d?|(?:Core )?m[357]-\d[A-Z]\d{2}|m3-8\d{3}Y|(?:Pentium|Celeron)(?: Gold| Silver| Dual-Core)? (?:[NJ]?\d{4}[A-Z]{0,2})|(?<!i\d-)N[345]\d{3}|(?:Atom )?x[57]-Z\d{4}[A-Z]?|(?:Atom )?Z\d{4}[A-Z]?|(?:A\d{1,2}|E\d|FX)-\d{4}[A-Z]{0,2}|Ryzen \d \d{4}[A-Z]{1,2}|R[357]-\d{4}[A-Z]{1,2}|Athlon(?: Gold| Silver)? \d{3,4}[A-Z]{1,2}|Snapdragon[ \w]*?\d{3}\w*|[34]\d{3}U|44\d\dY|4415Y|5405U)(?!\w)')
def cpus(L):
    out=[]
    t='\n'.join(L); t=re.sub(r'[\uf000-\uf8ff]','',t)
    br='Celeron' if 'Celeron' in t and 'Pentium' not in t else 'Pentium' if 'Pentium' in t and 'Celeron' not in t else ''
    ryz='Ryzen' in t
    if ryz: t=re.sub(r'(?<![\w-])(?:R(?:yzen)? ?[357][ -]?(?:PRO )?)?((?:2[2357]|3[2357]|35|37)[05]0[UH])\b',lambda m:{'22':'Ryzen 3 ','23':'Ryzen 3 ','25':'Ryzen 5 ','27':'Ryzen 7 ','32':'Ryzen 3 ','33':'Ryzen 3 ','35':'Ryzen 5 ','37':'Ryzen 7 '}[m[1][:2]]+m[1],t)
    t=re.sub(r'(?<![\w ])\s*\b300U','Athlon 300U',t)
    for l in t.split('\n'):
        for m in CPU.finditer(l):
            c=m[1].replace('Core ','').replace('Atom ','')
            if re.fullmatch(r'N\d{4}',c): c={'N4200':'Pentium N4200','N5000':'Pentium Silver N5000','N5030':'Pentium Silver N5030','N3700':'Pentium N3700','N3710':'Pentium N3710','N3540':'Pentium N3540'}.get(c,'Celeron '+c)
            elif re.fullmatch(r'\d{4}[UY]',c): c={'3':'Pentium ' if c in('3805U','3825U') else 'Celeron ','4':'Celeron ' if c=='4205U' else 'Pentium ' if c in('4405U',) else 'Pentium Gold ','5':'Pentium Gold '}[c[0]]+c
            c=re.sub(r'^R([357])-',r'Ryzen \1 ',c)
            out.append(c)
    return uniq(out)
def adapt(name,S,st=None):
    j=lambda k:' '.join(re.sub(r'[\uf000-\uf8ff]','',x) for x in S.get(k,[]))
    d={'name':name,'st':st,'kind':'pdf','cpumem':{},'igpu':[]}
    d['cpu']=cpus(S.get('processor',[])); d['fam']=(re.sub(r'[\uf000-\uf8ff]','',S['processor'][0]) if S.get('processor') else '')
    g=re.sub(r'(?:PCI Express|PCIe) \d\.\d( x ?\d+)?,?','',j('graphics'))+' '; G=[]
    ptxt=j('processor')
    ig=[]
    for m in re.finditer(r'Intel (?:UHD|HD|Iris Plus|Iris) Graphics(?: (?:\d{3}|[456]\d00)(?!\d))?',g+' '+ptxt): ig.append(m[0].strip())
    for m in re.finditer(r'(?:AMD )?Radeon (?:R\d(?: E)?(?: Series)?(?: Graphics)?|(?:RX )?Vega \d+(?: Graphics)?)(?= *(?:Graphics)? *(?:in processor|integrated|,|$|\)|Some))',g): ig.append(m[0])
    for m in re.finditer(r'(?:Radeon )?(Vega \d+)',ptxt): ig.append('Radeon '+m[1])
    for m in re.finditer(r'Radeon (R[2-7]|530|535)\b(?= Graphics)?',ptxt): ig.append('Radeon '+m[1])
    ig=uniq(ig)
    full=[x for x in ig if re.search(r'\d{3,4}$',x)]
    if full: ig=[x for x in ig if not(re.fullmatch(r'Intel HD Graphics',x))]
    ig=[re.sub(r' Graphics$','',x).replace('AMD ','') if x.startswith(('AMD','Radeon')) else x for x in ig]
    if any('UHD Graphics 6' in x for x in ig): ig=[x for x in ig if x!='Intel UHD Graphics']
    ig=uniq(ig)
    G+=[(x,'Integrated','Shared') for x in ig]
    # discrete
    segs=re.split(r';|Some:|●|•|\bor\b(?= (?:NVIDIA|AMD))|(?<=memory),',g)
    for sg in segs:
        hit=[]
        for m in re.finditer(r'(?:GeForce )?((?:GTX|RTX|MX|GT) ?\d{3,4}(?: ?Ti|[A-Z])?(?: Max-Q)?|(?<=GeForce )9\d\dMX?|(?<=[/,] )9\d\dMX?)',sg):
            n=re.sub(r'^(MX|GTX|RTX|GT) ?(\d)',lambda q:q[1]+('' if q[1]=='MX' else ' ')+q[2],m[1]); n=re.sub(r'(\d)Ti',r'\1 Ti',n)
            hit.append((m.start(),m.end(),'NVIDIA GeForce '+n))
        for m in re.finditer(r'Radeon(?: Pro)? ((?:RX ?|R\d )?M?(?:5\d\d[MX]?|4\d\d|M\d{3}[MX]?|M\d{3})[MX]?|R[579]?-?M\d{3}\w?)',sg): hit.append((m.start(),m.end(),'AMD Radeon '+m[1].strip()))
        hit.sort()
        for i,(p0,p1,n) in enumerate(hit):
            nx=hit[i+1][0] if i+1<len(hit) else len(sg)
            mm=re.findall(r'(\d+) ?GB',sg[p1:nx])
            if not mm:
                al=uniq(re.findall(r'(\d+) ?GB',sg)); mm=al if len(al)==1 or all(not re.findall(r'\d+ ?GB',sg[hit[q][1]:(hit[q+1][0])]) for q in range(len(hit)-1)) else []
            G.append((n,'Discrete',('/'.join(uniq(mm))+' GB') if mm else ''))
    H={}
    for n,t,v in G:
        if t=='Discrete': H.setdefault(n,[]).extend(re.findall(r'\d+',v))
    G=[x for x in G if x[1]!='Discrete']+[(n,'Discrete','/'.join(sorted(set(v),key=int))+' GB' if v else '') for n,v in H.items()]
    d['gpu']=G; d['_g']=g
    M=j('memory'); M=re.split(r'\* ?System|System automatically|\* (?=System)',M)[0].replace('MHz*','MHz')
    ty=[]
    for m in re.finditer(r'(?:(\d{4}) ?MHz ?\*? ?(?:or (\d{4}) ?MHz )?(LPDDR\dx?|DDR\dL?))|(LPDDR\dX?|DDR\dL?)[ -]?(\d{4})?',M,re.I):
        if m[3]:
            for s in(m[1],m[2]):
                if s: ty.append(m[3]+'-'+s)
        else: ty.append(m[4]+('-'+m[5] if m[5] else ''))
    ty=uniq(ty); ty=[t for t in ty if '-' in t or not any(u.startswith(t+'-') for u in ty)]
    d['mtype']=ty
    sl=[]; low=M.lower()
    sock=re.findall(r'\b(one|two|four|1x|2x)\s?(?:ddr\w+ |\d{3}-pin |so-?dimm)',low)
    sock=[s for s in re.findall(r'\b(one|two|four|1x)[ ]?(?:(?:ddr\w+|\d{3}-pin) )*so-?dimm (?:socket|slot)',low)]
    sold='soldered' in low or 'onboard' in low
    d['optonb']=bool(re.search(r'optional:? \d ?gb|up to \d ?gb memory soldered',low))
    if sock and not sold:
        for s in uniq(sock): sl.append({'one':'One','1x':'One','two':'Two','four':'Four'}[s]+' SO-DIMM slots')
    elif sock and sold: sl.append('One memory soldered to systemboard, one SO-DIMM slot')
    elif sold: sl.append('Memory soldered to systemboard, no slots')
    d['slots']=sl
    mx=[]
    if sold and not sock:
        mx=[f'{x}GB' for x in re.findall(r'(\d+) ?GB',M)]
        d['_onb']=[] if ' max' in low else sorted({int(x[:-2]) for x in mx})
    else:
        mx=[f'Up to {x}GB' for x in re.findall(r'(\d+) ?GB max',M)]+[f'Up to {x}GB' for x in re.findall(r'Up to (\d+) ?GB (?=\()',M)]
        d['_onb']=sorted({int(x) for x in re.findall(r'(\d) ?GB (?:memory )?soldered',M)})
    if 'offering' in low: mx.append('offering')
    d['max']=mx; d['_m']=M
    s=' '.join((k if k!='storage' else '')+' '+j(k) for k in S if k in('storage','m.2 ssd','sata disk','emmc','m.2','flash memory','solid state'))
    T=[]
    for l in re.split(r'Some:|●|•|\bor\b(?= \d+GB M)|One of the|SATA controller',s):
        l2=l.strip()
        if not l2 or l2.lower() in('none','sata disk none'): continue
        if re.search(r'HDD|SSHD|Hybrid|2\.5"',l2) and not l2.startswith('Up to'): T.append(('2.5" SATA HDD','SATA 6Gb/s',''))
        if 'eMMC' in l2 or re.search('embedded multi',l2,re.I): T.append(('Flash','eMMC',''))
        if re.search(r'M\.2|m\.2 ssd|NVMe|PCIe',l2) and not l2.startswith('Up to') and 'Optane Memory, PCIe' not in l2:
            ln=re.search(r'22(80|42|30|60)',l2); ln=' '+ln[0] if ln else ''
            a=False
            if re.search('PCIe|NVMe',l2): T.append(('M.2'+ln+' SSD','PCIe NVMe',''));a=True
            if re.search(r'SATA',re.sub(r'2\.5"?.*','',l2)) and not re.search('HDD',l2): T.append(('M.2'+ln+' SSD','SATA',''));a=True
            if not a: T.append(('M.2'+ln+' SSD','?',''))
    d['sto']=uniq(T); d['ssup']=([x for x in ['Optane'] if 'Optane' in j('optane memory')+s and not re.fullmatch(r'\s*None\s*',j('optane memory'))])+(['SLOT 2x M.2'] if re.search(r'[Tt]wo M\.2 SSD|2 slots',s) else [])+([] if not re.search('HDD',s) else ['2.5" HDD'])+(['UFS'] if 'UFS' in s or 'UFS' in j('processor') else [])
    d['_s']=s
    op=j('optical'); d['opt']=['DVD'] if re.search('DVD|ODD',op) and not re.search(r'External',op) else []
    d['bat']=[j('battery') or ('Integrated '+j('internal battery')+' '+j('external battery') if S.get('internal battery') else '')]; d['pwr']=re.split(r'; ',re.sub(r'(\d)-watt',r'\1W',j('ac adapter') or j('power')).replace('Round Tip','round tip').replace('Slim Tip','slim tip').replace('45W or 65W','45W 65W'))
    dp=re.split(r'Some:|●|•',j('display')); D=[]
    mt=j('multi-touch'); tch=bool(mt) and not re.match(r'\s*(None|N/A)',mt); opt=bool(re.search('optional|some',mt,re.I))
    for x in dp:
        r=re.findall(r'\d{4} ?x ?\d{3,4}',x)
        sz=re.search(r'(\d\d(?:\.\d)?)"',x)
        for q in r or []:
            D.append((sz[1]+'"' if sz else '',q,'Multi-touch' if tch and not opt else ('touch' if tch else 'None'),'OLED' if 'OLED' in x else '',' '.join(re.findall(r'\d+ ?nits',x)),' '.join(re.findall(r'\d+ ?Hz',x))))
    if tch and opt and D: D.append((D[0][0],D[0][1],'None','','',''))
    d['disp']=D; pt=j('ports'); d['ports']=[]
    if re.search(r'(USB-C|Type-C|Thunderbolt)[^.;]{0,90}(Power Delivery|charg|\bPD\b|DC-in)',pt,re.I) : d['ports']=['USB-C (Power Delivery)']
    d['_p']=pt
    d['os']=re.findall(r'Windows (?:7|8\.1|10|11)\b',j('preload')+j('operating system'))
    return d
if __name__=='__main__':
    O=json.load(open('p_pdf_raw.json')); R=json.load(open('raw.json'))
    P={k:adapt(R[k]['name'],s,R[k].get('st')) for k,s in O.items()}
    json.dump(P,open('p_pdf.json','w'),ensure_ascii=False)
    for k,d in P.items():
        print('#',d['name'],'| CPU',', '.join(d['cpu']),'| M',d['mtype'],d['slots'],d['max'],d['_onb'],'opt' if d['optonb'] else '','| S',[a+'/'+b for a,b,c in d['sto']],d['ssup'],d['opt'],'| D',[' '.join(x[0:3])+x[5] for x in d['disp']],'| P',d['pwr'],d['ports'],'| B',d['bat'][0][:70],'| G',[(a.replace('NVIDIA ','').replace('AMD ','')+(' D' if b=='Discrete' else ''),c) for a,b,c in d['gpu']],d['os'][:2])
