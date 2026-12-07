"""
The program that writes the example report, run against a fake runner and a
synthetic checkout: no test here installs, runs, or reaches anything.
"""

from collections.abc import (
    Mapping,
    Sequence,
)
from collections.abc import (
    Set as AbstractSet,
)
from dataclasses import (
    dataclass,
)
from pathlib import (
    Path,
)
from re import (
    DOTALL,
    findall,
    sub,
)
from subprocess import (
    CompletedProcess,
    TimeoutExpired,
)
from types import (
    MappingProxyType,
)
from typing import (
    Final,
    final,
)

from pytest import (
    CaptureFixture,
    mark,
    param,
)

from release.example_report import (
    ReportError,
    check_report,
    main,
    read_commands,
)
from tests.release.synthetic import (
    ANALYZE_LINE,
    CARDS,
    CARDS_STRIPPED,
    IDENTIFIER,
    INSTALL_LINE,
    OTHER_IDENTIFIER,
    PYPROJECT,
    STORY,
    TABLE,
    TABLE_STRIPPED,
    VERSION,
    readme,
)

_STEP_NAMES: Final = MappingProxyType(
    mapping={
        "cache": "uv cache dir",
        "build": "uv build --wheel",
        "install": "uv tool install",
        "version": "wordwinnow --version",
        "setup": "wordwinnow setup",
        "analyze": "wordwinnow analyze",
        "show": "wordwinnow show",
    },
)

_SUBCOMMANDS: Final = MappingProxyType(
    mapping={
        "cache": "cache",
        "build": "build",
        "tool": "install",
        "--version": "version",
        "setup": "setup",
        "analyze": "analyze",
        "show": "show",
    },
)

_WHEEL_NAME: Final = "foo-0.0.0-py3-none-any.whl"

# NOTE:
# The SHA-256 of the three bytes the fake `uv build` writes as the wheel, `foo`.
_WHEEL_DIGEST: Final = "2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae"

_EXISTING: Final = b"foo\xff\n"

_CACHE: Final = "/foo/cache"

_JUST_THE_OUTPUT: Final = ("example-report.md",)

_SYSTEM_PATH: Final = "/usr/bin:/bin:/usr/sbin:/sbin"

# NOTE:
# Every variable decided case 7 names, plus the variables the program builds itself, set to values it must not pass
# on: any of them reaching a step is a leak.
_PARENT: Final = MappingProxyType(
    mapping={
        "XDG_DATA_HOME": "/foo/xdg",
        "XDG_CACHE_HOME": "/foo/xdg",
        "WORDWINNOW_FOO": "foo",
        "NLTK_DATA": "/foo/nltk",
        "VIRTUAL_ENV": "/foo/venv",
        "UV_PYTHON": "/foo/python",
        "UV_CACHE_DIR": "/foo/wrong",
        "UV_TOOL_DIR": "/foo/wrong",
        "UV_OFFLINE": "1",
        "HTTP_PROXY": "http://example.com",
        "HTTPS_PROXY": "http://example.com",
        "ALL_PROXY": "http://example.com",
        "http_proxy": "http://example.com",
        "COLUMNS": "200",
        "LINES": "50",
        "TERM": "xterm",
        "COLORTERM": "truecolor",
        "FORCE_COLOR": "1",
        "NO_COLOR": "1",
        "PY_COLORS": "1",
        "TERMINAL_WIDTH": "200",
        "TTY_COMPATIBLE": "1",
        "TTY_INTERACTIVE": "1",
        "TYPER_USE_RICH": "1",
        "_TYPER_FORCE_DISABLE_TERMINAL": "1",
        "LANG": "en_US.UTF-8",
        "LC_ALL": "en_US.UTF-8",
        "HOME": "/foo/home",
    },
)


def _parent(
    programs: Path,
    /,
) -> dict[str, str]:
    return _PARENT | {
        "PATH": f"{programs}:{_SYSTEM_PATH}",
    }


def _names(
    folder: Path,
    /,
) -> tuple[str, ...]:
    return tuple(path.name for path in folder.iterdir())


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
@final
class Call:
    """
    One command the program ran: its step, and everything it was given.
    """

    step: str

    arguments: tuple[str, ...]

    environment: Mapping[str, str]

    working_directory: Path

    standard_input: Path | None


