from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag

from devdocs_assistant.cleaning import normalize_code, normalize_text


@dataclass
class ParsedCode:
    position: int
    language: str
    code: str


@dataclass
class ParsedSection:
    position: int
    level: int
    heading: str
    anchor: str
    text: str
    code_blocks: list[ParsedCode] = field(default_factory=list)


@dataclass
class ParsedPage:
    title: str
    sections: list[ParsedSection]


HEADING_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
CODE_CLASS_PREFIX = "highlight-"


def parse_page(html: str) -> ParsedPage:
    soup = BeautifulSoup(html, "lxml")
    article = soup.select_one("article#docs-content")
    if article is None:
        raise ValueError("article#docs-content not found: not a Django docs page?")

    for link in article.select("a.headerlink"):
        link.decompose()

    section_tags = article.select('section[id^="s-"]')
    sections = [_parse_section(tag, position) for position, tag in enumerate(section_tags)]

    title = sections[0].heading if sections else ""
    return ParsedPage(title=title, sections=sections)


def _parse_section(section: Tag, position: int) -> ParsedSection:
    heading_tag = section.find(HEADING_TAGS, recursive=False)
    if not isinstance(heading_tag, Tag):
        raise ValueError(f"section #{section.get('id')} has no heading")

    blocks: list[str] = []
    code_blocks: list[ParsedCode] = []

    def add_code(div: Tag) -> str:
        placeholder = f"[[code:{len(code_blocks)}]]"
        code_blocks.append(
            ParsedCode(
                position=len(code_blocks),
                language=_code_language(div) or "default",
                code=normalize_code(div.get_text()),
            )
        )
        return placeholder

    for child in section.children:
        if not isinstance(child, Tag):
            blocks.append(str(child))
        elif child is heading_tag or child.name == "section":
            continue
        elif _code_language(child) is not None:
            blocks.append(add_code(child))
        else:
            for div in child.find_all(_is_code_div):
                div.replace_with(f"\n\n{add_code(div)}\n\n")
            blocks.append(child.get_text())

    return ParsedSection(
        position=position,
        level=int(heading_tag.name[1]),
        heading=normalize_text(heading_tag.get_text()),
        anchor=str(section["id"]).removeprefix("s-"),
        text=normalize_text("\n\n".join(blocks)),
        code_blocks=code_blocks,
    )


def _code_language(tag: Tag) -> str | None:
    """'python' для div class="highlight-python notranslate", иначе None."""
    if tag.name != "div":
        return None
    for css_class in tag.get_attribute_list("class"):
        if css_class and css_class.startswith(CODE_CLASS_PREFIX):
            return css_class.removeprefix(CODE_CLASS_PREFIX)
    return None


def _is_code_div(tag: Tag) -> bool:
    return _code_language(tag) is not None
