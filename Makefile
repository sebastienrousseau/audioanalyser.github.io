# Makefile for Audio Analyser: the Python application and its website.
# Copyright (C) 2023-2026 Sebastien Rousseau.
# SPDX-License-Identifier: Apache-2.0 OR MIT

.PHONY: all help install run test-js build serve screenshot theme-sync clean

all: build

help:
	@echo "make install    - install the application's Python dependencies"
	@echo "make run        - run the application (python -m audioanalyser)"
	@echo "make test-js    - test the dashboard's audio visualisation (node --test)"
	@echo "make build      - build the website into docs/ and run every check"
	@echo "make serve      - build, then serve the site on http://127.0.0.1:8000/"
	@echo "make screenshot - render static/images/screenshot.png from the build"
	@echo "make theme-sync THEME_DIR=<ssg-themes>/themes/audioanalyser - copy _layouts/ from the theme"
	@echo "make clean      - remove Python and website build output"

install:
	pip install -r requirements.txt

run:
	python -m audioanalyser

test-js:
	node --test 'tests/js/*.test.js'

# contrast.py gates the colour tokens (WCAG AAA text, 3:1 UI); ssg's own
# quality gate runs inside post-build.py; `ssg audit` then checks
# the final files (WCAG, JSON-LD, CSP/SRI, links, metadata, feeds...).
build:
	rm -rf docs
	python3 scripts/contrast.py
	ssg build -f ssg.toml -q
	python3 scripts/anchor_headings.py docs
	python3 scripts/post-build.py
	python3 scripts/og_images.py
	python3 scripts/check-seo.py docs https://audioanalyser.co
	scripts/audit.sh

# The site lives at the root of audioanalyser.co, so it is served from
# the root locally too. `npx wrangler dev` serves docs/ as production does.
serve: build
	python3 -m http.server 8000 --bind 127.0.0.1 --directory docs

screenshot: build
	scripts/screenshot.sh

# The layouts come from themes/audioanalyser in ssg-themes.github.io.
# Copy them over _layouts/ and show what changed; CI runs the same
# target against the commit pinned in quality-gate.yml.
theme-sync:
	@test -d "$(THEME_DIR)/_layouts" || { echo "theme not found at $(THEME_DIR) (set THEME_DIR)"; exit 1; }
	rm -rf _layouts
	cp -R "$(THEME_DIR)/_layouts" _layouts
	@git --no-pager diff --stat -- _layouts

clean:
	rm -rf __pycache__ build/ dist/ *.egg-info docs public .cache
