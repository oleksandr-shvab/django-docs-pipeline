from pathlib import Path

import pytest

from devdocs_assistant.parsing import parse_page

FIXTURE = Path(__file__).parent / "fixtures" / "mini_page.html"


@pytest.fixture
def page():
    return parse_page(FIXTURE.read_text(encoding="utf-8"))


def test_title_comes_from_h1(page):
    assert page.title == "Making queries"


def test_one_row_per_section_in_page_order(page):
    assert [(s.position, s.level, s.anchor) for s in page.sections] == [
        (0, 1, "making-queries"),
        (1, 2, "creating-objects"),
    ]


def test_heading_keeps_spaces_around_inline_code(page):
    assert page.sections[1].heading == "Creating Blog objects"


def test_parent_section_does_not_repeat_child_text(page):
    assert page.sections[0].text == "Intro text about queries."


def test_code_is_replaced_by_placeholder_in_text(page):
    assert page.sections[1].text == "Call save() to store it.\n\n[[code:0]]"


def test_code_block_is_stored_separately(page):
    [block] = page.sections[1].code_blocks
    assert (block.position, block.language) == (0, "python")
    assert block.code == 'b = Blog(name="Beatles")\nb.save()'


def test_no_navigation_footer_or_pilcrow(page):
    everything = " ".join(s.heading + s.text for s in page.sections)
    assert "Navigation junk" not in everything
    assert "Footer junk" not in everything
    assert "¶" not in everything
