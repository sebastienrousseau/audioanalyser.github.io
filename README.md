<!-- SPDX-License-Identifier: Apache-2.0 OR MIT -->
<!--
README template. Global rules: see ~/Code/AGENTS.md and ~/Code/REPO-STANDARD.md.
Releases adhere strictly to https://github.com/sebastienrousseau/passmcp/releases/tag/v0.0.5
-->

<p align="center">
  <img src="static/logo.svg" alt="Audio Analyser logo" width="128" />
</p>

<h1 align="center">Audio Analyser</h1>

<p align="center">
  A Python command-line tool and local dashboard that records audio, transcribes it with Azure AI Speech, analyses the text with Azure AI Language and writes recommendations with the language model you choose.
</p>

<p align="center">
  <a href="https://github.com/sebastienrousseau/audioanalyser.github.io/actions"><img src="https://img.shields.io/github/actions/workflow/status/sebastienrousseau/audioanalyser.github.io/ci.yml?style=for-the-badge&logo=github" alt="Build" height="28" /></a>
  <a href="https://github.com/sebastienrousseau/audioanalyser.github.io/releases"><img src="https://img.shields.io/github/v/release/sebastienrousseau/audioanalyser.github.io?style=for-the-badge&logo=github" alt="Release" height="28" /></a>
  <a href="https://audioanalyser.co/"><img src="https://img.shields.io/website?url=https%3A%2F%2Faudioanalyser.co%2F&style=for-the-badge&labelColor=555555&label=website" alt="Website" height="28" /></a>
  <a href="LICENSE-MIT"><img src="https://img.shields.io/badge/license-Apache--2.0%20OR%20MIT-blue.svg?style=for-the-badge" alt="License: Apache-2.0 OR MIT" height="28" /></a>
</p>

<p align="center">
  <img src="static/images/screenshot.png" alt="The Audio Analyser website home page: the masthead, the headline Turn recordings into transcripts, analysis and recommendations, and cards for speech to text, text analysis and six recommendation providers" width="100%" />
</p>

---

## Contents

**Getting started**

