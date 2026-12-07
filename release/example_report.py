#!/usr/bin/env python3
"""
Writes the example report: the output of the README's third command, then the
cards of the same analysis, as the release's wheel prints them.

    python3 release/example_report.py [--wheel PATH] [--output PATH]

It builds the wheel from the checkout with `uv build --wheel`, or takes the
one `--wheel` names, and installs it with the README's install line into a new
home, as a learner does.

It then runs `wordwinnow setup`, the README's third command with the story of
the checkout on standard input, and `wordwinnow show` with `--detail` for the
analysis the table names.

The only change to what those commands print is that each line loses the
spaces at its end.

`--output` names the file, `docs/example-report.md` under the repository's
root when it is left out.

The file is written whole or not at all: on any failure it is left as it was,
one line on standard error names each failure, and the status is 1.

On success it prints the path written and the wheel's SHA-256, as `sha256sum`
prints it.

The commands reach the network, for the packages and for the data that
`wordwinnow setup` downloads, and `make example-report` runs this program.

Run it on the prepared release-candidate tree, once the version and the
README's release changes are set and before the version commit is made, so
that the commit then carries the file with them.

Between releases, the file it writes would name the last release's version for
code that is not that release.
"""

import sys
from collections.abc import (
    Mapping,
    Sequence,
)
from dataclasses import (
    dataclass,
)
from hashlib import (
    sha256,
)
from os import (
    environ,
)
from pathlib import (
    Path,
)
from re import (
    compile as compile_pattern,
)
from shlex import (
    split,
)
from shutil import (
    which,
)
from subprocess import (
    DEVNULL,
    CompletedProcess,
    TimeoutExpired,
    run,
)
from tempfile import (
    NamedTemporaryFile,
    TemporaryDirectory,
)
from textwrap import (
    wrap,
)
from tomllib import (
    TOMLDecodeError,
    loads,
)
from types import (
    MappingProxyType,
)
from typing import (
    Final,
    Protocol,
    final,
)

_ROOT: Final = Path(
    __file__,
).parents[1]

_SYSTEM_PATH: Final = "/usr/bin:/bin:/usr/sbin:/sbin"

# NOTE:
# The longest a command may take: the install and `setup` download packages and data, and the analysis of a whole
# story is the slowest command a learner meets, so a quarter of an hour is far past each and still ends a hung run.
_SLOW_SECONDS: Final = 900

_QUICK_SECONDS: Final = 60

_REPOSITORY: Final = "https://github.com/wordbench/wordwinnow"

_PROSE_WIDTH: Final = 78

_URL: Final = compile_pattern(
    pattern=r"https://raw\.githubusercontent\.com/wordbench/wordwinnow/(?P<tag>[^/\s]+)/(?P<path>\S+)",
)

_UUID: Final = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"

_SHOWS_AGAIN: Final = compile_pattern(
    pattern=rf"wordwinnow show (?P<identifier>{_UUID}) shows this again\.",
)

_SHOW_DETAIL: Final = compile_pattern(
    pattern=rf"wordwinnow show (?P<identifier>{_UUID}) --detail",
)

_LINK: Final = compile_pattern(
    pattern=r"\]\(([^)\s]*)\)",
)

_USAGE: Final = "usage: python3 release/example_report.py [--wheel PATH] [--output PATH]"


@final
class ReportError(
    Exception,
):
    """
    Raised when the report cannot be written, with one line for each failure.
    """

    # NOTE:
    # `messages` is a tuple rather than the broader `Sequence` a parameter would take, because the error keeps the
    # value and hands it back as a tuple, and only a tuple parameter keeps it one without a conversion.
    def __init__(
        self,
        *,
        messages: tuple[str, ...],
    ) -> None:
        super().__init__(
            *messages,
        )

        self.messages: Final = messages


class Runner(
    Protocol,
):
    """
    Runs one command and returns what it printed, as `run_process` does.
    """

    def __call__(
        self,
        *,
        arguments: Sequence[str],
        environment: Mapping[str, str],
        working_directory: Path,
        standard_input: Path | None,
        timeout_seconds: int,
    ) -> CompletedProcess[bytes]: ...


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
@final
class Commands:
    """
    The README's commands as the report runs them: the install line split as a
    shell splits it, the third command as the README writes it, the arguments
    it gives `wordwinnow analyze`, and the story it reads, a file of the
    checkout.
    """

    install: tuple[str, ...]

    analyze_line: str

    analyze_arguments: tuple[str, ...]

    story: Path


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
@final
class Report:
    """
    The Markdown of the report, the SHA-256 of the wheel it came from, and the
    wheel's file name.
    """

    text: str

    digest: str

    wheel_name: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
