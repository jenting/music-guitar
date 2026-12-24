"""Audio to note events, using Spotify's basic-pitch."""
import contextlib
import functools
import io
import logging
import warnings
from dataclasses import dataclass
from pathlib import Path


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


def detect(wav: Path, low: int, high: int, sensitivity: float = 0.35) -> list[NoteEvent]:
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
    return sorted((n for n in notes if low <= n.pitch <= high), key=lambda n: (n.start, n.pitch))


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)
