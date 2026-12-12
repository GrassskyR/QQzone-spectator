from __future__ import annotations

import json
import logging
import re
import time
from html.parser import HTMLParser
from typing import Any

import requests

from ..timeutil import parse_datetime_string

QZONE_MSG_LIST_ENDPOINT = (
    "https://h5.qzone.qq.com/proxy/domain/taotao.qq.com/cgi-bin/emotion_cgi_msglist_v6"
)
QZONE_FEEDS_HTML_MODULE_ENDPOINT = (
    "https://user.qzone.qq.com/proxy/domain/ic2.qzone.qq.com/cgi-bin/feeds/feeds_html_module"
)
QZONE_FEEDS_HTML_MORE_CGI = (
    "http://ic2.s8.qzone.qq.com/cgi-bin/feeds/feeds_html_act_all"
)

MAX_PAGE_SIZE = 20
MAX_PAGE_ROUNDS = 200
PAGE_RETRY_LIMIT = 3
PAGE_RETRY_BACKOFF_SECONDS = 0.8
PAGE_INTERVAL_SECONDS = 0.25

LOGGER = logging.getLogger(__name__)


class QzoneNicknameParser(HTMLParser):
    def __init__(self, target_qq: str) -> None:
        super().__init__()
        self.target_qq = target_qq
        self.capture = False
        self.chunks: list[str] = []
        self.names: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return

        attr_map = dict(attrs)
        href = attr_map.get("href") or ""
        if f"user.qzone.qq.com/{self.target_qq}" not in href:
            return

        self.capture = True
        self.chunks = []

    def handle_data(self, data: str) -> None:
        if not self.capture:
            return

        text = data.strip()
        if text:
            self.chunks.append(text)

    def handle_endtag(self, tag: str) -> None:
        if tag != "a" or not self.capture:
            return

        nickname = "".join(self.chunks).strip()
        if nickname:
            self.names.append(nickname)
        self.capture = False
        self.chunks = []


class QzoneAPIError(RuntimeError):
    def __init__(self, code: int | None, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"QZone API error code={code}: {message}")


class QzoneAuthError(QzoneAPIError):
    pass


def hash33(token: str) -> int:
    value = 5381
    for ch in token:
        value += (value << 5) + ord(ch)
    return value & 0x7FFFFFFF


def cookie_value(cookie: str, key: str) -> str:
    for item in cookie.split(";"):
        part = item.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        if k.strip() == key:
            return v.strip()
    return ""


