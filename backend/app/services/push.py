import asyncio
import json
from urllib.parse import urlsplit

import requests
from pywebpush import WebPushException, webpush

from app.config import settings

PUSH_HOSTS = {"fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com"}
PUSH_SUFFIXES = (".notify.windows.com", ".push.apple.com")


def is_push_endpoint(endpoint: str) -> bool:
    try:
        url = urlsplit(endpoint)
        host = url.hostname or ""
        return (
            url.scheme == "https"
            and not url.username
            and not url.password
            and url.port in (None, 443)
            and not url.fragment
            and bool(url.path)
            and (host in PUSH_HOSTS or host.endswith(PUSH_SUFFIXES))
        )
    except ValueError:
        return False


class _PushSession(requests.Session):
    def request(self, method, url, **kwargs):
        kwargs["allow_redirects"] = False
        return super().request(method, url, **kwargs)


def _send(subscription_info: dict, data: str):
    with _PushSession() as session:
        try:
            response = webpush(
                subscription_info=subscription_info,
                data=data,
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={"sub": settings.VAPID_SUBJECT},
                ttl=3600,
                timeout=8,
                requests_session=session,
            )
        except WebPushException as exc:
            if exc.response is not None and exc.response.status_code in {404, 410}:
                return "expired"
            raise
        return "sent" if 200 <= response.status_code < 300 else "disabled"


async def send_push(subscription_info: dict, title: str, body: str, url: str) -> str:
    if not settings.VAPID_PRIVATE_KEY or not settings.VAPID_SUBJECT:
        return "disabled"
    if not is_push_endpoint(subscription_info["endpoint"]):
        return "expired"
    data = json.dumps({"title": title, "body": body, "url": url}, ensure_ascii=False)
    return await asyncio.to_thread(_send, subscription_info, data)
