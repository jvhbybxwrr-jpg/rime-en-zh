#!/usr/bin/env python3
"""Build en_rev_data2.lua: a broad zh->en map for reverse-mode annotations,
inverted from ECDICT. The curated en_rev_data (from the demo lexicon) keeps
priority; this file only fills gaps — e.g. luna candidates like 残余/参预
that never appear as a demo word's primary gloss."""
import csv, json, re, sys
from collections import defaultdict

csv.field_size_limit(sys.maxsize)
POS_RE = re.compile(r'^(?:[a-z]+\.|abbr\.|aux\.|prep\.|pron\.|conj\.|int\.|num\.|art\.|a\.|ad\.)\s*')
LABEL_RE = re.compile(r'^\[[^\]]*\]\s*')
PAREN_RE = re.compile(r'[（(][^（）()]*[）)]')
TERM_RE = re.compile(r'^[\u4e00-\u9fff]{1,5}$')
BAD = ('人名', '地名', '姓氏', '星名', '网络', '=', ':', '：', '的缩写', 'abbr')

def all_terms(translation):
    terms = []
    if not translation:
        return terms
    for line in translation.split('\\n'):
        line = line.strip()
        if not line or line.startswith('[网络]'):
            continue
        line = LABEL_RE.sub('', line)
        line = POS_RE.sub('', line)
        for chunk in re.split(r'[;；]', line):
            chunk = POS_RE.sub('', chunk.strip())
            for seg in re.split(r'[,，、/]', chunk):
                seg = LABEL_RE.sub('', seg)
                seg = PAREN_RE.sub('', seg).strip().rstrip('等').strip()
                # adjectival/adverbial glosses come as X的/X地 (悲惨的, 慢慢地);
                # the candidate word is the bare stem
                if len(seg) > 1 and seg[-1] in '的地':
                    seg = seg[:-1]
                if not seg or not TERM_RE.match(seg):
                    continue
                if any(b in seg for b in BAD):
                    continue
                if seg not in terms:
                    terms.append(seg)
    return terms

def primary_sense(translation):
    ts = all_terms(translation)
    return ts[0] if ts else None

base = json.load(open('/home/hatch/workspace/rime-pack/build/lexicon.json'))['words']
tier0 = set(w.lower() for w in base)

existing = set(re.findall(r'\["([^"]+)"\]', open('/home/hatch/workspace/rime-pack/sentence/pkg/lua/en_rev_data.lua', encoding='utf-8').read()))
print('existing rev_data terms:', len(existing), file=sys.stderr)

def frq_of(row):
    try:
        v = int(row.get('frq') or 0)
    except ValueError:
        v = 0
    return v if v > 0 else 999999

best = {}  # term -> list of (tier, mutual, frq, en)
with open('/home/hatch/workspace/rime-pack/build/ecdict.csv', newline='', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        en = (row.get('word') or '').strip().lower()
        if not re.fullmatch(r'[a-z]{2,}', en):
            continue
        frq = frq_of(row)
        if en in tier0:
            tier = 0
        elif frq <= 12000:
            tier = 1
        elif frq <= 35000:
            tier = 2
        else:
            continue
        trans = row.get('translation') or ''
        terms = all_terms(trans)
        if not terms:
            continue
        prim = terms[0]
        for t in terms:
            mutual = 0 if prim == t else 1
            slot = best.setdefault(t, [])
            slot.append((tier, mutual, frq, en))

out = {}
for t, cands in best.items():
    if t in existing:
        continue
    cands.sort()
    keep = []
    for _, _, _, en in cands:
        if en not in keep:
            keep.append(en)
        if len(keep) >= 2:
            break
    if keep:
        out[t] = keep

# Intersect with the words luna can actually produce: the luna_pinyin
# dictionary is traditional, and the candidates shown are its entries
# converted to simplified — so keep only terms in that converted set
# (single characters always stay: they are always candidates).
t2s = {}
for line in open('/tmp/TSCharacters.txt', encoding='utf-8'):
    line = line.rstrip('\n')
    if not line or '\t' not in line:
        continue
    trad, simp = line.split('\t', 1)
    simp = simp.split(' ')[0]
    if trad != simp and len(trad) == 1:
        t2s[trad] = simp

def to_simp(s):
    return ''.join(t2s.get(c, c) for c in s)

luna_simp = set()
started = False
for line in open("/tmp/luna_dict.yaml", encoding="utf-8"):
    if line.strip() == '...':
        started = True
        continue
    if not started or not line.strip():
        continue
    w = line.split('\t')[0].strip()
    if w:
        luna_simp.add(to_simp(w))
for line in open('/tmp/essay.txt', encoding='utf-8'):
    w = line.split('\t')[0].strip()
    if w:
        luna_simp.add(to_simp(w))
print('luna words (simplified):', len(luna_simp), file=sys.stderr)
essay_w = {}
for line in open('/tmp/essay.txt', encoding='utf-8'):
    parts = line.rstrip('\n').split('\t')
    if len(parts) >= 2:
        try:
            essay_w[to_simp(parts[0])] = int(parts[1])
        except ValueError:
            pass
luna_dict_simp = set()
started2 = False
for line in open('/tmp/luna_dict.yaml', encoding='utf-8'):
    if line.strip() == '...':
        started2 = True
        continue
    if not started2 or not line.strip():
        continue
    w = line.split('\t')[0].strip()
    if w:
        luna_dict_simp.add(to_simp(w))
before = len(out)
out = {t: v for t, v in out.items()
       if (len(t) == 1 or t in luna_simp)
       and (len(t) <= 3 or t in luna_dict_simp or essay_w.get(t, 0) >= 1000)}
print('after luna intersection: %d (was %d)' % (len(out), before), file=sys.stderr)

print('rev2 terms:', len(out), file=sys.stderr)
with open('/home/hatch/workspace/rime-pack/sentence/pkg/lua/en_rev_data2.lua', 'w', encoding='utf-8') as f:
    f.write('-- en_rev_data2.lua\n')
    f.write('-- Broad zh->en annotation map for reverse mode, inverted from\n')
    f.write('-- ECDICT (MIT). Fills gaps left by en_rev_data.lua (which only\n')
    f.write('-- covers the demo lexicon\'s primary glosses). Lazy-loaded by\n')
    f.write('-- en_sent.lua the first time reverse mode runs.\n')
    f.write('return {\n')
    for t in sorted(out):
        ens = ', '.join('"%s"' % e for e in out[t])
        f.write('  ["%s"] = {%s},\n' % (t, ens))
    f.write('}\n')

tests = ['残余', '参予', '参预', '惨狱', '璨玉', '惨', '残', '餐', '活', '货', '火', '获', '霍', '参与', '火车', '或', '参', '预', '予', '狱', '璨', '玉', '监狱', '悲惨', '璀璨']
rev1 = {}
for t in tests:
    print(t, '->', out.get(t, '(in rev_data)' if t in existing else 'MISSING'))
