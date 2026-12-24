"""Place note events on a beat grid."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .pitch import NoteEvent


@dataclass(frozen=True)
class Slot:
    """Notes that start together; position counts grid steps from bar 1."""

    position: int
    notes: tuple[NoteEvent, ...]


def track_beats(wav: Path) -> np.ndarray:
    """Beat times in seconds. Empty if no steady pulse is found."""
    import librosa

    samples, rate = librosa.load(str(wav), sr=None)
    _, beats = librosa.beat.beat_track(y=samples, sr=rate, units="time")
    return np.asarray(beats, dtype=float)


def fixed_beats(bpm: float, first: float, last: float) -> np.ndarray:
    """An even pulse starting at the first note."""
    step = 60.0 / bpm
    return first + step * np.arange(int(np.ceil((last - first) / step)) + 2)


def tempo_of(beats: np.ndarray) -> float:
    return 60.0 / float(np.median(np.diff(beats)))


def quantize(notes: list[NoteEvent], beats: np.ndarray, steps: int = 4) -> list[Slot]:
    """Snap note starts to the nearest 1/steps of a beat. Bar 1 opens on the first note's beat."""
    if not notes:
        return []
    if len(beats) < 2:
        raise ValueError("need at least two beats")
    positions = [round(_beat_at(n.start, beats) * steps) for n in notes]
    origin = min(positions) // steps * steps
    slots: dict[int, dict[int, NoteEvent]] = {}
    for position, note in zip(positions, notes):
        same = slots.setdefault(position - origin, {})
        if note.pitch not in same or note.strength > same[note.pitch].strength:
            same[note.pitch] = note
    return [Slot(p, tuple(slots[p][k] for k in sorted(slots[p]))) for p in sorted(slots)]


def _beat_at(time: float, beats: np.ndarray) -> float:
    """Fractional beat index, extended at a constant rate outside the tracked range."""
    if time < beats[0]:
        return (time - beats[0]) / (beats[1] - beats[0])
    if time > beats[-1]:
        return len(beats) - 1 + (time - beats[-1]) / (beats[-1] - beats[-2])
    return float(np.interp(time, beats, np.arange(len(beats))))
