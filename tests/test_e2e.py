"""Original test phrases through the whole pipeline, scored against the known notes."""
import subprocess

import guitarpro as gp
import imageio_ffmpeg
import pytest

import synth
from guitartab import cli

pytestmark = pytest.mark.e2e
BEAT = 0.6  # 100 BPM

MELODY = [(i * BEAT, BEAT, p) for i, p in enumerate([60, 62, 64, 67, 69, 67, 64, 62])]
PICKING = [
    (bar * 4 * BEAT + i * BEAT / 2, BEAT, p)
    for bar, chord in enumerate([(45, 57, 60, 64), (43, 55, 59, 62), (48, 55, 60, 64), (40, 56, 59, 64)])
    for i, p in enumerate([chord[0], chord[2], chord[1], chord[3]] * 2)
]
CHORDS = [
    (i * 2 * BEAT, 2 * BEAT, p)
    for i, chord in enumerate([(45, 52, 57, 60, 64), (43, 50, 55, 59), (48, 55, 60, 64), (40, 47, 52, 56)])
    for p in chord
]


def read_tab(path, steps=4):
    """(grid position, pitch) for every struck note in a Guitar Pro file."""
    song = gp.parse(str(path))
    track = song.tracks[0]
    found, time = set(), 0
    for measure in track.measures:
        for beat in measure.voices[0].beats:
            found |= {(time * steps // 960, n.realValue + track.offset) for n in beat.notes if n.type == gp.models.NoteType.normal}
            time += beat.duration.time
    return found


def score(found, notes):
    truth = {(round(s / BEAT * 4), p) for s, _, p in notes}
    hits = len(found & truth)
    precision, recall = hits / max(1, len(found)), hits / len(truth)
    return precision, recall, 2 * precision * recall / max(1e-9, precision + recall)


@pytest.mark.parametrize("name,notes,floor", [("melody", MELODY, 0.85), ("picking", PICKING, 0.7), ("chords", CHORDS, 0.6)])
def test_accuracy_at_known_tempo(tmp_path, name, notes, floor):
    synth.render(tmp_path / "in.wav", notes)
    assert cli.main([str(tmp_path / "in.wav"), "--bpm", "100"]) == 0
    precision, recall, f1 = score(read_tab(tmp_path / "in.gp5"), notes)
    print(f"SCORE {name}: precision {precision:.2f} recall {recall:.2f} F1 {f1:.2f}")
    assert f1 >= floor


def test_accuracy_on_random_picking(tmp_path):
    """Phrases not used to tune anything: random chords and patterns at another tempo."""
    import numpy as np

    rng, step, scores = np.random.default_rng(7), 60 / 84 / 2, []
    for phrase in range(4):
        notes = []
        for bar in range(4):
            root = int(rng.integers(40, 50))
            chord = [root, root + 7, root + 12, root + int(rng.choice([15, 16])), root + 19]
            for i, voice in enumerate([0, *rng.integers(1, 5, 7)]):
                notes.append(((bar * 8 + i) * step, 2 * step, chord[voice]))
        synth.render(tmp_path / "in.wav", notes)
        assert cli.main([str(tmp_path / "in.wav"), "--bpm", "84"]) == 0
        scaled = [(s / (60 / 84) * BEAT, d, p) for s, d, p in notes]
        scores.append(score(read_tab(tmp_path / "in.gp5"), scaled))
    precision, recall, f1 = np.mean(scores, axis=0)
    print(f"SCORE random: precision {precision:.2f} recall {recall:.2f} F1 {f1:.2f}")
    assert f1 >= 0.7


def test_beat_detection_and_video_input(tmp_path, capsys):
    synth.render(tmp_path / "in.wav", PICKING)
    video = tmp_path / "clip.mp4"
    subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "color=black:s=64x64:r=5",
         "-i", str(tmp_path / "in.wav"), "-shortest", str(video)], check=True)
    assert cli.main([str(video), "-o", str(tmp_path / "out"), "--capo", "0"]) == 0
    tempo = gp.parse(str(tmp_path / "out.gp5")).tempo
    print("SCORE detected tempo", tempo)
    assert any(abs(tempo - t) <= 4 for t in (50, 100, 200))  # octave errors are normal


def test_silence_is_reported(tmp_path, capsys):
    import numpy as np
    import soundfile as sf

    sf.write(tmp_path / "s.wav", np.zeros(44100), 22050)
    assert cli.main([str(tmp_path / "s.wav")]) == 1
    assert "No notes" in capsys.readouterr().err