@final
class Options:
    """
    What the command line asks for: the wheel to install, when it names one,
    and the file to write, when it names one.
    """

    wheel: Path | None

    output: Path | None


def run_process(
    *,
    arguments: Sequence[str],
    environment: Mapping[str, str],
    working_directory: Path,
    standard_input: Path | None,
    timeout_seconds: int,
) -> CompletedProcess[bytes]:
    """
    Run one command with exactly `environment`, reading `standard_input` when
    it names a file and nothing otherwise, and wait at most `timeout_seconds`.
    """

    if standard_input is None:
        return run(
            args=arguments,
            stdin=DEVNULL,
            capture_output=True,
            cwd=working_directory,
            timeout=timeout_seconds,
            check=False,
            env=environment,
        )

    with standard_input.open(
        mode="rb",
    ) as story:
        return run(
            args=arguments,
            stdin=story,
            capture_output=True,
            cwd=working_directory,
            timeout=timeout_seconds,
            check=False,
            env=environment,
        )


def _read(
    path: Path,
    /,
) -> str:
    try:
        return path.read_text(
            encoding="utf-8",
        )

    except (
        OSError,
        UnicodeDecodeError,
    ) as error:
        raise ReportError(
            messages=(f"{path} could not be read: {error}",),
        ) from error


def read_version(
    *,
    pyproject: str,
) -> str:
    """
    The version `pyproject.toml` declares.
    """

    try:
        version = loads(
            pyproject,
        )["project"]["version"]

    except (
        TOMLDecodeError,
        KeyError,
        TypeError,
    ) as error:
        raise ReportError(
            messages=(f"pyproject.toml does not declare a version: {error!r}",),
        ) from error

    if not isinstance(
        version,
        str,
    ):
        raise ReportError(
            messages=("pyproject.toml does not declare a version as a string",),
        )

    return version


def read_commands(
    *,
    readme: str,
    version: str,
    root: Path,
) -> Commands:
    """
    The README's install line and its third command, each of which must occur
    once, with the third command's URL naming the tag `v` and `version`, and a
    file of the checkout `root`.
    """

    lines = tuple(line.lstrip() for line in readme.splitlines())

    installs = tuple(
        line
        for line in lines
        if line.startswith(
            "uv tool install",
        )
    )

    if (
        len(
            installs,
        )
        != 1
    ):
        raise ReportError(
            messages=(
                f"the README needs exactly one line that begins `uv tool install`, and has {
                    len(
                        installs,
                    )
                }",
            ),
        )

    analyses = tuple(
        line
        for line in lines
        if line.startswith(
            "curl ",
        )
        and " | wordwinnow analyze " in line
    )

    if (
        len(
            analyses,
        )
        != 1
    ):
        raise ReportError(
            messages=(
                "the README needs exactly one line that begins `curl ` and holds ` | wordwinnow analyze `, and has "
                f"{
                    len(
                        analyses,
                    )
                }",
            ),
        )

    try:
        install = tuple(
            split(
                s=installs[0],
            ),
        )

        analysis = tuple(
            split(
                s=analyses[0],
            ),
        )

    except ValueError as error:
        raise ReportError(
            messages=(f"the README's install line or third command is not a shell command: {error}",),
        ) from error

    if (
        len(
            install,
        )
        < 4
    ):
        raise ReportError(
            messages=("the README's install line needs a source as its last argument",),
        )

    story = _story(
        analysis,
        version,
        root,
    )

    pipe = analysis.index(
        "|",
    )

    return Commands(
        install=install,
        analyze_line=analyses[0],
        analyze_arguments=analysis[pipe + 3 :],
        story=story,
    )


