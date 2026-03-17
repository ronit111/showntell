# showntell

**Transcripts capture what was said. showntell captures what was shown.**

A frame extraction toolkit for LLM agents. showntell detects when speakers reference on-screen content, identifies visual transitions, and extracts the key frames. Your LLM describes them.

## The Problem

Video is the dominant knowledge medium, but most extraction tools only give you the transcript. A 40-minute conference talk with 15 slides? You get the words, but the architecture diagrams, scoring tables, flowcharts, and code on screen are gone.

showntell recovers that missing visual layer by extracting the right frames at the right moments. Pair it with any vision-capable LLM to get full visual context.

## How It Works

showntell handles extraction. Your LLM handles understanding.

**showntell's job** (deterministic, zero API cost):

1. **Deictic detection** — Regex pattern matching on the transcript to find moments where the speaker references something visual ("as you can see on this slide", "look at this chart"). 23 patterns across 4 categories.

2. **Scene change detection** — ffmpeg's scene filter identifies visual transitions (slide changes, screen share toggles, new diagrams) that the speaker may discuss without verbal cue.

3. **Gap filling** — Interval sampling at midpoints of temporal gaps where neither signal fires. Catches scrolling documents and static slides held for long periods.

4. **Perceptual deduplication** — dhash via ffmpeg raw pixels removes duplicate frames where the same slide appears at multiple timestamps.

**Your LLM's job** (the part that requires intelligence):
- Read each extracted frame (JPEG) with vision capabilities
- Describe what's shown: slide content, diagram structure, code on screen
- Weave visual descriptions into the transcript at the right timestamps
- Translate non-English transcripts before analysis (see [Multilingual Support](#multilingual-support))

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

## Using with LLM Agents

showntell is designed to be called by LLM agents that can see images. The typical workflow:

```
1. Agent gets a video URL and transcript
2. Agent calls: showntell extract <url> --transcript-file t.txt --mode force
3. showntell returns JSON manifest with frame paths
4. Agent reads each frame (JPEG) using vision capabilities
5. Agent describes meaningful frames, skips talking-head shots
6. Agent weaves visual descriptions into the transcript
```

### Claude Code example

In a Claude Code skill or session:

```bash
# Extract frames
showntell extract "https://youtube.com/watch?v=abc" \
  --transcript-file /tmp/transcript.txt \
  --mode force \
  --output-dir /tmp/frames/ \
  --verbose
```

Then read each frame path from the JSON output using Claude's vision, and describe what's shown:

```
> **[Visual @ 5:23]** Slide titled "System Architecture" showing three
> horizontal layers: Data Ingestion (Kafka), Processing (Spark + Flink),
> and Output (API + Dashboard). Arrows show left-to-right data flow.
```

### OpenAI / other agents

Same CLI, same JSON output. Pass frame paths to your vision model's API:

```python
import json
from showntell import extract

result = extract(url=url, transcript=text, mode="force", output_dir="./frames/")

for frame in result['frames']:
    # Pass frame['frame_path'] to your vision API
    # Use frame['surrounding_transcript'] for context
    pass
```

## Multilingual Support

showntell's deictic patterns are English-only. For non-English video transcripts, the recommended workflow is **translate, then analyze**:

1. **Translate** the transcript to English using your LLM (preserve timestamps and deictic constructions)
2. **Extract** using the translated text — English patterns will match correctly
3. **Track provenance** with `--source-language` so results include translation metadata

```bash
showntell extract "https://youtube.com/watch?v=..." \
  --transcript-file translated_transcript.txt \
  --source-language ja \
  --mode force \
  --verbose
```

The `--source-language` flag adds two fields to the JSON output:
- `source_language` — the original language code (e.g., `"ja"`, `"es"`)
- `translated` — `true` when source differs from pattern language

For translated content, use `--mode force` rather than `auto`. Scene detection works on raw video pixels regardless of transcript language, providing reliable frame extraction even if some deictic phrases don't perfectly match after translation.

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
  --source-language LANG         Original transcript language before translation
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

**Auto** is for pipelines where you want visual extraction to trigger only when it matters. **Force** is when you know the video has visual content and want comprehensive coverage. Use force for translated transcripts.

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
                                                       │
                                              ── YOUR LLM DESCRIBES FRAMES ──
```

Everything above the LLM step is deterministic and free. showntell handles the extraction; your LLM handles the understanding.

## Zero Dependencies

showntell has no Python dependencies. Only stdlib. System tools (ffmpeg, yt-dlp) are required for video processing but are not Python packages.

## License

MIT
