import asyncio
import json
from typing import Any, Optional
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.core.deps import get_current_user
from app.services.events import event_broker

router = APIRouter(prefix="/api/events", tags=["Real-Time Events"])


@router.get("/stream")
async def stream_events(
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Authenticated, role-authorised Server-Sent Events (SSE) stream.
    - Supports Last-Event-ID reconnection replay to avoid missing updates.
    - Strictly filters events by user_id, provider_id, and role.
    """
    user_id = str(current_user["_id"])
    role = str(current_user["role"])
    provider_id: Optional[str] = current_user.get("_provider_id")

    last_event_raw = request.headers.get("last-event-id") or request.query_params.get("lastEventId")
    last_event_id: Optional[int] = None
    if last_event_raw and last_event_raw.isdigit():
        last_event_id = int(last_event_raw)

    subscriber = event_broker.subscribe(
        user_id=user_id,
        role=role,
        provider_id=provider_id,
    )

    async def event_generator():
        try:
            # Initial handshake
            hello_payload = json.dumps({"status": "connected", "role": role})
            yield f"event: connected\ndata: {hello_payload}\n\n"

            # Replay missed events on reconnect (deduplicated client-side by id)
            for missed in event_broker.get_missed_events(
                last_event_id=last_event_id,
                user_id=user_id,
                role=role,
                provider_id=provider_id,
            ):
                yield missed.format_sse()

            while True:
                if await request.is_disconnected():
                    break
                try:
                    ev = await asyncio.wait_for(subscriber.queue.get(), timeout=20.0)
                    yield ev.format_sse()
                except asyncio.TimeoutError:
                    # Keepalive heartbeat comment
                    yield ": keepalive\n\n"
        finally:
            event_broker.unsubscribe(subscriber)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
