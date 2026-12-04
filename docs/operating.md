# Operating

Every command, the configuration, and what to do when something stops.

## The learner's commands

| Command | What it does |
| --- | --- |
| `wordwinnow setup` | Download and prepare what an analysis needs and does not have yet: the NLTK data, the reference lists, and the level model |
| `wordwinnow analyze FILE --level LEVEL` | Analyze a text; `-` reads standard input |
| `wordwinnow analyze --source NAME --topic TOPIC --level LEVEL` | Analyze a document a source fetches |
| `wordwinnow show ID` | Show a stored analysis again, or, with `--remote`, how far one still in progress has come |
| `wordwinnow list` | List recent analyses, the id first |
| `wordwinnow doctor [--install-nltk-data]` | Check the NLTK data, the lists, WordNet, the model, and the sources |
| `wordwinnow --version` | Print the installed version |

`analyze`, `show`, and `list` run in this process against the SQLite store in your
user data directory; `--remote` sends them to the distributed mode's intake
service, which `stats` always reads from.

`analyze FILE` reads plain text, Markdown, SRT, or WebVTT; for anything else,
such as a PDF or a web page, extract the text with a tool of your choice and
pipe it in, `-` reading standard input:

```sh
pdftotext paper.pdf - | wordwinnow analyze - --level B1
```

Poppler's `pdftotext` is one such tool, packaged as `poppler` by Homebrew and as
`poppler-utils` by Debian and Ubuntu; a scanned PDF holds pictures of its pages
rather than text and needs text recognition first, and when the extractor
finds no text, `analyze` refuses the empty document.

A whole web page, given as a file or on standard input, is refused in one
line, because its markup, menus, and links would fill the list with words the
article does not use.

Trafilatura is one tool that extracts an article's text from its page; install
it with uv, as you installed Wordwinnow, in an environment of its own, its
command in the same folder as `wordwinnow`:

```sh
uv tool install --python 3.14 --with pysocks trafilatura
```

`trafilatura --version` then prints its version; PySocks only stops a warning,
on every run, that support for SOCKS proxies is missing, which reading a page
from standard input never uses.

A page then reaches `analyze` as its article's text alone:

```sh
curl -sSfL https://example.com/article | trafilatura | wordwinnow analyze - --level B1
```

A page is recognized by its start, after any blank lines, comments, and XML
declaration, so a fragment of a page, or a page after other text such as the
headers `curl -i` prints, is read as text.

When the shell cannot find `trafilatura`, or Trafilatura finds no article in the
page, it says so on standard error and `analyze` refuses the empty document, so
install it as above or extract the text another way.

| Option | Meaning |
| --- | --- |
| `--level`, `--target` | The level you have, which every analysis requires, and the one you are working toward, one above your level when omitted |
| `--known FILE` | Words you already know, one per line |
| `--no-dictionary` | Skip the provider, which is the right choice offline and the quickest way to see the tool work |
| `--limit N` | With `--source`, how many of the source's items to combine; with `list`, how many analyses to list |
| `--tier`, `--rows` | Which tiers to show, `focus`, `stretch`, `review`, or `known`, and how many words |
| `--detail` | One card per word with pronunciation, its sentence from the text, and the meanings the analysis kept, up to three from each source, each with its own examples and related words |
| `--json`, `--csv FILE` | The whole analysis, or the shown words as CSV, for another program |
| `--anki FILE`, `--quizlet FILE` | The words to study as flashcards, FOCUS then STRETCH unless `--tier` chooses others: a file for Anki to import, or one to paste into Quizlet; with `--detail`, each card also lists up to two other meanings from the same source, and the dictionary's example or WordNet's synonyms; a word with no meaning from the dictionary or WordNet is left out, and the line says how many |
| `--remote` | With `analyze`, `show`, and `list`, use the distributed mode's intake service rather than this process |
| `--no-wait` | With `--remote`, return the id at once |
| `--wait` | With `show` and `--remote`, wait for an analysis still in progress, as `analyze` does |
| `--timeout SECONDS` | With `--remote`, how long `analyze` or `show --wait` waits for the result, 900 by default; the analysis goes on after it, as after Ctrl-C |
| `--view operator` | Under the progress line, what the dictionary is doing, and after the report, on standard error, the analysis's figures; `learner`, the default, shows the line alone |

A command that takes more than a moment says on standard error what it is
doing: the step, a count where the number of steps is known, as for the words
the dictionary is asked about, and the time the step has taken.

It does so only on an interactive terminal and clears the line when it ends,
so a pipe, a file, and the output of `--json` and `--csv` never contain it.

In the dictionary stage the count also says how many words went unanswered.

While some words wait to be asked again for their own reasons and the rest are
still asked, the count also says how many wait.

When only waiting words are left, the line says that they wait to be asked
again and counts down to the next of them asking, and, when a wait is long or
one word waits again, it says within how long WordNet's meaning stands in for
them.

While the dictionary is not answering, the line says so, counts down to the
next check, and says how many words wait and within how long WordNet's meaning
stands in for them.

While words wait out a pause the dictionary asked for, the line says it is
paused, as the dictionary asked, counts down to its end, and says the same of
the words that wait; a pause each lookup waits out inside itself, as a short
one is, shows in the operator view's panel alone.

When the time an analysis waits could not cover the next check, the line says
that the dictionary is not answering and that WordNet's meaning stands in,
because the words that wait are then left unanswered.

Once the stage has answered at least ten words over ten seconds or more of its
last minute, the count also says about how long the stage may still take at
that minute's pace, rounded as coarsely as such an estimate errs; there is
none while the dictionary is not answering or words wait, so it never counts
down through a pause whose end it cannot know.

When the stage goes without an answer for longer than three of its recent gaps
between answers, and five seconds at the least, while the line says what the
stage does, the count says for how long in place of the estimate, because
something the line cannot see is holding the lookups, such as a slow answer,
which the operator view names.

In the distributed mode the line shows the same stages and counts, from what
the worker processing the analysis last wrote beside it, about once a second;
until that first report, it says whether a worker has taken the analysis.