def _story(
    analysis: Sequence[str],
    version: str,
    root: Path,
    /,
) -> Path:
    pipe = analysis.index(
        "|",
    )

    urls = tuple(
        word
        for word in analysis[:pipe]
        if word.startswith(
            "https://",
        )
    )

    matched = (
        _URL.fullmatch(
            string=urls[0],
        )
        if len(
            urls,
        )
        == 1
        else None
    )

    if matched is None:
        raise ReportError(
            messages=(
                "the README's third command needs one URL of the form "
                "https://raw.githubusercontent.com/wordbench/wordwinnow/<tag>/<path>, and has "
                f"{
                    len(
                        urls,
                    )
                } that begin `https://`: {
                    ' '.join(
                        urls,
                    )
                }",
            ),
        )

    if matched["tag"] != f"v{version}":
        raise ReportError(
            messages=(
                f"the README's third command names the tag {matched['tag']}, and pyproject.toml's version needs "
                f"v{version}",
            ),
        )

    story = root / matched["path"]

    if (
        not story.resolve().is_relative_to(
            other=root.resolve(),
        )
        or not story.is_file()
    ):
        raise ReportError(
            messages=(f"the README's third command names {matched['path']}, which is not a file of the checkout",),
        )

    return story


def build_environment(
    *,
    tool_bin: Path,
    uv_folder: Path,
    home: Path,
    cache_dir: str,
    tool_dir: Path,
) -> MappingProxyType[str, str]:
    """
    The whole environment of every command that installs or runs the wheel:
    the variables below and no other, so that nothing of the caller's reaches
    it, `COLUMNS`, `TERM`, and the color variables included.
    """

    return MappingProxyType(
        mapping={
            "PATH": f"{tool_bin}:{uv_folder}:{_SYSTEM_PATH}",
            "HOME": str(
                object=home,
            ),
            "UV_CACHE_DIR": cache_dir,
            "UV_TOOL_DIR": str(
                object=tool_dir,
            ),
            "UV_TOOL_BIN_DIR": str(
                object=tool_bin,
            ),
            "LC_ALL": "C.UTF-8",
        },
    )


def _step(
    *,
    name: str,
    runner: Runner,
    arguments: Sequence[str],
    environment: Mapping[str, str],
    working_directory: Path,
    standard_input: Path | None,
    timeout_seconds: int,
) -> CompletedProcess[bytes]:
    try:
        completed = runner(
            arguments=arguments,
            environment=environment,
            working_directory=working_directory,
            standard_input=standard_input,
            timeout_seconds=timeout_seconds,
        )

    except TimeoutExpired as error:
        raise ReportError(
            messages=(f"{name} did not finish in {timeout_seconds} seconds",),
        ) from error

    except OSError as error:
        raise ReportError(
            messages=(f"{name} could not start: {error}",),
        ) from error

    if completed.returncode != 0:
        printed = completed.stderr.decode(
            encoding="utf-8",
            errors="replace",
        ).strip()

        last = printed.splitlines()[-1].strip() if printed else ""

        detail = f": {last}" if last else ""

        raise ReportError(
            messages=(f"{name} exited with status {completed.returncode}{detail}",),
        )

    return completed


def _printed(
    name: str,
    completed: CompletedProcess[bytes],
    /,
) -> str:
    """
    What `analyze` or `show` printed, without the spaces at the ends of its
    lines, or the refusal of it.
    """

    problems: list[str] = []

    if completed.stderr:
        problems.append(
            f"{name} wrote to standard error",
        )

    try:
        text = completed.stdout.decode(
            encoding="utf-8",
            errors="strict",
        )

    except UnicodeDecodeError:
        raise ReportError(
            messages=(
                *problems,
                f"{name} printed bytes that are not UTF-8",
            ),
        ) from None

    # WARN:
    # Only U+0020 is taken off, as `str.rstrip(" ")` does: a bare `rstrip()` would also take a tab, a no-break space,
    # or a carriage return, which are characters of the output, and nothing but the spaces at the ends of lines may
    # change.
    stripped = "\n".join(
        line.rstrip(
            " ",
        )
        for line in text.split(
            sep="\n",
        )
    )

    if any(
        "```" in line or "~~~" in line
        for line in stripped.split(
            sep="\n",
        )
    ):
        problems.append(
            f"{name} printed a line that holds a code fence, which would end the report's own fence",
        )

    if problems:
        raise ReportError(
            messages=(*problems,),
        )

    return stripped


def _identifier(
    name: str,
    text: str,
    /,
) -> str:
    lines = text.split(
        sep="\n",
    )

    matched = _SHOWS_AGAIN.fullmatch(
        string=lines[-2]
        if len(
            lines,
        )
        > 1
        else "",
    )

    count = sum(
        1
        for line in lines
        if _SHOWS_AGAIN.fullmatch(
            string=line,
        )
    )

    if lines[-1] != "" or matched is None or count != 1:
        raise ReportError(
            messages=(
                f"{name} needs its last line to be `wordwinnow show ID shows this again.`, with a lowercase UUID as "
                f"ID, and that line once, and has it {count} times",
            ),
        )

    return matched["identifier"]


