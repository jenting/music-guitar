import argparse
import re
import sys
import tempfile
from pathlib import Path

import soundfile

from . import audio, click, fingering, pdf, pitch, render, rhythm, tap

TUNINGS = {
    "standard": fingering.STANDARD,
    "drop-d": (38, 45, 50, 55, 59, 64),
    "dadgad": (38, 45, 50, 55, 57, 62),
    "open-g": (38, 43, 50, 55, 59, 62),
    "half-down": (39, 44, 49, 54, 58, 63),
}
MAX_FRET = 20


def seconds(text: str) -> float:
    """Accepts 75, 75.5 or 1:15."""
    if not re.fullmatch(r"(\d+:)?\d+(\.\d+)?", text):
        raise argparse.ArgumentTypeError(f"not a time: {text}")
    total = 0.0
    for part in text.split(":"):
        total = total * 60 + float(part)
    return total


def time_list(text: str) -> list[float]:
    times = [seconds(part.strip()) for part in text.split(",")]
    if any(b <= a for a, b in zip(times, times[1:])):
        raise argparse.ArgumentTypeError("times must be in increasing order")
    return times


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="guitartab", description="Guitar music only: draft tab from a local audio or video file of solo guitar.")
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--output", type=Path, help="output path without extension (default: next to the input)")
    p.add_argument("--start", type=seconds, default=0.0, help="start time, e.g. 12.5 or 1:05")
    p.add_argument("--end", type=seconds, help="end time")
    p.add_argument("--tuning", choices=TUNINGS, default="standard")
    p.add_argument("--capo", type=int, choices=range(0, 13), default=0, metavar="0-12")
    p.add_argument("--position", type=int, choices=range(1, 16), metavar="1-15",
                   help="fret where the index finger mostly sits, counted from the capo")
    p.add_argument("--bpm", type=float, help="fixed tempo; beat 1 is the first note or --downbeat (default: detect beats)")
    p.add_argument("--beats-per-bar", type=int, choices=range(2, 8), default=4, metavar="2-7")
    p.add_argument("--tap", action="store_true",
                   help="play the recording and tap SPACE on each bar's first beat instead of typing --downbeat")
    p.add_argument("--mark-every", type=int, choices=range(1, 65), metavar="BARS",
                   help="bars between one --downbeat time and the next (default: work it out from the tempo; 1 with --tap)")
    p.add_argument("--check", action="store_true",
                   help="also write the recording with clicks: high on each bar's first beat, low on the others")
    p.add_argument("--grid", type=int, choices=(8, 12, 16), default=16,
                   help="notes per whole note: 8 eighths, 12 eighth-note triplets, 16 sixteenths")
    p.add_argument("--downbeat", type=time_list, metavar="TIME[,TIME...]",
                   help="times in the file where a bar starts; add one every few bars to keep long pieces aligned")
    p.add_argument("--sensitivity", type=float, default=0.35, help="0.1 (fewer notes) to 0.9 (more notes)")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.input.is_file():
        parser.error(f"no such file: {args.input}")
    if args.end is not None and args.end <= args.start:
        parser.error("--end must be after --start")
    if args.downbeat is not None and (
        args.downbeat[0] < args.start or (args.end is not None and args.downbeat[-1] > args.end)
    ):
        parser.error("--downbeat must lie between --start and --end")
    if args.tap and args.downbeat:
        parser.error("use either --tap or --downbeat")
    if args.mark_every and not args.tap and len(args.downbeat or []) < 2:
        parser.error("--mark-every needs at least two --downbeat times")
    if args.bpm is not None and not 20 <= args.bpm <= 400:
        parser.error("--bpm must be between 20 and 400")
    if not 0.1 <= args.sensitivity <= 0.9:
        parser.error("--sensitivity must be between 0.1 and 0.9")

    tuning = TUNINGS[args.tuning]
    steps = args.grid // 4
    mark_every = args.mark_every or (1 if args.tap else None)
    marks = [t - args.start for t in args.downbeat or []]
    base = args.output or args.input.with_suffix("")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "audio.wav"
            audio.extract(args.input, wav, args.start, args.end)
            if args.tap:
                marks = tap.record(wav)
                if not marks:
                    print("No taps recorded; nothing written.", file=sys.stderr)
                    return 1
                again = f"--downbeat {','.join(f'{t + args.start:.2f}' for t in marks)}"
                if len(marks) > 1:
                    again += f" --mark-every {mark_every}"
                print(f"To reuse these taps: {again}")
            notes = pitch.detect(wav, min(tuning) + args.capo, max(tuning) + MAX_FRET, args.sensitivity)
            if not notes:
                print("No notes found. Try a higher --sensitivity.", file=sys.stderr)
                return 1
            if args.check:
                samples, rate = soundfile.read(str(wav))
            starts = [n.start for n in notes]
            downbeats = rhythm.snap(marks, starts)
            first_downbeat = downbeats[0] if downbeats else None
            if args.bpm:
                beats = rhythm.fixed_beats(args.bpm, notes[0].start, notes[-1].end, first_downbeat)
            else:
                beats = rhythm.track_beats(wav)
                if len(downbeats) == 1 and len(beats) > 1:
                    # A lone mark picks the beat; the tracker places it more precisely than an ear.
                    first_downbeat = rhythm.snap(marks, beats, float("inf"))[0]
                    downbeats = [first_downbeat]
    except KeyboardInterrupt:
        print("\nCancelled; nothing written.", file=sys.stderr)
        return 130
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if len(beats) < 2:
        print("No steady beat found; assuming 120 BPM. Set --bpm for a better result.", file=sys.stderr)
        beats = rhythm.fixed_beats(120, notes[0].start, notes[-1].end, first_downbeat)
    bar_counts = []
    if downbeats:
        beats, bar_counts = rhythm.follow_downbeats(beats, downbeats, args.beats_per_bar, mark_every)

    bpm = rhythm.tempo_of(beats)
    slots = rhythm.quantize(notes, beats, steps, args.beats_per_bar, first_downbeat)
    tab, dropped = fingering.assign(slots, tuning, args.capo, MAX_FRET, args.position)
    text = render.to_text(tab, tuning, args.capo, bpm, args.beats_per_bar, steps, args.input.stem)

    base.parent.mkdir(parents=True, exist_ok=True)
    text_path, gp_path = Path(f"{base}.tab.txt"), Path(f"{base}.gp5")
    text_path.write_text(text, encoding="utf-8")
    render.to_guitar_pro(gp_path, tab, tuning, args.capo, bpm, args.beats_per_bar, steps, args.input.stem)
    pdf_path = Path(f"{base}.pdf")
    pdf.write(pdf_path, tab, tuning, args.capo, bpm, args.beats_per_bar, steps, args.input.stem)
    print(text)
    print(f"{sum(len(s.frets) for s in tab)} notes, {dropped} dropped as unplayable")
    if bar_counts:
        print(f"Bars between downbeats: {', '.join(map(str, bar_counts))} (if wrong, set --mark-every)")
    print(f"Wrote {pdf_path}, {gp_path} and {text_path}")
    if args.check:
        check_path = Path(f"{base}.check.wav")
        opening = rhythm.first_bar(notes, beats, steps, args.beats_per_bar, first_downbeat)
        click.write(check_path, samples, rate, beats, opening, args.beats_per_bar)
        print(f"Wrote {check_path}: the high click should fall on the first beat of every bar")
    return 0


if __name__ == "__main__":
    sys.exit(main())
