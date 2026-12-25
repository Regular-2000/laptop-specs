#!/usr/bin/env python3
"""eBay SOLD comps -> `price` / `price_note` for the brand CSVs.

    python3 tools/sold_build.py ebay_raw/2026-11-30_sold.json            # dry run: summary + audit CSVs
    python3 tools/sold_build.py ebay_raw/2026-11-30_sold.json --write    # also writes dell/thinkpad/hp .csv + ebay_prices.csv

Raw file = one ONE-download dump of page-1 SOLD searches (US-only, cat 177, 240/page, end date recent first).
All pulls are pooled and de-duplicated by item id, then each grid row takes the titles its regexes match
(row_map.csv `must`/`exclude`, widened below for shared rows). Only `ok` listings feed the IQR:
  used / refurbished condition, single unit, RAM or SSD stated, not stripped, not for parts,
  not a lot, not a multi-variation price range, CPU not older than the row allows,
  and not "Best Offer accepted" (eBay shows the ASKING price for those, not what it sold for).
Price = item price without shipping. Quartiles = linear interpolation (same as numpy default).
"""
import csv, io, json, os, re, sys, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from typ_build import DROP, NO_RAM, NO_SSD, ram_of, ssd_of, row_min_gen, title_gen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL_N = 10          # n >= this -> "Real eBay sold IQR"
THIN_N = 5           # THIN_N..REAL_N-1 -> "Real eBay sold IQR ... thin sample"; below -> not written

D_EXC = r'\binspiron\b|\bvostro\b|\bprecision\b|\boptiplex\b|\bxps\b|\brugged\b'
def lat(m, extra=''):
    return (r'\blatitude\b.*\b%s\b|\b%s\b.*\blatitude\b' % (m, m), D_EXC + extra)
def tp(series, g, alts=()):
    th = {3: 'rd', 4: 'th', 5: 'th', 6: 'th', 7: 'th', 10: 'th', 11: 'th', 12: 'th', 13: 'th'}.get(g, 'th')
    gen = r'(\bgen\s*%d\b|\b%d%s\s*gen\b|\bg%d\b)' % (g, g, th, g)
    pats = [r'\b%s\b.*%s|%s.*\b%s\b' % (series, gen, gen, series)]
    for s2, g2 in alts:
        gen2 = r'(\bgen\s*%d\b|\b%d\w\w\s*gen\b|\bg%d\b)' % (g2, g2, g2)
        pats.append(r'\b%s\b.*%s|%s.*\b%s\b' % (s2, gen2, gen2, s2))
    return '|'.join(pats)

# (brand, csv model) -> (must, exclude, what was sampled)
ROWS = {}
for m in ['5431', '5531', '5421', '5521', '5411', '5511', '5401', '5501', '5491', '5591',
          '5430', '5530', '5330', '5440', '5540', '5340', '5450', '5550', '5350',
          '7430', '7330', '7440', '7340', '7450', '7350', '3440', '3540', '3450', '3550', '3430', '3530', '3330',
          '9430', '9440', '9450', '9330']:
    ex = r'|\b2[- ]?in[- ]?1\b' if m[0] in '357' and m[1] in '45' else ''
    if m == '5430': ex += r'|\be5430\b'
    if m == '7440': ex += r'|\be7440\b'
    if m in ('7350', '7340', '7330'): ex += r'|\bdetachable\b|\b2[- ]?in[- ]?1\b|\b2/1\b|\b2in1\b'   # rows are the clamshell
    ROWS[('dell', m)] = lat(m, ex) + ('',)
for m, pat in (('Pro Plus 14', r'\bpro\s*14\s*plus\b|\bpro\s*plus\s*14\b|\bpb14250\b'),
               ('Pro Plus 16', r'\bpro\s*16\s*plus\b|\bpro\s*plus\s*16\b|\bpb16250\b'),
               ('Pro Plus 13', r'\bpro\s*13\s*plus\b|\bpro\s*plus\s*13\b|\bpb13250\b')):
    ROWS[('dell', m)] = (pat, r'\bpremium\b|\bmax\b|\bessential\b', '')
