"""showntell — Extract visual context from videos.

Transcripts capture what was said. showntell captures what was shown.
"""

__version__ = "0.5.0"

from showntell.pipeline import run as extract
from showntell.pipeline import analyze

__all__ = ["extract", "analyze", "__version__"]
