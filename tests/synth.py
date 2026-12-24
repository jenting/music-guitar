"""Plucked-string audio with known notes, so accuracy can be measured."""
import numpy as np
import soundfile as sf

RATE = 22050


def pluck(midi: int, seconds: float, seed: int) -> np.ndarray:
    """Karplus-Strong string."""
    period = RATE / (440 * 2 ** ((midi - 69) / 12))
    delay = int(period - 0.5)
    frac = period - 0.5 - delay
    noise = np.random.default_rng(seed).uniform(-1, 1, delay + 1)
    out = np.zeros(int(seconds * RATE))
    out[: delay + 1] = noise[: len(out)]
    for i in range(delay + 2, len(out)):
        now = (1 - frac) * out[i - delay] + frac * out[i - delay - 1]
        before = (1 - frac) * out[i - delay - 1] + frac * out[i - delay - 2]
        out[i] = 0.998 * 0.5 * (now + before)
    return out * np.minimum(1, np.arange(len(out))[::-1] / (0.02 * RATE))


def render(path, notes, tail=1.0):
    """notes: (start seconds, length seconds, midi)"""
    total = max(s + d for s, d, _ in notes) + tail
    mix = np.zeros(int(total * RATE) + 1)
    for i, (start, length, midi) in enumerate(notes):
        tone = pluck(midi, length, i)
        at = int(start * RATE)
        mix[at : at + len(tone)] += tone
    sf.write(path, 0.7 * mix / np.abs(mix).max(), RATE)
