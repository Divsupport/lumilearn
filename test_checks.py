"""Tests that need no AI. Run:  uv run --with pytest pytest"""
from datetime import date

from boxes import next_box, next_day
from costs import estimate, usage_numbers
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


def test_cost_estimate_uses_price_per_million_tokens():
    # 1,000 tokens in at $0.10 / 1M and 500 out at $0.40 / 1M = $0.0001 + $0.0002
    assert estimate(1000, 500, (0.10, 0.40)) == 0.0003


def test_no_price_means_unknown_not_free():
    assert estimate(1000, 500, None) is None


def test_openrouter_reports_the_real_cost():
    assert usage_numbers({"prompt_tokens": 12, "completion_tokens": 3, "cost": "0.00002"}) == (12, 3, 2e-05)


def test_ollama_sends_tokens_but_no_cost():
    class Usage:
        prompt_tokens, completion_tokens = 40, 9
    assert usage_numbers(Usage()) == (40, 9, None)
    assert usage_numbers(None) == (0, 0, None)
