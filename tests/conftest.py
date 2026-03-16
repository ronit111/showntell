"""Shared pytest fixtures for the showntell test suite."""

from __future__ import annotations

from pathlib import Path

import pytest

from showntell.deictic import load_patterns
from showntell.transcript import parse

# ---------------------------------------------------------------------------
# Resolve sample file paths relative to this file so tests are portable.
# ---------------------------------------------------------------------------
_SAMPLES = Path(__file__).parent.parent / "samples"


@pytest.fixture(scope="session")
def sample_defuddle() -> str:
    return (_SAMPLES / "sample_defuddle.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def sample_srt() -> str:
    return (_SAMPLES / "sample.srt").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def sample_vtt() -> str:
    return (_SAMPLES / "sample.vtt").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def sample_youtube_json() -> str:
    return (_SAMPLES / "sample_youtube.json").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def sample_whisper_json() -> str:
    return (_SAMPLES / "sample_whisper.json").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def english_patterns():
    return load_patterns("en")


@pytest.fixture(scope="session")
def sample_segments(sample_defuddle):
    """Pre-parsed segments from the defuddle sample, shared by deictic and pipeline tests."""
    return parse(sample_defuddle, format="defuddle")
