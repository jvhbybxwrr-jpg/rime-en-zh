#!/usr/bin/env python3
"""Build the sentence-engine lexicon expansion from ECDICT.
- EXPAND_WORDS: missing common lemmas. Primary sense = the gloss that
  recurs across the word's POS groups (ECDICT lists e.g. keep as
  n. 生计,维持,保持 / vt. 保持,... — the cross-group repeat 保持 is the
  core sense; first-listed noun senses like 生计 are traps).
- EXPAND_PHRASES: hand-curated common phrasal verbs (ECDICT's own sense
  order for phrases is unreliable — 'look up' leads with 向上看)."""
import csv, json, re, sys
csv.field_size_limit(sys.maxsize)

POS_RE = re.compile(r'^(?:[a-z]+\.|abbr\.|aux\.|prep\.|pron\.|conj\.|int\.|num\.|art\.|a\.|ad\.)\s*')
LABEL_RE = re.compile(r'^\[[^\]]*\]\s*')
PAREN_RE = re.compile(r'[（(][^（）()]*[）)]')
ZH_RE = re.compile(r'[一-鿿]')
BAD = ('人名', '地名', '姓氏', '星名', '网络', '=', ':', '：', '的缩写', 'abbr')

def senses_of(translation):
    """All cleaned senses with their POS group, in file order."""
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
        m = POS_RE.match(line)
        group = 'v' if (m and m.group(0).strip() in ('v.', 'vt.', 'vi.', 'aux.')) else \
                'a' if (m and m.group(0).strip() in ('a.', 'adj.')) else \
                'ad' if (m and m.group(0).strip() in ('ad.', 'adv.')) else 'n'
        line = POS_RE.sub('', line)
        for chunk in re.split(r'[;；]', line):
            for seg in re.split(r'[,，、]', chunk):
                seg = LABEL_RE.sub('', seg)
                seg = PAREN_RE.sub('', seg).strip().rstrip('等').strip()
                if not seg or not ZH_RE.search(seg):
                    continue
                if re.search(r'[A-Za-z]{2,}', seg):
                    continue
                if len(seg) > 8 or any(b in seg for b in BAD):
                    continue
                out.append((group, seg))
    return out

def primary_sense(translation):
    senses = senses_of(translation)
    if not senses:
        return None
    from collections import Counter
    cnt = Counter(s for _, s in senses)
    best, best_key = None, None
    for idx, (g, s) in enumerate(senses):
        if len(s) > 6:
            continue
        key = (cnt[s], 1 if g == 'v' else 0, -idx)
        if best_key is None or key > best_key:
            best, best_key = s, key
    return best

BASE = '/home/hatch/workspace/rime-pack/sentence'
lex = json.load(open(BASE + '/lexicon_base.json'))
have = set(w['en'].lower() for w in lex['words'])
have_phrases = set(p[0].lower() for p in lex['phrases'])
STOP = set('''as its any be been being am is are was were the a an of to in on at for with by from and or but if so than too very just also not no yes do does did have has had will would can could shall should may might must i you he she it we they me him her us them my your his our their mine yours hers ours theirs this that these those what which who whom whose when where why how all some more most other another each every both few many much own same such only over under again once here there then now let'''.split())

# Irregular past/participle forms (the engine's IRREG keys) must never
# become lemmas of their own: ECDICT glosses them with derived senses
# (spoke -> 装轮辐, felt -> 制毡, paid -> 受雇的) that would shadow the
# verb reading everywhere the form is looked up.
_engine_src = open(BASE + '/engine_core.js', encoding='utf-8').read()
_m = re.search(r'var IRREG = \{([^}]*)\}', _engine_src)
IRREG_FORMS = set(re.findall(r'(\w+):', _m.group(1))) if _m else set()

def frq_of(row):
    try:
        v = int(row.get('frq') or 0)
    except ValueError:
        v = 0
    return v if v > 0 else 999999


