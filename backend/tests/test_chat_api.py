import json
import uuid
from collections.abc import Callable

from fastapi.testclient import TestClient
from tests.conftest import auth_header
from tests.fakes import ScriptedLLM, reply_calls


def parse_sse(body: str) -> list[tuple[str, dict[str, object]]]:
    events: list[tuple[str, dict[str, object]]] = []
    for block in body.strip().split("\n\n"):
        name = ""
        data = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                data = line[6:]
        if name:
            events.append((name, json.loads(data)))
    return events


def stream(
    client: TestClient, headers: dict[str, str], body: dict[str, object]
) -> list[tuple[str, dict[str, object]]]:
    with client.stream("POST", "/api/v1/chat/stream", json=body, headers=headers) as response:
        assert response.status_code == 200, response.read()
        assert response.headers["content-type"].startswith("text/event-stream")
        text = "".join(response.iter_text())
    return parse_sse(text)


def test_streams_tokens_then_done_in_order(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM(["Hello", " there"], provider="groq"))
    headers = auth_header(client)
    events = stream(client, headers, {"message": "Hi Optimus"})

    names = [name for name, _ in events]
    assert names == ["orb_state", "token", "token", "done"]
    assert events[0][1]["state"] == "thinking"
    assert "".join(str(p["text"]) for n, p in events if n == "token") == "Hello there"
    done = events[-1][1]
    assert done["provider"] == "groq"
    assert done["seq"] == 4
    turn_ids = {p["turn_id"] for _, p in events}
    assert len(turn_ids) == 1


def test_messages_are_persisted_and_listed(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM(["Sure."]))
    headers = auth_header(client)
    events = stream(client, headers, {"message": "  Plan my Friday  "})
    conversation_id = events[-1][1]["conversation_id"]

    detail = client.get(f"/api/v1/conversations/{conversation_id}", headers=headers).json()
    assert detail["title"] == "Plan my Friday"
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][0]["content"] == "Plan my Friday"
    assert detail["messages"][1]["content"] == "Sure."
    assert detail["messages"][1]["provider"] == "groq"


def test_second_turn_sends_history_to_the_model(make_client: Callable[..., TestClient]) -> None:
    llm = ScriptedLLM(["First."])
    client = make_client(llm=llm)
    headers = auth_header(client)
    first = stream(client, headers, {"message": "one"})
    conversation_id = first[-1][1]["conversation_id"]

    llm.tokens = ["Second."]
    stream(client, headers, {"message": "two", "conversation_id": conversation_id})

    sent = reply_calls(llm.calls)[-1]
    assert sent[0].role == "system"
    assert [m.content for m in sent[1:]] == ["one", "First.", "two"]


def test_system_prompt_uses_selected_mode(make_client: Callable[..., TestClient]) -> None:
    llm = ScriptedLLM(["ok"])
    client = make_client(llm=llm)
    stream(client, auth_header(client), {"message": "review my code", "mode": "colleague"})
    assert "Mode: Colleague" in reply_calls(llm.calls)[-1][0].content


def test_all_providers_down_yields_friendly_error(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM(fail_before=True))
    events = stream(client, auth_header(client), {"message": "hello"})
    names = [n for n, _ in events]
    assert names == ["orb_state", "orb_state", "error"]
    error = events[-1][1]
    assert error["code"] == "all-providers-failed"
    assert error["retryable"] is True
    assert "Please try again" in str(error["message"])


def test_interrupted_stream_reports_error_without_done(
    make_client: Callable[..., TestClient],
) -> None:
    client = make_client(llm=ScriptedLLM(["a", "b"], fail_mid_stream=True))
    events = stream(client, auth_header(client), {"message": "hello"})
    assert events[-1][0] == "error"
    assert events[-1][1]["code"] == "stream-interrupted"
    assert "done" not in [n for n, _ in events]


def test_unknown_conversation_is_not_found(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM())
    events = stream(
        client,
        auth_header(client),
        {"message": "hi", "conversation_id": str(uuid.uuid4())},
    )
    assert events[-1][1]["code"] == "conversation-not-found"


def test_other_users_conversation_looks_not_found(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM())
    owner = auth_header(client)
    other = auth_header(client)
    events = stream(client, owner, {"message": "private"})
    conversation_id = events[-1][1]["conversation_id"]

    intruder = stream(client, other, {"message": "let me in", "conversation_id": conversation_id})
    assert intruder[-1][1]["code"] == "conversation-not-found"
    assert client.get(f"/api/v1/conversations/{conversation_id}", headers=other).status_code == 404


def test_message_length_is_enforced(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM(), chat_max_message_chars=20)
    response = client.post(
        "/api/v1/chat/stream", json={"message": "x" * 21}, headers=auth_header(client)
    )
    assert response.status_code == 422
    assert response.json()["type"].endswith("message-too-long")


def test_chat_requires_authentication(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM())
    assert client.post("/api/v1/chat/stream", json={"message": "hi"}).status_code == 401


def test_per_user_rate_limit_returns_429(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM(), rate_limit_per_user_per_minute=2)
    headers = auth_header(client)
    assert (
        client.post("/api/v1/chat/stream", json={"message": "1"}, headers=headers).status_code
        == 200
    )
    assert (
        client.post("/api/v1/chat/stream", json={"message": "2"}, headers=headers).status_code
        == 200
    )
    limited = client.post("/api/v1/chat/stream", json={"message": "3"}, headers=headers)
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) >= 1
    assert limited.json()["type"].endswith("rate-limited")
