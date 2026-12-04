from collections.abc import Callable

from fastapi.testclient import TestClient
from tests.conftest import auth_header
from tests.fakes import ScriptedLLM
from tests.test_chat_api import stream


def _make_conversations(client: TestClient, headers: dict[str, str], count: int) -> list[str]:
    ids = []
    for index in range(count):
        events = stream(client, headers, {"message": f"topic {index}"})
        ids.append(str(events[-1][1]["conversation_id"]))
    return ids


def test_list_is_scoped_to_the_caller(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM())
    mine, theirs = auth_header(client), auth_header(client)
    _make_conversations(client, mine, 2)
    _make_conversations(client, theirs, 3)
    listed = client.get("/api/v1/conversations", headers=mine).json()
    assert len(listed["items"]) == 2
    assert listed["next_cursor"] is None


def test_list_paginates_with_cursor(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM())
    headers = auth_header(client)
    _make_conversations(client, headers, 5)
    first = client.get("/api/v1/conversations?limit=2", headers=headers).json()
    assert len(first["items"]) == 2
    assert first["next_cursor"] is not None
    second = client.get(
        "/api/v1/conversations",
        params={"limit": 2, "cursor": first["next_cursor"]},
        headers=headers,
    ).json()
    first_ids = {item["id"] for item in first["items"]}
    assert first_ids.isdisjoint({item["id"] for item in second["items"]})


def test_delete_removes_only_own_conversation(make_client: Callable[..., TestClient]) -> None:
    client = make_client(llm=ScriptedLLM())
    owner, other = auth_header(client), auth_header(client)
    (conversation_id,) = _make_conversations(client, owner, 1)

    assert (
        client.delete(f"/api/v1/conversations/{conversation_id}", headers=other).status_code == 404
    )
    assert client.get(f"/api/v1/conversations/{conversation_id}", headers=owner).status_code == 200

    assert (
        client.delete(f"/api/v1/conversations/{conversation_id}", headers=owner).status_code == 204
    )
    assert client.get(f"/api/v1/conversations/{conversation_id}", headers=owner).status_code == 404
