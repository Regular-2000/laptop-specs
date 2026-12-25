"""Older PSREF one-page PDFs -> same dict shape as parse_html."""
import re,subprocess,sys,json,os
LAB=['Internal battery','External battery','M.2 SSD','SATA disk','SATA controller','Optane Memory','M.2','eMMC','Light sensor','e-Compass','Gyroscope','Flash memory','Solid state','Card slot','Card reader','Webcam','Battery life','Charging time','Processor','Graphics','Chipset','Memory','Display','Multi-touch','Storage','Optical','Ethernet','WLAN','WWAN','Bluetooth','Dimensions','Weight','Case color','Case material','Media reader','Ports','Camera','Audio support','Keyboard','Trackpad','Touchpad','Security chip','Security','Fingerprint reader','Battery','Max battery life','AC adapter','Preload','Limited warranty','Environment','UltraNav','Multi-mode','Pen','Hinge','Accelerometer','Sensor','Color','Other','Bundled','TrackPoint','Second display','Kickstand','Speakers','Digital pen','SIM','M.2 slots','Certification','Case','Digitizer','Docking','Touchscreen','NFC','ThermalFan','System management','Mil-spec','Green','Numeric','Monitor','Note','Service','Accessories','Base warranty','Dock','Rotation','Orientation','Media','Power','Halo','E Ink','Operating system','Stylus','Case Color','Notes','Detachable','Smart','G-sensor','Lighting','Cooling','Tablet']
def half(pdf,page,x,w,h):
    return subprocess.run(['pdftotext','-layout','-f',str(page),'-l',str(page),'-x',str(int(x)),'-y','0','-W',str(int(w)),'-H',str(int(h)),pdf,'-'],capture_output=True,text=True).stdout
def split(txt):
    S={};cur=None
    for l in txt.split('\n'):
        l=l.replace('®','').replace('™','').replace('”','"').replace('“','"').replace('’',"'").rstrip()
        if not l.strip(): continue
        lead=len(l)-len(l.lstrip())
        if lead<=3:
            t=l.strip()
            m=next((a for a in sorted(LAB,key=len,reverse=True) if t.lower().startswith(a.lower()) and (len(t)==len(a) or not t[len(a)].isalpha() or t[len(a):len(a)+1] in ' s(')),None)
            if m:
                cur=m.lower(); rest=t[len(m):]
                rest=re.sub(r'^\s*\(opt(ional)?\)','',rest)
                S.setdefault(cur,[]); 
                if rest.strip(): S[cur].append(rest.strip())
                continue
        if cur: S[cur].append(l.strip())
    return S
def load(pdf):
    inf=subprocess.run(['pdfinfo',pdf],capture_output=True,text=True).stdout
    n=int(re.search(r'Pages:\s+(\d+)',inf)[1]); W,H=map(float,re.search(r'Page size:\s+([\d.]+) x ([\d.]+)',inf).groups())
    S={};RL={'Dimensions','Weight','Case','Media','Ports','Camera','Audio','Keyboard','Touchpad','Trackpad','Security','Fingerprint','Battery','AC','Preload','Limited','Environment','Max'}
    for p in range(1,n+1):
        bb=subprocess.run(['pdftotext','-bbox','-f',str(p),'-l',str(p),pdf,'-'],capture_output=True,text=True).stdout
        g=re.search(r'<page width="([\d.]+)" height="([\d.]+)"',bb); W,H=float(g[1]),float(g[2])
        c={}
        for a,wd in re.findall(r'xMin="([\d.]+)"[^>]*>([^<]*)</word>',bb):
            x=float(a)
            if wd in RL and W*0.3<x<W*0.8: c[round(x)]=c.get(round(x),0)+1
        cut=(max(c,key=lambda q:c[q]+c.get(q+1,0)+c.get(q-1,0))-3) if c else W/2
        for x,w in((0,cut),(cut,W*2)):
            for k,v in split(half(pdf,p,x,w,H)).items(): S.setdefault(k,[]).extend(v)
    return S
if __name__=='__main__':
    for f in sys.argv[1:]:
        S=load(f); print('#####',f)
        for k in('processor','graphics','memory','display','storage','optical','ports','battery','ac adapter','preload','multi-touch'): print('--',k,S.get(k))
