"""
The synthetic README, outputs, and checkout the tests of the example report
share, with placeholders in place of any real text: no fixture copies what a
real analysis prints.
"""

from collections.abc import (
    Sequence,
)
from typing import (
    Final,
)

VERSION: Final = "0.0.0"

IDENTIFIER: Final = "00000000-0000-0000-0000-000000000000"

OTHER_IDENTIFIER: Final = "00000000-0000-0000-0000-000000000001"

STORY: Final = "foo/story.txt"

INSTALL_LINE: Final = "uv tool install --python 3.14 https://example.com/foo.whl"

ANALYZE_LINE: Final = (
    f"curl -sSfL https://raw.githubusercontent.com/wordbench/wordwinnow/v{VERSION}/{STORY} "
    "| wordwinnow analyze - --level foo --no-dictionary"
)

PYPROJECT: Final = f'[project]\nname = "foo"\nversion = "{VERSION}"\n'

# NOTE:
# Trailing spaces, blank lines, and the characters a real report holds: the multiplication sign, the curly quotes, the
# em dash, and both single quotes.
#
# The tab and the no-break space before the last spaces of a line are characters of the output, which only the spaces
# at the end may leave.
#
# They are written as escapes because Ruff reads each of them as a typing mistake for an ASCII character.
_SHOWS_AGAIN: Final = f"wordwinnow show {IDENTIFIER} shows this again.\n"

TABLE: Final = "\n".join(
    (
        "Text     \u201cfoo\u201d \u2014 \u2018bar\u2019 \u2019baz\u2019   ",
        "",
        " foo  noun  \u00d72  qux   ",
        "",
        "",
        _SHOWS_AGAIN,
    ),
)

TABLE_STRIPPED: Final = "\n".join(
    (
        "Text     \u201cfoo\u201d \u2014 \u2018bar\u2019 \u2019baz\u2019",
        "",
        " foo  noun  \u00d72  qux",
        "",
        "",
        _SHOWS_AGAIN,
    ),
)

CARDS: Final = "\n".join(
    (
        "foo  noun  \u00d72  ",
        "  in the text   \u201cbaz.\u201d   ",
        "qux\t ",
        "quux\u00a0  ",
        "",
        "bar  noun  \u00d71",
        "",
        _SHOWS_AGAIN,
    ),
)

CARDS_STRIPPED: Final = "\n".join(
    (
        "foo  noun  \u00d72",
        "  in the text   \u201cbaz.\u201d",
        "qux\t",
        "quux\u00a0",
        "",
        "bar  noun  \u00d71",
        "",
        _SHOWS_AGAIN,
    ),
)


def readme(
    *,
    installs: Sequence[str] = (INSTALL_LINE,),
    analyses: Sequence[str] = (ANALYZE_LINE,),
) -> str:
    """
    A README with the given install lines, the first indented as a list item's
    would be, and the given third commands.
    """

    blocks = (
        "# foo\n",
        *(f"```sh\n  {line}\n```\n" for line in installs),
        "```sh\nwordwinnow setup\n```\n",
        *(f"```sh\n{line}\n```\n" for line in analyses),
    )

    return "\n".join(
        blocks,
    )
