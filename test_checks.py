"""Tests that need no AI. Run:  uv run --with pytest pytest"""
from datetime import date

from boxes import next_box, next_day
from read_pdf import read_pdf


def test_right_answers_climb_but_stop_at_4():
    assert next_box(1, True) == 2
    assert next_box(4, True) == 4


def test_wrong_answers_go_back_to_box_1():
    assert next_box(4, False) == 1


def test_box_2_waits_3_days():
    assert next_day(2, date(2026, 12, 30)) == date(2027, 1, 2)


def test_every_page_keeps_its_number():
    assert [p["page"] for p in read_pdf("practice_course.pdf")] == [1, 2, 3, 4, 5, 6, 7, 8]
