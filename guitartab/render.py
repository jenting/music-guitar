"""Write tab as plain text and as a Guitar Pro 5 file."""
from pathlib import Path

import guitarpro as gp

from .fingering import TabSlot

NAMES = "C C# D D# E F F# G G# A A# B".split()


def to_text(tab, tuning, capo, bpm, beats_per_bar=4, steps=4, title="", bars_per_line=2) -> str:
    size = beats_per_bar * steps
    bars = tab[-1].position // size + 1 if tab else 0
    # cells[string][position] holds a fret; two characters fit frets up to 24.
    cells = [["--"] * (bars * size) for _ in tuning]
    for slot in tab:
        for string, fret in slot.frets:
            cells[string][slot.position] = str(fret).ljust(2, "-")

    labels = [NAMES[p % 12] for p in tuning]
    labels[-1] = labels[-1].lower()
    lines = [title] if title else []
    lines.append(f"Tempo ~{bpm:.0f}  {beats_per_bar}/4  Capo {capo or 'none'}  Tuning {' '.join(NAMES[p % 12] for p in tuning)}")
    lines.append("DRAFT: machine transcription, check by ear")
    count = "".join(str(b + 1).ljust(2 * steps) for b in range(beats_per_bar))
    for first in range(0, bars, bars_per_line):
        row = range(first, min(first + bars_per_line, bars))
        lines += ["", "   " + " ".join(f"[{b + 1}]".ljust(2 * size + 1) for b in row).rstrip()]
        lines.append("    " + "  ".join(count for _ in row).rstrip())
        for string in reversed(range(len(tuning))):
            body = "|".join("-" + "".join(cells[string][b * size:(b + 1) * size]) for b in row)
            lines.append(f"{labels[string]:<2}|{body}|")
    return "\n".join(lines) + "\n"


def to_guitar_pro(path: Path, tab: list[TabSlot], tuning, capo, bpm, beats_per_bar=4, steps=4, title="") -> None:
    song = gp.models.Song(title=title, tempo=max(1, round(bpm)))
    size = beats_per_bar * steps
    bars = tab[-1].position // size + 1 if tab else 1

    song.measureHeaders = []
    for number in range(bars):
        song.measureHeaders.append(
            gp.models.MeasureHeader(
                number=number + 1,
                start=gp.models.Duration.quarterTime * (1 + number * beats_per_bar),
                timeSignature=gp.models.TimeSignature(numerator=beats_per_bar),
            )
        )
    track = gp.models.Track(song, name="Guitar", offset=capo)
    count = len(tuning)
    track.strings = [gp.models.GuitarString(i + 1, p) for i, p in enumerate(reversed(tuning))]
    song.tracks = [track]

    for number, measure in enumerate(track.measures):
        voice = measure.voices[0]
        here = [s for s in tab if s.position // size == number]
        starts = [s.position % size for s in here]
        if not starts or starts[0] > 0:
            _add(voice, None, (starts[0] if starts else size), steps, count)
        for i, slot in enumerate(here):
            until = starts[i + 1] if i + 1 < len(starts) else size
            _add(voice, slot, until - starts[i], steps, count)
    gp.write(song, str(path), version=(5, 1, 0))


def _add(voice, slot, length, steps, string_count) -> None:
    """Append notes (or a rest) lasting length steps, tying across note values if needed."""
    first = True
    while length:
        # Largest plain note value that fits.
        value = next(v for v in (1, 2, 4, 8, 16) if 4 * steps // v <= length and 4 * steps % v == 0)
        status = gp.models.BeatStatus.normal if slot else gp.models.BeatStatus.rest
        beat = gp.models.Beat(voice, duration=gp.models.Duration(value=value), status=status)
        for string, fret in slot.frets if slot else ():
            kind = gp.models.NoteType.normal if first else gp.models.NoteType.tie
            beat.notes.append(gp.models.Note(beat, value=fret, string=string_count - string, type=kind))
        voice.beats.append(beat)
        length -= 4 * steps // value
        first = False
