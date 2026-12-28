"""Does the scene tell its story? Checks on numbers from the 3D layout, before anything is painted.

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


def cause_first(seen_px: Sequence[float], reacts: int, *, big: float = 0.02, height: float, lead: int = 8,
                arrives: int | None = None) -> list[str]:
    """`seen_px` is the largest size on screen of the threat (or any cause) at every frame from 1; `reacts` is the frame the hero answers it.

    The cause must be plainly visible, at least `big` of the picture's height, for `lead` frames before the answer.
    `arrives` is the frame it reaches the hero: whoever dodges, catches or strikes has to begin before that, not after.
    """
    late = [] if arrives is None or reacts < arrives else [
        f"the hero only starts to answer at frame {reacts}, but it reaches them at frame {arrives}: start the answer earlier or send it later"]
    before = sum(1 for px in seen_px[: max(0, reacts - 1)] if px >= big * height)
    if before >= lead:
        return late
    return late + [f"the hero reacts at frame {reacts}, but what they react to was plainly visible for only {before} frames before that (want {lead}): "
            "the viewer sees an answer without a question"]


def face_reads(face_px: Sequence[float], seen: Sequence[bool] | None = None, *, small: float = 96.0, share: float = 0.5) -> list[str]:
    """`face_px` is the height of the face at every frame, in the pixels the VIDEO MODEL draws (not the finished size); `seen` is where it faces us.

    The model draws in tiles of about 32 pixels: a face of 45 has hardly more than one, so it goes soft and changes. Ask for `small` or more in at
    least `share` of the frames that show it. The same holds for a watch's dial or an animal's head.
    """
    shown = [px for px, on in zip(face_px, seen or [True] * len(face_px)) if on]
    if not shown:
        return ["the face is never seen"]
    clear = sum(px >= small for px in shown)
    if clear >= share * len(shown):
        return []
    return [f"the face is {small:.0f} pixels tall or more in only {clear} of the {len(shown)} frames that show it (middle size {sorted(shown)[len(shown) // 2]:.0f}): "
            "bring the camera closer, use a longer lens, or film those moments as their own closer shot"]
