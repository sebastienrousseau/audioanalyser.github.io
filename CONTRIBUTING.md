<!-- SPDX-License-Identifier: Apache-2.0 OR MIT -->

# Contributing to Audio Analyser

Bug reports, documentation fixes and code are all welcome. Taking part
means following the [code of conduct](.github/CODE-OF-CONDUCT.md).

## Report a bug or ask for a feature

[Open an issue](https://github.com/sebastienrousseau/audioanalyser.github.io/issues)
with the steps to reproduce, what you expected and what happened, and
your Python version and operating system.

Do not open an issue for a security problem: report it privately as
[`SECURITY.md`](SECURITY.md) explains.

## Set up

```bash
git clone https://github.com/sebastienrousseau/audioanalyser.github.io.git
cd audioanalyser.github.io
pip install -r requirements.txt pytest pytest-cov flake8 pylint bandit
```

The dashboard's JavaScript tests need Node.js 22 or newer and no
packages. The website needs the tools listed under Development in the
[README](README.md#development).

## Check a change

These are the checks CI runs on every pull request:

```bash
pytest                                       # 95% coverage floor
flake8
pylint audioanalyser/
bandit -c .bandit.yml -r audioanalyser/
make test-js                                 # node --test tests/js/
make build                                   # only if you changed the website
```

The tests replace PyAudio with a stub when PortAudio is not installed,
and deselect the integration tests that need a live Ollama server; run
those with `pytest -m integration`.

A change in behaviour comes with a test that fails without it. The
dashboard server is reachable from the user's browser, so a new
endpoint that changes anything accepts POST only, and one that takes a
file name or a path keeps it inside its folder; `tests/http_client.py`
sends a request through the whole server to check this. A new endpoint
also gets a row in the HTTP API section of `_posts/documentation.md`,
which `tests/test_api_docs.py` checks.

## Send a change

1. Create a branch from `main`.
2. Make the change with its tests, and add a line to the
   `Unreleased` section of [`CHANGELOG.md`](CHANGELOG.md) if users
   would notice it.
3. Write commit messages as
   [Conventional Commits](https://www.conventionalcommits.org/)
   (`feat: ...`, `fix: ...`, `docs: ...`).
4. Run the checks above and open a pull request against `main`.

Releases are made by the maintainer from a signed tag; the README
describes how.

## Licence

Audio Analyser is dual-licensed under Apache-2.0 and MIT. Unless you say
otherwise, a contribution you submit is licensed under both, with no
additional terms.
