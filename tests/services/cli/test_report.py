"""
The report a learner reads.
"""

from collections.abc import (
    Callable,
    Mapping,
    Sequence,
)
from csv import (
    reader,
)
from dataclasses import (
    dataclass,
    replace,
)
from datetime import (
    UTC,
    datetime,
    timedelta,
)
from functools import (
    cache,
    partial,
)
from io import (
    BytesIO,
    StringIO,
    TextIOWrapper,
)
from itertools import (
    combinations,
    product,
)
from json import (
    loads,
)
from pathlib import (
    Path,
)
from re import (
    escape,
    findall,
    search,
    sub,
)
from types import (
    MappingProxyType,
)
from typing import (
    Final,
    final,
)

from pytest import (
    MonkeyPatch,
    fixture,
    mark,
)
from rich.console import (
    Console,
)
from typer.testing import (
    CliRunner,
)

from wordwinnow.application.dto import (
    AnalysisSummary,
)
from wordwinnow.application.use_cases.process_an_analysis import (
    DEFINITIONS_PER_ITEM,
    SENSES_PER_ITEM,
)
from wordwinnow.domain.analysis import (
    Analysis,
    AnalysisOptions,
    AnalysisStatus,
    Stage,
    StageTiming,
    reconstitute,
    request_an_analysis,
)
from wordwinnow.domain.cefr import (
    CefrLevel,
    LevelAssessment,
    LevelSource,
)
from wordwinnow.domain.dictionary import (
    License,
    LookupOutcome,
    Provenance,
    SelectedDefinition,
)
from wordwinnow.domain.document import (
    Document,
    DocumentOrigin,
    Reference,
)
from wordwinnow.domain.identifiers import (
    AnalysisId,
)
from wordwinnow.domain.language import (
    PartOfSpeech,
)
from wordwinnow.domain.learner import (
    LearnerProfile,
)
from wordwinnow.domain.senses import (
    LexicalSense,
)
from wordwinnow.domain.study import (
    DictionaryInformation,
    StudyItem,
    StudyTier,
)
from wordwinnow.domain.vocabulary import (
    VocabularyItem,
)
from wordwinnow.infrastructure.dictionary.wire import (
    FailureReason,
)
from wordwinnow.infrastructure.settings import (
    Settings,
)
from wordwinnow.services.cli import (
    commands,
    main,
)
from wordwinnow.services.cli.intake_client import (
    WatchedAnalysis,
)
from wordwinnow.services.cli.main import (
    app,
)
from wordwinnow.services.cli.report import (
    meaning_of,
    render_cards,
    render_figures,
    render_footer,
    render_items,
    render_listing,
    render_summary,
    select_items,
    tier_counts,
    to_csv,
    to_json,
    visible,
)
from wordwinnow.services.cli.terminal_text import (
    keep_cells_on,
)
from wordwinnow.services.intake.schemas import (
    AnalysisOut,
    AnalysisRequest,
)
from wordwinnow.services.progress import (
    UNWATCHED,
    AnalysisProgress,
    DictionaryWatch,
)

_EPOCH: Final = datetime(
    year=1970,
    month=1,
    day=1,
    tzinfo=UTC,
)

_PROFILE: Final = LearnerProfile(
    level=CefrLevel.B1,
    target_level=CefrLevel.B2,
)


# NOTE:
# The lemma, its tier, and the level that put it there are what a case is about; the dictionary and the senses are
# absent unless a case is about them.
def _item(
    lemma: str,
    tier: StudyTier,
    level: CefrLevel,
    /,
    *,
    example_sentence: str,
    dictionary: DictionaryInformation | None = None,
    senses: tuple[LexicalSense, ...] = (),
) -> StudyItem:
    return StudyItem(
        item=VocabularyItem(
            lemma=lemma,
            part_of_speech=PartOfSpeech.NOUN,
            occurrence_count=2,
            example_sentence=example_sentence,
        ),
        zipf_frequency=4.0,
        level=LevelAssessment(
            level=level,
            source=LevelSource.REFERENCE_LIST,
        ),
        tier=tier,
        dictionary=dictionary,
        senses=senses,
    )


_FOUND: Final = DictionaryInformation(
    outcome=LookupOutcome.FOUND,
    failure_reason=None,
    phonetic="/mɑːsk/",
    definitions=(
        SelectedDefinition(
            text="A covering that hides the face.",
            example=None,
            part_of_speech_matched=True,
            provenance=Provenance(
                license=License(
                    name="CC BY-SA 3.0",
                    url="https://creativecommons.org/licenses/by-sa/3.0",
                ),
                source_urls=("https://example.com/mask",),
            ),
        ),
    ),
)

_UNAVAILABLE: Final = DictionaryInformation(
    outcome=LookupOutcome.UNAVAILABLE,
    failure_reason="timed_out",
    phonetic=None,
    definitions=(),
)

# NOTE:
# WordNet 3.0's first sense of `treachery`, with its real relations.
_PERFIDY: Final = LexicalSense(
    key="perfidy.n.01",
    part_of_speech=PartOfSpeech.NOUN,
    gloss="betrayal of a trust",
    example=None,
    synonyms=(
        "perfidy",
        "perfidiousness",
    ),
    hypernyms=("disloyalty",),
    antonyms=(),
    usage_count=1,
    hyponym_count=1,
    category="noun.attribute",
)

# NOTE:
# WordNet 3.0's two senses of `landau`, in its own order: the physicist first, though the story means the carriage.
_LANDAU_THE_PHYSICIST: Final = LexicalSense(
    key="landau.n.01",
    part_of_speech=PartOfSpeech.NOUN,
    gloss="Soviet physicist who worked on low temperature physics (1908-1968)",
    example=None,
    synonyms=("Lev Davidovich Landau",),
    hypernyms=(),
    antonyms=(),
    usage_count=0,
    hyponym_count=0,
    category="noun.person",
    is_instance=True,
)

_LANDAU_THE_CARRIAGE: Final = LexicalSense(
    key="landau.n.02",
    part_of_speech=PartOfSpeech.NOUN,
    gloss=(
        "a four-wheel covered carriage with a roof divided into two parts (front and back) that can be let down "
        "separately"
    ),
    example=None,
    synonyms=(),
    hypernyms=("carriage",),
    antonyms=(),
    usage_count=0,
    hyponym_count=0,
    category="noun.artifact",
)

# NOTE:
# Watson's own sentence from the story, the one place it uses the word.
_TREACHERY_SENTENCE: Final = (
    "And yet it would be the blackest treachery to Holmes to draw back now from the part which he had entrusted to "
    "me."
)

_LANDAU: Final = StudyItem(
    item=VocabularyItem(
        lemma="landau",
        part_of_speech=PartOfSpeech.NOUN,
        occurrence_count=4,
        example_sentence="Holmes saw a neat little landau, the coachman with his coat only half-buttoned.",
    ),
    zipf_frequency=2.1,
    level=LevelAssessment(
        level=CefrLevel.C2,
        source=LevelSource.MODEL,
    ),
    tier=StudyTier.STRETCH,
    dictionary=_UNAVAILABLE,
    senses=(
        _LANDAU_THE_PHYSICIST,
        _LANDAU_THE_CARRIAGE,
    ),
)

_ITEMS: Final = (
    _item(
        "mask",
        StudyTier.FOCUS,
        CefrLevel.B2,
        example_sentence="The King wore a black mask.",
        dictionary=_FOUND,
    ),
    _item(
        "treachery",
        StudyTier.STRETCH,
        CefrLevel.C2,
        example_sentence=_TREACHERY_SENTENCE,
        dictionary=_UNAVAILABLE,
        senses=(_PERFIDY,),
    ),
    _item(
        "window",
        StudyTier.REVIEW,
        CefrLevel.A1,
        example_sentence="Holmes glanced out of the window.",
        dictionary=_UNAVAILABLE,
    ),
    _item(
        "photograph",
        StudyTier.KNOWN,
        CefrLevel.A2,
        example_sentence="Irene Adler kept the photograph.",
    ),
)


_DOCUMENT: Final = Document(
    title="a-scandal-in-bohemia",
    text="Irene Adler kept the photograph.",
    origin=DocumentOrigin.CUSTOM_TEXT,
    reference="a-scandal-in-bohemia.txt",
)


def _completed(
    *,
    document: Document = _DOCUMENT,
    include_dictionary: bool = True,
    items: tuple[StudyItem, ...] = _ITEMS,
    profile: LearnerProfile = _PROFILE,
) -> Analysis:
    analysis = request_an_analysis(
        document=document,
        profile=profile,
        options=AnalysisOptions(
            include_dictionary=include_dictionary,
        ),
        at=_EPOCH,
    )

    analysis.start(
        at=_EPOCH,
    )

    analysis.complete(
        at=_EPOCH,
        items=items,
        stage_timings=(
            StageTiming(
                stage=Stage.WINNOWING,
                seconds=0.5,
            ),
        ),
    )

    return analysis


def _unfinished(
    *,
    status: AnalysisStatus,
    reason: str = "RuntimeError: foo",
) -> Analysis:
    analysis = request_an_analysis(
        document=_DOCUMENT,
        profile=_PROFILE,
        options=AnalysisOptions(),
        at=_EPOCH,
    )

    if status is not AnalysisStatus.REQUESTED:
        analysis.start(
            at=_EPOCH,
        )

    if status is AnalysisStatus.FAILED:
        analysis.fail(
            at=_EPOCH,
            reason=reason,
        )

    return analysis


def _words(
    text: str,
    /,
) -> str:
    return " ".join(
        text.split(),
    )


def _render(
    analysis: Analysis,
    /,
    *,
    remote: bool = False,
    width: int = 200,
) -> str:
    """
    What a learner reads for `analysis` at `width`: the header, the tables,
    and the footer.
    """

    console = Console(
        width=width,
        record=True,
    )

    render_summary(
        analysis=analysis,
        remote=remote,
        console=console,
    )

    render_items(
        analysis=analysis,
        items=analysis.items,
        console=console,
    )

    render_footer(
        analysis=analysis,
        items=analysis.items,
        available=len(
            analysis.items,
        ),
        remote=remote,
        console=console,
    )

    return console.export_text()


def _figures(
    analysis: Analysis,
    /,
) -> str:
    console = Console(
        width=200,
        record=True,
    )

    render_figures(
        analysis=analysis,
        console=console,
    )

    return console.export_text()


@final
class TestSelection:
    def test_tiers_are_counted_and_selected(
        self,
    ) -> None:
        counts = tier_counts(
            items=_ITEMS,
        )

        assert counts[StudyTier.FOCUS] == 1

        assert counts[StudyTier.REVIEW] == 1

        assert tuple(
            study_item.item.lemma
            for study_item in select_items(
                items=_ITEMS,
                tiers=(
                    StudyTier.FOCUS,
                    StudyTier.STRETCH,
                ),
                limit=1,
            )
        ) == ("mask",)


