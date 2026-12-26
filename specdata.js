// ===== Shared CSV data loader for the laptop-specs pages =====
// Universal schema (same header for every manufacturer):
//   brand,series,model,year,col,size,cpu,gen,ram,slots,max,sold,w11,tag,
//   st_25sata,st_msata,st_m2sata,st_m2nvme,st_ide,st_emmc,st_m2len,st_note,os,note
//
//   brand  - "dell", "thinkpad", "hp", ...
//   series - tab/group key (ThinkPad: T/X/X1/L/E/P; HP: PB/E7/E8/U/Z; Dell: empty)
//   model  - display name; col - screen-size column (Dell grid: 15/14/13/12)
//   gen    - RAM generation key: sdr|ddr1|ddr2|ddr3|ddr4|ddr5 (drives chip colour)
//   sold   - 1 = soldered RAM
//   w11    - Windows 11 (Microsoft's CPU list): 1 = eligible, 0 = not eligible, blank = unverified / depends on
//            the CPU fitted. The loader keeps blank as undefined ("Win 11 ? check CPU" badge) — except year ≤ 2016,
//            where blank safely means 0 (no CPU on the list is that old). Never read blank as "no".
//   tag    - short storage label shown on the chip face
//   Structured storage columns (0/blank = no, 1 = the slot / bay is there, even if the unit shipped
//   without a drive in it, 2 = the slot / bay itself is only on some units):
//     st_25sata  - 2.5″ SATA bay          st_msata  - mSATA slot
//     st_m2sata  - M.2 slot, SATA drives  st_m2nvme - M.2 slot, NVMe drives
//     st_ide     - IDE/PATA               st_emmc   - soldered eMMC
//     st_m2len   - M.2 length when NOT 2280 (2242/2230/22110); blank = 2280
//     st_note    - free-text storage oddities (1.8″ drives, WWAN-slot caveats, caddies)
//   os     - optional shipped-OS override; note - optional warning/footnote
//   pwr    - charger: connector family + typical shipped wattage (min-that-works
//            noted only where the gap bites, e.g. workstations / USB-C 45W nag)
//   bat    - battery serviceability: removable / internal / bridge (both)
//   bat_note - interchangeability family + one common part number for searching
//   bat_fam  - canonical battery family key (e.g. T54FJ, CC06, 45N1136). ONLY set when
//              interchangeability is verified — drives the "⇄ same battery" reverse
//              lookup, so empty = link doesn't render (safe). Filling a verified FRU
//              in bat_note? Fill bat_fam too (see BATTERY_HANDOFF.md).
//   url    - MANUAL override for the official spec-page link. Leave blank to use the
//            brand's automatic DuckDuckGo "\ bang" redirect (which finds the page
//            reliably); paste an exact URL here to pin a specific model precisely.
//   rs232  - serial (RS-232 / DB9) port on the MACHINE ITSELF: 1 = native port,
//            2 = optional (factory config / configurable I/O module — check the unit),
//            0 = confirmed none (spec sheet / manual ports table), blank = unverified.
//            Dock / port-replicator-only serial does NOT count — it goes in rs232_note.
//   rs232_note - free text for the serial port (location, which configs, dock that adds
//            it); supports the `short |> deep` split like pwr/bat_note.
//   repaste - CPU re-paste difficulty (how far you must tear down to reach the CPU die):
//            1 = very easy — bottom cover off, lift the heatsink only; the fan is a separate
//                part and stays in place (e.g. Latitude 3400)
//            2 = easy — bottom cover off, heatsink + fan come out as one assembly
//            3 = complex — partial disassembly first (keyboard / palmrest / other parts
//                before the heatsink is reachable) (e.g. ProBook 650 G5)
//            4 = very complex — motherboard must come out (heatsink on the far side of the
//                board) / full teardown
//            blank = unverified. Source of truth = hands-on (🔬) or the service manual's
//            heatsink-removal prerequisites (Dell Service Manual / Lenovo HMM / HP MSG).
//   repaste_note - free text (shared dGPU heatsink, thermal pads, clip-on bottom covers that
//            crack, hidden screws); supports the `short |> deep` split.
//   typ    - typical RAM + SSD config AS FOUND IN THE WILD (not the spec-sheet range): short
//            surface text, e.g. "16 GB (1×16) · 256 GB NVMe". Derived from UserBenchmark
//            system pages (auto-detected hardware of real machines; top-5 parts per component).
//            blank = not harvested yet. Raw pulls: ubm_raw/*.jsonl + ubm_stats.csv; rebuild
//            with tools/typ_from_ubm.py (never hand-edit — regenerate).
//   typ_note - the evidence behind typ: UBM system name, PC count, date, RAM / SSD
//            size split within the visible top-5, caveats. Shown behind the ⓘ.
//   --- precision.csv only (2026-11-19, Dell Precision page) ---
//   gpu    - every graphics option Dell sold on the model, short list with VRAM ("UMA (Intel UHD 630) ·
//            Quadro T1000 4 GB · …"); starts with "UMA only" when no discrete GPU was offered.
//            Supports `short |> deep`. gpu_note = extra detail behind the ⓘ (source, caveats).
//   gpu_mxm - 1 = discrete GPU is an MXM module (removable), 0 = soldered, 2 = depends on config,
//            blank = unverified. gpu_mxm_note = source / which configs.
//   gpu_typ / gpu_typ_note - likely GPU of a random unit (odds) + evidence, same idea as typ.
//   scr / scr_note - every screen panel Dell offered (resolution, touch, brightness, gamut, refresh,
//            panel tech) + source / value notes.
//   aliases- extra searchable model names (variants that share this row's platform,
//            e.g. "X1 Yoga Gen 3" on the X1 Carbon Gen 6 row). Not displayed on the chip.
//
// PROJECT GOAL: ~99% of legit model numbers should be findable via the page search in
// some shape or form (own row, grouped row, or alias) — without bloating the grid.
// A few exotic exceptions (e.g. X1 Fold) are acceptable. Compromise beats completeness.
//
// Add a laptop = add one CSV row. No code changes needed.

