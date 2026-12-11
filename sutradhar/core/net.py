from __future__ import annotations

import socket
import time

_state = {"t": 0.0, "up": True}


def is_online(max_age: float = 8.0) -> bool:
    """Cheap reachability probe (TCP connect, no data sent), cached for a few seconds."""
    if time.time() - _state["t"] < max_age:
        return _state["up"]
    up = False
    for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53)):
        try:
            with socket.create_connection((host, port), timeout=1.0):
                up = True
                break
        except OSError:
            continue
    _state.update(t=time.time(), up=up)
    return up
