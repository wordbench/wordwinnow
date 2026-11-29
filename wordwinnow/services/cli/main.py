"""
The `wordwinnow` command.

`setup`, `analyze`, `show`, `list`, and `doctor` are the learner's commands;
`stats`, `admin`, `db`, `serve`, `work`, `ml`, and `bench` are the operator's.

Every command reads the settings once, configures the process, and calls into
a module that a test can call without a terminal.
"""

from asyncio import (
    run,
)
from collections.abc import (
    Sequence,
)
from datetime import (
    UTC,
    datetime,
)
from enum import (
    auto,
)
from pathlib import (
    Path,
)
from sys import (
    stderr,
    stdin,
)
from types import (
    MappingProxyType,
)
from typing import (
    Annotated,
    Final,
)

from pydantic import (
    ValidationError,
)
from rich.console import (
    Console,
)
from rich.text import (
    Text,
)
from rich.theme import (
    Theme,
)
from typer import (
    Argument,
    BadParameter,
    Exit,
    Option,
    Typer,
)

from wordwinnow.application.errors import (
    AnalysisNotFoundError,
    AnalysisNotPublishedError,
    FactStoreUnavailableError,
    LevelModelUnusableError,
    LinguisticResourcesMissingError,
    MessagingUnavailableError,
    SourceNotConfiguredError,
    SourceRejectedError,
    SourceUnavailableError,
)
from wordwinnow.domain.analysis import (
    Analysis,
    AnalysisStatus,
)
from wordwinnow.domain.cefr import (
    CefrLevel,
)
from wordwinnow.domain.dictionary import (
    LookupOutcome,
)
from wordwinnow.domain.document import (
    InvalidDocumentError,
)
from wordwinnow.domain.enums import (
    UnorderedStrEnum,
)
from wordwinnow.domain.identifiers import (
    AnalysisId,
    InvalidIdentifierError,
)
from wordwinnow.domain.learner import (
    InvalidLearnerProfileError,
)
from wordwinnow.domain.study import (
    STUDY_TIERS,
    StudyTier,
)
from wordwinnow.infrastructure.composition import (
    configure_process,
)
from wordwinnow.infrastructure.dictionary.free_dictionary import (
    CIRCUIT_OPENED,
)
from wordwinnow.infrastructure.distribution import (
    VERSION,
)
from wordwinnow.infrastructure.settings import (
    Settings,
    load_settings,
)
from wordwinnow.infrastructure.sources.custom_text import (
    WEB_PAGE_REFUSAL,
    looks_like_a_web_page,
    read_custom_text,
)
from wordwinnow.services.bench import (
    runner,
)
from wordwinnow.services.cli import (
    commands,
)
from wordwinnow.services.cli.flashcards import (
    to_anki,
    to_quizlet,
)
from wordwinnow.services.cli.intake_client import (
    IntakeAddressError,
    IntakeRejectedError,
    IntakeUnavailableError,
    WatchedAnalysis,
)
from wordwinnow.services.cli.operator import (
    OperatorProgress,
)
from wordwinnow.services.cli.progress import (
    STAGE_DESCRIPTIONS,
    TerminalProgress,
)
from wordwinnow.services.cli.report import (
    DEFAULT_ROW_LIMIT,
    STANDARD_INPUT_TITLE,
    render_cards,
    render_figures,
    render_footer,
    render_items,
    render_listing,
    render_summary,
    render_vocabulary_summary,
    select_items,
    to_csv,
    to_json,
    visible,
)
from wordwinnow.services.cli.terminal_text import (
    keep_cells_on_standard_streams,
    writes_utf8,
)
from wordwinnow.services.intake.schemas import (
    AnalysisRequest,
)
from wordwinnow.services.workers import (
    run_aggregation_worker,
    run_analysis_worker,
)

# NOTE:
# The two panels the top-level help sorts the commands into, in the order they are listed: the five a learner who
# installed the command uses, and the seven that run the distributed mode, the level model, and the experiments, which
# need a clone of the repository and the services it starts.
_LEARNER_COMMANDS: Final = "The learner's commands"

_OPERATOR_COMMANDS: Final = "The operator's commands"

app: Final = Typer(
    no_args_is_help=True,
    context_settings={
        "help_option_names": [
            "-h",
            "--help",
        ],
    },
    help="Winnow a text into the vocabulary worth a learner's attention.",
    epilog="Start with wordwinnow setup.",
    add_completion=False,
)

admin_app: Final = Typer(
    no_args_is_help=True,
    help="Operator commands against the running services.",
)

db_app: Final = Typer(
    no_args_is_help=True,
    help="The analysis store's schema.",
)

serve_app: Final = Typer(
    no_args_is_help=True,
    help="Run an HTTP service.",
)

work_app: Final = Typer(
    no_args_is_help=True,
    help="Run a worker.",
)

ml_app: Final = Typer(
    no_args_is_help=True,
    help="The level model: run the experiment, or train the shipped configuration.",
)

bench_app: Final = Typer(
    no_args_is_help=True,
    help="Performance experiments.",
)

for (
    name,
    sub_app,
) in (
    (
        "admin",
        admin_app,
    ),
    (
        "db",
        db_app,
    ),
    (
        "serve",
        serve_app,
    ),
    (
        "work",
        work_app,
    ),
    (
        "ml",
        ml_app,
    ),
    (
        "bench",
        bench_app,
    ),
):
    app.add_typer(
        typer_instance=sub_app,
        name=name,
        rich_help_panel=_OPERATOR_COMMANDS,
    )

# WARN:
# An option's declaration such as `"--detail"` stays positional in every `Option(` below: the slot is spelled
# `default`, but inside `Annotated` Typer reads a string there as the first option declaration, so naming it
# `default=` would name the argument after something it is not.
_console: Final = Console(
    highlight=False,
)

