"""
The example report, when the repository holds one, is the report of the
version `pyproject.toml` declares, for the README's third command; when it
holds none, the README does not name one.

The test reads the files and runs nothing, so it needs no network, and it
skips nothing: which of the two checks applies depends on the file, and one of
them always does.

Each check is proved on synthetic files, where every planted break must be
reported.
"""

from pathlib import (
    Path,
)
from typing import (
    Final,
    final,
)

from pytest import (
    mark,
    param,
)

from release.example_report import (
    ReportError,
    check_absent_report,
    check_report,
    compose,
    read_commands,
    read_version,
)
from tests.release.synthetic import (
    ANALYZE_LINE,
    CARDS_STRIPPED,
    IDENTIFIER,
    OTHER_IDENTIFIER,
    TABLE_STRIPPED,
    VERSION,
    readme,
)

_ROOT: Final = Path(
    __file__,
).parents[2]

_REPORT: Final = compose(
    version=VERSION,
    command_line=ANALYZE_LINE,
    table=TABLE_STRIPPED,
    identifier=IDENTIFIER,
    cards=CARDS_STRIPPED,
)

_BLOB: Final = f"https://github.com/wordbench/wordwinnow/blob/v{VERSION}/"


def _repository_problems() -> tuple[str, ...]:
    report = _ROOT / "docs" / "example-report.md"

    readme_text = (_ROOT / "README.md").read_text(
        encoding="utf-8",
    )

    if not report.is_file():
        return check_absent_report(
            readme=readme_text,
            index=(_ROOT / "docs" / "README.md").read_text(
                encoding="utf-8",
            ),
        )

    version = read_version(
        pyproject=(_ROOT / "pyproject.toml").read_text(
            encoding="utf-8",
        ),
    )

    try:
        commands = read_commands(
            readme=readme_text,
            version=version,
            root=_ROOT,
        )

    except ReportError as error:
        return error.messages

    return check_report(
        text=report.read_text(
            encoding="utf-8",
        ),
        version=version,
        command_line=commands.analyze_line,
    )


@final
class TestTheRepository:
    def test_the_report_is_the_one_of_this_version_or_the_readme_does_not_name_one(
        self,
    ) -> None:
        assert _repository_problems() == ()


@final
class TestTheChecks:
    def test_a_report_the_program_composes_is_accepted(
        self,
    ) -> None:
        assert (
            check_report(
                text=_REPORT,
                version=VERSION,
                command_line=ANALYZE_LINE,
            )
            == ()
        )

    @mark.parametrize(
        argnames=(
            "text",
            "version",
            "command_line",
            "problem",
        ),
        argvalues=(
            param(
                _REPORT,
                "9.9.9",
                ANALYZE_LINE,
                "the opening does not name Wordwinnow 9.9.9",
                id="the-version",
            ),
            param(
                _REPORT,
                VERSION,
                ANALYZE_LINE.replace(
                    "--level",
                    "--levels",
                ),
                "the first sh fence is not the README's third command",
                id="the-command",
            ),
            param(
                _REPORT.replace(
                    f"wordwinnow/v{VERSION}/",
                    "wordwinnow/v9.9.9/",
                ),
                VERSION,
                ANALYZE_LINE.replace(
                    f"wordwinnow/v{VERSION}/",
                    "wordwinnow/v9.9.9/",
                ),
                f"the README's third command does not name the tag v{VERSION}",
                id="the-tag",
            ),
            param(
                _REPORT.replace(
                    f"wordwinnow show {IDENTIFIER} --detail",
                    f"wordwinnow show {OTHER_IDENTIFIER} --detail",
                ),
                VERSION,
                ANALYZE_LINE,
                "the last line of fence 2 does not name the id of the second sh fence",
                id="the-id-of-the-second-fence",
            ),
            param(
                _REPORT.replace(
                    f"wordwinnow show {IDENTIFIER} shows this again.\n```\n",
                    f"wordwinnow show {OTHER_IDENTIFIER} shows this again.\n```\n",
                    count=1,
                ),
                VERSION,
                ANALYZE_LINE,
                "the last line of fence 2 does not name the id of the second sh fence",
                id="the-id-of-the-table",
            ),
            param(
                _REPORT.replace(
                    f"{_BLOB}NOTICE",
                    "https://github.com/wordbench/wordwinnow/blob/main/NOTICE",
                ),
                VERSION,
                ANALYZE_LINE,
                "does not name the tag v0.0.0",
                id="a-link-to-another-tag",
            ),
            param(
                _REPORT.replace(
                    f"{_BLOB}NOTICE",
                    "NOTICE",
                ),
                VERSION,
                ANALYZE_LINE,
                "the link NOTICE is not absolute",
                id="a-relative-link",
            ),
            param(
                _REPORT.replace(
                    "```text",
                    "```sh",
                    count=1,
                ),
                VERSION,
                ANALYZE_LINE,
                "the fences come in the order",
                id="the-order",
            ),
        ),
    )
    def test_each_planted_break_is_reported(
        self,
        *,
        text: str,
        version: str,
        command_line: str,
        problem: str,
    ) -> None:
        problems = check_report(
            text=text,
            version=version,
            command_line=command_line,
        )

        assert any(problem in line for line in problems), problems

    def test_a_readme_that_names_an_absent_report_is_reported(
        self,
    ) -> None:
        assert check_absent_report(
            readme=f"{readme()}\n[the report](docs/example-report.md)\n",
            index="foo\n",
        ) == ("the README names example-report.md, and docs/example-report.md is absent",)

    def test_a_documentation_index_that_names_an_absent_report_is_reported(
        self,
    ) -> None:
        assert check_absent_report(
            readme=readme(),
            index="| [example-report.md](example-report.md) | foo |\n",
        ) == ("docs/README.md names example-report.md, and docs/example-report.md is absent",)

    def test_a_readme_and_an_index_that_name_no_report_are_accepted(
        self,
    ) -> None:
        assert (
            check_absent_report(
                readme=readme(),
                index="foo\n",
            )
            == ()
        )