// Human-readable storage string composed from the structured columns.
export function genStor(d){
  const p=[]; const opt=v=>v===2?' (some units)':'';   // 2 = the slot / bay itself is only on some units — not "shipped without a drive"
  if(d.st_ide){ const l=(d.st_note||'').includes('1.8″')?'1.8″ IDE (PATA)':'2.5″ IDE (PATA)'; p.push(l+opt(d.st_ide)); }
  if(d.st_25sata) p.push('2.5″ SATA'+opt(d.st_25sata));
  if(d.st_msata) p.push('mSATA'+opt(d.st_msata));
  const len=d.st_m2len||'2280';
  if(d.st_m2sata&&d.st_m2nvme&&d.st_m2sata!==d.st_m2nvme)            // slot always there, second drive type only on some units
    p.push('M.2 '+len+(d.st_m2nvme===1?' PCIe NVMe (SATA on some units)':' SATA (NVMe on some units)'));
  else if(d.st_m2sata&&d.st_m2nvme) p.push('M.2 '+len+' SATA/NVMe'+opt(d.st_m2sata));
  else if(d.st_m2sata) p.push('M.2 '+len+' SATA'+opt(d.st_m2sata));
  else if(d.st_m2nvme) p.push('M.2 '+len+' PCIe NVMe'+opt(d.st_m2nvme));
  if(d.st_emmc) p.push('eMMC'+opt(d.st_emmc));
  let s=p.join(' + ');
  if(d.st_note) s=s?s+' · '+d.st_note:d.st_note;
  return s||'—';
}

// Minimal RFC-4180 CSV parser (handles quoted fields, "" escapes, CR/LF).
export function parseCSV(text){
  const rows=[]; let row=[], field='', inQ=false;
  for(let i=0;i<text.length;i++){
    const c=text[i];
    if(inQ){
      if(c==='"'){ if(text[i+1]==='"'){field+='"';i++;} else inQ=false; }
      else field+=c;
    }else if(c==='"') inQ=true;
    else if(c===','){ row.push(field); field=''; }
    else if(c==='\n'||c==='\r'){
      if(c==='\r'&&text[i+1]==='\n') i++;
      row.push(field); field='';
      if(row.length>1||row[0]!=='') rows.push(row);
      row=[];
    }else field+=c;
  }
  if(field!==''||row.length){ row.push(field); if(row.length>1||row[0]!=='') rows.push(row); }
  return rows;
}

// ===== Compact view + report export (per brand, filter-aware) =====
// The "▤ report" button on each renderer calls showCompactList() with the models that
// pass the page's CURRENT filters (storage chips, RAM legend, Win11, search, ⇄ fam).
// It opens a dense read-only overlay — the whole answer on one screen instead of
// matches scattered across the year grid — with three actions:
//   ⬇ save report (.html)  → standalone light/print-friendly file, self-contained,
//                            titled by the active filters, one context line per chip
//                            (storage by default; battery/charger when a ⇄ fam filter
//                            is active — so it works for ANY filter type, not just storage)
//   ⧉ copy as text         → paste-ready plain text (eBay descriptions etc.)
//   ✕ close (Esc)
// loadAllBrands() (all three CSVs concatenated — identical 38-col schema) is kept
// exported for the future merged all-brands table; the overlay is per-brand by design.

const BRAND_FILES=[['thinkpad','ThinkPad · Lenovo / IBM','thinkpad.csv'],
                   ['dell','Dell','dell.csv'],
                   ['hp','HP','hp.csv']];
let _allBrands=null;
export async function loadAllBrands(){
  if(_allBrands) return _allBrands;
  const lists=await Promise.all(BRAND_FILES.map(b=>loadCSV(b[2]).catch(()=>[])));
  _allBrands=lists.flat();
  return _allBrands;
}