def compose(
    *,
    version: str,
    command_line: str,
    table: str,
    identifier: str,
    cards: str,
) -> str:
    """
    The Markdown of the report: its opening, the README's third command and
    its output, a sentence, and `wordwinnow show` with `--detail` and its
    output, each output whole.
    """

    base = f"{_REPOSITORY}/blob/v{version}"

    paragraphs = (
        f"Every output below was printed by Wordwinnow {version}.",
        "The file holds the output, unedited, of the README's third command, then that of `wordwinnow show` with "
        "`--detail` for the same analysis.",
        "Both list the same first words of the FOCUS tier, as their last lines say, so the analysis holds more than "
        "the file shows.",
        "Both were written by `make example-report` from the release's wheel, in a new home after "
        "`wordwinnow setup`, at 80 columns, with nothing changed but the spaces at the ends of lines.",
        "The meanings are WordNet's, and the dictionary was not asked, as the command's `--no-dictionary` says.",
        "The id names an analysis stored in the new home the commands ran in, which was removed afterwards, so "
        "`wordwinnow show` finds it nowhere.",
        f"The animation [demo.gif]({base}/docs/images/demo.gif) shows the first three rows and the first two cards "
        "of the same list, for the same story and learner, with the story read from a file.",
        f"The sources' terms are in [NOTICE]({base}/NOTICE) and "
        f"[data/reference/ATTRIBUTION.md]({base}/data/reference/ATTRIBUTION.md).",
    )

    opening = "\n\n".join(
        "\n".join(
            wrap(
                text=paragraph,
                width=_PROSE_WIDTH,
                break_long_words=False,
                break_on_hyphens=False,
            ),
        )
        for paragraph in paragraphs
    )

    return (
        f"# An example report\n\n{opening}\n\n"
        f"```sh\n{command_line}\n```\n\n"
        f"```text\n{table}```\n\n"
        "The cards below are from the same analysis, shown with `--detail`.\n\n"
        f"```sh\nwordwinnow show {identifier} --detail\n```\n\n"
        f"```text\n{cards}```\n"
    )


def check_report(
    *,
    text: str,
    version: str,
    command_line: str,
) -> tuple[str, ...]:
    """
    One line for each way the report `text` departs from what `compose` writes
    for `version` and the README's third command, `command_line`, and none for
    a report that holds to it.
    """

    problems: list[str] = []

    lines = text.split(
        sep="\n",
    )

    languages: list[str] = []

    bodies: list[list[str]] = []

    opening: list[str] = []

    inside = False

    for line in lines:
        if line.startswith(
            "```",
        ):
            if inside:
                inside = False

            else:
                inside = True

                languages.append(
                    line.removeprefix(
                        "```",
                    ),
                )

                bodies.append(
                    [],
                )

        elif inside:
            bodies[-1].append(
                line,
            )

        elif not languages:
            opening.append(
                line,
            )

    if inside:
        problems.append(
            "a code fence is never closed",
        )

    if languages != [
        "sh",
        "text",
        "sh",
        "text",
    ]:
        problems.append(
            f"the fences come in the order {languages}, and need sh, text, sh, text",
        )

        return tuple(
            problems,
        )

    if f"Wordwinnow {version}" not in "\n".join(
        opening,
    ):
        problems.append(
            f"the opening does not name Wordwinnow {version}, the version of pyproject.toml",
        )

    if bodies[0] != [
        command_line,
    ]:
        problems.append(
            "the first sh fence is not the README's third command",
        )

    tag = _URL.search(
        string=command_line,
    )

    if tag is None or tag["tag"] != f"v{version}":
        problems.append(
            f"the README's third command does not name the tag v{version}",
        )

    detail = _SHOW_DETAIL.fullmatch(
        string=bodies[2][0]
        if len(
            bodies[2],
        )
        == 1
        else "",
    )

    if detail is None:
        problems.append(
            "the second sh fence is not `wordwinnow show ID --detail` with a lowercase UUID as ID",
        )

    else:
        for position in (
            1,
            3,
        ):
            last = _SHOWS_AGAIN.fullmatch(
                string=bodies[position][-1] if bodies[position] else "",
            )

            if last is None or last["identifier"] != detail["identifier"]:
                problems.append(
                    f"the last line of fence {position + 1} does not name the id of the second sh fence",
                )

    for link in _LINK.findall(
        string=text,
    ):
        if not link.startswith(
            "https://",
        ):
            problems.append(
                f"the link {link} is not absolute",
            )

        elif link.startswith(
            f"{_REPOSITORY}/",
        ) and not link.startswith(
            f"{_REPOSITORY}/blob/v{version}/",
        ):
            problems.append(
                f"the link {link} does not name the tag v{version}",
            )

    return tuple(
        problems,
    )


