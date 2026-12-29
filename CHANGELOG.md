<!-- SPDX-License-Identifier: Apache-2.0 OR MIT -->

# Changelog

All notable changes to Audio Analyser and its website are recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions step by 0.0.1 per release. Releases before 0.0.8 are
described on the
[releases page](https://github.com/sebastienrousseau/audioanalyser.github.io/releases).

## [Unreleased]

### Changed

- The Cloudflare Workers say what they are: `audioanalyser` is now `audioanalyser-site` and
  `audioanalyser-preview` is now `audioanalyser-site-preview`. The route and the site are
  unchanged.

## [0.0.12] - 2026-12-12

### Changed

- Dependencies: openai 3.46.0 to 3.65.0, anthropic 2.16.0 to 2.20.0,
  opentelemetry-api 1.45.3 to 1.46.1, idna 3.18 to 3.22, jiter 0.16.0
  to 0.18.0 (0.19.0 on Python 3.11 and later), propcache 0.5.2 to
  0.5.4, pygments 2.20.0 to 2.21.0, tempora 5.12.0 to 5.13.0 and
  zope-interface 8.5 to 8.6 (8.7 on Python 3.11 and later). The floors
  in `pyproject.toml` rise for openai, anthropic and opentelemetry-api.
  `requirements.txt` is exported from the new lock, as before.

## [0.0.11] - 2026-12-08

### Changed

- Releases publish to PyPI through Trusted Publishing: `release.yml`
  runs in the `pypi` environment and proves itself to PyPI with a
  short-lived GitHub token instead of the stored `PYPI_API_TOKEN`, so
  there is no long-lived token to leak, and the packages carry signed
  attestations. The PyPI publish step's inputs use their current
  kebab-case names.

### Fixed

- `/serve_audio` and `/download_audio` answer a missing or unreadable
  recording with a JSON `{"error"}` body, like the other endpoints,
  instead of the bare text `error`.
- Light-theme text the template drew below the WCAG AA contrast of
  4.5:1 now passes: chart legends (2.65:1), the footer (2.43:1), card
  descriptions (3.88:1) and breadcrumb links (4.12:1).

## [0.0.10] - 2026-12-08

### Added

- CSV export of the text-analysis reports: the Export CSV button on the
  Sentiment Reports card downloads `/export_reports_csv`, one row per
  recording with its sentiment and scores, language, key phrases,
  entities and whether it holds personal data. A cell that would start
  a spreadsheet formula is prefixed with `'`, since the key phrases
  come from whatever was said.
- Drag-and-drop upload on the Tools page: drop `.wav` recordings on
  the Audio Folder card, or click it to choose them. `POST
  /upload_audio` keeps a file only if its name is plain ASCII ending in
  `.wav`, its bytes start as RIFF/WAVE and it is at most 100 MB, and
  never replaces a recording of the same name (409).
- Light, dark and system themes for the dashboard, switched from the
  navbar and remembered in the browser. The dark colours are CSS
  overrides of the template; all text measures at least 4.5:1 against
  its background.
- The audio visualisation reports the recording's RMS level in dBFS and
  how many samples sit at full scale. Clipping is counted per channel
  before the channels are mixed, since mixing hides a one-channel clip.
- The dashboard's HTTP API is documented in the reference page
  (`_posts/documentation.md`), endpoint by endpoint, and a test fails
  when the server and that list disagree.
- `CONTRIBUTING.md`: reporting bugs and vulnerabilities, setting up, the
  checks CI runs and what a new endpoint needs.

### Security

- The dashboard server answers only requests whose `Host` header is
  `127.0.0.1` or `localhost` (any port) and returns 403 to the rest.
  It already listened on loopback only, but a web page using DNS
  rebinding reaches it under its own domain, which the browser sends
  as `Host`; such a page could read recordings, transcripts and
  reports, or start analysis runs. Noted in GHSA-mqgr-wrcj-62w2.
- Requests that change something (POST and the like) are refused with
  403 when the browser's `Origin` names another site. A page elsewhere
  can post a form to `127.0.0.1` under the right `Host`, so the Host
  check alone did not stop it from starting runs or, now, uploading.
- Endpoints that start work (speech-to-text, text analysis,
  recommendations, translations, recording, text-to-speech) accept POST
  only and answer anything else with 405. The dashboard started three of
  them with GET, which a page elsewhere can also send, through an image
  or a link, with the right `Host` and no `Origin`: it could start
  Azure runs that cost money.

### Changed

- Releases start from a signed annotated tag instead of every push to
  `main`. `scripts/tag-release.sh` checks that nothing blocks the
  release (open issues or Dependabot alerts, a red check) and pushes the
  tag `audioanalyser v<version>` with the Highlights in its message;
  the new `release.yml` workflow re-checks it, publishes to PyPI and
  creates the release titled `audioanalyser <version>` with Highlights,
  What's Changed, Checksums and Full Changelog, then checks what it
  published. Before, CI made an unsigned lightweight tag, titled the
  release `Release v<version>` and used the whole CHANGELOG as its notes.
  The `build` job in `ci.yml` now only builds the packages, on every
  run, and `TEMPLATE.md`, used only for those notes, is removed.

### Fixed

- The dashboard works on a phone. At 320px the navbar wrapped onto a
  second row and pushed the sidebar toggle off-screen, and desktop
  padding left about 170px for text; below 1200px the navbar no longer
  overflows. On the Tools page a missing `</div>` nested every card row
  inside the first, which narrowed the lower cards.

## [0.0.9] - 2026-12-07

### Security

- `/serve_audio` and `/download_audio` now serve only `.wav` recordings
  directly inside `resources/input`; any other name, including `../`
  paths, absolute paths and symlinks out of the folder, gets a 404.
  Before, they returned any file the server could read (path
  traversal, GHSA-mqgr-wrcj-62w2, affecting 0.0.6 to 0.0.8). The
  download filename is also reduced to safe characters so it cannot
  add `Content-Disposition` parameters.

### Added

- Dashboard: an Audio Visualisation card on the Tools page (#29). It
  draws a recording's waveform with its sample peak, its average
  frequency spectrum on a log axis with the strongest peaks marked and
  listed, and a live spectrum and waveform while the recording plays;
  each view exports as PNG. The maths is in
  `dashboard/assets/js/audio-visualiser.js` with no dependency, tested
  by `make test-js` (Node's built-in runner) and a new `dashboard-js`
  CI job.

### Fixed

- The 0.0.8 heading below said Unreleased after 0.0.8 shipped.

## [0.0.8] - 2026-12-05

### Added

- Website: `scripts/check-seo.py` runs in `make build` and fails on the
  URL defects Ahrefs Site Audit reports: internal links to `index.html`
  or `.html`, sitemap entries that are not a page's canonical URL,
  hreflang and `og:url` values that differ from the canonical, and
  published URLs on a development host.
- Website: `make theme-sync`, and a CI job that fails when `_layouts/`
  differs from `themes/audioanalyser` in ssg-themes.github.io at the
  pinned commit.

### Changed

- Website: the layouts now come from the `audioanalyser` site theme in
  ssg-themes.github.io. With them the site takes the gallery's 44px
  round mode control, masthead links at least 44px wide (WCAG 2.5.5),
  a Display P3 block for the accent and focus colours, and the theme's
  code comment colour, which follows the mode toggle.
- Website: built with ssg 0.0.77 (was 0.0.69), the latest release,
  pinned in `mise.toml`; `scripts/check-ssg-pin.py` fails when the pin
  is not the latest release or a workflow installs another version.
- Website: served at audioanalyser.co from Cloudflare Workers instead of
  GitHub Pages at audioanalyser.pro. `deploy-cloudflare.yml` builds the
  site and deploys a workers.dev preview from `feat/**` branches and
  production from `main`. `worker/index.js` sends www.audioanalyser.co,
  audioanalyser.pro and www.audioanalyser.pro to the same path on
  audioanalyser.co with a 301, and answers a missing path with the 404
  page and a 404 status. The package homepage and every site URL use
  audioanalyser.co.
- Website: no `CNAME`, `404.html` or 404-page feeds and sitemap in the
  build; they were GitHub Pages files or ssg by-products.
- CI: axe-core runs over every built page.
- Dependencies: Dependabot #70 to #72, #75, #76 and #79 folded in;
  `requirements.txt` is exported from the lock again, and `tqdm`, which
  the recorder imports, is declared.

### Fixed

- opentelemetry-api 1.45.3 (GHSA-mf5v-w3w3-f6cg), with a floor so no
  affected version resolves.
- Dashboard: the 12 CodeQL `js/xss-through-dom` alerts, all in code that
  did nothing, which is removed; and a script error on every page load
  from a promotional banner the pages never had.
- Website: the `.section` padding no longer reaches the highlighter's
  bracket spans inside code blocks.
- The package version reads 0.0.8 in `setup.cfg`, `setup.py`,
  `pyproject.toml`, `audioanalyser/__init__.py` and `VERSION`; the first
  four still said 0.0.6 after v0.0.7, and the release job reads
  `setup.cfg`.
- Website: `make serve` serves the site from the root, as audioanalyser.co
  does, and the README links point there rather than at the old
  `/audioanalyser.github.io/` path, which now redirects.
- Website: axe-core found three WCAG failures that `ssg audit` missed:
  the About page's facts table had empty column headers, and the
  Documentation page's four scrollable tables shared one label. The
  table has headers, and post-build names each table after its heading.

[0.0.12]: https://github.com/sebastienrousseau/audioanalyser.github.io/compare/v0.0.11...v0.0.12
[0.0.11]: https://github.com/sebastienrousseau/audioanalyser.github.io/compare/v0.0.10...v0.0.11
[0.0.10]: https://github.com/sebastienrousseau/audioanalyser.github.io/compare/v0.0.9...v0.0.10
[0.0.9]: https://github.com/sebastienrousseau/audioanalyser.github.io/compare/v0.0.8...v0.0.9
[0.0.8]: https://github.com/sebastienrousseau/audioanalyser.github.io/compare/v0.0.7...v0.0.8
