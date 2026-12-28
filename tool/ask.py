"""查。只把原句擺出來，不判斷合不合理。

python ask.py 查 銅鈴               這個名字出現的每一章、每一條設定，附原句
python ask.py 查 銅鈴 小滿          兩個都有的才列
python ask.py 查 --各 銅鈴 小滿     各查各的，同一句只印一次，一個詞最多挑 10 句
python ask.py 查 --各 銅鈴 小滿 --再 小滿     前面印過的不印，只補「小滿」還沒印的
python ask.py 章 12                 第 12 章是哪一天，前後 15 章的大綱和草稿寫了什麼、人在哪裡
python ask.py 在哪 12               到第 12 章，手標過的東西各在誰手上
python ask.py 提案 檔案.txt         要改的東西先寫成幾句話，每一句列出最該對的原句
python ask.py 改 HEAD~1             從那個版本到現在改了哪幾句，每一句還要跟著看哪裡

前面可以加 --book 書的資料夾、--repo 小說的倉庫。不加就用 books/example。
"""
import math
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher

from read import Story, options, sentences

ORDER = ["設定", "大綱", "草稿", "待定", "狀態", "正文", "初版"]
CANON = {"設定": 1.0, "大綱": 1.0, "待定": .8, "草稿": .8, "狀態": .7, "正文": .7, "初版": .5}
STOP = set("的了是在有我你他她它也就都不說著一個那這上下去來要會到把很還沒")


def grams(s):
    s = re.sub(r"[^\u4e00-\u9fff]", " ", s)
    return {a + b for a, b in zip(s, s[1:]) if a != " " and b != " " and not (a in STOP and b in STOP)}


KNOW = re.compile("知道|記得|想不起|想起|忘|認得|認出|以為")


class Finder:
    """一句話，找倉庫裡最該對的幾句。看三件事：共同的名字、共同的字、章號近不近。越少見的越重。"""

    def __init__(self, story):
        self.s = story
        n = len(story.units)
        df = Counter(x for u in story.units for x in u.names)
        self.w_name = {k: math.log(n / v) for k, v in df.items()}
        self.gr = [grams(u.text) for u in story.units]
        dg = Counter(g for x in self.gr for g in x)
        self.w_gram = {g: math.log(n / v) for g, v in dg.items()}

    def find(self, text, context="", chs=(), k=5, skip=(), least=0):
        s = self.s
        chs = set(chs) | set(s.chapters_in(text))
        names = set(s.names_in(text))
        around = set(s.names_in(context)) - names
        around |= {s.date(c)[1] for c in chs} - {""}             # 章號換成季節，也算這句提到的
        gq = grams(text)
        out = []
        for u, gu in zip(s.units, self.gr):
            if (u.file, u.line) in skip or u.text.startswith("#"):
                continue
            a = sum(self.w_name[x] for x in names & set(u.names))
            b = sum(self.w_name[x] for x in around & set(u.names))
            c = sum(self.w_gram[g] for g in gq & gu)
            if not (a or c):
                continue
            near = max((1 - abs(x - y) / 15 for x in chs for y in u.chs if abs(x - y) < 15), default=0) if u.layer != "正文" else 0
            score = ((a + .4 * b + .5 * c) / (8 + len(u.text) ** .5) + .2 * near) * CANON[u.layer]
            if score >= least:
                out.append((score, u))
        out.sort(key=lambda x: -x[0])
        return out[:k]

    def homes(self, text, k=4, most=10):
        """整段話最該對的幾節設定或大綱，和節裡提到同樣名字的那幾條。一節是一個標題底下的條目，表格不算。"""
        got = defaultdict(list)
        names = set(self.s.names_in(text))
        for score, u in self.find(text, k=10 ** 6):
            if u.layer in ("設定", "大綱") and not u.text.startswith("|"):
                got[u.file, u.head].append((score, u))
        rank = sorted(got, key=lambda x: -sum(z for z, _ in got[x][:5]))[:k]
        return [(x, sorted((u for _, u in got[x] if names & set(u.names)), key=lambda u: u.line) if len(got[x]) <= most else
                 sorted([u for _, u in got[x] if names & set(u.names)][:most], key=lambda u: u.line)) for x in rank]

    def knows(self, text, k=6):
        """這段話裡的人，設定說他們知道什麼、不知道什麼。"""
        people = [x for x in self.s.names_in(text) if self.s.kind[x] == "人"]
        out = []
        for score, u in self.find(text, k=10 ** 6):
            if u.layer in ("設定", "大綱"):
                hit = [z for z in sentences(u.text) if KNOW.search(z) and any(self.s.pattern(x).search(z) for x in people)]
                if hit:
                    out.append((score, u, "".join(hit)))
        return out[:k]


