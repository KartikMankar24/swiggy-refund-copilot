"""Fetch, verify (SHA-256), log manifest, and chunk public Swiggy/E-Commerce corpus sources."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from dataclasses import dataclass
from datetime import date
from typing import Any

import httpx

from src.config_loader import get_repo_root
from src.ingest.chunker import chunk_document


@dataclass(frozen=True)
class SourceSpec:
    doc_id: str
    title: str
    issuer: str
    authority_level: str
    effective_date: str
    url: str
    ext: str
    license_usage_note: str


CORPUS_SOURCES: list[SourceSpec] = [
    SourceSpec("IN-DPDP-2023", "The Digital Personal Data Protection Act, 2023", "MeitY / GoI", "statute", "2023-08-11", "https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf", "pdf", "Public Indian statute"),
    SourceSpec("IN-ECOM-RULES-2020", "Consumer Protection (E-Commerce) Rules, 2020", "Ministry of Consumer Affairs", "statute", "2020-07-23", "https://consumeraffairs.gov.in/public/upload/files/E-commerce%20rules%202020.pdf", "pdf", "Expected 404 -> UNVERIFIED if unavailable"),
    SourceSpec("RBI-TAT-2019", "RBI TAT & compensation for failed transactions (RBI/2019-20/67)", "RBI", "regulator_circular", "2019-09-20", "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11693&Mode=0", "html", "Public RBI circular"),
    SourceSpec("RBI-PPI-LIAB-2019", "RBI Limiting Liability in PPIs (RBI/2018-19/101)", "RBI", "regulator_circular", "2019-01-04", "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11446&Mode=0", "html", "Public RBI circular"),
    SourceSpec("RBI-LIAB-2017", "RBI Limiting Liability in Unauthorised Electronic Banking Transactions (RBI/2017-18/15)", "RBI", "regulator_circular", "2017-07-06", "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11040&Mode=0", "html", "Public RBI circular"),
    SourceSpec("US-REGE-1005-11", "12 CFR § 1005.11 — Error resolution (US comparator)", "CFPB (via Cornell LII)", "regulator_circular", "2011-12-27", "https://www.law.cornell.edu/cfr/text/12/1005.11", "html", "US comparator"),
    SourceSpec("NPCI-UPI-CIRCULARS", "NPCI UPI Circulars Portal", "NPCI", "network_rule", "unknown", "https://www.npci.org.in/what-we-do/upi/circulars", "html", "Expected 403 -> UNVERIFIED"),
    SourceSpec("SWG-TERMS", "Swiggy Terms and Conditions", "Swiggy", "company_policy", "2026-12-21", "https://www.swiggy.com/terms-and-conditions", "html", "Public company policy"),
    SourceSpec("SWG-REFUND", "Swiggy Refund Policy", "Swiggy", "company_policy", "2026-12-21", "https://www.swiggy.com/refund-policy", "html", "Public company policy"),
    SourceSpec("SWG-PRIVACY", "Swiggy Privacy Policy", "Swiggy", "company_policy", "2026-12-21", "https://www.swiggy.com/privacy-policy", "html", "Public company policy"),
]


def run_fetch_and_chunk(dry_run: bool = False) -> dict[str, Any]:
    root = get_repo_root()
    raw_dir = root / "data" / "raw"
    processed_dir = root / "data" / "processed"
    manifest_path = root / "data" / "sources_manifest.csv"
    chunks_path = processed_dir / "chunks.jsonl"
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    if dry_run:
        for s in CORPUS_SOURCES:
            print(f"[DRY-RUN] {s.doc_id:20s} -> {s.url}")
        return {"total": len(CORPUS_SOURCES)}

    today = date.today().isoformat()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    rows: list[dict[str, str]] = []
    all_chunks: list[dict[str, Any]] = []
    verified = unverified = 0

    with httpx.Client(follow_redirects=True, timeout=25.0, headers=headers) as client:
        for s in CORPUS_SOURCES:
            raw_file = raw_dir / f"{s.doc_id}.{s.ext}"
            status = "UNVERIFIED"
            sha = ""
            note = s.license_usage_note
            try:
                r = client.get(s.url)
                if r.status_code == 200 and len(r.content) > 500 and (s.ext != "pdf" or r.content.startswith(b"%PDF")):
                    raw_file.write_bytes(r.content)
                    sha = hashlib.sha256(r.content).hexdigest()
                    doc_chunks = [c for c in chunk_document(raw_file, s.doc_id, s.authority_level, s.effective_date) if c.token_estimate >= 25]
                    if doc_chunks:
                        all_chunks.extend(c.to_dict() for c in doc_chunks)
                        status = "VERIFIED"
                        verified += 1
                        print(f"[VERIFIED]   {s.doc_id:20s} chunks={len(doc_chunks):4d} sha={sha[:10]}")
                    else:
                        unverified += 1
                        note += " | 0 chunks"
                else:
                    unverified += 1
                    note += f" | HTTP {r.status_code}"
                    print(f"[UNVERIFIED] {s.doc_id:20s} HTTP {r.status_code}")
            except httpx.HTTPError as exc:
                unverified += 1
                note += f" | {type(exc).__name__}"
                print(f"[UNVERIFIED] {s.doc_id:20s} {type(exc).__name__}")

            rows.append({
                "doc_id": s.doc_id,
                "title": s.title,
                "issuer": s.issuer,
                "authority_level": s.authority_level,
                "effective_date": s.effective_date,
                "url": s.url,
                "retrieved_on": today,
                "sha256": sha,
                "license_usage_note": note,
                "status": status,
            })

    with manifest_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    with chunks_path.open("w", encoding="utf-8", newline="\n") as f:
        for ch in all_chunks:
            f.write(json.dumps(ch, ensure_ascii=False) + "\n")

    summary = {"total": len(CORPUS_SOURCES), "verified": verified, "unverified": unverified, "chunks": len(all_chunks)}
    print("SUMMARY:", json.dumps(summary, indent=2))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run_fetch_and_chunk(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
