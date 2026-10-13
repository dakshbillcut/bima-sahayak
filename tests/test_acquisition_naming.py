"""Regression tests for the acquisition bugs that lost data without saying so.

Three of the nine silent bugs were in the plumbing between a URL and a file on
disk, and none of them raised anything. A UIN column came out empty; a CIS haul
came out a third of its true size; seventy-six writes left seventy-one files.

The first two already had tests, but against the *pattern* rather than against
the code that uses it — a regex test passes whether or not the caller decodes,
so it could not have caught a revert. The third had none. All three now call
the production path.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.insurer_crawler import doclink_for  # noqa: E402

# The binder is a script, not a package module.
_spec = importlib.util.spec_from_file_location(
    "bind_policy_schedules", ROOT / "scripts" / "bind_policy_schedules.py")
_bind = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bind)
spec_filename = _bind.spec_filename


# ------------------------------------------------------- the %20 UIN blackout

#: One real United India URL, verbatim. The UIN is inside a parenthesis that
#: the site encodes as %28 ... %29, with every space as %20.
ENCODED_UIN_URL = (
    "/web/sites/default/files/Policy-Document/"
    "Samaveshi%20Suraksha%20Health%20Insurance%20Policy%20%28%20UIN%20"
    "UIIHLIP23214V012223%29%20w.e.f%2001.10.2024.pdf"
)


def test_the_uin_survives_percent_encoding_on_the_real_extraction_path():
    """3,499 documents came back with no UIN and no error.

    ``\\b`` before the UIN cannot hold against the '0' of '%20', so the pattern
    matched nothing at all. This asserts on ``doclink_for`` rather than on the
    pattern, because the pattern was never the broken part — the caller was.
    """
    link = doclink_for("United India", "https://uiic.co.in/health", ENCODED_UIN_URL)
    assert link.uin == "UIIHLIP23214V012223"


def test_the_filename_is_decoded_rather_than_stored_with_its_escapes():
    link = doclink_for("United India", "https://uiic.co.in/health", ENCODED_UIN_URL)
    assert link.filename.startswith("Samaveshi Suraksha Health Insurance Policy")
    assert "%20" not in link.filename


def test_classification_and_the_health_flag_also_read_the_decoded_url():
    """Every downstream field shares the one decode. If it moves, they all go."""
    link = doclink_for(
        "Star", "https://starhealth.in/downloads",
        "/docs/Family%20Health%20Optima%20Insurance%20Plan_CIS.pdf",
    )
    assert link.doc_type == "cis"
    assert link.is_health is True


def test_a_relative_href_is_resolved_against_the_page_it_was_found_on():
    link = doclink_for("Star", "https://starhealth.in/a/b/index.html", "../docs/x.pdf")
    assert link.url == "https://starhealth.in/a/docs/x.pdf"
    assert link.found_on == "https://starhealth.in/a/b/index.html"


# ------------------------------------------------- the 76-writes-71-files loss


def test_stems_that_agree_on_their_first_sixty_characters_still_get_own_files():
    """The collision that cost five specs, found by counting rather than by error.

    These two names are identical for far longer than the 60 characters the
    stem is truncated to. Truncation alone maps them onto one path and the
    second write destroys the first, silently.
    """
    shared = "Star-Health-Family-Health-Optima-Insurance-Plan-Customer-Information-Sheet"
    assert shared[:60] == (shared + "-revised")[:60]

    first = spec_filename(shared, 500_000)
    second = spec_filename(shared + "-revised", 500_000)
    assert first != second, "76 writes leaving 71 files is this, exactly"


def test_the_name_is_stable_for_the_same_input():
    """Re-running the binder must overwrite its own output, not accumulate."""
    assert spec_filename("HDFC-Optima-Secure", 1_000_000) == \
        spec_filename("HDFC-Optima-Secure", 1_000_000)


def test_the_bound_sum_insured_is_visible_in_the_name():
    """The sweep writes one spec per band, so the band has to be in the path
    or the bands overwrite each other instead of the stems."""
    assert "__si5L" in spec_filename("plan", 500_000)
    assert "__si10L" in spec_filename("plan", 1_000_000)
    assert spec_filename("plan", 500_000) != spec_filename("plan", 1_000_000)


def test_an_unbound_spec_carries_no_band_suffix():
    name = spec_filename("plan", None)
    assert "__si" not in name
    assert name.endswith(".json")


def test_the_name_stays_short_enough_for_windows():
    """The 190-character filename that aborted a download at file 2,387 of
    2,528 was this same class of bug one layer down."""
    assert len(spec_filename("x" * 400, 1_000_000)) < 120
