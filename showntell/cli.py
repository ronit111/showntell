"""Command-line interface for showntell."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from showntell import __version__
from showntell.frames import check_tool


def cmd_extract(args: argparse.Namespace) -> None:
    """Run the full extraction pipeline."""
    from showntell.pipeline import run

    transcript = _read_transcript(args)

    result = run(
        url=args.url,
        transcript=transcript,
        mode=args.mode,
        transcript_format=args.transcript_format,
        output_dir=args.output_dir,
        patterns_path=args.patterns,
        language=args.language,
        source_language=args.source_language,
        density_threshold=args.density_threshold,
        min_cues=args.min_cues,
        verbose=args.verbose,
    )

    print(json.dumps(result, indent=2))


def cmd_analyze(args: argparse.Namespace) -> None:
    """Run deictic analysis only (no video download)."""
    from showntell.pipeline import analyze

    transcript = _read_transcript(args)

    result = analyze(
        transcript=transcript,
        transcript_format=args.transcript_format,
        patterns_path=args.patterns,
        language=args.language,
        source_language=args.source_language,
        density_threshold=args.density_threshold,
        min_cues=args.min_cues,
        verbose=args.verbose,
    )

    print(json.dumps(result, indent=2))


def cmd_check(args: argparse.Namespace) -> None:
    """Check availability of required system tools."""
    tools = {
        'ffmpeg': 'Frame extraction and scene detection',
        'ffprobe': 'Video duration detection',
        'yt-dlp': 'Video download',
    }

    all_ok = True
    for tool, purpose in tools.items():
        available = check_tool(tool)
        status = "OK" if available else "MISSING"
        if not available:
            all_ok = False
        print(f"  {tool:12s} {status:8s} {purpose}")

    if not all_ok:
        print("\nInstall missing tools:")
        print("  brew install ffmpeg yt-dlp")
        print("  # or: apt install ffmpeg && pip install yt-dlp")
        sys.exit(1)
    else:
        print("\nAll tools available.")


def _read_transcript(args: argparse.Namespace) -> str:
    """Read transcript from file or stdin."""
    if hasattr(args, 'transcript_file') and args.transcript_file:
        return Path(args.transcript_file).read_text()
    elif not sys.stdin.isatty():
        return sys.stdin.read()
    else:
        print("Error: provide --transcript-file or pipe transcript via stdin", file=sys.stderr)
        sys.exit(1)


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    """Add arguments shared between extract and analyze commands."""
    parser.add_argument(
        '--transcript-file',
        help='Path to transcript file (or pipe via stdin)',
    )
    parser.add_argument(
        '--transcript-format',
        choices=['auto', 'srt', 'vtt', 'defuddle', 'youtube_json', 'whisper_json'],
        default='auto',
        help='Transcript format (default: auto-detect)',
    )
    parser.add_argument(
        '--patterns',
        help='Custom deictic patterns JSON file',
    )
    parser.add_argument(
        '--language',
        default='en',
        help='Pattern language code (default: en)',
    )
    parser.add_argument(
        '--source-language',
        default=None,
        help='Original language of the transcript before translation (e.g., ja, es). '
             'When set, results include translation metadata.',
    )
    parser.add_argument(
        '--density-threshold',
        type=float,
        default=0.5,
        help='Deictic cues per minute threshold for auto-trigger (default: 0.5)',
    )
    parser.add_argument(
        '--min-cues',
        type=int,
        default=5,
        help='Minimum unique cue timestamps for auto-trigger (default: 5)',
    )
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Print progress to stderr',
    )


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        prog='showntell',
        description='Extract visual context from videos. '
                    'Transcripts capture what was said; showntell captures what was shown.',
    )
    parser.add_argument(
        '--version',
        action='version',
        version=f'showntell {__version__}',
    )

    subparsers = parser.add_subparsers(dest='command', required=True)

    # extract
    p_extract = subparsers.add_parser(
        'extract',
        help='Download video, extract frames at visual moments, deduplicate',
    )
    p_extract.add_argument('url', help='Video URL (YouTube or any yt-dlp source)')
    p_extract.add_argument(
        '--mode',
        choices=['auto', 'force'],
        default='auto',
        help='auto: density-gated extraction; force: always extract (default: auto)',
    )
    p_extract.add_argument(
        '--output-dir',
        help='Output directory for frames (default: temp directory)',
    )
    _add_common_args(p_extract)
    p_extract.set_defaults(func=cmd_extract)

    # analyze
    p_analyze = subparsers.add_parser(
        'analyze',
        help='Analyze transcript for visual density (no video download)',
    )
    _add_common_args(p_analyze)
    p_analyze.set_defaults(func=cmd_analyze)

    # check
    p_check = subparsers.add_parser(
        'check',
        help='Verify required system tools (ffmpeg, yt-dlp)',
    )
    p_check.set_defaults(func=cmd_check)

    args = parser.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