def stems(x):
    """Regular inflected-form stems, mirroring the engine's baseForm.
    A candidate whose stem is already a lemma must not be added:
    findWord('reading') succeeding would stop baseForm stemming it to
    'read' and break the progressive (be + V-ing) rule."""
    out = set()
    if len(x) > 5 and x.endswith('ing'):
        s = x[:-3]
        out |= {s, s + 'e'}
        if len(s) > 2 and s[-1] == s[-2]:
            out.add(s[:-1])
    if len(x) > 4 and x.endswith('ed'):
        s = x[:-2]
        out |= {s, s + 'e'}
        if len(s) > 2 and s[-1] == s[-2]:
            out.add(s[:-1])
    if len(x) > 4 and x.endswith('ies'):
        out.add(x[:-3] + 'y')
    if len(x) > 3 and x.endswith('es'):
        out.add(x[:-2])
    if len(x) > 3 and x.endswith('s') and not x.endswith('ss'):
        out.add(x[:-1])
    return out

words = []
with open('/home/hatch/workspace/rime-pack/build/ecdict.csv', newline='', encoding='utf-8') as f:
    rows = list(csv.DictReader(f))
rows.sort(key=frq_of)
for row in rows:
    w = (row.get('word') or '').strip().lower()
    if ' ' in w or not re.fullmatch(r'[a-z]{2,}', w):
        continue
    if w in have or w in STOP or w in IRREG_FORMS:
        continue
    frq = frq_of(row)
    try:
        collins = int(row.get('collins') or 0)
    except ValueError:
        collins = 0
    tag = row.get('tag') or ''
    if not (frq <= 20000 or (collins >= 3 and frq <= 40000) or (('zk' in tag or 'gk' in tag) and frq <= 40000)):
        continue
    # Never add a regular inflected form whose stem is (or will be) a
    # lemma: findWord('reading') succeeding would stop baseForm from
    # stemming it to 'read' and break the progressive (be + V-ing) rule.
    def stems(x):
        out = set()
        if len(x) > 5 and x.endswith('ing'):
            s = x[:-3]
            out |= {s, s + 'e'}
            if len(s) > 2 and s[-1] == s[-2]:
                out.add(s[:-1])
        if len(x) > 4 and x.endswith('ed'):
            s = x[:-2]
            out |= {s, s + 'e'}
            if len(s) > 2 and s[-1] == s[-2]:
                out.add(s[:-1])
        if len(x) > 4 and x.endswith('ies'):
            out.add(x[:-3] + 'y')
        if len(x) > 3 and x.endswith('es'):
            out.add(x[:-2])
        if len(x) > 3 and x.endswith('s') and not x.endswith('ss'):
            out.add(x[:-1])
        return out
    if stems(w) & have:
        continue
    if stems(w) & have:
        continue
    zh = primary_sense(row.get('translation') or '')
    if zh:
        words.append([w, zh])
        have.add(w)
    if len(have) >= 12500:
        break

# hand fixes (2026-11-29 live-test findings): the recurring-sense pick
# gave cannon the VERB sense 炮轰 (the noun is 大炮), and 'cannot' never
# entered the lexicon at all — which let the IME's typo corrector
# "fix" a correctly typed cannot into cannon
SENSE_FIX = {'cannon': '大炮'}
for pair in words:
    if pair[0] in SENSE_FIX:
        pair[1] = SENSE_FIX[pair[0]]
if 'cannot' not in have:
    words.append(['cannot', '不能'])
    have.add('cannot')