const ST_LABEL={bay25:'2.5″ SATA',ide:'2.5″ IDE (PATA)',msata:'mSATA',m2sata:'M.2 SATA',nvme:'M.2 NVMe',m2only:'SATA-only M.2'};
const ST_COL={bay25:'st_25sata',ide:'st_ide',msata:'st_msata',m2sata:'st_m2sata',nvme:'st_m2nvme',m2only:'st_m2sata'};
// gen palette duplicated here so the exported report is self-contained (no CSS vars)
const GENBG={sdr:'#8d6e63',ddr1:'#7d8799',ddr2:'#b07aa1',ddr3:'#4e79a7',ddr4:'#59a14f',ddr5:'#f28e2b'};

// two-generation rows (gen = "ddr4/ddr5"): diagonal split of both palette colours
const mixBg=g=>{const a=String(g).split('/');return a.length>1?'linear-gradient(135deg,'+(GENBG[a[0]]||'#666')+' 0 50%,'+(GENBG[a[1]]||'#666')+' 50% 100%)':null;};
const stripTags=s=>String(s==null?'':s).replace(/<[^>]*>/g,'');
const shortOf=s=>{const t=String(s==null?'':s);const j=t.indexOf(String.fromCharCode(124,62));return j<0?t:t.slice(0,j);};
const escH=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
// RS-232 serial-port label (shared by the three renderers' detail panels + the report)
export function rsLabel(d){
  if(d.rs232===1) return 'Yes — native serial port';
  if(d.rs232===2) return 'Some units only — depends on sub-model or factory option, check the unit';
  if(d.rs232===0) return 'No';
  return 'Unverified';
}
// Windows 11 badge for the detail panels (shared by all seven renderers): yes / no / unverified
export function w11Badge(d){
  if(d.w11===1) return '<span class="badge b-yes">Win 11 ✓</span>';
  if(d.w11===0) return '<span class="badge b-no">No Win 11</span>';
  return '<span class="badge b-sold" title="Not verified for this row, or it depends on the CPU fitted: Intel 8th gen+ / Ryzen 2000+ is generally eligible">Win 11 ? check CPU</span>';
}
// CPU re-paste difficulty label (1–4, blank = unverified)
export const RPTXT={1:'Very easy — bottom cover + heatsink only, fan stays in place',
  2:'Easy — bottom cover, heatsink + fan as one assembly',
  3:'Complex — partial disassembly (keyboard / palmrest / more) first',
  4:'Very complex — motherboard out / full teardown'};
export function rpLabel(d){
  if(d.rp>=1&&d.rp<=4) return 'Level '+d.rp+'/4 · '+RPTXT[d.rp];
  return 'Unverified';
}
// context line shown under each model in the exported report (and in chip tooltips):
// battery / charger info when a ⇄ fam filter drove the query, storage otherwise
function ctxOf(d,kind){
  if(kind==='bat') return stripTags(shortOf(d.bat||''))+(d.bat_fam?' · '+d.bat_fam:'');
  if(kind==='pwr') return stripTags(shortOf(d.pwr||''));
  if(kind==='rp') return rpLabel(d)+(d.rp_note?' · '+stripTags(shortOf(d.rp_note)):'');
  if(kind==='rs232') return rsLabel(d)+(d.rs232_note?' · '+stripTags(shortOf(d.rs232_note)):'');
  return stripTags(d.stor||'');
}

const CMP_CSS=`
#cmpOverlay{position:fixed;inset:0;z-index:100;background:var(--bg,#12151c);color:var(--text,#e8ebf2);overflow:auto;padding:14px 18px 40px}
#cmpOverlay .cmp-top{display:flex;flex-wrap:wrap;gap:10px;align-items:baseline;border-bottom:1px solid var(--line,#333b4d);padding-bottom:8px;margin-bottom:4px}
#cmpOverlay h2{margin:0;font-size:17px}
#cmpOverlay h2 small{color:var(--dim,#9aa3b5);font-weight:normal}
#cmpOverlay .cmp-b{cursor:pointer;user-select:none;font-size:12px;border:1px solid var(--line,#333b4d);border-radius:6px;padding:3px 10px;background:var(--panel,#1b1f2a);color:var(--dim,#9aa3b5)}
#cmpOverlay .cmp-b:hover{color:var(--text,#e8ebf2);border-color:var(--accent,#0096d6)}
#cmpOverlay .cmp-x{margin-left:auto}
#cmpOverlay .cmp-sub{width:100%;color:var(--dim,#9aa3b5);font-size:11.5px}
#cmpOverlay .cmp-yr{display:flex;gap:6px;align-items:baseline;padding:1px 0;border-bottom:1px solid #1e2430}
#cmpOverlay .cmp-y{flex:0 0 40px;font-size:11.5px;font-weight:bold;color:var(--dim,#9aa3b5)}
#cmpOverlay .cmp-chips{flex:1;display:flex;flex-wrap:wrap;gap:3px;padding:2px 0}
#cmpOverlay .cchip{font-size:12px;line-height:1.15;padding:2px 7px;border-radius:5px;border:1.5px solid transparent;cursor:default;white-space:nowrap}
#cmpOverlay .cchip.sdr{background:var(--sdr,#8d6e63)} #cmpOverlay .cchip.ddr1{background:var(--ddr1,#7d8799)}
#cmpOverlay .cchip.ddr2{background:var(--ddr2,#b07aa1)} #cmpOverlay .cchip.ddr3{background:var(--ddr3,#4e79a7)}
#cmpOverlay .cchip.ddr4{background:var(--ddr4,#59a14f)} #cmpOverlay .cchip.ddr5{background:var(--ddr5,#f28e2b);color:#1b1b1b}
#cmpOverlay .cchip.copt{border-color:rgba(255,255,255,.55);border-style:dashed}
#cmpOverlay .cmp-none{color:var(--dim,#9aa3b5);font-style:italic;font-size:12.5px;padding:6px 0}
#cmpOverlay .cmp-foot{margin-top:16px;color:var(--dim,#9aa3b5);font-size:11px;border-top:1px solid var(--line,#333b4d);padding-top:8px}
`;

