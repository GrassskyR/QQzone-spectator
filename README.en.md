# QQzone-spectator

[简体中文](README.md) | English

## Requirements

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)

## Deployment

### 1. Install Dependencies

```bash
uv sync
```

If you need PDF export, install Chromium once:

```bash
uv run playwright install chromium
```

### 2. Configure `.env`

```bash
cp .env.example .env
# Windows: copy .env.example .env
```

**Option A: Auto-fetch & refresh via OneBot (recommended; NapCat archive / LLBot)**

1. Log in to the same QQ as `QZONE_UIN` in OneBot and enable its **HTTP server** (e.g. `http://127.0.0.1:5700`).
2. Optionally verify `/get_cookies` returns `p_skey` or `skey`:

```bash
curl -X POST http://127.0.0.1:5700/get_cookies \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{"domain":"user.qzone.qq.com"}'
```

3. Fill `.env` (leave `QZONE_COOKIE` empty; it will be fetched automatically on startup and refreshed on expiry):

```env
QZONE_UIN=your_qq
QZONE_COOKIE=
TARGET_QQS=123456789,987654321
ONEBOT_BASE_URL=http://127.0.0.1:5700
ONEBOT_ACCESS_TOKEN=
ONEBOT_COOKIE_REFRESH=true
```

**Option B: Manual Cookie**

```env
QZONE_UIN=your_qq
QZONE_COOKIE=uin=o123456789; p_uin=o123456789; skey=xxx; p_skey=xxx;
TARGET_QQS=123456789,987654321
```

Optional OneBot push:

```env
PUSH_ENABLED=true
PUSH_PRIVATE_USERS=123456789
PUSH_GROUPS=
```

`.env` reference:

| Variable | Required | Default | Description |
|---|---|---|---|
| `PROJECT_ROOT` | No | `.` | Project root used to resolve relative paths |
| `QZONE_UIN` | Yes | - | Your login QQ number (viewer account; must match the OneBot account when auto-refresh is enabled) |
| `QZONE_COOKIE` | Conditional | - | Required in manual mode (must include `p_skey` or `skey`); leave empty when `ONEBOT_COOKIE_REFRESH=true` |
| `TARGET_QQS` | Yes | - | Whose QZone posts to crawl (yourself or any QQ account you have permission to view), comma-separated |
| `DB_PATH` | No | `data/qqzone.db` | SQLite database path; leave empty for default |
| `MEDIA_DIR` | No | `data/media` | Image download directory; leave empty for default |
| `FETCH_LIMIT` | No | `20` | Max posts fetched per target per request |
| `POLL_INTERVAL_SECONDS` | No | `300` | Polling interval in seconds for `run` mode (min 30) |
| `REQUEST_TIMEOUT` | No | `20` | HTTP request timeout in seconds (min 5) |
| `ONEBOT_BASE_URL` | When using OneBot | `http://127.0.0.1:5700` | OneBot HTTP API URL (required for auto-refresh or push) |
| `ONEBOT_ACCESS_TOKEN` | No | empty | OneBot HTTP bearer token; leave empty if unset |
| `ONEBOT_COOKIE_REFRESH` | No | `false` | Set `true` to auto-fetch Cookie on startup and refresh on expiry via OneBot |
| `PUSH_ENABLED` | No | `false` | Set `true` to push newly collected posts via OneBot |
| `PUSH_PRIVATE_USERS` | No | empty | Private push target QQ numbers, comma-separated |
| `PUSH_GROUPS` | No | empty | Group push target group IDs, comma-separated |

### 3. Initialize Database

```bash
uv run qqzone-spectator init-db
```

### 4. Run

```bash
# One-shot crawl
uv run qqzone-spectator crawl-once
uv run qqzone-spectator crawl-once --since 2024-01-01 --until 2024-06-30 --limit 500

# Loop mode
uv run qqzone-spectator run
uv run qqzone-spectator run --interval 300

# Export PDF
uv run qqzone-spectator export-pdf --target-qq 123456789
```

Global options: `--env-file PATH`, `--log-level {DEBUG,INFO,WARNING,ERROR,CRITICAL}`.
