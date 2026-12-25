"""PSREF product name -> tab, line, size, chip pieces, year."""
import re
INTEL=set('IWL IML IIL IIB IMH IRH IRU IRL IRP IRX ITL ITN IAU IAP IAH IAL IAN IAX IGL IGM IJL IKB ISK ICH IHU ITH ITG ILL IMU ICN IBD IBR IBY IAPR IEX'.split())
YGEN={'05':2020,'5':2021,'6':2021,'7':2022,'8':2023,'9':2024,'10':2025}
OLD=[ # (regex on cleaned name, year)
 (r'^(100S?|300S?|500S?|700|Y700|Y900|Flex 3|Yoga 700|Yoga 900S?)\b',2015),
 (r'^(110S?|310|510S?|710S|Flex 4|Yoga 710|Yoga 910|V110|V310|V510)\b|^Yoga Book$',2016),
 (r'^(120S|320S?|520S?|720S?|Legion Y520|Legion Y720|Legion Y920|Flex 5( |-1570)|Yoga 520|Yoga 720|Yoga 920|V320)',2017),
 (r'^(130S?|330S?|530S|730S|D330-10IGM|S130|S530-13IWL|Flex 6|Yoga 330|Yoga 530|Yoga 730|Yoga C630|Yoga C930|Yoga Book C930|Yoga S730-13IWL|Legion Y530|Legion Y730|V130|V145|V330)\b',2018),
 (r'^(S540-13(ARE|ITL)|Legion Y740S|C640|Yoga C640|D330-10IGL|L3 15IML05)',2020),
 (r'^(C340|L340|S145|S340|S530-13IML|S540|S740|S940|Yoga C740|Yoga C940|Yoga S730-13IML|Yoga S740|Yoga S940|Legion Y5|Legion Y7|Flex-1|V140|V155|V340|BS145|Slim 1-1|V1[457] (IKB|IWL)$)',2019),
 (r'^(V1[457] (ADA|ARE|IGL|IIL|IML)$|Yoga 5G|Flex 5G|4G 14|5G 14)',2020),
 (r'^V1[457] G2',2021),(r'^V1[457] G3|^S14 G3|^V17 G3',2022),(r'^V1[457] G4',2023),(r'^V1[457] G5',2024),(r'^V1[457] G6',2025),
 (r'^K14 Gen 1',2021),(r'^K14 Gen 2',2023),(r'^K14 Gen 3',2024),(r'^J13',2023)]
TB={'IWL':2019,'IML':2019,'IIL':2020,'IMH':2020,'ARE':2020,'ITL':2020,'ACL':2021,'ACN':2021,'ACH':2021,'ITH':2021,'ITG':2021,'ABA':2022,'IAP':2022,'ARA':2022,'ARH':2022,'ARB':2022,
 'IRL':2023,'IRU':2023,'IRH':2023,'ABP':2023,'ARP':2024,'IRX':2024,'ASP':2024,'QOY':2024,'IAU':2025,'IAX':2025,'ADR':2025,'IAL':2025,'ILL':2025}
def tb_year(n):
    m=re.search(r'\b(I[A-Z]{2}|A[A-Z]{2}|QOY)\b',n); g=re.search(r'\bG(\d)',n); g=int(g[1]) if g else 1
    if 'Hybrid' in n: return 2024
    if 'Rollable' in n: return 2025
    s=m[1] if m else ''
    y=TB.get(s)
    if s in('IML','IMH') and g>=4: y=2024
    if s=='ITL' and g==3: y=2021
    if s=='IRL' and g>=8: y=2025
    if n.startswith('14s Yoga ITL'): y=2020
    return y
def norm(name):
    n=name.replace('"','″')
    n=re.sub(r'^(Lenovo )',' ',n).strip()
    n=re.sub(r'\b2 in 1\b','2-in-1',n)
    n=re.sub(r'^YOGA','Yoga',n)
    return n
def info(name):
    n=norm(name); full='Lenovo '+n
    tab=None
    if n.startswith('ThinkBook'): tab='T'; n=n[10:]
    elif re.match(r'V\d|BS145|K14|S14|J13',n): tab='V'
    elif re.match(r'Legion|LOQ',n) or 'Gaming' in n or re.match(r'ideapad Y[79]00',n): tab='G'
    elif re.match(r'Yoga|Slim (7|9|Pro)',n): tab='Y'
    elif re.search(r'Flex|2-in-1|Duet|D330|C340',n): tab='F'
    else: tab='I'
    n=re.sub(r'^(IdeaPad|ideapad) ','',n) if not (tab=='G' and 'Gaming 3' in n) else n
    if tab=='G' and re.match(r'(L340|Y[79]00)',n): n='IdeaPad '+n
    bare=re.sub(r'^IdeaPad ','',n)
    # code
    size=None;code=None;gen=None;line=None;suf=None
    m=re.search(r'(?:^|[ -])(1[0-8])(ARHA|[A-Z]{3}|3?Q\d+X?|Q8CX|Q8C|Q8X|Q50)g?(05|10|\d)?((?:[A-Za-z]{1,3})?(?:-(?:PG0|LTE|05))?(?: (?:D|O|OD|LTE|Glass|GTX|Touch|Gaming|PG0))?)$',n)
    q=re.search(r'(?:^|[ -])(1[0-8])(Q8CX|Q8C|Q8X|Q8|3?Q50)(05|10|\d)?(X9|X10)?$',n)
    if q: size=q[1];suf=q[2]+(q[4] or '');gen=q[3] or ({'X9':'9','X10':'10'}.get(q[4]));line=n[:q.start()];code=n[q.start():].strip(' -')
    elif m: size=m[1];suf=m[2];gen=m[3];line=n[:m.start()];code=n[m.start():].strip(' -')
    if size is None:
        s=re.search(r'\((\d\d)″',n); size=s[1] if s else None
    if tab=='T' :
        s=re.match(r'(1[3-6])',n); size=s[1] if s else None
    if tab=='V':
        s=re.match(r'(?:V|K|S|J)(1[3-7])',n); size=(s[1] if s and '(' not in n and '-' not in n else size)
    if code is None and tab in 'TV':
        m2=re.search(r'^(.*?) ((?:I|A)[A-Z]{2}|QOY)$',n) or re.search(r'^(.*?) \((AMD|Intel)\)$',n)
        if m2: line,suf,code=m2[1],m2[2],m2[2]
    if code is None:
        m2=re.search(r'^(.*? \(\d\d″\)) (AMD|Intel)$',n)
        if m2: line,suf,code=m2[1],m2[2],m2[2]
    y=None
    if tab=='T': y=tb_year(n)
    if y is None and gen in YGEN and not re.match(r'(D330|L3 15IML05|Slim 1-)',bare): 
        y=YGEN[gen]
        if gen=='5' and suf in('IGL','IMH','ARH','ITL') and 'Slim 9' not in n and 'Pro' not in n: y=2020
        if gen=='05' and suf=='ALC': y=2021
    if y is None:
        for p,yy in OLD:
            if re.search(p,bare): y=yy;break
    return dict(tab=tab,n=n,full=full,size=size,code=code,gen=gen,line=(line or '').strip(),suf=suf,year=y)
if __name__=='__main__':
    import sys
    for l in open('names.txt').read().split('|'):
        i=info(l.strip()); print(i['tab'],i['year'],i['size'],i['line'],'|',i['code'],'|',i['suf'],i['gen'],'<<',l)