// Standalone light-theme report document (self-contained: inline CSS, no scripts).
function buildReportHTML(o){
  const yrs=[...new Set(o.models.map(d=>d.y))].sort((a,b)=>b-a);
  const rows=yrs.map(yr=>{
    const chips=o.models.filter(d=>d.y===yr).map(d=>{
      const optional=o.single&&d[ST_COL[o.single]]===2;
      return '<span class="c" style="background:'+(mixBg(d.gen)||GENBG[d.gen]||'#666')+
        (d.gen==='ddr5'?';color:#1b1b1b':mixBg(d.gen)?';color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.6)':'')+(optional?';border:1.5px dashed rgba(0,0,0,.45)':'')+'">'+
        '<b>'+escH(d.m)+(optional?' °':'')+'</b><small>'+escH((d.y?d.y+' · ':'')+ctxOf(d,o.ctxKind))+'</small></span>';
    }).join('');
    return '<div class="yr"><div class="y">'+(yr||'—')+'</div><div class="cc">'+chips+'</div></div>';
  }).join('\n');
  const optNote=o.single?' · ° / dashed = '+ST_LABEL[o.single]+' only on some units':'';
  return '<!DOCTYPE html>\n<html lang="en"><head><meta charset="UTF-8">'+
    '<meta name="viewport" content="width=device-width, initial-scale=1.0">'+
    '<title>'+escH(o.brandLabel+' — '+o.title)+'</title><style>'+
    'body{margin:0;font:14px/1.4 -apple-system,"Segoe UI",Roboto,Arial,sans-serif;background:#fff;color:#1a2433}'+
    '.hd{background:#0f2d52;color:#fff;padding:16px 26px}'+
    '.hd h1{margin:0;font-size:22px}.hd h1 span{color:#5dd0f0}'+
    '.hd .s{color:#c9dcea;font-size:12.5px;margin-top:4px}'+
    'main{padding:12px 22px}'+
    '.yr{display:flex;gap:10px;align-items:baseline;border-bottom:1px solid #e3e9f0;padding:3px 0}'+
    '.y{flex:0 0 44px;font-weight:bold;font-size:13px;color:#5b7185}'+
    '.cc{flex:1;display:flex;flex-wrap:wrap;gap:4px;padding:3px 0}'+
    '.c{display:inline-flex;flex-direction:column;color:#fff;border-radius:6px;padding:3px 9px;border:1.5px solid transparent}'+
    '.c b{font-size:13px;line-height:1.15}.c small{font-size:10px;opacity:.9;line-height:1.2;margin-top:1px}'+
    'footer{margin:14px 22px 20px;padding-top:8px;border-top:1px solid #e3e9f0;color:#5b7185;font-size:11.5px}'+
    '@media print{.hd{-webkit-print-color-adjust:exact;print-color-adjust:exact}.c{-webkit-print-color-adjust:exact;print-color-adjust:exact}}'+
    '</style></head><body>'+
    '<div class="hd"><h1>'+escH(o.brandLabel)+' — <span>'+escH(o.title)+'</span></h1>'+
    '<div class="s">'+o.models.length+' rows (a chip may group several models)'+
    (o.extras.length?' · filters: '+escH(o.extras.join(' · ')):'')+
    ' · generated '+o.date+' · '+escH(o.src)+'</div></div>'+
    '<main>\n'+rows+'\n</main>'+
    '<footer>Always verify the exact sub-model / configuration before buying'+optNote+
    '. Source: '+escH(o.src)+'</footer></body></html>';
}