# NOTE:
# The console the line and the panel draw on and the errors print through; Rich draws the marker of a frame taller
# than the terminal bold red, so it is made dim here, as the rest of the line is drawn without hue.
_errors: Final = Console(
    theme=Theme(
        styles={
            "live.ellipsis": "dim",
        },
    ),
    stderr=True,
    highlight=False,
)

# NOTE:
# What each source takes as its topic, as `analyze --help` lists it; a test holds the names to the sources the
# composition root registers, so a source cannot be added without saying here what it asks for.
SOURCE_TOPICS: Final = MappingProxyType(
    mapping={
        "nyt-rss": "a feed as The New York Times names it: Science, World, HomePage",
        "nyt-top-stories": "a section: science, world, books/review",
        "nyt-most-popular": "viewed, emailed, or shared, with an optional period: viewed/30",
        "nyt-article-search": "a query; ten articles per request, newest first",
        "nyt-archive": "a month: 2026-08; one response of about twenty megabytes",
    },
)

_SOURCE_ROWS: Final = "\n".join(
    f"  {name:<20} {topic}"
    for (
        name,
        topic,
    ) in SOURCE_TOPICS.items()
)

# NOTE:
# Typer keeps the epilog's line breaks and indentation in its Rich help, and the epilog holds what a first-time user
# needs at the point of use and would otherwise look for in `docs/operating.md`: what each source takes, which sources
# need the key, and two commands, one for a text of the learner's own and one that works as written.
_ANALYZE_EPILOG: Final = (
    "[bold]Sources[/bold] for --source, each with the --topic it takes:\n\n"
    f"{_SOURCE_ROWS}\n\n"
    "Every source but nyt-rss needs WORDWINNOW_NYT_API_KEY, and `wordwinnow doctor` lists the sources this setup "
    "enables.\n\n"
    "[bold]Examples[/bold]\n\n"
    "  wordwinnow analyze chapter.txt --level A2 --target B1 --no-dictionary\n"
    "  wordwinnow analyze --source nyt-rss --topic Science --level B1"
)

# NOTE:
# The panels `analyze --help` groups its options into after the default one, which holds what to analyze and for whom.
_RUNNING: Final = "How it runs"

_SHOWING: Final = "What it shows"


class View(
    UnorderedStrEnum,
):
    """
    What standard error shows: the learner's line while an analysis runs, or,
    for an operator, that line with what the dictionary is doing under it, and
    the analysis's figures after its report.
    """

    LEARNER = auto()

    OPERATOR = auto()


# NOTE:
# The errors a command turns into one line and exit code 1, because the learner or the operator can act on them.
_EXPECTED: Final = (
    SourceRejectedError,
    SourceNotConfiguredError,
    SourceUnavailableError,
    AnalysisNotFoundError,
    AnalysisNotPublishedError,
    MessagingUnavailableError,
    FactStoreUnavailableError,
    LinguisticResourcesMissingError,
    LevelModelUnusableError,
    InvalidDocumentError,
    InvalidIdentifierError,
    InvalidLearnerProfileError,
    IntakeAddressError,
    IntakeUnavailableError,
    IntakeRejectedError,
    commands.AnalysisTimedOutError,
)


def _settings() -> Settings:
    settings = load_settings()

    # NOTE:
    # A learner's terminal gets warnings and errors only; `WORDWINNOW_LOG_LEVEL=INFO` brings back the start-up events,
    # such as the sources configured, and `serve` and `work` raise their own process to INFO when they start.
    #
    # The dictionary client's `dictionary.circuit.opened` is left out at that default, because it is an operator's
    # record and the learner's line already says that the dictionary is not answering; naming a level brings it back.
    configure_process(
        settings=settings,
        service_name="wordwinnow-cli",
        tracing=False,
        default_log_level="WARNING",
        default_events_left_out=frozenset(
            (CIRCUIT_OPENED,),
        ),
    )

    return settings


def _fail(
    exception: Exception | str,
    /,
) -> Exit:
    # NOTE:
    # What an error echoes back prints as it was given, a bracket and a final backslash included: the prefix is a
    # `Text` and the message prints with markup off, so that Rich reads no markup in it, emoji codes are left alone,
    # and the message prints with no hue but the prefix's.
    #
    # The line is one physical line whatever the width of the output, which `soft_wrap` keeps and the escapes make
    # true of a message that holds a line feed, so that an answer cannot break the line or drive the terminal.
    _errors.print(
        Text(
            text="error:",
            style="red",
        ),
        visible(
            message=str(
                object=exception,
            ),
        ),
        emoji=False,
        markup=False,
        soft_wrap=True,
    )

    return Exit(
        code=1,
    )


def _stopped_waiting(
    exception: commands.AnalysisWaitInterruptedError,
    /,
) -> Exit:
    # NOTE:
    # Not an error: the command stopped and the analysis did not, so the message goes without the error's red prefix,
    # and the status is the one a shell gives a command an interrupt ended.
    _errors.print(
        str(
            object=exception,
        ),
        markup=False,
        highlight=False,
        soft_wrap=True,
    )

    return Exit(
        code=130,
    )


def _validation_message(
    exception: ValidationError,
    /,
) -> str:
    # NOTE:
    # A request the command line built from contradictory options is the learner's mistake, so it is reported in the
    # validator's own words, without the library's prefix, its input dump, and its link.
    return "; ".join(
        str(
            object=error["msg"],
        ).removeprefix(
            "Value error, ",
        )
        for error in exception.errors()
    )


def _tiers(
    tier: Sequence[StudyTier] | None,
    /,
) -> tuple[StudyTier, ...] | None:
    if not tier:
        return None

    return tuple(
        tier,
    )


# NOTE:
# A local `analyze` leaves its analysis requested or processing in the store while it runs, and for good if it was
# stopped, because nothing goes on with a local analysis once its command ends, and the store does not tell the two
# apart, so the line says both and hands out no wait, which could never finish the second.
_UNFINISHED_LOCALLY: Final = (
    "a local analysis goes on only while the command that runs it is running; if that command has stopped, run "
    "`wordwinnow analyze` on the text again"
)