T = 'thinkpad'
ROWS[(T, 'T14 Gen 3 / T14s Gen 3 / T15 Gen 3 / T16 Gen 1')] = (tp('t14', 3), r'\bt14s\b|\bgen\s*3\d', 'T14 Gen 3 titles; T14s / T16 vary')
ROWS[(T, 'T14 Gen 4 / T14s Gen 4 / T16 Gen 2')] = (tp('t14', 4), r'\bt14s\b|\bgen\s*4\d', 'T14 Gen 4 titles; T14s / T16 vary')
ROWS[(T, 'T14 Gen 5 / T14s Gen 5 / T16 Gen 3')] = (tp('t14', 5), r'\bt14s\b|\bgen\s*5\d', 'T14 Gen 5 titles; T14s / T16 vary')
for g in (10, 11, 12, 13):
    ROWS[(T, 'X1 Carbon Gen %d' % g)] = (r'\bx1\s*carbon\b.*(\bgen\s*%d\b|\b%dth\s*gen\b|\bg%d\b)|(\bgen\s*%d\b|\b%dth\s*gen\b).*\bx1\s*carbon\b' % (g, g, g, g, g), r'\byoga\b|\bgen\s*%d\d' % g, '')
ROWS[(T, 'L14 Gen 3 / L15 Gen 3')] = (tp('l14', 3, [('l15', 3)]), r'\bl14s\b|\bgen\s*3\d', 'L14 + L15 Gen 3 titles')
ROWS[(T, 'L14 Gen 4 / L15 Gen 4')] = (tp('l14', 4, [('l15', 4)]), r'\bl14s\b|\bgen\s*4\d', 'L14 + L15 Gen 4 titles')
ROWS[(T, 'L14 Gen 5 / L16 Gen 1')] = (tp('l14', 5, [('l16', 1)]), r'\bl14s\b|\bgen\s*5\d|\bgen\s*1\d', 'L14 Gen 5 + L16 Gen 1 titles')
ROWS[(T, 'E14 Gen 4 / E15 Gen 4')] = (tp('e14', 4, [('e15', 4)]), r'\be14s\b|\bgen\s*4\d', 'E14 + E15 Gen 4 titles')
ROWS[(T, 'E14 Gen 5 / E16 Gen 1')] = (tp('e14', 5, [('e16', 1)]), r'\be14s\b|\bgen\s*5\d|\bgen\s*1\d', 'E14 Gen 5 + E16 Gen 1 titles')
ROWS[(T, 'E14 Gen 6 / E16 Gen 2')] = (tp('e14', 6, [('e16', 2)]), r'\be14s\b|\bgen\s*6\d|\bgen\s*2\d', 'E14 Gen 6 + E16 Gen 2 titles')
for g in (3, 4):
    ROWS[(T, 'P14s Gen %d' % g)] = (tp('p14s', g), r'\bgen\s*%d\d' % g, '')
for g in (3, 4, 5):
    ROWS[(T, 'X13 Gen %d' % g)] = (tp('x13', g), r'\bx13s\b|\byoga\b|\bgen\s*%d\d' % g, '')
ROWS[(T, 'P1 Gen 5 / P16 Gen 1 / P16s / P15v')] = (tp('p1', 5), r'\bp1s\b|\bgen\s*5\d', 'P1 Gen 5 titles; P16 / P16s / P15v vary')
ROWS[(T, 'P1 Gen 6 / P16 Gen 2 / P16s Gen 2')] = (tp('p1', 6), r'\bp1s\b|\bgen\s*6\d', 'P1 Gen 6 titles; P16 / P16s vary')
ROWS[(T, 'P1 Gen 7 / P16s Gen 3 / P14s Gen 5')] = (tp('p1', 7), r'\bp1s\b|\bgen\s*7\d', 'P1 Gen 7 titles; P16s / P14s vary')
H = 'hp'
for g in ('G9', 'G10', 'G11'):
    a = '860' 
    ROWS[(H, '840 %s / 860 %s' % (g, g))] = (r'\b(840|860)\s*%s\b' % g, r'\bx360\b|\baero\b', '840 + 860 %s titles' % g)
    ROWS[(H, '845 %s / 865 %s' % (g, g))] = (r'\b(845|865)\s*%s\b' % g, r'\bx360\b', '845 + 865 %s titles' % g)
    ROWS[(H, '1040 %s' % g)] = (r'\b1040\s*%s\b' % g, r'', '')
