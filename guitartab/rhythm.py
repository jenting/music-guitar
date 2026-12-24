"""Place note events on a beat grid."""
from dataclasses import dataclass
from pathlib import Path
from statistics import median_low

import numpy as np

from .pitch import NoteEvent

MISSED_MARK = 1.75  # a gap this many times the usual one means a downbeat was not marked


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


def fixed_beats(bpm: float, first: float, last: float, downbeat: float | None = None) -> np.ndarray:
    """An even pulse from the first note, or in phase with downbeat if given."""
    step = 60.0 / bpm
    if downbeat is not None:
        first = downbeat + step * np.floor((first - downbeat) / step)
    return first + step * np.arange(int(np.ceil((last - first) / step)) + 2)


def tempo_of(beats: np.ndarray) -> float:
    return 60.0 / float(np.median(np.diff(beats)))


def snap(times: list[float], targets: np.ndarray, reach: float = 0.12) -> list[float]:
    """Move each time onto the nearest target, if one is within reach."""
    targets = np.asarray(targets)
    nearest = [float(targets[np.abs(targets - t).argmin()]) for t in times]
    return [n if abs(n - t) <= reach else t for t, n in zip(times, nearest)]


def follow_downbeats(
    beats: np.ndarray, downbeats: list[float], beats_per_bar: int, bars_between: int | None = None
) -> tuple[np.ndarray, list[int]]:
    """Rebuild the beats so every downbeat opens a bar.

    Between two downbeats the tracked beats are stretched to bars_between bars (default: the
    nearest whole number), keeping local tempo changes. With bars_between, a gap about twice
    the usual length counts as a missed mark. Returns the beats and the bar counts.
    """
    marks = [_beat_at(t, beats) for t in downbeats]
    if bars_between and len(downbeats) > 1:
        gaps = np.diff(downbeats)
        gaps = gaps / median_low(gaps)  # the low median copes with one long gap out of two
        bars = [bars_between * (round(g) if g >= MISSED_MARK else 1) for g in gaps]
    else:
        bars = [max(1, round((b - a) / beats_per_bar)) for a, b in zip(marks, marks[1:])]
    places = [marks[0] - k for k in range(int(np.ceil(max(marks[0], 0))), 0, -1)]
    for a, b, count in zip(marks, marks[1:], bars):
        places += list(np.linspace(a, b, count * beats_per_bar, endpoint=False))
    places += [marks[-1] + k for k in range(int(np.ceil(max(len(beats) - 1 - marks[-1], 0))) + 2)]
    return np.array([_time_at(p, beats) for p in places]), bars


def quantize(
    notes: list[NoteEvent],
    beats: np.ndarray,
    steps: int = 4,
    beats_per_bar: int = 4,
    downbeat: float | None = None,
) -> list[Slot]:
    """Snap note starts to the nearest 1/steps of a beat.

    Bar 1 opens on the first note's beat, unless downbeat gives the time of some bar's
    first beat; then bar lines follow it and bar 1 may start with rests.
    """
    if not notes:
        return []
    if len(beats) < 2:
        raise ValueError("need at least two beats")
    positions = [round(_beat_at(n.start, beats) * steps) for n in notes]
    origin = first_bar(notes, beats, steps, beats_per_bar, downbeat) * steps
    slots: dict[int, dict[int, NoteEvent]] = {}
    for position, note in zip(positions, notes):
        same = slots.setdefault(position - origin, {})
        if note.pitch not in same or note.strength > same[note.pitch].strength:
            same[note.pitch] = note
    return [Slot(p, tuple(slots[p][k] for k in sorted(slots[p]))) for p in sorted(slots)]


def first_bar(
    notes: list[NoteEvent], beats: np.ndarray, steps: int, beats_per_bar: int, downbeat: float | None = None
) -> int:
    """Index of the beat that opens bar 1; negative if bar 1 starts before the first beat."""
    beat = min(round(_beat_at(n.start, beats) * steps) for n in notes) // steps
    if downbeat is None:
        return beat
    anchor = round(_beat_at(downbeat, beats))
    return anchor + (beat - anchor) // beats_per_bar * beats_per_bar


def _beat_at(time: float, beats: np.ndarray) -> float:
    """Fractional beat index, extended at a constant rate outside the tracked range."""
    if time < beats[0]:
        return (time - beats[0]) / (beats[1] - beats[0])
    if time > beats[-1]:
        return len(beats) - 1 + (time - beats[-1]) / (beats[-1] - beats[-2])
    return float(np.interp(time, beats, np.arange(len(beats))))


def _time_at(place: float, beats: np.ndarray) -> float:
    """Inverse of _beat_at."""
    last = len(beats) - 1
    if place < 0:
        return float(beats[0] + place * (beats[1] - beats[0]))
    if place > last:
        return float(beats[-1] + (place - last) * (beats[-1] - beats[-2]))
    return float(np.interp(place, np.arange(len(beats)), beats))