def check_absent_report(
    *,
    readme: str,
    index: str,
) -> tuple[str, ...]:
    """
    One line for each of the README and the documentation index, `index`, that
    names `example-report.md`, for a repository that holds no such file, and
    none for a pair that does not.
    """

    return tuple(
        f"{name} names example-report.md, and docs/example-report.md is absent"
        for (
            name,
            text,
        ) in (
            (
                "the README",
                readme,
            ),
            (
                "docs/README.md",
                index,
            ),
        )
        if "example-report.md" in text
    )


def generate(
    *,
    root: Path,
    wheel: Path | None,
    uv: Path,
    parent_environment: Mapping[str, str],
    runner: Runner,
) -> Report:
    """
    Install the wheel as the README says, run the README's commands, and
    return the report they make.
    """

    version = read_version(
        pyproject=_read(
            root / "pyproject.toml",
        ),
    )

    commands = read_commands(
        readme=_read(
            root / "README.md",
        ),
        version=version,
        root=root,
    )

    cache_dir = (
        _step(
            name="uv cache dir",
            runner=runner,
            arguments=(
                str(
                    object=uv,
                ),
                "cache",
                "dir",
            ),
            environment=parent_environment,
            working_directory=root,
            standard_input=None,
            timeout_seconds=_QUICK_SECONDS,
        )
        .stdout.decode(
            encoding="utf-8",
            errors="replace",
        )
        .strip()
    )

    if not cache_dir:
        raise ReportError(
            messages=("uv cache dir printed nothing",),
        )

    with TemporaryDirectory(
        prefix="example-report-",
    ) as folder:
        scratch = Path(
            folder,
        )

        home = scratch / "home"

        tool_dir = scratch / "tools"

        tool_bin = scratch / "bin"

        wheels = scratch / "wheels"

        empty = scratch / "empty"

        for directory in (
            home,
            tool_dir,
            tool_bin,
            wheels,
            empty,
        ):
            directory.mkdir()

        environment = build_environment(
            tool_bin=tool_bin,
            uv_folder=uv.parent,
            home=home,
            cache_dir=cache_dir,
            tool_dir=tool_dir,
        )

        if wheel is None:
            _step(
                name="uv build --wheel",
                runner=runner,
                arguments=(
                    str(
                        object=uv,
                    ),
                    "build",
                    "--wheel",
                    "--out-dir",
                    str(
                        object=wheels,
                    ),
                ),
                environment=environment,
                working_directory=root,
                standard_input=None,
                timeout_seconds=_SLOW_SECONDS,
            )

            built = tuple(
                wheels.glob(
                    pattern="*.whl",
                ),
            )

            if (
                len(
                    built,
                )
                != 1
            ):
                raise ReportError(
                    messages=(
                        f"uv build --wheel made {
                            len(
                                built,
                            )
                        } wheels, and the report needs one",
                    ),
                )

            (installed,) = built

        else:
            installed = wheel.absolute()

            if not installed.is_file():
                raise ReportError(
                    messages=(f"{installed} is not a file, and --wheel needs a wheel",),
                )

        digest = sha256(
            data=installed.read_bytes(),
        ).hexdigest()

        _step(
            name="uv tool install",
            runner=runner,
            arguments=(
                str(
                    object=uv,
                ),
                *commands.install[1:-1],
                str(
                    object=installed,
                ),
            ),
            environment=environment,
            working_directory=empty,
            standard_input=None,
            timeout_seconds=_SLOW_SECONDS,
        )

        command = str(
            object=tool_bin / "wordwinnow",
        )

        reported = (
            _step(
                name="wordwinnow --version",
                runner=runner,
                arguments=(
                    command,
                    "--version",
                ),
                environment=environment,
                working_directory=empty,
                standard_input=None,
                timeout_seconds=_QUICK_SECONDS,
            )
            .stdout.decode(
                encoding="utf-8",
                errors="replace",
            )
            .strip()
        )

        if reported != f"wordwinnow {version}":
            raise ReportError(
                messages=(
                    f"wordwinnow --version reports {reported!r}, and pyproject.toml's version needs "
                    f"'wordwinnow {version}'",
                ),
            )

        _step(
            name="wordwinnow setup",
            runner=runner,
            arguments=(
                command,
                "setup",
            ),
            environment=environment,
            working_directory=empty,
            standard_input=None,
            timeout_seconds=_SLOW_SECONDS,
        )

        table = _printed(
            "wordwinnow analyze",
            _step(
                name="wordwinnow analyze",
                runner=runner,
                arguments=(
                    command,
                    "analyze",
                    *commands.analyze_arguments,
                ),
                environment=environment,
                working_directory=empty,
                standard_input=commands.story,
                timeout_seconds=_SLOW_SECONDS,
            ),
        )

        identifier = _identifier(
            "wordwinnow analyze",
            table,
        )

        cards = _printed(
            "wordwinnow show",
            _step(
                name="wordwinnow show",
                runner=runner,
                arguments=(
                    command,
                    "show",
                    identifier,
                    "--detail",
                ),
                environment=environment,
                working_directory=empty,
                standard_input=None,
                timeout_seconds=_SLOW_SECONDS,
            ),
        )

    cards_identifier = _identifier(
        "wordwinnow show",
        cards,
    )

    if cards_identifier != identifier:
        raise ReportError(
            messages=(f"wordwinnow show names the id {cards_identifier}, and the table names {identifier}",),
        )

    return Report(
        text=compose(
            version=version,
            command_line=commands.analyze_line,
            table=table,
            identifier=identifier,
            cards=cards,
        ),
        digest=digest,
        wheel_name=installed.name,
    )


