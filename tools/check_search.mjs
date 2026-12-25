// Search + Windows 11 regression cases, run by tools/check_site.py (needs node).
// Uses the REAL loader (specdata.js) and the REAL matcher lines cut out of index.html, so it can't drift from the site.
// Add a case = add one line to CASES.
import fs from 'fs'; import path from 'path'; import os from 'os'; import {pathToFileURL} from 'url';
const root=process.argv[2];
globalThis.fetch=async u=>({ok:fs.existsSync(path.join(root,u)),status:404,text:async()=>fs.readFileSync(path.join(root,u),'utf8')});
const tmp=path.join(fs.mkdtempSync(path.join(os.tmpdir(),'spec-')),'specdata.mjs');
fs.copyFileSync(path.join(root,'specdata.js'),tmp);
const m=await import(pathToFileURL(tmp).href);
const idx=fs.readFileSync(path.join(root,'index.html'),'utf8');
const line=re=>{const r=idx.match(re);if(!r)throw new Error('matcher line not found in index.html: '+re);return r[0];};
const hasPN=new Function(line(/^const hay=.*$/m)+line(/^const PNTOK=.*$/m)+line(/^function hasPN.*$/m)+'return s=>d=>hasPN(hay(d),s.toLowerCase());')();
const files=[...new Set([...line(/const EXTRA_CSV=\[.*?\]/).matchAll(/'([^']+\.csv)'/g)].map(x=>x[1]))];
const ALL=(await m.loadAllBrands()).concat(...await Promise.all(files.map(f=>m.loadCSV(f))));
const bad=[]; const ok=(c,t)=>{if(!c)bad.push(t);};
const hits=s=>ALL.filter(hasPN(s));
// [search text, brands that must be found, brands that must NOT be found, regex one hit's model must match]
const CASES=[
  ['3530',['dell','precision','inspiron'],['hp'],/3530/],
  ['7490',['dell','inspiron'],['hp'],/7490/],
  ['cf-31sblaxxm',['panasonic'],['dell','hp','thinkpad','getac','precision','inspiron'],/CF-31/i],
  ['840 g5',['hp'],['dell','precision','inspiron'],/840 G5/],
  ['t480',['thinkpad'],['getac','panasonic'],/T480/],
  ['7786',['inspiron'],['thinkpad'],/7786/],
  ['3310 2-in-1',['dell'],['hp'],/^3310 2-in-1$/],
  ['7400v',['dell'],['hp','thinkpad'],/^7400 2-in-1$/],
  ['15iil05',['ideapad'],['dell','hp','thinkpad'],/^IdeaPad 3 15/],
  ['ideapad 3i 15iil05',['ideapad'],['dell'],/^IdeaPad 3 15/],
  ['yoga c940',['ideapad'],['hp'],/C940/],
  ['v15 g2 itl',['ideapad'],['dell'],/^V15 G2/],
  ['15ach6h',['ideapad'],['dell'],/^Legion 5 15/],
  ['81we',['ideapad'],['dell','hp'],/^IdeaPad 3 15/],
];
for(const [s,must,not,re] of CASES){
  const h=hits(s), b=new Set(h.map(d=>d.brand));
  for(const x of must) ok(b.has(x),`search "${s}": no ${x} result`);
  for(const x of not) ok(!b.has(x),`search "${s}": unexpected ${x} result`);
  ok(h.some(d=>re.test(d.m)),`search "${s}": no model name matching ${re}`);
}
// 3530 exists as Latitude, Precision, Inspiron AND Vostro — all four must stay findable
ok(hits('3530').some(d=>d.brand==='inspiron'&&d.series==='V'),'search "3530": Vostro row missing');
// Windows 11: blank must never turn into "no"
const badge=d=>m.w11Badge(d);
ok(/Win 11 \?/.test(badge({}))&&/No Win 11/.test(badge({w11:0}))&&/✓/.test(badge({w11:1})),'w11Badge(): yes / no / unknown mixed up');
const unk=ALL.filter(d=>d.w11===undefined);
// ...compared with the raw CSV cells, so the loader itself is tested
let blank=0;
for(const f of ['dell.csv','thinkpad.csv','hp.csv',...files]){
  const r=m.parseCSV(fs.readFileSync(path.join(root,f),'utf8')), h=r.shift().map(x=>x.trim()), w=h.indexOf('w11'), y=h.indexOf('year');
  blank+=r.filter(x=>x[w].trim()===''&&+x[y]>=2017).length;
}
ok(unk.length===blank,`Windows 11: ${blank} rows are blank (2017+) in the CSVs but the loader reports ${unk.length} as unknown`);
ok(unk.every(d=>d.y>=2017),'pre-2017 row shown as Windows 11 unknown');
ok(ALL.every(d=>d.w11===undefined||d.w11===0||d.w11===1),'w11 value outside 0/1');
console.log(JSON.stringify({rows:ALL.length,cases:CASES.length,unknown:unk.map(d=>d.brand+' '+d.m),bad}));
