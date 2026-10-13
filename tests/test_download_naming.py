"""Tests for download filename safety and failure isolation.

Both behaviours here were learned from a run that died at file 2,387 of
2,528: a Max Life CDN path flattened to a 190-character filename, Windows
refused it with FileNotFoundError, and because `fetch_one` caught only
`httpx.HTTPError` the exception escaped the worker thread and aborted
everything still queued.
"""
from __future__ import annotations

from bima.acquisition.download import MAX_NAME_CHARS, safe_name


def test_short_names_are_left_alone():
    """The CIO archive's odd filenames — double spaces, misspellings — are
    load-bearing for URL reconstruction and must survive untouched."""
    url = "https://www.cioins.co.in/AwardsMonthwise/Apr2021/Health_individual.pdf"
    assert safe_name(url) == "AwardsMonthwise__Apr2021__Health_individual.pdf"


def test_windows_illegal_characters_are_replaced():
    name = safe_name("https://x.com/a<b>c:d.pdf")
    for bad in '<>:"|?*':
        assert bad not in name


def test_over_long_names_are_truncated():
    deep = ("https://www.maxlifeinsurance.com/content/dam/corporate/Brochures/"
            "group-plans/English/Max-Life-Pradhan-Mantri-Jeevan-Jyoti-Bima-Yojana/"
            "pradhan-mantri-jeevan-jyoti-bima-yojana-policy-contract.pdf")
    name = safe_name(deep)
    assert len(name) <= MAX_NAME_CHARS
    assert name.endswith(".pdf")


def test_truncation_keeps_the_document_name_not_the_directory():
    """The tail carries the product name; the head is CDN boilerplate."""
    deep = ("https://x.com/" + "/".join(["averyverylongdirectorysegment"] * 12)
            + "/jeevan-jyoti-policy-contract.pdf")
    name = safe_name(deep)
    assert "jeevan-jyoti-policy-contract" in name


def test_distinct_long_urls_get_distinct_names():
    """Truncation without a hash would silently collapse two products that
    share a deep path prefix into one file, losing one of them."""
    prefix = "https://x.com/" + "/".join(["segment"] * 30)
    a = safe_name(f"{prefix}/product-alpha.pdf")
    b = safe_name(f"{prefix}/product-beta.pdf")
    assert a != b
    assert len(a) <= MAX_NAME_CHARS and len(b) <= MAX_NAME_CHARS


def test_naming_is_deterministic():
    url = "https://x.com/" + "/".join(["segment"] * 30) + "/doc.pdf"
    assert safe_name(url) == safe_name(url)


def test_percent_encoding_is_decoded():
    assert safe_name("https://x.com/a%20b.pdf") == "a b.pdf"


def test_extensionless_long_urls_still_truncate():
    url = "https://x.com/" + "/".join(["segment"] * 40)
    name = safe_name(url)
    assert len(name) <= MAX_NAME_CHARS