ROWS[(H, '440 G9 / 450 G9')] = (r'\b(440|450)\s*g9\b', r'\bx360\b', '440 + 450 G9 titles')
ROWS[(H, '440 G10 / 450 G10')] = (r'\b(440|450)\s*g10\b', r'\bx360\b', '440 + 450 G10 titles')
ROWS[(H, '440 G11 / 460 G11')] = (r'\b(440|460)\s*g11\b', r'\bx360\b', '440 + 460 G11 titles')
ROWS[(H, 'Firefly 14 G9 / 16 G9')] = (r'\bfirefly\b\s*(14|16)?\s*(inch\s*)?g9\b', r'', 'Firefly 14 + 16 G9 titles')
ROWS[(H, 'Firefly 14 G10 / 16 G10')] = (r'\bfirefly\b\s*(14|16)?\s*(inch\s*)?g10\b', r'', 'Firefly 14 + 16 G10 titles')
# ---- sitting 2 (2018–2021 gen-8+ key rows) ----
for m in ['5490', '5590', '5400', '5500', '5410', '5510', '5420', '5520', '5300', '5310', '5320', '7390', '7290', '7490',
          '7400', '7300', '7410', '7310', '7420', '7320', '3400', '3500', '3590', '3410', '3420', '3520', '3310',
          '9410', '9420', '9510', '9520']:
    ex = r'|\b2[- ]?in[- ]?1\b' if m[0] in '357' and m[1] in '45' else ''
    if m in ('7390', '7400', '7410', '5300', '5310', '9410', '9510'): ex += r'|\b2[- ]?in[- ]?1\b|\b2/1\b'   # convertibles: own rows below, or none
    if m == '3310': ex += r'|\b2[- ]?in[- ]?1\b|\b2/1\b'                        # 2-in-1 titles used to leak into the clamshell price
    if m == '7320': ex += r'|\bdetachable\b|\b2[- ]?in[- ]?1\b|\b2/1\b|\b2in1\b'
    ROWS[('dell', m)] = lat(m, ex) + ('',)
# 2-in-1s with their own row (2026-12-25): same pulls as the clamshell, 2-in-1 titles only; Chromebook versions left out
TWO = r'\b2[- ]?in[- ]?1\b|\b2/1\b|\bconvertible\b|\bdetachable\b'
for m in ['3310', '5290', '5300', '5310', '7400']:
    ROWS[('dell', m + ' 2-in-1')] = (r'^(?=.*\blatitude\b)(?=.*\b%s\b)(?=.*(?:%s))' % (m, TWO), D_EXC + r'|\bchrome(book)?\b', '')
ROWS[(T, 'T480 / T480s / T580')] = (r'\bt[45]80\b', r'\bt480s\b|\bt470\b|\bt490\b', 'T480 + T580 titles; T480s not sampled')
ROWS[(T, 'T490 / T490s / T495 / T590')] = (r'\bt49[05]\b|\bt590\b', r'\bt490s\b|\bt480\b|\bt14\b', 'T490 / T495 / T590 titles; T490s not sampled')
ROWS[(T, 'T14 Gen 1 / T14s Gen 1 / T15')] = (tp('t14', 1), r'\bt14s\b|\bgen\s*1\d', 'T14 Gen 1 titles; T14s / T15 vary')
ROWS[(T, 'T14 Gen 2 / T14s Gen 2 / T15 Gen 2')] = (tp('t14', 2), r'\bt14s\b|\bgen\s*2\d', 'T14 Gen 2 titles; T14s / T15 vary')
ROWS[(T, 'X280')] = (r'\bx280\b', r'\bx270\b|\bx390\b|\byoga\b', '')
ROWS[(T, 'X390 / X395')] = (r'\bx39[05]\b', r'\bx280\b|\byoga\b', 'X390 + X395 titles')
for g in (1, 2):
    ROWS[(T, 'X13 Gen %d' % g)] = (tp('x13', g), r'\bx13s\b|\byoga\b|\bgen\s*%d\d' % g, '')
    ROWS[(T, 'L14 Gen %d / L15 Gen %d' % (g, g))] = (tp('l14', g, [('l15', g)]), r'\bl14s\b|\bgen\s*%d\d' % g, 'L14 + L15 Gen %d titles' % g)
    ROWS[(T, 'P14s Gen %d' % g)] = (tp('p14s', g), r'\bgen\s*%d\d' % g, '')