@final
class TestRendering:
    def test_the_report_shows_the_meaning_the_fallback_gloss_and_the_failure(
        self,
    ) -> None:
        analysis = _completed()

        text = _render(
            analysis,
        )

        assert "A covering that hides the face." in text

        assert "betrayal of a trust (WordNet; dictionary unavailable)" in text

        # NOTE:
        # The table has no column of related words, which the cards hold, so a word's relations are not in it.
        assert "perfidiousness" not in text

        assert "unknown: the dictionary was unavailable (timed out)" in text

        assert "timed_out" not in text

        assert "2 words to study: 1 FOCUS, 1 STRETCH; 1 REVIEW, below B1" in _words(
            text,
        )

        assert "B1, working toward B2, no known words" in _words(
            text,
        )

        figures = _figures(
            analysis,
        )

        assert "winnowing=0.50s" in figures

        assert "reference list 4, model 0, frequency heuristic 0" in figures

        assert "asked about 3 of 4 items: found 1, not found 0, unavailable 2" in figures

        assert (
            "Definitions shown under CC BY-SA 3.0 (https://creativecommons.org/licenses/by-sa/3.0); --detail gives "
            "each one's source."
        ) in text

    def test_the_dictionary_line_is_absent_when_the_analysis_did_not_ask_the_dictionary(
        self,
    ) -> None:
        analysis = _completed(
            include_dictionary=False,
        )

        text = _render(
            analysis,
        )

        assert "2 words to study: 1 FOCUS, 1 STRETCH; 1 REVIEW, below B1" in _words(
            text,
        )

        assert "asked about" not in _figures(
            analysis,
        )

        assert "Dictionary" not in text

    def test_a_dictionary_without_a_page_per_word_is_credited_by_its_license_alone(
        self,
    ) -> None:
        console = Console(
            width=200,
            record=True,
        )

        render_items(
            analysis=_completed(),
            items=(
                _item(
                    "mask",
                    StudyTier.FOCUS,
                    CefrLevel.B2,
                    example_sentence="The King wore a black mask.",
                    dictionary=DictionaryInformation(
                        outcome=LookupOutcome.FOUND,
                        failure_reason=None,
                        phonetic=None,
                        definitions=(
                            SelectedDefinition(
                                text="a covering to disguise or conceal the face",
                                example=None,
                                part_of_speech_matched=True,
                                provenance=Provenance(
                                    license=License(
                                        name="WordNet 3.0 license",
                                        url="https://wordnet.princeton.edu/license-and-commercial-use",
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
            console=console,
        )

        assert (
            "Definitions shown under WordNet 3.0 license (https://wordnet.princeton.edu/license-and-commercial-use)."
        ) in console.export_text()

    def test_a_refused_lookup_of_a_word_wordnet_lacks_reads_as_unknown_and_never_as_its_meaning(
        self,
    ) -> None:
        # NOTE:
        # The row dogfooding found: a word WordNet does not hold, looked up while the dictionary's circuit was open,
        # so neither the dictionary nor WordNet gives it a meaning.
        refused = _item(
            "extraordinaires",
            StudyTier.FOCUS,
            CefrLevel.C2,
            example_sentence="The scientists were extraordinaires.",
            dictionary=DictionaryInformation(
                outcome=LookupOutcome.UNAVAILABLE,
                failure_reason=FailureReason.CIRCUIT_OPEN,
                phonetic=None,
                definitions=(),
            ),
        )

        for render in (
            partial(
                render_items,
                analysis=_completed(),
            ),
            render_cards,
        ):
            console = Console(
                width=200,
                record=True,
            )

            render(
                items=(refused,),
                console=console,
            )

            text = console.export_text(
                clear=False,
            )

            assert "unknown: the dictionary was unavailable (circuit open)" in text

            assert "circuit_open" not in text

            assert "dictionary unavailable" not in text

            # NOTE:
            # Set apart from any meaning: the line is dim and italic, whatever the highlighter makes of its
            # parentheses.
            assert (
                '<span style="color: #7f7f7f; text-decoration-color: #7f7f7f; font-style: italic">unknown: the '
                "dictionary was unavailable"
            ) in console.export_html(
                inline_styles=True,
            )

    def test_every_reason_a_lookup_went_unanswered_is_said_in_words_as_an_unknown_meaning(
        self,
    ) -> None:
        said = {
            FailureReason.CIRCUIT_OPEN: "circuit open",
            FailureReason.TIMED_OUT: "timed out",
            FailureReason.TRANSPORT_ERROR: "transport error",
            FailureReason.RATE_LIMITED: "rate limited",
            FailureReason.PROVIDER_ERROR: "provider error",
            FailureReason.INVALID_RESPONSE: "invalid response",
        }

        assert said.keys() == frozenset(
            FailureReason,
        )

        for (
            reason,
            words,
        ) in said.items():
            assert (
                meaning_of(
                    study_item=_item(
                        "window",
                        StudyTier.REVIEW,
                        CefrLevel.A1,
                        example_sentence="Holmes glanced out of the window.",
                        dictionary=DictionaryInformation(
                            outcome=LookupOutcome.UNAVAILABLE,
                            failure_reason=reason,
                            phonetic=None,
                            definitions=(),
                        ),
                    ),
                )
                == f"unknown: the dictionary was unavailable ({words})"
            )

    def test_a_missing_entry_an_unavailable_dictionary_and_no_dictionary_each_read_differently(
        self,
    ) -> None:
        def meaning(
            dictionary: DictionaryInformation | None,
            /,
        ) -> str:
            return meaning_of(
                study_item=_item(
                    "window",
                    StudyTier.REVIEW,
                    CefrLevel.A1,
                    example_sentence="Holmes glanced out of the window.",
                    dictionary=dictionary,
                ),
            )

        assert (
            meaning(
                DictionaryInformation(
                    outcome=LookupOutcome.NOT_FOUND,
                    failure_reason=None,
                    phonetic=None,
                    definitions=(),
                ),
            ),
            meaning(
                _UNAVAILABLE,
            ),
            meaning(
                None,
            ),
        ) == (
            "no definition found",
            "unknown: the dictionary was unavailable (timed out)",
            "no noun meaning in WordNet",
        )

    def test_a_definition_keeps_its_square_brackets_in_the_table_and_on_the_card(
        self,
    ) -> None:
        bracketed = _item(
            "mask",
            StudyTier.FOCUS,
            CefrLevel.B2,
            example_sentence="The King wore a black mask.",
            dictionary=DictionaryInformation(
                outcome=LookupOutcome.FOUND,
                failure_reason=None,
                phonetic=None,
                definitions=(
                    SelectedDefinition(
                        text="A covering [chiefly for the face] that hides who wears it.",
                        example=None,
                        part_of_speech_matched=True,
                    ),
                ),
            ),
        )

        for render in (
            partial(
                render_items,
                analysis=_completed(),
            ),
            render_cards,
        ):
            console = Console(
                width=200,
                record=True,
            )

            render(
                items=(bracketed,),
                console=console,
            )

            assert "A covering [chiefly for the face] that hides who wears it." in console.export_text()

    def test_an_unavailable_lookup_exports_an_empty_meaning_and_keeps_its_outcome_typed(
        self,
    ) -> None:
        analysis = _completed()

        window = loads(
            s=to_json(
                analysis=analysis,
            ),
        )["items"][2]

        assert (
            window["lemma"],
            window["gloss"],
            window["dictionary"]["outcome"],
            window["dictionary"]["failure_reason"],
        ) == (
            "window",
            None,
            "unavailable",
            "timed_out",
        )

        (
            header,
            *rows,
        ) = reader(
            to_csv(
                items=analysis.items,
            ).splitlines(),
        )

        row = dict(
            zip(
                header,
                rows[2],
                strict=True,
            ),
        )

        assert (
            row["lemma"],
            row["meaning"],
            row["meaning_source"],
        ) == (
            "window",
            "",
            "",
        )

        assert not any("timed" in cell or "unavailable" in cell for cell in rows[2])

    def test_the_cards_show_the_pronunciation_the_relations_and_the_sentence(
        self,
    ) -> None:
        console = Console(
            width=200,
            record=True,
        )

        render_cards(
            items=_ITEMS,
            console=console,
        )

        text = console.export_text()

        assert "/mɑːsk/" in text

        assert "same as perfidy, perfidiousness" in text

        assert "disloyalty" not in text

        assert (
            "from https://example.com/mask under CC BY-SA 3.0 (https://creativecommons.org/licenses/by-sa/3.0)"
        ) in text

        assert f"in the text   {_TREACHERY_SENTENCE}" in text

    def test_a_card_numbers_a_kind_of_thing_before_a_name_after_the_sentence(
        self,
    ) -> None:
        console = Console(
            width=300,
            record=True,
        )

        render_cards(
            items=(_LANDAU,),
            console=console,
        )

        text = console.export_text()

        assert (
            text.index(
                "in the text   Holmes saw a neat little landau",
            )
            < text.index(
                "WordNet       1  a four-wheel covered carriage",
            )
            < text.index(
                "2  Soviet physicist",
            )
        )

        assert "carriage" in text

        assert "< carriage" not in text

        assert (
            "2  Soviet physicist who worked on low temperature physics (1908-1968) (a name)  "
            "same as Lev Davidovich Landau"
        ) in text

    def test_the_dictionary_s_further_definitions_are_listed_with_their_source_and_part_of_speech(
        self,
    ) -> None:
        console = Console(
            width=200,
            record=True,
        )

        render_cards(
            items=(
                _item(
                    "mask",
                    StudyTier.FOCUS,
                    CefrLevel.B2,
                    example_sentence="The King wore a black mask.",
                    dictionary=replace(
                        _FOUND,
                        definitions=(
                            *_FOUND.definitions,
                            SelectedDefinition(
                                text="To hide the face with a covering.",
                                example=None,
                                part_of_speech_matched=False,
                            ),
                        ),
                    ),
                    senses=(_PERFIDY,),
                ),
            ),
            console=console,
        )

        text = console.export_text()

        assert "dictionary    1  A covering that hides the face." in text

        assert "   2  To hide the face with a covering. (other part of speech)" in text

        assert "   3  betrayal of a trust  same as perfidy, perfidiousness" in text

        assert (
            "  definition 1: from https://example.com/mask under CC BY-SA 3.0 "
            "(https://creativecommons.org/licenses/by-sa/3.0)"
        ) in text

        assert "  definition 2: no page or license recorded" in text

    def test_the_table_says_once_that_the_cards_hold_the_other_meanings(
        self,
    ) -> None:
        hint = "Each word shows one meaning, which may not be the one the text uses; --detail lists the others."

        with_others = Console(
            width=200,
            record=True,
        )

        render_items(
            analysis=_completed(),
            items=(
                _LANDAU,
                _LANDAU,
            ),
            console=with_others,
        )

        without_others = Console(
            width=200,
            record=True,
        )

        render_items(
            analysis=_completed(),
            items=_ITEMS,
            console=without_others,
        )

        assert (
            with_others.export_text().count(
                hint,
            )
            == 1
        )

        assert hint not in without_others.export_text()

    def test_a_borrowed_text_is_attributed_linked_and_exported_without_its_sentences(
        self,
    ) -> None:
        analysis = _completed()

        borrowed = reconstitute(
            id=analysis.id,
            document=Document(
                title=analysis.document.title,
                text=analysis.document.text,
                origin=DocumentOrigin.NEW_YORK_TIMES,
                reference="rss/Science",
                attribution="Data provided by The New York Times",
                references=(
                    Reference(
                        title="A cab waits at the door",
                        url="https://example.com/photograph",
                    ),
                ),
                retention=timedelta(
                    hours=24,
                ),
            ),
            profile=analysis.profile,
            options=analysis.options,
            requested_at=analysis.requested_at,
            status=analysis.status,
            started_at=analysis.started_at,
            finished_at=analysis.finished_at,
            failure_reason=None,
            stage_timings=analysis.stage_timings,
            items=analysis.items,
        )

        text = _render(
            borrowed,
        )

        assert "Data provided by The New York Times" in text

        assert "A cab waits at the door: https://example.com/photograph" in text

        assert "kept for a day" in text

        payload = loads(
            s=to_json(
                analysis=borrowed,
            ),
        )

        assert payload["document"]["text"] == ""

        assert payload["document"]["attribution"] == "Data provided by The New York Times"

        assert frozenset(item["example_sentence"] for item in payload["items"]) == frozenset(
            ("",),
        )

        assert tuple(item["lemma"] for item in payload["items"]) == (
            "mask",
            "treachery",
            "window",
            "photograph",
        )

        csv_text = to_csv(
            items=borrowed.items,
            with_sentences=False,
        )

        assert _TREACHERY_SENTENCE not in csv_text

        assert "mask" in csv_text

        assert "Data provided by The New York Times" not in _render(
            analysis,
        )

    def test_json_and_csv_carry_every_item(
        self,
    ) -> None:
        analysis = _completed()

        payload = loads(
            s=to_json(
                analysis=analysis,
            ),
        )

        assert payload["status"] == "completed"

        assert tuple(entry["lemma"] for entry in payload["items"]) == (
            "mask",
            "treachery",
            "window",
            "photograph",
        )

        assert payload["items"][1]["dictionary"]["failure_reason"] == "timed_out"

        assert payload["items"][1]["gloss"]["source"] == "lexical_network"

        assert payload["profile"]["target_level"] == "B2"

        landau = _completed(
            items=(_LANDAU,),
        )

        landau_payload = loads(
            s=to_json(
                analysis=landau,
            ),
        )

        assert tuple(sense["is_instance"] for sense in landau_payload["items"][0]["senses"]) == (
            True,
            False,
        )

        assert (
            AnalysisOut.model_validate(
                obj=landau_payload,
            ).to_domain()
            == landau
        )

        assert (
            AnalysisOut.model_validate(
                obj=payload,
            ).to_domain()
            == analysis
        )

        csv_text = to_csv(
            items=analysis.items,
        )

        lines = csv_text.splitlines()

        assert lines[0].startswith(
            "tier,lemma,",
        )

        assert (
            len(
                lines,
            )
            == 5
        )

        assert "lexical_network" in lines[2]

        assert "meaning,meaning_source,meaning_url,meaning_license,meaning_license_url,phonetic" in lines[0]

        assert lines[1].endswith(
            ",A covering that hides the face.,dictionary,https://example.com/mask,CC BY-SA 3.0,"
            "https://creativecommons.org/licenses/by-sa/3.0,/mɑːsk/,",
        )


# NOTE:
# Words of three letters or fewer, so that a meaning of them can wrap in the narrowest column the tests draw without
# any word of it folding; the lemma is longer than every column of the table but the meaning's.
_LONG_MEANING: Final = " ".join(
    (
        "foo",
        "bar",
        "baz",
        "qux",
    )
    * 12,
)

# NOTE:
# The multiplication sign before a count, spelled by name because the linter's confusables rule reads the character as
# the letter x.
_TIMES: Final = "\N{MULTIPLICATION SIGN}"

_LONG_LEMMA: Final = "foobarbazquxfoobar"

_WIDTHS: Final = (
    60,
    80,
    100,
    120,
)

_PLAIN_KNOWN: Final = LearnerProfile(
    level=CefrLevel.B1,
    target_level=CefrLevel.B2,
    known_lemmas=frozenset(
        ("foo",),
    ),
)


def _sense(
    gloss: str,
    /,
    *,
    example: str | None = None,
) -> LexicalSense:
    return LexicalSense(
        key="foo.n.01",
        part_of_speech=PartOfSpeech.NOUN,
        gloss=gloss,
        example=example,
        synonyms=(),
        hypernyms=(),
        antonyms=(),
        usage_count=1,
        hyponym_count=0,
        category="noun.attribute",
    )


def _from(
    study_item: StudyItem,
    source: LevelSource,
    /,
) -> StudyItem:
    return replace(
        study_item,
        level=LevelAssessment(
            level=study_item.level.level,
            source=source,
        ),
    )


def _defined(
    text: str,
    /,
    *,
    provenance: Provenance | None = None,
) -> DictionaryInformation:
    return DictionaryInformation(
        outcome=LookupOutcome.FOUND,
        failure_reason=None,
        phonetic=None,
        definitions=(
            SelectedDefinition(
                text=text,
                example=None,
                part_of_speech_matched=True,
                provenance=provenance,
            ),
        ),
    )


# NOTE:
# Every tier, every level source, a lemma and a meaning longer than the other columns, a dictionary that answered with
# a link to its source, one that did not, and a word nothing has a meaning for.
_EVERYTHING: Final = (
    _item(
        _LONG_LEMMA,
        StudyTier.FOCUS,
        CefrLevel.B2,
        example_sentence=_LONG_MEANING,
        dictionary=_defined(
            _LONG_MEANING,
            provenance=Provenance(
                license=License(
                    name="foo",
                    url="https://example.com/license",
                ),
                source_urls=("https://example.com/foo",),
            ),
        ),
        senses=(
            _sense(
                _LONG_MEANING,
            ),
            _sense(
                _LONG_MEANING,
            ),
        ),
    ),
    _from(
        _item(
            "bar",
            StudyTier.FOCUS,
            CefrLevel.B2,
            example_sentence=_LONG_MEANING,
            dictionary=_UNAVAILABLE,
            senses=(
                _sense(
                    _LONG_MEANING,
                ),
            ),
        ),
        LevelSource.MODEL,
    ),
    _from(
        _item(
            "baz",
            StudyTier.STRETCH,
            CefrLevel.C1,
            example_sentence="foo bar baz",
            dictionary=_defined(
                "foo bar",
            ),
        ),
        LevelSource.FREQUENCY_HEURISTIC,
    ),
    _item(
        "qux",
        StudyTier.REVIEW,
        CefrLevel.A1,
        example_sentence="foo bar baz",
        senses=(
            _sense(
                "foo bar baz",
            ),
        ),
    ),
    _item(
        "foo",
        StudyTier.KNOWN,
        CefrLevel.A2,
        example_sentence="foo bar baz",
    ),
)


def _summaries(
    *,
    titles: tuple[tuple[str, DocumentOrigin], ...],
) -> tuple[AnalysisSummary, ...]:
    return tuple(
        AnalysisSummary(
            analysis_id=AnalysisId.new(),
            title=title,
            origin=origin,
            learner_level=CefrLevel.A2,
            status=AnalysisStatus.COMPLETED,
            requested_at=_EPOCH,
            item_count=1508,
            study_count=1144,
        )
        for (
            title,
            origin,
        ) in titles
    )


def _widest(
    text: str,
    /,
) -> int:
    """
    How wide the widest line of `text` is, a line that holds a link left out,
    since the report lets the terminal wrap that one.
    """

    return max(
        (
            len(
                line.rstrip(),
            )
            for line in text.splitlines()
            if "://" not in line
        ),
        default=0,
    )


def _first_column(
    text: str,
    /,
) -> str:
    """
    The first column of a table of one word, its pieces joined: the part of
    each line between the table's left edge and the part of speech.
    """

    lines = tuple(
        line
        for line in text.splitlines()
        if line.startswith(
            " ",
        )
    )

    first = next(line for line in lines if " noun " in line)

    width = (
        first.index(
            " noun ",
        )
        - 2
    )

    return "".join(line[1 : 1 + width].strip() for line in lines)


@final
class TestNothingIsCut:
    @mark.parametrize(
        argnames="width",
        argvalues=_WIDTHS,
    )
    @mark.parametrize(
        argnames="render",
        argvalues=(
            partial(
                render_items,
                analysis=_completed(
                    items=_EVERYTHING,
                    profile=_PLAIN_KNOWN,
                ),
            ),
            render_cards,
        ),
        ids=(
            "table",
            "cards",
        ),
    )
    def test_no_cell_ends_in_an_ellipsis_and_no_word_is_lost_at_four_widths(
        self,
        *,
        render: Callable[..., None],
        width: int,
    ) -> None:
        console = Console(
            width=width,
            record=True,
        )

        render(
            items=_EVERYTHING,
            console=console,
        )

        text = console.export_text()

        assert "…" not in text

        collapsed = _words(
            text,
        )

        assert _LONG_LEMMA in collapsed

        assert all(word in collapsed for word in _LONG_MEANING.split())

        assert _LONG_MEANING in collapsed

        if width >= 80:
            assert (
                _widest(
                    text,
                )
                <= width
            )

    def test_a_word_longer_than_the_line_folds_and_keeps_every_character(
        self,
    ) -> None:
        lemma = "foo" * 34

        console = Console(
            width=60,
            record=True,
        )

        render_items(
            analysis=_completed(),
            items=(
                _item(
                    lemma,
                    StudyTier.FOCUS,
                    CefrLevel.B2,
                    example_sentence="foo bar baz",
                    senses=(
                        _sense(
                            _LONG_MEANING,
                        ),
                    ),
                ),
            ),
            console=console,
        )

        text = console.export_text()

        assert "…" not in text

        assert (
            _first_column(
                text,
            )
            == lemma
        )

        assert (
            _widest(
                text,
            )
            <= 60
        )


def _header(
    analysis: Analysis,
    /,
    *,
    remote: bool = False,
) -> str:
    console = Console(
        width=200,
        record=True,
    )

    render_summary(
        analysis=analysis,
        remote=remote,
        console=console,
    )

    return _words(
        console.export_text(),
    )


def _marked_table(
    sources: tuple[LevelSource, ...],
    /,
) -> str:
    """
    A table of one word for each of `sources`, as its level came from it.
    """

    items = tuple(
        _from(
            _item(
                "foo",
                StudyTier.FOCUS,
                CefrLevel.B2,
                example_sentence="foo",
            ),
            source,
        )
        for source in sources
    )

    console = Console(
        width=200,
        record=True,
    )

    render_items(
        analysis=_completed(
            items=items,
        ),
        items=items,
        console=console,
    )

    return console.export_text()


def _read_from_standard_input(
    text: str,
    /,
) -> Document:
    return Document(
        title="standard input",
        text=text,
        origin=DocumentOrigin.CUSTOM_TEXT,
        reference="stdin",
    )


@final
class TestTheHeader:
    def test_a_text_from_standard_input_is_named_by_its_first_nine_words(
        self,
    ) -> None:
        ten = "foo bar baz foo bar baz foo bar baz qux"

        nine = "foo bar baz foo bar baz foo bar baz"

        beginning = _header(
            _completed(
                document=_read_from_standard_input(
                    ten,
                ),
            ),
        )

        whole = _header(
            _completed(
                document=_read_from_standard_input(
                    nine,
                ),
            ),
        )

        short = _header(
            _completed(
                document=_read_from_standard_input(
                    "foo\nbar\u2028baz\u2029qux",
                ),
            ),
        )

        assert beginning.startswith(
            f"Text read from standard input, beginning “{nine}” Learner",
        )

        assert whole.startswith(
            f"Text read from standard input, “{nine}” Learner",
        )

        assert short.startswith(
            "Text read from standard input, “foo bar baz qux” Learner",
        )

        assert "custom_text" not in beginning

        assert "stdin" not in beginning

    def test_a_file_is_named_by_its_title_and_never_by_its_origin(
        self,
    ) -> None:
        header = _header(
            _completed(),
        )

        assert header.startswith(
            "Text a-scandal-in-bohemia Learner",
        )

        assert "custom_text" not in header

        assert "a-scandal-in-bohemia.txt" not in header

    def test_a_borrowed_text_keeps_its_attribution_and_links_each_whole_on_a_line(
        self,
    ) -> None:
        link = "https://example.com/" + "foo" * 40

        borrowed = _completed(
            document=Document(
                title="foo",
                text="bar",
                origin=DocumentOrigin.NEW_YORK_TIMES,
                reference="rss/bar",
                attribution="Data provided by The New York Times",
                references=(
                    Reference(
                        title="bar",
                        url=link,
                    ),
                ),
                retention=timedelta(
                    hours=24,
                ),
            ),
        )

        console = Console(
            width=80,
            record=True,
        )

        render_summary(
            analysis=borrowed,
            remote=False,
            console=console,
        )

        lines = tuple(line.rstrip() for line in console.export_text().splitlines())

        assert "Data provided by The New York Times" in lines

        assert f"  bar: {link}" in lines

        assert "This text may be kept for a day; the analysis is deleted after that." in lines

    @mark.parametrize(
        argnames=(
            "known",
            "said",
        ),
        argvalues=(
            (
                (),
                "no known words",
            ),
            (
                ("foo",),
                "1 known word",
            ),
            (
                (
                    "foo",
                    "bar",
                ),
                "2 known words",
            ),
        ),
    )
    def test_the_learner_line_counts_the_known_words(
        self,
        *,
        known: tuple[str, ...],
        said: str,
    ) -> None:
        header = _header(
            _completed(
                profile=LearnerProfile(
                    level=CefrLevel.B1,
                    target_level=CefrLevel.B2,
                    known_lemmas=frozenset(
                        known,
                    ),
                ),
            ),
        )

        assert f"Learner B1, working toward B2, {said}" in header

    def test_found_counts_the_words_to_study_and_names_the_known_words_only_when_there_are_some(
        self,
    ) -> None:
        without = _header(
            _completed(),
        )

        with_known = _header(
            _completed(
                profile=_PLAIN_KNOWN,
            ),
        )

        assert "Found 2 words to study: 1 FOCUS, 1 STRETCH; 1 REVIEW, below B1" in without

        assert "KNOWN" not in without

        assert (
            "Found 2 words to study: 1 FOCUS, 1 STRETCH; 1 REVIEW, below B1; 1 KNOWN, words you said you know"
            in with_known
        )

    def test_found_says_one_word_to_study_and_writes_thousands_with_a_comma(
        self,
    ) -> None:
        one = _header(
            _completed(
                items=(_ITEMS[0],),
            ),
        )

        many = _header(
            _completed(
                items=tuple(
                    _item(
                        "foo",
                        StudyTier.FOCUS,
                        CefrLevel.B2,
                        example_sentence="foo",
                    )
                    for _ in range(
                        1_144,
                    )
                ),
            ),
        )

        assert "Found 1 word to study: 1 FOCUS, 0 STRETCH; 0 REVIEW, below B1" in one

        assert "Found 1,144 words to study: 1,144 FOCUS, 0 STRETCH; 0 REVIEW, below B1" in many

    def test_found_says_so_when_a_text_has_nothing_to_study(
        self,
    ) -> None:
        header = _header(
            _completed(
                items=(),
            ),
        )

        assert "Found no words to study: the text holds only function words, names, and numbers" in header


@final
class TestTheStatuses:
    @mark.parametrize(
        argnames="remote",
        argvalues=(
            False,
            True,
        ),
        ids=(
            "local",
            "remote",
        ),
    )
    @mark.parametrize(
        argnames=(
            "status",
            "said",
        ),
        argvalues=(
            (
                AnalysisStatus.REQUESTED,
                "requested, not finished yet",
            ),
            (
                AnalysisStatus.PROCESSING,
                "processing, not finished yet",
            ),
        ),
    )
    def test_an_unfinished_analysis_says_it_is_not_finished_yet_in_place_of_found(
        self,
        *,
        status: AnalysisStatus,
        said: str,
        remote: bool,
    ) -> None:
        header = _header(
            _unfinished(
                status=status,
            ),
            remote=remote,
        )

        assert f"Status {said}" in header

        assert "Found" not in header

    @mark.parametrize(
        argnames="remote",
        argvalues=(
            False,
            True,
        ),
        ids=(
            "local",
            "remote",
        ),
    )
    def test_an_interrupted_analysis_says_how_to_run_it_again(
        self,
        *,
        remote: bool,
    ) -> None:
        analysis = _unfinished(
            status=AnalysisStatus.FAILED,
            reason="processing was interrupted",
        )

        header = _header(
            analysis,
            remote=remote,
        )

        command = "wordwinnow analyze --remote" if remote else "wordwinnow analyze"

        assert f"Status failed: processing was interrupted; run {command} on the text again" in header

        assert "Found" not in header

    @mark.parametrize(
        argnames="remote",
        argvalues=(
            False,
            True,
        ),
        ids=(
            "local",
            "remote",
        ),
    )
    @mark.parametrize(
        argnames=(
            "reason",
            "code",
        ),
        argvalues=(
            (
                "RuntimeError: foo",
                ", code RuntimeError",
            ),
            (
                "foo",
                "",
            ),
        ),
        ids=(
            "with a code",
            "without one",
        ),
    )
    def test_any_other_failure_names_only_its_code_and_where_the_whole_reason_is(
        self,
        *,
        reason: str,
        code: str,
        remote: bool,
    ) -> None:
        analysis = _unfinished(
            status=AnalysisStatus.FAILED,
            reason=reason,
        )

        header = _header(
            analysis,
            remote=remote,
        )

        flag = " --remote" if remote else ""

        assert (
            f"Status failed: Wordwinnow met an internal error{code}; run wordwinnow doctor, and if it finds nothing "
            f"missing, report it as an issue with what wordwinnow show {analysis.id}{flag} --view operator prints"
        ) in header

        assert "Found" not in header

        assert ": foo" not in header


@final
class TestTheDictionaryLine:
    def test_the_header_counts_the_words_the_dictionary_did_not_answer_for(
        self,
    ) -> None:
        many = _header(
            _completed(),
        )

        one = _header(
            _completed(
                items=(
                    _ITEMS[0],
                    _ITEMS[1],
                ),
            ),
        )

        assert "Dictionary did not answer for 2 words; WordNet's meaning stands in where WordNet has one" in many

        assert "Dictionary did not answer for 1 word; WordNet's meaning stands in where WordNet has one" in one

    def test_the_header_has_no_dictionary_line_when_it_answered_for_every_word_or_was_not_asked(
        self,
    ) -> None:
        answered = _header(
            _completed(
                items=(_ITEMS[0],),
            ),
        )

        not_asked = _header(
            _completed(
                include_dictionary=False,
            ),
        )

        assert "Dictionary" not in answered

        assert "Dictionary" not in not_asked


@final
class TestTheTiers:
    def test_a_heading_names_each_tier_on_screen_and_what_it_means_for_the_learner(
        self,
    ) -> None:
        text = _render(
            _completed(
                profile=_PLAIN_KNOWN,
            ),
        )

        assert "FOCUS, from B1 to B2: study these first" in text

        assert "STRETCH, above B2: study these next" in text

        assert "REVIEW, below B1: revisit any you are unsure of" in text

        assert "KNOWN, words you said you know" in text

        headings = tuple(
            text.index(
                heading,
            )
            for heading in (
                "\nFOCUS, from B1 to B2: study these first",
                "\nSTRETCH, above B2: study these next",
                "\nREVIEW, below B1: revisit any you are unsure of",
                "\nKNOWN, words you said you know",
            )
        )

        assert headings == tuple(
            sorted(
                headings,
            ),
        )

    def test_a_tier_off_screen_has_no_heading_and_the_table_has_no_tier_or_related_column(
        self,
    ) -> None:
        analysis = _completed()

        console = Console(
            width=200,
            record=True,
        )

        render_items(
            analysis=analysis,
            items=select_items(
                items=analysis.items,
                tiers=(StudyTier.FOCUS,),
                limit=None,
            ),
            console=console,
        )

        text = console.export_text()

        assert "FOCUS, from B1 to B2" in text

        for heading in (
            "STRETCH, above",
            "REVIEW, below",
            "KNOWN, words",
        ):
            assert heading not in text

        for column in (
            "Tier",
            "Related",
        ):
            assert column not in text

        assert "┃" not in text


# TEST:
# Each tier's name on a card, the word that stands for it in `_ITEMS`, and whether the word is struck through.
_TIER_WORDS: Final = (
    (
        "focus",
        "mask",
        False,
    ),
    (
        "stretch",
        "treachery",
        False,
    ),
    (
        "review",
        "window",
        False,
    ),
    (
        "known",
        "photograph",
        True,
    ),
)


def _drawn(
    *,
    cards: bool,
    no_color: bool,
) -> str:
    """
    What a terminal of sixteen colors receives for a report holding one item
    of each tier, as a table or as cards.
    """

    stream = StringIO()

    console = Console(
        color_system="standard",
        force_terminal=True,
        file=stream,
        width=200,
        no_color=no_color,
    )

    analysis = _completed()

    if cards:
        render_cards(
            items=analysis.items,
            console=console,
        )

        return stream.getvalue()

    render_items(
        analysis=analysis,
        items=analysis.items,
        console=console,
    )

    return stream.getvalue()


def _opened(
    drawn: str,
    text: str,
    /,
) -> frozenset[str]:
    """
    The parameters of the escape sequence that opens `text` where it is drawn,
    which must be right before it and be closed right after it.
    """

    escaped = escape(
        pattern=text,
    )

    match = search(
        pattern=rf"\x1b\[([0-9;]*)m{escaped}\x1b\[0m",
        string=drawn,
    )

    assert match is not None, text

    return frozenset(
        match[1].split(
            sep=";",
        ),
    )


def _opened_after(
    drawn: str,
    word: str,
    /,
) -> frozenset[str]:
    """
    The parameters of the escape sequence that opens the part of speech drawn
    after `word` in the table, `noun` for every word of `_ITEMS`.
    """

    escaped = escape(
        pattern=word,
    )

    match = search(
        pattern=rf"{escaped}\x1b\[0m +\x1b\[([0-9;]*)mnoun\x1b\[0m",
        string=drawn,
    )

    assert match is not None, word

    return frozenset(
        match[1].split(
            sep=";",
        ),
    )


@final
class TestEveryTierIsReadTheSameWay:
    @mark.parametrize(
        argnames="cards",
        argvalues=(
            False,
            True,
        ),
    )
    def test_the_report_in_color_is_the_report_under_no_color(
        self,
        *,
        cards: bool,
    ) -> None:
        assert _drawn(
            cards=cards,
            no_color=False,
        ) == _drawn(
            cards=cards,
            no_color=True,
        )

    @mark.parametrize(
        argnames=(
            "tier",
            "word",
            "struck",
        ),
        argvalues=_TIER_WORDS,
    )
    def test_a_word_in_the_table_is_bold_in_every_tier_and_struck_through_when_known(
        self,
        *,
        tier: str,
        word: str,
        struck: bool,
    ) -> None:
        opened = _opened(
            _drawn(
                cards=False,
                no_color=False,
            ),
            word,
        )

        assert "1" in opened, (
            tier,
            opened,
        )

        assert "2" not in opened, (
            tier,
            opened,
        )

        assert ("9" in opened) is struck, (
            tier,
            opened,
        )

    @mark.parametrize(
        argnames=(
            "tier",
            "word",
            "struck",
        ),
        argvalues=_TIER_WORDS,
    )
    def test_a_card_names_its_tier_dim_beside_its_word_bold_and_struck_through_when_known(
        self,
        *,
        tier: str,
        word: str,
        struck: bool,
    ) -> None:
        drawn = _drawn(
            cards=True,
            no_color=False,
        )

        named = _opened(
            drawn,
            tier,
        )

        assert "2" in named, named

        assert "1" not in named, named

        opened = _opened(
            drawn,
            word,
        )

        assert "1" in opened, opened

        assert "2" not in opened, opened

        assert ("9" in opened) is struck, opened

    @mark.parametrize(
        argnames=(
            "tier",
            "word",
            "struck",
        ),
        argvalues=_TIER_WORDS,
    )
    def test_the_part_of_speech_beside_a_word_in_the_table_is_dim_in_every_tier(
        self,
        *,
        tier: str,
        word: str,
        struck: bool,
    ) -> None:
        opened = _opened_after(
            _drawn(
                cards=False,
                no_color=False,
            ),
            word,
        )

        assert opened == frozenset(
            ("2",),
        ), (
            tier,
            opened,
        )

    @mark.parametrize(
        argnames=(
            "tier",
            "word",
        ),
        argvalues=tuple(
            (
                row[0],
                row[1],
            )
            for row in _TIER_WORDS
        ),
    )
    def test_the_facts_after_the_word_on_a_card_stay_plain(
        self,
        *,
        tier: str,
        word: str,
    ) -> None:
        assert f"{word}\x1b[0m  noun  " in _drawn(
            cards=True,
            no_color=False,
        ), tier


@final
class TestTheMarksAndTheirLegend:
    def test_each_mark_has_its_own_level_cell_and_a_reference_list_has_a_space(
        self,
    ) -> None:
        text = _marked_table(
            (
                LevelSource.REFERENCE_LIST,
                LevelSource.MODEL,
                LevelSource.FREQUENCY_HEURISTIC,
            ),
        )

        assert f" B2   {_TIMES}2 " in text

        assert f" B2*  {_TIMES}2 " in text

        assert f" B2~  {_TIMES}2 " in text

    @mark.parametrize(
        argnames=(
            "sources",
            "legend",
        ),
        argvalues=(
            (
                (
                    LevelSource.MODEL,
                    LevelSource.REFERENCE_LIST,
                ),
                "* estimated by the level model; the other levels are from reference lists.",
            ),
            (
                (
                    LevelSource.FREQUENCY_HEURISTIC,
                    LevelSource.REFERENCE_LIST,
                ),
                "~ estimated from the word's frequency in English; the other levels are from reference lists.",
            ),
            (
                (
                    LevelSource.MODEL,
                    LevelSource.FREQUENCY_HEURISTIC,
                    LevelSource.REFERENCE_LIST,
                ),
                "* estimated by the level model, ~ from the word's frequency in English; the other levels are from "
                "reference lists.",
            ),
            (
                (LevelSource.MODEL,),
                "* estimated by the level model.",
            ),
            (
                (LevelSource.FREQUENCY_HEURISTIC,),
                "~ estimated from the word's frequency in English.",
            ),
            (
                (
                    LevelSource.MODEL,
                    LevelSource.FREQUENCY_HEURISTIC,
                ),
                "* estimated by the level model, ~ from the word's frequency in English.",
            ),
        ),
        ids=(
            "model",
            "heuristic",
            "both",
            "only the model",
            "only the heuristic",
            "both, every row marked",
        ),
    )
    def test_the_legend_says_what_the_marks_on_screen_mean(
        self,
        *,
        sources: tuple[LevelSource, ...],
        legend: str,
    ) -> None:
        assert legend in _words(
            _marked_table(
                sources,
            ),
        )

    def test_no_legend_line_is_printed_for_a_mark_off_screen_though_the_analysis_has_one(
        self,
    ) -> None:
        marked = _from(
            _ITEMS[0],
            LevelSource.MODEL,
        )

        analysis = _completed(
            items=(
                _ITEMS[1],
                marked,
            ),
        )

        console = Console(
            width=200,
            record=True,
        )

        render_items(
            analysis=analysis,
            items=(_ITEMS[1],),
            console=console,
        )

        text = console.export_text()

        assert "estimated" not in text

        assert "the other levels" not in text

    @mark.parametrize(
        argnames="sources",
        argvalues=(
            (LevelSource.REFERENCE_LIST,),
            (LevelSource.MODEL,),
            (
                LevelSource.REFERENCE_LIST,
                LevelSource.FREQUENCY_HEURISTIC,
            ),
        ),
        ids=(
            "no mark",
            "every row marked",
            "some rows marked",
        ),
    )
    def test_a_line_under_the_tables_says_what_the_count_and_the_level_mean_and_comes_first(
        self,
        *,
        sources: tuple[LevelSource, ...],
    ) -> None:
        lines = tuple(
            line.rstrip()
            for line in _marked_table(
                sources,
            ).splitlines()
        )

        said = "\N{MULTIPLICATION SIGN}n is how often the text uses the word; each level is the word's CEFR level."

        assert (
            lines.count(
                said,
            )
            == 1
        )

        assert (
            lines[
                lines.index(
                    said,
                )
                - 1
            ]
            == ""
        )

    def test_the_cards_have_no_such_line(
        self,
    ) -> None:
        console = Console(
            width=200,
            record=True,
        )

        render_cards(
            items=_ITEMS,
            console=console,
        )

        assert "how often the text uses the word" not in console.export_text()


@final
class TestTheMeanings:
    def test_no_note_about_the_meanings_is_printed_when_no_row_is_on_screen(
        self,
    ) -> None:
        for analysis in (
            _completed(
                include_dictionary=False,
                items=(),
            ),
            _unfinished(
                status=AnalysisStatus.FAILED,
            ),
        ):
            text = _render(
                analysis,
            )

            assert "Meanings are" not in text

            assert "the dictionary was not asked" not in text

    def test_a_table_without_the_dictionary_leaves_out_the_source_and_says_once_that_every_meaning_is_wordnets(
        self,
    ) -> None:
        analysis = _completed(
            include_dictionary=False,
            items=(
                _ITEMS[1],
                _ITEMS[2],
            ),
        )

        console = Console(
            width=200,
            record=True,
        )

        render_items(
            analysis=analysis,
            items=analysis.items,
            console=console,
        )

        text = console.export_text()

        assert "betrayal of a trust" in text

        assert "(WordNet" not in text

        assert (
            "Meanings are WordNet's, one for each word, which may not be the one the text uses, and the dictionary "
            "was not asked."
        ) in text

    def test_the_note_without_the_dictionary_names_the_cards_when_a_word_has_other_meanings(
        self,
    ) -> None:
        analysis = _completed(
            include_dictionary=False,
            items=(_LANDAU,),
        )

        console = Console(
            width=200,
            record=True,
        )

        render_items(
            analysis=analysis,
            items=analysis.items,
            console=console,
        )

        assert (
            "Meanings are WordNet's, one for each word, which may not be the one the text uses; --detail lists the "
            "others, and the dictionary was not asked."
        ) in console.export_text()

    def test_a_table_with_the_dictionary_keeps_the_source_of_a_wordnet_meaning(
        self,
    ) -> None:
        text = _render(
            _completed(),
        )

        assert "betrayal of a trust (WordNet; dictionary unavailable)" in text

        assert "Meanings are WordNet's" not in text

        analysis = _completed(
            items=(
                _item(
                    "foo",
                    StudyTier.FOCUS,
                    CefrLevel.B2,
                    example_sentence="foo",
                    dictionary=DictionaryInformation(
                        outcome=LookupOutcome.NOT_FOUND,
                        failure_reason=None,
                        phonetic=None,
                        definitions=(),
                    ),
                    senses=(
                        _sense(
                            "bar",
                        ),
                    ),
                ),
            ),
        )

        assert "bar (WordNet)" in _render(
            analysis,
        )

    def test_a_hyphenated_word_shown_the_meaning_of_its_compound_reads_like_any_wordnet_meaning(
        self,
    ) -> None:
        # NOTE:
        # The compound route gives a word its own senses in its own part of speech, so the report has nothing to mark:
        # the row prints the gloss, and `no noun meaning in WordNet` is left to a word that still has none.
        found = _completed(
            include_dictionary=False,
            items=(
                _item(
                    "foo-bar",
                    StudyTier.FOCUS,
                    CefrLevel.B2,
                    example_sentence="foo",
                    senses=(
                        _sense(
                            "baz",
                        ),
                    ),
                ),
            ),
        )

        lacking = _completed(
            include_dictionary=False,
            items=(
                _item(
                    "foo-bar",
                    StudyTier.FOCUS,
                    CefrLevel.B2,
                    example_sentence="foo",
                ),
            ),
        )

        text = _render(
            found,
        )

        assert "baz" in text

        assert "(other part of speech)" not in text

        assert "no noun meaning in WordNet" not in text

        assert "no noun meaning in WordNet" in _render(
            lacking,
        )

    def test_a_word_with_no_meaning_and_no_dictionary_asked_names_its_part_of_speech_on_a_row_and_on_a_card(
        self,
    ) -> None:
        bare = _item(
            "foo",
            StudyTier.FOCUS,
            CefrLevel.B2,
            example_sentence="foo",
        )

        analysis = _completed(
            include_dictionary=False,
            items=(bare,),
        )

        row = Console(
            width=200,
            record=True,
        )

        render_items(
            analysis=analysis,
            items=analysis.items,
            console=row,
        )

        card = Console(
            width=200,
            record=True,
        )

        render_cards(
            items=analysis.items,
            console=card,
        )

        for console in (
            row,
            card,
        ):
            assert "no noun meaning in WordNet" in console.export_text(
                clear=False,
            )

            assert "no definition found" not in console.export_text(
                clear=False,
            )

            # NOTE:
            # Set apart from a meaning in dim italics, as every other reason is.
            assert (
                '<span style="color: #7f7f7f; text-decoration-color: #7f7f7f; font-style: italic">no noun meaning in '
                "WordNet"
            ) in console.export_html(
                inline_styles=True,
            )

    @mark.parametrize(
        argnames=(
            "part_of_speech",
            "said",
        ),
        argvalues=(
            (
                PartOfSpeech.NOUN,
                "no noun meaning in WordNet",
            ),
            (
                PartOfSpeech.VERB,
                "no verb meaning in WordNet",
            ),
            (
                PartOfSpeech.ADJECTIVE,
                "no adjective meaning in WordNet",
            ),
            (
                PartOfSpeech.ADVERB,
                "no adverb meaning in WordNet",
            ),
        ),
    )
    def test_the_line_names_the_part_of_speech_wordnet_was_asked_about(
        self,
        *,
        part_of_speech: PartOfSpeech,
        said: str,
    ) -> None:
        bare = _item(
            "foo",
            StudyTier.FOCUS,
            CefrLevel.B2,
            example_sentence="foo",
        )

        assert (
            meaning_of(
                study_item=replace(
                    bare,
                    item=replace(
                        bare.item,
                        part_of_speech=part_of_speech,
                    ),
                ),
            )
            == said
        )


def _tiered() -> Analysis:
    """
    An analysis with three FOCUS words, two STRETCH, two REVIEW, and two
    KNOWN.
    """

    def tier(
        name: StudyTier,
        count: int,
        /,
    ) -> tuple[StudyItem, ...]:
        return tuple(
            _item(
                "foo",
                name,
                CefrLevel.B2,
                example_sentence="foo",
            )
            for _ in range(
                count,
            )
        )

    return _completed(
        items=(
            *tier(
                StudyTier.FOCUS,
                3,
            ),
            *tier(
                StudyTier.STRETCH,
                2,
            ),
            *tier(
                StudyTier.REVIEW,
                2,
            ),
            *tier(
                StudyTier.KNOWN,
                2,
            ),
        ),
    )


_TIERED: Final = _tiered()


@final
class TestTheFooter:
    def _footer(
        self,
        *,
        tiers: tuple[StudyTier, ...] | None = None,
        limit: int | None,
        remote: bool = False,
    ) -> tuple[str, ...]:
        analysis = _TIERED

        shown = select_items(
            items=analysis.items,
            tiers=tiers,
            limit=limit,
        )

        console = Console(
            width=300,
            record=True,
        )

        render_footer(
            analysis=analysis,
            items=shown,
            available=len(
                select_items(
                    items=analysis.items,
                    tiers=tiers,
                    limit=None,
                ),
            ),
            remote=remote,
            console=console,
        )

        return tuple(
            console.export_text().splitlines(),
        )

    def test_one_tier_cut_says_how_many_of_its_words_are_shown_and_names_the_next_tier(
        self,
    ) -> None:
        assert self._footer(
            limit=2,
        )[1].rstrip() == (
            "Showing 2 of 3 FOCUS words; --rows raises the limit, and --tier stretch shows the next tier."
        )

    @mark.parametrize(
        argnames=(
            "limit",
            "said",
        ),
        argvalues=(
            (
                4,
                "Showing all 3 FOCUS words and 1 of 2 STRETCH words; --rows raises the limit, and --tier review "
                "shows the next tier.",
            ),
            (
                6,
                "Showing all 3 FOCUS words, all 2 STRETCH words, and 1 of 2 REVIEW words; --rows raises the limit, "
                "and --tier known shows the next tier.",
            ),
        ),
        ids=(
            "two tiers",
            "three tiers",
        ),
    )
    def test_rows_that_span_tiers_say_that_the_earlier_ones_are_whole(
        self,
        *,
        limit: int,
        said: str,
    ) -> None:
        assert (
            self._footer(
                limit=limit,
            )[1].rstrip()
            == said
        )

    @mark.parametrize(
        argnames=(
            "limit",
            "said",
        ),
        argvalues=(
            (
                3,
                "Showing all 3 FOCUS words; --rows raises the limit, and --tier stretch shows the next tier.",
            ),
            (
                5,
                "Showing all 3 FOCUS words and all 2 STRETCH words; --rows raises the limit, and --tier review shows "
                "the next tier.",
            ),
        ),
        ids=(
            "one tier",
            "two tiers",
        ),
    )
    def test_a_limit_at_the_end_of_a_tier_says_that_tier_is_shown_whole(
        self,
        *,
        limit: int,
        said: str,
    ) -> None:
        assert (
            self._footer(
                limit=limit,
            )[1].rstrip()
            == said
        )

    def test_the_footer_ends_the_line_without_a_next_tier_when_no_later_tier_has_words(
        self,
    ) -> None:
        assert (
            self._footer(
                tiers=(StudyTier.KNOWN,),
                limit=1,
            )[1].rstrip()
            == "Showing 1 of 2 KNOWN words; --rows raises the limit."
        )

    def test_a_tier_chosen_with_the_tier_option_names_the_next_tier_whether_or_not_it_was_chosen(
        self,
    ) -> None:
        assert (
            self._footer(
                tiers=(StudyTier.FOCUS,),
                limit=1,
            )[1].rstrip()
            == "Showing 1 of 3 FOCUS words; --rows raises the limit, and --tier stretch shows the next tier."
        )

    def test_when_every_chosen_word_is_shown_no_count_is_printed(
        self,
    ) -> None:
        analysis = _TIERED

        lines = self._footer(
            limit=None,
        )

        assert lines == (
            "",
            f"wordwinnow show {analysis.id} shows this again.",
        )

    @mark.parametrize(
        argnames=(
            "remote",
            "flag",
        ),
        argvalues=(
            (
                False,
                "",
            ),
            (
                True,
                " --remote",
            ),
        ),
        ids=(
            "local",
            "remote",
        ),
    )
    def test_the_command_that_shows_the_analysis_again_needs_remote_for_a_remote_one(
        self,
        *,
        remote: bool,
        flag: str,
    ) -> None:
        analysis = _TIERED

        assert self._footer(
            limit=1,
            remote=remote,
        )[-1].rstrip() == (f"wordwinnow show {analysis.id}{flag} shows this again.")

    def test_the_command_is_printed_for_an_analysis_with_nothing_to_show(
        self,
    ) -> None:
        analysis = _unfinished(
            status=AnalysisStatus.FAILED,
        )

        console = Console(
            width=80,
            record=True,
        )

        render_footer(
            analysis=analysis,
            items=(),
            available=0,
            remote=False,
            console=console,
        )

        assert console.export_text().splitlines() == [
            "",
            f"wordwinnow show {analysis.id} shows this again.",
        ]


def _forms(
    analysis: Analysis,
    /,
) -> tuple[str, ...]:
    """
    The learner's report for `analysis` as a table and as cards.
    """

    table = _render(
        analysis,
    )

    console = Console(
        width=200,
        record=True,
    )

    render_summary(
        analysis=analysis,
        remote=False,
        console=console,
    )

    render_cards(
        items=analysis.items,
        console=console,
    )

    render_footer(
        analysis=analysis,
        items=analysis.items,
        available=len(
            analysis.items,
        ),
        remote=False,
        console=console,
    )

    return (
        table,
        console.export_text(),
    )


@final
class TestNoFigureOfTheOperatorsIsInTheReport:
    @mark.parametrize(
        argnames="analysis",
        argvalues=(
            _completed(),
            _unfinished(
                status=AnalysisStatus.FAILED,
            ),
            _unfinished(
                status=AnalysisStatus.PROCESSING,
            ),
        ),
        ids=(
            "completed",
            "failed",
            "running",
        ),
    )
    def test_none_of_them_is_in_the_table_or_on_a_card(
        self,
        *,
        analysis: Analysis,
    ) -> None:
        for text in _forms(
            analysis,
        ):
            collapsed = _words(
                text,
            )

            for figure in (
                f"Analysis {analysis.id}",
                "custom_text",
                "Status completed",
                "queue wait",
                "winnowing=",
                "linguistic_analysis=",
            ):
                assert figure not in collapsed

            assert (
                search(
                    pattern=r"reference list \d+, model \d+, frequency heuristic \d+",
                    string=collapsed,
                )
                is None
            )

            # NOTE:
            # The operator's figure is a count, `asked about 3 of 4 items`, and a card says of a word that the
            # dictionary was `not asked about this word`.
            assert (
                search(
                    pattern=r"asked about \d+ of \d+ items",
                    string=collapsed,
                )
                is None
            )


@final
class TestTheOperatorsFigures:
    def test_a_completed_analysis_has_every_figure_under_a_heading_that_names_it(
        self,
    ) -> None:
        analysis = _completed()

        lines = _figures(
            analysis,
        ).splitlines()

        assert lines[0] == ""

        assert lines[1] == f"Analysis {analysis.id}"

        rows = _words(
            "\n".join(
                lines[2:],
            ),
        )

        assert rows == (
            "Document custom_text: a-scandal-in-bohemia.txt Status completed Levels reference list 4, model 0, "
            "frequency heuristic 0 Dictionary asked about 3 of 4 items: found 1, not found 0, unavailable 2 Timing "
            "queue wait 0.00s; winnowing=0.50s"
        )

    def test_a_failed_analysis_has_its_whole_reason_first_and_no_figure_it_cannot_have(
        self,
    ) -> None:
        analysis = _unfinished(
            status=AnalysisStatus.FAILED,
            reason="RuntimeError: foo",
        )

        rows = _words(
            _figures(
                analysis,
            ),
        )

        assert rows == (
            f"Analysis {analysis.id} Failure RuntimeError: foo Document custom_text: a-scandal-in-bohemia.txt Status "
            "failed"
        )

    def test_a_running_analysis_has_no_levels_and_no_timing_and_no_figure_is_shown_as_zero(
        self,
    ) -> None:
        analysis = _unfinished(
            status=AnalysisStatus.PROCESSING,
        )

        rows = _words(
            _figures(
                analysis,
            ),
        )

        assert rows == (f"Analysis {analysis.id} Document custom_text: a-scandal-in-bohemia.txt Status processing")

        assert "Levels" not in rows

        assert "Timing" not in rows

        assert "0.00s" not in rows


@final
class TestTheCards:
    def test_every_line_after_a_cards_first_is_indented_and_a_wrapped_line_continues_at_its_own_indent(
        self,
    ) -> None:
        console = Console(
            width=80,
            record=True,
        )

        render_cards(
            items=_EVERYTHING,
            console=console,
        )

        everything = tuple(line.rstrip() for line in console.export_text().splitlines() if line.strip())

        # NOTE:
        # The note under the last card starts at the left margin like a card's first line, and is no card.
        noted = next(
            position
            for (
                position,
                line,
            ) in enumerate(
                iterable=everything,
            )
            if line.startswith(
                "Each card lists some meanings",
            )
        )

        lines = everything[:noted]

        firsts = tuple(
            line
            for line in lines
            if not line.startswith(
                " ",
            )
        )

        assert (
            len(
                firsts,
            )
            == 5
        )

        assert frozenset(line.split()[0] for line in firsts) == frozenset(
            StudyTier,
        )

        assert (
            _widest(
                "\n".join(
                    everything,
                ),
            )
            <= 80
        )

        # NOTE:
        # The long meaning of the first card wraps inside its own column, so every line it continues on starts where
        # the meanings' text starts, after the label and the number.
        first = lines.index(
            next(
                line
                for line in lines
                if line.startswith(
                    "  dictionary    1  foo bar",
                )
            ),
        )

        continued = lines[first + 1 : first + 3]

        assert continued

        assert all(
            line.startswith(
                " " * 19,
            )
            and line[19] != " "
            for line in continued
        )

    def test_a_card_holds_its_lines_in_order_under_its_first(
        self,
    ) -> None:
        console = Console(
            width=80,
            record=True,
        )

        render_cards(
            items=(_ITEMS[0],),
            console=console,
        )

        lines = console.export_text().splitlines()

        assert lines[0] == ""

        assert lines[1].rstrip() == f"focus  mask  noun  B2 (reference list)  {_TIMES}2"

        assert lines[2].rstrip() == "  /mɑːsk/"

        assert lines[3].rstrip() == "  in the text   The King wore a black mask."

        assert lines[4].rstrip() == "  dictionary    1  A covering that hides the face."

        assert lines[5].rstrip() == "  WordNet       no noun meaning in WordNet"

        assert lines[6].rstrip() == (
            "  from https://example.com/mask under CC BY-SA 3.0 (https://creativecommons.org/licenses/by-sa/3.0)"
        )

    def test_a_sentence_broken_across_lines_reads_as_one_line_and_keeps_its_other_controls_written_out(
        self,
    ) -> None:
        console = Console(
            width=80,
            record=True,
        )

        render_cards(
            items=(
                _item(
                    "foo",
                    StudyTier.FOCUS,
                    CefrLevel.B2,
                    example_sentence="foo\nbar\tbaz\x0cqux\r\n quux\u2028grault\u2029garply \x1b[31mcorge",
                ),
            ),
            console=console,
        )

        text = console.export_text()

        lines = tuple(line.rstrip() for line in text.splitlines())

        assert "  in the text   foo bar baz qux quux grault garply \\x1b[31mcorge" in lines

        assert "\x1b" not in text


# NOTE:
# The values of the factors a generated card varies, each a way the card's content can be shaped: what the dictionary
# gave, how many senses WordNet kept, where examples and related words stand, which senses name something particular,
# and which provenances the definitions carry.
_DEFINITION_CASES: Final = (
    "none-found",
    "not-found",
    "unavailable-with-reason",
    "unavailable-without-reason",
    "not-asked",
    "1",
    "2",
    "3",
    "1-other-part-of-speech",
)

_SENSE_COUNTS: Final = (
    0,
    1,
    2,
    3,
)

_PLACES: Final = (
    "none",
    "all",
    "alternate",
)

_NAMES: Final = (
    "none",
    "first",
    "all",
)

_PROVENANCE_CASES: Final = (
    "one-page",
    "a-page-each",
    "one-provenance-two-pages",
    "two-licenses",
    "page-without-license",
    "license-without-page",
    "none-recorded",
    "first-and-third-share",
)

_FACTORS: Final = (
    _DEFINITION_CASES,
    _SENSE_COUNTS,
    _PLACES,
    _PLACES,
    _NAMES,
    _PROVENANCE_CASES,
)


@cache
def _covering() -> tuple[tuple[int, ...], ...]:
    """
    Cases that meet every pair of values of two factors, and every pair of a
    definition case and a sense count with every value of every other factor,
    chosen greedily from every combination in a fixed order, so that the same
    cases come out of every run.
    """

    targets: dict[tuple[int, ...], int] = {}

    def bit(
        key: tuple[int, ...],
        /,
    ) -> int:
        return targets.setdefault(
            key,
            len(
                targets,
            ),
        )

    combinations_of_values = tuple(
        product(
            *(
                range(
                    len(
                        factor,
                    ),
                )
                for factor in _FACTORS
            ),
        ),
    )

    masks: list[int] = []

    for combination in combinations_of_values:
        mask = 0

        for (
            first,
            second,
        ) in combinations(
            iterable=range(
                len(
                    _FACTORS,
                ),
            ),
            r=2,
        ):
            mask |= 1 << bit(
                (
                    first,
                    combination[first],
                    second,
                    combination[second],
                ),
            )

        for other in range(
            2,
            len(
                _FACTORS,
            ),
        ):
            mask |= 1 << bit(
                (
                    0,
                    combination[0],
                    1,
                    combination[1],
                    other,
                    combination[other],
                ),
            )

        masks.append(
            mask,
        )

    remaining = (
        1
        << len(
            targets,
        )
    ) - 1

    chosen: list[tuple[int, ...]] = []

    while remaining:
        best = max(
            range(
                len(
                    masks,
                ),
            ),
            key=lambda position: (masks[position] & remaining).bit_count(),
        )

        chosen.append(
            combinations_of_values[best],
        )

        remaining &= ~masks[best]

    return tuple(
        chosen,
    )


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
@final
class _Generated:
    """
    One generated card and what it must show, written out from the shape that
    made it and from nothing the renderer computes.

    `blocks` maps each number to the lines of its meaning: the text with its
    markers and related words, then its example when it has one; `sources` are
    the source lines; `reasons` are the dictionary's and WordNet's, `None`
    where the group lists meanings.
    """

    item: StudyItem

    sentence: str

    blocks: Mapping[int, tuple[str, ...]]

    reasons: tuple[str | None, str | None]

    sources: tuple[str, ...]

    tokens: frozenset[str]

    broader: frozenset[str]

    unshown: frozenset[str]


# NOTE:
# Words that follow a token so that every text is longer than a card's narrowest column and wraps at 80 columns, and
# stays on one line at 200.
_FILLER: Final = "foo bar baz qux foo bar baz qux foo bar baz qux"


def _token(
    case: int,
    field: str,
    /,
    *indices: int,
) -> str:
    """
    A word that belongs to one card, one field of it, and one place in that
    field, and is no part of another word of the same kind: it opens with `q`,
    four digits for the card, and the field, and closes with `y`.
    """

    places = "".join(
        str(
            object=index,
        )
        for index in indices
    )

    return f"q{case:04d}x{field}{places}y"


def _provenance_for(
    case: int,
    kind: str,
    position: int,
    count: int,
    /,
) -> Provenance | None:
    """
    The provenance of the definition at `position` of `count` under a shape.
    """

    def licensed(
        number: int,
        /,
    ) -> License:
        name = _token(
            case,
            "l",
            number,
        )

        address = _token(
            case,
            "u",
            number,
        )

        return License(
            name=f"License {name}",
            url=f"https://example.com/{address}",
        )

    def page(
        *numbers: int,
    ) -> tuple[str, ...]:
        pages: list[str] = []

        for number in numbers:
            token = _token(
                case,
                "p",
                number,
            )

            pages.append(
                f"https://example.com/{token}",
            )

        return tuple(
            pages,
        )

    match kind:
        case "one-page":
            return Provenance(
                license=licensed(
                    1,
                ),
                source_urls=page(
                    1,
                ),
            )

        case "a-page-each":
            return Provenance(
                license=licensed(
                    1,
                ),
                source_urls=page(
                    position % 2 + 1,
                ),
            )

        case "one-provenance-two-pages":
            return Provenance(
                license=licensed(
                    1,
                ),
                source_urls=page(
                    1,
                    2,
                ),
            )

        case "two-licenses":
            return Provenance(
                license=licensed(
                    position % 2 + 1,
                ),
                source_urls=page(
                    1,
                ),
            )

        case "page-without-license":
            return Provenance(
                source_urls=page(
                    1,
                    2,
                )
                if position == 0 and count > 1
                else page(
                    1,
                ),
            )

        case "license-without-page":
            return Provenance(
                license=licensed(
                    1,
                ),
            )

        case "none-recorded":
            return (
                None
                if position == count - 1
                else Provenance(
                    license=licensed(
                        1,
                    ),
                    source_urls=page(
                        1,
                    ),
                )
            )

        case _:
            return Provenance(
                license=licensed(
                    1,
                ),
                source_urls=page(
                    1,
                    2,
                )
                if position != 1
                else page(
                    3,
                ),
            )


def _line_of(
    provenance: Provenance | None,
    covers: int,
    /,
) -> str:
    """
    The line a provenance must get, written out from the rule: its pages, its
    license, and `an entry citing` for several pages.
    """

    if provenance is None:
        return "no page or license recorded"

    pages = ", ".join(
        provenance.source_urls,
    )

    shown_under = (
        f"under {provenance.license.name} ({provenance.license.url})" if provenance.license is not None else ""
    )

    if (
        len(
            provenance.source_urls,
        )
        > 1
    ):
        opening = "each from an entry citing" if covers > 1 else "from an entry citing"

        return f"{opening} {pages} {shown_under}".rstrip()

    if pages:
        return f"from {pages} {shown_under}".rstrip()

    return shown_under


def _listed(
    numbers: Sequence[int],
    /,
) -> str:
    if (
        len(
            numbers,
        )
        == 1
    ):
        return str(
            object=numbers[0],
        )

    if (
        len(
            numbers,
        )
        == 2
    ):
        return f"{numbers[0]} and {numbers[1]}"

    return (
        ", ".join(
            str(
                object=number,
            )
            for number in numbers[:-1]
        )
        + f", and {numbers[-1]}"
    )


def _generated(
    case: int,
    combination: Sequence[int],
    /,
) -> _Generated:
    definition_case = _DEFINITION_CASES[combination[0]]

    sense_count = _SENSE_COUNTS[combination[1]]

    examples = _PLACES[combination[2]]

    related = _PLACES[combination[3]]

    names = _NAMES[combination[4]]

    provenances = _PROVENANCE_CASES[combination[5]]

    tokens: list[str] = []

    broader: list[str] = []

    unshown: list[str] = []

    def made(
        field: str,
        /,
        *indices: int,
    ) -> str:
        token = _token(
            case,
            field,
            *indices,
        )

        tokens.append(
            token,
        )

        return f"{token} {_FILLER}" if field in "dxeg" else token

    def example_of(
        field: str,
        position: int,
        /,
    ) -> str | None:
        if examples == "all" or (examples == "alternate" and position % 2 == 0):
            return made(
                field,
                position,
            )

        return None

    matched = definition_case != "1-other-part-of-speech"

    count = (
        int(
            definition_case,
        )
        if definition_case
        in (
            "1",
            "2",
            "3",
        )
        else 1
        if not matched
        else 0
    )

    definitions = tuple(
        SelectedDefinition(
            text=made(
                "d",
                position,
            ),
            example=example_of(
                "e",
                position,
            ),
            part_of_speech_matched=matched,
            provenance=_provenance_for(
                case,
                provenances,
                position,
                count,
            ),
        )
        for position in range(
            count,
        )
    )

    outcome = {
        "not-found": LookupOutcome.NOT_FOUND,
        "unavailable-with-reason": LookupOutcome.UNAVAILABLE,
        "unavailable-without-reason": LookupOutcome.UNAVAILABLE,
    }.get(
        definition_case,
        LookupOutcome.FOUND,
    )

    dictionary = (
        None
        if definition_case == "not-asked"
        else DictionaryInformation(
            outcome=outcome,
            failure_reason=FailureReason.CIRCUIT_OPEN if definition_case == "unavailable-with-reason" else None,
            phonetic=None,
            definitions=definitions,
        )
    )

    senses: list[LexicalSense] = []

    for position in range(
        sense_count,
    ):
        has_related = related == "all" or (related == "alternate" and position % 2 == 0)

        synonyms = (
            tuple(
                made(
                    "s",
                    position,
                    number,
                )
                for number in range(
                    2 + position % 3 + (1 if related == "all" else 0),
                )
            )
            if has_related
            else ()
        )

        antonyms = (
            tuple(
                made(
                    "a",
                    position,
                    number,
                )
                for number in range(
                    1 + position % 3 + (1 if related == "all" else 0),
                )
            )
            if has_related
            else ()
        )

        senses.append(
            LexicalSense(
                key=f"foo.n.{position + 1:02d}",
                part_of_speech=PartOfSpeech.NOUN,
                gloss=made(
                    "g",
                    position,
                ),
                example=example_of(
                    "x",
                    position,
                ),
                synonyms=synonyms,
                hypernyms=tuple(
                    made(
                        "h",
                        position,
                        number,
                    )
                    for number in range(
                        2,
                    )
                ),
                antonyms=antonyms,
                usage_count=1,
                hyponym_count=0,
                category="noun.attribute",
                is_instance=names == "all" or (names == "first" and position == 0),
            ),
        )

    opening = made(
        "t",
    )

    sentence = f"Sentence {opening} {_FILLER}."

    item = _item(
        "foo",
        StudyTier.FOCUS,
        CefrLevel.B2,
        example_sentence=sentence,
        dictionary=dictionary,
        senses=tuple(
            senses,
        ),
    )

    blocks: dict[int, tuple[str, ...]] = {}

    for (
        position,
        definition,
    ) in enumerate(
        iterable=definitions,
    ):
        marker = "" if definition.part_of_speech_matched else " (other part of speech)"

        blocks[position + 1] = (
            definition.text + marker,
            *((definition.example,) if definition.example else ()),
        )

    # NOTE:
    # WordNet's order, written out from the rule: the first sense that names a kind of thing stands first, and every
    # other sense stays in its stored place; when every sense names something particular, all keep their order.
    kinds = tuple(
        index
        for (
            index,
            sense,
        ) in enumerate(
            iterable=senses,
        )
        if not sense.is_instance
    )

    first = kinds[0] if kinds else 0

    order = (
        (
            first,
            *(
                index
                for index in range(
                    sense_count,
                )
                if index != first
            ),
        )
        if senses
        else ()
    )

    for (
        offset,
        index,
    ) in enumerate(
        iterable=order,
    ):
        sense = senses[index]

        synonyms = ", ".join(
            sense.synonyms[:3],
        )

        antonyms = ", ".join(
            sense.antonyms[:2],
        )

        words = "; ".join(
            part
            for part in (
                f"same as {synonyms}" if sense.synonyms else "",
                f"opposite of {antonyms}" if sense.antonyms else "",
            )
            if part
        )

        unshown.extend(
            sense.synonyms[3:],
        )

        unshown.extend(
            sense.antonyms[2:],
        )

        broader.extend(
            sense.hypernyms,
        )

        blocks[count + offset + 1] = (
            sense.gloss + (" (a name)" if sense.is_instance else "") + (f"  {words}" if words else ""),
            *((sense.example,) if sense.example else ()),
        )

    reason = {
        "unavailable-with-reason": "unknown: the dictionary was unavailable (circuit open)",
        "unavailable-without-reason": "unknown: the dictionary was unavailable",
        "not-asked": "not asked about this word",
    }.get(
        definition_case,
        "no definition found",
    )

    covered: dict[Provenance | None, list[int]] = {}

    for (
        position,
        definition,
    ) in enumerate(
        iterable=definitions,
        start=1,
    ):
        covered.setdefault(
            definition.provenance,
            [],
        ).append(
            position,
        )

    sources: list[str] = []

    for (
        provenance,
        numbers,
    ) in covered.items():
        said = _line_of(
            provenance,
            len(
                numbers,
            ),
        )

        if (
            len(
                covered,
            )
            == 1
        ):
            sources.append(
                said,
            )

            continue

        word = (
            "definitions"
            if len(
                numbers,
            )
            > 1
            else "definition"
        )

        listed = _listed(
            numbers,
        )

        sources.append(
            f"{word} {listed}: {said}",
        )

    return _Generated(
        item=item,
        sentence=sentence,
        blocks=MappingProxyType(
            mapping=blocks,
        ),
        reasons=(
            None if definitions else reason,
            None if senses else "no noun meaning in WordNet",
        ),
        sources=tuple(
            sources,
        ),
        tokens=frozenset(
            tokens,
        ),
        broader=frozenset(
            broader,
        ),
        unshown=frozenset(
            unshown,
        ),
    )


def _generated_cards() -> tuple[_Generated, ...]:
    return tuple(
        _generated(
            case,
            combination,
        )
        for (
            case,
            combination,
        ) in enumerate(
            iterable=_covering(),
        )
    )


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
@final
class _Parsed:
    """
    A card drawn without color and read back: its lines as the card draws
    them.
    """

    sentence: str | None

    reasons: tuple[str | None, str | None]

    blocks: Mapping[int, tuple[str, ...]]

    sources: tuple[str, ...]

    order: tuple[str, ...]


def _parsed(
    text: str,
    /,
) -> _Parsed:
    """
    Read a card back into the sentence, the reasons, one block for each
    number, and the source lines, by where each line starts: a label in the
    first 14 cells, a number in the 16th, the meanings' text from the 19th.
    """

    sentence: str | None = None

    reasons: dict[str, str | None] = {
        "dictionary": None,
        "WordNet": None,
    }

    blocks: dict[int, list[str]] = {}

    sources: list[str] = []

    order: list[str] = []

    current: list[str] | None = None

    for raw in text.splitlines():
        line = raw.rstrip()

        label = line[:14].strip()

        if label == "in the text":
            sentence = line[16:]

            order.append(
                "sentence",
            )

            current = None

        elif label in reasons:
            order.append(
                label,
            )

            if (
                len(
                    line,
                )
                > 18
                and line[16].isdigit()
                and line[17:19] == "  "
            ):
                current = blocks.setdefault(
                    int(
                        line[16],
                    ),
                    [],
                )

                current.append(
                    line[19:],
                )

            else:
                reasons[label] = line[16:]

                current = None

        elif (
            len(
                line,
            )
            > 18
            and line[:16].strip() == ""
            and line[16].isdigit()
            and line[17:19] == "  "
        ):
            current = blocks.setdefault(
                int(
                    line[16],
                ),
                [],
            )

            current.append(
                line[19:],
            )

        elif current is not None and line.startswith(
            " " * 19,
        ):
            current.append(
                line[19:],
            )

        elif line.startswith(
            "  ",
        ) and not line.startswith(
            "   ",
        ):
            sources.append(
                line[2:],
            )

            order.append(
                "source",
            )

            current = None

        else:
            current = None

    return _Parsed(
        sentence=sentence,
        reasons=(
            reasons["dictionary"],
            reasons["WordNet"],
        ),
        blocks=MappingProxyType(
            mapping={
                number: tuple(
                    lines,
                )
                for (
                    number,
                    lines,
                ) in blocks.items()
            },
        ),
        sources=tuple(
            sources,
        ),
        order=tuple(
            order,
        ),
    )


_LABELS: Final = (
    "",
    "dictionary",
    "WordNet",
)

# NOTE:
# Wordings a card must not hold: one that sets a meaning above the others, one that claims every meaning, and one that
# asks the learner to choose.
_NOT_SAID: Final = (
    "other meanings",
    "every meaning",
    "all meanings",
    "instead",
    "choose",
    "pick",
    "select",
    "decide",
    "best",
    "correct",
)


def _covers(
    source: str,
    number: int,
    /,
) -> bool:
    """
    Whether a source line covers the definition at `number`: a line with no
    numbers covers every definition, and one with numbers covers those it
    lists.
    """

    if not source.startswith(
        "definition",
    ):
        return True

    listed = (
        source.split(
            sep=":",
            maxsplit=1,
        )[0]
        .removeprefix(
            "definitions ",
        )
        .removeprefix(
            "definition ",
        )
    )

    return number in {
        int(
            word,
        )
        for word in findall(
            pattern=r"\d+",
            string=listed,
        )
    }


def _card_text(
    study_item: StudyItem,
    /,
    *,
    width: int,
) -> str:
    """
    The card of `study_item` at `width` without color, its first line and the
    note under it included.
    """

    console = Console(
        width=width,
        record=True,
    )

    render_cards(
        items=(study_item,),
        console=console,
    )

    return console.export_text()


def _assert_every_pair_is_met() -> None:
    """
    Fail unless the generated cases meet every pair of values of two factors,
    and every pair of a definition case and a sense count with every value of
    every other factor.
    """

    cases = _covering()

    assert len(
        cases,
    ) == len(
        frozenset(
            cases,
        ),
    )

    for (
        first,
        second,
    ) in combinations(
        iterable=range(
            len(
                _FACTORS,
            ),
        ),
        r=2,
    ):
        assert {
            (
                case[first],
                case[second],
            )
            for case in cases
        } == {
            (
                one,
                other,
            )
            for one in range(
                len(
                    _FACTORS[first],
                ),
            )
            for other in range(
                len(
                    _FACTORS[second],
                ),
            )
        }, (
            first,
            second,
        )

    for other in range(
        2,
        len(
            _FACTORS,
        ),
    ):
        assert {
            (
                case[0],
                case[1],
                case[other],
            )
            for case in cases
        } == {
            (
                one,
                two,
                value,
            )
            for one in range(
                len(
                    _FACTORS[0],
                ),
            )
            for two in range(
                len(
                    _FACTORS[1],
                ),
            )
            for value in range(
                len(
                    _FACTORS[other],
                ),
            )
        }, other


@final
class TestTheMeaningsOfACard:
    def test_each_meaning_stands_with_its_own_example_its_own_related_words_and_its_own_source(
        self,
    ) -> None:
        _assert_every_pair_is_met()

        for generated in _generated_cards():
            text = _card_text(
                generated.item,
                width=200,
            )

            parsed = _parsed(
                text,
            )

            # NOTE:
            # Each number is one block, numbered from 1 with no gap, the dictionary's definitions first and then
            # WordNet's senses in the order of the rule, each block holding its own text, its own markers, its own
            # related words, and its own example, and nothing else, so no related word stands in a dictionary block.
            assert dict(
                parsed.blocks,
            ) == dict(
                generated.blocks,
            ), generated.item

            # NOTE:
            # The numbers stand in the order they are drawn, so meaning 1 is the first meaning on the card.
            assert list(
                parsed.blocks,
            ) == list(
                range(
                    1,
                    len(
                        generated.blocks,
                    )
                    + 1,
                ),
            )

            assert parsed.sentence == generated.sentence

            assert parsed.reasons == generated.reasons, generated.item

            assert parsed.sources == generated.sources, generated.item

            # NOTE:
            # A word of a card that is shown is on the card once, and no broader term and no synonym or opposite
            # beyond the first three and two is anywhere on it.
            for token in generated.tokens - generated.unshown - generated.broader:
                assert (
                    text.count(
                        token,
                    )
                    == 1
                ), token

            for token in generated.broader | generated.unshown:
                assert token not in text, token

    def test_every_definition_is_covered_by_one_line_made_from_its_own_provenance(
        self,
    ) -> None:
        covering_lines = 0

        for generated in _generated_cards():
            dictionary = generated.item.dictionary

            definitions = dictionary.definitions if dictionary is not None else ()

            sources = _parsed(
                _card_text(
                    generated.item,
                    width=200,
                ),
            ).sources

            for (
                number,
                definition,
            ) in enumerate(
                iterable=definitions,
                start=1,
            ):
                covering = tuple(
                    source
                    for source in sources
                    if _covers(
                        source,
                        number,
                    )
                )

                assert (
                    len(
                        covering,
                    )
                    == 1
                ), (
                    number,
                    sources,
                )

                pages = frozenset(
                    findall(
                        pattern=r"https://example\.com/q\d{4}xp\dy",
                        string=covering[0],
                    ),
                )

                assert pages == frozenset(
                    definition.provenance.source_urls if definition.provenance is not None else (),
                ), (
                    number,
                    sources,
                )

                covering_lines += 1

            for source in sources:
                if source.startswith(
                    "definitions ",
                ):
                    provenances = {
                        definitions[number - 1].provenance
                        for number in range(
                            1,
                            len(
                                definitions,
                            )
                            + 1,
                        )
                        if _covers(
                            source,
                            number,
                        )
                    }

                    assert (
                        len(
                            provenances,
                        )
                        == 1
                    ), sources

        assert covering_lines > 200

    def test_meaning_one_is_the_meaning_the_row_shows(
        self,
    ) -> None:
        shown = 0

        for generated in _generated_cards():
            if generated.item.gloss is None:
                continue

            meaning = meaning_of(
                study_item=generated.item,
                mark_source=False,
            )

            shown += 1

            first = _parsed(
                _card_text(
                    generated.item,
                    width=200,
                ),
            ).blocks[1][0]

            assert first == meaning or first.startswith(
                (
                    f"{meaning}  same as",
                    f"{meaning}  opposite of",
                    f"{meaning} (a name)",
                ),
            ), generated.item

        assert shown > 100

    def test_every_line_between_one_number_and_the_next_starts_in_the_value_column_at_80_columns(
        self,
    ) -> None:
        wrapped = 0

        for generated in _generated_cards():
            text = _card_text(
                generated.item,
                width=80,
            )

            assert "…" not in text

            inside = False

            for raw in text.splitlines():
                line = raw.rstrip()

                if (
                    len(
                        line,
                    )
                    > 18
                    and line[16].isdigit()
                    and line[17:19] == "  "
                    and line[:14].strip() in _LABELS
                ):
                    inside = True

                    continue

                if not inside or not line.startswith(
                    "  ",
                ):
                    continue

                if line.startswith(
                    " " * 16,
                ):
                    assert (
                        line.startswith(
                            " " * 19,
                        )
                        and line[19] != " "
                    ), line

                    wrapped += 1

                else:
                    inside = False

            # NOTE:
            # Folded, a block is its lines read together, so nothing is lost where a line breaks.
            parsed = _parsed(
                text,
            )

            assert {
                number: _words(
                    " ".join(
                        lines,
                    ),
                )
                for (
                    number,
                    lines,
                ) in parsed.blocks.items()
            } == {
                number: _words(
                    " ".join(
                        lines,
                    ),
                )
                for (
                    number,
                    lines,
                ) in generated.blocks.items()
            }, generated.item

        assert wrapped > len(
            _covering(),
        )


@final
class TestTheOrderOfACard:
    def test_a_card_holds_its_sentence_then_the_dictionary_then_wordnet_then_the_sources_and_asks_for_no_choice(
        self,
    ) -> None:
        for generated in _generated_cards():
            text = _card_text(
                generated.item,
                width=200,
            )

            parsed = _parsed(
                text,
            )

            order = parsed.order

            # NOTE:
            # WordNet's numbering continues the dictionary's on one run and never starts again at 1.
            assert list(
                parsed.blocks,
            ) == list(
                range(
                    1,
                    len(
                        generated.blocks,
                    )
                    + 1,
                ),
            ), generated.item

            assert order[:3] == (
                "sentence",
                "dictionary",
                "WordNet",
            ), generated.item

            assert order[3:] == ("source",) * len(
                generated.sources,
            ), generated.item

            assert text.splitlines()[1].startswith(
                f"focus  foo  noun  B2 (reference list)  {_TIMES}2",
            )

            for phrase in _NOT_SAID:
                assert phrase not in text, (
                    phrase,
                    generated.item,
                )

    def test_the_first_line_and_the_pronunciation_stand_above_the_sentence(
        self,
    ) -> None:
        lines = _card_text(
            _ITEMS[0],
            width=80,
        ).splitlines()

        assert lines[1].rstrip() == f"focus  mask  noun  B2 (reference list)  {_TIMES}2"

        assert lines[2].rstrip() == "  /mɑːsk/"

        assert lines[3].startswith(
            "  in the text   ",
        )


def _weight_of(
    drawn: str,
    text: str,
    /,
) -> frozenset[str]:
    """
    The parameters of the escape sequence that opens `text` where a card draws
    it, as `_opened` finds them, with the spaces a column pads a cell by
    allowed on either side of `text` inside the run.
    """

    escaped = escape(
        pattern=text,
    )

    match = search(
        pattern=rf"\x1b\[([0-9;]*)m {{0,}}{escaped} {{0,}}\x1b\[0m",
        string=drawn,
    )

    assert match is not None, text

    return frozenset(
        match[1].split(
            sep=";",
        ),
    )


def _item_with(
    *,
    dictionary: DictionaryInformation | None,
    senses: tuple[LexicalSense, ...] = (),
) -> StudyItem:
    return _item(
        "foo",
        StudyTier.FOCUS,
        CefrLevel.B2,
        example_sentence="foo bar baz",
        dictionary=dictionary,
        senses=senses,
    )


def _drawn_card(
    study_item: StudyItem,
    /,
    *,
    no_color: bool = False,
    width: int = 300,
) -> str:
    """
    The card of `study_item` as a terminal of sixteen colors receives it.
    """

    stream = StringIO()

    render_cards(
        items=(study_item,),
        console=Console(
            color_system="standard",
            force_terminal=True,
            file=stream,
            width=width,
            no_color=no_color,
        ),
    )

    return stream.getvalue()


@final
class TestTheReasonsOfACard:
    @mark.parametrize(
        argnames=(
            "dictionary",
            "said",
        ),
        argvalues=(
            (
                None,
                "not asked about this word",
            ),
            (
                DictionaryInformation(
                    outcome=LookupOutcome.NOT_FOUND,
                    failure_reason=None,
                    phonetic=None,
                    definitions=(),
                ),
                "no definition found",
            ),
            (
                DictionaryInformation(
                    outcome=LookupOutcome.FOUND,
                    failure_reason=None,
                    phonetic=None,
                    definitions=(),
                ),
                "no definition found",
            ),
            (
                DictionaryInformation(
                    outcome=LookupOutcome.UNAVAILABLE,
                    failure_reason=FailureReason.CIRCUIT_OPEN,
                    phonetic=None,
                    definitions=(),
                ),
                "unknown: the dictionary was unavailable (circuit open)",
            ),
            (
                DictionaryInformation(
                    outcome=LookupOutcome.UNAVAILABLE,
                    failure_reason=None,
                    phonetic=None,
                    definitions=(),
                ),
                "unknown: the dictionary was unavailable",
            ),
        ),
        ids=(
            "not asked",
            "not found",
            "found with none",
            "unavailable with a reason",
            "unavailable without one",
        ),
    )
    def test_each_state_of_the_dictionary_with_no_definition_says_its_own_words_in_dim_italics_on_the_label_s_line(
        self,
        *,
        dictionary: DictionaryInformation | None,
        said: str,
    ) -> None:
        study_item = _item_with(
            dictionary=dictionary,
        )

        lines = tuple(
            line.rstrip()
            for line in _card_text(
                study_item,
                width=80,
            ).splitlines()
        )

        assert f"  dictionary    {said}" in lines

        assert _weight_of(
            _drawn_card(
                study_item,
            ),
            said,
        ) == frozenset(
            (
                "2",
                "3",
            ),
        )

    def test_a_word_wordnet_has_no_sense_for_says_so_in_its_own_group_in_dim_italics(
        self,
    ) -> None:
        study_item = _item_with(
            dictionary=None,
        )

        lines = tuple(
            line.rstrip()
            for line in _card_text(
                study_item,
                width=80,
            ).splitlines()
        )

        assert "  WordNet       no noun meaning in WordNet" in lines

        assert _weight_of(
            _drawn_card(
                study_item,
            ),
            "no noun meaning in WordNet",
        ) == frozenset(
            (
                "2",
                "3",
            ),
        )


@final
class TestTheMarkersOfACard:
    def test_a_definition_of_another_part_of_speech_is_marked_after_its_text(
        self,
    ) -> None:
        study_item = _item_with(
            dictionary=DictionaryInformation(
                outcome=LookupOutcome.FOUND,
                failure_reason=None,
                phonetic=None,
                definitions=(
                    SelectedDefinition(
                        text="foo",
                        example=None,
                        part_of_speech_matched=True,
                    ),
                    SelectedDefinition(
                        text="bar",
                        example=None,
                        part_of_speech_matched=False,
                    ),
                ),
            ),
        )

        lines = tuple(
            line.rstrip()
            for line in _card_text(
                study_item,
                width=80,
            ).splitlines()
        )

        assert "  dictionary    1  foo" in lines

        assert "                2  bar (other part of speech)" in lines

    def test_a_name_is_marked_and_never_first_while_a_kind_of_thing_is_kept(
        self,
    ) -> None:
        text = _card_text(
            _LANDAU,
            width=300,
        )

        lines = tuple(line.rstrip() for line in text.splitlines())

        assert any(
            line.startswith(
                "  WordNet       1  a four-wheel covered carriage",
            )
            for line in lines
        )

        assert not any(
            line.startswith(
                "  WordNet       1  ",
            )
            and "(a name)" in line
            for line in lines
        )

        assert any(
            line.startswith(
                "                2  Soviet physicist",
            )
            and "(a name)  same as" in line
            for line in lines
        )

    def test_every_sense_a_name_keeps_the_stored_order_and_marks_each(
        self,
    ) -> None:
        names = tuple(
            replace(
                _sense(
                    gloss,
                ),
                is_instance=True,
            )
            for gloss in (
                "foo",
                "bar",
                "baz",
            )
        )

        lines = tuple(
            line.rstrip()
            for line in _card_text(
                _item_with(
                    dictionary=None,
                    senses=names,
                ),
                width=80,
            ).splitlines()
        )

        assert "  WordNet       1  foo (a name)" in lines

        assert "                2  bar (a name)" in lines

        assert "                3  baz (a name)" in lines


def _item_with_provenances(
    *provenances: Provenance | None,
) -> StudyItem:
    return _item_with(
        dictionary=DictionaryInformation(
            outcome=LookupOutcome.FOUND,
            failure_reason=None,
            phonetic=None,
            definitions=tuple(
                SelectedDefinition(
                    text=f"foo {number}",
                    example=None,
                    part_of_speech_matched=True,
                    provenance=provenance,
                )
                for (
                    number,
                    provenance,
                ) in enumerate(
                    iterable=provenances,
                    start=1,
                )
            ),
        ),
    )


def _sources_of(
    study_item: StudyItem,
    /,
) -> tuple[str, ...]:
    return _parsed(
        _card_text(
            study_item,
            width=300,
        ),
    ).sources


_CC: Final = License(
    name="CC BY-SA 3.0",
    url="https://creativecommons.org/licenses/by-sa/3.0",
)

_OTHER_LICENSE: Final = License(
    name="foo license",
    url="https://example.com/license",
)

_CC_TEXT: Final = "under CC BY-SA 3.0 (https://creativecommons.org/licenses/by-sa/3.0)"


@final
class TestTheSourceLinesOfACard:
    def test_one_provenance_citing_one_page_prints_the_line_the_base_printed(
        self,
    ) -> None:
        pas = Provenance(
            license=_CC,
            source_urls=("https://en.wiktionary.org/wiki/pas",),
        )

        assert _sources_of(
            _item_with_provenances(
                pas,
                pas,
                pas,
            ),
        ) == (f"from https://en.wiktionary.org/wiki/pas {_CC_TEXT}",)

    def test_one_provenance_citing_two_pages_for_every_definition_prints_one_line_for_each_from_an_entry(
        self,
    ) -> None:
        around = Provenance(
            license=_CC,
            source_urls=(
                "https://en.wiktionary.org/wiki/around",
                "https://en.wiktionary.org/wiki/round",
            ),
        )

        assert _sources_of(
            _item_with_provenances(
                around,
                around,
                around,
            ),
        ) == (
            "each from an entry citing https://en.wiktionary.org/wiki/around, https://en.wiktionary.org/wiki/round "
            f"{_CC_TEXT}",
        )

        assert _sources_of(
            _item_with_provenances(
                around,
            ),
        ) == (
            "from an entry citing https://en.wiktionary.org/wiki/around, https://en.wiktionary.org/wiki/round "
            f"{_CC_TEXT}",
        )

    def test_holmes_gets_a_line_for_each_definition_and_names_a_page_only_where_it_is_cited(
        self,
    ) -> None:
        assert _sources_of(
            _item_with_provenances(
                Provenance(
                    license=_CC,
                    source_urls=("https://en.wiktionary.org/wiki/holmes",),
                ),
                Provenance(
                    license=_CC,
                    source_urls=(
                        "https://en.wiktionary.org/wiki/holme",
                        "https://en.wiktionary.org/wiki/holmes",
                    ),
                ),
            ),
        ) == (
            f"definition 1: from https://en.wiktionary.org/wiki/holmes {_CC_TEXT}",
            "definition 2: from an entry citing https://en.wiktionary.org/wiki/holme, "
            f"https://en.wiktionary.org/wiki/holmes {_CC_TEXT}",
        )

    def test_pas_gets_one_line_for_the_two_definitions_that_share_a_provenance_and_one_for_the_third(
        self,
    ) -> None:
        assert _sources_of(
            _item_with_provenances(
                Provenance(
                    license=_CC,
                    source_urls=("https://en.wiktionary.org/wiki/pas",),
                ),
                Provenance(
                    license=_CC,
                    source_urls=("https://en.wiktionary.org/wiki/pas",),
                ),
                Provenance(
                    license=_CC,
                    source_urls=(
                        "https://en.wiktionary.org/wiki/pa",
                        "https://en.wiktionary.org/wiki/pas",
                    ),
                ),
            ),
        ) == (
            f"definitions 1 and 2: from https://en.wiktionary.org/wiki/pas {_CC_TEXT}",
            "definition 3: from an entry citing https://en.wiktionary.org/wiki/pa, "
            f"https://en.wiktionary.org/wiki/pas {_CC_TEXT}",
        )

    def test_two_provenances_under_two_licenses_print_two_numbered_lines_each_with_its_own_license(
        self,
    ) -> None:
        assert _sources_of(
            _item_with_provenances(
                Provenance(
                    license=_CC,
                    source_urls=("https://example.com/foo",),
                ),
                Provenance(
                    license=_OTHER_LICENSE,
                    source_urls=("https://example.com/bar",),
                ),
            ),
        ) == (
            f"definition 1: from https://example.com/foo {_CC_TEXT}",
            "definition 2: from https://example.com/bar under foo license (https://example.com/license)",
        )

    def test_definitions_one_and_three_that_share_a_provenance_come_first_and_the_second_has_its_own_line(
        self,
    ) -> None:
        shared = Provenance(
            license=_CC,
            source_urls=("https://example.com/foo",),
        )

        assert _sources_of(
            _item_with_provenances(
                shared,
                Provenance(
                    license=_CC,
                    source_urls=("https://example.com/bar",),
                ),
                shared,
            ),
        ) == (
            f"definitions 1 and 3: from https://example.com/foo {_CC_TEXT}",
            f"definition 2: from https://example.com/bar {_CC_TEXT}",
        )

    def test_four_definitions_that_share_a_provenance_are_listed_as_english_lists_them(
        self,
    ) -> None:
        shared = Provenance(
            license=_CC,
            source_urls=("https://example.com/foo",),
        )

        assert (
            _sources_of(
                _item_with_provenances(
                    shared,
                    shared,
                    Provenance(
                        license=_CC,
                        source_urls=("https://example.com/bar",),
                    ),
                    shared,
                ),
            )[0]
            == f"definitions 1, 2, and 4: from https://example.com/foo {_CC_TEXT}"
        )

    def test_a_provenance_without_a_license_prints_its_page_alone_and_one_without_a_page_its_license_alone(
        self,
    ) -> None:
        assert _sources_of(
            _item_with_provenances(
                Provenance(
                    source_urls=("https://example.com/foo",),
                ),
            ),
        ) == ("from https://example.com/foo",)

        assert _sources_of(
            _item_with_provenances(
                Provenance(
                    license=_CC,
                ),
            ),
        ) == (_CC_TEXT,)

    def test_a_definition_with_no_provenance_beside_others_prints_its_numbered_line_and_alone_an_unnumbered_one(
        self,
    ) -> None:
        assert _sources_of(
            _item_with_provenances(
                Provenance(
                    license=_CC,
                    source_urls=("https://example.com/foo",),
                ),
                None,
            ),
        ) == (
            f"definition 1: from https://example.com/foo {_CC_TEXT}",
            "definition 2: no page or license recorded",
        )

        assert _sources_of(
            _item_with_provenances(
                None,
            ),
        ) == ("no page or license recorded",)

    def test_no_definition_prints_no_source_line(
        self,
    ) -> None:
        assert (
            _sources_of(
                _item_with(
                    dictionary=None,
                    senses=(_PERFIDY,),
                ),
            )
            == ()
        )

    def test_the_source_lines_are_the_last_lines_of_a_card_and_stay_whole_at_80_columns(
        self,
    ) -> None:
        text = _card_text(
            _item_with_provenances(
                Provenance(
                    license=_CC,
                    source_urls=("https://en.wiktionary.org/wiki/foo",),
                ),
            ),
            width=80,
        )

        lines = tuple(line.rstrip() for line in text.splitlines())

        assert lines[-5] == f"  from https://en.wiktionary.org/wiki/foo {_CC_TEXT}"

        assert lines[-4] == ""

        assert lines[-3].startswith(
            "Each card lists some meanings",
        )


# NOTE:
# The note under the last card, as it is written, held beside the two limits it counts.
_CARDS_NOTE_TEXT: Final = (
    "Each card lists some meanings of its word: those this analysis kept, up to three from each source. Its sentence "
    "is the first in the text that uses the word. Which meaning the text uses there is not marked; that is yours to "
    "judge."
)


@final
class TestTheNoteUnderTheCards:
    def test_the_note_is_said_once_after_the_last_card_and_before_the_footer_and_with_no_card_not_at_all(
        self,
    ) -> None:
        empty = Console(
            width=300,
            record=True,
        )

        render_cards(
            items=(),
            console=empty,
        )

        assert empty.export_text() == ""

        analysis = _completed()

        console = Console(
            width=300,
            record=True,
        )

        render_cards(
            items=analysis.items,
            console=console,
        )

        render_footer(
            analysis=analysis,
            items=analysis.items,
            available=len(
                analysis.items,
            ),
            remote=False,
            console=console,
        )

        text = console.export_text()

        assert (
            text.count(
                _CARDS_NOTE_TEXT,
            )
            == 1
        )

        lines = tuple(line.rstrip() for line in text.splitlines())

        position = lines.index(
            _CARDS_NOTE_TEXT,
        )

        assert lines[position - 1] == ""

        assert lines[position - 2] != ""

        assert lines[position + 1] == ""

        assert "shows this again" in lines[position + 2]

    def test_the_note_is_dim_and_the_limits_it_counts_are_three(
        self,
    ) -> None:
        assert _weight_of(
            _drawn_card(
                _ITEMS[0],
            ),
            _CARDS_NOTE_TEXT,
        ) == frozenset(
            ("2",),
        )

        assert "up to three from each source" in _CARDS_NOTE_TEXT

        assert (
            DEFINITIONS_PER_ITEM,
            SENSES_PER_ITEM,
        ) == (
            3,
            3,
        )


@final
class TestTheWeightsOfACard:
    def test_each_part_of_a_card_has_the_weight_of_its_role(
        self,
    ) -> None:
        example = "foo bar baz"

        study_item = _item_with(
            dictionary=DictionaryInformation(
                outcome=LookupOutcome.FOUND,
                failure_reason=None,
                phonetic=None,
                definitions=(
                    SelectedDefinition(
                        text="a definition",
                        example=example,
                        part_of_speech_matched=False,
                        provenance=Provenance(
                            license=_CC,
                            source_urls=("https://example.com/foo",),
                        ),
                    ),
                ),
            ),
            senses=(
                replace(
                    _WITH_AN_OPPOSITE,
                    is_instance=True,
                    example="a sense example",
                ),
            ),
        )

        drawn = _drawn_card(
            study_item,
        )

        dim = frozenset(
            ("2",),
        )

        italic = frozenset(
            ("3",),
        )

        for label in (
            "  in the text",
            "  dictionary",
            "  WordNet",
        ):
            assert (
                _weight_of(
                    drawn,
                    label,
                )
                == dim
            ), label

        for number in (
            "1",
            "2",
        ):
            assert (
                _weight_of(
                    drawn,
                    number,
                )
                == dim
            ), number

        assert (
            _weight_of(
                drawn,
                "foo bar baz",
            )
            == italic
        )

        assert (
            _weight_of(
                drawn,
                "a sense example",
            )
            == italic
        )

        for dimmed in (
            " (other part of speech)",
            " (a name)",
            "  same as perfidy, perfidiousness; opposite of foo, bar",
        ):
            assert (
                _weight_of(
                    drawn,
                    dimmed,
                )
                == dim
            ), dimmed

        # NOTE:
        # A meaning and the sentence's neighbors that are plain have no escape sequence before them at all.
        for plain in (
            "a definition",
            "betrayal of a trust",
        ):
            assert plain in drawn

            escaped = escape(
                pattern=plain,
            )

            assert (
                search(
                    pattern=rf"\x1b\[(?!0m)[0-9;]*m {{0,}}{escaped}",
                    string=drawn,
                )
                is None
            ), plain

        assert (
            _weight_of(
                drawn,
                "  from https://example.com/foo under CC BY-SA 3.0 (https://creativecommons.org/licenses/by-sa/3.0)",
            )
            == dim
        )

    def test_the_sentence_is_italic_and_the_card_has_no_hue(
        self,
    ) -> None:
        drawn = _drawn_card(
            _ITEMS[0],
        )

        assert _weight_of(
            drawn,
            "The King wore a black mask.",
        ) == frozenset(
            ("3",),
        )

        # NOTE:
        # The weights are reset, bold, dim, italic, and strike-through; any other parameter is a hue.
        parameters = {
            parameter
            for opening in findall(
                pattern=r"\x1b\[([0-9;]*)m",
                string=drawn,
            )
            for parameter in opening.split(
                sep=";",
            )
        }

        assert parameters <= {
            "0",
            "1",
            "2",
            "3",
            "9",
        }

    def test_the_card_has_the_same_characters_under_no_color_and_without_any_drawing(
        self,
    ) -> None:
        for study_item in _ITEMS:
            assert _drawn_card(
                study_item,
                no_color=True,
            ) == _drawn_card(
                study_item,
            )

            stripped = sub(
                pattern=r"\x1b\[[0-9;]*m",
                repl="",
                string=_drawn_card(
                    study_item,
                ),
            )

            assert "  dictionary    " in stripped

            assert tuple(line.rstrip() for line in stripped.splitlines()) == tuple(
                line.rstrip()
                for line in _card_text(
                    study_item,
                    width=300,
                ).splitlines()
            )


# NOTE:
# A sentence, a definition, an example, and a run of related words that each need several lines at the narrowest
# width.
_LONG_CARDS: Final = (
    _item(
        _LONG_LEMMA,
        StudyTier.FOCUS,
        CefrLevel.B2,
        example_sentence=_LONG_MEANING,
        dictionary=DictionaryInformation(
            outcome=LookupOutcome.FOUND,
            failure_reason=None,
            phonetic=None,
            definitions=(
                SelectedDefinition(
                    text=_LONG_MEANING,
                    example=_LONG_MEANING,
                    part_of_speech_matched=False,
                ),
            ),
        ),
        senses=(
            replace(
                _sense(
                    _LONG_MEANING,
                    example=_LONG_MEANING,
                ),
                synonyms=(
                    _LONG_MEANING,
                    _LONG_MEANING,
                    _LONG_MEANING,
                ),
                antonyms=(
                    _LONG_MEANING,
                    _LONG_MEANING,
                ),
            ),
        ),
    ),
)


@final
class TestNothingIsCutOnACard:
    @mark.parametrize(
        argnames="width",
        argvalues=_WIDTHS,
    )
    def test_a_long_sentence_definition_example_and_run_of_related_words_fold_whole(
        self,
        *,
        width: int,
    ) -> None:
        console = Console(
            width=width,
            record=True,
        )

        render_cards(
            items=_LONG_CARDS,
            console=console,
        )

        text = console.export_text()

        assert "…" not in text

        collapsed = _words(
            text,
        )

        assert _LONG_LEMMA in collapsed

        assert all(word in collapsed for word in _LONG_MEANING.split())

        # NOTE:
        # The sentence, the definition, and the related words each stand in the place the card gives them.
        for opening in (
            "in the text foo bar",
            "dictionary 1 foo bar",
            "same as foo bar",
            "opposite of foo bar",
        ):
            assert (
                collapsed.count(
                    opening,
                )
                == 1
            ), opening

        assert (
            collapsed.count(
                _LONG_MEANING,
            )
            >= 5
        )

        if width >= 80:
            assert (
                _widest(
                    text,
                )
                <= width
            )


# NOTE:
# The text of these tables as the code drew them before the cards were changed, captured by `_pinned_tables` itself,
# so that a change to a card cannot move a table without failing the test that holds them.
_PINNED_TABLES: Final = (
    (
        "",
        "STRETCH, above B2: study these next",
        "",
        (
            f" landau  noun  C2*  {_TIMES}4  a four-wheel covered carriage with a roof divided "
            "into two parts (front and"
        ),
        ("                        back) that can be let down separately (WordNet; dictionary unavailable)"),
        "",
        f"{_TIMES}n is how often the text uses the word; each level is the word's CEFR level.",
        "* estimated by the level model.",
        ("Each word shows one meaning, which may not be the one the text uses; --detail lists the others."),
    ),
    (
        "",
        "FOCUS, from B1 to B2: study these first",
        "",
        f" mask  noun  B2   {_TIMES}2  A covering that hides the face.",
        "",
        "STRETCH, above B2: study these next",
        "",
        (f" treachery  noun  C2   {_TIMES}2  betrayal of a trust (WordNet; dictionary unavailable)"),
        "",
        "REVIEW, below B1: revisit any you are unsure of",
        "",
        f" window  noun  A1   {_TIMES}2  unknown: the dictionary was unavailable (timed out)",
        "",
        "KNOWN, words you said you know",
        "",
        f" photograph  noun  A2   {_TIMES}2  no noun meaning in WordNet",
        "",
        f"{_TIMES}n is how often the text uses the word; each level is the word's CEFR level.",
        (
            "Definitions shown under CC BY-SA 3.0 "
            "(https://creativecommons.org/licenses/by-sa/3.0); --detail gives each one's "
            "source."
        ),
    ),
    (
        "",
        "STRETCH, above B2: study these next",
        "",
        (
            f" landau  noun  C2*  {_TIMES}4  a four-wheel covered carriage with a roof divided "
            "into two parts (front and"
        ),
        "                        back) that can be let down separately",
        "",
        f"{_TIMES}n is how often the text uses the word; each level is the word's CEFR level.",
        "* estimated by the level model.",
        ("Meanings are WordNet's, one for each word, which may not be the one the text uses; --detail lists"),
        "the others, and the dictionary was not asked.",
    ),
    (
        "",
        "FOCUS, from B1 to B2: study these first",
        "",
        f" mask  noun  B2   {_TIMES}2  A covering that hides the face.",
        "",
        "STRETCH, above B2: study these next",
        "",
        f" treachery  noun  C2   {_TIMES}2  betrayal of a trust",
        "",
        "REVIEW, below B1: revisit any you are unsure of",
        "",
        f" window  noun  A1   {_TIMES}2  unknown: the dictionary was unavailable (timed out)",
        "",
        "KNOWN, words you said you know",
        "",
        f" photograph  noun  A2   {_TIMES}2  no noun meaning in WordNet",
        "",
        f"{_TIMES}n is how often the text uses the word; each level is the word's CEFR level.",
        ("Meanings are WordNet's, one for each word, which may not be the one the text uses, and the"),
        "dictionary was not asked.",
        (
            "Definitions shown under CC BY-SA 3.0 "
            "(https://creativecommons.org/licenses/by-sa/3.0); --detail gives each one's "
            "source."
        ),
    ),
    (
        "",
        "FOCUS, from B1 to B2: study these first",
        "",
        f" mask  noun  B2   {_TIMES}2  A covering that hides the face.",
        "",
        f"{_TIMES}n is how often the text uses the word; each level is the word's CEFR level.",
        ("Each word shows one meaning, which may not be the one the text uses; --detail lists the others."),
        (
            "Definitions shown under CC BY-SA 3.0 "
            "(https://creativecommons.org/licenses/by-sa/3.0); --detail gives each one's "
            "source."
        ),
    ),
    (
        "",
        "FOCUS, from B1 to B2: study these first",
        "",
        f" mask  noun  B2   {_TIMES}2  A covering that hides the face.",
        "",
        f"{_TIMES}n is how often the text uses the word; each level is the word's CEFR level.",
        ("Meanings are WordNet's, one for each word, which may not be the one the text uses; --detail lists"),
        "the others, and the dictionary was not asked.",
        (
            "Definitions shown under CC BY-SA 3.0 "
            "(https://creativecommons.org/licenses/by-sa/3.0); --detail gives each one's "
            "source."
        ),
    ),
)


def _pinned_tables() -> tuple[tuple[str, ...], ...]:
    """
    The table of each of six sets of items at 100 columns, one line each with
    its trailing spaces cut: the four outcomes of the note about other
    meanings, the dictionary asked or not, and a word whose other meaning is a
    second definition alone.
    """

    two_definitions = _item(
        "mask",
        StudyTier.FOCUS,
        CefrLevel.B2,
        example_sentence="The King wore a black mask.",
        dictionary=replace(
            _FOUND,
            definitions=(
                *_FOUND.definitions,
                SelectedDefinition(
                    text="To hide the face with a covering.",
                    example=None,
                    part_of_speech_matched=False,
                ),
            ),
        ),
    )

    tables: list[tuple[str, ...]] = []

    for (
        asked,
        items,
    ) in (
        (
            True,
            (_LANDAU,),
        ),
        (
            True,
            _ITEMS,
        ),
        (
            False,
            (_LANDAU,),
        ),
        (
            False,
            _ITEMS,
        ),
        (
            True,
            (two_definitions,),
        ),
        (
            False,
            (two_definitions,),
        ),
    ):
        analysis = _completed(
            include_dictionary=asked,
            items=items,
        )

        console = Console(
            width=100,
            record=True,
        )

        render_items(
            analysis=analysis,
            items=items,
            console=console,
        )

        tables.append(
            tuple(line.rstrip() for line in console.export_text().splitlines()),
        )

    return tuple(
        tables,
    )


@final
class TestWhatTheCardsLeaveAlone:
    def test_the_table_with_its_notes_and_license_line_is_what_it_was_before_the_cards_changed(
        self,
    ) -> None:
        assert _pinned_tables() == _PINNED_TABLES

    def test_a_card_lists_up_to_as_many_meanings_from_each_source_as_the_note_says(
        self,
    ) -> None:
        assert (
            DEFINITIONS_PER_ITEM,
            SENSES_PER_ITEM,
        ) == (
            3,
            3,
        )

    @mark.parametrize(
        argnames=(
            "word",
            "level",
        ),
        argvalues=(
            (
                "mask",
                "B2",
            ),
            (
                "treachery",
                "C2",
            ),
            (
                "window",
                "A1",
            ),
            (
                "photograph",
                "A2",
            ),
        ),
    )
    def test_the_level_and_the_count_of_a_row_are_plain_in_every_tier(
        self,
        *,
        word: str,
        level: str,
    ) -> None:
        match = search(
            pattern=rf"{word}\x1b\[0m +\x1b\[2mnoun\x1b\[0m([^\x1b]*)",
            string=_drawn(
                cards=False,
                no_color=False,
            ),
        )

        assert match is not None, word

        assert level in match[1], match[1]

        assert f"{_TIMES}2" in match[1], match[1]


@final
class TestTheListing:
    def test_each_analysis_takes_two_lines_under_a_heading_that_labels_the_time_utc(
        self,
    ) -> None:
        summaries = _summaries(
            titles=(
                (
                    "standard input",
                    DocumentOrigin.CUSTOM_TEXT,
                ),
                (
                    "foo",
                    DocumentOrigin.CUSTOM_TEXT,
                ),
                (
                    "bar",
                    DocumentOrigin.NEW_YORK_TIMES,
                ),
            ),
        )

        console = Console(
            width=80,
            record=True,
        )

        render_listing(
            summaries=summaries,
            console=console,
        )

        lines = tuple(line.rstrip() for line in console.export_text().splitlines())

        assert lines[0] == "Id                                    Requested (UTC)   Level Status    To study"

        assert lines[1] == "    Text"

        assert len(
            lines,
        ) == 2 + 2 * len(
            summaries,
        )

        for (
            index,
            (
                summary,
                label,
            ),
        ) in enumerate(
            iterable=zip(
                summaries,
                (
                    "read from standard input",
                    "foo",
                    "bar",
                ),
                strict=True,
            ),
        ):
            assert lines[2 + 2 * index] == f"{summary.analysis_id}  1970-01-01 00:00  A2    completed    1,144"

            assert lines[3 + 2 * index] == f"    {label}"

        assert "custom_text" not in "\n".join(
            lines,
        )

        assert "new_york_times" not in "\n".join(
            lines,
        )

        assert (
            _widest(
                "\n".join(
                    lines,
                ),
            )
            <= 80
        )

    def test_a_title_longer_than_the_line_wraps_inside_its_own_indent(
        self,
    ) -> None:
        console = Console(
            width=80,
            record=True,
        )

        render_listing(
            summaries=_summaries(
                titles=(
                    (
                        _LONG_MEANING,
                        DocumentOrigin.CUSTOM_TEXT,
                    ),
                ),
            ),
            console=console,
        )

        lines = tuple(line.rstrip() for line in console.export_text().splitlines())

        label = lines[3:]

        assert (
            len(
                label,
            )
            > 1
        )

        assert all(
            line.startswith(
                "    ",
            )
            for line in label
        )

        assert (
            _widest(
                "\n".join(
                    lines,
                ),
            )
            <= 80
        )

        assert _LONG_MEANING in _words(
            "\n".join(
                label,
            ),
        )

    @mark.parametrize(
        argnames=(
            "status",
            "study_count",
            "row",
        ),
        argvalues=(
            (
                AnalysisStatus.COMPLETED,
                99999,
                "  1970-01-01 00:00  A2    completed   99,999",
            ),
            (
                AnalysisStatus.PROCESSING,
                0,
                "  1970-01-01 00:00  A2    processing       0",
            ),
            (
                AnalysisStatus.REQUESTED,
                0,
                "  1970-01-01 00:00  A2    requested        0",
            ),
            (
                AnalysisStatus.FAILED,
                0,
                "  1970-01-01 00:00  A2    failed           0",
            ),
            (
                AnalysisStatus.COMPLETED,
                None,
                "  1970-01-01 00:00  A2    completed        -",
            ),
        ),
        ids=(
            "completed_99999",
            "processing_0",
            "requested_0",
            "failed_0",
            "completed_unknown",
        ),
    )
    def test_every_line_fits_80_columns_whatever_the_status_and_the_count(
        self,
        *,
        status: AnalysisStatus,
        study_count: int | None,
        row: str,
    ) -> None:
        summary = replace(
            _summaries(
                titles=(
                    (
                        "foo",
                        DocumentOrigin.CUSTOM_TEXT,
                    ),
                ),
            )[0],
            status=status,
            study_count=study_count,
        )

        console = Console(
            width=80,
            record=True,
        )

        render_listing(
            summaries=(summary,),
            console=console,
        )

        lines = tuple(line.rstrip() for line in console.export_text().splitlines())

        assert lines[0] == "Id                                    Requested (UTC)   Level Status    To study"

        assert lines[2] == f"{summary.analysis_id}{row}"

        assert (
            len(
                lines,
            )
            == 4
        )

        assert (
            _widest(
                "\n".join(
                    lines,
                ),
            )
            <= 80
        )

    def test_an_empty_listing_says_so(
        self,
    ) -> None:
        console = Console(
            width=80,
            record=True,
        )

        render_listing(
            summaries=(),
            console=console,
        )

        assert console.export_text() == "No analyses yet.\n"


# NOTE:
# A value that comes from outside the program: markup, an emoji code, a control sequence that would move a cursor, and
# a character that would reverse what follows it.
_HOSTILE: Final = "[bold]foo[/bold] :smile: \x1b[31mbar\u202ebaz"

# NOTE:
# A failure's code is the text before the first colon and a space, so the emoji code in this one is followed by an
# escape character and not by a space, which would end the code inside it.
_HOSTILE_CODE: Final = "Foo[bold]:smile:\x1b[31m"


@final
class TestTheEscape:
    def test_a_control_character_is_written_as_the_error_line_writes_it_and_a_backslash_stays(
        self,
    ) -> None:
        assert (
            visible(
                message="foo\x1b[2Jbar\nbaz\rqux\t\x00\x7f\x9b",
            )
            == "foo\\x1b[2Jbar\\nbaz\\rqux\\t\\x00\\x7f\\x9b"
        )

        assert (
            visible(
                message="foo\\",
            )
            == "foo\\"
        )

    def test_a_character_that_breaks_or_reorders_a_line_is_written_out(
        self,
    ) -> None:
        assert (
            visible(
                message="\u2028\u2029\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069",
            )
            == "\\u2028\\u2029\\u202a\\u202b\\u202c\\u202d\\u202e\\u2066\\u2067\\u2068\\u2069"
        )

    def test_a_character_a_word_can_need_stays_as_typed(
        self,
    ) -> None:
        kept = "foo\u00adbar\u061cbaz\u200bqux\u200cquux\u200dcorge\u200egrault\u200fgarply\u2060waldo\ufefffred"

        assert (
            visible(
                message=kept,
            )
            == kept
        )

    def test_a_code_point_beside_the_ones_written_out_stays_as_typed(
        self,
    ) -> None:
        kept = "foo\u2027bar\u202fbaz\u2065qux\u206aquux"

        assert (
            visible(
                message=kept,
            )
            == kept
        )

    def test_a_title_a_meaning_an_attribution_and_a_failure_reason_are_drawn_as_typed(
        self,
    ) -> None:
        borrowed = _completed(
            document=Document(
                title=_HOSTILE,
                text="foo",
                origin=DocumentOrigin.NEW_YORK_TIMES,
                reference="rss/foo",
                attribution=_HOSTILE,
                references=(
                    Reference(
                        title=_HOSTILE,
                        url="https://example.com/foo",
                    ),
                ),
                retention=timedelta(
                    hours=24,
                ),
            ),
            items=(
                _item(
                    "foo",
                    StudyTier.FOCUS,
                    CefrLevel.B2,
                    example_sentence=_HOSTILE,
                    dictionary=_defined(
                        _HOSTILE,
                    ),
                ),
            ),
        )

        failed = _unfinished(
            status=AnalysisStatus.FAILED,
            reason=f"{_HOSTILE_CODE}: bar",
        )

        written = "[bold]foo[/bold] :smile: \\x1b[31mbar\\u202ebaz"

        written_code = "Foo[bold]:smile:\\x1b[31m"

        for text in (
            *_forms(
                borrowed,
            ),
            _header(
                failed,
            ),
            _figures(
                failed,
            ),
        ):
            assert "\x1b" not in text

            assert "\u202e" not in text

            assert "😄" not in text

        for text in _forms(
            borrowed,
        ):
            assert (
                text.count(
                    written,
                )
                >= 3
            )

        assert f"Failure {written_code}: bar" in _words(
            _figures(
                failed,
            ),
        )

        assert f"code {written_code};" in _header(
            failed,
        )

    def test_the_json_of_the_same_analysis_keeps_every_value_as_it_is(
        self,
    ) -> None:
        analysis = _completed(
            document=Document(
                title=_HOSTILE,
                text="foo",
                origin=DocumentOrigin.NEW_YORK_TIMES,
                reference="rss/foo",
                attribution=_HOSTILE,
                retention=timedelta(
                    hours=24,
                ),
            ),
            items=(
                _item(
                    "foo",
                    StudyTier.FOCUS,
                    CefrLevel.B2,
                    example_sentence=_HOSTILE,
                    dictionary=_defined(
                        _HOSTILE,
                    ),
                ),
            ),
        )

        payload = loads(
            s=to_json(
                analysis=analysis,
            ),
        )

        assert payload["document"]["title"] == _HOSTILE

        assert payload["document"]["attribution"] == _HOSTILE

        assert payload["items"][0]["gloss"]["text"] == _HOSTILE

        failed = _unfinished(
            status=AnalysisStatus.FAILED,
            reason=_HOSTILE,
        )

        assert (
            loads(
                s=to_json(
                    analysis=failed,
                ),
            )["failure_reason"]
            == _HOSTILE
        )


_runner: Final = CliRunner()


@fixture
def inside(
    *,
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> Path:
    monkeypatch.chdir(
        path=tmp_path,
    )

    return tmp_path


def _serving(
    analysis: Analysis,
    /,
    *,
    monkeypatch: MonkeyPatch,
) -> None:
    """
    Make every command that reaches an analysis answer with `analysis`.
    """

    async def analyze_locally(
        *,
        request: AnalysisRequest,
        settings: Settings,
        progress: AnalysisProgress = UNWATCHED,
        watch: DictionaryWatch | None = None,
    ) -> Analysis:
        return analysis

    async def analyze_remotely(
        *,
        request: AnalysisRequest,
        settings: Settings,
        wait: bool,
        timeout_seconds: float,
        progress: AnalysisProgress = UNWATCHED,
        watch: DictionaryWatch | None = None,
    ) -> Analysis:
        return analysis

    async def show(
        *,
        analysis_id: AnalysisId,
        settings: Settings,
        local: bool,
    ) -> WatchedAnalysis:
        return WatchedAnalysis(
            analysis=analysis,
            progress=None,
        )

    for (
        name,
        double,
    ) in (
        (
            "analyze_locally",
            analyze_locally,
        ),
        (
            "analyze_remotely",
            analyze_remotely,
        ),
        (
            "show",
            show,
        ),
    ):
        monkeypatch.setattr(
            target=commands,
            name=name,
            value=double,
        )


def _consoles(
    *,
    monkeypatch: MonkeyPatch,
) -> Console:
    """
    Give the command consoles a width of their own, and return the one for
    standard error, which records what it prints.
    """

    monkeypatch.setattr(
        target=main,
        name="_console",
        value=Console(
            width=100,
        ),
    )

    errors = Console(
        stderr=True,
        width=100,
        record=True,
    )

    monkeypatch.setattr(
        target=main,
        name="_errors",
        value=errors,
    )

    return errors


def _figures_of(
    analysis: Analysis,
    /,
) -> str:
    console = Console(
        width=100,
        record=True,
    )

    render_figures(
        analysis=analysis,
        console=console,
    )

    return console.export_text()


_FORMS: Final = MappingProxyType(
    mapping={
        "table": (),
        "detail": ("--detail",),
        "json": ("--json",),
        "csv": (
            "--csv",
            "out.csv",
        ),
    },
)

_COMMANDS: Final = MappingProxyType(
    mapping={
        "analyze local": (
            "analyze",
            "foo.txt",
            "--level",
            "B1",
            "--no-dictionary",
            "--local",
        ),
        "analyze remote": (
            "analyze",
            "foo.txt",
            "--level",
            "B1",
            "--no-dictionary",
            "--remote",
        ),
        "show local": (
            "show",
            str(
                object=AnalysisId.new(),
            ),
            "--local",
        ),
        "show remote": (
            "show",
            str(
                object=AnalysisId.new(),
            ),
            "--remote",
        ),
    },
)


@final
class TestTheOperatorsFiguresThroughTheCommands:
    @mark.parametrize(
        argnames="form",
        argvalues=tuple(
            _FORMS,
        ),
    )
    @mark.parametrize(
        argnames="command",
        argvalues=tuple(
            _COMMANDS,
        ),
    )
    def test_the_figures_follow_whatever_the_command_prints_on_standard_error_and_change_nothing_on_standard_output(
        self,
        *,
        inside: Path,
        monkeypatch: MonkeyPatch,
        command: str,
        form: str,
    ) -> None:
        (inside / "foo.txt").write_text(
            data="foo",
            encoding="utf-8",
        )

        analysis = _completed()

        _serving(
            analysis,
            monkeypatch=monkeypatch,
        )

        _consoles(
            monkeypatch=monkeypatch,
        )

        arguments = (
            *_COMMANDS[command],
            *_FORMS[form],
        )

        learner = _runner.invoke(
            app=app,
            args=arguments,
        )

        operator = _runner.invoke(
            app=app,
            args=[
                *arguments,
                "--view",
                "operator",
            ],
        )

        assert learner.exit_code == 0, learner.output

        assert operator.exit_code == 0, operator.output

        assert operator.stdout == learner.stdout

        assert learner.stderr == ""

        assert operator.stderr.endswith(
            _figures_of(
                analysis,
            ),
        )

    @mark.parametrize(
        argnames="command",
        argvalues=(
            "analyze local",
            "analyze remote",
        ),
    )
    def test_a_failed_analysis_prints_its_whole_reason_first_and_analyze_still_exits_one(
        self,
        *,
        inside: Path,
        monkeypatch: MonkeyPatch,
        command: str,
    ) -> None:
        (inside / "foo.txt").write_text(
            data="foo",
            encoding="utf-8",
        )

        analysis = _unfinished(
            status=AnalysisStatus.FAILED,
        )

        _serving(
            analysis,
            monkeypatch=monkeypatch,
        )

        _consoles(
            monkeypatch=monkeypatch,
        )

        result = _runner.invoke(
            app=app,
            args=[
                *_COMMANDS[command],
                "--view",
                "operator",
            ],
        )

        assert result.exit_code == 1

        figures = _figures_of(
            analysis,
        )

        assert result.stderr.endswith(
            figures,
        )

        assert figures.splitlines()[2].split() == [
            "Failure",
            "RuntimeError:",
            "foo",
        ]

        shown = _runner.invoke(
            app=app,
            args=[
                *_COMMANDS["show local"],
                "--view",
                "operator",
            ],
        )

        assert shown.exit_code == 0, shown.output

        assert shown.stderr.endswith(
            figures,
        )

    def test_a_running_analysis_has_no_levels_and_no_timing_and_the_figures_follow_the_note(
        self,
        *,
        inside: Path,
        monkeypatch: MonkeyPatch,
    ) -> None:
        analysis = _unfinished(
            status=AnalysisStatus.PROCESSING,
        )

        _serving(
            analysis,
            monkeypatch=monkeypatch,
        )

        _consoles(
            monkeypatch=monkeypatch,
        )

        result = _runner.invoke(
            app=app,
            args=[
                "show",
                str(
                    object=analysis.id,
                ),
                "--view",
                "operator",
            ],
        )

        assert result.exit_code == 0, result.output

        figures = _figures_of(
            analysis,
        )

        assert "Levels" not in figures

        assert "Timing" not in figures

        output = _words(
            result.output,
        )

        assert output.endswith(
            _words(
                figures,
            ),
        )

        note = output.index(
            "a local analysis goes on only while the command that runs it is running",
        )

        assert note < output.index(
            f"Analysis {analysis.id}",
        )

    def test_no_wait_shows_no_analysis_and_so_prints_no_figures(
        self,
        *,
        inside: Path,
        monkeypatch: MonkeyPatch,
    ) -> None:
        (inside / "foo.txt").write_text(
            data="foo",
            encoding="utf-8",
        )

        _serving(
            _unfinished(
                status=AnalysisStatus.REQUESTED,
            ),
            monkeypatch=monkeypatch,
        )

        _consoles(
            monkeypatch=monkeypatch,
        )

        result = _runner.invoke(
            app=app,
            args=[
                "analyze",
                "foo.txt",
                "--level",
                "B1",
                "--remote",
                "--no-wait",
                "--view",
                "operator",
            ],
        )

        assert result.exit_code == 0, result.output

        assert "requested analysis" in result.stdout

        assert "Analysis " not in result.stderr


# TEST:
# A sense with synonyms, a broader concept, and an opposite, and a second with an opposite alone.
_WITH_AN_OPPOSITE: Final = replace(
    _PERFIDY,
    antonyms=(
        "foo",
        "bar",
        "baz",
    ),
)

_WITH_AN_OPPOSITE_ALONE: Final = replace(
    _sense(
        "a gloss of another sense",
    ),
    antonyms=("qux",),
)


def _cards_on(
    encoding: str,
    /,
) -> str:
    console = Console(
        file=TextIOWrapper(
            buffer=BytesIO(),
            encoding=encoding,
        ),
        width=300,
        record=True,
    )

    # NOTE:
    # The stream as every command has it: the root callback sets the rule on standard output before a command writes a
    # card, so the multiplication sign of a card's count is written as `x` where the stream cannot encode it.
    keep_cells_on(
        streams=(console.file,),
    )

    render_cards(
        items=(
            _item(
                "mask",
                StudyTier.FOCUS,
                CefrLevel.B2,
                example_sentence="The King wore a black mask.",
                senses=(
                    _WITH_AN_OPPOSITE,
                    _WITH_AN_OPPOSITE_ALONE,
                ),
            ),
        ),
        console=console,
    )

    return console.export_text()


@final
class TestHowAnOppositeIsWritten:
    @mark.parametrize(
        argnames="encoding",
        argvalues=(
            "ascii",
            "iso8859-1",
        ),
    )
    def test_an_ascii_console_writes_the_opposites_of_a_sense_in_words(
        self,
        *,
        encoding: str,
    ) -> None:
        text = _cards_on(
            encoding,
        )

        assert "same as perfidy, perfidiousness; opposite of foo, bar" in text

        assert "a gloss of another sense  opposite of qux" in text

        assert "\N{NOT EQUAL TO}" not in text

        assert "!=" not in text

        # NOTE:
        # No related word is introduced by the mark of a synonym or of a broader term any longer.
        assert (
            search(
                pattern=r"(^|\s\s)[=<]\s",
                string=text,
            )
            is None
        )

    def test_a_console_that_writes_utf_8_writes_them_in_words_too(
        self,
    ) -> None:
        text = _cards_on(
            "utf-8",
        )

        assert "same as perfidy, perfidiousness; opposite of foo, bar" in text

        assert "a gloss of another sense  opposite of qux" in text

        assert "\N{NOT EQUAL TO}" not in text

        assert "!=" not in text
