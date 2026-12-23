"""boxes.py - the memory trick. Hard questions come back tomorrow, easy ones later."""
from datetime import timedelta

WAIT = {1: 1, 2: 3, 3: 7, 4: 14}       # box number -> days until we ask again


def next_box(box, was_right):
    """Right: one box up. Wrong: back to box 1."""
    return min(box + 1, 4) if was_right else 1


def next_day(box, today):
    return today + timedelta(days=WAIT[box])
