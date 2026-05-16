# QQzone-spectator

Language: [简体中文](README.md) | English

`QQzone-spectator` is a Python project that automatically collects QQZone posts from specified QQ users, stores text and images in a local SQLite database, and can optionally push new posts to QQ users or groups through OneBot.

## Features

- Pull QQZone posts for configured target QQ accounts.
- Enforce strict owner verification and skip posts whose author QQ does not match the target QQ.
- Persist post text, publish time, and raw payload in SQLite.
- Download post images to local storage and keep file mappings.
- Export one target QQ timeline to an A4 PDF with embedded local images.
- Optionally push new posts through OneBot (recommended stack: NoneBot2 + OneBot v11).
- Support both one-shot mode and scheduled loop mode.

## Project Layout

```text
QQzone-spectator/
  AGENTS.md
  pyproject.toml
  .env.example
  src/qqzone_spectator/
    config.py
    db.py
    models.py
    collector/
      client.py
      parser.py
      downloader.py
    push/
      onebot.py
    exporter/
      service.py
    scheduler.py
    cli.py
  data/
```

## Requirements

- Python 3.10+
- Valid QQ login cookie (for QQZone access)
- Optional: a OneBot backend (such as go-cqhttp or NapCat)

## Quick Start

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -e .
```

3. Copy the environment template:

```bash
# Linux / macOS
cp .env.example .env

# Windows
copy .env.example .env
```

4. Edit `.env` and fill at least: `QZONE_UIN`, `QZONE_COOKIE`, `TARGET_QQS`.
5. Initialize database schema:

```bash
qqzone-spectator init-db
```

6. List enabled targets:

```bash
qqzone-spectator list-targets
```

7. Run one crawl cycle:

```bash
qqzone-spectator crawl-once
```

Use this mode to backfill currently visible historical posts.

8. Run continuously (interval from `.env` by default):

```bash
qqzone-spectator run
```

Loop mode uses a fixed startup-second baseline and only processes posts published in that startup second or later. If the cookie expires, the loop stops and asks you to update `QZONE_COOKIE`.

9. Export one target timeline as PDF (A4 template):

```bash
qqzone-spectator export-pdf --target-qq 1224944928
```

## Configuration

Main variables in `.env.example`:

- `QZONE_UIN`: your QQ number used in request parameters.
- `QZONE_COOKIE`: full login cookie, must include `p_skey` or `skey`.
- `TARGET_QQS`: target QQ accounts to crawl, comma-separated.
- `PROJECT_ROOT`: project root directory; when empty it defaults to the current project directory, and relative values are resolved from the `.env` location.
- `DB_PATH`: SQLite path; when empty it defaults to `project_root/data/qqzone.db`, absolute paths are used as-is, and relative paths are resolved from `PROJECT_ROOT`.
- `MEDIA_DIR`: image download directory; when empty it defaults to `project_root/data/media`, absolute paths are used as-is, and relative paths are resolved from `PROJECT_ROOT`.
- `FETCH_LIMIT`: number of posts per request.
- `POLL_INTERVAL_SECONDS`: loop mode interval in seconds.
- `REQUEST_TIMEOUT`: network timeout in seconds.
- `ONEBOT_BASE_URL`: OneBot HTTP API base URL.
- `ONEBOT_ACCESS_TOKEN`: OneBot access token (if enabled).
- `PUSH_ENABLED`: whether push delivery is enabled, default `false`.
- `PUSH_PRIVATE_USERS`: private push targets, comma-separated.
- `PUSH_GROUPS`: group push targets, comma-separated.

## Commands

- `qqzone-spectator init-db`: initialize schema and sync targets.
- `qqzone-spectator list-targets`: list enabled target QQ accounts.
- `qqzone-spectator crawl-once [--no-push] [--since DATETIME] [--until DATETIME] [--limit N]`: run one crawl cycle and backfill visible history; pushes only when `PUSH_ENABLED=true`.
  - `--since DATETIME`: only crawl posts published at or after this time. Accepted formats: `2024-01-01`, `2024-01-01T12:00:00`, `2024-01-01 12:00:00`, `1704067200` (Unix timestamp in seconds). No timezone info defaults to UTC.
  - `--until DATETIME`: only crawl posts published at or before this time. Same format as `--since`.
  - `--limit N`: max posts per target, overrides `FETCH_LIMIT` from `.env` when > 0. Increase this for time-range crawling.
  - `--since` alone crawls from that time to now; `--until` alone crawls all visible posts up to that time; both together define a time window.
- `qqzone-spectator run [--interval SECONDS] [--no-push]`: run in loop mode and only process posts published in the startup second or later; pushes only when `PUSH_ENABLED=true`.
- `qqzone-spectator export-pdf --target-qq <qq> [--output path] [--limit N] [--no-images]`: export one target PDF.
- Global options: `--log-level {DEBUG,INFO,WARNING,ERROR,CRITICAL}` and `--env-file PATH`; both can be placed before or after the subcommand.

Examples:

```bash
qqzone-spectator run --interval 15 --log-level INFO
qqzone-spectator --env-file .env.test crawl-once --no-push

# Crawl all posts from January 1, 2024 onwards
qqzone-spectator crawl-once --since 2024-01-01 --limit 500

# Crawl posts within a specific date range
qqzone-spectator crawl-once --since 2024-01-01 --until 2024-06-30 --limit 1000

# Crawl posts up to a specific point in time
qqzone-spectator crawl-once --until 2024-12-31T23:59:59 --limit 2000
```

## PDF Export Notes

- Template: A4 portrait timeline cards, latest posts first.
- Image source: embeds local files from `media.local_path`.
- One-time setup: install Chromium for Playwright before first export:

```bash
playwright install chromium
```

## OneBot Integration

1. Prepare a QQ bot backend (for example NapCat or go-cqhttp).
2. Ensure the OneBot HTTP API endpoint is reachable.
3. Configure `ONEBOT_BASE_URL` and `ONEBOT_ACCESS_TOKEN` (if needed) in `.env`.
4. Set `PUSH_ENABLED=true`, then configure push destinations in `PUSH_PRIVATE_USERS` / `PUSH_GROUPS`.
5. If your OneBot backend lets you choose the HTTP API message format, use `string`; this project sends plain string messages and appends images as CQ codes.

Used OneBot actions:

- `send_private_msg`
- `send_group_msg`

## Database Notes

Default storage is SQLite. Main tables:

- `targets`: target QQ accounts.
- `posts`: post records (content, time, raw payload).
- `media`: image URL and local file path mapping.
- `crawl_runs`: crawl execution logs.
- `push_records`: push success/failure records.

## Disclaimer

- QQZone collection depends on cookies and unofficial interfaces, with potential risk of expiration or anti-abuse restrictions.
- Only collect content that your account is authorized to access.
- Use a reasonable polling interval to avoid overly frequent requests.
- If you are upgrading from an earlier test build, delete the old SQLite file and run `qqzone-spectator init-db` again.
- This project is for learning and research purposes. Please comply with platform rules and applicable laws.