def _still_in_progress(
    watched: WatchedAnalysis,
    stale_after_seconds: float,
    local: bool,
    /,
) -> str | None:
    analysis = watched.analysis

    if local and analysis.status in (
        AnalysisStatus.REQUESTED,
        AnalysisStatus.PROCESSING,
    ):
        return _UNFINISHED_LOCALLY

    hint = f"`wordwinnow show {analysis.id} --remote --wait` waits for it"

    if analysis.status is AnalysisStatus.REQUESTED:
        return f"requested, and no worker has taken it yet; {hint}"

    if analysis.status is not AnalysisStatus.PROCESSING:
        return None

    progress = watched.progress

    if progress is None:
        return f"processing, and its worker has not reported yet; {hint}"

    count = "" if progress.steps is None else f", {progress.done:,} of {progress.steps:,}"

    unavailable = "" if not progress.unavailable else f", {progress.unavailable:,} unavailable"

    # NOTE:
    # How long ago the worker last reported is what tells a slow analysis from one whose worker stopped: a worker
    # reports at least whenever a count or a wait changes, and `admin requeue` hands back one that has gone quiet for
    # longer than the setting.
    quiet = (
        datetime.now(
            tz=UTC,
        )
        - progress.reported_at
    ).total_seconds()

    stale = (
        ""
        if quiet <= stale_after_seconds
        else (
            f", longer than the {stale_after_seconds:.0f} s after which `wordwinnow admin requeue` hands it to a "
            "worker again"
        )
    )

    return f"processing: {STAGE_DESCRIPTIONS[progress.stage]}{count}{unavailable}; its worker last reported {
        _duration(
            quiet,
        )
    } ago{stale}; {hint}"


def _duration(
    seconds: float,
    /,
) -> str:
    if seconds < 120:
        return f"{
            max(
                0.0,
                seconds,
            ):.0f} s"

    if seconds < 7_200:
        return f"{seconds / 60:.0f} min"

    return f"{seconds / 3_600:.0f} h"


def _write_export(
    *,
    path: Path,
    data: str,
    newline: str | None,
    analysis: Analysis,
    remote: bool,
) -> None:
    # NOTE:
    # Only the write is caught, and only an `OSError`, so that a file the operating system refuses ends the command in
    # the one line that says how to show the analysis again, which is stored all the same, while every other error
    # stays what it was.
    try:
        path.write_text(
            data=data,
            encoding="utf-8",
            newline=newline,
        )

    except OSError as exception:
        flag = " --remote" if remote else ""

        raise _fail(
            f"{path} could not be written ({exception.strerror}); "
            f"wordwinnow show {analysis.id}{flag} shows this analysis again",
        ) from exception


def _render(
    analysis: Analysis,
    tiers: Sequence[StudyTier] | None,
    rows: int | None,
    detail: bool,
    as_json: bool,
    csv_path: Path | None,
    anki_path: Path | None,
    quizlet_path: Path | None,
    remote: bool,
    /,
) -> None:
    if as_json:
        # NOTE:
        # JSON is for another program, so it is written without the wrapping a terminal reader would get.
        #
        # Where standard output is not UTF-8 every character outside ASCII is escaped, so the JSON is ASCII alone and
        # parses to what it parses to under UTF-8, which the rule that writes the report's characters never touches.
        #
        # Rich's emoji codes are left as the text has them, so the JSON holds the learner's text.
        _console.print(
            to_json(
                analysis=analysis,
                ensure_ascii=not writes_utf8(
                    stream=_console.file,
                ),
            ),
            emoji=False,
            markup=False,
            highlight=False,
            soft_wrap=True,
        )

        return

    items = select_items(
        items=analysis.items,
        tiers=tiers,
        limit=rows,
    )

    # NOTE:
    # What a report leaves out is counted, so a learner shown 40 words knows whether there are more.
    available = len(
        select_items(
            items=analysis.items,
            tiers=tiers,
            limit=None,
        ),
    )

    shown = len(
        items,
    )

    if csv_path is not None or anki_path is not None or quizlet_path is not None:
        # NOTE:
        # A flashcard file is for study, so without `--tier` it takes the words to study alone, where the CSV, which
        # carries each row's tier, takes every tier; the two selections are made apart, so neither changes the other.
        cards_tiers = (
            tiers
            if tiers is not None
            else tuple(
                STUDY_TIERS,
            )
        )

        chosen_cards = select_items(
            items=analysis.items,
            tiers=cards_tiers,
            limit=None,
        )

        # NOTE:
        # A card with no meaning asks a learner to recall what it does not give, so the files leave such words out
        # before `--rows` counts, and the line says how many, where the table keeps them with the reason beside each,
        # and the CSV with an empty meaning.
        meant_cards = tuple(study_item for study_item in chosen_cards if study_item.gloss is not None)

        cards = meant_cards[:rows]

        cards_available = len(
            meant_cards,
        )

        cards_left_out = (
            len(
                chosen_cards,
            )
            - cards_available
        )

        cards_shown = len(
            cards,
        )

        # NOTE:
        # A word the dictionary could not be asked about may have a meaning, so a learner who analyzed during an
        # outage is told, once, that analyzing again may find it.
        cards_unavailable = sum(
            1
            for study_item in chosen_cards
            if study_item.gloss is None
            and study_item.dictionary is not None
            and study_item.dictionary.outcome is LookupOutcome.UNAVAILABLE
        )

        cards_omission = f", leaving out {cards_left_out} with no meaning" if cards_left_out else ""

        # NOTE:
        # What the line counts is what the file holds: words to study by default, what `--tier` chose otherwise.
        cards_unit = "flashcards" if tiers is not None else "words to study"

        if csv_path is not None:
            _write_export(
                path=csv_path,
                data=to_csv(
                    items=items,
                    with_sentences=not analysis.document.expires,
                ),
                newline=None,
                analysis=analysis,
                remote=remote,
            )

            _console.print(
                f"wrote {shown} of {available} rows to {
                    visible(
                        message=str(
                            object=csv_path,
                        ),
                    )
                }; --rows raises the limit"
                if shown < available
                else f"wrote {shown} rows to {
                    visible(
                        message=str(
                            object=csv_path,
                        ),
                    )
                }",
                markup=False,
                emoji=False,
            )

        for (
            flashcards_path,
            flashcards,
        ) in (
            (
                anki_path,
                to_anki,
            ),
            (
                quizlet_path,
                to_quizlet,
            ),
        ):
            if flashcards_path is None:
                continue

            # NOTE:
            # Written with line feeds whatever the platform, since a flashcard tool reads one card a line.
            _write_export(
                path=flashcards_path,
                data=flashcards(
                    items=cards,
                    with_sentences=not analysis.document.expires,
                    detailed=detail,
                ),
                newline="\n",
                analysis=analysis,
                remote=remote,
            )

            _console.print(
                f"wrote {cards_shown} of {cards_available} {cards_unit} to {
                    visible(
                        message=str(
                            object=flashcards_path,
                        ),
                    )
                }{cards_omission}; --rows raises the limit"
                if cards_shown < cards_available
                else f"wrote {cards_shown} {cards_unit} to {
                    visible(
                        message=str(
                            object=flashcards_path,
                        ),
                    )
                }{cards_omission}",
                markup=False,
                emoji=False,
            )

        if cards_unavailable and (anki_path is not None or quizlet_path is not None):
            _console.print(
                f"the dictionary was unavailable for {cards_unavailable} of the words left out; "
                "analyzing again may find their meanings",
                style="dim",
            )

        if analysis.document.expires:
            _console.print(
                "the sentences were left out: this text may not be kept",
                style="dim",
            )

        return

    render_summary(
        analysis=analysis,
        remote=remote,
        console=_console,
    )

    if detail:
        render_cards(
            items=items,
            console=_console,
        )

    else:
        render_items(
            analysis=analysis,
            items=items,
            console=_console,
        )

    render_footer(
        analysis=analysis,
        items=items,
        available=available,
        remote=remote,
        console=_console,
    )