PHRASAL = [
  ['look up', '查（词典）'], ['look for', '寻找'], ['look at', '看'], ['look after', '照顾'],
  ['look out', '小心'], ['look forward to', '期待'], ['look down on', '看不起'], ['look into', '调查'],
  ['get up', '起床'], ['get on', '上车'], ['get off', '下车'], ['get back', '回来'],
  ['get over', '克服'], ['get along with', '与……相处'], ['get rid of', '摆脱'], ['get to', '到达'],
  ['give up', '放弃'], ['give back', '归还'], ['give out', '分发'], ['give in', '屈服'],
  ['put on', '穿上'], ['put off', '推迟'], ['put out', '扑灭'], ['put up', '张贴'],
  ['put away', '收好'], ['put down', '放下'], ['put on weight', '长胖'],
  ['take off', '脱下；起飞'], ['take out', '取出'], ['take away', '拿走'], ['take care of', '照顾'],
  ['take part in', '参加'], ['take place', '发生'], ['take up', '占用'], ['take back', '收回'],
  ['take down', '记下'], ['take a look', '看一看'], ['take a rest', '休息一下'],
  ['turn on', '打开'], ['turn off', '关掉'], ['turn down', '调小；拒绝'], ['turn up', '调大；出现'],
  ['turn into', '变成'], ['turn out', '结果是'], ['turn back', '返回'],
  ['come back', '回来'], ['come on', '加油；来吧'], ['come out', '出来；出版'], ['come in', '进来'],
  ['come from', '来自'], ['come true', '实现'], ['come up with', '想出'], ['come across', '偶然遇见'],
  ['go on', '继续'], ['go out', '出去'], ['go back', '回去'], ['go away', '走开'],
  ['go to bed', '上床睡觉'], ['go home', '回家'], ['go shopping', '去购物'], ['go fishing', '去钓鱼'],
  ['go swimming', '去游泳'], ['go for a walk', '去散步'], ['go over', '复习'], ['go through', '经历'],
  ['wake up', '醒来'], ['stand up', '站起来'], ['sit down', '坐下'], ['hurry up', '快点'],
  ['grow up', '长大'], ['pick up', '捡起；接（人）'], ['set up', '建立'], ['show up', '出现'],
  ['make up', '编造；组成'], ['dress up', '打扮'], ['cheer up', '振作起来'], ['clean up', '打扫干净'],
  ['eat up', '吃光'], ['use up', '用完'], ['save up', '攒钱'], ['stay up', '熬夜'],
  ['bring up', '抚养；提出'], ['call up', '打电话'], ['hang up', '挂断电话'], ['end up', '最终'],
  ['find out', '查明'], ['work out', '锻炼；解决'], ['point out', '指出'], ['come out', '出来'],
  ['hand out', '分发'], ['help out', '帮忙'], ['watch out', '小心'], ['go out', '出去'],
  ['set out', '出发'], ['run out', '用完'], ['check out', '退房；查看'], ['try out', '试用'],
  ['break down', '出故障；崩溃'], ['break out', '爆发'], ['break up', '分手；解散'],
  ['bring back', '带回来'], ['bring in', '引进'], ['pay back', '偿还'], ['call back', '回电话'],
  ['write down', '写下'], ['calm down', '平静下来'], ['slow down', '慢下来'], ['fall down', '摔倒'],
  ['cut down', '削减'], ['let down', '使失望'], ['turn down', '拒绝'],
  ['keep on', '继续'], ['keep up', '保持'], ['keep away', '远离'], ['keep out', '不让入内'],
  ['carry on', '继续'], ['carry out', '执行'], ['pass on', '传递'], ['try on', '试穿'],
  ['depend on', '依靠'], ['agree on', '就……达成一致'], ['focus on', '专注于'],
  ['come on', '加油'], ['hold on', '等一下；坚持'], ['go on', '继续'],
  ['fall off', '掉落'], ['fall over', '摔倒'], ['fall asleep', '睡着'], ['fall in love', '恋爱'],
  ['get married', '结婚'], ['be good at', '擅长'], ['be bad at', '不擅长'],
  ['be afraid of', '害怕'], ['be full of', '充满'], ['be made of', '由……制成'],
  ['be made in', '产于'], ['be interested in', '对……感兴趣'], ['be famous for', '以……闻名'],
  ['be late for', '迟到'], ['be ready for', '为……做好准备'], ['be different from', '与……不同'],
  ['be the same as', '与……相同'], ['be proud of', '为……自豪'], ['be sorry for', '为……抱歉'],
  ['be worried about', '担心'], ['be angry with', '对……生气'], ['be busy with', '忙于'],
  ['be covered with', '被……覆盖'], ['be filled with', '装满'], ['be used to', '习惯于'],
  ['be good for', '对……有好处'], ['be bad for', '对……有害'], ['be popular with', '受……欢迎'],
  ['wait for', '等待'], ['ask for', '请求'], ['pay for', '为……付款'], ['stand for', '代表'],
  ['care about', '在乎'], ['care for', '照顾；喜欢'], ['hear about', '听说'], ['hear from', '收到……的信'],
  ['hear of', '听说过'], ['think about', '考虑'], ['think of', '想起；认为'], ['talk about', '谈论'],
  ['talk to', '和……说话'], ['talk with', '和……交谈'], ['listen to', '听'], ['write to', '写信给'],
  ['belong to', '属于'], ['happen to', '碰巧'], ['lead to', '导致'], ['stick to', '坚持'],
  ['add to', '增加'], ['agree to', '同意'], ['agree with', '同意……的看法'], ['arrive at', '到达（小地方）'],
  ['arrive in', '到达（大地方）'], ['laugh at', '嘲笑'], ['smile at', '对……微笑'], ['shout at', '对……大喊'],
  ['knock at', '敲（门）'], ['point at', '指着'], ['arrive', '到达'],
  ['play with', '和……玩'], ['go with', '搭配；陪……去'], ['begin with', '以……开始'],
  ['end with', '以……结束'], ['deal with', '处理'], ['do with', '处理'],
  ['in front of', '在……前面'], ['in the front of', '在……前部'], ['because of', '因为'],
  ['instead of', '代替'], ['in spite of', '尽管'], ['in order to', '为了'],
  ['in time', '及时'], ['on time', '准时'], ['at first', '起初'], ['at last', '最后'],
  ['at once', '立刻'], ['at least', '至少'], ['at most', '至多'], ['at present', '目前'],
  ['at the same time', '同时'], ['at the end of', '在……末尾'], ['at the beginning of', '在……开始'],
  ['in the end', '最后'], ['in the morning', '在早上'], ['in the afternoon', '在下午'],
  ['in the evening', '在晚上'], ['at night', '在夜里'], ['at noon', '在中午'],
  ['on the way', '在路上'], ['on the way to', '在去……的路上'], ['by the way', '顺便说'],
  ['day by day', '一天天'], ['one by one', '一个接一个'], ['more and more', '越来越'],
  ['sooner or later', '迟早'], ['now and then', '偶尔'], ['here and there', '到处'],
  ['in fact', '事实上'], ['in general', '一般来说'], ['in short', '简而言之'],
  ['in a word', '总之'], ['in common', '共同'], ['in danger', '处于危险中'],
  ['in trouble', '处于困境'], ['in need', '需要'], ['in use', '在使用中'],
  ['out of', '从……出来'], ['out of date', '过时'], ['out of danger', '脱离危险'],
  ['next to', '紧挨着'], ['close to', '靠近'], ['near to', '靠近'],
  ['far from', '远离'], ['away from', '远离'], ['from now on', '从现在起'],
  ['from then on', '从那时起'], ['long ago', '很久以前'], ['before long', '不久以后'],
  ['not long before', '不久以前'], ['all the time', '一直'], ['all the year round', '一年到头'],
  ['all over', '遍及'], ['all over the world', '全世界'], ['in the world', '世界上'],
  ['of course', '当然'], ['for example', '例如'], ['for sure', '肯定'],
  ['for free', '免费'], ['for a while', '一会儿'], ['for the first time', '第一次'],
  ['as soon as', '一……就……'], ['as well as', '以及'], ['as long as', '只要'],
  ['as far as', '就……而言'], ['as usual', '像往常一样'], ['as a result', '结果'],
  ['as if', '好像'], ['so that', '以便'], ['in order that', '为了'],
  ['even if', '即使'], ['even though', '即使'], ['as soon as possible', '尽快'],
  ['not only', '不仅'], ['both and', '既……又……'],
  ['have a look', '看一看'], ['have a rest', '休息一下'], ['have a try', '试一试'],
  ['have a talk', '谈一谈'], ['have a walk', '散散步'], ['have a swim', '游游泳'],
  ['have breakfast', '吃早餐'], ['have lunch', '吃午餐'], ['have dinner', '吃晚餐'],
  ['have supper', '吃晚饭'], ['have a good time', '玩得开心'], ['have fun', '玩得开心'],
  ['have to', '不得不'], ['have got', '有'], ['have a cold', '感冒'],
  ['have a fever', '发烧'], ['have a headache', '头疼'], ['have a toothache', '牙疼'],
  ['have a cough', '咳嗽'], ['have a stomachache', '胃疼'], ['have a meeting', '开会'],
  ['have a class', '上课'], ['have a lesson', '上课'], ['have a test', '考试'],
  ['have a party', '举办聚会'], ['have a picnic', '野餐'], ['have a trip', '旅行'],
  ['have a dream', '做梦'], ['have a idea', '有个主意'],
  ['make a decision', '做决定'], ['make a mistake', '犯错误'], ['make a plan', '制定计划'],
  ['make a wish', '许愿'], ['make a call', '打电话'], ['make friends', '交朋友'],
  ['make money', '赚钱'], ['make progress', '取得进步'], ['make room', '腾地方'],
  ['make sure', '确保'], ['make a noise', '制造噪音'], ['make the bed', '整理床铺'],
  ['do homework', '做作业'], ['do housework', '做家务'], ['do exercise', '做运动'],
  ['do sports', '做运动'], ['do shopping', '购物'], ['do reading', '阅读'],
  ['do well in', '在……方面做得好'], ['do ones best', '尽力'],
  ['take a bus', '乘公交车'], ['take a train', '乘火车'], ['take a plane', '乘飞机'],
  ['take a taxi', '打车'], ['take a photo', '拍照'], ['take photos', '拍照'],
  ['take a walk', '散步'], ['take a shower', '淋浴'], ['take a bath', '洗澡'],
  ['take exercise', '锻炼'], ['take medicine', '吃药'], ['take notes', '记笔记'],
  ['take a seat', '坐下'], ['take turns', '轮流'], ['take time', '花费时间'],
  ['take an exam', '参加考试'], ['take the exam', '参加考试'],
]
phrases, seen_p = [], set()
for p in PHRASAL:
    k = p[0].lower()
    if k not in have_phrases and k not in seen_p:
        phrases.append([k, p[1]])
        seen_p.add(k)

