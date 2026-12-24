from __future__ import annotations

from pathlib import Path

from src.ingest.chunker import chunk_document, estimate_tokens


def test_html_chunking_preserves_heading_and_table_rows(tmp_path: Path) -> None:
    html = """
    <html><body><article>
      <h2>1. Chargeback Response Window</h2>
      <p>Merchants must submit supporting evidence within the deadline specified on the dashboard for each dispute raised by the issuing bank.</p>
      <table>
        <tr><th>Reason Code</th><th>Description</th></tr>
        <tr><td>10.4</td><td>Other Fraud - Card-Absent Environment</td></tr>
      </table>
      <h2>2. Deduct at Onset</h2>
      <p>When a dispute is created, the disputed amount may be debited from the merchant balance until the issuing bank makes a final decision.</p>
    </article></body></html>
    """
    sample = tmp_path / "sample.html"
    sample.write_text(html, encoding="utf-8")

    chunks = chunk_document(
        file_path=sample,
        doc_id="TEST-DOC",
        authority_level="company_policy",
        effective_date="2026-12-21",
        min_tokens=10,
    )
    assert len(chunks) >= 2
    assert chunks[0].text.startswith("1. Chargeback Response Window")
    assert "10.4 | Other Fraud - Card-Absent Environment" in chunks[0].text
    assert chunks[0].doc_id == "TEST-DOC"
    assert chunks[0].authority_level == "company_policy"
    assert all(c.token_estimate > 0 for c in chunks)


def test_long_section_split_keeps_clause_heading_attached(tmp_path: Path) -> None:
    body = " ".join(["Dispute evidence must match invoice details."] * 140)
    html = f"<html><body><article><h3>Clause 4.2 Evidence</h3><p>{body}</p></article></body></html>"
    sample = tmp_path / "long.html"
    sample.write_text(html, encoding="utf-8")

    chunks = chunk_document(
        file_path=sample,
        doc_id="LONG-DOC",
        authority_level="regulator_circular",
        effective_date="2019-09-20",
        max_tokens=220,
        overlap_words=20,
    )
    assert len(chunks) >= 3
    for ch in chunks:
        assert ch.text.startswith("Clause 4.2 Evidence")
        assert estimate_tokens(ch.text) <= 250