def best(u, text):
    """長的一行只印最像的那一兩句。"""
    ss = sentences(u.text)
    if len(u.text) < 90 or len(ss) < 2:
        return u.text
    q = grams(text)
    top = sorted(range(len(ss)), key=lambda i: -len(q & grams(ss[i])))[:2]
    return "⋯".join(ss[i].strip() for i in sorted(top))


def show(u, text=None):
    head = f"（{u.head}）" if u.head and not u.chapter else ""
    return f"  {u.where()}{head}\n      {text or u.text}"


def cmd_find(s, words):
    pats = [s.pattern(w) for w in words]
    hits = [u for u in s.units if all(p.search(u.text) for p in pats)]
    chapters = sorted({u.chapter for u in hits if u.chapter})
    refs = sorted({c for u in hits if not u.chapter for c in u.chs})
    print(f"{'、'.join(words)}：{len(hits)} 處")
    print(f"寫過的章：{'、'.join(map(str, chapters)) or '沒有'}")
    print(f"大綱、草稿和設定提到的章：{'、'.join(map(str, refs)) or '沒有'}")
    for layer in ORDER:
        part = [u for u in hits if u.layer == layer]
        if part:
            print(f"\n【{layer}】{len(part)} 處")
            for u in part:
                print(show(u, s.quote(u, pats[0])))
    marks(s, pats)


def marks(s, pats):
    got = [l for l in s.links if any(p.search(str(l.get("東西", "") or l.get("人", "") or l.get("埋", ""))) for p in pats)]
    if got:
        print("\n【手標】")
        for l in got:
            print(f"  第 {l['章']} 章 {' '.join(f'{k}：{l[k]}' for k in ('東西', '人', '埋', '從', '在', '進', '出') if k in l)}")


EACH = 10           # 「查 --各」一個詞最多挑幾句


class Hit:
    """一句，和它中了哪幾個詞。一字不差的句子併成一個，出處都留著。"""
    def __init__(self, unit, text):
        self.unit, self.text, self.words, self.places = unit, text, [], []


def each(s, words):
    """每個詞各查各的。回傳（全部中的句子, 挑出來要印的），都照層和出現的順序排。"""
    pats, found = {w: s.pattern(w) for w in words}, {}
    for u in sorted(s.units, key=lambda u: ORDER.index(u.layer)):
        for w, p in pats.items():
            if p.search(u.text):
                for t in [x.strip() for x in sentences(u.text) if p.search(x)] or [u.text]:
                    h = found.setdefault(t, Hit(u, t))
                    if w not in h.words:
                        h.words.append(w)
                    if u.where() not in h.places:
                        h.places.append(u.where())
    hits = list(found.values())
    mine = {w: [h for h in hits if w in h.words] for w in pats}
    picked = set()
    for w in sorted(mine, key=lambda w: len(mine[w])):          # 少見的詞先挑，才不會被常見的擠掉
        while True:
            have = [h for h in mine[w] if h in picked]
            left = [h for h in mine[w] if h not in picked]
            if len(have) >= EACH or not left:
                break
            turn = Counter(h.unit.layer for h in have)
            # 標題最後挑；每一層輪流；同一層先挑中了比較多詞的
            picked.add(min(left, key=lambda h: (h.text.startswith("#"), turn[h.unit.layer], -len(h.words))))
    return hits, [h for h in hits if h in picked]


def cmd_each(s, words, again=()):
    """有 again 就只印那幾個詞還沒印過的句子，全部印。印過哪些，用同一串 words 重算。"""
    hits, picked = each(s, words)
    if again:
        old = {h.text for h in picked}
        hits = each(s, again)[0]
        left = [h for h in hits if h.text not in old]
        for w in dict.fromkeys(again):
            n, k = (sum(w in h.words for h in x) for x in (hits, left))
            print(f"{w}：{n} 句，印過 {n - k} 句，這次印 {k} 句")
        show_hits(left)
        marks(s, [s.pattern(w) for w in again if w not in words])
        return
    for w in dict.fromkeys(words):
        n, k = (sum(w in h.words for h in x) for x in (hits, picked))
        print(f"{w}：{n} 句" + (f"，印 {k} 句" if n else "") + (f"，還有 {n - k} 句沒印" if n > k else ""))
    show_hits(picked)
    marks(s, [s.pattern(w) for w in words])


