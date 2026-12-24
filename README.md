<p align="center">
  <img src="docs/hero.svg" alt="A guitar waveform above the tablature guitartab wrote from it" width="100%">
</p>

<p align="center">
  <b>English</b> · <a href="README.zh-TW.md">繁體中文</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%20%7C%203.11-ff9a4d" alt="Python 3.10 or 3.11">
  <img src="https://img.shields.io/badge/output-PDF%20%2B%20Guitar%20Pro-ff9a4d" alt="Writes PDF and Guitar Pro tab">
  <img src="https://img.shields.io/badge/runs-100%25%20locally-ff9a4d" alt="Runs locally">
  <img src="https://img.shields.io/badge/guitar-only-ff9a4d" alt="Guitar only">
</p>

**Turn a solo guitar recording into a tab you can print as PDF, or open, hear and fix in Guitar Pro.**
Give it an audio or video file. It finds the notes, picks a string and fret for each one, and writes the bars.

```sh
guitartab my-recording.mp4 --capo 2 --tap
```

## Why guitartab

- 🎸 **Built for guitar, not adapted to it.** It searches for hand shapes a player can actually reach, with capo and five tunings.
- 🥁 **Tap the bars yourself.** Hit SPACE on each downbeat while the recording plays, and bar lines follow a performance that speeds up and slows down.
- 👂 **Check it by ear.** `--check` mixes clicks into the recording, so you can hear whether the bars are right without reading a note.
- 🎼 **Print it or edit it.** You get a clean PDF, a `.gp5` file with tuplets and ties, and plain-text tab.
- 🔒 **Your recordings stay with you.** Everything runs on your computer. No account, no upload.
- 📏 **Measured on real guitars.** The results below include the bad ones.

## Quick start

You need Python 3.10 or 3.11. ffmpeg is included.

```sh
python3 -m venv guitartab-env
guitartab-env/bin/pip install git+https://github.com/jenting/music-guitar
guitartab-env/bin/guitartab my-recording.mp4
```

This writes `my-recording.pdf`, `.gp5` and `.tab.txt` next to your file, replacing any earlier versions.

## See it work