def _show_figures(
    analysis: Analysis,
    view: View,
    /,
) -> None:
    # NOTE:
    # The figures that say how an analysis ran are the operator's and go to standard error after everything the
    # command printed on standard output, so that a program or a file reading standard output sees the same bytes with
    # the view and without it.
    if view is View.OPERATOR:
        render_figures(
            analysis=analysis,
            console=_errors,
        )


def _request(
    text_file: Path | None,
    source: str | None,
    topic: str | None,
    limit: int,
    level: CefrLevel,
    target: CefrLevel | None,
    known: Path | None,
    dictionary: bool,
    /,
) -> AnalysisRequest:
    if (source is None) != (topic is None):
        raise BadParameter(
            message="analyze requires --source and --topic together",
        )

    if (text_file is None) == (source is None):
        raise BadParameter(
            message="analyze requires exactly one of a text file or --source with --topic",
        )

    known_lemmas: list[str] = []

    if known is not None:
        try:
            known_lemmas = known.read_text(
                encoding="utf-8",
            ).splitlines()

        except UnicodeDecodeError as exception:
            raise BadParameter(
                message=f"{known} is not UTF-8 text",
                param_hint="--known",
            ) from exception

    if source is not None:
        return AnalysisRequest(
            source=source,
            topic=topic,
            limit=limit,
            level=level,
            target_level=target,
            known_lemmas=known_lemmas,
            include_dictionary=dictionary,
        )

    if text_file is not None and (
        str(
            object=text_file,
        )
        == "-"
    ):
        # NOTE:
        # The bytes are read and decoded here and not by the stream, whose decoding follows the locale: under the
        # POSIX locale Python reads standard input with `surrogateescape`, which takes bytes that are no UTF-8 in and
        # lets them fail later, so the stream's own `read` would refuse them in some locales and not in others.
        try:
            text = stdin.buffer.read().decode(
                encoding="utf-8-sig",
            )

        except UnicodeDecodeError as exception:
            raise SourceRejectedError(
                "standard input is not UTF-8 text",
            ) from exception

        if looks_like_a_web_page(
            text=text,
        ):
            raise SourceRejectedError(
                f"standard input {WEB_PAGE_REFUSAL}",
            )

        return AnalysisRequest(
            text=text,
            title=STANDARD_INPUT_TITLE,
            reference="stdin",
            level=level,
            target_level=target,
            known_lemmas=known_lemmas,
            include_dictionary=dictionary,
        )

    document = read_custom_text(
        path=text_file if text_file is not None else Path(),
    )

    return AnalysisRequest(
        text=document.text,
        title=document.title,
        reference=document.reference,
        level=level,
        target_level=target,
        known_lemmas=known_lemmas,
        include_dictionary=dictionary,
    )


def _print_version(
    *,
    requested: bool,
) -> None:
    if requested:
        _console.print(
            f"wordwinnow {VERSION}",
            markup=False,
            highlight=False,
            soft_wrap=True,
        )

        raise Exit(
            code=0,
        )


@app.callback()
def root(
    version: Annotated[
        bool,
        Option(
            "--version",
            callback=_print_version,
            is_eager=True,
            help="Show the installed version and exit.",
        ),
    ] = False,
) -> None:
    """
    The root command, which holds the option that names the installed version.
    """

    # NOTE:
    # The root callback runs before every command, so no command writes a character its stream cannot encode before
    # the rule of `terminal_text` is set on it.
    keep_cells_on_standard_streams()