class QzoneClient:
    def __init__(self, uin: str, cookie: str, *, timeout: int = 20) -> None:
        self.uin = uin.strip()
        self.cookie = ""
        self.g_tk = 0
        self.timeout = timeout
        self.session = requests.Session()
        self._nickname_cache: dict[str, str] = {}

        if not self.uin:
            raise ValueError("QZONE_UIN is required")
        self.update_cookie(cookie)

    def update_cookie(self, cookie: str) -> None:
        normalized = cookie.strip()
        if not normalized:
            raise ValueError("QZONE_COOKIE is required")

        skey = cookie_value(normalized, "p_skey") or cookie_value(normalized, "skey")
        if not skey:
            raise ValueError("QZONE_COOKIE must contain p_skey or skey")

        self.cookie = normalized
        self.g_tk = hash33(skey)

    def fetch_target_nickname(self, target_qq: str) -> str:
        normalized_target = target_qq.strip()
        if not normalized_target:
            return ""

        cached = self._nickname_cache.get(normalized_target)
        if cached is not None:
            return cached

        response = self.session.get(
            QZONE_FEEDS_HTML_MODULE_ENDPOINT,
            params={
                "g_iframeUser": 1,
                "i_uin": normalized_target,
                "i_login_uin": self.uin,
                "mode": 4,
                "previewV8": 1,
                "style": 1,
                "version": 8,
                "needDelOpr": "true",
                "transparence": "true",
                "hideExtend": "false",
                "showcount": 10,
                "MORE_FEEDS_CGI": QZONE_FEEDS_HTML_MORE_CGI,
                "refer": 2,
                "paramstring": "os-winxp|100",
                "g_tk": self.g_tk,
            },
            headers=self._build_headers(normalized_target),
            timeout=self.timeout,
        )
        response.raise_for_status()
        response.encoding = "utf-8"
        html = response.text

        error = self._extract_feeds_html_error(html)
        if error is not None:
            code, message = error
            raise QzoneAuthError(code, message)

        parser = QzoneNicknameParser(normalized_target)
        parser.feed(html)
        parser.close()

        nickname = parser.names[0] if parser.names else ""
        if nickname:
            self._nickname_cache[normalized_target] = nickname
        return nickname

    def fetch_posts(self, target_qq: str, *, pos: int = 0, num: int = 20, since_timestamp: int | None = None) -> list[dict[str, Any]]:
        effective_num = max(1, int(num))
        current_pos = max(0, int(pos))
        posts: list[dict[str, Any]] = []
        seen: set[str] = set()

        for _ in range(MAX_PAGE_ROUNDS):
            if len(posts) >= effective_num:
                break

            request_num = min(MAX_PAGE_SIZE, effective_num - len(posts))
            payload: dict[str, Any] | None = None
            for attempt in range(1, PAGE_RETRY_LIMIT + 1):
                try:
                    payload = self._fetch_page(target_qq, pos=current_pos, num=request_num)
                    break
                except QzoneAuthError:
                    raise
                except QzoneAPIError as exc:
                    is_retryable = exc.code in {-10000, -4000, -5000}
                    if not is_retryable:
                        raise

                    if attempt >= PAGE_RETRY_LIMIT:
                        if posts:
                            LOGGER.warning(
                                "QZONE_PAGE_STOP qq=%s pos=%s request_num=%s code=%s message=%s",
                                target_qq,
                                current_pos,
                                request_num,
                                exc.code,
                                exc.message,
                            )
                            return posts[:effective_num]
                        raise

                    wait_seconds = PAGE_RETRY_BACKOFF_SECONDS * attempt
                    LOGGER.warning(
                        "QZONE_PAGE_RETRY qq=%s pos=%s request_num=%s attempt=%s/%s code=%s wait=%.1fs",
                        target_qq,
                        current_pos,
                        request_num,
                        attempt,
                        PAGE_RETRY_LIMIT,
                        exc.code,
                        wait_seconds,
                    )
                    time.sleep(wait_seconds)
                except requests.RequestException as exc:
                    if attempt >= PAGE_RETRY_LIMIT:
                        if posts:
                            LOGGER.warning(
                                "QZONE_PAGE_STOP qq=%s pos=%s request_num=%s error=%s",
                                target_qq,
                                current_pos,
                                request_num,
                                exc,
                            )
                            return posts[:effective_num]
                        raise

                    wait_seconds = PAGE_RETRY_BACKOFF_SECONDS * attempt
                    LOGGER.warning(
                        "QZONE_HTTP_RETRY qq=%s pos=%s request_num=%s attempt=%s/%s wait=%.1fs",
                        target_qq,
                        current_pos,
                        request_num,
                        attempt,
                        PAGE_RETRY_LIMIT,
                        wait_seconds,
                    )
                    time.sleep(wait_seconds)

            if payload is None:
                break

            msglist = payload.get("msglist") or []
            total = self._safe_int(payload.get("total"))

            if not isinstance(msglist, list) or not msglist:
                break

            if since_timestamp is not None:
                all_before = all(
                    self._post_created_time(item) < since_timestamp
                    for item in msglist
                    if isinstance(item, dict)
                )
                if all_before:
                    break

            added = 0
            for item in msglist:
                if not isinstance(item, dict):
                    continue

                dedupe_key = self._dedupe_key(item)
                if dedupe_key and dedupe_key in seen:
                    continue

                if dedupe_key:
                    seen.add(dedupe_key)
                posts.append(item)
                added += 1

                if len(posts) >= effective_num:
                    break

            LOGGER.debug(
                "QZONE_PAGE_FETCH qq=%s pos=%s request_num=%s received=%s added=%s total=%s",
                target_qq,
                current_pos,
                request_num,
                len(msglist),
                added,
                total,
            )

            current_pos += request_num

            if total is not None and current_pos >= total:
                break

            if added == 0:
                break

            time.sleep(PAGE_INTERVAL_SECONDS)

        return posts[:effective_num]

    def _fetch_page(self, target_qq: str, *, pos: int, num: int) -> dict[str, Any]:
        params = {
            "uin": target_qq,
            "hostUin": target_qq,
            "ftype": 0,
            "sort": 0,
            "pos": pos,
            "num": num,
            "replynum": 100,
            "code_version": 1,
            "format": "jsonp",
            "need_private_comment": 1,
            "g_tk": self.g_tk,
            "callback": "_preloadCallback",
        }

        response = self.session.get(
            QZONE_MSG_LIST_ENDPOINT,
            params=params,
            headers=self._build_headers(target_qq),
            timeout=self.timeout,
        )
        response.raise_for_status()

        payload = self._decode_payload(response.text)
        code = payload.get("code", 0)
        if code not in (0, None):
            message = payload.get("message") or payload.get("msg") or "unknown error"
            normalized_code = self._safe_int(code)
            if normalized_code == -3000:
                raise QzoneAuthError(normalized_code, str(message))
            raise QzoneAPIError(normalized_code, str(message))

        return payload

    def _build_headers(self, target_qq: str) -> dict[str, str]:
        return {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Referer": f"https://user.qzone.qq.com/{target_qq}",
            "Origin": "https://user.qzone.qq.com",
            "Cookie": self.cookie,
        }

    @staticmethod
    def _extract_feeds_html_error(text: str) -> tuple[int, str] | None:
        code_match = re.search(r'"code"\s*:\s*(-?\d+)', text)
        if code_match is None:
            code_match = re.search(r"\bcode\s*[:=]\s*(-?\d+)", text)
        if code_match is None:
            return None

        code = int(code_match.group(1))
        if code not in {-3000, -4001}:
            return None

        message_match = re.search(r'"(?:message|msg)"\s*:\s*"([^"]*)"', text)
        message = message_match.group(1).strip() if message_match else "nickname lookup requires login"
        return code, message

    @staticmethod
    def _safe_int(value: object) -> int | None:
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.strip().isdigit():
            return int(value.strip())
        return None

    @staticmethod
    def _post_created_time(item: dict[str, Any]) -> int | None:
        for key in ("created_time", "created_time_abs", "pubtime", "time"):
            value = item.get(key)
            if value is None:
                continue
            if isinstance(value, (int, float)):
                ts = int(value)
                if ts > 0:
                    return ts
                continue
            if isinstance(value, str):
                text = value.strip()
                if not text:
                    continue
                if text.isdigit():
                    ts = int(text)
                    if ts > 0:
                        return ts
                    continue
                try:
                    return parse_datetime_string(text)
                except ValueError:
                    continue
        return None

    @staticmethod
    def _dedupe_key(item: dict[str, Any]) -> str:
        for key in ("tid", "id", "unikey", "fwd_tid"):
            value = item.get(key)
            if value:
                return str(value)
        return ""

    @staticmethod
    def _decode_payload(text: str) -> dict[str, Any]:
        text = text.strip()
        if text.startswith("{"):
            loaded = json.loads(text)
            if isinstance(loaded, dict):
                return loaded
            raise ValueError("QZone response is not a JSON object")

        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise ValueError("QZone response does not contain JSON payload")

        loaded = json.loads(match.group(0))
        if isinstance(loaded, dict):
            return loaded
        raise ValueError("QZone response is not a JSON object")
