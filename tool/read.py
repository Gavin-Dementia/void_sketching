"""讀一本書，自動抓連線。別的程式都用這一支，這支自己不印東西。

書的資料放在 books/ 底下，一本一個文件夾。小說在哪裡、哪個文件夾是正文，看那本書的 book.json。

自動抓四種：
  名字    names.json 的名字和別名，出現在哪一句
  章號    「第 N 章」「〈章名〉」，還有表格裡章那一欄的數字
  日子    第幾章是哪一天、哪一季，從時間線和草稿表格的「章，日子」換算
  帳      章裡 > 開頭的行

不裝任何套件。
"""
import argparse
import io
import json
import os
import re
import subprocess
import tarfile
from collections import defaultdict
from functools import cached_property
from pathlib import Path

HERE = Path(__file__).resolve().parent
CH_HEAD = re.compile(r"^(章|大約第幾章|埋|中途|收|第幾章)$")
NUM = "〇一二三四五六七八九"
SEASON = ["春天", "夏天", "秋天", "冬天"]


def cn(s):
    """中文數字，到四十就夠算日子。"""
    s = s.replace("初", "").replace("廿", "二十").replace("卅", "三十").replace("正", "一")
    if "十" in s:
        a, b = s.split("十", 1)
        return (NUM.index(a) if a else 1) * 10 + (NUM.index(b) if b else 0)
    return NUM.index(s) if len(s) == 1 and s in NUM else None


DAY = re.compile(r"([正一二三四五六七八九十]{1,2})月(初[一二三四五六七八九十]|[十廿][一二三四五六七八九]|十|二十|三十)")


def day_of(text):
    m = DAY.search(text)
    return (cn(m[1]) - 1) * 30 + cn(m[2]) if m and cn(m[1]) else None


def sentences(text):
    return [s for s in re.findall(r"[^。！？]*[。！？]+[」』）]*|[^。！？]+$", text) if s.strip()]


class Unit:
    """一行。章裡是一段，設定裡是一條或表格的一列。"""
    __slots__ = ("file", "line", "text", "layer", "chapter", "head", "names", "chs", "ledger")

    def where(self):
        return f"第 {self.chapter} 章" if self.chapter else f"{self.file}:{self.line}"


def options(doc):
    """每支程式都有的兩個選項。"""
    ap = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--book", default=os.environ.get("STORY_BOOK", HERE.parent / "books" / "example"), help="書的資料夾，不寫就用例子")
    ap.add_argument("--repo", default=os.environ.get("STORY_REPO"), help="小說在哪裡，不寫就照 book.json")
    return ap