// eBay-ready photo export: draws the report on a <canvas> (no libraries) and returns it.
// White background + navy header, 1600 logical px wide — eBay wants JPG/PNG ≥500px,
// 1600px recommended on the longest side. Layout = two passes (measure, then draw).
function drawReportImage(o){
  const W=1600,padX=26,yearW=64,gapX=8,gapY=8,chipH=46,maxChipW=430;
  const FONT='-apple-system,"Segoe UI",Roboto,Arial,sans-serif';
  const mF='bold 20px '+FONT,cF='12.5px '+FONT,yF='bold 16px '+FONT;
  const meas=document.createElement('canvas').getContext('2d');
  const trunc=(t,maxW)=>{meas.font=cF;if(meas.measureText(t).width<=maxW)return t;
    while(t.length&&meas.measureText(t+'…').width>maxW)t=t.slice(0,-1);return t+'…';};
  // pass 1: layout
  const yrs=[...new Set(o.models.map(d=>d.y))].sort((a,b)=>b-a);
  const rowW=W-padX*2-yearW, headerH=96, items=[], seps=[];
  let curY=headerH+18;
  for(const yr of yrs){
    let x=0; const y0=curY;
    for(const d of o.models.filter(r=>r.y===yr)){
      const optional=o.single&&d[ST_COL[o.single]]===2;
      const name=d.m+(optional?' °':'');
      meas.font=mF; const mw=meas.measureText(name).width;
      const raw=ctxOf(d,o.ctxKind);
      meas.font=cF; const cwR=meas.measureText(raw).width;
      const cw=Math.min(Math.max(mw,cwR)+22,maxChipW);
      if(x+cw>rowW&&x>0){x=0;curY+=chipH+gapY;}
      const ctxt=trunc(raw,cw-16);
      items.push({x:padX+yearW+x,y:curY,w:cw,name,ctxt,gen:d.gen,optional});
      x+=cw+gapX;
    }
    items.push({yearLabel:String(yr||'—'),x:padX,y:y0});
    curY+=chipH+gapY+4;
    seps.push(curY-6);
  }
  const footY=curY+8, H=footY+56;
  // trim unused width: shrink to the widest content (chips / header / footer), min 700px
  const subTxt=o.models.length+' rows (a chip may group several models)'+
    (o.extras.length?' · filters: '+o.extras.join(' · '):'')+' · '+o.date+' · '+o.src;
  const footTxt='Always verify the exact sub-model / configuration before buying'+
    (o.single?' · ° / dashed = '+ST_LABEL[o.single]+' only on some units':'');
  let maxX=0; for(const it of items) if(!it.yearLabel) maxX=Math.max(maxX,it.x+it.w);
  meas.font='bold 28px '+FONT; const hw=meas.measureText(o.brandLabel+' — '+o.title).width;
  meas.font='14px '+FONT;      const sw=meas.measureText(subTxt).width;
  meas.font='13px '+FONT;      const fw=Math.max(meas.measureText(footTxt).width,meas.measureText('Source: '+o.src).width);
  const W2=Math.ceil(Math.min(W,Math.max(maxX+padX,hw+padX*2,sw+padX*2,fw+padX*2,700)));
  // pass 2: draw (scale 2 for crispness; back off if the image would exceed eBay's ~12MP)
  const S=(W2*2*(H*2))>11800000?1.5:2;
  const cvs=document.createElement('canvas');
  cvs.width=Math.round(W2*S); cvs.height=Math.round(H*S);
  const ctx=cvs.getContext('2d'); ctx.scale(S,S);
  ctx.fillStyle='#ffffff'; ctx.fillRect(0,0,W2,H);
  ctx.fillStyle='#0f2d52'; ctx.fillRect(0,0,W2,headerH);
  ctx.font='bold 28px '+FONT; ctx.fillStyle='#ffffff';
  ctx.fillText(o.brandLabel+' — ',padX,40);
  const w1=ctx.measureText(o.brandLabel+' — ').width;
  ctx.fillStyle='#5dd0f0'; ctx.fillText(o.title,padX+w1,40);
  ctx.font='14px '+FONT; ctx.fillStyle='#c9dcea';
  ctx.fillText(subTxt,padX,68);
  const rr=(x,y,w,h,r)=>{ctx.beginPath();
    if(ctx.roundRect)ctx.roundRect(x,y,w,h,r);
    else{ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();}};
  for(const it of items){
    if(it.yearLabel){ctx.font=yF;ctx.fillStyle='#5b7185';ctx.fillText(it.yearLabel,it.x,it.y+28);continue;}
    {const mg=String(it.gen).split('/'); if(mg.length>1){const gr=ctx.createLinearGradient(it.x,it.y,it.x+it.w,it.y+chipH);gr.addColorStop(0,GENBG[mg[0]]||'#666');gr.addColorStop(.5,GENBG[mg[0]]||'#666');gr.addColorStop(.5,GENBG[mg[1]]||'#666');gr.addColorStop(1,GENBG[mg[1]]||'#666');ctx.fillStyle=gr;} else ctx.fillStyle=GENBG[it.gen]||'#666';}
    rr(it.x,it.y,it.w,chipH,7); ctx.fill();
    if(it.optional){ctx.setLineDash([5,4]);ctx.strokeStyle=it.gen==='ddr5'?'rgba(0,0,0,.5)':'rgba(255,255,255,.7)';ctx.lineWidth=1.5;rr(it.x+1,it.y+1,it.w-2,chipH-2,6);ctx.stroke();ctx.setLineDash([]);}
    ctx.fillStyle=it.gen==='ddr5'?'#1b1b1b':'#ffffff';
    ctx.font=mF; ctx.fillText(it.name,it.x+10,it.y+21);
    ctx.globalAlpha=.9; ctx.font=cF; ctx.fillText(it.ctxt,it.x+10,it.y+37); ctx.globalAlpha=1;
  }
  ctx.strokeStyle='#e3e9f0'; ctx.lineWidth=1;
  for(const sy of seps){ctx.beginPath();ctx.moveTo(padX,sy);ctx.lineTo(W2-padX,sy);ctx.stroke();}
  ctx.beginPath();ctx.moveTo(padX,footY);ctx.lineTo(W2-padX,footY);ctx.stroke();
  ctx.font='13px '+FONT; ctx.fillStyle='#5b7185';
  ctx.fillText(footTxt,padX,footY+24);
  ctx.fillText('Source: '+o.src,padX,footY+44);
  return cvs;
}