def show_hits(hits):
    for layer in ORDER:
        part = [h for h in hits if h.unit.layer == layer]
        if part:
            print(f"\n【{layer}】")
            for h in part:
                head = f"（{h.unit.head}）" if h.unit.head and not h.unit.chapter else ""
                print(f"  {'、'.join(h.places)}{head}［{'、'.join(h.words)}］{h.text}")


def cmd_chapter(s, n, span=15):
    print(f"第 {n} 章{'〈' + s.title[n] + '〉' if n in s.title else ''}：{s.when(n)}")
    near = [u for u in s.units if any(abs(c - n) <= span for c in u.chs) and (not u.chapter or u.chapter == n)]
    places = defaultdict(set)
    for u in near:
        for x in u.names:
            if s.kind[x] == "地方" and u.layer in ("大綱", "草稿"):
                places[x] |= {c for c in u.chs if abs(c - n) <= span}
    print("前後 15 章提到的地方：" + "；".join(f"{k}（{'、'.join(map(str, sorted(v)))}）" for k, v in sorted(places.items(), key=lambda x: -len(x[1]))))
    for layer in ORDER:
        part = [u for u in near if u.layer == layer]
        if part and layer not in ("正文", "初版"):
            print(f"\n【{layer}】")
            for u in sorted(part, key=lambda u: min((c for c in u.chs if abs(c - n) <= span), default=0)):
                print(show(u))
    where(s, n)


def where(s, n, only=None):
    now = {}
    for l in s.links:
        if "東西" in l and l["章"] <= n:
            now[l["東西"]] = l
    print(f"\n【到第 {n} 章，東西在哪裡】（只有手標過的）")
    for k, l in now.items():
        if not only or only in k:
            print(f"  {k}：{l['在']}（第 {l['章']} 章起，「{l['句']}」）")


def follow(s, fnd, items, k, limit):
    """items 是（標題, 要找的字, 上下文, 章號, 不要列的行）。同一條只列一次，留在最像的那一句下面。"""
    found, owner = {}, {}
    for i, (_, text, context, chs, skip) in enumerate(items):
        for score, u in fnd.find(text, context, chs, k, skip, .6):
            key = (u.file, u.line)
            if key not in found or score > found[key][0]:
                found[key] = (score, u)
                owner[key] = i
    keep = sorted(found, key=lambda x: -found[x][0])[:limit]
    for i, (title, text, *_) in enumerate(items):
        mine = [x for x in keep if owner[x] == i]
        if mine:
            print(f"\n◆ {title}")
            for x in mine:
                print(show(found[x][1], best(found[x][1], text)))
    return [found[x][1] for x in keep]


def rows(hits):
    """印出來是幾列：一章算一列，設定、大綱、草稿一條算一列。"""
    return len({u.chapter or (u.file, u.line) for u in hits})


def refs(s, names, few=40, pair=12):
    """少見的名字，把出現的地方全部列出來，不排名。常見的太多，改列兩個同時出現的。"""
    n = {x: rows(s.by_name[x]) for x in names}
    out = [(x, s.by_name[x]) for x in n if n[x] <= few]
    often = [x for x in n if n[x] > few]
    for i, x in enumerate(often):
        for y in often[i + 1:]:
            hits = [u for u in s.by_name[x] if y in u.names]
            if 0 < rows(hits) <= pair:
                out.append((f"{x}＋{y}", hits))
    return out


def brief(s, title, hits, text):
    """一章只印最像的一句，後面寫還有幾處。設定、大綱、草稿一條一條印。"""
    pats, seen, done, q = [s.pattern(x) for x in title.split("＋")], [], set(), grams(text)
    for u in hits:
        if u.chapter:
            if u.chapter in done:
                continue
            done.add(u.chapter)
            same = [x for x in hits if x.chapter == u.chapter]
            more = f"（這章共 {len(same)} 處）" if len(same) > 1 else ""
            u = max(same, key=lambda x: len(q & grams(x.text)))
        else:
            more = f"（{u.chs[0]}）" if u.chs and u.text.startswith("|") else ""
        print(f"    {u.where()}{more}  {s.quote(u, pats[-1])}")
        seen.append((u.file, u.line))
    return seen


