"""Does the scene tell its story? Two checks on numbers from the 3D layout, before anything is painted.

The owner's words about a film that had passed every other check: "It looks like she's the one moving and not the camera around her",
and "the bullets come later like an after thought".
"""

from __future__ import annotations

from typing import Sequence


def orbit_reads(camera: Sequence[float], hero: Sequence[float], *, moving: float = 0.5, share: float = 0.35) -> list[str]:
    """`camera` and `hero` are degrees round the vertical axis at every frame (unwrapped). A circling camera is only felt round a still hero."""
    if len(camera) != len(hero):
        raise ValueError("camera and hero need one angle for every frame")
    bad = [i + 2 for i in range(len(camera) - 1)
           if abs(camera[i + 1] - camera[i]) >= moving and abs(hero[i + 1] - hero[i]) > share * abs(camera[i + 1] - camera[i])]
    if not bad:
        return []
    return [f"the hero turns while the camera circles, in {len(bad)} frames from {bad[0]} to {bad[-1]}: "
            "it will look as if the hero spins and the camera stands still. Hold the hero, or stop the camera for the turn"]


def cause_first(seen_px: Sequence[float], reacts: int, *, big: float = 0.02, height: float, lead: int = 8) -> list[str]:
    """`seen_px` is the largest size on screen of the threat (or any cause) at every frame from 1; `reacts` is the frame the hero answers it.

    The cause must be plainly visible, at least `big` of the picture's height, for `lead` frames before the answer.
    """
    before = sum(1 for px in seen_px[: max(0, reacts - 1)] if px >= big * height)
    if before >= lead:
        return []
    return [f"the hero reacts at frame {reacts}, but what they react to was plainly visible for only {before} frames before that (want {lead}): "
            "the viewer sees an answer without a question"]
