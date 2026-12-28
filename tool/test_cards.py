"""規則卡和變化表的測試，用自帶的例子。python tool/test_cards.py"""
import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from ask import proposal
from check import quotes
from read import HERE, Story

EXAMPLE = HERE.parent / "books" / "example"


def ask(s, text):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        seen = proposal(s, text)
    return buf.getvalue(), seen


class Cards(unittest.TestCase):
    def setUp(self):
        self.s = Story(EXAMPLE)

    def test_rule_is_printed_whole_when_touched(self):
        out, seen = ask(self.s, "老周半夜撐船。")
        self.assertIn("每個月初一不開船，老周說是上一個擺渡的定的。", out)
        self.assertIn("setting/渡口.md", out)
        self.assertIn(("rules.json", "每個月初一不開船，老周說是上一個擺渡的定的。"), seen)

    def test_untouched_rule_stays_out(self):
        _, seen = ask(self.s, "老周補船底。")
        self.assertFalse([x for x in seen if x[0] == "rules.json"])

    def test_events_follow_the_name_or_its_alias_in_chapter_order(self):
        _, seen = ask(self.s, "老周教徒弟撐船，打開匣子。")
        self.assertEqual([y for x, y in seen if x == "events.json"],
                         ["小滿把它推回米袋底下，推到一半，裡面響了一聲。", "小滿撐船過去，收了兩文。", "老周回來了，鞋是濕的。"])

    def test_event_of_someone_else_stays_out(self):
        _, seen = ask(self.s, "老周補船底。")
        self.assertEqual([y for x, y in seen if x == "events.json"], ["老周回來了，鞋是濕的。"])

    def test_tables_are_optional_and_check_reports_changed_sentences(self):
        with tempfile.TemporaryDirectory() as d:
            book = Path(d) / "b"
            shutil.copytree(EXAMPLE, book)
            (book / "rules.json").unlink()
            rows = json.loads((book / "events.json").read_text(encoding="utf-8"))
            rows[0]["句"] = "這一句書裡沒有。"
            (book / "events.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
            s = Story(book)
            self.assertEqual(s.rules, [])
            self.assertEqual(len(quotes(s)), 1)


if __name__ == "__main__":
    unittest.main()
