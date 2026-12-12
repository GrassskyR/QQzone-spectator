# QQzone-spectator

简体中文 | [English](README.en.md)

## 环境

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)

## 部署步骤

### 1. 安装依赖

```bash
uv sync
```

如需导出 PDF，首次安装浏览器：

```bash
uv run playwright install chromium
```

### 2. 配置 `.env`

```bash
cp .env.example .env
# Windows: copy .env.example .env
```

**方式 A：OneBot 自动获取与续期（推荐，支持 NapCat 归档版 / LLBot）**

1. 在 OneBot 端登录与 `QZONE_UIN` 相同的 QQ，并开启 **HTTP 服务器**（如 `http://127.0.0.1:5700`）。
2. 可选验证 OneBot 接口是否正常返回 `p_skey` / `skey`：

```bash
curl -X POST http://127.0.0.1:5700/get_cookies \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer 你的Token" \
  -d '{"domain":"user.qzone.qq.com"}'
```

3. 填写 `.env`（`QZONE_COOKIE` 留空即可，启动时自动从 OneBot 拉取，过期时自动续期）：

```env
QZONE_UIN=你的QQ号
QZONE_COOKIE=
TARGET_QQS=123456789,987654321
ONEBOT_BASE_URL=http://127.0.0.1:5700
ONEBOT_ACCESS_TOKEN=
ONEBOT_COOKIE_REFRESH=true
```

**方式 B：手动 Cookie**

```env
QZONE_UIN=你的QQ号
QZONE_COOKIE=uin=o123456789; p_uin=o123456789; skey=xxx; p_skey=xxx;
TARGET_QQS=123456789,987654321
```

如需开启 OneBot 消息推送，再配置：

```env
PUSH_ENABLED=true
PUSH_PRIVATE_USERS=123456789
PUSH_GROUPS=
```

`.env` 字段说明：

| 变量名 | 必填 | 默认值 | 说明 |
|---|---|---|---|
| `PROJECT_ROOT` | 否 | `.` | 项目根目录，相对路径基于此目录解析 |
| `QZONE_UIN` | 是 | - | 你的登录 QQ 号（访客身份，启用 OneBot 自动续期时需与协议端登录号一致） |
| `QZONE_COOKIE` | 视模式 | - | 手动模式必填（需含 `p_skey` 或 `skey`）；`ONEBOT_COOKIE_REFRESH=true` 时可留空 |
| `TARGET_QQS` | 是 | - | 要采集谁的空间动态（可填自己或任意有访问权限的别人 QQ 号），多个用英文逗号分隔 |
| `DB_PATH` | 否 | `data/qqzone.db` | SQLite 数据库文件路径，留空使用默认值 |
| `MEDIA_DIR` | 否 | `data/media` | 图片保存目录，留空使用默认值 |
| `FETCH_LIMIT` | 否 | `20` | 每次请求每个目标的最大动态条数 |
| `POLL_INTERVAL_SECONDS` | 否 | `300` | `run` 循环模式轮询间隔（秒，最小 30） |
| `REQUEST_TIMEOUT` | 否 | `20` | HTTP 请求超时时间（秒，最小 5） |
| `ONEBOT_BASE_URL` | 用 OneBot 时必填 | `http://127.0.0.1:5700` | OneBot HTTP 服务地址（开启自动续期或推送时必填） |
| `ONEBOT_ACCESS_TOKEN` | 否 | 空 | OneBot HTTP 鉴权 Token，协议端未设置则留空 |
| `ONEBOT_COOKIE_REFRESH` | 否 | `false` | `true` 时启动自动从 OneBot 获取 Cookie，失效自动续期 |
| `PUSH_ENABLED` | 否 | `false` | `true` 时将新采集到的动态推送到 QQ |
| `PUSH_PRIVATE_USERS` | 否 | 空 | 私聊推送目标 QQ 号，多个用英文逗号分隔 |
| `PUSH_GROUPS` | 否 | 空 | 群聊推送目标群号，多个用英文逗号分隔 |

### 3. 初始化数据库

```bash
uv run qqzone-spectator init-db
```

### 4. 运行

```bash
# 单次采集（补抓历史）
uv run qqzone-spectator crawl-once
uv run qqzone-spectator crawl-once --since 2024-01-01 --until 2024-06-30 --limit 500

# 循环采集
uv run qqzone-spectator run
uv run qqzone-spectator run --interval 300

# 导出单目标 PDF
uv run qqzone-spectator export-pdf --target-qq 123456789
```

全局参数：`--env-file PATH`、`--log-level {DEBUG,INFO,WARNING,ERROR,CRITICAL}`。
