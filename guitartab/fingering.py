"""Choose a string and fret for every note.

Each slot gets a list of playable shapes; a shortest-path search then picks the
sequence of shapes with the least stretching and hand movement.
"""
from dataclasses import dataclass
from itertools import product

from .rhythm import Slot

STANDARD = (40, 45, 50, 55, 59, 64)  # open strings, low E to high e
MAX_SPAN = 4  # frets between lowest and highest fretted note
MAX_SHAPES = 60  # shapes kept per slot
HEIGHT_COST = 0.03  # per fret up the neck, when no position is given
POSITION_COST = 0.4  # per fret away from the requested position


@dataclass(frozen=True)
class Shape:
    frets: tuple[tuple[int, int], ...]  # (string index from low E, fret above capo)
    hand: float | None  # index-finger fret; None if every string is open
    cost: float


@dataclass(frozen=True)
class TabSlot:
    position: int
    frets: tuple[tuple[int, int], ...]


def shapes_for(pitches: list[int], tuning: tuple[int, ...], capo: int, max_fret: int, position: int | None = None) -> list[Shape]:
    options = []
    for pitch in pitches:
        places = [(s, pitch - open_ - capo) for s, open_ in enumerate(tuning)]
        options.append([(s, f) for s, f in places if 0 <= f <= max_fret - capo])
    shapes = []
    for combo in product(*options):
        if len({s for s, _ in combo}) < len(combo):
            continue
        fretted = [f for _, f in combo if f]
        if fretted and max(fretted) - min(fretted) > MAX_SPAN:
            continue
        # More than four fretted notes needs a barre at the lowest fret.
        if len(fretted) > 4 and len(fretted) - fretted.count(min(fretted)) > 3:
            continue
        span = max(fretted) - min(fretted) if fretted else 0
        hand = float(min(fretted)) if fretted else None
        cost = 0.5 * span + 0.15 * len(fretted)
        if position is None:
            cost += HEIGHT_COST * sum(fretted) / len(fretted) if fretted else 0
        else:
            # A hand at position p covers p to p + 3; score each fret by how far outside it lies.
            # Open strings count as fret 0, so high positions avoid them.
            cost += POSITION_COST * sum(max(position - f, f - position - 3, 0) for _, f in combo) / len(combo)
        shapes.append(Shape(tuple(combo), hand, cost))
    return sorted(shapes, key=lambda s: s.cost)[:MAX_SHAPES]


def assign(
    slots: list[Slot], tuning: tuple[int, ...] = STANDARD, capo: int = 0, max_fret: int = 20,
    position: int | None = None,
) -> tuple[list[TabSlot], int]:
    """Returns the tab and how many notes were dropped because no hand could reach them.

    position is the fret, counted from the capo, where the index finger mostly sits.
    """
    dropped = 0
    layers = []
    for slot in slots:
        notes = list(slot.notes)
        shapes: list[Shape] = []
        while notes:
            if len(notes) <= len(tuning):
                shapes = shapes_for([n.pitch for n in notes], tuning, capo, max_fret, position)
                if shapes:
                    break
            notes.remove(min(notes, key=lambda n: n.strength))
            dropped += 1
        if shapes:
            layers.append((slot.position, shapes))
    if not layers:
        return [], dropped

    # State: (total cost, hand position, chosen shape, index of previous state)
    trail = [[(s.cost, s.hand, s, -1) for s in layers[0][1]]]
    for _, shapes in layers[1:]:
        states = []
        for shape in shapes:
            best = min(
                (cost + _move(hand, shape.hand), i) for i, (cost, hand, _, _) in enumerate(trail[-1])
            )
            hand = shape.hand if shape.hand is not None else trail[-1][best[1]][1]
            states.append((best[0] + shape.cost, hand, shape, best[1]))
        trail.append(states)

    index = min(range(len(trail[-1])), key=lambda i: trail[-1][i][0])
    chosen = []
    for states in reversed(trail):
        chosen.append(states[index][2])
        index = states[index][3]
    chosen.reverse()
    tab = [
        TabSlot(position, shape.frets)
        for (position, _), shape in zip(layers, chosen)
    ]
    return tab, dropped


def _move(before: float | None, after: float | None) -> float:
    if before is None or after is None:
        return 0.0
    distance = abs(after - before)
    # Reaching a fret or two away needs no real shift.
    return 0.15 * distance if distance <= 2 else 0.3 + 0.5 * (distance - 2)