// opts: { models, brandLabel, stOnKeys, allStOn, extras, ctxKind }
export function showCompactList(opts){
  const old=document.getElementById('cmpOverlay'); if(old) old.remove();
  if(!document.getElementById('cmpCSS')){
    const st=document.createElement('style'); st.id='cmpCSS'; st.textContent=CMP_CSS;
    document.head.appendChild(st);
  }
  // one storage filter lit → mark config-dependent (value 2) chips as "optional"
  const single=(!opts.allStOn&&opts.stOnKeys.length===1)?opts.stOnKeys[0]:null;
  const stTitle=opts.allStOn?'all storage types':(opts.stOnKeys.map(k=>ST_LABEL[k]).join(' + ')||'no storage filter (nothing lit)');
  const extras=(opts.extras||[]).filter(Boolean);
  const src=location.hostname+location.pathname;
  const date=new Date().toISOString().slice(0,10);

  const ov=document.createElement('div'); ov.id='cmpOverlay';
  const top=document.createElement('div'); top.className='cmp-top';
  const h2=document.createElement('h2');
  h2.innerHTML='▤ '+escH(opts.brandLabel)+' — '+escH(stTitle)+' <small>('+opts.models.length+' rows · a chip may group several models)</small>';
  top.appendChild(h2);
  const dl=document.createElement('span'); dl.className='cmp-b'; dl.textContent='⬇ save report (.html)'; top.appendChild(dl);
  const ph=document.createElement('span'); ph.className='cmp-b'; ph.textContent='🖼 save as photo (.jpg)'; ph.title='eBay-ready image, 1600px wide'; top.appendChild(ph);
  const cp=document.createElement('span'); cp.className='cmp-b'; cp.textContent='⧉ copy as text'; top.appendChild(cp);
  const x=document.createElement('span'); x.className='cmp-b cmp-x'; x.textContent='✕ close (Esc)'; top.appendChild(x);
  const subBits=[];
  if(extras.length) subBits.push('Other active filters: '+extras.join(' · '));
  if(single) subBits.push('dashed chip = '+ST_LABEL[single]+' only on some units — verify exact config');
  if(subBits.length){
    const sub=document.createElement('div'); sub.className='cmp-sub';
    sub.textContent=subBits.join(' · '); top.appendChild(sub);
  }
  ov.appendChild(top);

  const txt=[opts.brandLabel+' — '+stTitle+(extras.length?' ('+extras.join(' · ')+')':'')];
  if(!opts.models.length){
    const n=document.createElement('div'); n.className='cmp-none'; n.textContent='no matches';
    ov.appendChild(n); txt.push('no matches');
  }
  const years=[...new Set(opts.models.map(d=>d.y))].sort((a,b)=>b-a);
  for(const yr of years){
    const line=document.createElement('div'); line.className='cmp-yr';
    const yc=document.createElement('div'); yc.className='cmp-y'; yc.textContent=yr||'—';
    line.appendChild(yc);
    const cc=document.createElement('div'); cc.className='cmp-chips';
    const names=[];
    for(const d of opts.models.filter(r=>r.y===yr)){
      const optional=single&&d[ST_COL[single]]===2;
      const ch=document.createElement('span');
      ch.className='cchip '+d.gen+(optional?' copt':'');
      if(mixBg(d.gen)){ch.style.background=mixBg(d.gen);ch.style.color='#fff';}
      ch.textContent=d.m+(optional?' °':'');
      ch.title=(d.series?d.series+' · ':'')+ctxOf(d,opts.ctxKind)+' · '+d.ram+' · max '+d.max+
        (optional?' · '+ST_LABEL[single]+' only on some units':'');
      cc.appendChild(ch);
      names.push(d.m+(optional?' (some units)':''));
    }
    line.appendChild(cc); ov.appendChild(line);
    txt.push('  '+(yr||'—')+': '+names.join(' · '));
  }
  const foot=document.createElement('div'); foot.className='cmp-foot';
  foot.textContent=(single?'° / dashed = slot only on some units — always verify the exact sub-model. ':'Always verify the exact sub-model. ')+'Source: '+src;
  ov.appendChild(foot);
  txt.push('','Always verify the exact sub-model/config. Source: '+src);

  dl.onclick=()=>{
    const html=buildReportHTML({models:opts.models,brandLabel:opts.brandLabel,title:stTitle,
      extras,single,ctxKind:opts.ctxKind,src,date});
    const slug=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,50);
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([html],{type:'text/html'}));
    a.download='report-'+slug(opts.brandLabel)+'-'+slug(stTitle)+'-'+date+'.html';
    a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),5000);
    dl.textContent='✓ saved'; setTimeout(()=>dl.textContent='⬇ save report (.html)',1500);
  };
  ph.onclick=()=>{
    const cvs=drawReportImage({models:opts.models,brandLabel:opts.brandLabel,title:stTitle,
      extras,single,ctxKind:opts.ctxKind,src,date});
    const slug=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,50);
    cvs.toBlob(b=>{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(b);
      a.download='report-'+slug(opts.brandLabel)+'-'+slug(stTitle)+'-'+date+'.jpg';
      a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),5000);
      ph.textContent='✓ saved'; setTimeout(()=>ph.textContent='🖼 save as photo (.jpg)',1500);
    },'image/jpeg',0.92);
  };
  cp.onclick=()=>{
    navigator.clipboard.writeText(txt.join('\n')).then(
      ()=>{cp.textContent='✓ copied'; setTimeout(()=>cp.textContent='⧉ copy as text',1500);},
      ()=>{cp.textContent='✗ copy failed'; setTimeout(()=>cp.textContent='⧉ copy as text',1500);});
  };
  const close=()=>{ov.remove();document.removeEventListener('keydown',esc);};
  const esc=e=>{if(e.key==='Escape')close();};
  x.onclick=close;
  document.addEventListener('keydown',esc);
  document.body.appendChild(ov);
}

