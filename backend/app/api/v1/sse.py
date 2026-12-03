"""Server-Sent Events framing for the chat stream.

The event names and payload shapes are the contract in docs/API.md. Change them only
through an ADR and a docs update in the same PR.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TurnEvents:
    turn_id: str
    _seq: int = field(default=0, init=False)

    def frame(self, event: str, **payload: Any) -> str:
        self._seq += 1
        body = {"turn_id": self.turn_id, "seq": self._seq, **payload}
        return f"event: {event}\ndata: {json.dumps(body, separators=(',', ':'))}\n\n"
