"""Small, bounded transport for the supported integration endpoints."""
import json
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(url, payload=None, *, headers=None, timeout=12, direct=False):
    headers = {"User-Agent": "Sutradhar/3 (desktop assistant)", **(headers or {})}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers)
    handlers = [NoRedirect()]
    if direct:
        handlers.append(ProxyHandler({}))
    with build_opener(*handlers).open(request, timeout=timeout) as response:
        limit = 512 * 1024
        raw = response.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("Response exceeded 512 KiB")
        result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object")
    return result