@final
class FakeRunner:
    """
    Stands in for every command: answers by step, writes the wheel `uv build`
    would, and fails, times out, or writes to standard error where it is told
    to.
    """

    def __init__(
        self,
        *,
        table: bytes = TABLE.encode(),
        cards: bytes = CARDS.encode(),
        version: bytes = f"wordwinnow {VERSION}\n".encode(),
        failures: AbstractSet[str] = frozenset(),
        timeouts: AbstractSet[str] = frozenset(),
        errors: Mapping[str, bytes] | None = None,
    ) -> None:
        self._outputs: Final = MappingProxyType(
            mapping={
                "cache": f"{_CACHE}\n".encode(),
                "version": version,
                "analyze": table,
                "show": cards,
            },
        )

        self._failures: Final = failures

        self._timeouts: Final = timeouts

        self._errors: Final = MappingProxyType(
            mapping=dict(
                errors or {},
            ),
        )

        self.calls: list[Call] = []

    def __call__(
        self,
        *,
        arguments: Sequence[str],
        environment: Mapping[str, str],
        working_directory: Path,
        standard_input: Path | None,
        timeout_seconds: int,
    ) -> CompletedProcess[bytes]:
        step = _SUBCOMMANDS[arguments[1]]

        self.calls.append(
            Call(
                step=step,
                arguments=tuple(
                    arguments,
                ),
                environment=dict(
                    environment,
                ),
                working_directory=working_directory,
                standard_input=standard_input,
            ),
        )

        if step in self._timeouts:
            raise TimeoutExpired(
                cmd=list(
                    arguments,
                ),
                timeout=timeout_seconds,
            )

        if step == "build":
            (
                Path(
                    arguments[
                        arguments.index(
                            "--out-dir",
                        )
                        + 1
                    ],
                )
                / _WHEEL_NAME
            ).write_bytes(
                data=b"foo",
            )

        return CompletedProcess(
            args=list(
                arguments,
            ),
            returncode=1 if step in self._failures else 0,
            stdout=self._outputs.get(
                step,
                b"",
            ),
            stderr=self._errors.get(
                step,
                b"",
            ),
        )


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
@final
class Attempt:
    """
    What one run of the program did: its status, what it printed on each
    stream, the runner that stood in for the commands, the file it was to
    write, and the checkout it read.
    """

    status: int

    out: str

    err: str

    runner: FakeRunner

    output: Path

    root: Path


def _attempt(
    *,
    tmp_path: Path,
    capsys: CaptureFixture[str],
    runner: FakeRunner,
    text: str | None = None,
    arguments: Sequence[str] = (),
) -> Attempt:
    root = tmp_path / "root"

    (root / "foo").mkdir(
        parents=True,
    )

    (root / "README.md").write_text(
        data=readme() if text is None else text,
        encoding="utf-8",
    )

    (root / "pyproject.toml").write_text(
        data=PYPROJECT,
        encoding="utf-8",
    )

    (root / STORY).write_text(
        data="foo\n",
        encoding="utf-8",
    )

    folder = tmp_path / "out"

    folder.mkdir()

    output = folder / "example-report.md"

    output.write_bytes(
        data=_EXISTING,
    )

    programs = tmp_path / "programs"

    programs.mkdir()

    uv = programs / "uv"

    uv.write_bytes(
        data=b"",
    )

    uv.chmod(
        mode=0o755,
    )

    status = main(
        arguments=(
            *arguments,
            "--output",
            str(
                object=output,
            ),
        ),
        root=root,
        parent_environment=_parent(
            programs,
        ),
        runner=runner,
    )

    captured = capsys.readouterr()

    return Attempt(
        status=status,
        out=captured.out,
        err=captured.err,
        runner=runner,
        output=output,
        root=root,
    )


def _refused(
    attempt: Attempt,
    message: str,
    /,
) -> None:
    assert attempt.status == 1

    assert message in attempt.err

    assert attempt.out == ""

    assert attempt.output.read_bytes() == _EXISTING

    assert (
        _names(
            attempt.output.parent,
        )
        == _JUST_THE_OUTPUT
    )


def _scenarios(
    *,
    prefix: str,
    cases: Mapping[str, tuple[str | None, FakeRunner, str]],
) -> tuple[object, ...]:
    return tuple(
        param(
            text,
            runner,
            message,
            id=f"{prefix}-{name}",
        )
        for (
            name,
            (
                text,
                runner,
                message,
            ),
        ) in cases.items()
    )


