"""Subtitle parsing, checking and fixing. No I/O happens here."""

import re
from dataclasses import dataclass, replace

TIMING = re.compile(
    r"^\s*((?:\d+:)?\d{1,2}:\d{2}[,.]\d{1,3})\s*-->\s*((?:\d+:)?\d{1,2}:\d{2}[,.]\d{1,3})"
)
TAG = re.compile(r"<[^>]*>|\{\\[^}]*\}")


class SubtitleError(ValueError):
    """The input is not a subtitle file we can read."""


@dataclass(frozen=True)
class Cue:
    start: int  # milliseconds
    end: int  # milliseconds
    text: str


@dataclass(frozen=True)
class Problem:
    cue: int  # 1-based position in the file
    message: str


def parse_time(value):
    clock, millis = re.split(r"[,.]", value)
    total = 0
    for part in clock.split(":"):
        total = total * 60 + int(part)
    return total * 1000 + int(millis.ljust(3, "0"))


def format_time(ms, separator=","):
    seconds, millis = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}{separator}{millis:03}"


def parse(content):
    """Read SRT or WebVTT text into a list of cues."""
    content = content.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    cues = []
    for block in re.split(r"\n[ \t]*\n", content):
        lines = block.strip("\n").split("\n")
        if re.match(r"(NOTE|STYLE|REGION)(\s|$)", lines[0]):
            continue
        # The timing line comes first, or second after a number or identifier.
        for index, line in enumerate(lines[:2]):
            match = TIMING.match(line)
            if match:
                text = "\n".join(part.strip() for part in lines[index + 1 :]).strip()
                cues.append(Cue(parse_time(match[1]), parse_time(match[2]), text))
                break
    if not cues:
        raise SubtitleError("no subtitle cues found")
    return cues


def to_srt(cues):
    return "\n".join(
        f"{number}\n{format_time(cue.start)} --> {format_time(cue.end)}\n{cue.text}\n"
        for number, cue in enumerate(cues, 1)
    )


def to_vtt(cues):
    return "WEBVTT\n\n" + "\n".join(
        f"{format_time(cue.start, '.')} --> {format_time(cue.end, '.')}\n{cue.text}\n"
        for cue in cues
    )


def visible(text):
    """Text as the viewer sees it, without formatting tags."""
    return TAG.sub("", text)


def check(cues, max_chars=42, max_lines=2, max_cps=20.0):
    """List readability and timing problems, in file order."""
    problems = []
    for number, cue in enumerate(cues, 1):
        text = visible(cue.text).strip()
        lines = text.split("\n")
        if not text:
            problems.append(Problem(number, "is empty"))
        if cue.end <= cue.start:
            problems.append(Problem(number, "ends before it starts"))
        elif text:
            cps = len(text.replace("\n", " ")) / ((cue.end - cue.start) / 1000)
            if cps > max_cps:
                problems.append(
                    Problem(number, f"is too fast to read ({cps:.1f} characters/second)")
                )
        if number < len(cues):
            following = cues[number]
            if following.start < cue.start:
                problems.append(Problem(number, "is out of order with the next cue"))
            elif following.start < cue.end:
                problems.append(Problem(number, "overlaps the next cue"))
        if len(lines) > max_lines:
            problems.append(Problem(number, f"has {len(lines)} lines"))
        longest = max(len(line) for line in lines)
        if longest > max_chars:
            problems.append(Problem(number, f"has a line of {longest} characters"))
    return problems


def wrap(text, max_chars=42):
    """Rewrap text that is too wide, preferring two lines of similar length.

    Text that already fits, has tags, or marks speakers with dashes is unchanged.
    """
    lines = text.split("\n")
    if all(len(line) <= max_chars for line in lines):
        return text
    if TAG.search(text) or any(line.startswith(("-", "\u2013")) for line in lines):
        return text
    words = text.split()
    splits = [
        (" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))
    ]
    fitting = [pair for pair in splits if max(map(len, pair)) <= max_chars]
    if fitting:
        return "\n".join(min(fitting, key=lambda pair: abs(len(pair[0]) - len(pair[1]))))
    wrapped = [words[0]]
    for word in words[1:]:
        if len(wrapped[-1]) + 1 + len(word) <= max_chars:
            wrapped[-1] += " " + word
        else:
            wrapped.append(word)
    return "\n".join(wrapped)


def fix(cues, max_chars=42):
    """Sort cues, drop empty ones, trim overlaps and rewrap wide text."""
    kept = sorted((cue for cue in cues if visible(cue.text).strip()), key=lambda c: c.start)
    fixed = []
    for index, cue in enumerate(kept):
        end = cue.end
        if index + 1 < len(kept) and cue.start < kept[index + 1].start < end:
            end = kept[index + 1].start
        fixed.append(replace(cue, end=end, text=wrap(cue.text, max_chars)))
    return fixed


def shift(cues, offset):
    """Move every cue by offset milliseconds. Cues pushed before zero are cut."""
    return [
        replace(cue, start=max(0, cue.start + offset), end=cue.end + offset)
        for cue in cues
        if cue.end + offset > 0
    ]
