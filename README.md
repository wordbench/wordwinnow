# Wordwinnow

Winnow a text into the vocabulary worth a learner's attention.

[![CI](https://github.com/wordbench/wordwinnow/actions/workflows/ci.yml/badge.svg)](https://github.com/wordbench/wordwinnow/actions/workflows/ci.yml)
[![License: PolyForm Strict 1.0.0](https://img.shields.io/badge/license-PolyForm%20Strict%201.0.0-informational)](https://github.com/wordbench/wordwinnow/blob/v2.5.0/LICENSE)
[![Engineering conventions v1.2.0](https://img.shields.io/badge/engineering%20conventions-v1.2.0-informational)](https://github.com/olegturzhanskii/engineering-conventions/blob/v1.2.0/STANDARD.md)

You have a text you want to read in English: an article, a chapter, the
subtitles of an episode.

Some of its words are already yours, some are within reach, and some are
beyond you for now.

Wordwinnow reads the text, gives every word a [CEFR](https://www.coe.int/en/web/common-european-framework-reference-languages) level, and places each
word against the level you have and the level you are working toward.

It is for a learner of English at about A2 to B2 who is comfortable typing
commands in a terminal, on macOS or Linux; it is not tested on Windows.

It does not translate, and the meaning it gives a word is one candidate, which
may not be the meaning the text uses.

> **The word has a level.**
>
> **The learner has a goal.**
>
> **The tier is where they meet.**

It points; you decide which words to learn, and the learning stays yours.

For the engineering behind it, [How it is built](#how-it-is-built) shows the same pipeline as
services over PostgreSQL, Kafka, Redis, and ClickHouse, a view of its
dictionary client at work, and the experiment that chose its level model.

## What you get

![The story's opening, its A2 study list, two cards, known words, flashcards, C1](docs/images/demo.gif)

[An example report](docs/example-report.md) is a representative, unedited presentation of a real
analysis of the sample story the third command below reads: the overview table
that command prints, which lists 40 of the words the analysis found, then
detailed cards for the same 40 words.

## Running it

```sh
uv tool install --python 3.14 https://github.com/wordbench/wordwinnow/releases/download/v2.5.0/wordwinnow-2.5.0-py3-none-any.whl
```

```sh
wordwinnow setup
```

```sh
curl -sSfL https://raw.githubusercontent.com/wordbench/wordwinnow/v2.5.0/data/corpus/a-scandal-in-bohemia.txt | wordwinnow analyze - --level A2 --target B1 --no-dictionary
```

Installing needs [uv](https://docs.astral.sh/uv/), and `--python 3.14` names the Python version Wordwinnow
is tested on, which uv fetches if your system lacks it.

If you do not have uv yet, [its installer](https://docs.astral.sh/uv/getting-started/installation/) is one command.

Installing downloads about 120 to 150 MB, depending on the system, and more
when uv fetches Python too; `wordwinnow setup` downloads about 17 MB more.

The report then takes seconds; without `--no-dictionary`, every word to study is
first a question to the dictionary, so a new text takes minutes.

Those commands install the command, set it up, and analyze "A Scandal in
Bohemia," the first Sherlock Holmes short story, in one process against a
SQLite file in your user data directory, for a learner at A2 working toward
B1, with the level model `wordwinnow setup` trains for the words the reference
lists do not cover; [`data/corpus/README.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/data/corpus/README.md) says why it is this story.

[`docs/getting-started.md`](docs/getting-started.md) takes it from here.

## What it does

Give it a text and three facts about yourself: your level, your target level,
and the words you already know.

It answers with the vocabulary of the text in study order, each word with its
level and one candidate meaning, and, on its card, the first sentence of the
text that uses it, then some of the word's meanings, those the analysis kept.

The text can be a file of your own, in plain text, Markdown, SRT, or WebVTT,
or one of the New York Times sources the tool fetches for you.

The report is a table, one card per word, JSON or CSV for another program, or
flashcards for Anki or Quizlet.

It reads a text one word at a time, gives each word one level for each part of
speech it takes, and knows you by three facts: your level, the level you are
working toward, and the words you already know; [`docs/product.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/product.md) says who
that serves, what it costs, and how it relates to Wordbench, and
[`data/corpus/README.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/data/corpus/README.md) tells where the idea came from.

## The name

To winnow is to separate grain from chaff by letting the wind carry off what
is light; Wordwinnow does that to a text, with what you tell it about yourself
as the wind, and separates the words that deserve your attention now from the
ones to keep for later and the ones you likely know already.

The name is *word* and *winnow*.

Split another way, it also spells *word, win, now*, a second reading that is
there on purpose: the words you can win from a text you want to read, while
you read it.

## How it is built

```mermaid
flowchart LR
    T["a text"] --> L["sentences, tokens,\ntags, lemmas"]
    L --> V["vocabulary items"]
    V --> S["WordNet senses"]
    S --> D["a CEFR level per word:\nreference list, model,\nor frequency heuristic"]
    D --> E["Free Dictionary\ndefinitions, examples,\npronunciation"]
    E --> W["winnowing:\nFOCUS, STRETCH,\nREVIEW, KNOWN"]
    P["the learner:\nlevel, target,\nknown words"] --> W
```

The level model, for the words the reference lists do not cover, was chosen by
cross-validation in [a notebook](https://github.com/wordbench/wordwinnow/blob/v2.5.0/notebooks/cefr_level_classification.ipynb) that also scores it against three baselines
on list words held out from its training; anyone can rerun it from a clone.

[`docs/domain.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/domain.md#the-level-model) gives its numbers, and what they leave out: the model is
tested on words from the lists, and used on the words outside them.

From a clone, `make up-full` starts the distributed mode, where the same
pipeline runs as services over PostgreSQL, Kafka, Redis, and ClickHouse, and
the same command with `--remote` sends the text there.

The distributed mode runs from that clone, on one host, for that host's own
user: its services listen on that host alone, and reaching them from another
machine is not supported.

While it works, `analyze` says on standard error what it is doing, and
`--view operator` draws under that line the dictionary client as one loop: a
title that says how the provider has been answering, such as rate-limited or
failing, the breaker, the bucket that paces the requests, the provider, up to
eight words at the client on rows of their own, the last minute of the
client's requests, and a sentence that says why; [the operating guide](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/operating.md#the-operator-view) names
every part.

When the command returns, the panel stays above the report, settled: it keeps
the client's state, the last minute, the sentence, and the tally of the words
that have their answer, and leaves out the words' rows; after the report,
`--view operator` prints the analysis's figures too, on standard error.

![The operator's view of retries, a word let go, an outage, a recovery, a 429](docs/images/operator.gif)

The recording follows one analysis in the local mode, of three lines of the
story, against a stand-in for the dictionary provider that fails, refuses, and
holds requests on cue: retries that end in an answer, a word that fails all
three tries and is let go to WordNet's meaning, an outage in which a request
already out is answered while the breaker stays open, a failed trial and an
answered one, one 429, and eight requests that hang and are then answered
slowly, until the panel stays, settled, above the report.

Every meaning and related word the two recordings show is WordNet's, the
stand-in's definitions included, under Princeton University's WordNet 3.0
license, which [`NOTICE`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/NOTICE) reproduces with the citation Princeton calls for.

## How the code is organized

The code keeps the rules about words and learners apart from the technologies
that run them, in one package of four layers: the domain, the use cases and
their ports, the adapters, and the deployable services.

The domain imports nothing but the standard library, and a test proves it.

Everything outside the text is an adapter: a document source, the dictionary,
the lexical network, the stores, the message bus.

The analysis itself only ever sees the text, so another endpoint of The New
York Times is one adapter, its two entries in the composition root, and the
topic the command line's help names for it; [`docs/architecture.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/architecture.md) says what
another provider takes.

## Documentation

Start at [`docs/README.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/README.md), which says which document owns which question.

| | |
| --- | --- |
| [`docs/product.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/product.md) | What it is for, what it knows about the learner, and what it will not do |
| [`docs/getting-started.md`](docs/getting-started.md) | Getting it running, in both modes |
| [`docs/domain.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/domain.md) | The vocabulary, the invariants, and how a word gets its level |
| [`docs/architecture.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/architecture.md) | Layers, ports, adapters, events, and one analysis end to end |
| [`docs/operating.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/operating.md) | The commands, the configuration, watching it, recovering it |
| [`docs/performance.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/performance.md) | What was measured, and what to run for it |
| [`notebooks/cefr_level_classification.ipynb`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/notebooks/cefr_level_classification.ipynb) | The experiment that chose the level model, which a clone reruns |

## Status

Wordwinnow has been public since v1.0.0 and is maintained on no fixed
schedule: errors found in it are corrected or named among a release's known
limitations, and releases still add to what it does.

My later work on the same problem, Wordbench, is a separate project and not
yet public; [`docs/product.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/product.md) says how the two relate.

Its license does not permit changing the code, so it takes no pull requests;
[an issue](https://github.com/wordbench/wordwinnow/issues) is the way to report an error.

## Who made it, and how

Generative AI did a substantial part of the engineering work on Wordwinnow,
through models of two families: Claude, by [Anthropic](https://www.anthropic.com), and GPT, by [OpenAI](https://openai.com).

Claude models worked in the codebase: they investigated open questions,
proposed and weighed alternatives, wrote much of the code, tests, and
documentation, traced defects, took measurements, and reviewed and refined the
work.

GPT models worked with me at the level of the whole project: they helped me
assess its state, formulate and organize requirements and reasoning, keep that
reasoning continuous from one stage of the work to the next, find omissions
and inconsistencies, question assumptions and formulations, and review the
engineering method and the documentation.

I decided what Wordwinnow is for and what it leaves to the learner, set its
requirements and constraints, chose the technologies and tools it is built
with, made its architectural and technical decisions, judged the results, and
settled which proposals and implementations went in, which were revised, and
which were dropped.

The roles did not divide into "the AI writes, I approve": problems were
reasoned through together, and proposals and objections came from both sides.

Every change, whoever drafted it, answers to the same tests and the same
coding standard, and nothing went in because the AI reported that it worked.

Who drafted a function or a paragraph is a different question from whose
decisions it embodies: the decisions in Wordwinnow are mine, and so are the
result and the responsibility for it.

## License

Wordwinnow is source-available, not open source.

Its own code, tests, and documentation are licensed under the PolyForm Strict
License 1.0.0, in [`LICENSE`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/LICENSE): you may use them for any noncommercial purpose,
including personal study and research, and so may noncommercial organizations
such as educational institutions; the license does not permit distributing
them, changing them or building new works on them, even privately, or using
them commercially.

Its copyright license reaches the code and the text, not the ideas, methods,
or functionality they express; it does not limit fair use where the law
provides it, and anything it does not permit needs the copyright holder's
separate permission.

The files that enforce the project's coding standard are a separate case:
`tools/check_conventions.py`, `tools/check_commit_message.py`, `.taplo.toml`, and
the Ruff tables `pyproject.toml` marks as copied are unchanged copies from the
[engineering conventions standard](https://github.com/olegturzhanskii/engineering-conventions/blob/v1.2.0/STANDARD.md), a separate project whose rules Wordwinnow
follows rather than a dependency, and they keep that project's
[Apache License 2.0](https://github.com/olegturzhanskii/engineering-conventions/blob/v1.2.0/LICENSE), which does not extend to anything else here.

The reference word lists, the sample story, the dictionary's definitions, the
services Wordwinnow calls, and anything fetched from The New York Times keep
their own terms; [`NOTICE`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/NOTICE) says which, and what GitHub's own terms allow on a
public repository, and [`data/reference/ATTRIBUTION.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/data/reference/ATTRIBUTION.md) and
[`data/corpus/README.md`](https://github.com/wordbench/wordwinnow/blob/v2.5.0/data/corpus/README.md) hold the details.

## Toolchain

Python 3.14, `uv`, `ruff`, `ty`, `pytest`, and `gitleaks`.

NLTK with WordNet 3.0, wordfreq, and scikit-learn for the analysis; SQLite for
the local mode; PostgreSQL, Kafka, Redis, and ClickHouse for the distributed
mode, with Prometheus, Tempo, and Grafana beside it.

`make help` lists the checks, and `make verify` is the one gate.
