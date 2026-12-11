"""Minimal OBS Studio remote control over obs-websocket v5 (built into OBS 28+, free).

Auth (per the protocol): secret = base64(sha256(password + salt)); answer = base64(sha256(secret + challenge)).
If OBS' own config file is readable, the password is picked up automatically, so there is nothing to set up.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import uuid
from pathlib import Path


class OBSError(Exception):
    pass


# obs-websocket v5 message opcodes, as fixed by the protocol
OP_HELLO, OP_IDENTIFY, OP_IDENTIFIED, OP_REQUEST, OP_REQUEST_RESPONSE = 0, 1, 2, 6, 7


def read_obs_config() -> dict:
    base = os.environ.get("APPDATA") if sys.platform == "win32" else str(Path.home() / ".config")
    p = Path(base or ".") / "obs-studio" / "plugin_config" / "obs-websocket" / "config.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return {"password": d.get("server_password", ""), "port": int(d.get("server_port", 4455)),
                "auth": bool(d.get("auth_required", True)), "enabled": bool(d.get("server_enabled", True))}
    except Exception:
        return {}


def _auth(password: str, salt: str, challenge: str) -> str:
    secret = base64.b64encode(hashlib.sha256((password + salt).encode()).digest()).decode()
    return base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()


class OBSClient:
    def __init__(self, host="127.0.0.1", port=4455, password="", timeout=4.0):
        self.host, self.port, self.password, self.timeout = host, port, password, timeout
        self.ws = None

    def connect(self):
        try:
            import websocket
            self.ws = websocket.create_connection(f"ws://{self.host}:{self.port}", timeout=self.timeout)
        except ImportError as exc:
            raise OBSError("websocket-client is not installed") from exc
        except Exception as exc:
            raise OBSError(f"cannot reach OBS: {exc}") from exc
        hello = json.loads(self.ws.recv())
        ident = {"op": OP_IDENTIFY, "d": {"rpcVersion": 1}}
        auth = hello.get("d", {}).get("authentication")
        if auth:
            if not self.password:
                raise OBSError("OBS needs a password")
            ident["d"]["authentication"] = _auth(self.password, auth["salt"], auth["challenge"])
        self.ws.send(json.dumps(ident))
        reply = json.loads(self.ws.recv())
        if reply.get("op") != OP_IDENTIFIED:
            raise OBSError("OBS rejected the connection (wrong password?)")

    def request(self, rtype: str, data: dict | None = None) -> dict:
        rid = uuid.uuid4().hex
        self.ws.send(json.dumps({"op": OP_REQUEST, "d": {"requestType": rtype, "requestId": rid, "requestData": data or {}}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("op") == OP_REQUEST_RESPONSE and msg["d"].get("requestId") == rid:
                st = msg["d"]["requestStatus"]
                if not st.get("result"):
                    raise OBSError(st.get("comment") or f"{rtype} failed")
                return msg["d"].get("responseData") or {}

    def close(self):
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass


def connect(password: str = "", port: int = 4455) -> OBSClient:
    cfg = read_obs_config()
    c = OBSClient(port=cfg.get("port", port), password=password or cfg.get("password", ""))
    c.connect()
    return c