class Story:
    def __init__(self, book, repo=None, ref=None):
        self.book, self.ref = Path(book), ref
        load = lambda n: json.loads((self.book / n).read_text(encoding="utf-8"))
        self.conf = c = load("book.json")
        self.repo = Path(repo) if repo else (self.book / c["小說"]).resolve()
        self.layers, self.last = c["層"], c["總章數"]
        self.open_day = day_of(c["開場"])
        self.nodes = load("names.json")
        self.kind = {n["名"]: n["類"] for n in self.nodes}
        self.pats = [(n["名"], re.compile(n["別名"])) for n in self.nodes]
        self.links = load("links.json")
        self.rules, self.events = (load(n) if (self.book / n).exists() else [] for n in ("rules.json", "events.json"))
        self.files = self._files()
        self.title, self.number = {}, {}
        for n, name, p in re.findall(r"^\| (\d+) \| \[([^\]]*)\]\(([^)]*)\)", self.files.get(c["章序表"], ""), re.M):
            self.title[int(n)], self.number[c["章序表"].rpartition("/")[0] + "/" + p] = name, int(n)
        for f in self.files:
            m = c.get("章的檔名") and re.match(c["章的檔名"], f)
            if m:
                self.title[int(m[1])], self.number[f] = m[2], int(m[1])
        self.by_title = {v: k for k, v in self.title.items()}
        self.units = [u for f in sorted(self.files) if f not in c["不讀"] and f != c["章序表"] for u in self._units(f)]

    # ---- 檔案 ----
    def _files(self):
        if self.ref:
            raw = subprocess.run(["git", "archive", self.ref], cwd=self.repo, capture_output=True, check=True).stdout
            with tarfile.open(fileobj=io.BytesIO(raw)) as tar:      # 一次拿完，不一個檔一個檔問 git
                return {m.name: tar.extractfile(m).read().decode("utf-8") for m in tar if m.isfile() and self._want(m.name)}
        names = [str(p.relative_to(self.repo)).replace("\\", "/") for p in self.repo.rglob("*.md")]
        return {n: (self.repo / n).read_text(encoding="utf-8") for n in names if self._want(n)}

    def _want(self, n):
        return n.endswith(".md") and any(n.startswith(a) for a, _ in self.layers)

    # ---- 自動抓 ----
    def names_in(self, text):
        return [n for n, p in self.pats if p.search(text)]

    def chapters_in(self, text, cells=()):
        got = set()
        for a, b in re.findall(r"第 ?(\d{1,4})(?:[ 、–-]*(?:到|至|–|-) ?(\d{1,4}))? ?章", text):
            a, b = int(a), int(b or a)
            got |= set(range(a, b + 1)) if b - a <= 6 else {a, b}
        for lst in re.findall(r"第 ?((?:\d{1,4}、)+\d{1,4}) ?章", text):
            got |= {int(x) for x in lst.split("、")}
        got |= {self.by_title[t] for t in re.findall(r"〈([^〉]*)〉", text) if t in self.by_title}
        for c in cells:
            got |= {int(x) for x in re.findall(r"(?<![\d,，.])(\d{1,4})(?=$|[ ，、]|前後| 以前)", c.strip()) if 0 < int(x) <= self.last}
        return sorted(got)

    def _units(self, f):
        layer = next(l for a, l in self.layers if f.startswith(a))
        head, cols = "", None
        for i, line in enumerate(self.files[f].splitlines(), 1):
            t = line.strip()
            if not t or set(t) <= set("|-: "):
                continue
            if t.startswith("#"):
                head, cols = t.lstrip("# "), None
                if layer in ("正文", "初版"):
                    continue
            cells = []
            if t.startswith("|"):
                row = [c.strip() for c in t.strip("|").split("|")]
                if cols is None:
                    cols = row
                    continue
                cells = [c for h, c in zip(cols, row) if CH_HEAD.match(h)]
            else:
                cols = None
            u = Unit()
            u.file, u.line, u.text, u.layer, u.head = f, i, t, layer, head
            u.chapter = self.number.get(f)
            u.ledger = bool(u.chapter) and t.startswith(">")
            u.names = self.names_in(t)
            u.chs = [u.chapter] if u.chapter else self.chapters_in(t, cells)
            yield u

    # ---- 日子 ----
    @cached_property
    def _anchors(self):
        """（章, 從開場算第幾天）。開場那天是第 1 天。"""
        pts = {}
        for line in self.files.get(self.conf["時間線"], "").splitlines():
            m = re.match(r"\| (\d+)[^|]*\|[^|]*\| 〈([^〉]*)〉", line)
            if m and m[2] in self.by_title:
                pts[self.by_title[m[2]]] = int(m[1])
        last, written = max(pts.values()), max(pts)
        for line in self.files.get(self.conf.get("草稿日子"), "").splitlines():
            m = re.match(r"\| (\d+)，([^|，]*)", line)
            if m and day_of(m[2]) and int(m[1]) > written:
                d = day_of(m[2]) - self.open_day + 1
                while d < last - 20:
                    d += 360
                pts[int(m[1])] = last = max(d, last)
        return sorted(pts.items())

    def day(self, ch):
        """從開場算第幾天。最後一個知道日子的章以後，不猜，回傳 None。"""
        a = self._anchors
        for (c1, d1), (c2, d2) in zip(a, a[1:]):
            if c1 <= ch <= c2:
                return round(d1 + (d2 - d1) * (ch - c1) / (c2 - c1)) if c2 > c1 else d1
        return None if ch > a[-1][0] else 1

    def _in_year(self, ch):
        d = self.day(ch)
        return None if d is None else (d + self.open_day - 2) % 360

    def date(self, ch):
        """（幾月幾日, 季, 那天有什麼）。有什麼寫在 book.json 的「每月」。"""
        y = self._in_year(ch)
        if y is None:
            return "日子未定", "", ""
        m, d = y // 30, y % 30 + 1
        name = "初" * (d <= 10) + ("十" if d == 10 else "二十" if d == 20 else "三十" if d == 30 else
                                  NUM[d] if d < 10 else ("十" if d < 20 else "廿") + NUM[d % 10])
        return f"{'正二三四五六七八九十'[m] if m < 10 else '十' + '一二'[m - 10]}月{name}", SEASON[m // 3], self.conf.get("每月", {}).get(str(d), "")

    def when(self, ch):
        """印出來的日子。還沒寫的章是推算的，前面加「約」。"""
        got = "，".join(x for x in self.date(ch) if x)
        return got if ch in self.title or self.day(ch) is None else "約" + got

    def chapter_on(self, text, after=0):
        """哪一章是這一天：after 章以後的第一個。"""
        want = day_of(text)
        return next((c for c in range(after + 1, self.last + 1) if self.day(c) is not None and self._in_year(c) + 1 == want), None)

    # ---- 找 ----
    @cached_property
    def by_name(self):
        d = defaultdict(list)
        for u in self.units:
            for n in u.names:
                d[n].append(u)
        return d

    def quote(self, u, pat):
        """這一行裡有那個名字的那幾句。"""
        got = [s.strip() for s in sentences(u.text) if pat.search(s)]
        return "".join(got) if got else u.text

    def pattern(self, word):
        return next((p for n, p in self.pats if n == word), None) or re.compile(re.escape(word))
