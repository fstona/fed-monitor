"""Market-implied policy path -- DEFERRED TO v2.

Planned approach (see CLAUDE.md -> "Roadmap"): derive cut/hold/hike
probabilities for upcoming FOMC meetings. Candidate sources, in order of
effort:

  1. Atlanta Fed "Market Probability Tracker" (publishes implied probabilities
     directly; lowest effort, their methodology).
  2. Compute from fed funds futures (ZQ) ourselves (full control; needs a
     reliable futures feed).
  3. Bloomberg / Refinitiv terminal feed.

Intentionally left unimplemented for v1.
"""
from __future__ import annotations


def implied_probabilities():  # pragma: no cover - v2 placeholder
    raise NotImplementedError("Market-implied path is a v2 feature (see CLAUDE.md).")
