---
name: "audioanalyser"
short_name: "audioanalyser"
title: "Command and configuration reference | Audio Analyser"
description: "Reference for Audio Analyser: every command-line flag, the environment variables each module reads, the folders it writes to and the dashboard's HTTP API."
keywords: "audioanalyser commands, audio analyser cli, audioanalyser environment variables"
author: "Sebastien Rousseau"
date: "2026-10-26"
news_publication_date: "2026-10-26"
layout: "page"
language: "en-GB"
schema: "page"
changefreq: "monthly"
eyebrow: "Reference"
headline: "Commands and configuration"
lead: "Checked against audioanalyser/__main__.py and the modules on the main branch. A test keeps the HTTP API list in step with the server."
nav_docs: "true"
---
## Commands

Run each as `python -m audioanalyser <flag>`; one task per run.

| Flag | What it does | Example |
| :--- | :--- | :--- |
| `-rec [settings.json]` | Record from the microphone | `-rec` |
| `-stt <file>` | Transcribe an audio file with Azure AI Speech | `-stt meeting.wav` |
| `-ta` | Analyse every transcript in `TRANSCRIPTS_FOLDER` | `-ta` |
| `-sum` | Summarise transcripts and write recommendations | `-sum` |
| `-t <codes...>` | Translate transcripts into these languages | `-t fr de` |
| `-tts <text> <name>` | Speak the text and save it as `<name>` | `-tts "hello" greeting` |
| `-s` | Start the dashboard on port 8080 | `-s` |
| `-h` | Print the usage | `-h` |

## Configuration

Settings are environment variables, read from a `.env` file in the working
directory. `env.example` documents most of them.

### Folders

| Variable | Used by |
| :--- | :--- |
| `INPUT_FOLDER` | Recording (output), transcription (input) |
| `TRANSCRIPTS_FOLDER` | Transcription (output), analysis, recommendations, translation (input) |
| `REPORTS_FOLDER` | Analysis (output) |
| `RECOMMENDATIONS_FOLDER` | Recommendations (output) |
| `TRANSLATIONS_FOLDER` | Translation (output) |
| `RECORDS_FOLDER` | Text to speech (output) |

### Azure

| Variable | Service |
| :--- | :--- |
| `AZURE_AUDIO_TEXT_KEY`, `REGION`, `AUDIO_EXTENSION` | Azure AI Speech |
| `AZURE_LANGUAGE_ENDPOINT`, `AZURE_LANGUAGE_KEY` | Azure AI Language |
| `AZURE_TRANSLATOR_KEY`, `AZURE_TRANSLATOR_ENDPOINT`, `TRANSLATIONS_LANGUAGES` | Azure AI Translator |
| `TRANSCRIPTS_DB_TABLE_NAME`, `ANALYSIS_DB_TABLE_NAME` | SQLite table names |

### Recommendations

| Variable | Meaning |
| :--- | :--- |
| `LLM_PROVIDER` | `openai` (default), `anthropic`, `gemini`, `ollama`, `claude-cli`, `agy-cli` |
| `LLM_MODEL` | Model for the chosen provider; overrides its default |
| `GPT3_API_KEY`, `OPENAI_MODEL` | OpenAI key, and the older model setting |
| `ANTHROPIC_API_KEY` | Anthropic key |
| `GEMINI_API_KEY`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION` | Gemini, by key or through Vertex AI |
| `OLLAMA_HOST` | Ollama server, `http://localhost:11434` by default |

### Recording

`CHANNELS`, `CHUNK`, `FORMAT`, `RATE` and `RECORD_SECONDS` set the recording
defaults; a settings file passed to `-rec` overrides them.

## HTTP API

`python -m audioanalyser -s` serves the dashboard and these endpoints on
`http://127.0.0.1:8080/`, for this machine only. Every request must
name `127.0.0.1` or `localhost` in its `Host` header, and a request that
changes something is refused when its `Origin` names another site: both
get 403. Paths are relative to the folder the server was started in.

### Recordings

| Endpoint | Method | Does | Returns |
| :--- | :--- | :--- | :--- |
| `/list_audio_files` | GET | Lists the `.wav` files in `resources/input` | JSON list of `{"name", "full_path"}` |
| `/serve_audio?filename=<name>` | GET | Streams one recording | `audio/wav`; 404 `{"error"}` if the name is not a `.wav` file directly in `resources/input` |
| `/download_audio?filename=<name>` | GET | The same file as a download | `application/octet-stream` with `Content-Disposition: attachment`; 404 `{"error"}` as above |
| `/upload_audio` | POST | Adds a recording, sent as multipart field `file` | 201 `{"result", "name"}`; 400 for a name that is not plain ASCII ending in `.wav`, 415 if the bytes are not RIFF/WAVE, 409 if the name is taken, 413 over 100 MB |
| `/record_audio` | POST | Records from the microphone with the recording defaults | `{"result", "recorded_file", "logs"}`; 500 `{"error"}` |
| `/text_to_speech?text=<text>&name=<name>` | POST | Speaks the text with Azure AI Speech and saves it; optional `language` (default `en-GB`) and `voice_name` (default `en-GB-RyanNeural`) | `{"result", "logs"}`; 500 `{"error"}` |

### Processing

The analysis, summary and translation runs start in the background and
return at once; poll or list the results.

| Endpoint | Method | Does | Returns |
| :--- | :--- | :--- | :--- |
| `/process_all_speech_to_text` | POST | Transcribes every recording, waiting until done | `{"result", "logs"}`; 500 `{"error"}` |
| `/process_text_analysis` | POST | Starts the text analysis of every transcript | `{"result"}` |
| `/get_analysis_status` | GET | State of the last analysis run | `{"status"}`: `Processing`, `Completed` or `Error: <message>` |
| `/generate_recommendations` | POST | Starts the summaries and recommendations | `{"result"}` |
| `/process_all_translations` | POST | Starts translating every transcript; JSON body `{"countryCode": "fr,de"}`, language codes separated by commas | `{"result"}` |

### Results

Each list endpoint returns a JSON list of `{"filename", "content"}`, one
per `.txt` file in its folder, and 500 `{"error"}` if a file cannot be
read.

| Endpoint | Method | Folder or content |
| :--- | :--- | :--- |
| `/get_transcripts_list` | GET | `resources/transcripts` |
| `/get_reports_list` | GET | `resources/reports` |
| `/get_summaries_list` | GET | `resources/recommendations` |
| `/get_translations_list` | GET | `resources/translations` |
| `/export_reports_csv` | GET | Every `<name>_analysis.json` in `resources/reports` as one CSV file, `analysis-reports.csv`: one row per recording with columns `recording`, `sentiment`, `positive`, `neutral`, `negative`, `language`, `language_code`, `key_phrases`, `entities` and `pii`. A cell that would start a spreadsheet formula begins with `'`. |