ROWS[(T, 'L480 / L580')] = (r'\bl[45]80\b', r'\bl470\b|\bl490\b', 'L480 + L580 titles')
ROWS[(T, 'L490 / L590')] = (r'\bl[45]90\b', r'\bl480\b|\bl14\b', 'L490 + L590 titles')
ROWS[(T, 'E480 / E580 / E485 / E585')] = (r'\be[45]8[05]\b', r'\be470\b|\be490\b', 'E480 / E580 / E485 / E585 titles')
ROWS[(T, 'E490 / E590 / E495 / E595')] = (r'\be[45]9[05]\b', r'\be480\b|\be14\b', 'E490 / E590 / E495 / E595 titles')
ROWS[(T, 'P52 / P72 / P52s')] = (r'\bp52s?\b|\bp72\b', r'\bp53\b|\bp51\b', 'P52 / P52s / P72 titles')
ROWS[(T, 'P53 / P73 / P43s / P53s')] = (r'\bp53s?\b|\bp73\b|\bp43s\b', r'\bp52\b|\bp15\b', 'P53 / P53s / P73 / P43s titles')
for g in (6, 7, 8, 9):
    ROWS[(T, 'X1 Carbon Gen %d' % g)] = (r'\bx1\s*carbon\b.*(\bgen\s*%d\b|\b%dth\s*gen\b|\bg%d\b)|(\bgen\s*%d\b|\b%dth\s*gen\b).*\bx1\s*carbon\b' % (g, g, g, g, g), r'\byoga\b|\bgen\s*%d\d' % g, '')
for g in (1, 2, 3, 4, 5):
    ROWS[(T, 'X1 Extreme Gen %d' % g)] = (r'\bx1\s*extreme\b.*(\bgen\s*%d\b|\b%d\w\w\s*gen\b|\bg%d\b)|(\bgen\s*%d\b|\b%d\w\w\s*gen\b).*\bx1\s*extreme\b' % (g, g, g, g, g), r'\bgen\s*%d\d' % g, '')
ROWS[(T, 'P1 Gen 1 / P1 Gen 2')] = (tp('p1', 1) + '|' + tp('p1', 2), r'\bp1s\b|\bgen\s*[12]\d', 'P1 Gen 1 + Gen 2 titles')
ROWS[(T, 'P1 Gen 3 / P15 / P17 / P15s')] = (tp('p1', 3), r'\bp1s\b|\bgen\s*3\d', 'P1 Gen 3 titles; P15 / P17 / P15s vary')
ROWS[(T, 'P1 Gen 4 / P15 Gen 2 / P17 Gen 2')] = (tp('p1', 4), r'\bp1s\b|\bgen\s*4\d', 'P1 Gen 4 titles; P15 / P17 Gen 2 vary')
for g in ('G5', 'G6', 'G7', 'G8'):
    nm = '830 %s / 840 %s / 850 %s' % (g, g, g) + (' / 840 Aero G8' if g == 'G8' else '')
    ROWS[(H, nm)] = (r'\b(830|840|850)\s*%s\b' % g, r'\bx360\b', '830 / 840 / 850 %s titles' % g)
for g in ('G6', 'G7', 'G8'):
    ROWS[(H, '440 %s / 450 %s' % (g, g))] = (r'\b(440|450)\s*%s\b' % g, r'\bx360\b', '440 + 450 %s titles' % g)
for g in ('G4', 'G5', 'G7'):
    ROWS[(H, '640 %s' % g)] = (r'\b640\s*%s\b' % g, r'', '')
    ROWS[(H, '650 %s' % g)] = (r'\b650\s*%s\b' % g, r'', '')
