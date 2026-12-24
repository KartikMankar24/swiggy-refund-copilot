from __future__ import annotations

from src.generation.verifier import ABSTENTION_TEXT, verify_answer


def test_verifier_accepts_valid_grounded_sentence() -> None:
    chunks = [
        {
            "doc_id": "RBI-TAT-2019",
            "text": "Failed UPI transactions must be auto-reversed within T+1 days with ₹100 per day compensation.",
        }
    ]
    ans = "Failed UPI transactions must be auto-reversed within T+1 days with ₹100 per day compensation [RBI-TAT-2019 §Para 3, p.1]."
    res = verify_answer(ans, chunks)
    assert res.passed is True
    assert res.abstained is False
    assert res.cited_doc_ids == ["RBI-TAT-2019"]


def test_verifier_rejects_missing_citation() -> None:
    chunks = [{"doc_id": "RBI-TAT-2019", "text": "Auto-reversal within T+1 days."}]
    res = verify_answer("Auto-reversal happens within T+1 days.", chunks)
    assert res.passed is False
    assert "sentence_1_missing_citation" in res.failures


def test_verifier_rejects_unretrieved_doc_id() -> None:
    chunks = [{"doc_id": "RBI-TAT-2019", "text": "Auto-reversal within T+1 days."}]
    res = verify_answer("Auto-reversal happens within T+1 days [FAKE-DOC §1, p.1].", chunks)
    assert res.passed is False
    assert any("unretrieved_doc_id" in f for f in res.failures)


def test_verifier_rejects_hallucinated_number_and_quote() -> None:
    chunks = [{"doc_id": "RBI-TAT-2019", "text": "Compensation is ₹100 per day of delay."}]
    res = verify_answer(
        'Policy says "customers get ₹500 cash bonus daily" and ₹999 penalty [RBI-TAT-2019 §2, p.1].',
        chunks,
    )
    assert res.passed is False
    assert any("quote_not_verbatim" in f for f in res.failures)
    assert any("ungrounded_number:999" in f for f in res.failures)


def test_verifier_accepts_exact_abstention() -> None:
    res = verify_answer(f"{ABSTENTION_TEXT}\nClosest: RBI-TAT-2019", [])
    assert res.passed is True
    assert res.abstained is True
