import guitarpro as gp
import numpy as np
import pytest

from guitartab import cli, click, fingering, pdf, render, rhythm, tap
from guitartab.fingering import STANDARD, TabSlot
from guitartab.pitch import NoteEvent
from guitartab.rhythm import Slot


def note(pitch, start=0.0, strength=0.5):
    return NoteEvent(start, start + 0.4, pitch, strength)


def slot(position, *pitches):
    return Slot(position, tuple(note(p) for p in pitches))


def sounding(tab, tuning=STANDARD, capo=0):
    return [sorted(tuning[s] + capo + f for s, f in t.frets) for t in tab]


def test_quantize_groups_near_simultaneous_notes():
    beats = np.arange(0, 5) * 0.5
    slots = rhythm.quantize([note(40, 0.01), note(64, 0.03), note(60, 0.26)], beats)
    assert [(s.position, [n.pitch for n in s.notes]) for s in slots] == [(0, [40, 64]), (2, [60])]


def test_quantize_starts_bar_one_on_first_notes_beat():
    beats = np.arange(0, 9) * 0.5
    assert [s.position for s in rhythm.quantize([note(60, 1.25), note(62, 1.5)], beats)] == [2, 4]


def test_quantize_handles_notes_outside_tracked_beats():
    beats = np.array([1.0, 1.5, 2.0])
    assert [s.position for s in rhythm.quantize([note(60, 0.5), note(62, 3.0)], beats)] == [0, 20]


def test_quantize_follows_changing_tempo():
    beats = np.array([0, 0.5, 1.0, 1.8, 2.6])
    assert [s.position for s in rhythm.quantize([note(60, t) for t in beats], beats)] == [0, 4, 8, 12, 16]


def test_open_c_chord_uses_the_usual_shape():
    tab, dropped = fingering.assign([slot(0, 48, 52, 55, 60, 64)])
    assert tab[0].frets == ((1, 3), (2, 2), (3, 0), (4, 1), (5, 0))
    assert dropped == 0


def test_f_barre_chord_is_playable():
    tab, dropped = fingering.assign([slot(0, 41, 48, 53, 57, 60, 65)])
    assert [f for _, f in tab[0].frets] == [1, 3, 3, 2, 1, 1]
    assert dropped == 0


def test_line_up_the_neck_stays_in_position():
    line = [slot(i, p) for i, p in enumerate([76, 74, 72, 71, 72, 74, 76])]
    tab, _ = fingering.assign(line)
    frets = [f for t in tab for _, f in t.frets if f]
    assert sounding(tab) == [[p] for p in [76, 74, 72, 71, 72, 74, 76]]
    assert max(frets) - min(frets) <= 5


@pytest.mark.parametrize("capo", [0, 2, 5])
@pytest.mark.parametrize("tuning", cli.TUNINGS.values(), ids=cli.TUNINGS)
def test_pitches_survive_and_shapes_are_playable(tuning, capo):
    rng = np.random.default_rng(1)
    slots = []
    for i in range(40):
        pitches = rng.choice(np.arange(min(tuning) + capo, max(tuning) + 15), rng.integers(1, 5), replace=False)
        slots.append(slot(i, *sorted(int(p) for p in pitches)))
    tab, dropped = fingering.assign(slots, tuning, capo)
    assert sum(len(t.frets) for t in tab) + dropped == sum(len(s.notes) for s in slots)
    wanted = {s.position: {n.pitch for n in s.notes} for s in slots}
    for t, got in zip(tab, sounding(tab, tuning, capo)):
        assert set(got) <= wanted[t.position]
        assert len({s for s, _ in t.frets}) == len(t.frets)
        fretted = [f for _, f in t.frets if f]
        assert not fretted or max(fretted) - min(fretted) <= fingering.MAX_SPAN


def test_unreachable_chord_drops_the_weakest_note():
    notes = (note(40, strength=0.9), note(41, strength=0.2), note(64, strength=0.8))
    tab, dropped = fingering.assign([Slot(0, notes)])
    assert dropped == 1 and sounding(tab) == [[40, 64]]