// ===== 🔬 Field-tested speed (owner_bench.csv — SM's own benchmark runs) =====
// One CSV row = one test. site_page (= brand / CSV name) + site_model (the EXACT `model` cell of that CSV) say which
// chip it belongs to; both blank = the machine has no row on the site (iPhone, MacBook...). No name guessing here.
// notes: text inside [square brackets] is for us and is never shown on the page.
// attachBench(rows) adds d.bench=[tests] and makes the row findable by typing "field-tested"; benchRow(d) = panel row.
// If the file can't be loaded the page simply works without it.
export async function attachBench(list){
  try{
    const res=await fetch('owner_bench.csv',{cache:'no-cache'}); if(!res.ok) return;
    const rows=parseCSV(await res.text()), head=rows.shift().map(h=>h.trim());
    const at=new Map();
    for(const r of rows){
      const t=Object.fromEntries(head.map((h,i)=>[h,(r[i]||'').trim()]));
      if(!t.site_model||!t.speedometer31) continue;
      const k=t.site_page+'|'+t.site_model; if(!at.has(k)) at.set(k,[]); at.get(k).push(t);
    }
    for(const d of list){
      const b=at.get(d.brand+'|'+d.m);
      if(b){ d.bench=b; d.aliases=((d.aliases||'')+' field-tested').trim(); }
    }
  }catch(e){}
}
export function benchRow(d){
  if(!d.bench) return '';
  const pub=t=>t.notes.replace(/\s*\[[^\]]*\]/g,'').trim();
  const ram=t=>t.ram_config.replace(/^(\d+) \(\1\)$/,'$1 (1 stick)').replace(/^(\d+)\s*/,'$1 GB ').trim();
  const sp=t=>(+t.speedometer31+1e-9).toFixed(1);   // 7.35 → 7.4, same as the sheet
  const named=t=>!t.model.endsWith(d.m);      // grouped chip or a variant: say which machine was tested
  const tests=d.bench.map((t,i,a)=>{
    const n=pub(t);
    return '<div class="bt" style="margin-bottom:5px">'+(named(t)&&!(i&&a[i-1].model===t.model)?escH(t.model)+'<br>':'')+
      '<b>Speedometer '+sp(t)+'</b>'+(t.webxprt5?' · WebXPRT '+escH(t.webxprt5):'')+(t.passmark?' · PassMark '+escH(t.passmark):'')+
      '<br><span style="font-size:11.5px;color:var(--dim)">'+[t.cpu||t.cpu_gen,ram(t),n].filter(Boolean).map(escH).join(' · ')+'</span></div>';
  }).join('');
  const deep=d.bench.map(t=>'<b>'+sp(t)+'</b>: '+
      [t.ram_type,t.storage,t.os,t.browser,t.date].filter(Boolean).map(escH).join(' · ')).join('<br>')+
    '<br><br>Our own runs on real machines: Speedometer 3.1 and WebXPRT 5 in the browser, higher = faster. '+
    'Rough scale from these tests: about 8 = 3rd-gen i5 · 10 = 4th-gen i5 · 16–18 = 8th-gen quad-core · 25–32 = 12th gen · 33–37 = Core Ultra 5. '+
    'Two runs on one laptop can differ by about 20%, so ignore small gaps.';
  return '<div class="row bench"><div class="k">🔬 Field-tested speed <span class="infoBtn" style="text-transform:none" title="how it was tested" onclick="const d=this.closest(&quot;.row&quot;).querySelector(&quot;.deep&quot;);d.style.display=d.style.display===&quot;block&quot;?&quot;none&quot;:&quot;block&quot;">ⓘ</span></div>'+
    '<div class="v">'+tests+'<div class="deep">'+deep+'</div></div></div>';
}

