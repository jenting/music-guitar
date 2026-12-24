"""Mix clicks into a recording so bar lines can be checked by ear."""
from pathlib import Path

import numpy as np

BAR_HZ, BEAT_HZ = 1760, 880
CLICK_SECONDS = 0.06


def write(path: Path, samples: np.ndarray, rate: int, beats: np.ndarray, first_bar: int, beats_per_bar: int) -> None:
    """High click on each bar's first beat, low click on the others. beats[first_bar] opens a bar."""
    import soundfile

    peak = float(np.abs(samples).max()) or 1.0
    mix = 0.6 * samples / peak
    t = np.arange(int(CLICK_SECONDS * rate)) / rate
    fade = np.exp(-t * 60)
    for i, time in enumerate(beats):
        at = round(time * rate)
        if not 0 <= at < len(mix):
            continue
        opens_bar = (i - first_bar) % beats_per_bar == 0
        tone = np.sin(2 * np.pi * (BAR_HZ if opens_bar else BEAT_HZ) * t) * fade * (0.4 if opens_bar else 0.2)
        part = mix[at : at + len(tone)]
        part += tone[: len(part)]
    soundfile.write(str(path), mix, rate)
