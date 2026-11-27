"""B9: the dataset card the award corpus package writes (README.md on Hugging Face)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("package_award_corpus",
                                               ROOT / "scripts" / "package_award_corpus.py")
pkg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pkg)


def test_card_is_yaml_header_then_the_datasheet_unchanged():
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_text(encoding="utf-8")
    out = pkg.card(sheet)
    assert out.startswith("---\n")
    header, _, body = out[4:].partition("\n---\n\n")
    assert body == sheet
    assert "pretty_name:" in header


def test_card_claims_no_licence_the_owner_has_not_chosen():
    header = pkg.CARD_HEADER.lower()
    assert "license" not in header and "licence" not in header


def test_datasheet_has_a_takedown_contact():
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_text(encoding="utf-8")
    assert "to be supplied" not in sheet.lower()
    assert "dc163@snu.edu.in" in sheet