ROWS[(H, '745 G5 / 755 G5')] = (r'\b(745|755)\s*g5\b', r'', '745 + 755 G5 titles')
ROWS[(H, '745 G6')] = (r'\b745\s*g6\b', r'', '')
ROWS[(H, '835 G7 / 845 G7 / 855 G7')] = (r'\b(835|845|855)\s*g7\b', r'\bx360\b', '835 / 845 / 855 G7 titles')
ROWS[(H, '835 G8 / 845 G8 / 855 G8')] = (r'\b(835|845|855)\s*g8\b', r'\bx360\b', '835 / 845 / 855 G8 titles')
ROWS[(H, 'Firefly 14 G7 / 15 G7')] = (r'\bfirefly\b\s*(14|15)?\s*(inch\s*)?g7\b', r'', 'Firefly 14 + 15 G7 titles')
ROWS[(H, 'Firefly 14 G8 / 15 G8')] = (r'\bfirefly\b\s*(14|15)?\s*(inch\s*)?g8\b', r'', 'Firefly 14 + 15 G8 titles')
ROWS[(H, 'x360 1030 G7 / 1040 G7')] = (r'\b(1030|1040)\s*g7\b', r'', 'x360 1030 + 1040 G7 titles')
ROWS[(H, 'x360 1030 G8 / 1040 G8')] = (r'\b(1030|1040)\s*g8\b', r'', 'x360 1030 + 1040 G8 titles')
for g in ('G1', 'G2', 'G3', 'G4'):
    ROWS[(H, 'Dragonfly %s' % g)] = (r'\bdragonfly\b.*\b%s\b' % g, r'\bchromebook\b|\bfolio\b|\bmax\b|\bpro\b', '')
ROWS[(H, 'ZBook 15 G5 / 17 G5 / Studio G5')] = (r'\bzbook\b.*\b(15|17|studio)\s*g5\b', r'\bfirefly\b|\b15u\b|\b15v\b', 'ZBook 15 / 17 / Studio G5 titles')
ROWS[(H, 'ZBook 15 G6 / 17 G6')] = (r'\bzbook\b.*\b(15|17)\s*g6\b', r'\bfirefly\b|\b15u\b|\b15v\b', 'ZBook 15 + 17 G6 titles')
ROWS[(H, 'Fury 15 G7 / 17 G7 / Power G7')] = (r'\b(fury|power)\b\s*(15|17)?\s*(inch\s*)?g7\b', r'', 'Fury 15 / 17 + Power G7 titles')
ROWS[(H, 'Fury 15 G8 / 17 G8 / Power G8 / Studio G8')] = (r'\b(fury|power|studio)\b\s*(15|17)?\s*(inch\s*)?g8\b', r'', 'Fury / Power / Studio G8 titles')
ROWS[(H, 'Fury 16 G9 / Power 15.6 G9 / Studio 16 G9')] = (r'\b(fury|power|studio)\b\s*(15\.6|16)?\s*(inch\s*)?g9\b', r'', 'Fury / Power / Studio G9 titles')
ROWS[(H, 'Fury 16 G10 / Power G10 / Studio 16 G10')] = (r'\b(fury|power|studio)\b\s*(15\.6|16)?\s*(inch\s*)?g10\b', r'', 'Fury / Power / Studio G10 titles')
R_EXC = r'\binspiron\b|\bvostro\b|\bprecision\b|\boptiplex\b|\bxps\b'
ROWS[('dell', '5424 Rugged')] = (r'\b5424\b|\b5420\b.*\brugged\b|\brugged\b.*\b5420\b', R_EXC, '5424 + 5420 Rugged titles')
ROWS[('dell', '5430 Rugged')] = (r'\b5430\b.*\brugged\b|\brugged\b.*\b5430\b', R_EXC, '')
ROWS[('dell', '7424 Rugged Ext.')] = (r'\b7424\b', R_EXC, '')
ROWS[('dell', '7330 Rugged Ext.')] = (r'\b7330\b.*\brugged\b|\brugged\b.*\b7330\b', R_EXC, '')
ROWS[('dell', '7230 Rugged Tab.')] = (r'\b7230\b', R_EXC, '')
ROWS[('dell', '7220 Rugged Tab.')] = (r'\b7220(ex)?\b', R_EXC, '')
ROWS[('dell', '7030 Rugged Tab.')] = (r'\b7030\b.*\b(rugged|tablet)\b|\b(rugged|tablet)\b.*\b7030\b', R_EXC + r'|\boptiplex\b', '')
ROWS[('dell', 'Pro Rugged 13')] = (r'\bpro\s*rugged\s*13\b|\bra13250\b', R_EXC, '')
ROWS[('dell', 'Pro Rugged 14')] = (r'\bpro\s*rugged\s*14\b|\brb14250\b', R_EXC, '')
ROWS[(H, 'Firefly 14 G11 / Fury 16 G11')] = (r'\bfirefly\b\s*(14|16)?\s*(inch\s*)?g11\b', r'', 'Firefly G11 titles; Fury 16 G11 not sampled')