def _readme_cases() -> dict[str, tuple[str | None, FakeRunner, str]]:
    base = "https://raw.githubusercontent.com/wordbench/wordwinnow"

    return {
        "no-install-line": (
            readme(
                installs=(),
            ),
            FakeRunner(),
            "exactly one line that begins `uv tool install`, and has 0",
        ),
        "two-install-lines": (
            readme(
                installs=(
                    INSTALL_LINE,
                    INSTALL_LINE,
                ),
            ),
            FakeRunner(),
            "exactly one line that begins `uv tool install`, and has 2",
        ),
        "no-third-command": (
            readme(
                analyses=(),
            ),
            FakeRunner(),
            "exactly one line that begins `curl ` and holds ` | wordwinnow analyze `, and has 0",
        ),
        "two-third-commands": (
            readme(
                analyses=(
                    ANALYZE_LINE,
                    ANALYZE_LINE,
                ),
            ),
            FakeRunner(),
            "exactly one line that begins `curl ` and holds ` | wordwinnow analyze `, and has 2",
        ),
        "another-url-form": (
            readme(
                analyses=(f"curl -sSfL {base}/v{VERSION} | wordwinnow analyze - --no-dictionary",),
            ),
            FakeRunner(),
            "needs one URL of the form",
        ),
        "another-host": (
            readme(
                analyses=(
                    f"curl -sSfL https://example.com/v{VERSION}/{STORY} | wordwinnow analyze - --no-dictionary",
                ),
            ),
            FakeRunner(),
            "needs one URL of the form",
        ),
        "another-tag": (
            readme(
                analyses=(f"curl -sSfL {base}/v9.9.9/{STORY} | wordwinnow analyze - --no-dictionary",),
            ),
            FakeRunner(),
            "names the tag v9.9.9, and pyproject.toml's version needs v0.0.0",
        ),
        "tag-without-v": (
            readme(
                analyses=(f"curl -sSfL {base}/{VERSION}/{STORY} | wordwinnow analyze - --no-dictionary",),
            ),
            FakeRunner(),
            "names the tag 0.0.0",
        ),
        "path-not-in-checkout": (
            readme(
                analyses=(
                    f"curl -sSfL {base}/v{VERSION}/foo/nonexistent.txt | wordwinnow analyze - --no-dictionary",
                ),
            ),
            FakeRunner(),
            "names foo/nonexistent.txt, which is not a file of the checkout",
        ),
        "path-outside-checkout": (
            readme(
                analyses=(f"curl -sSfL {base}/v{VERSION}/../README.md | wordwinnow analyze - --no-dictionary",),
            ),
            FakeRunner(),
            "which is not a file of the checkout",
        ),
    }


def _id_cases() -> dict[str, tuple[str | None, FakeRunner, str]]:
    shows = f"wordwinnow show {IDENTIFIER} shows this again.\n"

    return {
        "no-id-line": (
            None,
            FakeRunner(
                table=b"foo\n",
            ),
            "wordwinnow analyze needs its last line to be `wordwinnow show ID shows this again.`",
        ),
        "doubled-id-line": (
            None,
            FakeRunner(
                table=f"{shows}{shows}".encode(),
            ),
            "and has it 2 times",
        ),
        "id-line-not-last": (
            None,
            FakeRunner(
                table=f"{shows}foo\n".encode(),
            ),
            "wordwinnow analyze needs its last line to be",
        ),
        "id-not-a-lowercase-uuid": (
            None,
            FakeRunner(
                table=b"wordwinnow show 00000000-0000-0000-0000-00000000000A shows this again.\n",
            ),
            "wordwinnow analyze needs its last line to be",
        ),
        "no-final-line-break": (
            None,
            FakeRunner(
                table=shows.rstrip().encode(),
            ),
            "wordwinnow analyze needs its last line to be",
        ),
        "no-id-line-in-the-cards": (
            None,
            FakeRunner(
                cards=b"foo\n",
            ),
            "wordwinnow show needs its last line to be",
        ),
        "doubled-id-line-in-the-cards": (
            None,
            FakeRunner(
                cards=f"{shows}{shows}".encode(),
            ),
            "wordwinnow show needs its last line to be",
        ),
        "different-ids": (
            None,
            FakeRunner(
                cards=f"wordwinnow show {OTHER_IDENTIFIER} shows this again.\n".encode(),
            ),
            f"wordwinnow show names the id {OTHER_IDENTIFIER}, and the table names {IDENTIFIER}",
        ),
    }


