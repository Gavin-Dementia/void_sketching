"""把連線做成一張點得開的圖，寫進一個 HTML 檔，不連網。

python draw.py --book 書的資料夾 [輸出檔]

不寫輸出檔，就放在 out/書的資料夾名.html。這個檔帶著小說的原句，不要推到公開的地方。
"""
import html
import json
import sys
from pathlib import Path

from read import HERE, Story, options

ORDER = ["正文", "初版", "大綱", "設定", "草稿", "狀態", "待定"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = options(__doc__)
    ap.add_argument("輸出檔", nargs="?")
    a = ap.parse_args()
    s = Story(a.book, a.repo)
    out = Path(a.輸出檔) if a.輸出檔 else HERE.parent / "out" / (s.book.resolve().name + ".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    ids = {n["名"]: i for i, n in enumerate(s.nodes)}
    files = sorted({u.file for u in s.units})
    fx = {f: i for i, f in enumerate(files)}
    units = [[fx[u.file], u.line, u.chapter or 0, ORDER.index(u.layer), u.text, [ids[x] for x in u.names],
              [] if u.chapter else u.chs, u.head] for u in s.units if u.names or (u.chs and not u.chapter)]
    data = {"names": [[n["名"], n["類"], n["別名"]] for n in s.nodes], "files": files, "layers": ORDER, "units": units,
            "links": s.links, "titles": s.title, "dates": [""] + [s.when(c).split("，")[0] for c in range(1, s.last + 1)], "book": s.conf["書名"]}
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = (HERE / "page.html").read_text(encoding="utf-8").replace("__BOOK__", html.escape(s.conf["書名"])).replace("__DATA__", text, 1)
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"{out}：{len(s.nodes)} 個名字，{len(units)} 句，{len(page) // 1024} KB")


if __name__ == "__main__":
    main()