def test_text_lines_align():
    tab = [TabSlot(0, ((0, 0), (5, 12))), TabSlot(18, ((4, 3),))]
    lines = render.to_text(tab, STANDARD, 0, 100).splitlines()
    strings = [l for l in lines if "|" in l]
    assert len(strings) == 6 and len({len(l) for l in strings}) == 1
    assert strings[0].startswith("e |-12") and strings[5].startswith("E |-0-")


@pytest.mark.parametrize("beats_per_bar,steps", [(4, 4), (3, 4), (4, 2), (7, 4), (4, 3), (3, 3), (5, 3)])
def test_guitar_pro_round_trip(tmp_path, beats_per_bar, steps):
    size = beats_per_bar * steps
    tab = [TabSlot(1, ((0, 3), (5, 0))), TabSlot(size - 1, ((2, 2),)), TabSlot(2 * size + 2, ((1, 5),))]
    path = tmp_path / "x.gp5"
    render.to_guitar_pro(path, tab, STANDARD, 2, 96, beats_per_bar, steps)
    song = gp.parse(str(path))
    track = song.tracks[0]
    assert (song.tempo, track.offset, len(track.measures)) == (96, 2, 3)
    assert [s.value for s in track.strings] == list(reversed(STANDARD))
    found = []
    for number, measure in enumerate(track.measures):
        time = 0
        for beat in measure.voices[0].beats:
            fresh = tuple(sorted((6 - n.string, n.value) for n in beat.notes if n.type == gp.models.NoteType.normal))
            if fresh:
                found.append(TabSlot(number * size + time * steps // 960, fresh))
            time += beat.duration.time
        assert time == beats_per_bar * 960  # every bar is exactly full
    assert found == tab


@pytest.mark.parametrize("text,value", [("12.5", 12.5), ("1:05", 65.0)])
def test_time_argument(text, value):
    assert cli.seconds(text) == value


@pytest.mark.parametrize("extra", [["--end", "1", "--start", "2"], ["--bpm", "0"], ["--sensitivity", "2"], ["--downbeat", "1", "--start", "2"],
    ["--downbeat", "1", "--mark-every", "4"], ["--tap", "--downbeat", "1"]])
def test_bad_arguments_are_rejected(tmp_path, extra):
    source = tmp_path / "a.wav"
    source.touch()
    with pytest.raises(SystemExit):
        cli.main([str(source), *extra])


def test_undecodable_file_reports_an_error(tmp_path, capsys):
    source = tmp_path / "a.wav"
    source.write_text("not audio")
    assert cli.main([str(source)]) == 1
    assert "cannot decode" in capsys.readouterr().err


@pytest.mark.parametrize("position,frets", [(1, [1, 3, 0, 1]), (5, [5, 7, 5, 6]), (7, [10, 7, 9, 10])])
def test_position_hint_moves_the_hand(position, frets):
    line = [slot(i, p) for i, p in enumerate([60, 62, 64, 65])]
    tab, _ = fingering.assign(line, position=position)
    assert sounding(tab) == [[60], [62], [64], [65]]
    assert [t.frets[0][1] for t in tab] == frets


def test_position_hint_keeps_open_chords_at_the_nut():
    tab, _ = fingering.assign([slot(0, 48, 52, 55, 60, 64)], position=1)
    assert tab[0].frets == ((1, 3), (2, 2), (3, 0), (4, 1), (5, 0))


def test_quantize_triplets():
    beats = np.arange(0, 4) * 0.6
    slots = rhythm.quantize([note(60, t) for t in (0.0, 0.21, 0.39, 0.6)], beats, steps=3)
    assert [s.position for s in slots] == [0, 1, 2, 3]


@pytest.mark.parametrize("downbeat,first", [(1.0, 8), (2.5, 8), (0.5, 0), (0.0, 4)])
def test_downbeat_sets_the_bar_lines(downbeat, first):
    beats = np.arange(0, 9) * 0.5  # in 3/4, bar lines fall every 1.5 s
    slots = rhythm.quantize([note(60, 0.5), note(62, 1.0)], beats, 4, 3, downbeat)
    assert [s.position for s in slots] == [first, first + 4]


def test_fixed_beats_line_up_with_the_downbeat():
    beats = rhythm.fixed_beats(120, 0.9, 3.0, downbeat=2.1)
    assert beats[0] == pytest.approx(0.6) and beats[-1] >= 3.0
    assert np.isclose(beats, 2.1).any()


def test_triplets_fill_each_beat_completely():
    for start in range(12):
        for length in range(1, 13 - start):
            time = start * 320
            for d in render._durations(start, length, 3):
                if d.tuplet.enters == 3:
                    assert time // 960 == (time + d.time - 1) // 960  # stays inside one beat
                else:
                    assert time % 960 == 0
                time += d.time
            assert time == (start + length) * 320


def test_downbeats_repair_a_missed_beat():
    true = np.arange(0, 17) * 0.5
    tracked = np.delete(true, 6)  # the tracker skipped one beat
    beats, bars = rhythm.follow_downbeats(tracked, [0.0, 4.0, 8.0], 4)
    assert bars == [2, 2]
    slots = rhythm.quantize([note(60, t) for t in true], beats, 4, 4, 0.0)
    assert [s.position for s in slots if s.position % 32 == 0] == [0, 32, 64]
    assert slots[8].position == 32 and slots[16].position == 64


def test_downbeats_leave_correct_beats_alone():
    tracked = np.array([0, 0.5, 1.1, 1.6, 2.0, 2.6, 3.1, 3.5, 4.0])
    beats, _ = rhythm.follow_downbeats(tracked, [0.0, 2.0, 4.0], 4)
    assert beats[:9] == pytest.approx(tracked)


def test_rough_bpm_with_downbeats_follows_the_real_tempo():
    beats = rhythm.fixed_beats(100, 1.0, 9.0, 1.0)  # really 120
    beats, bars = rhythm.follow_downbeats(beats, [1.0, 5.0, 9.0], 4)
    assert bars == [2, 2]
    assert beats[:17] == pytest.approx(1.0 + np.arange(17) * 0.5)


def test_snap_only_reaches_nearby_notes():
    assert rhythm.snap([1.05, 2.5], [1.0, 2.0]) == [1.0, 2.5]


@pytest.mark.parametrize("text", ["5,3", "1,,2", "1,1"])
def test_bad_time_lists_are_rejected(text):
    import argparse

    with pytest.raises(argparse.ArgumentTypeError):
        cli.time_list(text)


def test_known_bar_count_corrects_double_speed_tracking():
    tracked = np.arange(0, 33) * 0.25  # really 0.5 s per beat
    beats, bars = rhythm.follow_downbeats(tracked, [0.0, 4.0, 8.0], 4, bars_between=2)
    assert bars == [2, 2]
    assert beats[:17] == pytest.approx(np.arange(17) * 0.5)


def test_a_missed_mark_counts_as_two_bars():
    beats = np.arange(0, 21) * 0.5
    _, bars = rhythm.follow_downbeats(beats, [0.0, 2.0, 4.1, 8.0, 10.0], 4, bars_between=1)
    assert bars == [1, 1, 2, 1]
    _, bars = rhythm.follow_downbeats(beats, [0.0, 2.0, 6.0], 4, bars_between=1)
    assert bars == [1, 2]


def test_a_slow_bar_is_not_a_missed_mark():
    _, bars = rhythm.follow_downbeats(np.arange(0, 21) * 0.5, [0.0, 2.0, 4.0, 7.2, 9.2], 4, bars_between=1)
    assert bars == [1, 1, 1, 1]


def run_taps(script, length=10.0):
    """script: {time: key}; the clock advances 0.01 s per read."""
    clock = [-0.05]
    pending = sorted(script.items())

    def read():
        clock[0] += 0.01
        return pending.pop(0)[1] if pending and pending[0][0] <= clock[0] else ""

    return tap.collect(read, lambda: clock[0], length)


def test_taps_undo_bounce_and_quit():
    taps = run_taps({1.0: " ", 1.1: " ", 2.0: " ", 3.0: " ", 3.5: "\x7f", 4.0: "x", 5.0: " ", 6.0: "q", 7.0: " "})
    assert taps == pytest.approx([1.0, 2.0, 5.0], abs=0.02)


def test_tapping_stops_at_the_end():
    assert run_taps({1.0: " ", 3.0: " "}, length=2.0) == pytest.approx([1.0], abs=0.02)


def test_tap_needs_a_terminal(tmp_path, monkeypatch):
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO())
    with pytest.raises(ValueError, match="terminal"):
        tap.record(tmp_path / "a.wav")


def test_a_slightly_early_first_tap_counts_as_the_start():
    assert run_taps({-0.04: " ", 2.0: " "}, length=3.0) == pytest.approx([0.0, 2.0], abs=0.02)


def clicks_in(path):
    """(time, is high) for each click in an otherwise silent file."""
    import soundfile

    samples, rate = soundfile.read(str(path))
    loud = np.flatnonzero(np.abs(samples) > 0.01)
    found = []
    for start in loud[np.diff(loud, prepend=-rate) > 0.1 * rate]:
        spectrum = np.abs(np.fft.rfft(samples[start : start + 1000], 22050))
        found.append((round(start / rate, 2), bool(np.argmax(spectrum) * rate / 22050 > 1300)))
    return found


def test_check_clicks_mark_bars_and_beats(tmp_path):
    beats = np.array([-0.5, 0.0, 0.5, 1.0, 1.6, 2.2, 2.7, 9.0])  # first and last lie outside the audio
    click.write(tmp_path / "c.wav", np.zeros(22050 * 3), 22050, beats, 2, 3)
    assert clicks_in(tmp_path / "c.wav") == [(0.0, False), (0.5, True), (1.0, False), (1.6, False), (2.2, True), (2.7, False)]


@pytest.mark.parametrize("downbeat", [None, 0.5, 2.0])
def test_first_bar_agrees_with_the_tab(downbeat):
    beats = np.arange(0, 12) * 0.5
    notes = [note(60, t) for t in (1.0, 1.5, 2.0, 3.5)]
    opening = rhythm.first_bar(notes, beats, 4, 3, downbeat)
    for s, n in zip(rhythm.quantize(notes, beats, 4, 3, downbeat), notes):
        assert s.position == round((n.start / 0.5 - opening) * 4)


@pytest.mark.parametrize("onsets,steps,values", [
    ([0], 4, [(0, 0, False)]),
    ([0, 2], 4, [(0, 1, False), (2, 1, False)]),
    ([0, 1, 2, 3], 4, [(0, 2, False), (1, 2, False), (2, 2, False), (3, 2, False)]),
    ([0, 3], 4, [(0, 1, True), (3, 2, False)]),
    ([0, 1, 2], 3, [(0, 1, False), (1, 1, False), (2, 1, False)]),
    ([0, 2], 3, [(0, 0, False), (2, 1, False)]),
    ([0, 1], 2, [(0, 1, False), (1, 1, False)]),
    ([], 4, []),
])
def test_pdf_rhythm_values(onsets, steps, values):
    assert pdf.beat_values(onsets, steps) == values


@pytest.mark.parametrize("title,bars,beats,steps", [("Etude", 1, 4, 4), ("練習曲", 90, 3, 3), ("x" * 200, 40, 7, 4), ("", 5, 2, 2)])
def test_pdf_has_enough_pages(tmp_path, title, bars, beats, steps):
    tab = [TabSlot(i * beats * steps, ((0, 0), (5, 12))) for i in range(bars)]
    path = tmp_path / "x.pdf"
    pdf.write(path, tab, STANDARD, 0, 100, beats, steps, title)
    data = path.read_bytes()
    lines = -(-bars // pdf.bars_per_line(beats * steps, 499))
    assert data.startswith(b"%PDF")
    assert data.count(b"/Type /Page\n") == (1 if lines <= 7 else 2 + (lines - 8) // 8)


def test_pdf_embeds_the_font_of_a_chinese_title(tmp_path):
    if pdf._title_font("練習曲") is None:
        pytest.skip("no Chinese font on this computer")
    pdf.write(tmp_path / "x.pdf", [], STANDARD, 0, 100, title="練習曲")
    assert b"/FontFile2" in (tmp_path / "x.pdf").read_bytes()


def test_pdf_title_falls_back_when_no_font_has_it(tmp_path, monkeypatch):
    monkeypatch.setattr(pdf, "WIDE_FONTS", ())
    pdf.write(tmp_path / "x.pdf", [], STANDARD, 0, 100, title="練習曲")
    assert pdf._title_font("Étude") == "Helvetica-Bold"