def clauses(text):
    """照句號切，引號裡面不切。"""
    out = []
    for line in text.splitlines():
        cur, deep = "", 0
        for c in line:
            cur += c
            deep += (c == "「") - (c == "」")
            if c in "。！？" and deep <= 0:
                out.append(cur)
                cur = ""
        out.append(cur)
    return [x.strip() for x in out if len(x.strip("「」。！？ >")) > 3]


def cards(s, text):
    """手寫的兩張表：碰到就整條印，不排名。回傳印過的原句。"""
    seen, names = [], set(s.names_in(text))
    rules = [r for r in s.rules if re.search(r["碰到"], text)]
    if rules:
        print("\n■ 碰到的規則")
        for r in rules:
            print(f"  {r['規則']}（{r['檔']}）\n      {r['句']}")
            seen.append(("rules.json", r["句"]))
    who = lambda e: [e["誰"]] if isinstance(e["誰"], str) else e["誰"]
    events = sorted((e for e in s.events if any(x in names or s.pattern(x).search(text) for x in who(e))), key=lambda e: e["章"])
    if events:
        print("\n■ 這些人和東西，前面變過什麼")
        for e in events:
            print(f"  第 {e['章']} 章 {'、'.join(who(e))}：{e['變成']}\n      {e['句']}")
            seen.append(("events.json", e["句"]))
    return seen


def proposal(s, text, k=4, limit=16, fnd=None):
    """一塊一塊印，回傳印過的每一行，考題用這個算中了沒有。"""
    fnd, seen = fnd or Finder(s), []
    chs, names = s.chapters_in(text), s.names_in(text)
    print("■ 提到的章，那時候前後寫了哪些地方")
    for c in chs:
        near = [u for u in s.units if u.layer in ("大綱", "草稿") and any(abs(x - c) <= 15 for x in u.chs)]
        at = defaultdict(set)
        for u in near:
            for x in u.names:
                if s.kind[x] == "地方":
                    at[x] |= {y for y in u.chs if abs(y - c) <= 15}
        top = sorted(at.items(), key=lambda x: -len(x[1]))[:4]
        print(f"  第 {c} 章，{s.when(c)}。" + "；".join(f"{a}：{'、'.join(map(str, sorted(b)))}" for a, b in top))
        if c not in s.title:                              # 還沒寫的章，把最近幾章的草稿也擺出來
            near.sort(key=lambda u: min(abs(x - c) for x in u.chs))
            for u in [u for u in near if any(s.kind[x] == "地方" for x in u.names)][:5]:
                print(f"      {u.text}")
                seen.append((u.file, u.line))
    if chs:
        pats = [s.pattern(x) for x in names if s.kind[x] in ("東西", "刀", "人")]
        now = {}
        for l in s.links:
            if "東西" in l and l["章"] <= max(chs):
                now[l["東西"]] = l
        been = defaultdict(str)
        for l in s.links:
            if "東西" in l:
                been[l["東西"]] += l["東西"] + " " + l["在"] + " "
        hit = [l for k, l in now.items() if any(p.search(been[k]) for p in pats)]
        if hit:
            print(f"\n■ 到第 {max(chs)} 章，這些東西在哪裡（手標的）")
            for l in hit:
                print(f"  {l['東西']}：{l['在']}（第 {l['章']} 章起）")
                seen.append(("links.json", l["東西"]))
    seen += cards(s, text)
    rare = refs(s, names)
    if rare:
        print("\n■ 少見的名字，全部列出來")
        for title, hits in rare:
            if s.kind.get(title) in ("地方", "季節"):
                print(f"  {title}：{spots(hits)}")
                continue
            print(f"  {title}：{rows(hits)} 列")
            seen += brief(s, title, hits, text)
    know = fnd.knows(text)
    if know:
        print("\n■ 這些人知道什麼")
        for _, u, t in know:
            print(show(u, t))
            seen.append((u.file, u.line))
    print("\n■ 規則寫在這幾節")
    for (f, h), part in fnd.homes(text):
        print(f"  {f}（{h}）")
        for u in part:
            seen.append((u.file, u.line))
            print(f"      {u.text}")
    print("\n■ 一句一句對")
    seen += [(u.file, u.line) for u in follow(s, fnd, [(x, x, text, chs, ()) for x in clauses(text)], k, limit)]
    return seen