- [Install](#install): from a clone of this repository
- [Requirements](#requirements): Python, PortAudio, Azure resources
- [Quick Start](#quick-start): record, transcribe, analyse, summarise

**The Audio Analyser ecosystem**

- [The Audio Analyser ecosystem](#the-audio-analyser-ecosystem): the application, its dashboard and its website

**Library reference**

- [Capabilities at a glance](#capabilities-at-a-glance): the commands by task
- [Ecosystem comparison](#ecosystem-comparison): not published
- [Benchmarks](#benchmarks): not published
- [Features](#features): modules
- [Configuration](#configuration): environment variables
- [Examples](#examples): command examples

**Operational**

- [When not to use Audio Analyser](#when-not-to-use-audio-analyser): limitations
- [Development](#development): tests, linters, the website build
- [Security](#security): where data goes, reporting
- [Documentation](#documentation): where each part is described
- [Stability guarantees](#stability-guarantees): versions and URLs
- [License](#license)

---

## Install

### As a Python application

```bash
git clone https://github.com/sebastienrousseau/audioanalyser.github.io.git
cd audioanalyser.github.io
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp env.example .env   # then fill in your keys and folders
```

`requirements.txt` pins every dependency with hashes. The `audioanalyser`
package on PyPI is version 0.0.6 from February 2024 and predates the
recommendation providers, so install from a clone.

---

## Requirements

- **Python** 3.10 or newer; CI runs on 3.10.
- **PortAudio**, for PyAudio (`portaudio19-dev` on Debian and Ubuntu).
  PyAudio publishes wheels for Windows only.
- **Azure resources**: Speech, Language, and Translator if you translate.
- **A recommendation provider**: an OpenAI, Anthropic or Gemini key, a
  local Ollama server, or a signed-in Claude Code or Agy CLI.

---

## Quick Start

```bash
python -m audioanalyser -rec              # record ten seconds
python -m audioanalyser -stt meeting.wav  # transcribe with Azure AI Speech
python -m audioanalyser -ta               # analyse every transcript
python -m audioanalyser -sum              # summaries and recommendations
python -m audioanalyser -s                # dashboard on http://127.0.0.1:8080/
```

---

## The Audio Analyser ecosystem

| Component | Purpose | Use case |
| :--- | :--- | :--- |
| `audioanalyser/` | The Python application and its command line | Processing recordings |
| `dashboard/` | The web UI the `-s` server serves on port 8080, including waveform, spectrum and peak views of each recording | Working from a browser |
| `_posts/`, `_layouts/` | The website, built with Static Site Generator and the `audioanalyser` theme, which is built on Prism | Changing the website |

---

## Capabilities at a glance

| Task | Command | Service | Output |
| :--- | :--- | :--- | :--- |
| Record | `-rec [settings.json]` | Local microphone | `INPUT_FOLDER` |
| Transcribe | `-stt <file>` | Azure AI Speech | `TRANSCRIPTS_FOLDER`, SQLite |
| Analyse | `-ta` | Azure AI Language | `REPORTS_FOLDER`, SQLite |
| Recommend | `-sum` | `LLM_PROVIDER` | `RECOMMENDATIONS_FOLDER` |
| Translate | `-t <codes...>` | Azure AI Translator | `TRANSLATIONS_FOLDER` |
| Speak | `-tts <text> <name>` | Azure AI Speech | `RECORDS_FOLDER` |
| Dashboard | `-s` | Local server | Port 8080 |

---

## Ecosystem comparison

Not published: no comparison with other tools has been measured.

---

## Benchmarks

Not published: no benchmarks have been measured.

---

## Features

- `audio_recorder`: microphone recording with PyAudio; mono, 16-bit,
  44.1 kHz and ten seconds by default.
- `transcribe_audio_files`: continuous recognition with Azure AI Speech;
  text, JSON and SQLite output.
- `analyze_text_files`: sentiment, entities, key phrases and language with
  Azure AI Language.
- `azure_recommendation` and `llm_providers`: summaries and
  recommendations from `openai` (default), `anthropic`, `gemini`,
  `ollama`, `claude-cli` or `agy-cli`.
- `azure_translator` and `text_to_speech`: Azure AI Translator and speech
  synthesis.
- `speech_text_server`: a CherryPy server for the dashboard and its HTTP
  endpoints.

---

## Configuration

Settings are environment variables, normally in a `.env` file;
`env.example` documents most of them. The full list, by module, is on the
website's [reference page](https://audioanalyser.co/documentation/).
`LLM_PROVIDER` picks the recommendation backend and `LLM_MODEL` overrides
its default model.

---

## Examples

```bash
python -m audioanalyser -rec settings.json
python -m audioanalyser -t fr de
python -m audioanalyser -tts "hello" greeting
LLM_PROVIDER=ollama python -m audioanalyser -sum
```

---

## When not to use Audio Analyser

- **Offline transcription.** Transcription, analysis, translation and
  speech all call Azure; only recommendations can stay local, with Ollama.
- **A shared or public server.** The dashboard has no authentication.
- **A one-command pipeline.** Each run performs one task.

---

## Development

```bash
pip install -r requirements.txt pytest pytest-cov flake8 pylint bandit
pytest                                  # 95% coverage floor
flake8 && pylint audioanalyser/ && bandit -c .bandit.yml -r audioanalyser/
make test-js                            # the dashboard's JavaScript, node --test
```

[`CONTRIBUTING.md`](CONTRIBUTING.md) explains how to report a bug and
send a change.

The tests stub PyAudio when PortAudio is missing and deselect the live
Ollama tests (`pytest -m integration` runs them).

The website:

```bash
make build       # contrast, ssg build, anchors, post-build checks, og images, URL checks, ssg audit
make serve       # build and serve on http://127.0.0.1:8000/
make screenshot  # render static/images/screenshot.png from the build
```

`make build` needs the ssg pinned in `mise.toml` (`mise install`), Python
3.11 or newer and Chrome or Chromium (set `CHROME`).
`.github/workflows/ci.yml` tests and lints the application, and
`quality-gate.yml` builds the website on pull requests.
`scripts/check-ssg-pin.py` fails when the pin is not the latest ssg
release or differs from the version the workflows install.

To release, merge the `feat/v<version>` pull request, then from an
up-to-date `main` run `scripts/tag-release.sh HIGHLIGHTS_FILE`, where
the file holds the release's 2 to 4 `* **Headline**: text` bullets.
It refuses to tag while an issue or Dependabot alert is open or a check
on `main` is not green, then pushes the signed annotated tag
`audioanalyser v<version>`. `.github/workflows/release.yml` checks the
tag again (GitHub must verify its signature), publishes to PyPI with
Trusted Publishing (no stored token: PyPI trusts `release.yml` in the
`pypi` environment) and creates the release `audioanalyser <version>`
with notes written by `scripts/release_notes.py`, then checks the
published title and notes.

The website is served from Cloudflare Workers static assets
(`wrangler.jsonc`, `.github/workflows/deploy-cloudflare.yml`): a pull
request dry-runs the deploy, a push to a `feat/**` branch builds and
deploys a preview to workers.dev, and a push to `main` builds and deploys
audioanalyser.co. `worker/index.js` answers a missing path with the 404
page and a 404 status, and sends www.audioanalyser.co and the former
audioanalyser.pro to the same path on audioanalyser.co with a 301.
`npx wrangler dev` serves `docs/` as production does.

`_layouts/` is a copy of `themes/audioanalyser` in
[ssg-themes.github.io](https://github.com/sebastienrousseau/ssg-themes.github.io).
Change a layout there first, then run `make theme-sync
THEME_DIR=<checkout>/themes/audioanalyser` here and bump `THEME_SHA` in
`.github/workflows/quality-gate.yml` in the same pull request; CI fails
when the two differ.

---

## Security

Audio goes to Azure AI Speech, and transcripts to Azure AI Language, Azure
AI Translator and the recommendation provider you choose; results stay in
local folders and SQLite. Keys live in `.env`, which `.gitignore`
excludes. The dashboard server listens on 127.0.0.1 and answers only
requests addressed to `127.0.0.1` or `localhost`, so a web page cannot
reach it through DNS rebinding. Endpoints that start work or save a file
accept POST only and refuse a request whose `Origin` names another
site, so a page elsewhere cannot trigger them either. The website carries a strict Content Security Policy and
Subresource Integrity hashes, checked on every build.

Report vulnerabilities according to [`SECURITY.md`](SECURITY.md).

---

## Documentation

- The website: <https://audioanalyser.co/>
- Environment variables: [`env.example`](env.example)
- Releases: <https://github.com/sebastienrousseau/audioanalyser.github.io/releases>
- Third-party licences for the website theme: [`LICENSES/`](LICENSES/)

---

## Stability guarantees

Releases are tagged `v0.0.x` and step by 0.0.1; any release may change the
command line or configuration. The website keeps the page URLs that still
have content: `/about/`, `/accessibility/`, `/contact/`, `/documentation/`,
`/features/`, `/made-with-ssg/`, `/privacy/` and `/terms/`, under
`https://audioanalyser.co/`.

---

## License

The source is available under [Apache-2.0](LICENSE-APACHE) or
[MIT](LICENSE-MIT), at your option. The Prism theme files in `_layouts/`
are MIT-licensed; see [`LICENSES/`](LICENSES/). The logo in
`static/logo.svg` is Audio Analyser's, from
`cloudcdn.pro/audioanalyser/v1/logos/audioanalyser.svg`.
