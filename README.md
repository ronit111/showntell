# showntell

**Transcripts capture what was said. showntell captures what was shown.**

Extract visual context from videos by detecting when speakers reference on-screen content and when the visuals change. Produces a set of key frames with timestamps and transcript context — the slides, diagrams, and code that are invisible from a transcript alone.

## The Problem

Video is the dominant knowledge medium, but most extraction tools only give you the transcript. For a 40-minute conference talk with 15 slides, you get the words — but the architecture diagrams, scoring tables, flowcharts, and code on screen? Gone.

showntell recovers that missing visual layer.

## How It Works

Three signals, combined:

1. **Deictic detection** — NLP pattern matching on the transcript to find moments where the speaker references something visual ("as you can see on this slide", "look at this chart", "here's the architecture"). 30 patterns across 4 categories.

2. **Scene change detection** — ffmpeg's scene filter identifies visual transitions (slide changes, screen share toggles, new diagrams) that the speaker may discuss without verbal cue.

3. **Gap filling** — Interval sampling at midpoints of temporal gaps where neither signal fires. Catches scrolling documents and static slides held for long periods.

After extraction, **perceptual deduplication** (dhash via ffmpeg raw pixels) removes duplicate frames where the same slide appears at multiple timestamps.

## Installation

```bash
pip install showntell
```

**System dependencies** (required):
```bash
# macOS
brew install ffmpeg yt-dlp

# Ubuntu/Debian
apt install ffmpeg
pip install yt-dlp
```

Verify:
```bash
showntell check
```

## Quick Start

### Analyze a transcript for visual density

```bash
showntell analyze --transcript-file transcript.srt
```

Output: density score, deictic cue count, category breakdown, trigger decision.

### Extract visual frames from a video

```bash
# Auto mode: only extracts if transcript is visually dense
showntell extract "https://youtube.com/watch?v=..." \
  --transcript-file transcript.srt \
  --mode auto \
  --verbose

# Force mode: always extracts (no density gate, no frame cap)
showntell extract "https://youtube.com/watch?v=..." \
  --transcript-file transcript.srt \
  --mode force \
  --output-dir ./frames/ \
  --verbose
```

Output: JSON manifest with frame paths, timestamps, and surrounding transcript context.

### Use as a library

```python
from showntell import extract, analyze
from showntell.transcript import parse
from showntell.deictic import detect_deictic_cues, load_patterns

# Analyze transcript density
result = analyze(transcript=text, transcript_format="srt")
print(result['density_score'], result['triggered'])

# Full extraction
result = extract(
    url="https://youtube.com/watch?v=...",
    transcript=text,
    mode="force",
    output_dir="./frames/",
    verbose=True,
)
for frame in result['frames']:
    print(f"[{frame['timestamp_str']}] {frame['frame_path']}")
```

## Supported Transcript Formats

| Format | Extension | Auto-detected |
|--------|-----------|---------------|
| SubRip (SRT) | `.srt` | Yes |
| WebVTT | `.vtt` | Yes |
| YouTube API JSON | `.json` | Yes |
| Whisper JSON | `.json` | Yes |
| Defuddle | `.txt` | Yes |

Format is auto-detected from file extension and content. Override with `--transcript-format`.

## CLI Reference

```
showntell extract URL [OPTIONS]
  --mode auto|force              Extraction mode (default: auto)
  --transcript-file FILE         Transcript file (or pipe via stdin)
  --transcript-format FORMAT     Override auto-detection
  --output-dir DIR               Frame output directory
  --patterns FILE                Custom deictic patterns JSON
  --language LANG                Pattern language (default: en)
  --density-threshold FLOAT      Cues/min for auto-trigger (default: 0.5)
  --min-cues INT                 Min unique cue timestamps (default: 5)
  -v, --verbose                  Progress output to stderr

showntell analyze [OPTIONS]
  (same options as extract, minus URL, --mode, --output-dir)

showntell check
  Verify ffmpeg, ffprobe, yt-dlp availability
```

## Auto vs Force Mode

| | Auto | Force |
|---|---|---|
| Density gate | Yes (0.5 cues/min + 5 cues) | No |
| Scene threshold | 0.3 | 0.25 (more sensitive) |
| Frame cap | 20 | None |
| Gap fill threshold | 120s | 90s |

**Auto** is for pipelines where you want visual extraction to trigger only when it matters. **Force** is when you know the video has visual content and want comprehensive coverage.

## Custom Deictic Patterns

Ship your own patterns for different languages or domains:

```json
{
  "language": "custom",
  "patterns": [
    {"pattern": "\\bas you can see\\b", "category": "explicit_visual"},
    {"pattern": "\\bnext slide\\b", "category": "transition"}
  ]
}
```

```bash
showntell analyze --patterns my_patterns.json --transcript-file talk.srt
```

Categories: `explicit_visual`, `transition`, `spatial`, `demonstrative`. Add your own — they're just labels for priority sorting.

## How the Funnel Works

```
Transcript  ──→  Deictic detection (regex, free)     ──┐
                                                       ├──→ Merge + dedup timestamps
Video file  ──→  Scene detection (ffmpeg, free)       ──┤
                                                       ├──→ Gap fill
                 Duration check                       ──┘
                                                       │
                                              Extract frames (ffmpeg -ss)
                                                       │
                                              Perceptual dedup (dhash)
                                                       │
                                              JSON manifest + frame files
```

Every step before "Extract frames" is zero-cost (local ffmpeg or regex). The only output is a set of JPEG files and a JSON manifest.

## Zero Dependencies

showntell has no Python dependencies. Only stdlib. System tools (ffmpeg, yt-dlp) are required for video processing but are not Python packages.

## License

MIT
