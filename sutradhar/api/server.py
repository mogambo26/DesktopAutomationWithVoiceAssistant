"""Optional local API (FastAPI, free).  Lets your own scripts, a phone on the same Wi-Fi (if you change the host)
or another app drive Sutradhar.  Bound to 127.0.0.1 and protected by a token (Settings > API).

    curl -H "X-Token: <token>" -d '{"text":"आवाज 40 करो"}' http://127.0.0.1:8765/command
"""
import asyncio
import hmac
import threading
from pathlib import Path


def create_app(engine):
    try:
        from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket
        from fastapi.responses import FileResponse
        from pydantic import BaseModel, Field
    except ImportError:
        return None
    token = engine.settings["api_token"]
    app = FastAPI(title="Sutradhar API", docs_url=None, redoc_url=None, openapi_url=None)

    def auth(x_token: str = Header(default="")):
        if not hmac.compare_digest(x_token.encode(), token.encode()):
            raise HTTPException(401, "bad token")

    class Cmd(BaseModel):
        text: str = Field(min_length=1, max_length=4000)

    console = Path(__file__).with_name("console")

    @app.get("/")
    def dashboard():
        return FileResponse(console / "index.html", headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
        })

    @app.get("/console.js")
    def console_script():
        return FileResponse(console / "console.js", media_type="text/javascript")

    @app.get("/console.css")
    def console_style():
        return FileResponse(console / "console.css", media_type="text/css")

    @app.get("/health", dependencies=[Depends(auth)])
    def health():
        question = engine.question
        return {"state": engine.state, "online": engine.is_online(), "pending": bool(engine.pending),
                "question": {"prompt": question.prompt, "choices": [label for label, _ in question.choices]}
                if question else None}

    @app.post("/command", dependencies=[Depends(auth)])
    def command(cmd: Cmd):
        return engine.handle_text(cmd.text, "api")

    @app.post("/stop", dependencies=[Depends(auth)])
    def stop():
        engine.abort()
        return {"ok": True}

    @app.get("/history", dependencies=[Depends(auth)])
    def history():
        return engine.store.history.items[-50:]

    @app.websocket("/events")
    async def events(ws: WebSocket):
        if ws.query_params.get("token") != token:
            await ws.close(code=4401)
            return
        await ws.accept()
        loop, q = asyncio.get_running_loop(), asyncio.Queue()
        engine.bus.on("*", lambda name, data: loop.call_soon_threadsafe(q.put_nowait, {"event": name, **{k: v for k, v in data.items() if isinstance(v, (str, int, float, bool, list, dict, type(None)))}}))
        try:
            while True:
                await ws.send_json(await q.get())
        except Exception:
            pass

    return app


def start(engine, host: str = "127.0.0.1"):
    if host not in {'127.0.0.1', '::1'}:
        raise ValueError('Sutradhar API must bind to loopback')
    try:
        import uvicorn
    except ImportError:
        return None
    app = create_app(engine)
    if app is None:
        return None
    port = int(engine.settings["api_port"])
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True, name="Sutradhar-API").start()
    return server
