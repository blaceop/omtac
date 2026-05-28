import json
from queue import Queue
from threading import Lock
from typing import Any

_subscribers: dict[str, list[Queue]] = {}
_lock = Lock()


def subscribe(execution_id: str) -> Queue:
    queue: Queue = Queue()
    with _lock:
        _subscribers.setdefault(execution_id, []).append(queue)
    return queue


def unsubscribe(execution_id: str, queue: Queue) -> None:
    with _lock:
        queues = _subscribers.get(execution_id, [])
        if queue in queues:
            queues.remove(queue)
        if not queues and execution_id in _subscribers:
            del _subscribers[execution_id]


def publish(execution_id: str, event: str, data: dict[str, Any]) -> None:
    payload = f"event: {event}\ndata: {json.dumps(data)}\n\n"
    with _lock:
        queues = list(_subscribers.get(execution_id, []))
    for queue in queues:
        queue.put(payload)
