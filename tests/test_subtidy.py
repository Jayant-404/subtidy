import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from subtidy.cli import main
from subtidy.core import Cue, SubtitleError, check, fix, parse, shift, to_srt, to_vtt, wrap

EXAMPLE = Path(__file__).parent.parent / "examples" / "messy.srt"


class ParseTests(unittest.TestCase):
    def test_srt_round_trip(self):
        cues = [Cue(1000, 2500, "Hello"), Cue(3_600_000, 3_601_001, "Two\nlines")]
        self.assertEqual(parse(to_srt(cues)), cues)
        self.assertEqual(parse(to_vtt(cues)), cues)

    def test_vtt_header_notes_identifiers_and_settings(self):
        text = (
            "WEBVTT\n\nNOTE\n00:01.000 --> 00:02.000\nnot a cue\n\n"
            "intro\n00:01.000 --> 00:02.000 align:start\nHi\n"
        )
        self.assertEqual(parse(text), [Cue(1000, 2000, "Hi")])

    def test_bom_and_windows_newlines(self):
        text = "\ufeff1\r\n00:00:01,000 --> 00:00:02,000\r\nHi\r\n"
        self.assertEqual(parse(text), [Cue(1000, 2000, "Hi")])

    def test_rejects_other_files(self):
        with self.assertRaises(SubtitleError):
            parse("just some text")


class CheckTests(unittest.TestCase):
    def test_clean_file(self):
        self.assertEqual(check([Cue(0, 2000, "Hello there")]), [])

    def test_example_problems(self):
        found = [(p.cue, p.message) for p in check(parse(EXAMPLE.read_text()))]
        self.assertIn((1, "overlaps the next cue"), found)
        self.assertIn((1, "has a line of 62 characters"), found)
        self.assertIn((3, "is empty"), found)
        self.assertTrue(any(cue == 4 and "too fast" in message for cue, message in found))

    def test_tags_do_not_count(self):
        self.assertEqual(check([Cue(0, 2000, "<i>" + "a" * 38 + "</i>")]), [])


class FixTests(unittest.TestCase):
    def test_sorts_trims_and_drops_empty(self):
        cues = [Cue(2000, 3000, "b"), Cue(1000, 2500, "a"), Cue(4000, 5000, " ")]
        self.assertEqual(fix(cues), [Cue(1000, 2000, "a"), Cue(2000, 3000, "b")])

    def test_wrap_balances_lines(self):
        self.assertEqual(wrap("aaaa bbbb cccc dddd", 10), "aaaa bbbb\ncccc dddd")

    def test_wrap_keeps_short_text_dialogue_and_all_words(self):
        self.assertEqual(wrap("one\ntwo", 10), "one\ntwo")
        self.assertEqual(wrap("- Hello there you\n- Hi", 10), "- Hello there you\n- Hi")
        self.assertEqual(wrap("aaaa bbbb cccc dddd eeee", 9).split(), "aaaa bbbb cccc dddd eeee".split())

    def test_shift_clamps_and_drops(self):
        cues = [Cue(0, 500, "a"), Cue(500, 1500, "b"), Cue(2000, 3000, "c")]
        self.assertEqual(shift(cues, -1000), [Cue(0, 500, "b"), Cue(1000, 2000, "c")])


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()

    def test_exit_codes(self):
        self.assertEqual(self.run_cli("check", EXAMPLE)[0], 1)
        self.assertEqual(self.run_cli("check", "missing.srt")[0], 2)

    def test_output_extension_picks_format(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "out.vtt"
            self.assertEqual(self.run_cli("fix", EXAMPLE, "-o", target)[0], 0)
            self.assertTrue(target.read_text().startswith("WEBVTT\n"))

    def test_negative_shift(self):
        code, out, _ = self.run_cli("shift", EXAMPLE, "-0.5")
        self.assertEqual(code, 0)
        self.assertIn("00:00:00,500 --> 00:00:04,000", out)


if __name__ == "__main__":
    unittest.main()