def _output_cases() -> dict[str, tuple[str | None, FakeRunner, str]]:
    shows = f"wordwinnow show {IDENTIFIER} shows this again.\n"

    return {
        "analyze-writes-to-standard-error": (
            None,
            FakeRunner(
                errors={
                    "analyze": b"foo\n",
                },
            ),
            "wordwinnow analyze wrote to standard error",
        ),
        "show-writes-to-standard-error": (
            None,
            FakeRunner(
                errors={
                    "show": b"foo\n",
                },
            ),
            "wordwinnow show wrote to standard error",
        ),
        "analyze-is-not-utf-8": (
            None,
            FakeRunner(
                table=b"\xff\n" + shows.encode(),
            ),
            "wordwinnow analyze printed bytes that are not UTF-8",
        ),
        "show-is-not-utf-8": (
            None,
            FakeRunner(
                cards=b"\xff\n" + shows.encode(),
            ),
            "wordwinnow show printed bytes that are not UTF-8",
        ),
        "backtick-fence-in-the-table": (
            None,
            FakeRunner(
                table=f"foo ``` bar\n{shows}".encode(),
            ),
            "wordwinnow analyze printed a line that holds a code fence",
        ),
        "tilde-fence-in-the-table": (
            None,
            FakeRunner(
                table=f"~~~\n{shows}".encode(),
            ),
            "wordwinnow analyze printed a line that holds a code fence",
        ),
        "backtick-fence-in-the-cards": (
            None,
            FakeRunner(
                cards=f"```text\n{shows}".encode(),
            ),
            "wordwinnow show printed a line that holds a code fence",
        ),
        "tilde-fence-in-the-cards": (
            None,
            FakeRunner(
                cards=f"foo ~~~\n{shows}".encode(),
            ),
            "wordwinnow show printed a line that holds a code fence",
        ),
    }


def _step_cases() -> dict[str, tuple[str | None, FakeRunner, str]]:
    cases: dict[str, tuple[str | None, FakeRunner, str]] = {}

    for (
        step,
        name,
    ) in _STEP_NAMES.items():
        cases[f"{step}-exits-non-zero"] = (
            None,
            FakeRunner(
                failures=frozenset(
                    (step,),
                ),
                errors={
                    step: b"foo\nbar\n",
                },
            ),
            f"{name} exited with status 1: bar",
        )

        cases[f"{step}-times-out"] = (
            None,
            FakeRunner(
                timeouts=frozenset(
                    (step,),
                ),
            ),
            f"{name} did not finish in",
        )

    cases["another-version"] = (
        None,
        FakeRunner(
            version=b"wordwinnow 9.9.9\n",
        ),
        "wordwinnow --version reports 'wordwinnow 9.9.9', and pyproject.toml's version needs 'wordwinnow 0.0.0'",
    )

    return cases


@final
class TestTheReadme:
    def test_the_install_line_and_the_third_command_are_found_when_each_occurs_once(
        self,
        *,
        tmp_path: Path,
    ) -> None:
        (tmp_path / "foo").mkdir()

        (tmp_path / STORY).write_text(
            data="foo\n",
            encoding="utf-8",
        )

        commands = read_commands(
            readme=readme(),
            version=VERSION,
            root=tmp_path,
        )

        assert commands.install == (
            "uv",
            "tool",
            "install",
            "--python",
            "3.14",
            "https://example.com/foo.whl",
        )

        assert commands.analyze_line == ANALYZE_LINE

        assert commands.analyze_arguments == (
            "-",
            "--level",
            "foo",
            "--no-dictionary",
        )

        assert commands.story == tmp_path / STORY

    @mark.parametrize(
        argnames=(
            "text",
            "runner",
            "message",
        ),
        argvalues=_scenarios(
            prefix="readme",
            cases=_readme_cases(),
        ),
    )
    def test_each_other_readme_is_refused_with_its_own_message(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
        text: str,
        runner: FakeRunner,
        message: str,
    ) -> None:
        _refused(
            _attempt(
                tmp_path=tmp_path,
                capsys=capsys,
                runner=runner,
                text=text,
            ),
            message,
        )

        assert runner.calls == []


