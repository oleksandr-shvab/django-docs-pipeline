import pytest

from devdocs_assistant.cleaning import (
    content_hash,
    normalize_code,
    normalize_text,
    word_count,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  hello   world  ", "hello world"),
        ("tabs\tand\tspaces", "tabs and spaces"),
        ("non\u00a0breaking space", "non breaking space"),
        ("\ufb01le", "file"),
        ("one line\nwrapped in HTML", "one line wrapped in HTML"),
        ("para one\n\n\n\npara two", "para one\n\npara two"),
        ("para one\n   \npara two", "para one\n\npara two"),
        ("", ""),
    ],
)
def test_normalize_text(raw, expected):
    assert normalize_text(raw) == expected


def test_normalize_code_keeps_indentation_and_drops_trailing_spaces():
    raw = "\n\n    if x:   \n        y = 1\n\n"
    assert normalize_code(raw) == "    if x:\n        y = 1"


def test_content_hash_ignores_case_and_spacing():
    assert content_hash("Hello   World") == content_hash("hello world")


def test_content_hash_sees_real_changes():
    assert content_hash("hello world") != content_hash("hello world!")


def test_content_hash_is_sha256_hex():
    assert len(content_hash("x")) == 64


def test_word_count():
    assert word_count("Call save() to\nstore it.") == 5
