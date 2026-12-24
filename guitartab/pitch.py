"""Audio to note events, using Spotify's basic-pitch."""
import contextlib
import functools
import io
import logging
import warnings
from dataclasses import dataclass, replace
from pathlib import Path

MIN_ATTACK = 1.15  # smallest energy rise that counts as a new pluck
MAX_GAP = 0.5  # seconds a string may seem silent and still be the same note


@dataclass(frozen=True)
class NoteEvent:
    start: float  # seconds
    end: float
    pitch: int  # MIDI number
    strength: float  # 0..1


@functools.lru_cache(maxsize=1)
def _model():
    logging.getLogger().setLevel(logging.ERROR)  # hides notices about unused backends
    warnings.filterwarnings("ignore", module="resampy")
    from basic_pitch import ICASSP_2022_MODEL_PATH
    from basic_pitch.inference import Model

    return Model(ICASSP_2022_MODEL_PATH)


def detect(wav: Path, low: int, high: int, sensitivity: float = 0.5) -> list[NoteEvent]:
    """Notes between MIDI pitches low and high. Higher sensitivity finds more notes."""
    with contextlib.redirect_stdout(io.StringIO()):  # basic-pitch prints debug output
        model = _model()
        from basic_pitch.inference import predict

        _, _, raw = predict(
            str(wav),
            model,
            onset_threshold=1.0 - sensitivity,
            frame_threshold=0.6 * (1.0 - sensitivity),
            minimum_note_length=80,
            minimum_frequency=_hz(low - 0.5),
            maximum_frequency=_hz(high + 0.5),
        )
    notes = [NoteEvent(float(s), float(e), int(p), float(a)) for s, e, p, a, _ in raw]
    notes = sorted((n for n in notes if low <= n.pitch <= high), key=lambda n: (n.start, n.pitch))
    return merge_ringing(notes, _attacks(wav, notes))


def merge_ringing(notes: list[NoteEvent], attacks: list[float]) -> list[NoteEvent]:
    """Rejoin notes the model split while a string was still ringing.

    attacks holds, per note, the energy at its pitch just after the start divided by
    the energy just before. A real pluck raises it; a split leaves it flat or falling.
    """
    kept: list[NoteEvent] = []
    latest: dict[int, int] = {}  # pitch -> index in kept
    for note, attack in zip(notes, attacks):
        index = latest.get(note.pitch)
        if index is not None and attack < MIN_ATTACK and note.start - kept[index].end < MAX_GAP:
            kept[index] = replace(kept[index], end=max(kept[index].end, note.end))
            continue
        latest[note.pitch] = len(kept)
        kept.append(note)
    return kept


def _attacks(wav: Path, notes: list[NoteEvent]) -> list[float]:
    if not notes:
        return []
    import librosa
    import numpy as np

    samples, rate = librosa.load(str(wav), sr=None)
    hop = 256
    base = min(n.pitch for n in notes)
    bins = max(n.pitch for n in notes) - base + 1
    energy = np.abs(librosa.cqt(samples, sr=rate, hop_length=hop, fmin=_hz(base), n_bins=bins))
    result = []
    for note in notes:
        row, frame = energy[note.pitch - base], int(note.start * rate / hop)
        before, after = row[max(0, frame - 8) : max(1, frame - 1)], row[frame + 3 : frame + 10]
        result.append(float(after.mean() / (before.mean() + 1e-3)) if len(after) else 0.0)
    return result


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)