@final
class TestTheId:
    def test_the_id_is_read_from_the_last_line_of_each_output(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        assert attempt.status == 0

        show = attempt.runner.calls[-1]

        assert show.step == "show"

        assert show.arguments[1:] == (
            "show",
            IDENTIFIER,
            "--detail",
        )

    @mark.parametrize(
        argnames=(
            "text",
            "runner",
            "message",
        ),
        argvalues=_scenarios(
            prefix="id",
            cases=_id_cases(),
        ),
    )
    def test_each_unreadable_id_is_refused(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
        text: str | None,
        runner: FakeRunner,
        message: str,
    ) -> None:
        _refused(
            _attempt(
                tmp_path=tmp_path,
                capsys=capsys,
                runner=runner,
                text=text,
            ),
            message,
        )


@final
class TestTheOutputs:
    @mark.parametrize(
        argnames=(
            "text",
            "runner",
            "message",
        ),
        argvalues=_scenarios(
            prefix="output",
            cases=_output_cases(),
        ),
    )
    def test_each_unusable_output_is_refused(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
        text: str | None,
        runner: FakeRunner,
        message: str,
    ) -> None:
        _refused(
            _attempt(
                tmp_path=tmp_path,
                capsys=capsys,
                runner=runner,
                text=text,
            ),
            message,
        )

    def test_standard_error_of_the_install_and_the_setup_is_not_a_failure(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(
                errors={
                    "install": b"foo\n",
                    "setup": b"foo\n",
                },
            ),
        )

        assert attempt.status == 0


@final
class TestTheSteps:
    @mark.parametrize(
        argnames=(
            "text",
            "runner",
            "message",
        ),
        argvalues=_scenarios(
            prefix="step",
            cases=_step_cases(),
        ),
    )
    def test_a_failed_step_is_refused_and_named(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
        text: str | None,
        runner: FakeRunner,
        message: str,
    ) -> None:
        _refused(
            _attempt(
                tmp_path=tmp_path,
                capsys=capsys,
                runner=runner,
                text=text,
            ),
            message,
        )

    def test_a_failed_step_with_nothing_on_standard_error_ends_at_its_status(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(
                failures=frozenset(
                    ("build",),
                ),
            ),
        )

        assert attempt.err == "uv build --wheel exited with status 1\n"

    def test_the_last_line_of_a_failed_steps_standard_error_loses_its_indent(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(
                failures=frozenset(
                    ("build",),
                ),
                errors={
                    "build": b"foo\n  bar  \n",
                },
            ),
        )

        assert attempt.err == "uv build --wheel exited with status 1: bar\n"

    def test_the_steps_run_in_the_order_the_readme_gives(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        assert tuple(call.step for call in attempt.runner.calls) == (
            "cache",
            "build",
            "install",
            "version",
            "setup",
            "analyze",
            "show",
        )

        install = attempt.runner.calls[2].arguments

        assert install[1:-1] == (
            "tool",
            "install",
            "--python",
            "3.14",
        )

        assert install[-1].endswith(
            f"/{_WHEEL_NAME}",
        )

        analyze = attempt.runner.calls[5]

        assert analyze.arguments[1:] == (
            "analyze",
            "-",
            "--level",
            "foo",
            "--no-dictionary",
        )

        assert analyze.standard_input == attempt.root / STORY

    def test_a_given_wheel_is_installed_as_it_is_and_nothing_is_built(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        wheel = tmp_path / "given-0.0.0-py3-none-any.whl"

        wheel.write_bytes(
            data=b"foo",
        )

        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
            arguments=(
                "--wheel",
                str(
                    object=wheel,
                ),
            ),
        )

        assert attempt.status == 0

        assert "build" not in [call.step for call in attempt.runner.calls]

        install = attempt.runner.calls[1]

        assert install.step == "install"

        assert install.arguments[-1] == str(
            object=wheel,
        )

        assert attempt.out.splitlines()[1] == f"{_WHEEL_DIGEST}  {wheel.name}"

    def test_a_wheel_that_is_no_file_is_refused(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        _refused(
            _attempt(
                tmp_path=tmp_path,
                capsys=capsys,
                runner=FakeRunner(),
                arguments=(
                    "--wheel",
                    str(
                        object=tmp_path / "nonexistent.whl",
                    ),
                ),
            ),
            "and --wheel needs a wheel",
        )

    @mark.parametrize(
        argnames="arguments",
        argvalues=(
            ("--foo",),
            ("--wheel",),
            ("--output",),
            ("foo",),
        ),
    )
    def test_a_command_line_that_is_no_option_is_refused_with_the_usage(
        self,
        *,
        arguments: tuple[str, ...],
        capsys: CaptureFixture[str],
    ) -> None:
        status = main(
            arguments=arguments,
            runner=FakeRunner(),
        )

        assert status == 1

        assert capsys.readouterr().err == (
            "usage: python3 release/example_report.py [--wheel PATH] [--output PATH]\n"
        )


@final
class TestNothingIsWrittenOnFailure:
    @mark.parametrize(
        argnames=(
            "text",
            "runner",
            "message",
        ),
        argvalues=(
            *_scenarios(
                prefix="readme",
                cases=_readme_cases(),
            ),
            *_scenarios(
                prefix="id",
                cases=_id_cases(),
            ),
            *_scenarios(
                prefix="output",
                cases=_output_cases(),
            ),
            *_scenarios(
                prefix="step",
                cases=_step_cases(),
            ),
        ),
    )
    def test_an_existing_output_is_unchanged_and_no_temporary_file_is_left(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
        text: str | None,
        runner: FakeRunner,
        message: str,
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=runner,
            text=text,
        )

        assert attempt.status == 1

        assert attempt.output.read_bytes() == _EXISTING

        assert (
            _names(
                attempt.output.parent,
            )
            == _JUST_THE_OUTPUT
        )

        assert message in attempt.err

    def test_an_output_that_is_a_folder_is_refused_and_leaves_no_temporary_file(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        attempt.output.unlink()

        attempt.output.mkdir()

        status = main(
            arguments=(
                "--output",
                str(
                    object=attempt.output,
                ),
            ),
            root=attempt.root,
            parent_environment=_parent(
                tmp_path / "programs",
            ),
            runner=FakeRunner(),
        )

        assert status == 1

        assert "could not be written" in capsys.readouterr().err

        assert (
            _names(
                attempt.output.parent,
            )
            == _JUST_THE_OUTPUT
        )

        assert not any(
            attempt.output.iterdir(),
        )

    def test_an_output_in_a_missing_folder_is_refused_before_any_step_runs(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        assert attempt.status == 0

        folder = attempt.output.parent

        attempt.output.unlink()

        folder.rmdir()

        runner = FakeRunner()

        status = main(
            arguments=(
                "--output",
                str(
                    object=attempt.output,
                ),
            ),
            root=attempt.root,
            parent_environment=_parent(
                tmp_path / "programs",
            ),
            runner=runner,
        )

        assert status == 1

        assert f"{folder} is not a folder" in capsys.readouterr().err

        assert runner.calls == []

        assert not folder.exists()


@final
class TestTheComposition:
    def test_each_text_fence_holds_its_output_with_only_the_spaces_at_line_ends_removed(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        assert attempt.status == 0

        fences = findall(
            pattern=r"```(\w+)\n(.*?)```\n",
            string=attempt.output.read_text(
                encoding="utf-8",
            ),
            flags=DOTALL,
        )

        assert fences == [
            (
                "sh",
                f"{ANALYZE_LINE}\n",
            ),
            (
                "text",
                TABLE_STRIPPED,
            ),
            (
                "sh",
                f"wordwinnow show {IDENTIFIER} --detail\n",
            ),
            (
                "text",
                CARDS_STRIPPED,
            ),
        ]

    def test_the_program_prints_the_path_written_and_the_digest_of_the_wheel(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        assert attempt.out == f"{attempt.output}\n{_WHEEL_DIGEST}  {_WHEEL_NAME}\n"

        assert attempt.err == ""

    def test_the_links_name_the_tag_of_the_version(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        text = attempt.output.read_text(
            encoding="utf-8",
        )

        links = findall(
            pattern=r"\]\(([^)]*)\)",
            string=text,
        )

        assert (
            len(
                links,
            )
            == 3
        )

        assert all(
            link.startswith(
                f"https://github.com/wordbench/wordwinnow/blob/v{VERSION}/",
            )
            for link in links
        )

    def test_the_opening_names_the_version_and_claims_no_whole_analysis(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        text = attempt.output.read_text(
            encoding="utf-8",
        )

        framing = text.replace(
            TABLE_STRIPPED,
            "",
        ).replace(
            CARDS_STRIPPED,
            "",
        )

        assert text.startswith(
            "# An example report\n\nEvery output below was printed by Wordwinnow 0.0.0.\n",
        )

        flowing = " ".join(
            framing.split(),
        )

        assert (
            "The id names an analysis stored in the new home the commands ran in, which was removed afterwards, so "
            "`wordwinnow show` finds it nowhere."
        ) in flowing

        assert "The cards below are from the same analysis, shown with `--detail`." in flowing

        assert all(
            word not in framing.lower()
            for word in (
                "whole",
                "entire",
                "complete",
                "connects",
            )
        )

        rendered = sub(
            pattern=r"\[([^\]]*)\]\([^)]*\)",
            repl=r"\1",
            string=framing,
        )

        assert all(
            len(
                line,
            )
            <= 78
            for line in rendered.splitlines()
            if not line.startswith(
                (
                    "```",
                    "curl ",
                    "wordwinnow ",
                ),
            )
        )


@final
class TestTheEnvironment:
    def test_each_step_receives_the_variables_of_the_program_and_no_other(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        assert attempt.status == 0

        programs = tmp_path / "programs"

        for call in attempt.runner.calls:
            if call.step == "cache":
                assert call.environment == _parent(
                    programs,
                )

                continue

            environment = call.environment

            assert sorted(
                environment,
            ) == [
                "HOME",
                "LC_ALL",
                "PATH",
                "UV_CACHE_DIR",
                "UV_TOOL_BIN_DIR",
                "UV_TOOL_DIR",
            ], call.step

            assert environment["LC_ALL"] == "C.UTF-8"

            assert environment["UV_CACHE_DIR"] == _CACHE

            tool_bin = environment["UV_TOOL_BIN_DIR"]

            assert environment["PATH"] == f"{tool_bin}:{programs}:{_SYSTEM_PATH}"

            scratch = Path(
                environment["HOME"],
            ).parent

            assert (
                Path(
                    tool_bin,
                ).parent
                == scratch
            )

            assert (
                Path(
                    environment["UV_TOOL_DIR"],
                ).parent
                == scratch
            )

    def test_the_temporary_folder_is_removed_after_a_success_and_after_a_failure(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        succeeded = _attempt(
            tmp_path=tmp_path / "success",
            capsys=capsys,
            runner=FakeRunner(),
        )

        failed = _attempt(
            tmp_path=tmp_path / "failure",
            capsys=capsys,
            runner=FakeRunner(
                failures=frozenset(
                    ("analyze",),
                ),
            ),
        )

        assert succeeded.status == 0

        assert failed.status == 1

        for attempt in (
            succeeded,
            failed,
        ):
            home = Path(
                attempt.runner.calls[-1].environment["HOME"],
            )

            assert not home.parent.exists()


@final
class TestTheRoundTrip:
    def test_a_report_the_program_composes_passes_the_checks_of_the_gate(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        assert (
            check_report(
                text=attempt.output.read_text(
                    encoding="utf-8",
                ),
                version=VERSION,
                command_line=ANALYZE_LINE,
            )
            == ()
        )

    def test_a_report_with_a_planted_break_fails_them(
        self,
        *,
        tmp_path: Path,
        capsys: CaptureFixture[str],
    ) -> None:
        attempt = _attempt(
            tmp_path=tmp_path,
            capsys=capsys,
            runner=FakeRunner(),
        )

        text = attempt.output.read_text(
            encoding="utf-8",
        ).replace(
            ANALYZE_LINE,
            ANALYZE_LINE.replace(
                "--level",
                "--levels",
            ),
        )

        assert check_report(
            text=text,
            version=VERSION,
            command_line=ANALYZE_LINE,
        ) == ("the first sh fence is not the README's third command",)

    def test_a_report_error_keeps_the_messages_it_is_given_as_a_tuple(
        self,
    ) -> None:
        assert ReportError(
            messages=(
                "foo",
                "bar",
            ),
        ).messages == (
            "foo",
            "bar",
        )
