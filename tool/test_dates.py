"""日子的測試，用自帶的例子。python tool/test_dates.py"""
import contextlib
import io
import unittest

from ask import cmd_chapter, proposal
from read import HERE, Story


def printed(f, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        f(*a)
    return buf.getvalue()


class Dates(unittest.TestCase):
    def setUp(self):
        self.s = Story(HERE.parent / "books" / "example")

    def test_known_chapters_keep_their_date(self):
        self.assertEqual(self.s.date(5), ("三月十二", "春天", ""))
        self.assertEqual(self.s.date(12), ("四月初一", "夏天", "不開船"))
        self.assertEqual(self.s.date(16)[0], "四月二十")

    def test_chapter_after_last_known_day_has_no_date(self):
        self.assertEqual(self.s.date(17), ("日子未定", "", ""))

    def test_chapter_on_skips_chapters_without_date(self):
        self.assertEqual(self.s.chapter_on("四月二十"), 16)
        self.assertIsNone(self.s.chapter_on("四月二十", after=16))

    def test_printed_header_has_no_empty_season(self):
        self.assertIn("第 17 章：日子未定\n", printed(cmd_chapter, self.s, 17))
        self.assertIn("第 17 章，日子未定。", printed(proposal, self.s, "第 17 章，老周補船。"))
        self.assertIn("第 12 章：約四月初一，夏天，不開船\n", printed(cmd_chapter, self.s, 12))


if __name__ == "__main__":
    unittest.main()
