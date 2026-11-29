#!/usr/bin/env python3
# Build RIME en_zh dict v1.1:
#  - keep all v1.0 entries (phrases, curated primary senses, english-original candidates)
#  - add multi-sense candidates from ECDICT (open-source dictionary) for old + new words
#  - expand vocabulary to 11,000 lemmas using ECDICT frequency order
#  - add irregular inflected forms (went/gone/children...) pointing at the lemma's primary sense
import csv, json, re, sys
from pathlib import Path

BUILD = Path('/home/hatch/workspace/rime-pack/build')
OUT_DIR = Path('/home/hatch/workspace/goals/english-typing-chinese-output-input-method/files/rime-en-zh-v1.1')
OUT_DIR.mkdir(parents=True, exist_ok=True)

lex = json.load(open(BUILD / 'lexicon.json', encoding='utf-8'))
base_words = lex['words']          # ordered dict en -> zh (curated, 4974)
phrases = lex['phrases']           # ordered dict 'thank you' -> zh (256)

# ---------- ECDICT ----------
csv.field_size_limit(sys.maxsize)
ecdict = {}   # lowercase word -> row (best frq wins)
with open(BUILD / 'ecdict.csv', encoding='utf-8', newline='') as f:
    for row in csv.DictReader(f):
        w = (row['word'] or '').strip()
        if not w:
            continue
        key = w.lower()
        if key not in ecdict:
            ecdict[key] = row
        else:
            # keep the row with a real frequency rank
            try:
                cur = int(ecdict[key]['frq'] or 0)
            except ValueError:
                cur = 0
            try:
                new = int(row['frq'] or 0)
            except ValueError:
                new = 0
            if cur == 0 and new > 0:
                ecdict[key] = row

POS_RE = re.compile(r'^(?:[a-z]+\.|abbr\.|aux\.|prep\.|pron\.|conj\.|int\.|num\.|art\.|a\.|ad\.)\s*')
LABEL_RE = re.compile(r'^\[[^\]]*\]\s*')
PAREN_RE = re.compile(r'[（(][^（）()]*[）)]')
ZH_RE = re.compile(r'[一-鿿]')
BAD = ('人名', '地名', '姓氏', '星名', '网络', '=', ':', '：', '的缩写', 'abbr')

def clean_senses(translation, primary, cap):
    """Extract short distinct Chinese senses from an ECDICT translation field."""
    out = []
    if not translation:
        return out
    for line in translation.split('\\n'):
        line = line.strip()
        if not line:
            continue
        line = LABEL_RE.sub('', line)
        if line.startswith('[网络]'):
            continue
        line = POS_RE.sub('', line)
        if any(b in line[:6] for b in ('[网络]',)):
            continue
        for chunk in re.split(r'[;；]', line):
            seg = chunk.split(',')[0].split('，')[0].split('、')[0].strip()
            seg = LABEL_RE.sub('', seg)
            seg = PAREN_RE.sub('', seg).strip()
            seg = seg.rstrip('等').strip()
            if not seg or seg == primary:
                continue
            if not ZH_RE.search(seg):
                continue
            if re.search(r'[A-Za-z]{2,}', seg):
                continue
            if len(seg) > 8 or len(seg) < 1:
                continue
            if any(b in seg for b in BAD):
                continue
            if seg not in out:
                out.append(seg)
            if len(out) >= cap:
                return out
    return out

def get_row(word):
    return ecdict.get(word.lower())

def extra_senses(word, primary, cap):
    row = get_row(word)
    if not row:
        return []
    return clean_senses(row.get('translation') or '', primary, cap)

def forms_of(word):
    """Irregular inflected forms from ECDICT exchange field."""
    row = get_row(word)
    if not row:
        return []
    ex = row.get('exchange') or ''
    forms = []
    for part in ex.split('/'):
        if ':' not in part:
            continue
        k, v = part.split(':', 1)
        if k in ('p', 'd', 'i', '3', 's', 'r', 't'):
            v = v.strip().lower()
            if re.fullmatch(r'[a-z]{2,}', v) and v != word.lower():
                forms.append(v)
    return forms

