import hashlib
import re
import unicodedata


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    paragraphs = re.split(r"\n\s*\n", text)

    cleaned = [" ".join(paragraph.split()) for paragraph in paragraphs]
    non_empty = [paragraph for paragraph in cleaned if paragraph]
    return "\n\n".join(non_empty)


def content_hash(text: str) -> str:
    comparison_key = " ".join(text.casefold().split())
    return hashlib.sha256(comparison_key.encode("utf-8")).hexdigest()


def normalize_code(text: str) -> str:
    lines = [line.rstrip() for line in text.splitlines()]

    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()

    return "\n".join(lines)


def word_count(text: str) -> int:
    return len(text.split())
