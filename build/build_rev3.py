#!/usr/bin/env python3
"""Build en_rev_data3.lua from CC-CEDICT (zh->en directly). Fills the gaps
left by rev_data (demo lexicon) and en_rev_data2 (ECDICT inversion):
single characters and variant words that English->Chinese dictionaries
never list as glosses."""
import gzip, re, sys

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
luna_dict_simp = set()
essay_w = {}
for line in open('/tmp/essay.txt', encoding='utf-8'):
    parts = line.rstrip('\n').split('\t')
    if len(parts) >= 2:
        try:
            essay_w[to_simp(parts[0])] = int(parts[1])
        except ValueError:
            pass
for path, has_hdr in (('/tmp/luna_dict.yaml', True), ('/tmp/essay.txt', False)):
    started = not has_hdr
    for line in open(path, encoding='utf-8'):
        if has_hdr and line.strip() == '...':
            started = True
            continue
        if not started or not line.strip():
            continue
        w = line.split('\t')[0].strip()
        if w:
            luna_simp.add(to_simp(w))
            if has_hdr:
                luna_dict_simp.add(to_simp(w))

have = set()
for p in ('/home/hatch/workspace/rime-pack/sentence/pkg/lua/en_rev_data.lua',
          '/home/hatch/workspace/rime-pack/sentence/pkg/lua/en_rev_data2.lua'):
    have |= set(re.findall(r'\["([^"]+)"\]', open(p, encoding='utf-8').read()))
print('already covered:', len(have), file=sys.stderr)

SKIP_START = ('surname', 'abbr', 'old variant', 'archaic variant', 'see ', 'CL:')
PAREN = re.compile(r'^\([^)]*\)\s*')
WORD = re.compile(r"^[a-z][a-z\-]*$")

def gloss_of(defs):
    out = []
    for d in defs:
        if not d or d.startswith(SKIP_START):
            continue
        if d.startswith('variant of'):
            continue
        d = PAREN.sub('', d).strip()
        if d.startswith('to '):
            d = d[3:]
        frag = re.split(r'[;,]', d)[0].strip()
        words = frag.split()
        if not words or not words[0][0].islower():
            continue
        take = []
        for w in words[:2]:
            if WORD.match(w):
                take.append(w)
            else:
                break
        if len(take) == 2 and take[1] in ('of', 'to', 'in', 'on', 'for', 'with'):
            take = take[:1]
        g = ' '.join(take)
        if g and g not in out:
            out.append(g)
        if len(out) >= 2:
            break
    return out

entries = {}
variants = {}
LINE = re.compile(r'^(\S+) (\S+) \[([^\]]*)\] /(.*)/$')
with gzip.open('/tmp/cedict.gz', 'rt', encoding='utf-8') as f:
    for line in f:
        if line.startswith('#'):
            continue
        m = LINE.match(line.rstrip('\n'))
        if not m:
            continue
        simp = m.group(2)
        defs = m.group(4).split('/')
        if len(simp) > 3:
            continue
        if len(simp) > 1 and simp not in luna_simp:
            continue
        # 3-char words: keep only real dictionary words or reasonably
        # weighted essay entries; rarer 3-char candidates fall back to
        # the per-piece gloss in en_sent.lua
        if len(simp) == 3 and simp not in luna_dict_simp and essay_w.get(simp, 0) < 1000:
            continue
        if simp in have:
            continue
        for d in defs:
            if d.startswith('variant of'):
                mm = re.search(r'\|([^[\]]+)\[', d)
                if mm:
                    variants.setdefault(simp, mm.group(1))
        g = gloss_of(defs)
        if g:
            entries.setdefault(simp, g)

# resolve variants to their target's gloss (from any layer)
merged = {}
for p in ('/home/hatch/workspace/rime-pack/sentence/pkg/lua/en_rev_data.lua',
          '/home/hatch/workspace/rime-pack/sentence/pkg/lua/en_rev_data2.lua'):
    for k, vs in re.findall(r'\["([^"]+)"\] = \{([^}]*)\}', open(p, encoding='utf-8').read()):
        merged[k] = re.findall(r'"([^"]*)"', vs)
merged.update(entries)
for k, tgt in variants.items():
    if k not in entries and tgt in merged:
        entries[k] = merged[tgt][:2]

entries['参予'] = ['participation']  # variant of 参与 absent from CC-CEDICT
print('rev3 terms:', len(entries), file=sys.stderr)
with open('/home/hatch/workspace/rime-pack/sentence/pkg/lua/en_rev_data3.lua', 'w', encoding='utf-8') as f:
    f.write('-- en_rev_data3.lua\n')
    f.write('-- zh->en annotations from CC-CEDICT (CC BY-SA). Fills single\n')
    f.write('-- characters and variant words missing from en_rev_data /\n')
    f.write('-- en_rev_data2. Lazy-loaded by en_sent.lua in reverse mode.\n')
    f.write('return {\n')
    for t in sorted(entries):
        ens = ', '.join('"%s"' % e for e in entries[t])
        f.write('  ["%s"] = {%s},\n' % (t, ens))
    f.write('}\n')

for t in ['参予', '参预', '惨狱', '璨玉', '惨', '残', '获', '霍', '参', '预', '予', '狱', '璨', '璀璨', '残留', '参加']:
    print(t, '->', entries.get(t, '(covered)' if t in have else 'MISSING'))
