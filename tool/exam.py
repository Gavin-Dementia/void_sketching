"""考題：把提案餵給 ask.py 的「提案」，看該對的那句有沒有擺出來，排在第幾，一共要看幾句。

python exam.py [考題.json] --book 書的資料夾

考題檔放在書的資料夾，不寫就用 exam.json。提案放在同一個資料夾的 proposals/。
"""
import contextlib
import io
import json
import sys

from ask import Finder, proposal
from read import Story, options


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = options(__doc__)
    ap.add_argument("考題", nargs="?", default="exam.json")
    a = ap.parse_args()
    s = Story(a.book, a.repo)
    fnd = Finder(s)
    text = {(u.file, u.line): u.text for u in s.units}
    for q in json.loads((s.book / a.考題).read_text(encoding="utf-8")):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            seen = proposal(s, (s.book / "proposals" / q["提案"]).read_text(encoding="utf-8"), fnd=fnd)
        shown = list(dict.fromkeys(f"手標：{y}" if x == "links.json" else y if x in ("rules.json", "events.json") else text[x, y] for x, y in seen))
        want, got = q["要擺出來的句子"], []
        for w in [want] if isinstance(want, str) else want:
            i = next((i for i, t in enumerate(shown, 1) if w in t), None)
            got.append(f"第 {i} 句" if i else "沒有擺出來")
        print(f"{q['題']}  {'、'.join(got)}（共 {len(shown)} 句，印出 {len(buf.getvalue())} 字）  {q['錯在哪']}")
    print(f"整本 {len(s.units)} 句，{sum(len(u.text) for u in s.units)} 字")


if __name__ == "__main__":
    main()
