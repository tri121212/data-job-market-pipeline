"""Tests for the TopDev JobPosting parser, using real captured HTML fixtures."""

from __future__ import annotations

import gzip
from pathlib import Path

import pytest
from ingestion.explore import _parse_salary, parse_jobposting

FIXTURES = Path(__file__).parent.parent / "docs" / "samples"


def load_fixture(name: str) -> str:
    return gzip.decompress((FIXTURES / name).read_bytes()).decode("utf-8", "ignore")


# --------------------------------------------------------------------------- #
# salary normalisation (schema.org MonetaryAmount -> typed columns)
# --------------------------------------------------------------------------- #
def test_salary_range_is_read_from_monetary_amount() -> None:
    salary = _parse_salary(
        {
            "currency": "VND",
            "value": {"minValue": 20000000, "maxValue": 30000000, "unitText": "MONTH"},
        }
    )
    assert salary["salary_min"] == 20_000_000
    assert salary["salary_max"] == 30_000_000
    assert salary["currency"] == "VND"
    assert salary["salary_unit"] == "MONTH"
    assert salary["is_salary_negotiable"] is False


def test_salary_single_value_fills_both_bounds() -> None:
    salary = _parse_salary({"currency": "USD", "value": {"value": 1500}})
    assert salary["salary_min"] == 1500
    assert salary["salary_max"] == 1500


def test_salary_hourly_unit_is_kept() -> None:
    salary = _parse_salary({"currency": "USD", "value": {"minValue": 20, "unitText": "HOUR"}})
    assert salary["salary_unit"] == "HOUR"
    assert salary["salary_min"] == 20


def test_salary_missing_max_keeps_min() -> None:
    salary = _parse_salary({"currency": "VND", "value": {"minValue": 10_000_000}})
    assert salary["salary_min"] == 10_000_000
    assert salary["salary_max"] is None
    assert salary["is_salary_negotiable"] is False  # a floor was announced


def test_salary_negotiable_when_value_is_missing() -> None:
    salary = _parse_salary({"currency": "VND", "value": {"unitText": "MONTH"}})
    assert salary["salary_min"] is None
    assert salary["salary_max"] is None
    assert salary["is_salary_negotiable"] is True


def test_salary_negotiable_when_source_says_nothing() -> None:
    for empty in (None, {}, []):
        salary = _parse_salary(empty)
        assert salary["is_salary_negotiable"] is True
        assert salary["currency"] is None


def test_salary_list_uses_the_first_amount() -> None:
    salary = _parse_salary(
        [
            {"currency": "VND", "value": {"minValue": 1, "maxValue": 2}},
            {"currency": "USD", "value": {"minValue": 100, "maxValue": 200}},
        ]
    )
    assert salary["currency"] == "VND"
    assert salary["salary_max"] == 2


def test_salary_string_amount_is_parsed() -> None:
    salary = _parse_salary({"currency": "VND", "value": "15000000"})
    assert salary["salary_min"] == 15_000_000
    assert salary["is_salary_negotiable"] is False


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("3,000,000", 3_000_000),  # thousand separators from the page
        (3000000.0, 3_000_000),  # JSON-LD floats
        ("3000000.5", 3_000_000),  # float given as text
        (" 12 000 000 ", None),  # spaces are not a separator we trust
        ("thương lượng", None),  # words, not numbers
    ],
)
def test_salary_numbers_are_coerced_safely(raw, expected) -> None:
    salary = _parse_salary({"currency": "VND", "value": {"minValue": raw}})
    assert salary["salary_min"] == expected


def test_parses_salary_range() -> None:
    job = parse_jobposting(load_fixture("topdev_job_bank.html.gz"))
    assert job is not None
    assert job["salary_min"] == 3_000_000
    assert job["salary_max"] == 16_000_000
    assert job["currency"] == "VND"
    assert job["salary_unit"] == "MONTH"
    assert job["is_salary_negotiable"] is False


def test_parses_negotiable_salary() -> None:
    job = parse_jobposting(load_fixture("topdev_job_it.html.gz"))
    assert job is not None
    assert job["salary_min"] is None
    assert job["salary_max"] is None
    assert job["is_salary_negotiable"] is True
    assert job["currency"] == "VND"


def test_parses_identity_and_skills() -> None:
    job = parse_jobposting(load_fixture("topdev_job_it.html.gz"))
    assert job is not None
    assert job["source"] == "topdev"
    assert job["source_id"] == "2138855"
    assert job["company_id"] == "97179"
    assert job["title"].startswith("Chuyên viên Ứng dụng Microsoft 365")
    assert job["skills"] == ["Sharepoint", "Microsoft 365"]
    assert job["location_region"] == "Hồ Chí Minh"
    assert job["location_country"] == "VN"
    assert job["posted_at"] == "2026-11-24"


def test_description_is_textualized() -> None:
    job = parse_jobposting(load_fixture("topdev_job_bank.html.gz"))
    assert job is not None
    assert "<" not in job["description_text"]
    assert len(job["description_text"]) > 100


def test_returns_none_without_jobposting() -> None:
    assert parse_jobposting("<html><body>no structured data</body></html>") is None


def test_job_id_is_taken_from_url_tail() -> None:
    from ingestion.explore import job_id_from_url

    assert job_id_from_url("https://topdev.vn/detail-jobs/a-b-c-2138855") == "2138855"
    assert job_id_from_url("https://topdev.vn/detail-jobs/x-123?src=home") == "123"
    assert job_id_from_url(None) is None
    assert job_id_from_url("https://topdev.vn/no-id-here") is None


def test_sitemap_accepts_valid_empty_and_job_entries(monkeypatch):
    from ingestion import explore

    monkeypatch.setattr(
        explore,
        "fetch",
        lambda *args: '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>',
    )
    assert explore.sitemap_job_urls(1) == []
    monkeypatch.setattr(
        explore,
        "fetch",
        lambda *args: (
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://topdev.vn/detail-jobs/dev-123</loc></url></urlset>'
        ),
    )
    assert explore.sitemap_job_urls(1) == ["https://topdev.vn/detail-jobs/dev-123"]


def test_sitemap_rejects_invalid_or_unexpected_content(monkeypatch):
    import pytest
    from ingestion import explore

    for response in (
        "<html></html>",
        "<urlset>",
        "<urlset><url><loc>https://example.com/</loc></url></urlset>",
    ):
        monkeypatch.setattr(explore, "fetch", lambda *args, response=response: response)
        with pytest.raises(ValueError):
            explore.sitemap_job_urls(1)
