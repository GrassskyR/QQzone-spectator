from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from ..collector.client import cookie_value
from ..models import QzonePost

QZONE_COOKIE_DOMAINS = ("user.qzone.qq.com", "qzone.qq.com")


class OneBotClient:
    def __init__(self, base_url: str, *, access_token: str = "", timeout: int = 15) -> None:
        if not base_url:
            raise ValueError("ONEBOT_BASE_URL is required")

        self.base_url = base_url.rstrip("/")
        self.access_token = access_token
        self.timeout = timeout

    def send_private_msg(self, user_id: int, message: str) -> dict[str, Any]:
        return self._request("send_private_msg", {"user_id": user_id, "message": message})

    def send_group_msg(self, group_id: int, message: str) -> dict[str, Any]:
        return self._request("send_group_msg", {"group_id": group_id, "message": message})

    def get_cookies(self, domain: str = "user.qzone.qq.com") -> str:
        result = self._request("get_cookies", {"domain": domain})
        data = result.get("data")
        if not isinstance(data, dict):
            raise RuntimeError(f"OneBot get_cookies returned invalid data: {result}")

        cookies = str(data.get("cookies", "")).strip()
        if not cookies:
            raise RuntimeError(f"OneBot get_cookies returned empty cookies for domain={domain}")
        return cookies

    def get_qzone_cookies(self) -> str:
        last_error: Exception | None = None
        for domain in QZONE_COOKIE_DOMAINS:
            try:
                cookies = self.get_cookies(domain)
            except Exception as exc:
                last_error = exc
                continue

            if cookie_value(cookies, "p_skey") or cookie_value(cookies, "skey"):
                return cookies
            last_error = RuntimeError(
                f"OneBot get_cookies for domain={domain} did not contain p_skey or skey"
            )

        raise RuntimeError(f"Failed to fetch QZone cookies via OneBot: {last_error}")

    def _request(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"

        response = requests.post(
            f"{self.base_url}/{action}",
            json=payload,
            headers=headers,
            timeout=self.timeout,
        )
        response.raise_for_status()

        result = response.json()
        if not isinstance(result, dict):
            raise RuntimeError("OneBot response is not a JSON object")

        status = result.get("status")
        retcode = int(result.get("retcode", 0))
        if status == "failed" or retcode != 0:
            raise RuntimeError(f"OneBot action failed: {result}")

        return result


def format_post_created_at(created_at: str) -> str:
    text = created_at.strip()
    if not text:
        return ""

    try:
        value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone().strftime("%Y-%m-%d %H:%M:%S")


def build_post_message(post: QzonePost, media_paths: list[str]) -> str:
    text = post.content.strip() if post.content.strip() else "(no text content)"
    lines = [
        post.author_qq.strip() or post.target_qq.strip(),
        post.author_name.strip(),
        format_post_created_at(post.created_at),
        text,
    ]

    if media_paths:
        lines.extend(
            f"[CQ:image,file={Path(path).resolve().as_uri()}]" for path in media_paths
        )

    return "\n".join(lines)
