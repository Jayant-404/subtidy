"""Command line interface."""

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import SubtitleError, check, fix, parse, shift, to_srt, to_vtt


def build_parser():
    parser = argparse.ArgumentParser(prog="subtidy", description="Tidy SRT and WebVTT subtitles.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, help_text, writes=True):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("file", type=Path, help="an .srt or .vtt file")
        if writes:
            command.add_argument(
                "-o", "--output", type=Path, help="write here (.srt or .vtt) instead of printing"
            )
        return command

    checker = add("check", "report problems; exits with 1 if there are any", writes=False)
    checker.add_argument("--max-chars", type=int, default=42, help="longest line (default: 42)")
    checker.add_argument("--max-lines", type=int, default=2, help="most lines per cue (default: 2)")
    checker.add_argument(
        "--max-cps", type=float, default=20.0, help="fastest characters per second (default: 20)"
    )
    fixer = add("fix", "sort, drop empty cues, trim overlaps and rewrap long lines")
    fixer.add_argument("--max-chars", type=int, default=42, help="longest line (default: 42)")
    shifter = add("shift", "move all cues in time")
    shifter.add_argument("seconds", type=float, help="for example 1.5, or -2 for earlier")
    converter = add("convert", "convert between SRT and WebVTT")
    converter.add_argument("--to", choices=["srt", "vtt"], help="format when printing")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        cues = parse(args.file.read_text(encoding="utf-8-sig"))
        if args.command == "check":
            problems = check(cues, args.max_chars, args.max_lines, args.max_cps)
            for problem in problems:
                print(f"{args.file}: cue {problem.cue} {problem.message}")
            print(f"{len(cues)} cues, {len(problems)} problems", file=sys.stderr)
            return 1 if problems else 0
        if args.command == "fix":
            cues = fix(cues, args.max_chars)
        elif args.command == "shift":
            cues = shift(cues, round(args.seconds * 1000))

        kind = getattr(args, "to", None) or (args.output or args.file).suffix.lower().lstrip(".")
        result = to_vtt(cues) if kind == "vtt" else to_srt(cues)
        if args.output:
            args.output.write_text(result, encoding="utf-8")
        else:
            sys.stdout.write(result)
    except (OSError, UnicodeDecodeError, SubtitleError) as error:
        print(f"subtidy: {args.file}: {error}", file=sys.stderr)
        return 2
    return 0