print('new words:', len(words), ' total lemmas:', len(have), file=sys.stderr)
print('new phrases:', len(phrases), file=sys.stderr)
def js(arr):
    lines = []
    for i in range(0, len(arr), 6):
        chunk = arr[i:i + 6]
        lines.append('        ' + ','.join('["%s","%s"]' % (a.replace('"', ''), b.replace('"', '')) for a, b in chunk) + ',')
    return '\n'.join(lines)
with open(BASE + '/expand_data.js', 'w', encoding='utf-8') as f:
    f.write('      /* ---- lexicon expansion generated by build_expand.py ---- */\n')
    f.write('      var EXPAND_WORDS = [\n' + js(words) + '\n      ];\n')
    f.write('      EXPAND_WORDS.forEach(function (w) { LEVELS.cet.words.push(w); });\n')
    f.write('      var EXPAND_PHRASES = [\n' + js(phrases) + '\n      ];\n')
    f.write('      EXPAND_PHRASES.forEach(function (p) { PHRASES.push(p); });\n')
json.dump({'words': words, 'phrases': phrases}, open(BASE + '/expand_data.json', 'w', encoding='utf-8'), ensure_ascii=False)
have_all = have
for probe in ('show', 'keep', 'become', 'enjoy', 'record', 'study', 'important', 'present', 'address', 'control'):
    hit = [x for x in words if x[0] == probe]
    print(probe, '->', hit[0][1] if hit else '(already had)')
