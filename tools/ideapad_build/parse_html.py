"""PSREF HTML spec text -> dict of facts."""
import re
HEADS=['Performance','AI','AI PC Category','NPU','Processor','Processor Family','Operating System','Graphics','Monitor Support','Chipset','Memory','Max Memory','Memory Slots','Memory Type','Memory Protection',
'Storage','Storage Support','Storage Slot','Storage Type','RAID','Removable Storage','Optical','Card Reader','Multi-Media','Audio Chip','Speakers','Microphone','Camera','Battery','Max Battery Life','Power Adapter','Power',
'Design','Display','Touchscreen','Multi-mode','Input Device','Pen','Keyboard','Keyboard Backlight','Touchpad','Numeric Keypad','UltraNav','Mechanical','Dimensions (WxDxH)','Weight','Case Color','Surface Treatment','Case Material','System Lighting',
'Connectivity','Network','Onboard Ethernet','WLAN + Bluetooth','WLAN + Bluetooth®','WWAN','SIM Card','NFC','Ports','Standard Ports','Optional Ports','Monitor Cable','Docking','Security & Privacy','Security','Security Chip','Service','Warranty','Notes:','Software','Preloaded Software','Bundled Software','Second Display','Bundled Accessories','Accessories','Cooling','Other']
HS={h.lower() for h in HEADS}
def clean(t):
    t=t.replace('\xa0',' ').replace('®','').replace('™','')
    return [l for l in (re.sub(r'\*+$','',re.sub(r'\[\d+\]','',re.sub(r'\*+(?=\[|$)','',l))).strip() for l in t.split('\n')) if l]
def sections(txt):
    L=clean(txt)
    ix=[i for i,l in enumerate(L) if l.lower()=='performance']
    if ix: L=L[ix[-1]:]
    S={};cur=None
    for l in L:
        if l.lower() in HS or l=='WLAN + Bluetooth':
            cur=l.lower(); S.setdefault(cur,[])
        elif cur: S[cur].append(l)
    return S
def table(lines,first):
    out=[];hd=None
    for l in lines:
        c=[x.strip() for x in l.split('\t')]
        if c[0].lower().startswith(first) and len(c)>1: hd=[x.lower() for x in c]; continue
        if hd and len(c)>=2: out.append(dict(zip(hd,c+['']*(len(hd)-len(c)))))
    return out
def uniq(a): return list(dict.fromkeys(x for x in a if x))
def parse(v):
    S=sections(v['txt'])
    g=lambda k:[x for x in S.get(k,[]) if x not in('None',)]
    d={'name':v['name'],'st':v.get('st'),'kind':'html'}
    pt=table(g('processor'),'processor name')
    d['cpu']=uniq(x['processor name'] for x in pt); d['fam']=(g('processor family') or [''])[0]
    d['cpumem']={x['processor name']:x.get('memory support','') for x in pt if x.get('memory support')}
    d['igpu']=uniq(x.get('processor graphics','') for x in pt)
    d['gpu']=[(x['graphics'],x.get('type',''),x.get('memory','')) for x in table(g('graphics'),'graphics')]
    d['max']=g('max memory');d['slots']=g('memory slots');d['mtype']=g('memory type')
    d['ssup']=g('storage support')+['SLOT '+x for x in g('storage slot')]
    d['sto']=[(x['disk type'],x.get('interface',''),x.get('offering','')) for x in table(g('storage type'),'disk type')]
    d['opt']=g('optical');d['bat']=g('battery');d['pwr']=g('power adapter')
    d['disp']=[(x.get('size',''),x.get('resolution',''),x.get('touch',''),x.get('type',''),x.get('brightness',''),x.get('refresh rate','')+' '+x.get('key features','')) for x in table(g('display'),'size')]
    d['ports']=g('standard ports')+g('optional ports')+g('ports');d['os']=g('operating system')
    return d
if __name__=='__main__':
    import json,sys
    R=json.load(open('raw.json'));o={k:parse(v) for k,v in R.items() if 'txt' in v}
    json.dump(o,open('p_html.json','w'),indent=0,ensure_ascii=False)
    for f in('cpu','gpu','max','slots','mtype','ssup','sto','bat','pwr','disp','ports'):
        e=[k.split('/')[-1] for k,d in o.items() if not d[f]]
        print(f,'empty:',len(e),e[:12])
    for k in list(o)[5:120:23]: print(json.dumps(o[k],ensure_ascii=False)[:1800],'\n')
