"""Print-ready tab on A4 pages."""
import unicodedata
from pathlib import Path

from .fingering import TabSlot
from .render import NAMES

MARGIN = 40  # points
LINE_GAP = 9  # between strings
MIN_STEP = 10.5  # narrowest grid step that keeps two-digit frets apart
SYSTEM_GAP = 50  # from the lowest string to the next system's top string
FRET_SIZE = 9
# TrueType fonts with Chinese, Japanese or Korean, for titles Helvetica cannot show.
WIDE_FONTS = (
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
)


def bars_per_line(size: int, width: float) -> int:
    """How many bars of size grid steps fit in width points."""
    return max(1, min(6, int(width // (size * MIN_STEP + 14))))


def beat_values(onsets: list[int], steps: int) -> list[tuple[int, int, bool]]:
    """(onset, beams, dotted) for the notes starting inside one beat.

    Each note lasts until the next one or the end of the beat.
    """
    out = []
    for onset, until in zip(onsets, onsets[1:] + [steps]):
        length = until - onset
        if length == steps or (steps == 3 and length == 2):
            out.append((onset, 0, False))
        elif steps == 4:
            out.append((onset, 2 if length == 1 else 1, length == 3))
        else:
            out.append((onset, 1, False))
    return out


def write(path: Path, tab: list[TabSlot], tuning, capo, bpm, beats_per_bar=4, steps=4, title="") -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfgen.canvas import Canvas

    width, height = A4
    usable = width - 2 * MARGIN
    size = beats_per_bar * steps
    bars = tab[-1].position // size + 1 if tab else 1
    per_line = bars_per_line(size, usable - 16)
    bar_width = (usable - 16) / per_line
    staff = LINE_GAP * (len(tuning) - 1)
    by_bar: dict[int, dict[int, TabSlot]] = {}
    for slot in tab:
        by_bar.setdefault(slot.position // size, {})[slot.position % size] = slot

    canvas = Canvas(str(path), pagesize=A4)
    canvas.setTitle(title or "Guitar tab")
    title = unicodedata.normalize("NFC", title)  # macOS file names may split accents off
    title_font = _title_font(title)
    if title_font is None:
        title, title_font = "Guitar tab", "Helvetica-Bold"
    title_size = 20
    while title_size > 9 and pdfmetrics.stringWidth(title, title_font, title_size) > usable:
        title_size -= 1

    canvas.setFont(title_font, title_size)
    canvas.drawCentredString(width / 2, height - MARGIN - 16, title)
    canvas.setFont("Helvetica", 9.5)
    names = " ".join(NAMES[p % 12] for p in tuning)
    canvas.drawString(MARGIN, height - MARGIN - 38, f"Tuning: {names}      " + (f"Capo {capo}" if capo else "No capo"))
    canvas.drawRightString(width - MARGIN, height - MARGIN - 38, f"Tempo: about {bpm:.0f} beats per minute")

    page = 1

    def footer() -> None:
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillGray(0.45)
        canvas.drawString(MARGIN, 24, "Draft made by guitartab. Check it by ear.")
        canvas.drawRightString(width - MARGIN, 24, str(page))
        canvas.setFillGray(0)

    top = height - MARGIN - 72
    for first in range(0, bars, per_line):
        if top - staff - 30 < 40:
            footer()
            canvas.showPage()
            page += 1
            top = height - MARGIN - 20
        count = min(per_line, bars - first)
        right = MARGIN + 16 + count * bar_width
        canvas.setLineWidth(0.5)
        canvas.setStrokeGray(0.45)
        for string in range(len(tuning)):
            canvas.line(MARGIN, top - string * LINE_GAP, right, top - string * LINE_GAP)
        canvas.setStrokeGray(0)
        canvas.setLineWidth(0.9)
        canvas.line(MARGIN, top, MARGIN, top - staff)
        canvas.setFont("Helvetica-Bold", 10)
        for i, letter in enumerate("TAB"):
            canvas.drawCentredString(MARGIN + 8, top - staff / 2 + 8.5 - i * 12, letter)
        for i in range(count):
            left = MARGIN + 16 + i * bar_width
            _bar(canvas, left, bar_width, top, staff, by_bar.get(first + i, {}), len(tuning), beats_per_bar, steps)
            canvas.setFont("Helvetica", 7)
            canvas.drawString(left + 1, top + 7, str(first + i + 1))
            end = left + bar_width
            canvas.setLineWidth(0.9)
            canvas.line(end, top, end, top - staff)
            if first + i == bars - 1:
                canvas.line(end - 4, top, end - 4, top - staff)
                canvas.setLineWidth(2.5)
                canvas.line(end - 0.8, top, end - 0.8, top - staff)
        if first == 0:
            canvas.setFont("Helvetica-Bold", 9)
            canvas.drawString(MARGIN, top + 7, f"{beats_per_bar}/4")
        top -= staff + SYSTEM_GAP
    footer()
    canvas.save()


def _title_font(title: str) -> str | None:
    """A font that has every character of title, embedded in the PDF; None if there is none."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFError, TTFont

    try:
        title.encode("latin-1")
        return "Helvetica-Bold"
    except UnicodeEncodeError:
        pass
    for number, path in enumerate(WIDE_FONTS):
        if not Path(path).is_file():
            continue
        try:
            font = TTFont(f"Title{number}", path)
        except TTFError:
            continue
        if all(ord(c) in font.face.charToGlyph for c in title):
            pdfmetrics.registerFont(font)
            return font.fontName
    return None


def _bar(canvas, left, width, top, staff, slots, strings, beats, steps) -> None:
    from reportlab.pdfbase.pdfmetrics import stringWidth

    step = (width - 12) / (beats * steps)

    def x_of(place: int) -> float:
        return left + 11 + place * step

    canvas.setFont("Helvetica-Bold", FRET_SIZE)
    for place, slot in slots.items():
        for string, fret in slot.frets:
            text, y = str(fret), top - (strings - 1 - string) * LINE_GAP
            half = stringWidth(text, "Helvetica-Bold", FRET_SIZE) / 2
            canvas.setFillGray(1)
            canvas.rect(x_of(place) - half - 0.8, y - 4, 2 * half + 1.6, 8, stroke=0, fill=1)
            canvas.setFillGray(0)
            canvas.drawCentredString(x_of(place), y - 3.2, text)

    high, low = top - staff - 8, top - staff - 22
    for beat in range(beats):
        values = beat_values([p - beat * steps for p in sorted(slots) if p // steps == beat], steps)
        xs = [x_of(beat * steps + onset) for onset, _, _ in values]
        canvas.setLineWidth(0.8)
        for x, (_, _, dotted) in zip(xs, values):
            canvas.line(x, high, x, low)
            if dotted:
                canvas.circle(x + 3, high - 3, 0.8, stroke=0, fill=1)
        canvas.setLineWidth(2)
        for level in (1, 2):
            y = low + 1 + (level - 1) * 3.4
            for i, (_, beams, _) in enumerate(values):
                if beams < level:
                    continue
                if i + 1 < len(values) and values[i + 1][1] >= level:
                    canvas.line(xs[i], y, xs[i + 1], y)
                elif i == 0 or values[i - 1][1] < level:
                    # A lone value: a stub toward its neighbour in the beat.
                    side = -1 if i else 1
                    canvas.line(xs[i], y, xs[i] + side * 5, y)
        if steps == 3 and values and [v[0] for v in values] != [0]:
            canvas.setFont("Helvetica-Oblique", 7)
            canvas.drawCentredString(x_of(beat * steps + 1), low - 8, "3")
