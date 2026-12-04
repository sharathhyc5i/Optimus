"""Memory pipeline end to end: a chat turn reflects into memories, the user can manage them."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from app.services.llm_router import ChatMessage, LLMToken
from fastapi.testclient import TestClient
from tests.conftest import auth_header
from tests.fakes import reply_calls

EXTRACTION = (
    '{"importance": 7, "facts": [{"content": "The user lives in Pune.", "confidence": 0.9, '
    '"importance": 8, "supersedes_similar": false}], '
    '"rules": [{"content": "Keep answers short."}], '
    '"check_ins": [{"prompt": "How did the interview go?", "due_in_days": 0}]}'
)


class RoutedLLM:
    """Replies normally, but answers the reflection prompt with extraction JSON."""

    def __init__(self, extraction: str = EXTRACTION) -> None:
        self.extraction = extraction
        self.calls: list[list[ChatMessage]] = []

    async def stream(self, messages: list[ChatMessage]) -> AsyncIterator[LLMToken]:
        self.calls.append(messages)
        is_extraction = "extract durable memories" in messages[0].content
        text = self.extraction if is_extraction else "Nice to meet you."
        yield LLMToken(text=text, provider="groq")


def _chat(client: TestClient, headers: dict[str, str], message: str) -> None:
    with client.stream(
        "POST", "/api/v1/chat/stream", json={"message": message, "mode": "friend"}, headers=headers
    ) as response:
        assert response.status_code == 200
        for _ in response.iter_text():
            pass


def test_turn_saves_memories_and_recall_uses_them(make_client: Any) -> None:
    llm = RoutedLLM()
    client = make_client(llm=llm)
    headers = auth_header(client)

    _chat(client, headers, "I just moved to Pune, it's great here.")

    listed = client.get("/api/v1/memories", headers=headers).json()["items"]
    contents = {item["content"] for item in listed}
    assert "The user lives in Pune." in contents
    assert "Keep answers short." in contents

    # The next turn's system prompt carries the recalled memory block.
    llm.calls.clear()
    _chat(client, headers, "Where do I live now?")
    system = reply_calls(llm.calls)[-1][0].content
    assert "Memory about this person" in system
    assert "Pune" in system


def test_duplicate_fact_is_confirmed_not_duplicated(make_client: Any) -> None:
    client = make_client(llm=RoutedLLM())
    headers = auth_header(client)
    _chat(client, headers, "I live in Pune.")
    _chat(client, headers, "I live in Pune, yes.")
    facts = [
        item
        for item in client.get("/api/v1/memories?kind=semantic", headers=headers).json()["items"]
        if item["content"] == "The user lives in Pune."
    ]
    assert len(facts) == 1


def test_invalid_extraction_saves_nothing_and_chat_still_works(make_client: Any) -> None:
    client = make_client(llm=RoutedLLM(extraction="this is not json"))
    headers = auth_header(client)
    _chat(client, headers, "Hello there friend.")
    assert client.get("/api/v1/memories", headers=headers).json()["items"] == []


def test_user_can_edit_pin_export_and_wipe(make_client: Any) -> None:
    client = make_client(llm=RoutedLLM())
    headers = auth_header(client)
    _chat(client, headers, "I just moved to Pune.")
    memory = next(
        item
        for item in client.get("/api/v1/memories?kind=semantic", headers=headers).json()["items"]
    )
    memory_id = memory["id"]

    patched = client.patch(
        f"/api/v1/memories/{memory_id}",
        json={"content": "Lives in Mumbai now.", "pinned": True},
        headers=headers,
    )
    assert patched.status_code == 200
    assert patched.json()["content"] == "Lives in Mumbai now."
    assert patched.json()["pinned"] is True

    exported = client.get("/api/v1/memories/export", headers=headers)
    assert exported.status_code == 200
    assert "attachment" in exported.headers["content-disposition"]

    assert client.delete(f"/api/v1/memories/{memory_id}", headers=headers).status_code == 204
    assert (
        client.patch(
            f"/api/v1/memories/{memory_id}", json={"pinned": False}, headers=headers
        ).status_code
        == 404
    )

    refused = client.request("DELETE", "/api/v1/memories", json={"confirm": "yes"}, headers=headers)
    assert refused.status_code == 422
    wiped = client.request(
        "DELETE", "/api/v1/memories", json={"confirm": "DELETE MY MEMORIES"}, headers=headers
    )
    assert wiped.status_code == 200
    assert client.get("/api/v1/memories", headers=headers).json()["items"] == []


def test_memories_are_private_to_their_owner(make_client: Any) -> None:
    client = make_client(llm=RoutedLLM())
    owner = auth_header(client)
    _chat(client, owner, "I just moved to Pune.")
    owner_ids = [
        item["id"] for item in client.get("/api/v1/memories", headers=owner).json()["items"]
    ]
    assert owner_ids

    other_client = make_client(llm=RoutedLLM())
    other = auth_header(other_client)
    other_ids = [
        item["id"] for item in other_client.get("/api/v1/memories", headers=other).json()["items"]
    ]
    assert not set(owner_ids) & set(other_ids)


def test_checkins_are_listed_and_resolved(make_client: Any) -> None:
    client = make_client(llm=RoutedLLM())
    headers = auth_header(client)
    _chat(client, headers, "My interview is today, I'm nervous.")
    due = client.get("/api/v1/checkins", headers=headers).json()
    assert due and due[0]["prompt"] == "How did the interview go?"
    done = client.patch(
        f"/api/v1/checkins/{due[0]['id']}", json={"status": "done"}, headers=headers
    )
    assert done.status_code == 200
    assert client.get("/api/v1/checkins", headers=headers).json() == []
