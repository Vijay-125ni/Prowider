import asyncio
import json
import logging
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional

from app.core.security import utc_now

logger = logging.getLogger(__name__)


@dataclass
class SSEEvent:
    id: int
    event_type: str
    data: dict[str, Any]
    target_user_ids: set[str] = field(default_factory=set)
    target_provider_ids: set[str] = field(default_factory=set)
    target_roles: set[str] = field(default_factory=set)  # e.g. {"admin"}
    timestamp: str = field(default_factory=lambda: utc_now().isoformat())

    def matches(self, *, user_id: str, role: str, provider_id: Optional[str]) -> bool:
        if user_id in self.target_user_ids:
            return True
        if role in self.target_roles:
            return True
        if provider_id and provider_id in self.target_provider_ids:
            return True
        return False

    def format_sse(self) -> str:
        payload = json.dumps(
            {
                "id": str(self.id),
                "type": self.event_type,
                "timestamp": self.timestamp,
                "data": self.data,
            },
            default=str,
        )
        return f"id: {self.id}\nevent: {self.event_type}\ndata: {payload}\n\n"


@dataclass
class Subscriber:
    user_id: str
    role: str
    provider_id: Optional[str]
    queue: asyncio.Queue[SSEEvent]


class EventBroker:
    """
    In-process async SSE event broker bridged safely from sync PyMongo threads.
    MongoDB remains the source of truth; SSE delivers low-latency real-time
    updates with role-based filtering and ring-buffer replay for reconnection.
    """

    def __init__(self, history_size: int = 200) -> None:
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._subscribers: set[Subscriber] = set()
        self._history: deque[SSEEvent] = deque(maxlen=history_size)
        self._seq: int = 0
        self._lock = threading.Lock()

    def attach_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, *, user_id: str, role: str, provider_id: Optional[str]) -> Subscriber:
        sub = Subscriber(
            user_id=user_id,
            role=role,
            provider_id=provider_id,
            queue=asyncio.Queue(maxsize=100),
        )
        self._subscribers.add(sub)
        return sub

    def unsubscribe(self, sub: Subscriber) -> None:
        self._subscribers.discard(sub)

    def get_missed_events(
        self,
        *,
        last_event_id: Optional[int],
        user_id: str,
        role: str,
        provider_id: Optional[str],
    ) -> list[SSEEvent]:
        if last_event_id is None:
            return []
        with self._lock:
            return [
                ev
                for ev in self._history
                if ev.id > last_event_id and ev.matches(user_id=user_id, role=role, provider_id=provider_id)
            ]

    def publish(
        self,
        event_type: str,
        data: dict[str, Any],
        *,
        target_user_ids: Optional[set[str]] = None,
        target_provider_ids: Optional[set[str]] = None,
        target_roles: Optional[set[str]] = None,
    ) -> SSEEvent:
        with self._lock:
            self._seq += 1
            ev = SSEEvent(
                id=self._seq,
                event_type=event_type,
                data=data,
                target_user_ids=set(target_user_ids or ()),
                target_provider_ids=set(target_provider_ids or ()),
                target_roles=set(target_roles or ()),
            )
            self._history.append(ev)

        if self._loop is not None and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._dispatch, ev)
        return ev

    def _dispatch(self, ev: SSEEvent) -> None:
        for sub in list(self._subscribers):
            if not ev.matches(
                user_id=sub.user_id,
                role=sub.role,
                provider_id=sub.provider_id,
            ):
                continue
            try:
                sub.queue.put_nowait(ev)
            except asyncio.QueueFull:
                try:
                    sub.queue.get_nowait()
                    sub.queue.put_nowait(ev)
                except Exception:
                    pass


event_broker = EventBroker()
