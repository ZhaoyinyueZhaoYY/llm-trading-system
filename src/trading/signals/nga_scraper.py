from __future__ import annotations

import logging
from datetime import datetime

import httpx

from trading.config.schema import NGAUser
from trading.models.signal import Signal
from trading.signals.base import BaseSignalCollector

logger = logging.getLogger(__name__)

# NGA uses a "nuke" API for user profile data.
_NGA_USER_API = "https://bbs.nga.cn/nuke.php"
_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Referer": "https://bbs.nga.cn/",
}


class NGAScraper(BaseSignalCollector):
    """Scrape recent posts from configured NGA BBS forum users.

    Each user entry carries a weight and style that are propagated
    into the resulting Signal objects so downstream strategies can treat
    signals from different authors with appropriate priority.

    Note: NGA may require cookies for full access. Set cookies in the
    constructor if needed.
    """

    def __init__(
        self,
        users: list[NGAUser],
        cookies: dict[str, str] | None = None,
    ) -> None:
        self.users = users
        self.cookies = cookies or {}

    async def collect(self) -> list[Signal]:
        """Fetch latest posts from all configured NGA users."""
        signals: list[Signal] = []
        for user in self.users:
            try:
                posts = await self._fetch_user_posts(user.uid)
                for post in posts:
                    signal = Signal(
                        source="nga",
                        content=post["content"],
                        author=user.name,
                        weight=user.weight,
                        style=user.style,
                        timestamp=post["timestamp"],
                        metadata={
                            "nga_uid": user.uid,
                            "post_id": post["id"],
                            "subject": post.get("subject", ""),
                        },
                    )
                    signals.append(signal)
            except Exception as exc:
                logger.error(
                    "Failed to fetch posts for NGA user '%s' (%s): %s",
                    user.name, user.uid, exc,
                )

        logger.info(
            "NGAScraper collected %d signals from %d users",
            len(signals), len(self.users),
        )
        return signals

    async def _fetch_user_posts(self, uid: str) -> list[dict]:
        """Fetch recent posts from a specific NGA user.

        Uses the NGA nuke API:
        https://bbs.nga.cn/nuke.php?__lib=user&__act=get&uid=<uid>

        Returns a list of dicts with keys: id, content, subject, timestamp.
        """
        params = {
            "__lib": "user",
            "__act": "get",
            "uid": uid,
        }

        async with httpx.AsyncClient(
            timeout=15.0,
            headers=_DEFAULT_HEADERS,
            cookies=self.cookies,
        ) as client:
            resp = await client.get(_NGA_USER_API, params=params)
            resp.raise_for_status()
            data = resp.json()

        return self._parse_user_response(data)

    @staticmethod
    def _parse_user_response(data: dict) -> list[dict]:
        """Parse the NGA user API response into a flat list of post dicts.

        The exact schema depends on the NGA API version. This parser handles
        the common structure where posts are under data.result.
        """
        result_data = data.get("data", {}).get("result", [])
        if isinstance(result_data, dict):
            result_data = result_data.get("data", [])

        posts: list[dict] = []
        for item in result_data:
            if not isinstance(item, dict):
                continue

            # NGA timestamps are Unix epoch seconds
            raw_ts = item.get("postdate", item.get("lastpost", 0))
            try:
                ts = datetime.fromtimestamp(int(raw_ts))
            except (ValueError, TypeError, OSError):
                ts = datetime.now()

            posts.append(
                {
                    "id": str(item.get("tid", item.get("pid", ""))),
                    "content": item.get("content", item.get("subject", "")),
                    "subject": item.get("subject", ""),
                    "timestamp": ts,
                }
            )

        return posts
