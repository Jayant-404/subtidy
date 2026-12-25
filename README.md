# subtidy

A small command line tool that checks and cleans subtitle files for videos.
It reads SRT and WebVTT, and needs only Python 3.9 or later.

This is an early release (0.1.0).

## Install

From a copy of this repository:

```bash
pip install .
```

## Use

Report problems. The exit code is 1 if there are any, so it works in scripts:

```bash
subtidy check examples/messy.srt
```

Sort cues, drop empty ones, trim overlaps and rewrap long lines:

```bash
subtidy fix examples/messy.srt -o clean.srt
```

Move every subtitle 1.5 seconds later (use `-1.5` for earlier):

```bash
subtidy shift examples/messy.srt 1.5 -o shifted.srt
```

Convert to WebVTT:

```bash
subtidy convert examples/messy.srt -o captions.vtt
```

Without `-o`, the result is printed and your file is left alone.

## Limits

- `check` flags lines over 42 characters, cues over 2 lines and text faster
  than 20 characters per second. Options change these.
- `fix` does not slow down text that is too fast, because that needs an edit
  to the words or the timing.
- `fix` does not rewrap text with formatting tags or dialogue dashes.
- WebVTT styles, notes, cue identifiers and position settings are not kept.
- Files must be UTF-8.

## Contributing

Bug reports and pull requests are welcome. Run the tests with:

```bash
python -m unittest discover -s tests
```

## License

MIT