`--view operator` adds a panel under the line with what the dictionary is doing,
which [the operator view](#the-operator-view) describes.

## Sources

`wordwinnow doctor` lists the sources the configuration enables, and
`wordwinnow analyze --help` lists every source with the topic it takes.

| Source | Needs | Topic |
| --- | --- | --- |
| `nyt-rss` | nothing | A feed name as The New York Times spells it: `Science`, `World`, `HomePage` |
| `nyt-top-stories` | the key | A section: `science`, `world`, `books/review` |
| `nyt-most-popular` | the key | `viewed`, `emailed`, or `shared`, with an optional period: `viewed/30` |
| `nyt-article-search` | the key | A query; ten articles per request, newest first |
| `nyt-archive` | the key | A month: `2026-08`; one response of about twenty megabytes |

### The New York Times

<a href="https://developer.nytimes.com">
<picture>
<source
media="(prefers-color-scheme: dark)"
srcset="https://developer.nytimes.com/files/poweredby_nytimes_150c.png">
<img
alt="Data provided by The New York Times"
src="https://developer.nytimes.com/files/poweredby_nytimes_150a.png">
</picture>
</a>

The logo is The New York Times's own, shown unaltered and linked to its
developer network as its branding guide asks of applications that display its
content; Wordwinnow is not affiliated with or endorsed by The New York Times.

The feeds and the APIs give headlines, abstracts, links, and, from article
search and the archive, each article's lead paragraph; none of them gives a
whole article.

The feeds need nothing, and every other source needs a key of your own:

1. Create a free account at <https://developer.nytimes.com>.
2. Create an app there for your own use of Wordwinnow, and enable the APIs the
   sources call: Top Stories, Most Popular, Article Search, and Archive.
3. Put the app's key in `WORDWINNOW_NYT_API_KEY`, kept as [Configuration](#configuration)
   describes, and run `wordwinnow doctor` to see the sources it enables.

The network offers more APIs than these: the Books API, for one, answers with
best-seller lists and links to reviews rather than text to read, so no source
uses it.

The terms allow one key per application, so a key is never shared, and the one
that travels in a request's URL is redacted from logs and spans.

The budget published for a key is five requests a minute and five hundred a
day; article search asks for at most five pages per analysis, and a request
over the budget is reported as the source being unavailable.

What The New York Times asks, and what Wordwinnow does about it:

| The terms ask | Wordwinnow |
| --- | --- |
| Attribution wherever their content is shown | Prints "Data provided by The New York Times" above the list of words, the written form the branding guide allows where a logo cannot be shown |
| A link to their page for every piece | Prints each story's link beside its headline |
| No change to headlines, content, or links | Keeps each headline and abstract as its own paragraph, exactly as fetched |
| No caching for users beyond 24 hours | Deletes an analysis once 24 hours have passed since it was requested, before anyone can read it again, and leaves the text and the sentences out of `--json`, `--csv`, `--anki`, and `--quizlet`; the JSON keeps the attribution and each story's headline and link |
| No commercial use, and no software product or machine learning built on their content | Trains, fits, and evaluates nothing on it: the level model learns its labels from the reference lists alone, and the frequency heuristic's boundaries, fitted once to the same lists, are fixed |
| No archived or cached data sets for others | Keeps no text of theirs in its stores past the day; the per-word facts of an analysis, a lemma with its level, tier, and count, stay in the analytics store |
| A reasonable request volume | Asks for one feed or a few pages per analysis |

This is how the project reads the terms, not legal advice: read the current
[Terms of Use](https://developer.nytimes.com/terms) and the [branding guide](https://developer.nytimes.com/branding) before you register, and use the
sources for your own noncommercial study.

## The operator's commands

| Command | What it does |
| --- | --- |
| `wordwinnow stats` | Summarize every completed analysis from ClickHouse |
| `wordwinnow db upgrade` | Bring the analysis store's schema up to date |
| `wordwinnow serve intake`, `wordwinnow serve enrichment` | Run one HTTP service |
| `wordwinnow work analysis`, `wordwinnow work aggregation` | Run one worker |
| `wordwinnow admin requeue` | Hand stale analyses back to the workers |
| `wordwinnow ml experiment`, `wordwinnow ml train` | Rerun the level experiment; train the shipped model |
| `wordwinnow bench stages`, `bench enrichment`, `bench throughput`, `bench plot` | The performance experiments |

## The distributed mode

```sh
make up-full
```

```sh
docker compose --profile full up -d --scale analysis-worker=4
```

That is how the worker count changes; the requested-analyses topic has four
partitions, so a fifth worker would idle.

A `docker compose` command run by hand skips the check that `make up` and
`make up-full` make of what Compose would start, so it is safe only while no
file of the stack has changed since `make up-full` checked it.

Before either target starts anything, it writes the stack's two generated
passwords into `.env` where they are absent, and `make up-full` ends by saying
where Grafana's is.

["Security"](#security) says what each password guards and how to change it.

`make down` stops everything and keeps the named volumes, so the next
`make up-full` finds the analyses, the queue, the dictionary cache, the facts,
and the traces where they were; `make reset CONFIRM=1` stops everything and
deletes them, and without `CONFIRM=1` it only says what it would delete.

| Volume | Holds | `make down` | `make reset CONFIRM=1` |
| --- | --- | --- | --- |
| `postgres-data` | The analyses, with their texts while they may be kept | Kept | Deleted |
| `kafka-data` | The topics, with any request no worker has taken yet | Kept | Deleted |
| `redis-data` | The dictionary cache | Kept | Deleted |
| `clickhouse-data` | The per-word facts `wordwinnow stats` summarizes | Kept | Deleted |
| `tempo-data` | The traces | Kept | Deleted |
| Anonymous, from the Prometheus and Kafka images | Prometheus's samples; Kafka leaves its two empty | Deleted | Deleted |

The anonymous volumes the Prometheus and Kafka images declare for themselves
are a new container's every time, so `make down` removes them rather than
leaving them behind; a Prometheus that keeps its samples between runs would
need a named volume of its own.

### When a command cannot reach intake

A command that intake cannot serve prints one line that begins `error:` and
exits with status 1, and the line says which of eight things happened.

`<address>` is the scheme, host, and port that `WORDWINNOW_INTAKE_URL` names.

| The line says | What happened | What to check |
| --- | --- | --- |
| `WORDWINNOW_INTAKE_URL is "<value>", which is not an http:// or https:// address with a host` | The setting is no address the command can use, which it finds before any request, so a command that does not need intake never meets it | The setting, in the environment and in a `.env` file in the working directory |
| `WORDWINNOW_INTAKE_URL has more than a scheme, a host, and a port; set it to the address alone, <address>` | The setting holds a path, a query, a fragment, or a user and a password, which the command finds before any request; intake serves its routes at the root of its address and authenticates no one, so none of them helps | The setting, in the environment and in a `.env` file in the working directory, which `<address>` says what to set it to |
| `no intake service answered at <address> (<reason>)` | Nothing accepted a connection at the address; the line ends with what the command does without `--remote`, where it has a local mode | That the services are running and that the address is theirs |
| `the intake service at <address> took the connection but did not answer within 60 s`, or `… broke off without an answer (<reason>)` | A server accepted the connection and then did not answer in time, or ended the exchange | The log of the service at the address |
| `something answered at <address>, but not as a Wordwinnow intake service (HTTP <status>, <media type>)` | A server answered with a 404, a 405, a 501, or a web page, none of which intake sends except as an error it names, or with a redirect, which the command never follows, or with an answer below 400 whose body is not JSON | That the address is intake's and not another program's |
| `the service at <address> answered HTTP <status> with JSON this command cannot read; if it is the intake service, its version may not match this command's` | A server answered below 300 with JSON that is not the answer the command asked for, as another version of the intake service may send | That the address is intake's, and that the command and the services are of one version |
| `the service at <address> failed (HTTP <status>); if it is the intake service, its log says why` | A server answered with an error in the 500s that names no problem | The log of the service at the address |
| The detail of the error intake named, or `intake <METHOD> <path> answered HTTP <status>` | Intake refused the request | The detail, or the request it describes |

Every `error:` line is one line, however long, and a control character in it,
such as a line feed or an escape in what a server sent, is shown as `\n` or
`\x1b`, and a character that would reorder or break the line, such as U+202E, as
`\u202e`.

## Security

The distributed mode runs from a clone of the repository, with its Compose
file, on one host, for that host's one user.

The clone is the only supported way to start, stop, upgrade, and observe its
services.

Nothing the distributed mode starts listens beyond its host unless an operator
configures it to, which is unsupported.

Intake and enrichment authenticate no one, and no web page but the pages they
serve themselves may use them.

Whatever else the Compose file publishes, the stores and Grafana, listens on
the host's loopback interface alone.

Reaching the services from beyond the host would need authentication and TLS
that Wordwinnow does not have, so it is outside the product.

This is the current boundary of the product, and it says where its protections
stop: they stand against another machine and against a web page, none of them
is authentication, and none protects the stack from another user or process of
the same host.

Supported, on a single-user machine with Docker:

- Starting the full stack from a clone with `make up-full`, stopping it with
  `make down`, and deleting its data with `make reset CONFIRM=1`.
- Starting the stores alone with `make up`, for the integration lane.
- The installed command, or a clone's `uv run wordwinnow`, sending `analyze`,
  `show`, `list`, `stats`, and `admin requeue` to that stack on the same host, at the
  default address or the one `WORDWINNOW_INTAKE_URL` names.
- Opening, in a browser on that host, the services' own pages that
  ["Watching it"](#watching-it) shows, and Grafana.
- More analysis workers within Compose, `--scale analysis-worker=N`, up to the
  topic's four partitions.

Unsupported, whether or not it happens to work:

- Running `db upgrade`, `serve`, or `work` from the installed wheel against
  infrastructure you provide; these commands are what the Compose file runs.
- A deployment bundle, a published image, or any other way to run the services
  without a clone.
- Reaching the services from another machine, from a shared or multi-user
  host, or from the internet, including behind a proxy, TLS, or authentication
  you add.
- Another site's web page as a client of intake or enrichment.
- More than one enrichment service, whose circuit breakers would not be
  shared.
- The distributed mode as a learner's first path, which the local mode is.

### Three kinds of protection

| Kind | What provides it | What it is not |
| --- | --- | --- |
| Against another machine | Every process listens on `127.0.0.1` unless told otherwise, and the Compose file publishes every port on `127.0.0.1` alone | Authentication |
| Against a web page | The `Host` check, the check of the site, the JSON body that stays JSON, Grafana answering only as `localhost`, and Prometheus and Tempo unpublished | Authentication: a request that names an allowed `Host` and sends no browser header passes, as curl's does |
| Authentication of one server | The generated ClickHouse and Grafana passwords | Protection from another user of the host: each keeps a page from using a credential it cannot know, and nothing more |

### What each check rejects, and where it runs

| Check | Where it runs | What it rejects |
| --- | --- | --- |
| The listening address | Intake, enrichment, and each worker, before they reach a store, the broker, or a port | An address outside `127.0.0.0/8` and other than `::1`, unless `WORDWINNOW_COMPOSE_STACK` is true: the process logs `listener.refused`, listens on nothing, and ends with status 1 |
| The `Host` check | Every route of intake and enrichment, `/health`, `/metrics`, `/docs`, and `/openapi.json` included | HTTP 400 with the problem `host_not_allowed` for a `Host`, without its port and in any case, that is not `localhost`, `127.0.0.1`, or `[::1]` or a name `WORDWINNOW_ALLOWED_HOSTS` adds, and for a request with none |
| The check of the site | The same routes, after the `Host` check | HTTP 403 for a request whose `Sec-Fetch-Site` is present and is neither `none` nor `same-origin`, or, without it, whose `Origin` is present and is not `http://` followed by the request's own `Host`; `Origin: null` is refused |
| The JSON body | `POST /analyses` | A JSON body sent as `text/plain`, with HTTP 422, so that a form on another site cannot send one |
| Compose's resolved configuration | `make up` and `make up-full`, before Compose starts anything, with the `full` profile, so that `make up` checks the whole stack | A service that publishes a port with no host address, which Docker binds on every interface, or with one outside `127.0.0.0/8` and other than `::1`; a service on the host's network; a service on any other network mode than the stack's own network, `none`, or another service of the stack; a service on a network the configuration does not declare; a service with any setting of its own on a network, such as an alias or an address; a network with any setting but its `name`, which must be the project's name as Compose resolved it for this run, an underscore, and the network's key, the `bridge` driver, no IPAM settings, and `external` false, so that an external network, another driver, `driver_opts`, IPAM, and IPv6 are refused, harmless settings such as a subnet or an MTU included; the refusal of a published port names the service, the port, and the host address, and every other refusal names the service or the setting and prints none of its value; Compose's configuration, override files and `COMPOSE_FILE` included, that cannot be resolved, or that holds a network entry the check cannot read, stops the stack too |
| Grafana's domain | Grafana | A request that names any host but `localhost`, which Grafana redirects |

The services listen on `0.0.0.0` inside their containers, where the network of
the stack keeps that address inside and Compose publishes each port on
`127.0.0.1`, so `docker-compose.yml` sets `WORDWINNOW_LISTEN_ADDRESS` to `0.0.0.0` and
`WORDWINNOW_COMPOSE_STACK` to `true` for them, and adds `intake` and `enrichment`, the
names Prometheus and the workers use, to the names a service answers to.

A process cannot see how Compose publishes its ports, so the address a
container listens on is allowed by that one setting, and the check of
Compose's configuration keeps it to what that configuration shows, ports on
loopback and the stack's own bridge networks, and cannot see Docker's own
settings on the host.

The check reads the configuration Compose resolved and asks Docker nothing, so
it cannot tell what a network that already exists is, or how the host routes
and filters packets.

A command whose `WORDWINNOW_INTAKE_URL` names the host by another name, such as
`0.0.0.0`, prints `error:` and the refusal intake sent, which names the name it
was given and says to use `localhost`, `127.0.0.1`, or `[::1]`.

### Where each listener stands

| Listener | Outside Compose | In Compose |
| --- | --- | --- |
| Intake, enrichment | `127.0.0.1` unless `WORDWINNOW_LISTEN_ADDRESS` says otherwise, and an address beyond loopback is refused; the `Host` check and the check of the site apply | `0.0.0.0` inside the container, published on `127.0.0.1`; the `Host` check with `intake` and `enrichment` added, and the check of the site |
| A worker's metrics | `127.0.0.1`, by the same setting | `0.0.0.0` inside the container, not published |
| PostgreSQL, Redis, Kafka | Not the project's | Published on `127.0.0.1`; PostgreSQL has a fixed password, and Redis and Kafka none, because no browser speaks their protocols |
| ClickHouse | Not the project's | `127.0.0.1:8123`, with the password in `.env` |
| Grafana | Not the project's | Port 3000 on `127.0.0.1`, answering only as `localhost`, with the password in `.env` |
| Prometheus, Tempo | Not the project's | Not published |

### The credentials

| Service | User | Password | Why |
| --- | --- | --- | --- |
| ClickHouse | `wordwinnow` | `WORDWINNOW_CLICKHOUSE_PASSWORD` in `.env`, generated | A cross-site form can write to its HTTP interface with a known password |
| Grafana | `admin` | `GRAFANA_ADMIN_PASSWORD` in `.env`, generated | An administrator can add data sources that reach every service by name |
| PostgreSQL | `wordwinnow` | `wordwinnow`, fixed in `docker-compose.yml` | No browser speaks its protocol, and its image applies a password only when it creates its cluster |
| Redis, Kafka | none | none | No browser speaks their protocols |

`make up` and `make up-full` generate the two passwords into `.env` when it lacks
them, with at least 128 bits from the standard library's `secrets` module, and
say which line they wrote and what it is for; no step prints a value.

A password already in `.env` is never replaced, so a stack made before the
passwords were generated keeps its data: the next `make up` or `make up-full`
generates them and recreates the containers whose environment changed, and
ClickHouse's image writes its user's password at every start.

A line that holds `wordwinnow`, which this repository once published, is kept
and named each time, and a line with an empty value stops the step, since
Compose refuses an empty value too.

To read a password, open `.env` in an editor.

To change a generated password, edit its line, or delete the line to have a
new one generated, and then run `make up-full` while the full stack runs, or
`make up` for the stores alone, which recreate every container whose environment
changed while ClickHouse keeps its facts.

`docker compose restart` does not apply a change, because a container's
environment is fixed when the container is created.

Grafana keeps no volume, so a password changed in Grafana's own interface
lasts only until its container is recreated, and `.env` is the one place to
change it.

A shell that exports either name wins over `.env`, for Compose and for the
settings alike.

None of these passwords protects the stack from another user of the host.

### What the protections do not cover

- Another user or process of the host, which only authentication of every
  listener would stop.
- Exposure on purpose, by a proxy, a port forward, or a non-loopback address,
  which would need authentication and TLS and a new decision.
- A browser that sends neither `Origin` nor `Sec-Fetch-Site`, which the check of
  the site cannot tell from curl.
- A name added to `WORDWINNOW_ALLOWED_HOSTS` that a page can make resolve to
  this host, which the `Host` check then lets through.
- The `/docs` page of each service, whose scripts come from a CDN and run as the
  service's own page.
- A changed Compose configuration started by a `docker compose` command run by
  hand, and the image started by `docker run`, neither of which meets the checks
  that `make up` and `make up-full` make.
- `WORDWINNOW_COMPOSE_STACK` set anywhere but `docker-compose.yml`, which makes a
  process listen beyond the host with nothing to keep it there.
- On a Linux host, an Engine before 28.0.0, where Docker's documentation says
  that hosts on the same network segment can reach a port published on
  `127.0.0.1`.
- On a Linux host, Docker's own configuration, which Compose's configuration
  does not show: `iptables` or `ip6tables` set to false, which Docker's
  documentation says leaves every port of a container reachable from the local
  network, `allow-direct-routing`, and `default-network-opts`, which gives new
  networks options that the Compose file does not show.
- A network that already exists under the stack's network name, whether or not
  Compose made it, which Compose joins as it is, whatever the configuration
  says of it.
- The host's firewall and its routes, which decide whether another machine can
  reach the stack's networks at all.
- How Docker handles any of these, which Wordwinnow does not test.

## Configuration

Every setting is an environment variable read once when a process starts, with
the `WORDWINNOW_` prefix except the OpenTelemetry endpoint, which keeps its
standard name; `.env.example` starts a `.env` with the settings a reader is most
likely to fill in, and `make up` and `make up-full` write the stack's two
generated passwords into the same file.

The defaults are what a process uses when nothing sets the variable, as for
the command line in a plain shell; inside the Compose stack,
`docker-compose.yml` sets the addresses of the other services, JSON logs, and
tracing, and the image sets the paths of the NLTK data, the reference lists,
and the model.

The user data directory is `~/Library/Application Support/wordwinnow` on macOS
and `~/.local/share/wordwinnow` on Linux, and the user cache directory is
`~/Library/Caches/wordwinnow` and `~/.cache/wordwinnow`; on either system,
`$XDG_DATA_HOME/wordwinnow` and `$XDG_CACHE_HOME/wordwinnow` take their place when
those variables are set.

| Variable | Default | Meaning |
| --- | --- | --- |
| `WORDWINNOW_DATABASE_URL` | `wordwinnow.db` in the user data directory, through `sqlite+aiosqlite` | The analysis store |
| `WORDWINNOW_KAFKA_BOOTSTRAP_SERVERS` | `127.0.0.1:9092` | The broker |
| `WORDWINNOW_KAFKA_CONSUMER_GROUP` | `wordwinnow-analysis-workers` | The analysis workers' consumer group |
| `WORDWINNOW_REDIS_URL` | unset | The enrichment service's dictionary cache, in its own process when unset; the command line caches in its own file, and a worker without an enrichment URL in its own process |
| `WORDWINNOW_CLICKHOUSE_HOST`, `_PORT`, `_DATABASE` | `127.0.0.1`, `8123`, `wordwinnow` | The fact store |
| `WORDWINNOW_CLICKHOUSE_USER`, `_PASSWORD` | `wordwinnow`, `wordwinnow` | The fact store's account, which the Compose stack creates with the password `make up` generated into `.env`: a process started in the repository's root reads it there, and one started elsewhere keeps the default and is refused |
| `WORDWINNOW_INTAKE_URL` | `http://127.0.0.1:8010` | Where the CLI finds intake, as a scheme, a host, and a port alone |
| `WORDWINNOW_ENRICHMENT_URL` | unset | Where a worker finds enrichment, the provider directly when unset; where the operator view reads the enrichment service's activity, `http://127.0.0.1:8100` when unset |
| `WORDWINNOW_INTAKE_PORT`, `WORDWINNOW_ENRICHMENT_PORT`, `WORDWINNOW_METRICS_PORT` | `8010`, `8100`, `9464` | Where the services listen |
| `WORDWINNOW_LISTEN_ADDRESS` | `127.0.0.1` | The IP address, not a name, that intake, enrichment, and each worker's metrics listen on; an address beyond loopback is refused outside the Compose stack, which ["Security"](#security) describes |
| `WORDWINNOW_COMPOSE_STACK` | false | `docker-compose.yml` sets it to `true` for the stack's own services, whose network keeps their address inside and whose ports it publishes on `127.0.0.1` alone; it is unsupported anywhere else |
| `WORDWINNOW_ALLOWED_HOSTS` | unset | Names, separated by commas, that intake and enrichment answer to besides `localhost`, `127.0.0.1`, and `[::1]`, none of which it removes; the stack sets `intake,enrichment` |
| `WORDWINNOW_LEVEL_MODEL_PATH` | `cefr_level_model.joblib` in the user data directory | The level model, which `wordwinnow setup` trains; the frequency heuristic when the file is absent |
| `WORDWINNOW_REFERENCE_LISTS_DIR` | `reference` in the user data directory | The reference lists, which `wordwinnow setup` downloads |
| `WORDWINNOW_NLTK_DATA` | unset | A directory added to NLTK's own search path for its data |
| `WORDWINNOW_NYT_API_KEY` | unset | Enables the New York Times API sources; an empty value counts as unset |
| `WORDWINNOW_DICTIONARY` | `free_dictionary` | `wordnet` answers from WordNet, locally, without the provider |
| `WORDWINNOW_DICTIONARY_BASE_URL` | `https://api.dictionaryapi.dev/api/v2/entries/en` | Where the Free Dictionary API answers |
| `WORDWINNOW_DICTIONARY_CONCURRENCY` | 8 | Lookups in flight per analysis |
| `WORDWINNOW_DICTIONARY_REQUESTS_PER_SECOND`, `WORDWINNOW_DICTIONARY_BURST` | unset | The provider budget in place of the provider's own, which for the Free Dictionary API is 2 a second after a burst of 4 |
| `WORDWINNOW_DICTIONARY_TIMEOUT_SECONDS` | 30 | How long one request to the provider may take |
| `WORDWINNOW_DICTIONARY_PATIENCE_SECONDS` | 180 | How long an analysis waits, in all, for a provider that stopped answering, before WordNet's meaning stands in for the words still waiting; 0 fails fast |
| `WORDWINNOW_ENRICHMENT_TIMEOUT_SECONDS` | 180 | How long a worker waits for one lookup from the enrichment service |
| `WORDWINNOW_DICTIONARY_FOUND_TTL_SECONDS`, `WORDWINNOW_DICTIONARY_NOT_FOUND_TTL_SECONDS` | 30 days, 7 days | How long the cache keeps a found and a not-found answer |
| `WORDWINNOW_DICTIONARY_CACHE_PATH` | `dictionary-cache.db` in the user cache directory | The local mode's dictionary cache, kept from one command to the next; a file that cannot be opened leaves the command a cache in its own process and is left as it was, and deleting it only makes the next analysis ask the provider again |
| `WORDWINNOW_STALE_AFTER_SECONDS` | 600 | How long an analysis may wait since it was requested, or process without a report from its worker, before `wordwinnow admin requeue` hands it back |
| `WORDWINNOW_LOG_FORMAT`, `WORDWINNOW_LOG_LEVEL` | `console`, unset | `json` for the services; unset, the command line logs warnings and worse but `dictionary.circuit.opened`, which the learner's line already says, and a service logs from `INFO` up |
| `WORDWINNOW_TRACING_ENABLED` | false | Export traces to `OTEL_EXPORTER_OTLP_ENDPOINT` |

The New York Times key is a secret value that is never printed, and it is
redacted from the URLs it travels in; `wordwinnow doctor` prints the analysis
store's address with its password redacted.

The key is the only secret that is neither generated nor fixed for the stack:
ClickHouse's and Grafana's passwords are generated into `.env`, PostgreSQL's is
fixed in `docker-compose.yml`, and Redis and Kafka there have no password at
all, which ["Security"](#the-credentials) says the reason for.

A secret reaches a process only through its environment or an env file that
neither Git nor the image carries: `~/.config/wordwinnow/secrets.env`, outside
the repository, or a `.env` beside `.env.example`.

Both are supported, and neither needs direnv; the file outside the repository
is the one to prefer for the key, because no copy or archive of the working
tree carries it.

Where `XDG_CONFIG_HOME` is set, that file is
`$XDG_CONFIG_HOME/wordwinnow/secrets.env`.

The command line and the services read their settings from different places,
because the command line calls The New York Times itself in the local mode,
and intake calls it in the distributed mode:

| Process | Where it reads a setting | Which wins |
| --- | --- | --- |
| The command line | Its own environment, and `.env` in the directory it runs from | The environment |
| The Compose services | Their values in `docker-compose.yml`, then `secrets.env`, then `.env` in the repository, both files read by Compose itself, then the image's own paths | The first that holds the variable |

The services never see your shell's environment, so direnv makes no difference
to them; the exceptions are the two generated passwords, which
`docker-compose.yml` takes from the shell or from `.env`, and not from
`secrets.env`.

The command line never opens `secrets.env` itself, so the key reaches it from
there only through the shell it runs in.

[direnv](https://direnv.net) is an optional convenience that does that: the committed `.envrc`
exports the file into every shell inside the repository and unexports it on
the way out, so the command line finds the key from any directory there.

Without direnv, run the command line from the repository root with the key in
`.env`, or export the file into the shell you run it from, which then holds the
key until it exits:

```sh
set -a; . ~/.config/wordwinnow/secrets.env; set +a
```

To set the file up, create the directory, write the line `.env.example` shows
into the file with an editor rather than a command, so that the key stays out
of your shell's history, and make the file readable by you alone:

```sh
mkdir -p ~/.config/wordwinnow
```

```sh
chmod 600 ~/.config/wordwinnow/secrets.env
```

With direnv, read `.envrc`, which holds no secret, and allow it once:

```sh
direnv allow
```

Then check that the `nyt-*` sources appear; `doctor` reports what the command line
sees, so it lists them only once the key has reached it:

```sh
uv run wordwinnow doctor
```

## Watching it

| Where | What |
| --- | --- |
| `http://localhost:3000` | Grafana, dashboard `wordwinnow`, user `admin`, its password on the `GRAFANA_ADMIN_PASSWORD` line of `.env`; it answers only to the name `localhost`, and its Explore reads Prometheus's metrics and Tempo's traces, which publish no port of their own |
| `http://127.0.0.1:8010/metrics`, `:8100/metrics` | The services' raw metrics |
| `http://127.0.0.1:8100/activity` | What the enrichment service's dictionary is doing now, as JSON: what `analyze --view operator` shows |
| `http://127.0.0.1:8010/docs`, `:8100/docs` | Each service's HTTP API, which FastAPI generates from its routes and schemas, to read and to try; `/openapi.json` on either port is the same contract as a document another program can read, and the `/docs` page loads its scripts from a CDN |
| `docker compose logs -f analysis-worker` | JSON log lines with `correlation_id` and `trace_id` |

One analysis is one `correlation_id` across intake, the worker, and enrichment,
and one trace in Tempo from the request to the facts.

The dashboard's dictionary panels show the circuit's state, how many lookups
are waiting for the request budget, for the end of the provider's pause, for
the provider, before a retry, or for a trial's answer, and the retries by
reason.

While an analysis processes, `GET /analyses/{id}` on intake carries the worker's
last report as `progress`: the stage, the count, the words left unanswered,
whether the dictionary is paused, and, while words wait for it to answer
again, the seconds from the report until the next try and until the stage
stops waiting.

It also carries what the line draws of the words that wait: how many words
wait as `dictionary_waiting_words`, what they wait for as `dictionary_wait`,
which is `some_words`, `waiting_words`, `not_answering`, or `asked_to_pause`, the
seconds until the next check or ask as `dictionary_next_in_seconds`, and the
seconds within which WordNet's meaning stands in as
`dictionary_wordnet_within_seconds`.

A report written before these four fields existed has none of them, and a
command line draws it as it always did.

## The operator view

With `--view operator`, the line stays, and under it a panel draws the
dictionary client as one loop while the analysis runs.

A word travels along one wire, from the left: the breaker's switch lets
requests through while the dictionary answers, the bucket hands out the tokens
that pace them, and the provider answers them.

Everything else in the panel is a word waiting somewhere along that wire, or a
count of how the words ended.

The recording below, which the README shows too, follows one analysis in the
local mode against a stand-in for the provider that fails, refuses, and holds
requests on cue, through retries, a word let go, an outage in which a request
already out is answered while the breaker is open, two trials, a 429, and
eight requests that hang, to the panel left settled above the report; the
distributed mode's panel differs, as this section says.

![The operator's view of retries, a word let go, an outage, a recovery, a 429](images/operator.gif)

Here is a frame, drawn while the provider fails three or four requests in a
row:

```text
╭─ dictionary  STRUGGLING  ───────────────────────────────────────────────────╮
│ to ask 64             breaker closed        bucket   provider               │
│                            ✗✗✗✗·    in line ╷○···╷ 2 a second               │
│ ──────────────────────────●━━━━━●───────────╰────╯──────◎─ W faculty ─────╮ │
│ ── 1 let go: W WordNet's meaning stands in where it has one ──────────────┤ │
│ finely            ────────────────────────────────────✗✗● 0.5 s, 3rd try  │ │
│ incident          ─────────────────────5┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄✗                  │ │
│ kindly            ────────────────────────2                               │ │
│ intrusion         ──────────────────────────────────────● 0.0 s           │ │
│ former            ─────────────────────────1┄┄┄┄┄┄┄┄┄┄✗✗                  │ │
│ high-power        ──────────────────────4┄┄┄┄┄┄┄┄┄┄┄┄┄✗✗                  │ │
│ lead              ────────────────────6                                   │ │
│ hopeless          ───────────────────────3┄┄┄┄┄┄┄┄┄┄┄┄┄✗                  │ │
│ last 60 s                                      ─✓✓─✓✓✓✓✓✓✓✓─✓✗✗✗✗✗✗✗✗✗✗───╯ │
│ 4 requests failed in a row; 1 more and the breaker opens (server error)     │
│ resolved 44 of 116:  8 cache  ✓ 32 found  2 not found  W 2 let go           │
╰─────────────────────────────────────────────────────────────────────────────╯
```

The first row names the parts: `to ask` and its count at the left, the breaker
and its word over the switch, the bucket, and the provider.

Under it stand the failed requests in a row, or the breaker's wait, over the
switch, and the bucket's tokens and pace.

The third row is the wire itself, with the switch, the bucket's floor, and the
provider, `◎`.

Under the wire stand the words waiting at the client, the last minute, one
sentence that says why the title says what it says, and how many words have
their answer.

Every part is what the client saw of its own requests or what it decided, and
none says what the provider did otherwise, which the client cannot see: a
provider that has recovered shows as recovered only once a trial is answered.

A position changes only when the view reads the dictionary, four times a
second, and a time that counts on between two reads, such as the seconds a
request has asked, counts at the pace of the clock.

In the local mode the view reads the dictionary in its own process, whose
cache is a file the next command reads too.

In the distributed mode it reads `GET /activity` on the enrichment service at
`WORDWINNOW_ENRICHMENT_URL`, `http://127.0.0.1:8100` unless set, the port the
Compose stack publishes.

There the title, the switch, the bucket, the words at the client, the last
minute, the sentence under it, and `next` show the enrichment service, for every
analysis it serves, so a second analysis running beside this one shows in
them, but the last minute's `W` cells are this analysis's.

What the panel counts for this analysis alone comes from the progress the
worker stores, about once a second: `to ask` counts this analysis's words that
are not yet answered and that the worker does not count as waiting, its words
at the service among them, `to ask again` the words the worker counts as
waiting, which can include words back at the service, and the notice of words
let go and `resolved N of M` are this analysis's as well.

The service's own counts of how lookups were answered are for every analysis
it serves, so the distributed mode does not draw them: its last row is
`resolved N of M` alone, without the parts the local mode shows after it.

The activity names the words at the client, as each lookup a worker sends
does, and like every port the stack publishes, the enrichment service's
listens on 127.0.0.1 alone.

So the distributed panel differs from the local one in four ways:

- the title, the switch, the bucket, the words at the client, the last minute,
  the sentence, `next`, and the row that counts the rest show the service, for
  every analysis it serves, but the last minute's `W` cells are this analysis's;
- `to ask` and `to ask again` come from the progress the worker stores, about once
  a second, and `to ask again` can include words back at the service;
- the tally is `resolved N of M` alone;
- a word that leaves unanswered ends as `ended`, and no row says `turned away`,
  `let go`, or `again`.

When the command returns, the view leaves the panel settled on standard error
above the report, with the client's state, the last minute, the sentence, and
the tally, the completed count in it, and without the words, and clears the
learner's line, and when the command ends by an exception it erases the
drawing altogether.

After the report, on standard error, the view prints the analysis's figures
under a line that names it: a failed analysis's whole reason first, then the
origin and reference of its text and its status, and, once it has completed,
where its levels came from, what the dictionary answered when it was asked,
the queue wait, and the seconds of each stage.

`show --view operator` prints them for a stored analysis too, and with `--json` or
`--csv` they stay on standard error, so what a program or a file reads from
standard output is unchanged.

### The title

The title is `dictionary`, in bold, and one state's word as a badge: a block of
the state's hue, with its word in capitals.

The border has the state's hue too, and the state `idle` has none.

The state is the first of these that holds, in this order.

| State | Hue | When it holds |
| --- | --- | --- |
| `failing` | Red | The breaker is open, and the client sends no request but a trial |
| `on trial` | Magenta | The breaker is half-open: one word, the trial, is asking, and the rest wait for its answer |
| `rate-limited` | Yellow | A pause the provider asked for, with HTTP 429, holds every request |
| `idle` | None | No word is at the client and none waits to be asked again |
| `no answer` | Yellow | A request has asked for 5 s, and nothing has come back for 5 s |
| `struggling` | Yellow | Requests have failed in a row, or a word waits out a backoff before it asks again |
| `slow` | Yellow | Two requests have asked for 5 s or more, or the only one asking has |
| `answering` | Green | None of the above |

The title says how the provider has been answering, so it never uses the
breaker's own words, `closed`, `half-open`, and `open`, which stand only over the
switch.

| Breaker | What it means |
| --- | --- |
| `closed` | The client sends requests, and counts the ones that fail in a row |
| `half-open` | The wait is over, and the next word asked is the trial, whose answer decides |
| `open` | The client sends nothing for about ten seconds, or for as long as the provider asked, and then tries one word |

An open breaker turns new requests away and lets the ones already out run to
their end: one that comes back found or not found resolves its word, and only
the trial's answer closes the breaker.

Before the first read, and when the dictionary cannot be read, the panel is
the title `dictionary` alone, dim, over what it is waiting for or the reason.

### What the panel shows

Four hues mean one thing each: green, the dictionary or WordNet delivered;
yellow, the provider makes the client wait; red, the provider failed, and what
follows from it; and magenta, the breaker is testing.

Nothing is told by a hue alone, because every fact is also a word, a number, a
shape, or a place, and no hue is drawn on bold text.

| Part | What it says |
| --- | --- |
| `to ask` | The words not yet asked: the stage's words, less those that have their answer, those to ask again, and those at the client, so that a held word that has woken and is at the client again is counted once, among those at the client, or, in the distributed mode, the stage's words less those that have their answer and those the worker counts as waiting, its words at the service among them |
| `to ask again` | The words the analysis holds, which the dictionary turned away with a time to ask again, less those at the client again, or, in the distributed mode, the words the worker counts as waiting, which can include words back at the service; at the right, `next in 8 s` when the first asks again, or `as places free` once none sleeps |
| `in line` | In a terminal too short for a row to each word, the words at the client that wait for a token, in the order the bucket serves them, in one row: how many, the first nearest the bucket, then the first names and how many more |
| `behind the trial` | The words that wait for the trial's answer: beside the topmost of their rows, and in a terminal too short for a row to each word, in one row of their own with how many and the first names |
| `2nd try` | A word asking again after a failure, and then `3rd try`: its row says `0.5 s, 2nd try` while the request asks, and `2nd try in 0.1 s` while the word waits to ask it |
| `again` | Beside a word's name: the view saw this word turned away before, and it is at the client again |
| `turned away`, `ended` | A word that has just left, which the counts say was turned away to be asked again, or do not say how it ended |
| `✓ not found`, `W let go` | A word that has just left, which the counts say was not found, or was let go |
| `✓ faculty` | Past the provider: the word that last left found, not found, or let go |
| `and 16 more` | One dim row that counts the words at the client that have no row, by kind |
| `last 60 s` | The last minute, a cell for each second, the newest at the right |
| `resolved` | How many words of the stage have their answer, and of how many, `resolved 54 of 116` |
| `cache`, `found`, `not found` | The words answered from the cache, found by the provider, and not found, since the view began |
| `let go` | The words the dictionary left unanswered, for which WordNet's meaning stands in where it has a sense |

Over the switch, while the breaker is closed and counting, each request that
failed in a row is a `✗` and each one still short of the five that open it a dim
`·`.

An answer, or a refusal, takes them all away, because it clears the count.

The fifth failure opens the breaker and clears the count in the same step, so
the count is never shown as five: the marks go, and the breaker's wait takes
their place, `trial 1 in 8 s`, or `trial 1 after the pause` where a pause outlasts
it.

Half-open, the same place says `trial 2 decides` while the trial is out and
`trial 2 is next` before a word asks.

A trial whose whole course, from the end of the breaker's wait to its failure,
falls between two of the view's reads, which come four times a second, decides
as any trial does, but is never drawn while it runs: no `on trial`, no magenta
switch, and no row of its own.

The next read shows its outcome: the sentence says that the breaker opened
again after it, the switch names the next trial, and the lane places its
failure in the second it came back.

The bucket holds four tokens: a `●` for each whole one, then, while it is
refilling, a single `○` for the token that is forming, and `·` for the rest.

The `○` says that the bucket is refilling and not how far, because in a busy run
each token is taken as it forms.

Beside it stands its pace, `2 a second`, or, while the provider's pause holds,
`paused 9 s` and a lid, `▁▁▁▁▁▁`, in place of the word `bucket`.

Each word at the client has a row of its own, which [a row for each word](#a-row-for-each-word)
describes.

The seconds in a row count on between reads.

A terminal narrower than 73 columns has the panel's title, its sentence, `next`
where there is one, and `resolved N of M`, and says
`the loop is drawn from 73 columns`.

The last minute, `last 60 s`, is a cell for each clock second, the newest at the
right, where the wire's turn meets it.

A cell holds a mark when something came back in that second: `✓` when a request
was answered, found or not, `!` when the provider refused one with a 429, and `✗`
when one failed, by a server error, a timeout, a connection that failed, or an
answer the client could not read; and `W` when words were let go.

Of several in one second, the most serious stands: `✗`, then `!`, then `W`, then `✓`.

Where more words were let go in a second than requests came back, the cell is
`W`, so the second a waiting time runs out is not hidden behind the one trial
that failed in it.

A cell with no mark is the wire in the breaker's state that second: `─` while
closed, `╌` while open, and `┄` while half-open, with the word `open` written into
every quiet stretch of eight cells or more.

A request is placed by the second it came back in, so a mark stays in its cell
and the lane moves once a second as a whole.

Under the lane, one sentence says why the state is what it is: for an
`answering` provider, how many requests of the last minute were answered,
refused, and failed, or, within a minute of the breaker closing, which trial
closed it and after how long.

A second row, `next`, appears only where it says something no part says: while a
request hangs, when the oldest one times out at the earliest, and while the
breaker is open for longer than its own wait, as long as the provider asked.

The last row is the tally,
`resolved 54 of 116:  17 cache  ✓ 33 found  2 not found  W 2 let go`.

Its parts, which the local mode alone draws, count from the first read and
never fall below nought.

The number before them grows as each word has its answer, and `let go` with it,
while `cache`, `found`, and `not found` change only when the view reads the
dictionary, so they can trail the number by the words answered since the last
read.

### A row for each word

Each word at the client has a row of its own for as long as it stays there, so
that a reader can follow one word from the left edge to the provider and back.

Here is a frame as the breaker opens, with words in line, asking, and turned
away:

```text
╭─ dictionary  FAILING  ──────────────────────────────────────────────────────╮
│ to ask 0               breaker open         bucket   provider               │
│                       trial 1 in 8 s        ╷○···╷ 2 a second               │
│ ──────────────────────────●╱▔▔▔▔●╌╌╌╌╌╌╌╌╌╌╌╰────╯╌╌╌╌╌╌◎╌ W faculty ╌╌╌╌╌╮ │
│ to ask again 57                                               next in 8 s │ │
│ ── 1 let go: W WordNet's meaning stands in where it has one ──────────────┤ │
│ finely            ─◂ turned away ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄✗✗✗                  │ │
│ incident          ─────────────────────────1┄┄┄┄┄┄┄┄┄┄┄✗                  │ │
│ kindly            ──────────────────────────────────────● 1.0 s           │ │
│ intrusion         ──────────────────────────────────────● 2.0 s           │ │
│ former            ────────────────────────────────────✗✗● 1.5 s, 3rd try  │ │
│ high-power        ─◂ turned away ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄✗✗                  │ │
│ lead              ────────────────────────2                               │ │
│ hopeless          ─────────────────────────────────────✗● 0.5 s, 2nd try  │ │
│ last 60 s                                    ─✓✓─✓✓✓✓✓✓✓✓─✓✗✗✗✗✗✗✗✗✗✗──✗──╯ │
│ breaker opened just now after 5 failed requests in a row (server error)     │
│ resolved 53 of 116:  17 cache  ✓ 32 found  2 not found  W 2 let go          │
╰─────────────────────────────────────────────────────────────────────────────╯
```

A row starts with the word's name, in bold and cut with `…` to fit, and `again`
stands beside it where the view saw this word turned away before.

The word's line runs from there as far as the word has got, and its head says
what it waits for.

| The word waits for | Its head | What stands beside it |
| --- | --- | --- |
| A token | Its place in line, a digit, and `+` past the ninth | Nothing: the place says it |
| The provider's answer | `●` at the provider's column | `0.4 s`, then `0.4 s, 2nd try` from the second request, yellow from 5 s |
| The provider, as the trial | `●` in magenta at the provider's column | `trial 1, 1.2 s`, in magenta |
| The end of a backoff | `◂` just after the line starts | `3rd try in 0.3 s`, near the provider |
| The trial's outcome | `●`, dim, before the switch | `behind the trial`, on the topmost of these rows alone |

The words in line stand before the bucket in the order it serves them, the
first one cell before it, so every half second, as a token forms and the first
word takes it, each of the others steps a cell closer.

Each request of a word that failed leaves a `✗` in red at the provider, and each
that was refused with a 429 leaves a `!` in yellow, the oldest at the left and
five at most.

A dotted way, `┄`, runs from the word's head to those marks, as the way the word
went and came back.

A word keeps its row for as long as it is at the client, unless more than
eight are there and one ranked higher takes it, so the rows are not in the
line's order, and the digits and the distances say that order.

A row that is free between two that are not is left empty, so that the rows
beneath it do not move.

A word that has left keeps its row for a second, its name dim, and the row
says how it ended, as far as the counts say.

| It ended | Its row |
| --- | --- |
| Found | No row: the word stands past the provider, as the last word out |
| Not found | `✓ not found`, with the line running into the right edge |
| Let go | `W let go`, in the same place |
| Turned away | `◂ turned away`, then the way it went and the marks it earned |
| Not known | `◂ ended`, dim |

The counts say it this way: if only the count of words found grew since the
read before, the words that left were found, and if only the count of words
not found grew, not found.

Where only the count of words left unanswered grew, the words were turned away
if the stage reported no word let go meanwhile, and let go if it reported at
least as many as left, and anything else is `ended`.

In the distributed mode the lookups are the service's, for every analysis it
serves, and the command hears no word let go, so an ending is `ended` unless the
counts say found or not found, and no row says `turned away`, `let go`, or `again`.

The panel left at the end of the command keeps no row for a word, not even for
a word that has just left.

Past the provider stands the last word out, the word that last left found, not
found, or let go, as `✓` and its name, or `W` and its name where it was let go.

It is bright for a second after the read it left at, dim until ten seconds,
and then gone.

For three seconds after words are let go that have no row, which is how a
waiting time runs out, a line across the loop says how many, and the rows that
say `W let go` are not counted in it:

```text
╭─ dictionary  FAILING  ──────────────────────────────────────────────────────╮
│ to ask 0               breaker open         bucket   provider               │
│                       trial 6 in 8 s        ╷●●●●╷ 2 a second               │
│ ──────────────────────────●╱▔▔▔▔●╌╌╌╌╌╌╌╌╌╌╌╰────╯╌╌╌╌╌╌◎╌ W lodging ╌╌╌╌╌╮ │
│ ── 69 let go: W WordNet's meaning stands in where it has one ─────────────┤ │
│ lead        again ──────────────────────────────────────────── W let go ──┤ │
│ spare             ──────────────────────────────────────────── W let go ──┤ │
│ sneer             ──────────────────────────────────────────── W let go ──┤ │
│ drowsiness  again ──────────────────────────────────────────── W let go ──┤ │
│ predominate again ──────────────────────────────────────────── W let go ──┤ │
│ eagerly     again ──────────────────────────────────────────── W let go ──┤ │
│ pace        again ──────────────────────────────────────────── W let go ──┤ │
│ lodging     again ──────────────────────────────────────────── W let go ──┤ │
│ last 60 s   ✓✓─✗✗✗✗✗╌╌╌╌╌╌┄✗╌ open ╌╌┄✗╌ open ╌╌┄✗╌ open ╌╌┄✗╌ open ╌┄W╌──╯ │
│ breaker opened again just now after trial 5 failed (server error)           │
│ resolved 116 of 116:  17 cache  ✓ 22 found  0 not found  W 77 let go        │
╰─────────────────────────────────────────────────────────────────────────────╯
```

At most eight words have a row: the trial first, then the words asking or
backing off, then the words in line, the first first, then the words behind
the trial, and last the words that have left.

One dim row, `and N more`, counts the rest by kind: those in line, with the
first and the last of their places, those behind the trial, and those asking,
as in this frame, where the line is longer than eight:

```text
╭─ dictionary  ANSWERING  ────────────────────────────────────────────────────╮
│ to ask 36             breaker closed        bucket   provider               │
│                                     in line ╷○···╷ 2 a second               │
│ ──────────────────────────●━━━━━●───────────╰────╯──────◎─ ✓ intrusion ───╮ │
│ lodging           ──────────────────────────────────────● 0.8 s           │ │
│ mission           ──────────────────────4                                 │ │
│ light             ──────────────────────────────────────● 1.3 s           │ │
│ marriage          ──────────────────────────────────────● 0.3 s           │ │
│ lead              ──────────────────────────────────────● 1.8 s           │ │
│ merely            ───────────────────────3                                │ │
│ mention           ────────────────────────2                               │ │
│ master            ─────────────────────────1                              │ │
│ and 16 more in line, 5th to 20th                                          │ │
│ last 60 s                                ──✓✓✓✓✓✓✓✓✓✓✓✓✓✓✓✓✓✓!✓───────────╯ │
│ answering: in the last minute  ✓ 42 answered  ! 1 refused  ✗ 0 failed       │
│ resolved 56 of 116:  14 cache  ✓ 39 found  3 not found  W 0 let go          │
╰─────────────────────────────────────────────────────────────────────────────╯
```

The same row counts the service's lookups in the distributed mode, where they
can be several analyses'.

A terminal too short for the frame folds it, and counts the rows the learner's
line takes as it is drawn, which is one or two at 80 columns, since the line
keeps each part whole where it fits a row of its own: where the parts do not
fit on one row, the bar shortens or is left out, and then the counts and the
time spent go under the description, side by side where they fit and on rows
of their own where they do not.

First the line at the bucket goes into one row and the words behind the trial
into another, as in this frame for a terminal of 16 rows, and then the words
asking or backing off are given fewer rows, the oldest kept, with the row that
counts the rest.

```text
╭─ dictionary  RATE-LIMITED  ─────────────────────────────────────────────────╮
│ to ask 43             breaker closed        ▁▁▁▁▁▁   provider               │
│                                     in line ╷····╷ paused 4 s               │
│ ──────────────────────────●━━━━━●───────────╰────╯──────◎─ ✓ spare ───────╮ │
│ in line 8         ─────────────────────────1 mention, whole, seldom  +5   │ │
│ last 60 s       ─✓✓─✓✓✓✓✓✓✓✓─✓✗✗✗✗✗✗✗✗✗✗──✗✗✗╌╌╌╌╌╌┄✗╌ open ╌╌✓─✓✓✓✓!✓────╯ │
│ 429: the provider asked the client to slow down, and every request waits    │
│ resolved 65 of 116:  17 cache  ✓ 44 found  2 not found  W 2 let go          │
╰─────────────────────────────────────────────────────────────────────────────╯
```

The tests show the frame fitting in a terminal of 16 rows or more, with the
line above it of two rows or of three.

The fold keeps a row for each part that is present, so in a terminal of 14
rows or fewer the frame can be taller than the terminal.

Rich's live display then keeps a row fewer than the terminal and writes `...` in
place of its last rows.

### The marks and the forms

| Mark | ASCII | What it says |
| --- | --- | --- |
| `✓` | `+` | A request answered, or a word with the dictionary's definition |
| `W` | `W` | A word for which WordNet's meaning stands in |
| `!` | `!` | A request the provider refused with a 429 |
| `✗` | `X` | A request that failed |
| `●` | `o` | A token in the bucket, the head of a word asking, and the switch's two contacts |
| `◂` | `<` | A word backing off, or turned away |
| `○` | `:` | The token that is forming |
| `◎` | `@` | The provider |
| `▁` | `_` | The bucket's lid |
| `┄` | `.` | The way a word went and came back |
| `1` to `9`, `+` | The same | A word's place in line, the first at the bucket |

The panel has three forms.

With color, it is as above.

Without color, as under `NO_COLOR`, Rich drops the hues and keeps bold, dim, and
the badge's reverse, so the same characters say the same things.

In ASCII, where the terminal cannot show the glyphs, the marks take their
second column and the frame's corners are `+`, its sides `|` and `-`; Rich chooses
it from the terminal's encoding, and there is no option of its own.

A name that holds a character the encoding cannot write, such as the `ï` of
`naïve`, is written as the nearest plain character where there is one, else as
its base letter, else as a `?` for each cell the character takes, so a row keeps
its width.

The learner's line above the panel keeps its words and figures, and is drawn
without hue, so the four hues are the panel's alone.

The learner's line spins as `-`, `\`, `|`, and `/` in ASCII, one cell each, so what
the terminal receives is what Rich counted.

### What a word goes through, and the terms

A word has three tries at the provider.

A request that fails is asked again after a short wait, a quarter to half a
second and then half a second to a second, or as long as the provider asked,
up to 30 s, and the third failure ends the lookup, as does any failure while
the breaker is not closed.

A request the provider refuses with a 429 pauses the whole client and does not
count as a failure; a word refused five times, or one whose pause would be
longer than 30 s, ends its lookup with a time to ask again.

The analysis holds a word turned away with a time to ask again: the word gives
its place back, sleeps at least a second, takes a place again behind the words
not yet asked, and asks again.

All the held words share one waiting time, three minutes by default, which
runs while any of them is held.

When the waiting time runs out, every word still held is let go: WordNet's
gloss stands in for it where WordNet has a sense, the panel counts it as
`let go`, and the report counts it as unavailable.

The panel counts words, lookups, and requests, three different things, and
reading one as another is the usual way to misread it.

| Term | What it is |
| --- | --- |
| Word | A vocabulary item of the text, a lemma with its part of speech, that the analysis looks up; the progress line counts each one once |
| Lookup | One question to the dictionary about one word, which ends one way: from the cache, found, not found, or turned away |
| Request | One HTTP request the client sends; a lookup sends one or more, its retries included, or none when the cache answers it or the open circuit holds it back before its first |
| Retry | A request a lookup sends again, after a failure or a pause, within that one lookup |
| Circuit breaker | The client's switch that stops sending requests after five fail in a row: closed while it sends, open while it sends none, and half-open while one trial request decides |
| Trial request | The one request the open circuit lets through, about ten seconds after it opened or after the last trial failed, never before a wait the service named; its answer closes the circuit, and its failure opens it again |
| Pause | The whole client's wait after a request to slow down, HTTP 429, as long as `Retry-After` says |
| Waiting time | How long one analysis waits, in all, for the words turned away with a time to ask again; three minutes by default |

A lookup turned away is one that ended without an answer, for one of six
reasons: a server error, a timeout, a connection that failed, a refusal to
slow down, an answer that could not be read, or a refusal by the open circuit,
which holds the lookup back instead of sending its next request.

The panel's tally counts each word once, as it has its answer, while a word
turned away and asked again is turned away each time, so the number of lookups
turned away can pass the number of words.

The report counts each word once as well: its count of unavailable words, the
words that show WordNet's gloss, is what the learner gets.

## Recovering

When the dictionary provider fails, an analysis still completes: the client
asks again or pauses as the provider asks, stops asking after five failed
requests in a row and tries one word every ten seconds or so, or once a wait
the provider named has passed, and the analysis waits for it three minutes in
all.

A word the provider has not answered by then, or whose next try would come
later than the time left, gets WordNet's gloss, and the report counts it as
unavailable.

`WORDWINNOW_DICTIONARY_PATIENCE_SECONDS` sets that waiting time, and 0 makes an
analysis fail fast, giving every word turned away WordNet's gloss at once; the
[operator view](#the-operator-view), the dashboard, and the log events below show each step.

### When the dictionary seems down

Four places answer four questions, best read in this order.

1. **The report:** the words marked `(WordNet; dictionary unavailable)`, and its
   count of unavailable words, which is what the learner lost.
2. **The operator view:** its title says how the provider has been answering, the
   switch whether this client stopped asking, with the wait to its next trial,
   the lane what its own requests met in the last minute, and the sentence
   under it why.
3. **The log:** the events listed at the end of [the dictionary client in detail](#the-dictionary-client-in-detail),
   `dictionary.circuit.opened` once per outage among them, each with its
   analysis's `correlation_id`; the command line writes
   `dictionary.circuit.opened` only when `WORDWINNOW_LOG_LEVEL` names a level.
4. **In the distributed mode,** `GET /activity` on the enrichment service and the
   dashboard's dictionary panels show the same client while no analysis is
   watched.

The client sees only its own requests, so none of these says how the service
is doing for its other clients; meanwhile a local command run with
`WORDWINNOW_DICTIONARY=wordnet` analyzes from WordNet without the service.

### The dictionary client in detail

The dictionary client asks again after a timeout, a failed connection, or a
server error a retry can change, at most twice per word, after a wait that
doubles each time and is partly random, or as long as the provider asks, up to
thirty seconds.

A word whose attempts all fail this way while the circuit stays closed, with
nothing answered since its first failure, may have failed for the provider
rather than for itself, so it is turned away with the next such wait as its
time to ask again; a word whose failures an answer to another word interrupted
gets WordNet's gloss at once, because asking it again would only fail again.

A request to slow down, HTTP 429, is about the client rather than the word:
the whole client pauses, for every lookup and every analysis it serves, as
long as the provider's `Retry-After` says or, without a usable one, for a second
that doubles with each refusal in a row, up to a minute.

Requests already on their way when the provider began refusing come back
refused too and count as one refusal: only a request sent after the last
refusal counted is refused in a row, and an earlier one's `Retry-After` still
holds the client as long as it says.

The refused word is asked again after the pause without spending one of its
attempts, and a word refused five times ends as rate limited, with the pause's
end as its time to ask again.

A pause ends with one request and then the usual two a second, so the lookups
that waited for it never leave together.

A lookup waits out a pause of up to thirty seconds; a longer one ends it as
rate limited, with the pause's end as its time to ask again, while the pause
stands for every other lookup.

`Retry-After` counts only as whole seconds or a date, as HTTP defines it: a
fraction, a sign, or a word is no wait the provider named, and the client then
decides the wait itself.

A server error that names a wait longer than thirty seconds ends that word's
lookup at once, with that time to ask again, rather than holding one of the
lookups the pipeline runs at a time: the analysis asks it again then if its
waiting time covers the wait, and otherwise WordNet's gloss stands in.

The Free Dictionary API asks for two minutes when its own server cannot be
reached: the network in front of it still answers the words it has cached, and
answers every other word after about twenty seconds with HTTP 522.

After five requests in a row fail, it stops asking, and tries one word with a
single request ten seconds later, and again ten seconds after each such
request that fails, each wait up to a quarter shorter at random, or, when that
is later, until every wait the provider named has ended, whichever request
named it; the words in between wait for that trial, or get WordNet's gloss
when the analysis has no waiting time left, and the report counts those as
unavailable.

Ten seconds keeps a long outage to six to eight trial requests a minute, and
asks a provider that came back within ten seconds unless it asked for longer;
the random quarter spreads the trials of several clients a little, and never
moves one later than the period or sooner than a wait the provider named.

Every word asked while that one word is tried waits for its outcome, and is
then asked as usual or, when the trial went unanswered, gets WordNet's gloss,
so the first analysis after an outage keeps every definition a recovered
provider gives.

The circuit counts as half-open from the moment that wait is over, because the
next word asked is the trial; the dashboard and the operator view show it so
on an idle stack, and starting the next analysis is how to find out whether
the provider answers again.

A word whose request is already on its way when the client stops keeps that
request's answer, but makes no further attempt, and a word waiting for the
budget or for its next attempt makes none either; a request already sent that
fails leaves the trial where it was, because only the trial decides, unless it
asks for a longer wait, which moves the trial to the end of it.

When such a word is answered instead, the client still waits for the trial,
because only the word tried closes the circuit, and a word that ends while
that one is being tried leaves the outcome to it.

An analysis waits for a dictionary provider that stopped answering, three
minutes in all unless `WORDWINNOW_DICTIONARY_PATIENCE_SECONDS` says otherwise: a
word the client turns away with a time to ask again, because the circuit is
open, the provider paused the client for longer than thirty seconds or refused
the word five times, a server error named a longer wait, or its attempts
failed before five failures in a row could open the circuit, gives back its
place among the lookups in flight and is asked again at that time, while the
analysis has waiting time left.

The waiting time counts from a word's first refusal until it is answered or
given up, its asking again included, while any word is in that state, however
many are, so an outage spends it once, and a word whose next try would come
after it has run out gets WordNet's gloss at once.

Waiting never asks a failing provider more often, because the client still
sends only the trial while the circuit is open; it changes only how long the
analysis takes, and while the dictionary answers none of the waiting words, a
word that asks again does so within the time left, so the words still waiting
when it runs out, behind a trial the provider does not answer, are let go then
with the refusals they had; once it answers a waiting word, the others are no
longer waiting for it to come back but for the pace of its answers, and are
not cut off.

Only the words to study are asked, in the order a learner studies them: the
focus words first, then the stretch words, and within each the more frequent
in the text first, so a provider that stops answering part way, or waiting
time that runs out, costs the words that matter least; the report keeps its
own order.

In the distributed mode the worker waits, not the enrichment service: the
service answers a lookup the open circuit refuses at once, with the time to
ask again, so no request to it is held open while the circuit is open; during
a pause the provider asked for, or a word's retries, it holds the request as
the client does, and a lookup it holds longer than
`WORDWINNOW_ENRICHMENT_TIMEOUT_SECONDS` reaches the worker as timed out.

A worker that cannot reach the enrichment service, or waited that long for it,
asks again after as long as the service has been unreachable so far, a second
at the least and fifteen at the most, within the analysis's waiting time, so a
restart of the service costs an analysis a few seconds rather than its
definitions.

Each step is a log event:

| Event | Level | When |
| --- | --- | --- |
| `dictionary.retry` | `DEBUG` | A request is about to be sent again, with its reason, the provider's status, and its wait |
| `dictionary.retry.declined` | `DEBUG` | A failure named a wait longer than thirty seconds, and the lookup ends with that time to ask again |
| `dictionary.cooldown` | `DEBUG` | A 429 paused the whole client, with the wait the provider named, the wait the client chose, and the refusals in a row |
| `dictionary.circuit.opened` | `WARNING` | Five requests in a row failed, and the client stops asking |
| `dictionary.circuit.trial` | `DEBUG` | The wait is over, and one word is tried with a single request |
| `dictionary.circuit.reopened` | `INFO` | The word tried went unanswered too |
| `dictionary.circuit.closed` | `INFO` | The word tried was answered, and the client asks as usual again |

### Workers, sources, and stale analyses

A source that fails or does not answer in time is refused to the learner with
its reason, and intake logs the same reason as `source.unavailable`, at `WARNING`,
because nothing else in its log would show it.

A worker that cannot write its progress logs `progress.unrecorded` once, at
`WARNING`, and goes on with the analysis.

An analysis that has waited since it was requested for longer than
`WORDWINNOW_STALE_AFTER_SECONDS`, including one intake stored but could not
publish, or that has processed that long without a report from its worker, is
handed back to the workers by `wordwinnow admin requeue`.

A worker reports how far it has come whenever a count or a wait changes, at
most once a second, so a slow analysis keeps reporting however long it runs: a
cold analysis of the sample story against the Free Dictionary API has taken
twenty-two minutes, and is not handed back while its worker works on it;
`wordwinnow show ID --remote` says when the worker last reported.

Keep the setting above the longest a worker can go without a report, the time
it gives the enrichment service to answer one lookup, three minutes with the
defaults: an analysis handed back while its worker still works on it is
processed a second time.

A worker that meets a store or a broker that is not there exits, and Compose
restarts it from the last committed offset; a record that cannot be handled is
logged with its topic, partition, and offset, counted, and committed past.

Scaling the workers while analyses run is safe: a rebalance waits up to 30
seconds for each worker's record in hand (`rebalance.waiting_for_record`), and a
worker that loses a partition before committing logs `message.commit_lost` and
goes on, while the partition's next owner handles that record again.

A worker that holds one record for more than five minutes leaves the group on
its own, as [`architecture.md`](architecture.md) explains, so with more than one worker such an
analysis is handled twice, once by each.

Stopping a worker, with `docker compose stop` or `make down`, sends it SIGTERM: a
worker waiting for a record stops at once and leaves the consumer group, so
its partitions move without delay, and one holding a record finishes and
commits it if it can within Compose's grace period.

That period is ten seconds, since the stack sets no `stop_grace_period`, and a
worker still holding a record then is killed, and the record is handled again
by the partition's next owner.

An analysis whose pipeline failed is stored as `failed` with the reason, and
`wordwinnow show ID --remote` shows it.

An analysis of a text that may be kept only for a while is deleted once its
time has passed, before anyone can read it again: intake deletes it before it
creates, lists, or shows an analysis, and a local command when it opens the
store.

## The gate and the lanes

`make verify` is the gate: formatting, linting, type checking, the conventions
checker with its positive control, the tests that need no backing service, and
the secret scan with its own.

The secret scan, `make secrets`, runs [gitleaks](https://github.com/gitleaks/gitleaks) over every commit and over the
staged changes, with its default rules and the one rule `.gitleaks.toml` adds
for the New York Times key, and it redacts every finding, so it never prints
the secret it reports.

It reads only what Git holds, never the working tree, so a key kept in an
ignored `.env` or outside the repository does not trip it, and a key that is
staged or committed does; before the repository has a commit, it scans the
staged changes alone.

Outside a Git repository it has nothing to read, and it says so rather than
reporting a clean scan of files it never saw.

Before it scans, it hands gitleaks one planted key that no file holds and
fails unless the project's own rule reports it, so a rule that stopped
matching cannot pass as a clean scan.

`make up` then `make test-integration` runs the lane that needs PostgreSQL, Kafka,
and ClickHouse; `uv run pytest -m live` runs the one test that reads a real New
York Times feed.

The lane's ClickHouse test reads the password from
`WORDWINNOW_TEST_CLICKHOUSE_PASSWORD` when that is set, and otherwise from the
`.env` that `make up` wrote, the environment first, as Compose reads it.

With neither, a server that answers fails the test instead of skipping it.

`make test-installed` builds the wheel, installs it as a learner does, in a
temporary home, sets it up, and analyzes the sample story with the network
closed to it, which proves that the package works as it is distributed and not
only as the checkout runs it.

It resolves the dependencies afresh and never from `uv.lock`, because a
learner's `uv tool install` does, so it proves the wheel with the dependencies a
learner would get today, which the locked suite cannot.

It needs the network, for the packages, the NLTK data, and the reference
lists, so `make verify` leaves it out.

CI runs it on Linux and macOS.

CI prints the SHA-256 digest of the wheel it installed, in the form `sha256sum`
writes, so that it can be compared with a release's notes and with the digest
GitHub shows for the release's wheel.

A weekly run checks the latest release the same way: it checks out the newest
release tag, and runs that tree's own `make setup` and `make test-installed`.