# ---------- select new words ----------
def frq_of(row):
    try:
        v = int(row['frq'] or 0)
    except ValueError:
        v = 0
    return v if v > 0 else 999999

candidates = []
for key, row in ecdict.items():
    if key in base_words:
        continue
    if not re.fullmatch(r'[a-z]{2,}', key):
        continue
    if not (row.get('translation') or '').strip():
        continue
    tag = row.get('tag') or ''
    frq = frq_of(row)
    if frq == 999999 and not tag:
        continue
    candidates.append((frq, key, row))
candidates.sort(key=lambda x: (x[0], x[1]))

TARGET_TOTAL = 11000
need = TARGET_TOTAL - len(base_words)
new_words = {}   # en -> primary zh
for frq, key, row in candidates:
    if len(new_words) >= need:
        break
    senses = clean_senses(row.get('translation') or '', '', 1)
    if not senses:
        continue
    primary = senses[0]
    if any(b in primary for b in ('人名', '姓氏')):
        continue
    new_words[key] = primary

print(f'base words: {len(base_words)}, new words: {len(new_words)}, total lemmas: {len(base_words)+len(new_words)}')

# ---------- emit ----------
entries = []   # (text, code, weight)

# phrases first (unchanged from v1.0)
w = 900000
for en, zh in phrases.items():
    code = en.replace(' ', '').replace('-', '').replace("'", '')
    entries.append((zh, code, w))
    w -= 100

# existing words: primary (curated), extra senses, english original
w = 800000
lemma_primary = dict(base_words)
for en, zh in base_words.items():
    entries.append((zh, en, w))
    for i, s in enumerate(extra_senses(en, zh, 3)):
        entries.append((s, en, w - 1 - i))
    w -= 10
for en in base_words:
    entries.append((en, en, 10))

# new words: primary from ECDICT, extra senses, english original
w = 749990
for en, zh in new_words.items():
    lemma_primary[en] = zh
    entries.append((zh, en, w))
    for i, s in enumerate(extra_senses(en, zh, 3)):
        if s != zh:
            entries.append((s, en, w - 1 - i))
    w -= 10
for en in new_words:
    entries.append((en, en, 10))

# inflected forms -> lemma primary sense
form_count = 0
used_codes = set(base_words) | set(new_words) | {e.replace(' ', '').replace('-', '').replace("'", '') for e in phrases}
fw = 600000
for en, zh in lemma_primary.items():
    for form in forms_of(en):
        if form in used_codes:
            continue
        used_codes.add(form)
        entries.append((zh, form, fw))
        form_count += 1
        fw -= 1

print(f'forms added: {form_count}')
print(f'total entries: {len(entries)}')

header = f'''# Rime dictionary: en_zh
# 打英文，出中文 —— 英汉反向词典（配合 en_zh.schema.yaml 使用）
# 格式: 文本<TAB>编码<TAB>权重
# v1.1: 词条 {len(base_words)+len(new_words)} 词 + {len(phrases)} 短语；多义候选与新增词条来源: ECDICT (开源词库, MIT)
---
name: en_zh
version: "1.1.0"
sort: by_weight
use_preset_vocabulary: false
...
'''
with open(OUT_DIR / 'en_zh.dict.yaml', 'w', encoding='utf-8') as f:
    f.write(header + '\n')
    for text, code, weight in entries:
        f.write(f'{text}\t{code}\t{weight}\n')

# stats for README / release notes
stats = {
    'lemmas': len(base_words) + len(new_words),
    'base_words': len(base_words),
    'new_words': len(new_words),
    'phrases': len(phrases),
    'forms': form_count,
    'entries': len(entries),
}
json.dump(stats, open(BUILD / 'v11_stats.json', 'w'), ensure_ascii=False, indent=1)
print(stats)