// Load a CSV file and return an array of model objects using the short
// property names the renderers expect (m, y, col, gen, ram, ...).
export async function loadCSV(url){
  // no-cache = always revalidate against the server's ETag, so a CSV edit shows up on
  // the next normal refresh instead of being masked by a stale browser-cached copy
  // (cheap 304 when unchanged, fresh download only when the file actually changed).
  const res=await fetch(url,{cache:'no-cache'});
  if(!res.ok) throw new Error('Could not load '+url+' ('+res.status+')');
  const rows=parseCSV(await res.text());
  const head=rows.shift();
  const idx=Object.fromEntries(head.map((h,i)=>[h.trim(),i]));
  const get=(r,k)=>{const v=r[idx[k]];return v===undefined?'':v.trim();};
  return rows.map(r=>{
    const o={
      brand:get(r,'brand'), series:get(r,'series'),
      m:get(r,'model'), size:get(r,'size'), cpu:get(r,'cpu'), gen:get(r,'gen'),
      ram:get(r,'ram'), slots:get(r,'slots'), max:get(r,'max'),
      tag:get(r,'tag')
    };
    const y=get(r,'year'); if(y) o.y=+y;
    const col=get(r,'col'); if(col) o.col=+col;
    const sold=get(r,'sold'); if(sold) o.sold=+sold;
    const w11=get(r,'w11'); if(w11!=='') o.w11=+w11; else if(o.y&&o.y<=2016) o.w11=0;   // undefined = unverified
    for(const k of ['st_25sata','st_msata','st_m2sata','st_m2nvme','st_ide','st_emmc']){
      const v=get(r,k); o[k]=v?+v:0;
    }
    o.st_m2len=get(r,'st_m2len');
    const sn=get(r,'st_note'); if(sn) o.st_note=sn;
    o.stor=genStor(o);
    const al=get(r,'aliases'); if(al) o.aliases=al;
    const pw=get(r,'pwr'); if(pw) o.pwr=pw;
    const bt=get(r,'bat'); if(bt) o.bat=bt;
    const bn=get(r,'bat_note'); if(bn) o.bat_note=bn;
    const bf=get(r,'bat_fam'); if(bf) o.bat_fam=bf;
    const ur=get(r,'url'); if(ur) o.url=ur;
    const pr=get(r,'price'); if(pr) o.price=pr;
    const pn=get(r,'price_note'); if(pn) o.price_note=pn;
    const os=get(r,'os'); if(os) o.os=os;
    const note=get(r,'note'); if(note) o.note=note;
    const rs=get(r,'rs232'); if(rs!=='') o.rs232=+rs;          // undefined = unverified
    const rn=get(r,'rs232_note'); if(rn) o.rs232_note=rn;
    const rp=get(r,'repaste'); if(rp!=='') o.rp=+rp;           // undefined = unverified
    const rpn=get(r,'repaste_note'); if(rpn) o.rp_note=rpn;
    const tp=get(r,'typ'); if(tp) o.typ=tp;                    // blank = not harvested yet
    const tpn=get(r,'typ_note'); if(tpn) o.typ_note=tpn;
    // Precision page (precision.csv) — graphics / screen columns; absent in the other CSVs = harmless
    for(const k of ['gpu','gpu_note','gpu_mxm_note','gpu_typ','gpu_typ_note','scr','scr_note']){ const v=get(r,k); if(v) o[k]=v; }
    const mx=get(r,'gpu_mxm'); if(mx!=='') o.gpu_mxm=+mx;       // undefined = unverified
    return o;
  });
}