LAT_TOK = re.compile(r'(?<![-\w.])([3579][345]\d[01])(?![\w])')
USED = re.compile(r'pre-owned|used|refurbished', re.I)
NOBATT = re.compile(r'\bno\s*(batt|battery)\b|\bw/?o\s*batt', re.I)
DEFECT = re.compile(r'bad\s+(battery|batt|usb|screen|lcd|keyboard|key|hinge|port|camera|speaker|audio|touchpad|trackpad|right usb|left usb)|'
                    r'battery (issue|problem|needs|service)|service battery|\bdefect|damage|\bdmg\b|crack|dead pixel|'
                    r'lines? on (screen|display)|\bissues?\b|no wifi|missing key|broken', re.I)
COREM = re.compile(r'\bcore\s*m\b|\bm[357]?-?\s?[56]y\d\d', re.I)

def q(vals, p):
    s = sorted(vals); k = (len(s) - 1) * p; f = int(k); c = min(f + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)

def classify(it, brand, model, cpu):
    t = it['t']; cond = it.get('cond', '')
    if brand == 'dell' and re.match(r'^\d{4}( 2-in-1)?$', model):
        others = {x for x in LAT_TOK.findall(t) if x != model[:4]}
        if others: return 'multi_model'
    if re.search(r'parts', cond, re.I) or re.search(r'for parts|parts only|parts/repair|not working|\bas[- ]is\b|broken|no post|no boot|no power|cracked|bios lock|locked|🔒|bios pass', t, re.I): return 'parts'
    if DROP.search(t): return 'lot_or_range'
    if ' to ' in it.get('praw', ''): return 'variation'
    if not USED.search(cond): return 'new_openbox'
    if NO_RAM.search(t) or NO_SSD.search(t): return 'stripped'
    if NOBATT.search(t): return 'nobatt'
    if DEFECT.search(t): return 'defect'
    mg = row_min_gen(cpu); tg = title_gen(t)
    if tg is None and COREM.search(t): tg = 5
    if mg and tg and tg < mg: return 'older_cpu'
    if mg and mg >= 12 and tg is None and re.search(r'\bhdd\b|\bhard drive\b|\bdvd', t, re.I): return 'older_cpu'
    if ram_of(t) is None and ssd_of(t) is None: return 'specless'
    if it.get('bo'): return 'best_offer'
    return 'ok'

def strip_old(note):
    n = note
    for _ in range(4):
        n = re.sub(r'^\s*Real eBay sold IQR,[^)]*\)\.?\s*', '', n)
        n = re.sub(r'^\s*Est\. \(calibrated[^)]*\)\.?\s*', '', n)
        n = re.sub(r'^\s*Est\. cross-checked[^)]*\)\.?\s*', '', n)
        n = re.sub(r'^\s*\([^)]*(sampled|titles)[^)]*\)\.?\s*', '', n)
        n = re.sub(r'^\s*[\w ]+ titles\.\s*', '', n)
        n = re.sub(r'^\s*Nov 2026: [^.]*\.\s*', '', n)
        n = re.sub(r'^\s*Est\. (2025 rename)', r'\1', n)
    n = re.sub(r';\s*eBay runs barely below refurb retail', '', n)
    n = re.sub(r'\s*Same-day sibling [^—]*—[^.]*\.', '', n)
    return n.strip()

