# ADR 0001: Use LangGraph for the agent brain

- **Status:** accepted
- **Date:** Phase 0

## Context

The brain has branching flow: perceive, recall, think, act (possibly several times), respond, guard, and an async reflect step. Each turn needs persisted state so that a failed turn can resume, and tool calls need explicit control.

## Decision

Use **LangGraph** (open source, MIT) to model the brain as a typed state machine.

## Alternatives considered

- **A single hand-written loop.** Simple at first, but branching, retries and resumption become ad hoc. Harder to test node by node.
- **CrewAI or AutoGen.** Multi-agent focus. Optimus is a single persona with one graph; these add concepts we do not need.
- **LlamaIndex agents.** Strong for retrieval, less direct control over the state machine.

## Consequences

- Each node is a pure function over typed state, so it is unit-testable with a mocked LLM.
- Graph state can be checkpointed (Postgres or Redis saver) for resumption.
- We depend on LangGraph's API, which changes. Pin the version and check release notes at each upgrade.
- Reflection is deliberately outside the user-facing graph, as an ARQ job, so it never adds latency.
