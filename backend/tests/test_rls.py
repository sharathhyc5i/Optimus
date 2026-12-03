"""Row-level security: the database itself must refuse cross-user access."""

import uuid

import pytest
from app.repositories.chat import ChatRepository
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from tests.conftest import TEST_DATABASE_URL


@pytest.fixture
async def factory():  # type: ignore[no-untyped-def]
    engine = create_async_engine(TEST_DATABASE_URL)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def _user_with_conversation(factory, user_id: uuid.UUID) -> uuid.UUID:  # type: ignore[no-untyped-def]
    async with factory() as session:
        repo = ChatRepository(session, user_id)
        await repo.ensure_user()
        conversation = await repo.create_conversation("friend")
        await repo.append_message(conversation, "user", "private note")
        await session.commit()
        return conversation.id


async def test_user_cannot_read_another_users_conversation(factory) -> None:  # type: ignore[no-untyped-def]
    alice, bob = uuid.uuid4(), uuid.uuid4()
    alice_conversation = await _user_with_conversation(factory, alice)
    async with factory() as session:
        assert await ChatRepository(session, bob).get_conversation(alice_conversation) is None
        assert await ChatRepository(session, bob).messages_for(alice_conversation) == []


async def test_raw_sql_is_filtered_by_policy_not_just_the_repository(factory) -> None:  # type: ignore[no-untyped-def]
    alice, bob = uuid.uuid4(), uuid.uuid4()
    await _user_with_conversation(factory, alice)
    async with factory() as session:
        await session.execute(
            text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(bob)}
        )
        visible = (await session.execute(text("SELECT count(*) FROM conversations"))).scalar_one()
        assert visible == 0


async def test_no_user_bound_sees_nothing(factory) -> None:  # type: ignore[no-untyped-def]
    await _user_with_conversation(factory, uuid.uuid4())
    async with factory() as session:
        visible = (await session.execute(text("SELECT count(*) FROM messages"))).scalar_one()
        assert visible == 0


async def test_cross_user_delete_is_a_noop(factory) -> None:  # type: ignore[no-untyped-def]
    alice, bob = uuid.uuid4(), uuid.uuid4()
    alice_conversation = await _user_with_conversation(factory, alice)
    async with factory() as session:
        deleted = await ChatRepository(session, bob).delete_conversation(alice_conversation)
        await session.commit()
    assert deleted is False
    async with factory() as session:
        assert await ChatRepository(session, alice).get_conversation(alice_conversation) is not None


async def test_cannot_insert_a_row_owned_by_someone_else(factory) -> None:  # type: ignore[no-untyped-def]
    alice, bob = uuid.uuid4(), uuid.uuid4()
    alice_conversation = await _user_with_conversation(factory, alice)
    async with factory() as session:
        await session.execute(
            text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(bob)}
        )
        # Bob's context tries to write a message owned by Alice into Alice's conversation.
        with pytest.raises(DBAPIError):
            await session.execute(
                text(
                    "INSERT INTO messages (id, conversation_id, user_id, role, content, position) "
                    "VALUES (gen_random_uuid(), :c, :u, 'user', 'x', 99)"
                ),
                {"c": str(alice_conversation), "u": str(alice)},
            )
