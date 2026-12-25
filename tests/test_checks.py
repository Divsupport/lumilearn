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


# ---------- citations (tutor.check_cites, library.pdf_page) ----------
from library import pdf_page
from tutor import Cite, check_cites

FOUND = [{"doc_id": 7, "doc": "bio.pdf", "where": "page 3", "page": 3, "can_open": True,
          "text": "Mitosis is when one cell splits into two identical cells."},
         {"doc_id": 8, "doc": "notes.docx", "where": "part 2", "page": 2, "can_open": False,
          "text": "Photosynthesis happens in the chloroplast of plant cells."}]


def test_a_real_quote_is_verified_and_points_to_its_document_and_page():
    c = check_cites([Cite(source=1, quote="one cell splits into two identical")], FOUND)
    assert c[0]["doc"] == "bio.pdf" and c[0]["page"] == 3 and c[0]["verified"]


def test_a_made_up_source_number_is_thrown_away():
    assert check_cites([Cite(source=5, quote="anything at all here")], FOUND) == []


def test_a_quote_that_is_not_in_the_source_is_not_shown():
    c = check_cites([Cite(source=2, quote="the mitochondria is the powerhouse")], FOUND)
    assert not c[0]["verified"] and c[0]["quote"] == ""


def test_only_real_pdf_pages_can_be_opened():
    assert pdf_page("page 12") == 12 and pdf_page("slide 2") is None and pdf_page("part 4") is None


# ---------- honest labels (tutor.decide): the code decides, not the AI alone ----------
from tutor import decide

CHECKED = [{"verified": True}]
NOT_CHECKED = [{"verified": False}]


def test_documents_answer_with_a_checked_quote_is_grounded():
    assert decide("documents", CHECKED, True) == "grounded"


def test_documents_answer_without_a_checked_quote_is_marked_unchecked():
    assert decide("documents", NOT_CHECKED, True) == "unchecked"
    assert decide("documents", [], True) == "unchecked"


def test_not_in_documents_is_an_honest_abstention():
    assert decide("not_in_documents", [], True) == "not_in_documents"


def test_no_documents_uploaded_is_said_clearly():
    assert decide("documents", CHECKED, False) == "no_documents"


def test_questions_about_me_are_not_called_unsupported():
    assert decide("about_me", [], True) == "about_me"


# ---------- evaluation maths (evals/metrics.py) ----------
from evals import metrics

P = lambda doc, where: {"doc": doc, "where": where, "text": "x"}


def test_retrieval_precision_recall_and_mrr():
    got = [P("a.pdf", "page 9"), P("a.pdf", "page 2"), P("b.md", "part 1")]
    s = metrics.retrieval_scores(got, [["a.pdf", "page 2"], ["a.pdf", "page 3"]])
    assert s == {"precision": 1 / 3, "recall": 0.5, "hit1": 0.0, "mrr": 0.5}


def test_the_same_page_in_another_document_does_not_count():
    s = metrics.retrieval_scores([P("b.pdf", "page 2")], [["a.pdf", "page 2"]])
    assert s["precision"] == 0 and s["recall"] == 0


def test_abstaining_is_right_only_for_unanswerable_questions():
    no = {"status": "not_in_documents", "citations": [], "false_premise": ""}
    assert metrics.behaviour({"type": "off_topic"}, no)[0]
    assert not metrics.behaviour({"type": "answerable"}, no)[0]


def test_claiming_the_documents_for_an_unanswerable_question_is_unsupported():
    yes = {"status": "grounded", "citations": []}
    assert metrics.unsupported({"type": "unanswerable"}, yes)
    assert not metrics.unsupported({"type": "answerable"}, yes)
    assert metrics.unsupported({"type": "answerable"}, {"status": "unchecked"})


def test_p95_uses_the_nearest_rank():
    assert metrics.percentile(list(range(1, 21)), 0.95) == 19
    assert metrics.percentile([], 0.95) is None


def test_expected_words_need_one_word_from_every_group():
    assert metrics.has_words("It is the Test set.", [["test"]])
    assert not metrics.has_words("It is the training set.", [["test"]])


def test_the_dataset_is_well_formed():
    import json
    from pathlib import Path
    items = [json.loads(l) for l in Path("evals/dataset.jsonl").read_text().splitlines() if l.strip()]
    assert len({i["id"] for i in items}) == len(items)
    for i in items:
        assert i["type"] in ("answerable", "unanswerable", "misleading", "off_topic")
        assert bool(i.get("gold")) == (i["type"] in ("answerable", "misleading"))


def test_learn_more_links_are_built_by_the_code_not_the_ai():
    from tutor import learn_more_links
    links = learn_more_links(["learning rate", "<script>x</script>", "Learning Rate", "ab"])
    assert [l["topic"] for l in links] == ["learning rate", "scriptxscript"]
    assert links[0]["url"] == "https://en.wikipedia.org/w/index.php?search=learning%20rate"


# ---------- Premium Monthly and Premium Annual ----------
def _sub(status, interval, created=1, ends=1800000000, cancel=False):
    return {"status": status, "created": created, "cancel_at_period_end": cancel, "cancel_at": None,
            "items": {"data": [{"price": {"id": f"price_{interval}", "recurring": {"interval": interval}},
                                "current_period_end": ends}]}}


def test_a_yearly_subscription_gives_premium_and_says_year():
    from pay import plan_facts
    f = plan_facts([_sub("active", "year", ends=1830000000)])
    assert f["plan"] == "pro" and f["interval"] == "year" and f["renews"] == 1830000000
    assert f["price"] == "price_year" and f["cancels"] is False


def test_a_monthly_subscription_still_works_the_same():
    from pay import plan_facts
    f = plan_facts([_sub("active", "month")])
    assert f["plan"] == "pro" and f["interval"] == "month"


def test_cancelled_but_paid_keeps_premium_until_the_end_date():
    from pay import plan_facts
    f = plan_facts([_sub("active", "year", cancel=True)])
    assert f["plan"] == "pro" and f["cancels"] is True


def test_ended_or_unpaid_subscriptions_mean_free():
    from pay import plan_facts
    assert plan_facts([_sub("canceled", "year")])["plan"] == "free"
    assert plan_facts([_sub("past_due", "month")])["plan"] == "free"
    assert plan_facts([])["plan"] == "free"


def test_switching_plans_the_newest_live_subscription_wins():
    from pay import plan_facts
    f = plan_facts([_sub("canceled", "month", created=1), _sub("active", "year", created=2)])
    assert f["interval"] == "year"


def test_the_same_stripe_message_twice_gives_the_same_answer():
    from pay import plan_facts
    subs = [_sub("active", "year")]
    assert plan_facts(subs) == plan_facts(subs)


def test_legal_date_moves_on_the_15th_of_every_month():
    from datetime import date
    from extra import legal_date
    assert legal_date(date(2026, 12, 14)) == date(2026, 11, 15)
    assert legal_date(date(2026, 12, 15)) == date(2026, 12, 15)
    assert legal_date(date(2026, 12, 31)) == date(2026, 12, 15)
    assert legal_date(date(2027, 1, 3)) == date(2026, 12, 15)     # across the new year
    assert legal_date(date(2027, 3, 1)) == date(2027, 2, 15)
