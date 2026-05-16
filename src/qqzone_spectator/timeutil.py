from __future__ import annotations

from datetime import datetime, timezone


def parse_datetime_string(value: str) -> int:
    text = value.strip()
    if not text:
        raise ValueError("empty datetime string")

    if text.isdigit() and len(text) >= 10:
        timestamp = int(text)
        if timestamp <= 0:
            raise ValueError(f"invalid unix timestamp: {value!r}")
        return timestamp

    iso_text = text.replace(" ", "T")
    try:
        dt = datetime.fromisoformat(iso_text.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"cannot parse datetime: {value!r}")

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return int(dt.astimezone(timezone.utc).timestamp())