def write_atomically(
    *,
    output: Path,
    text: str,
) -> None:
    """
    Replace `output` with `text` in one step: the text goes to a temporary
    file in the same folder first, which a failure removes, so the file is
    either as it was or whole.
    """

    temporary: Path | None = None

    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=f".{output.name}.",
            dir=output.parent,
            delete=False,
        ) as handle:
            temporary = Path(
                handle.name,
            )

            handle.write(
                text,
            )

        temporary.chmod(
            mode=0o644,
        )

        temporary.replace(
            target=output,
        )

    except OSError as error:
        if temporary is not None:
            temporary.unlink(
                missing_ok=True,
            )

        raise ReportError(
            messages=(f"{output} could not be written: {error}",),
        ) from error


def _options(
    arguments: Sequence[str],
    /,
) -> Options:
    wheel: Path | None = None

    output: Path | None = None

    remaining = list(
        arguments,
    )

    while remaining:
        flag = remaining.pop(
            0,
        )

        if (
            flag
            not in {
                "--wheel",
                "--output",
            }
            or not remaining
        ):
            raise ReportError(
                messages=(_USAGE,),
            )

        value = Path(
            remaining.pop(
                0,
            ),
        )

        if flag == "--wheel":
            wheel = value

        else:
            output = value

    return Options(
        wheel=wheel,
        output=output,
    )


def main(
    *,
    arguments: Sequence[str],
    root: Path = _ROOT,
    parent_environment: Mapping[str, str] = environ,
    runner: Runner = run_process,
) -> int:
    """
    Write the report and print where and from which wheel, and return the
    status the program ends with: 0, or 1 after one line on standard error for
    each failure.
    """

    try:
        options = _options(
            arguments,
        )

        output = options.output or root / "docs" / "example-report.md"

        if not output.parent.is_dir():
            raise ReportError(
                messages=(f"{output.parent} is not a folder, and the report is written into it",),
            )

        found = which(
            cmd="uv",
            path=parent_environment.get(
                "PATH",
            ),
        )

        if found is None:
            raise ReportError(
                messages=("uv is needed on PATH",),
            )

        report = generate(
            root=root,
            wheel=options.wheel,
            uv=Path(
                found,
            ),
            parent_environment=parent_environment,
            runner=runner,
        )

        write_atomically(
            output=output,
            text=report.text,
        )

    except ReportError as error:
        for message in error.messages:
            print(
                message,
                file=sys.stderr,
            )

        return 1

    print(
        output,
    )

    print(
        f"{report.digest}  {report.wheel_name}",
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main(
            arguments=sys.argv[1:],
        ),
    )
