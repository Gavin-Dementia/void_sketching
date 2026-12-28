"""檢查連線自己有沒有壞。只報位置，不改檔案。

python check.py --book 書的資料夾

一、手標、規則卡、變化表的原句還在不在。改稿以後不見的，列出最像的一句。
二、東西的去處接不接得上：交出去的人手上要先有；兩樣東西不能同一格。
三、埋了沒收：伏筆表收的那一欄空著或寫「待排」；手標的「埋」還沒有「收」。
四、人出門的那幾章，名字後面接著動作或說話。
五、book.json 寫了「住在一起」的人，整章沒有提到。
"""
import difflib
import re
import sys

from read import Story, options, sentences

ACT = "(?:說|問|喊|笑|坐|站|走|拿|把|抬|伸|搖|點頭|看|蹲|端|吃|喝|從|在|也|就|又|已經|一早)"


def source(s, l):
    f = l.get("檔") or next((f for f, n in s.number.items() if n == l["章"]), "")
    return f, s.files.get(f, "")


def quotes(s):
    out = []
    for l in s.links + s.rules + s.events:
        f, text = source(s, l)
        if l["句"] in text:
            continue
        near = difflib.get_close_matches(l["句"], sentences(text.replace("\n", "")), 1, .3)
        out.append(f"{'第 %d 章' % l['章'] if '章' in l else l['規則']}「{l['句']}」不見了（{f}）。最像的：{near[0] if near else '沒有'}")
    return out


def hands(s):
    out, now, last = [], {}, {}
    for l in (l for l in s.links if "東西" in l):
        k = l["東西"]
        if l["章"] < last.get(k, 0):
            out.append(f"{k}：第 {l['章']} 章排在第 {last[k]} 章後面，順序反了")
        if k in now and l.get("從") != now[k]["在"]:
            out.append(f"{k}：第 {now[k]['章']} 章在「{now[k]['在']}」，第 {l['章']} 章卻從「{l.get('從', '沒寫')}」拿出來")
        last[k], now[k] = l["章"], l
    held = set()
    for c in sorted({l["章"] for l in s.links if "東西" in l}):
        at, slot = {}, {}
        for l in s.links:
            if "東西" in l and l["章"] <= c:
                at[l["東西"]] = l["在"]
        for k, v in at.items():
            if re.fullmatch(s.conf.get("只放一樣的地方", "$^"), v):
                if v in slot and (slot[v], k) not in held:
                    held.add((slot[v], k))
                    out.append(f"從第 {c} 章起，{slot[v]}和{k}都在{v}")
                slot[v] = k
    return out


def loose(s):
    out = []
    rows = [u for u in s.units if u.file == s.conf.get("伏筆表") and u.text.startswith("|")]
    for u in rows:
        c = [x.strip() for x in u.text.strip("|").split("|")]
        if not c[-1] or c[-1] == "待排" or c[-1].endswith("待排"):
            out.append(f"伏筆表：{c[0]}，收：{c[-1] or '空的'}")
    for l in s.links:
        if "埋" in l and "收" not in l:
            out.append(f"第 {l['章']} 章：{l['埋']}（手標），「{l['句']}」")
        elif "埋" in l and l["收"] < l["章"]:
            out.append(f"{l['埋']}：第 {l['章']} 章埋，第 {l['收']} 章收，順序反了")
    return out


def rooms(s, end):
    """每個手標過出入的人，哪幾章整章不在。"""
    gone = {}
    for who in {l["人"] for l in s.links if "人" in l}:
        out = None
        for l in (l for l in s.links if l.get("人") == who):
            if "出" in l:
                out = l["章"]
            elif out:
                gone.setdefault(who, []).extend(range(out + 1, l["章"]))
                out = None
        if out:
            gone.setdefault(who, []).extend(range(out + 1, end + 1))
    return gone


def absent(s, end):
    out = []
    for who, chs in rooms(s, end).items():
        p = s.pattern(who)
        for u in s.units:
            if u.layer == "正文" and u.chapter in chs and not u.ledger:
                plain = re.sub(r"「[^」]*」", "「」", u.text)
                if re.search(f"(?:{p.pattern}){ACT}", plain):
                    out.append(f"第 {u.chapter} 章，{who}不在：{s.quote(u, p)}")
    return out


def silent(s, end):
    gone, out = rooms(s, end), []
    for who, a in s.conf.get("住在一起", {}).items():
        have = {u.chapter for u in s.by_name[who] if u.layer == "正文"}
        miss = [c for c in range(a, end + 1) if c not in have and c not in gone.get(who, [])]
        if miss:
            out.append(f"{who}：第 {'、'.join(map(str, miss))} 章沒有提到")
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = options(__doc__).parse_args()
    s = Story(a.book, a.repo)
    end = max(u.chapter for u in s.units if u.layer == "正文")
    for title, got in (("原句不見了", quotes(s)), ("東西的去處接不上", hands(s)), ("埋了，還沒寫怎麼收", loose(s)),
                       ("人不在，卻有動作", absent(s, end)), ("住在一起的人，整章沒提到", silent(s, end))):
        print(f"\n【{title}】{len(got)} 處")
        for x in got:
            print("  " + x)


if __name__ == "__main__":
    main()