def main():
    paths = [a for a in sys.argv[1:] if not a.startswith('--')]; write = '--write' in sys.argv
    pool = {}; dates = []; npulls = 0
    for path in paths:                                   # several sittings pool into one sample
        d = json.load(open(path, encoding='utf-8')); dates.append(d['date'])
        for p in d['pulls']:
            npulls += 1
            if p.get('status') != 200: continue
            for it in p['items']:
                if it.get('fw'): continue                # "results matching fewer words"
                pool.setdefault(it['id'], dict(it, q=p['q']))
    date = max(dates); path = paths[-1]
    mon = {'01':'Jan','02':'Feb','03':'Mar','04':'Apr','05':'May','06':'Jun','07':'Jul','08':'Aug','09':'Sep','10':'Oct','11':'Nov','12':'Dec'}[date[5:7]] + ' ' + date[:4]
    items = list(pool.values())
    print('files:', len(paths), ' pulls:', npulls, ' unique sold items:', len(items))
    csvs = {b: list(csv.reader(io.StringIO(open(os.path.join(ROOT, b + '.csv'), encoding='utf-8', newline='').read()))) for b in ('dell', 'thinkpad', 'hp')}
    idx = {}
    for b, rows in csvs.items():
        Hh = rows[0]
        for r in rows[1:]: idx[(b, r[Hh.index('model')])] = r
    audit = []; summ = []
    for (b, model), (must, exc, sampled) in ROWS.items():
        r = idx.get((b, model))
        if not r: print('!! no grid row', b, model); continue
        Hh = csvs[b][0]; cpu = r[Hh.index('cpu')]
        mre = re.compile(must, re.I); ere = re.compile(exc, re.I) if exc else None
        cls = collections.Counter(); ok = []; dates = []
        for it in items:
            t = it['t']
            if not mre.search(t) or (ere and ere.search(t)): continue
            c = classify(it, b, model, cpu); cls[c] += 1
            audit.append([date, b, model, c, it['price'], it.get('ship'), it['sold'], it.get('cond', ''), it['id'], it['q'], t])
            if c == 'ok': ok.append(it['price']); dates.append(it['sold'])
        n = len(ok)
        row = dict(brand=b, model=model, n=n, p25='', median='', p75='', seen=sum(cls.values()),
                   classes=' '.join('%s=%d' % kv for kv in sorted(cls.items())), old_price=r[Hh.index('price')],
                   old_note=r[Hh.index('price_note')][:60], sampled=sampled)
        if n:
            row.update(p25=round(q(ok, .25)), median=round(q(ok, .5)), p75=round(q(ok, .75)))
        summ.append(row)
        print('%-8s %-42s n=%-3d IQR %s–%s med %s | was %-11s | %s' % (b, model[:42], n, row['p25'], row['p75'], row['median'], row['old_price'], row['classes']))
        if write and n >= THIN_N:
            iP, iN = Hh.index('price'), Hh.index('price_note')
            tail = strip_old(r[iN])
            thin = ', thin sample' if n < REAL_N else ''
            head = 'Real eBay sold IQR, %s (n=%d%s, median $%d; used/refurb single units, excl. shipping)' % (mon, n, thin, row['median'])
            if sampled: head += ' (%s)' % sampled
            r[iP] = '$%d–%d' % (row['p25'], row['p75'])
            r[iN] = head + '. ' + tail if tail else head + '.'
    if write:                                            # Latitude 5xx1: compare with the 5xx0 sibling from the same pool
        res = {(x['brand'], x['model']): x for x in summ}
        iP, iN, iM = csvs['dell'][0].index('price'), csvs['dell'][0].index('price_note'), csvs['dell'][0].index('model')
        for r in csvs['dell'][1:]:
            m = r[iM]
            if re.match(r'^5[45]\d1$', m) and res.get(('dell', m), {}).get('n', 0) >= THIN_N:
                sib = res.get(('dell', m[:3] + '0'))
                if sib and sib['n'] >= THIN_N:
                    diff = res[('dell', m)]['median'] - sib['median']
                    r[iN] = r[iN].rstrip() + ' Same-day sibling %s: $%d–%d (median $%d) — the %s sells about $%d %s at the median.' % (
                        sib['model'], sib['p25'], sib['p75'], sib['median'], m, abs(diff), 'higher' if diff >= 0 else 'lower')
    base = path[:-5]
    with open(base + '_classified.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['date', 'brand', 'row', 'class', 'price', 'ship', 'sold', 'cond', 'item_id', 'query', 'title']); w.writerows(audit)
    with open(base + '_summary.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0].keys()), lineterminator='\n'); w.writeheader(); w.writerows(summ)
    if write:
        for b, rows in csvs.items():
            out = io.StringIO(); csv.writer(out, lineterminator='\n').writerows(rows)
            open(os.path.join(ROOT, b + '.csv'), 'w', encoding='utf-8', newline='').write(out.getvalue())
        pp = os.path.join(ROOT, 'ebay_prices.csv')
        keep = [x for x in csv.reader(open(pp, encoding='utf-8', newline='')) if not (x and x[0] == date and x[2].startswith('sold pool'))]
        with open(pp, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n'); w.writerows(keep)
            for s in summ:
                if s['n'] >= THIN_N: w.writerow([date, s['brand'], 'sold pool ' + date, s['model'], s['n'], s['p25'], s['median'], s['p75']])
        print('written')

if __name__ == '__main__': main()
