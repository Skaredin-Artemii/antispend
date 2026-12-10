from datetime import date
from unittest.mock import AsyncMock

import httpx

from app.config import settings
from app.models import User
from app.services import ai_categorizer


async def test_batch_quota_and_daily_reset(monkeypatch):
    monkeypatch.setattr(settings, "OLLAMA_ENABLED", True)
    categorize = AsyncMock(side_effect=lambda names: ["food"] * len(names))
    monkeypatch.setattr(ai_categorizer, "ai_detect_categories", categorize)
    user = User(email="test@example.com", ai_enabled=True)
    merchants = {str(i): f"Merchant {i}" for i in range(25)}
    result = await ai_categorizer.categorize_unknown_merchants(user, merchants, date(2025, 1, 10))
    assert len(result) == user.ai_requests_today == 20
    assert [len(call.args[0]) for call in categorize.call_args_list] == [10, 10]
    assert not await ai_categorizer.categorize_unknown_merchants(user, merchants, date(2025, 1, 10))
    assert len(await ai_categorizer.categorize_unknown_merchants(user, merchants, date(2025, 1, 11))) == 20
    user.ai_enabled = False
    assert not await ai_categorizer.categorize_unknown_merchants(user, merchants, date(2025, 1, 12))


async def test_ollama_output_whitelist_and_failure(monkeypatch):
    monkeypatch.setattr(settings, "OLLAMA_ENABLED", True)
    monkeypatch.setattr(httpx.AsyncClient, "post", AsyncMock(return_value=httpx.Response(
        200, json={"response": '{"categories":["other","wrong"]}'},
        request=httpx.Request("POST", "http://ollama/api/generate"),
    )))
    assert await ai_categorizer.ai_detect_categories(["A", "B"]) == ["other", None]
    monkeypatch.setattr(httpx.AsyncClient, "post", AsyncMock(side_effect=httpx.ConnectTimeout("timeout")))
    assert await ai_categorizer.ai_detect_category("A") is None