*Spanish Romance*, from a [public-domain video](https://commons.wikimedia.org/wiki/File:Alisa_Gladyseva-Romanza_Espa%C3%B1ola.ogv) performed by Alisa Gladyseva. The bar times were supplied with `--downbeat`; the notes and fingering are unedited:

```
   [2]                 [3]
    1     2     3       1     2     3
e |-7-----5-----3-----|-3-----2-----0-----|
B |---0-----0-----0---|---0-----0-----0---|
G |-----0-----0-------|-----0-----0-----0-|
D |-------------------|-2-----------------|
A |-7-----------------|-------------------|
E |-0-----------------|-0-----------------|
```

The melody and bar lines match the published score. It isn't perfect: the 7 on the A string is an overtone, and one open G is missing. That is what a good draft looks like.

## Get a better tab in three steps

1. **Tell it what you know.** `--capo`, `--tuning`, and `--position` (the fret where your index finger mostly sits).
2. **Tap the bars and listen back.**
   ```sh
   guitartab my-recording.mp4 --tap --check
   ```
   The high click should land on beat 1 of every bar.
3. **Fix the rest by ear** in Guitar Pro, MuseScore or any editor that opens `.gp5`.

## How good is it?

**Notes and strings**, on 12 [GuitarSet](https://zenodo.org/records/3371780) recordings that were not used for tuning:

| | Accompaniment | Solo |
|---|---|---|
| Written notes that are correct | 82% | **86%** |
| Played notes that are found | 70% | **92%** |
| Right string, without `--position` | 68% | 33% |
| Right string, with the right `--position` | 79% | **83%** |

**Bar lines**, on four complete classical recordings compared with published scores. This is the share of correctly found notes that also land in the right place in the bar:

| | Automatic | One mark per bar |
|---|---|---|
| Carcassi, Op. 26 No. 3 | 8% | **90%** |
| Carcassi, Op. 60 No. 1 | 89% | **93%** |
| Carcassi, Op. 60 No. 6 | 11% | **89%** |
| Spanish Romance | 29% | **78%** |

<details>
<summary>How these were measured</summary>

- String choice was tested with the correct notes and timing given, to isolate the fingering step. If `--position` is 2 frets too low, solos drop to 72%; 2 frets too high, 45%. When unsure, guess low.
- The note detector, basic-pitch, may have been trained on GuitarSet, so the note scores may be optimistic.
- Marks for the bar-line test came from aligning each score to its recording, plus about 60 ms of random error to imitate tapping. They were not tapped by a person.
- The scores come from the [Mutopia Project](https://www.mutopiaproject.org) and the recordings from Wikimedia Commons.

</details>

## Options

| Option | What it does |
|---|---|
| `--start`, `--end` | Transcribe only part of the file, e.g. `--start 0:10 --end 0:30` |
| `--capo` | Capo fret; tab numbers count from the capo |
| `--tuning` | `standard`, `drop-d`, `dadgad`, `open-g`, `half-down` |
| `--position` | Where the index finger mostly sits, 1 to 15. The biggest help for string choice |
| `--tap` | Play the recording and tap SPACE on each bar's first beat |
| `--check` | Also write `.check.wav`, the recording with clicks on the beats |
| `--downbeat` | Bar start times, if you already know them, e.g. `0:06,0:14.5,0:23` |
| `--mark-every` | Bars between one mark and the next |
| `--bpm` | Fixed tempo, for recordings made to a metronome |
| `--beats-per-bar` | Quarter-note beats in each bar, 2 to 7 |
| `--grid` | Shortest note: `8`, `12` (eighth-note triplets) or `16` |
| `--sensitivity` | Lower it for fewer extra notes, raise it for fewer missed ones (default 0.35) |
| `-o` | Output path without the extension |

While tapping: Backspace undoes, `q` finishes early, Ctrl-C cancels. One missed tap is filled in for you. Use speakers or wired headphones, because Bluetooth delay shifts the taps.

## How it works

```mermaid
flowchart LR
    A[Audio or video] --> B[Find notes<br/>basic-pitch]
    B --> C[Place on beats<br/>librosa + your taps]
    C --> D[Choose strings and frets<br/>shortest-path search]
    D --> E[PDF, Guitar Pro, text tab]
```

The fingering step lists the playable shapes for every chord, then finds the path through them with the least stretching and hand movement.

## Limits

- **Solo six-string guitar only.** No bands, vocals or other instruments. It won't stop you, but the tab will be nonsense.
- It writes a **draft**. Expect some overtones written as notes, and ringing strings written twice.
- Slides, bends, hammer-ons, harmonics and percussive hits are not marked.
- One run uses one `--grid`, so triplets and sixteenths can't be mixed.
- The PDF shows when notes start, not how long they ring. Edits made in Guitar Pro do not change it; export a new PDF from there.
- Video files are used for their sound only.
- Tested on macOS. `--tap` needs a macOS or Linux terminal; Windows is not supported yet.

Please use it on your own playing or on recordings you have the right to use. It reads local files and does not download videos.

## Development

```sh
git clone https://github.com/jenting/music-guitar && cd music-guitar
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```

Found a recording it gets badly wrong? [Open an issue](https://github.com/jenting/music-guitar/issues) with the command you ran and what you expected.

## Thanks

[basic-pitch](https://github.com/spotify/basic-pitch) by Spotify, [librosa](https://librosa.org), [PyGuitarPro](https://github.com/Perlence/PyGuitarPro), [GuitarSet](https://zenodo.org/records/3371780) (CC BY 4.0), the Mutopia Project, and the performers who shared their recordings on Wikimedia Commons.

## License

[MIT](LICENSE)
