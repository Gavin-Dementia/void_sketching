"""「查 --各」的測試，用自帶的例子。python tool/test_each.py"""
import contextlib
import io
import re
import unittest
from collections import Counter

from ask import EACH, cmd_each, each
from read import HERE, Story

WORDS = ["銅鈴", "小滿", "老周", "賣魚的", "匣子", "沒這個詞"]


class Each(unittest.TestCase):
    def setUp(self):
        self.s = Story(HERE.parent / "books" / "example")

    def out(self, words, again=()):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cmd_each(self.s, words, again)
        return buf.getvalue()

    def test_words_are_searched_apart_not_together(self):
        hits, _ = each(self.s, ["銅鈴", "匣子"])
        self.assertTrue([h for h in hits if h.words == ["銅鈴"]])
        self.assertTrue([h for h in hits if h.words == ["匣子"]])

    def test_a_sentence_is_printed_once_and_names_every_word_it_hits(self):
        out = self.out(["銅鈴", "老周", "賣魚的"])
        line = [x for x in out.splitlines() if "老周把銅鈴摘下來，遞給賣魚的。" in x and "手標" not in x]
        self.assertEqual(len(line), 1)
        self.assertIn("［銅鈴、老周、賣魚的］", line[0])
        body = [x.split("］", 1)[1] for x in out.splitlines() if "］" in x]
        self.assertEqual([x for x, n in Counter(body).items() if n > 1], [])

    def test_a_word_picks_at_most_the_limit_and_the_rest_is_only_counted(self):
        hits, picked = each(self.s, ["老周"])
        self.assertGreater(len(hits), EACH)
        self.assertEqual(len(picked), EACH)
        self.assertIn(f"老周：{len(hits)} 句，印 {EACH} 句，還有 {len(hits) - EACH} 句沒印", self.out(["老周"]))

    def test_a_rare_word_is_not_squeezed_out_by_a_common_one(self):
        hits, picked = each(self.s, WORDS)
        for w in WORDS:
            have = sum(w in h.words for h in hits)
            self.assertGreaterEqual(sum(w in h.words for h in picked), min(have, EACH), w)

    def test_a_word_that_is_nowhere_is_still_listed(self):
        self.assertIn("沒這個詞：0 句", self.out(WORDS))

    def test_every_layer_gets_a_turn_before_any_gets_a_second(self):
        hits, picked = each(self.s, ["老周"])
        layers = {h.unit.layer for h in hits}
        self.assertEqual(len({h.unit.layer for h in picked}), min(len(layers), EACH))

    def test_heading_is_shown_when_the_line_leaves_out_who(self):
        self.assertIn("setting/人物.md:5（老周）［小滿］- 不識水性，只有小滿知道。", self.out(["小滿"]))

    def test_same_word_twice_counts_once(self):
        self.assertEqual(self.out(["銅鈴", "銅鈴"]), self.out(["銅鈴"]))

    def test_again_prints_exactly_what_was_left_out(self):
        texts = lambda out: [x.split("］", 1)[1] for x in out.splitlines() if "］" in x]
        first, more = texts(self.out(WORDS)), texts(self.out(WORDS, ["老周", "小滿"]))
        both = [h.text for h in each(self.s, ["老周", "小滿"])[0]]
        self.assertTrue(more)
        self.assertEqual(set(more), set(both) - set(first))
        self.assertEqual(len(more), len(set(more)))

    def test_again_takes_a_word_that_was_not_in_the_list(self):
        out = self.out(["小滿"], ["銅鈴"])
        self.assertIn("老周把銅鈴摘下來，遞給賣魚的。", out)
        self.assertIn("第 1 章 東西：銅鈴", out)

    def test_again_does_not_repeat_the_marks(self):
        self.assertNotIn("【手標】", self.out(WORDS, ["老周"]))


if __name__ == "__main__":
    unittest.main()
