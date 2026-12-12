"""Text clean-up that keeps the author's wording and numbers intact."""

import re
import unicodedata

# PDFium uses this mark where a line ended in a hyphen.
_LINE_END_HYPHEN = re.compile("(.)\x02(.)", re.DOTALL)
_INVISIBLE = re.compile(
    "[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f"
    "\N{SOFT HYPHEN}\N{ZERO WIDTH SPACE}\N{WORD JOINER}\N{ZERO WIDTH NO-BREAK SPACE}]"
)
_SPACES = re.compile(
    "[ \t\N{NO-BREAK SPACE}\N{EN QUAD}-\N{HAIR SPACE}"
    "\N{NARROW NO-BREAK SPACE}\N{IDEOGRAPHIC SPACE}]+"
)
_REPLACEMENTS = str.maketrans(
    {
        "\N{LATIN SMALL LIGATURE FF}": "ff",
        "\N{LATIN SMALL LIGATURE FI}": "fi",
        "\N{LATIN SMALL LIGATURE FL}": "fl",
        "\N{LATIN SMALL LIGATURE FFI}": "ffi",
        "\N{LATIN SMALL LIGATURE FFL}": "ffl",
        "\N{LINE SEPARATOR}": "\n",
        "\N{PARAGRAPH SEPARATOR}": "\n\n",
    }
)


def _join_hyphenated(match: re.Match[str]) -> str:
    before, after = match.groups()
    # "inter-/national" is one word, but "A-/4" and "Anglo-/American" keep their hyphen.
    joiner = "" if before.islower() and after.islower() else "-"
    return f"{before}{joiner}{after}"


def normalize(text: str) -> str:
    # Broken PDFs can contain half characters, which cannot be stored.
    text = text.encode("utf-8", "ignore").decode("utf-8")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # NFKC would be simpler, but it changes meaning: it turns a superscript 2 into a plain 2.
    text = unicodedata.normalize("NFC", text).translate(_REPLACEMENTS)
    text = _LINE_END_HYPHEN.sub(_join_hyphenated, text)
    text = _INVISIBLE.sub("", text)
    text = _SPACES.sub(" ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
