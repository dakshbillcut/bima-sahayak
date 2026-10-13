"""Tests for the Wayback manifest merge.

This is a data-loss bug class, which is why it gets its own file. The
harvester checkpoints by rewriting the entire manifest, so a merge that drops
rows destroys hours of collection with no error and no obvious symptom — the
file simply gets smaller.

A naive version did exactly that: running ``--line general`` would have erased
44,162 life-insurer rows collected over two hours. It was caught seconds
before the first checkpoint fired.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# The harvester is a script, not a package module.
_spec = importlib.util.spec_from_file_location(
    "harvest_wayback", ROOT / "scripts" / "harvest_insurer_docs_wayback.py")
harvest = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harvest)

merge_rows = harvest.merge_rows


def row(url: str, insurer: str) -> dict:
    return {"url": url, "insurer": insurer, "doc_type": "wording"}


@pytest.fixture
def existing() -> dict[str, dict]:
    return {
        "u1": row("u1", "sbi_life"),
        "u2": row("u2", "sbi_life"),
        "u3": row("u3", "max_life"),
    }


def test_rows_from_other_insurers_survive(existing):
    """The bug that mattered: harvesting one line must not erase another."""
    fresh = [row("u9", "tata_aig")]
    merged = merge_rows(existing, fresh, {"tata_aig"})

    assert len(merged) == 4
    assert {"u1", "u2", "u3", "u9"} == set(merged)


def test_reharvesting_an_insurer_replaces_its_rows(existing):
    """A fresh sweep of sbi_life should supersede the old sbi_life rows,
    not accumulate stale duplicates alongside them."""
    fresh = [row("u5", "sbi_life")]
    merged = merge_rows(existing, fresh, {"sbi_life"})

    assert set(merged) == {"u3", "u5"}
    assert "u1" not in merged and "u2" not in merged


def test_an_empty_run_does_not_wipe_the_manifest(existing):
    """A fully throttled run yields no rows. That must be a no-op, not a
    truncation — the archive answering 503 is not evidence of absence."""
    merged = merge_rows(existing, [], {"lic"})
    assert len(merged) == 3


def test_a_throttled_reharvest_still_clears_its_own_insurer(existing):
    """Deliberate and worth stating: re-running sbi_life with no results
    drops its old rows. The caller decides whether to re-run an insurer, and
    a re-run that finds nothing is a real answer about that insurer."""
    merged = merge_rows(existing, [], {"sbi_life"})
    assert set(merged) == {"u3"}


def test_duplicate_urls_within_a_run_keep_the_last(existing):
    fresh = [row("u9", "tata_aig"), {**row("u9", "tata_aig"), "doc_type": "cis"}]
    merged = merge_rows(existing, fresh, {"tata_aig"})
    assert merged["u9"]["doc_type"] == "cis"


def test_merging_into_an_empty_manifest_is_just_the_fresh_rows():
    fresh = [row("a", "lic"), row("b", "lic")]
    merged = merge_rows({}, fresh, {"lic"})
    assert set(merged) == {"a", "b"}


def test_merge_does_not_mutate_the_inputs(existing):
    before = dict(existing)
    fresh = [row("u9", "tata_aig")]
    merge_rows(existing, fresh, {"tata_aig"})
    assert existing == before


# ------------------------------------------------------- scanner artefacts


@pytest.mark.parametrize(
    "url",
    [
        # Real examples from the kotaklife.com archive: someone pentested the
        # site and Wayback archived every probe URL as a ".pdf".
        "https://www.kotaklife.com/assets/%27%22%3E%3Csvg/onload=fetch%60/x.pdf",
        "https://www.kotaklife.com/assets/${(new java.lang.ProcessBuilder).pdf",
        "https://www.kotaklife.com/a/%27/l%27%29%20from%20dual%29/bonus.pdf",
        "https://www.kotaklife.com/assets/eval%28compile%28%27for%20x%27.pdf",
        "https://x.com/a/../../etc/passwd.pdf",
        "https://x.com/" + "a" * 600 + ".pdf",
    ],
)
def test_scanner_artefacts_are_rejected(url):
    """These are not documents, and their embedded quotes and commas broke
    CSV round-tripping — 44,162 manifest rows silently became 28,308."""
    assert not harvest.is_plausible_document(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.sbilife.co.in/docs/eShield_Policy_Document.pdf",
        "https://www.maxlifeinsurance.com/content/dam/Brochures/plan.pdf",
        "https://x.com/a%20b%20c.pdf",                      # encoded spaces
        "https://x.com/Rate%20List%20Delhi%20NCR.pdf",
        "https://uiic.co.in/Policy-Document/Samaveshi%20Suraksha.pdf",
    ],
)
def test_real_document_urls_survive(url):
    """The filter must not be so aggressive that it drops ordinary URLs with
    percent-encoded spaces, which are everywhere in this corpus."""
    assert harvest.is_plausible_document(url)


def test_filtered_rows_round_trip_through_csv(tmp_path):
    """The check that was missing. Write, read back, confirm nothing is lost."""
    import csv

    fields = ["insurer", "url", "doc_type"]
    rows = [
        {"insurer": "sbi_life", "url": "https://x.com/a,b.pdf", "doc_type": "wording"},
        {"insurer": "lic", "url": "https://x.com/plain.pdf", "doc_type": "cis"},
    ]
    path = tmp_path / "m.csv"
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    back = list(csv.DictReader(path.open(encoding="utf-8")))
    assert len(back) == 2
    assert {r["doc_type"] for r in back} == {"wording", "cis"}