@app.command(
    rich_help_panel=_LEARNER_COMMANDS,
)
def setup() -> None:
    """
    Download and prepare what an analysis needs and does not have yet.

    It installs the NLTK data, downloads the reference lists and checks their
    digests, and trains the level model, doing only what is missing or stale.
    """

    settings = _settings()

    try:
        with TerminalProgress(
            console=_errors,
        ) as progress:
            lines = commands.set_up(
                settings=settings,
                progress=progress,
            )

    except LinguisticResourcesMissingError as exception:
        raise _fail(
            exception,
        ) from exception

    # NOTE:
    # Soft wrapping keeps each line whole when a pipe reads the output, as the citations, each one line, need.
    for line in lines:
        _console.print(
            line,
            markup=False,
            highlight=False,
            soft_wrap=True,
        )


@app.command(
    epilog=_ANALYZE_EPILOG,
    rich_help_panel=_LEARNER_COMMANDS,
)
def analyze(
    level: Annotated[
        CefrLevel,
        Option(
            help="The level you say you have.",
        ),
    ],
    text_file: Annotated[
        Path | None,
        Argument(
            help="A text, Markdown, SRT, or WebVTT file; `-` reads standard input.",
        ),
    ] = None,
    source: Annotated[
        str | None,
        Option(
            help="Fetch the text from a source instead of a file; the sources are listed below.",
        ),
    ] = None,
    topic: Annotated[
        str | None,
        Option(
            help="What to ask the source for, in the form listed below for each source.",
        ),
    ] = None,
    limit: Annotated[
        int,
        Option(
            help="How many items of the source to combine.",
            min=1,
            max=100,
        ),
    ] = 15,
    target: Annotated[
        CefrLevel | None,
        Option(
            help="The level you are working toward; one above your level when omitted.",
        ),
    ] = None,
    known: Annotated[
        Path | None,
        Option(
            help="A file of words you already know, one per line.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    dictionary: Annotated[
        bool,
        Option(
            "--dictionary/--no-dictionary",
            help=(
                "Ask the dictionary provider for definitions, examples, and pronunciation of the words to study; "
                "Wordwinnow asks it for about two words a second, so a long text takes minutes, which "
                "--no-dictionary skips."
            ),
            rich_help_panel=_RUNNING,
        ),
    ] = True,
    local: Annotated[
        bool,
        Option(
            "--local/--remote",
            help="Run in this process against SQLite, or send the text to the distributed mode's intake service.",
            rich_help_panel=_RUNNING,
        ),
    ] = True,
    wait: Annotated[
        bool,
        Option(
            "--wait/--no-wait",
            help="In remote mode, wait for the result and show it.",
            rich_help_panel=_RUNNING,
        ),
    ] = True,
    timeout: Annotated[
        float,
        Option(
            help="Seconds to wait for a remote result.",
            min=1,
            rich_help_panel=_RUNNING,
        ),
    ] = 900.0,
    tier: Annotated[
        list[StudyTier] | None,
        Option(
            help="Show only these tiers; repeat the option for several.",
            rich_help_panel=_SHOWING,
        ),
    ] = None,
    rows: Annotated[
        int | None,
        Option(
            help="How many words to show.",
            min=1,
            rich_help_panel=_SHOWING,
        ),
    ] = DEFAULT_ROW_LIMIT,
    detail: Annotated[
        bool,
        Option(
            "--detail",
            help="One card per word, with pronunciation, examples, and related words, instead of a table.",
            rich_help_panel=_SHOWING,
        ),
    ] = False,
    as_json: Annotated[
        bool,
        Option(
            "--json",
            help="Print the whole analysis as JSON.",
            rich_help_panel=_SHOWING,
        ),
    ] = False,
    csv_path: Annotated[
        Path | None,
        Option(
            "--csv",
            help="Write the selected words to a CSV file instead of the terminal.",
            rich_help_panel=_SHOWING,
        ),
    ] = None,
    anki_path: Annotated[
        Path | None,
        Option(
            "--anki",
            help=(
                "Write the words to study, FOCUS then STRETCH unless --tier chooses others, as flashcards for "
                "Anki to import, instead of the terminal."
            ),
            rich_help_panel=_SHOWING,
        ),
    ] = None,
    quizlet_path: Annotated[
        Path | None,
        Option(
            "--quizlet",
            help=(
                "Write the words to study, FOCUS then STRETCH unless --tier chooses others, as flashcards to paste "
                "into Quizlet, instead of the terminal."
            ),
            rich_help_panel=_SHOWING,
        ),
    ] = None,
    view: Annotated[
        View,
        Option(
            help=(
                "What standard error shows: while the analysis runs, the learner's line, or, for an operator, that "
                "line with what the dictionary is doing under it; and for an operator, the analysis's figures after "
                "its report."
            ),
            rich_help_panel=_SHOWING,
        ),
    ] = View.LEARNER,
) -> None:
    """
    Analyze a text for a learner and show the vocabulary in study order.

    The text is a file, standard input, or one of the sources below; this
    process analyzes it, and with --remote the running services of the
    distributed mode do.
    """

    # NOTE:
    # Refused before anything is read, fetched, or stored, whether --local was given or is the default: a local
    # analysis is done when the command ends, so there is nothing to leave to the services.
    if local and not wait:
        raise BadParameter(
            message=(
                "--no-wait leaves the analysis to the distributed mode's services, which --remote asks for; a local "
                "analysis is done when the command that ran it ends"
            ),
        )

    settings = _settings()

    try:
        request = _request(
            text_file,
            source,
            topic,
            limit,
            level,
            target,
            known,
            dictionary,
        )

        # NOTE:
        # The operator's view draws the learner's line as well, and hears what the dictionary is doing besides.
        operator = (
            OperatorProgress(
                console=_errors,
            )
            if view is View.OPERATOR
            else None
        )

        progress = operator or TerminalProgress(
            console=_errors,
        )

        with progress:
            analysis = run(
                main=(
                    commands.analyze_locally(
                        request=request,
                        settings=settings,
                        progress=progress,
                        watch=operator,
                    )
                    if local
                    else commands.analyze_remotely(
                        request=request,
                        settings=settings,
                        wait=wait,
                        timeout_seconds=timeout,
                        progress=progress,
                        watch=operator,
                    )
                ),
            )

    except commands.AnalysisWaitInterruptedError as exception:
        raise _stopped_waiting(
            exception,
        ) from exception

    except _EXPECTED as exception:
        raise _fail(
            exception,
        ) from exception

    except ValidationError as exception:
        raise BadParameter(
            message=_validation_message(
                exception,
            ),
        ) from exception

    except ValueError as exception:
        raise BadParameter(
            message=str(
                object=exception,
            ),
        ) from exception

    if not local and not wait:
        # NOTE:
        # Left for the terminal to wrap, so that each command stays whole on its line to be copied.
        _console.print(
            f"requested analysis {analysis.id}; `wordwinnow show {analysis.id} --remote --wait` waits for it, and "
            f"`wordwinnow show {analysis.id} --remote` shows how far it has come",
            soft_wrap=True,
        )

        return

    _render(
        analysis,
        _tiers(
            tier,
        ),
        rows,
        detail,
        as_json,
        csv_path,
        anki_path,
        quizlet_path,
        not local,
    )

    _show_figures(
        analysis,
        view,
    )

    # NOTE:
    # A failed analysis is shown with its reason and fails the command too, so a script can tell it from a result.
    if analysis.status is AnalysisStatus.FAILED:
        raise Exit(
            code=1,
        )


@app.command(
    rich_help_panel=_LEARNER_COMMANDS,
)
def show(
    analysis_id: Annotated[
        str,
        Argument(
            help="The analysis to show.",
        ),
    ],
    local: Annotated[
        bool,
        Option(
            "--local/--remote",
            help="Read the local SQLite store, or the intake service.",
        ),
    ] = True,
    wait: Annotated[
        bool,
        Option(
            "--wait/--no-wait",
            help="In remote mode, wait for an analysis still in progress and show it when done.",
            rich_help_panel=_RUNNING,
        ),
    ] = False,
    timeout: Annotated[
        float,
        Option(
            help="Seconds --wait waits for the result.",
            min=1,
            rich_help_panel=_RUNNING,
        ),
    ] = 900.0,
    tier: Annotated[
        list[StudyTier] | None,
        Option(
            help="Show only these tiers; repeat the option for several.",
            rich_help_panel=_SHOWING,
        ),
    ] = None,
    rows: Annotated[
        int | None,
        Option(
            help="How many words to show.",
            min=1,
            rich_help_panel=_SHOWING,
        ),
    ] = DEFAULT_ROW_LIMIT,
    detail: Annotated[
        bool,
        Option(
            "--detail",
            help="One card per word, with pronunciation, examples, and related words, instead of a table.",
            rich_help_panel=_SHOWING,
        ),
    ] = False,
    as_json: Annotated[
        bool,
        Option(
            "--json",
            help="Print the whole analysis as JSON.",
            rich_help_panel=_SHOWING,
        ),
    ] = False,
    csv_path: Annotated[
        Path | None,
        Option(
            "--csv",
            help="Write the selected words to a CSV file instead of the terminal.",
            rich_help_panel=_SHOWING,
        ),
    ] = None,
    anki_path: Annotated[
        Path | None,
        Option(
            "--anki",
            help=(
                "Write the words to study, FOCUS then STRETCH unless --tier chooses others, as flashcards for Anki "
                "to import, instead of the terminal."
            ),
            rich_help_panel=_SHOWING,
        ),
    ] = None,
    quizlet_path: Annotated[
        Path | None,
        Option(
            "--quizlet",
            help=(
                "Write the words to study, FOCUS then STRETCH unless --tier chooses others, as flashcards to paste "
                "into Quizlet, instead of the terminal."
            ),
            rich_help_panel=_SHOWING,
        ),
    ] = None,
    view: Annotated[
        View,
        Option(
            help=(
                "What standard error shows: while --wait waits, the learner's line, or, for an operator, that line "
                "with what the dictionary is doing under it; and for an operator, the analysis's figures after its "
                "report, a stored analysis's too."
            ),
            rich_help_panel=_SHOWING,
        ),
    ] = View.LEARNER,
) -> None:
    """
    Show a stored analysis, or wait for one still in progress.

    Waiting for one needs --remote --wait.

    The analysis goes on whether or not a command waits for it, so --wait
    takes up an analysis that `analyze` stopped waiting for, without
    requesting it again.
    """

    settings = _settings()

    # NOTE:
    # Only the reading of the argument says that the learner's text is not an identifier: an identifier error from a
    # stored row, further down, keeps its own message, since the text is not at fault there.
    try:
        parsed = AnalysisId.parse(
            text=analysis_id,
        )

    except InvalidIdentifierError as exception:
        raise _fail(
            InvalidIdentifierError(
                f"{analysis_id!r} is not an analysis identifier; `wordwinnow list` shows the identifiers of the "
                "stored analyses",
            ),
        ) from exception

    try:
        if not wait:
            watched = run(
                main=commands.show(
                    analysis_id=parsed,
                    settings=settings,
                    local=local,
                ),
            )

        elif local:
            raise BadParameter(
                message=(
                    "--wait waits for the distributed mode's services, which --remote asks for; a local analysis is "
                    "done when the command that ran it ends"
                ),
            )

        else:
            operator = (
                OperatorProgress(
                    console=_errors,
                )
                if view is View.OPERATOR
                else None
            )

            progress = operator or TerminalProgress(
                console=_errors,
            )

            with progress:
                watched = WatchedAnalysis(
                    analysis=run(
                        main=commands.wait_remotely(
                            analysis_id=parsed,
                            settings=settings,
                            timeout_seconds=timeout,
                            progress=progress,
                            watch=operator,
                        ),
                    ),
                    progress=None,
                )

    except commands.AnalysisWaitInterruptedError as exception:
        raise _stopped_waiting(
            exception,
        ) from exception

    except _EXPECTED as exception:
        raise _fail(
            exception,
        ) from exception

    _render(
        watched.analysis,
        _tiers(
            tier,
        ),
        rows,
        detail,
        as_json,
        csv_path,
        anki_path,
        quizlet_path,
        not local,
    )

    # NOTE:
    # The JSON and the CSV are for programs, which read the status from them, so with either of them the note is
    # withheld, whatever else is written; a person reading the table, or flashcard files written without them, is told
    # where an analysis still in progress stands and how to wait for it, since nothing else says why a file is empty.
    note = (
        None
        if as_json or csv_path is not None
        else _still_in_progress(
            watched,
            settings.stale_after_seconds,
            local,
        )
    )

    if note is not None:
        _console.print(
            note,
            markup=False,
            highlight=False,
            soft_wrap=True,
        )

    _show_figures(
        watched.analysis,
        view,
    )


@app.command(
    name="list",
    rich_help_panel=_LEARNER_COMMANDS,
)
def list_command(
    local: Annotated[
        bool,
        Option(
            "--local/--remote",
            help="Read the local SQLite store, or the intake service.",
        ),
    ] = True,
    limit: Annotated[
        int,
        Option(
            help="How many analyses to list.",
            min=1,
            max=200,
        ),
    ] = 20,
) -> None:
    """
    List recent analyses, newest first.
    """

    settings = _settings()

    try:
        summaries = run(
            main=commands.list_recent(
                settings=settings,
                local=local,
                limit=limit,
            ),
        )

    except _EXPECTED as exception:
        raise _fail(
            exception,
        ) from exception

    render_listing(
        summaries=summaries,
        console=_console,
    )


@app.command(
    rich_help_panel=_OPERATOR_COMMANDS,
)
def stats(
    focus_limit: Annotated[
        int,
        Option(
            help="How many focus words to list.",
            min=1,
            max=200,
        ),
    ] = 20,
) -> None:
    """
    Summarize every completed analysis.

    The summary gives the levels and the most common focus words, from the
    distributed mode's fact store, so the running services must be up.
    """

    settings = _settings()

    try:
        summary = run(
            main=commands.summarize(
                settings=settings,
                focus_limit=focus_limit,
            ),
        )

    except _EXPECTED as exception:
        raise _fail(
            exception,
        ) from exception

    render_vocabulary_summary(
        summary=summary,
        console=_console,
    )


@admin_app.command()
def requeue() -> None:
    """
    Hand stale analyses back to the workers.

    An analysis is stale when it waited too long, or processed too long
    without a report from its worker.
    """

    settings = _settings()

    try:
        requeued = run(
            main=commands.requeue(
                settings=settings,
            ),
        )

    except _EXPECTED as exception:
        raise _fail(
            exception,
        ) from exception

    count = len(
        requeued,
    )

    _console.print(
        f"requeued {count} analyses",
    )

    for analysis_id in requeued:
        _console.print(
            f"  {analysis_id}",
        )


@db_app.command()
def upgrade() -> None:
    """
    Bring the analysis store's schema up to date.
    """

    settings = _settings()

    commands.upgrade_database(
        settings=settings,
    )

    _console.print(
        "schema is up to date",
    )


@serve_app.command()
def intake() -> None:
    """
    Run the intake service on the configured port.
    """

    settings = _settings()

    run(
        main=commands.serve_intake(
            settings=settings,
        ),
    )


@serve_app.command()
def enrichment() -> None:
    """
    Run the enrichment service on the configured port.
    """

    settings = _settings()

    run(
        main=commands.serve_enrichment(
            settings=settings,
        ),
    )


@work_app.command()
def analysis() -> None:
    """
    Run an analysis worker.
    """

    settings = _settings()

    run(
        main=run_analysis_worker(
            settings=settings,
        ),
    )


@work_app.command()
def aggregation() -> None:
    """
    Run the aggregation worker.
    """

    settings = _settings()

    run(
        main=run_aggregation_worker(
            settings=settings,
        ),
    )


@ml_app.command()
def experiment(
    seed: Annotated[
        int,
        Option(
            help="The random seed of the split and the models.",
        ),
    ] = 42,
    save_model: Annotated[
        bool,
        Option(
            "--save-model",
            help="Save the chosen model to the configured model path.",
        ),
    ] = False,
    output_dir: Annotated[
        Path | None,
        Option(
            help="Where to write results.json and the figures; nothing is written when omitted.",
        ),
    ] = None,
) -> None:
    """
    Run the level experiment and print what it measured.

    It cross-validates nine candidate models against the reference lists,
    which takes a few minutes.
    """

    settings = _settings()

    try:
        with TerminalProgress(
            console=_errors,
        ) as progress:
            summary = commands.run_level_experiment(
                settings=settings,
                seed=seed,
                save_model=save_model,
                output_dir=output_dir,
                progress=progress,
            )

    except LinguisticResourcesMissingError as exception:
        raise _fail(
            exception,
        ) from exception

    _console.print(
        summary,
        markup=False,
        highlight=False,
    )


@ml_app.command()
def train(
    seed: Annotated[
        int,
        Option(
            help="The random seed of the model.",
        ),
    ] = commands.DEFAULT_SEED,
    model_path: Annotated[
        Path | None,
        Option(
            help="Where to write the model; the configured model path when omitted.",
        ),
    ] = None,
) -> None:
    """
    Train the shipped model and write it where the pipeline loads it from.

    It fits the shipped configuration to every reference entry.
    """

    settings = _settings()

    try:
        with TerminalProgress(
            console=_errors,
        ) as progress:
            line = commands.train_level_model(
                settings=settings,
                seed=seed,
                model_path=model_path if model_path is not None else settings.level_model_path,
                progress=progress,
            )

    except LinguisticResourcesMissingError as exception:
        raise _fail(
            exception,
        ) from exception

    _console.print(
        line,
        markup=False,
        highlight=False,
    )


@bench_app.command()
def stages(
    text: Annotated[
        list[Path] | None,
        Option(
            help="Texts to time, each at a quarter, a half, and all of its length; the sample story when omitted.",
        ),
    ] = None,
    repetitions: Annotated[
        int,
        Option(
            help="Runs per text.",
            min=1,
        ),
    ] = 3,
    series: Annotated[
        str,
        Option(
            help="What is true of this run, such as `heuristic` or `model`.",
        ),
    ] = "heuristic",
) -> None:
    """
    Time every pipeline stage over the sample story, without the dictionary.
    """

    settings = _settings()

    # NOTE:
    # No progress line here: the runs take seconds, and the stages they time are CPU-bound, so a line redrawn from
    # another thread would compete with them for the interpreter and show in the very numbers being recorded.
    written = run(
        main=runner.run_stages(
            texts=(
                tuple(
                    text,
                )
                if text
                else (runner.SAMPLE_STORY,)
            ),
            settings=settings,
            repetitions=repetitions,
            series=series,
        ),
    )

    _console.print(
        f"wrote {written.rows} rows to {written.path}",
    )


@bench_app.command(
    name="enrichment",
)
def bench_enrichment(
    text: Annotated[
        Path,
        Option(
            help="The text to enrich.",
        ),
    ] = runner.SAMPLE_STORY,
    concurrency: Annotated[
        list[int] | None,
        Option(
            help="Concurrency levels to try; repeat the option for several.",
        ),
    ] = None,
    latency: Annotated[
        float,
        Option(
            help="The replay provider's latency per request, in seconds.",
            min=0,
        ),
    ] = 0.1,
    requests_per_second: Annotated[
        float | None,
        Option(
            help="A provider budget to enforce; unlimited when omitted.",
            min=0.001,
        ),
    ] = None,
    warm: Annotated[
        bool,
        Option(
            "--warm",
            help="Measure a second run over a warm cache instead of a cold one.",
        ),
    ] = False,
    repetitions: Annotated[
        int,
        Option(
            help="Runs per concurrency level.",
            min=1,
        ),
    ] = 2,
    label: Annotated[
        str | None,
        Option(
            help="How to name this series; derived from the options when omitted.",
        ),
    ] = None,
) -> None:
    """
    Measure the dictionary stage at several concurrency levels.

    It runs against the replay provider, and with the defaults it takes about
    ten minutes.
    """

    settings = _settings()

    # NOTE:
    # The line is redrawn once a second rather than ten times: the replay provider answers in this process, so every
    # redraw is time taken from the stage being timed.
    with TerminalProgress(
        console=_errors,
        refresh_per_second=1,
    ) as progress:
        written = run(
            main=runner.run_enrichment(
                text=text,
                settings=settings,
                concurrencies=(
                    tuple(
                        concurrency,
                    )
                    if concurrency
                    else runner.DEFAULT_CONCURRENCIES
                ),
                latency_seconds=latency,
                requests_per_second=requests_per_second,
                warm=warm,
                repetitions=repetitions,
                label=label,
                progress=progress,
            ),
        )

    _console.print(
        f"wrote {written.rows} rows to {written.path}",
    )


@bench_app.command()
def throughput(
    label: Annotated[
        str,
        Option(
            help="What was changed outside this process, such as `workers=2`.",
        ),
    ],
    text: Annotated[
        Path,
        Option(
            help="The text to submit.",
        ),
    ] = runner.SAMPLE_STORY,
    analyses: Annotated[
        int,
        Option(
            help="How many copies to submit at once.",
            min=1,
        ),
    ] = 8,
    dictionary: Annotated[
        bool,
        Option(
            "--dictionary/--no-dictionary",
            help="Ask the dictionary during the analyses.",
        ),
    ] = False,
    timeout: Annotated[
        float,
        Option(
            help="Seconds to wait for every analysis.",
            min=1,
        ),
    ] = 900.0,
) -> None:
    """
    Measure the running services' throughput, latency, and queue wait.

    It submits many analyses to them at once.
    """

    settings = _settings()

    try:
        with TerminalProgress(
            console=_errors,
        ) as progress:
            written = run(
                main=runner.run_throughput(
                    text=text,
                    settings=settings,
                    analyses=analyses,
                    label=label,
                    include_dictionary=dictionary,
                    timeout_seconds=timeout,
                    progress=progress,
                ),
            )

    except _EXPECTED as exception:
        raise _fail(
            exception,
        ) from exception

    _console.print(
        f"wrote {written.rows} rows to {written.path}",
    )


@bench_app.command()
def plot() -> None:
    """
    Draw the figures from every results file present.
    """

    for path in runner.plot_all():
        _console.print(
            f"drew {path}",
        )


@app.command(
    rich_help_panel=_LEARNER_COMMANDS,
)
def doctor(
    install_nltk_data: Annotated[
        bool,
        Option(
            "--install-nltk-data",
            help="Download any missing NLTK package.",
        ),
    ] = False,
) -> None:
    """
    Check what this installation can do, and fix what it can.
    """

    settings = _settings()

    try:
        with TerminalProgress(
            console=_errors,
        ) as progress:
            report = commands.doctor(
                settings=settings,
                install_nltk_data=install_nltk_data,
                progress=progress,
            )

    except LinguisticResourcesMissingError as exception:
        raise _fail(
            exception,
        ) from exception

    for line in report.lines:
        _console.print(
            line,
            markup=False,
            highlight=False,
        )

    if not report.healthy:
        raise Exit(
            code=1,
        )


def main() -> None:
    """
    Run the `wordwinnow` command, which the console script reaches through
    `entry.main` once this module has loaded.
    """

    app()


if __name__ == "__main__":
    print(
        "use the `wordwinnow` command",
        file=stderr,
    )

    main()