def changes(a, s):
    """兩個版本改了哪幾句：（檔, 章, 原句, 新句, 那一行附近的行號）。"""
    out = []
    for f in sorted(set(a.files) | set(s.files)):
        x, y = a.files.get(f, "").splitlines(), s.files.get(f, "").splitlines()
        if x == y:
            continue
        for op, i1, i2, j1, j2 in SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
            if op == "equal":
                continue
            o, w = [l for l in x[i1:i2] if l.strip()], [l for l in y[j1:j2] if l.strip()]
            for i in range(max(len(o), len(w))):
                so, sw = sentences(o[i] if i < len(o) else ""), sentences(w[i] if i < len(w) else "")
                p, q = "".join(z for z in so if z not in sw), "".join(z for z in sw if z not in so)
                if p or q:
                    out.append((f, s.number.get(f), p, q, {(f, z) for z in range(j1 - 1, j2 + 3)}))
    return out


def same_words(s, old, new, skip, n=5):
    """拿掉的那幾個字，別處還有沒有一樣的寫法。"""
    keep = {new[i:i + n] for i in range(len(new))}
    gone = {old[i:i + n] for i in range(len(old) - n + 1)} - keep
    gone = {g for g in gone if re.fullmatch(r"[\u4e00-\u9fff〇]+", g)}
    return [u for u in s.units if (u.file, u.line) not in skip and any(g in u.text for g in gone)] if gone else []


def spots(hits):
    """只寫在哪裡，不印句子。"""
    chs = sorted({u.chapter for u in hits if u.chapter})
    files = defaultdict(list)
    for u in hits:
        if not u.chapter:
            files[u.file].append(str(u.line))
    return "；".join((["第 " + "、".join(map(str, chs)) + " 章"] if chs else []) + [f"{f}:{'、'.join(v)}" for f, v in files.items()])


def cmd_change(s, old, k=3, limit=30, fnd=None):
    items = changes(Story(s.book, s.repo, old), s)
    print(f"從 {old} 到現在改了 {len(items)} 處")
    seen, asks, told = [], [], set()
    for f, n, p, q, skip in items:
        title = f"{'第 %d 章' % n if n else f}\n    原：{p or '（沒有）'}\n    新：{q or '（刪掉）'}"
        print(f"\n◇ {title}")
        for name, hits in refs(s, s.names_in(p + q)):
            hits = [u for u in hits if (u.file, u.line) not in skip]
            seen += [(u.file, u.line) for u in hits]
            print(f"    {name}：" + ("上面列過" if name in told else spots(hits)))
            told.add(name)
        same = same_words(s, p, q, skip)[:8]
        if same:
            print("    別處有一樣的字：")
            for u in same:
                print("  " + show(u, best(u, p)))
            seen += [(u.file, u.line) for u in same]
        asks.append((title.replace("\n    ", "｜"), p + q, "", [n] if n else [], skip))
    print("\n==== 意思相近，也看一眼 ====")
    return seen + [(u.file, u.line) for u in follow(s, fnd or Finder(s), asks, k, limit)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = options(__doc__)
    ap.add_argument("做什麼", choices=["查", "章", "在哪", "提案", "改"])
    ap.add_argument("什麼", nargs="+")
    ap.add_argument("--各", action="store_true", help="查：每個詞各查各的，不是都有才列")
    ap.add_argument("--再", nargs="+", default=[], metavar="詞", help="跟「查 --各」一起用：只補這幾個詞還沒印過的句子")
    a = ap.parse_args()
    s, what, x = Story(a.book, a.repo), a.做什麼, a.什麼
    if a.各 and what != "查":
        ap.error("--各 只能跟「查」一起用")
    if a.再 and not a.各:
        ap.error("--再 要跟「查 --各」一起用，前面放同一串詞")
    if what == "查" and a.各:
        cmd_each(s, x, a.再)
    elif what == "查":
        cmd_find(s, x)
    elif what == "章":
        cmd_chapter(s, int(x[0]))
    elif what == "在哪":
        where(s, int(x[0]), x[1] if len(x) > 1 else None)
    elif what == "提案":
        proposal(s, open(x[0], encoding="utf-8").read())
    else:
        cmd_change(s, x[0])


if __name__ == "__main__":
    main()
