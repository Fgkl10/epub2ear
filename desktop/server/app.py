"""LAN server: one process holding the backend (context.py), its JSON API (api.py, under /api/v1) and the web page
(desktop/web/, plain files that only call the API, served at /static). D-032, D-033.

Importing this module does nothing: main() makes the context, and the app starts its workers when it starts (D-056).

Run:  epub2ear-server [--port 8000]      (or: python -m desktop.server)
Then open http://localhost:8000 on the PC, or the printed LAN address on the phone. API docs: /docs.
"""
from __future__ import annotations

import argparse
import socket
import sys
import threading
import webbrowser
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from .. import PROJECT
from ..paths import DataPaths
from ..tts.manifest import MIGRATE_COMMAND, old_books
from ..version import app_version
from . import network
from .api import API_VERSION, PREFIX, router, service_error
from .context import DEFAULT_MAX_UPLOAD_MB, AppContext
from .errors import Invalid, ServiceError
from .limits import BodyLimit

STATIC = PROJECT / "desktop" / "web"
SERVICE_TYPE = "_epub2ear._tcp.local."
SHUTDOWN_GRACE_S = 1  # seconds a Ctrl+C waits for open requests (downloads, page loads) before closing them

NO_CACHE = {"Cache-Control": "no-cache"}  # keep a copy, but ask each time whether it is still the current one


class PageFiles(StaticFiles):
    """Without the header, a browser may use its old app.js with a new index.html after an update (D-075)."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers.update(NO_CACHE)
        return response


@asynccontextmanager
async def _lifespan(app: FastAPI):
    app.state.ctx.start()
    yield  # nothing to stop: the workers are daemon threads, and a Ctrl+C must not cancel jobs (AppContext.close)


def create_app(ctx: AppContext) -> FastAPI:
    app = FastAPI(title="epub2ear server", version=f"{API_VERSION}", lifespan=_lifespan,
                  description="Ebook to audiobook conversion. Clients use only the JSON API under " + PREFIX + ".")
    app.state.ctx = ctx
    app.include_router(router)
    app.add_exception_handler(ServiceError, service_error)
    app.add_middleware(BodyLimit, max_mb=ctx.max_upload_mb)
    app.mount("/static", PageFiles(directory=STATIC), name="static")

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def index() -> HTMLResponse:
        return HTMLResponse((STATIC / "index.html").read_text(encoding="utf-8"), headers=NO_CACHE)

    return app


# ---------------------------------------------------------------- mDNS

def _is_ipv4(text: str) -> bool:
    try:
        socket.inet_aton(text)
        return text.count(".") == 3
    except OSError:
        return False


def advertise(port: int, addresses: list[str]):
    """mDNS on every address (ZeroTier carries multicast too). The QR code stays the reliable way in."""
    try:
        from zeroconf import ServiceInfo, Zeroconf
    except ImportError:
        return None
    host = socket.gethostname()
    zc = Zeroconf()
    svc = ServiceInfo(
        SERVICE_TYPE, f"{host}.{SERVICE_TYPE}", addresses=[socket.inet_aton(ip) for ip in addresses], port=port,
        properties={"path": PREFIX, "name": host}, server=f"{host}.local.",
    )
    try:
        zc.register_service(svc)
    except Exception as e:  # noqa: BLE001 - discovery is optional
        print(f"mDNS advertise failed ({e}); scan the QR code on the page instead.")
        zc.close()
        return None
    return zc, svc


def open_page(url: str) -> None:
    """Open the page in the default browser. A problem here must never stop the server."""
    try:
        opened = webbrowser.open(url)
    except Exception:  # whatever the browser's launcher raises
        opened = False
    if not opened:
        print(f"  Couldn't open the browser. Open {url} yourself.")


def run_and_open(app: FastAPI, url: str, **settings) -> None:
    """uvicorn.run(), which also opens the page (--open, D-064), but only once the server listens: with a taken port
    nothing opens. The lifespan is too early for that, as it runs before uvicorn takes the port."""
    import uvicorn
    from uvicorn.main import STARTUP_FAILURE

    class Server(uvicorn.Server):
        async def startup(self, sockets: list[socket.socket] | None = None) -> None:
            await super().startup(sockets=sockets)
            if self.started:
                # In a thread: starting a browser can take seconds, and requests must not wait for it
                threading.Thread(target=open_page, args=(url,), daemon=True).start()

    server = Server(uvicorn.Config(app, **settings))
    # The same end as uvicorn.run()
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    if not server.started:
        sys.exit(STARTUP_FAILURE)


ALL_ADDRESSES, THIS_PC = "0.0.0.0", "127.0.0.1"


def _megabytes(text: str) -> int:
    value = int(text)  # a ValueError becomes argparse's own message
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def main() -> None:
    import uvicorn

    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    # Not a single LAN address: the server wouldn't answer at localhost, and the PC's page at that address would need
    # pairing, so nothing could show the first QR code (D-066)
    ap.add_argument("--host", choices=[ALL_ADDRESSES, THIS_PC], default=ALL_ADDRESSES,
                    help=f"{THIS_PC}: only this PC can connect, no phone. Default: {ALL_ADDRESSES}, every address")
    ap.add_argument("--max-upload-mb", type=_megabytes, default=DEFAULT_MAX_UPLOAD_MB, metavar="MB",
                    help="the largest upload, in MB (default: %(default)s)")
    ap.add_argument("--open", action="store_true", help="open the page in the browser when the server has started")
    ap.add_argument("--advertise", metavar="ADDRESS",
                    help=f"the address the QR code uses by default (also ${network.ADVERTISE_ENV}); "
                         "default: the local address. Any other address can be picked on the home page")
    ap.add_argument("--new-token", action="store_true",
                    help="make a new pairing token: every phone has to scan the QR code again")
    ap.add_argument("--tts", metavar="BACKEND",
                    help="the TTS backend (also $EPUB2EAR_TTS); then the page can't change it. "
                         "Default: the one picked on the page, else kokoro")
    args = ap.parse_args()
    this_pc_only = args.host == THIS_PC
    ctx = AppContext(DataPaths.from_env(), tts=args.tts, port=args.port, version=app_version(),
                     this_pc_only=this_pc_only, max_upload_mb=args.max_upload_mb)
    # Bad arguments stop the server here, before anything in the data folder is changed.
    if args.advertise and this_pc_only:
        ap.error(f"--advertise is for phones, and --host {THIS_PC} lets none connect")
    try:
        ctx.speech.check_choice()
    except ValueError as e:
        ap.error(str(e))
    if args.advertise:
        try:
            host, port = network.parse_address(args.advertise, args.port)
        except Invalid as e:
            ap.error(f"--advertise: {e}")
        if port != args.port:
            ap.error("--advertise takes an address without a port; the server's port is --port")
        ctx.advertise = host
    # Before anything is cleaned, made or loaded: a refused start changes nothing (D-059).
    old = old_books(ctx.paths.library)
    if old:
        ap.exit(1, f"\n  {len(old)} book(s) in {ctx.paths.library} are in an old format: {', '.join(old)}\n"
                   "  The server can't start until they are upgraded. Audio files are not touched.\n"
                   f"  1. See what would change:  {MIGRATE_COMMAND}\n"
                   f"  2. Back up and upgrade:    {MIGRATE_COMMAND} --apply\n"
                   "  Run both in the project folder, with the same EPUB2EAR_DATA if you set it for the server.\n")
    ctx.paths.library.mkdir(parents=True, exist_ok=True)
    removed = ctx.library.clean_leftovers()  # before the app starts the workers, which write such files (D-036)
    if removed:
        print(f"  Removed {len(removed)} half-written file(s) left by an interrupted run.")
    ctx.tokens.token(new=args.new_token)
    if args.new_token:
        print("  Made a new pairing token: scan the QR code again on every phone.")

    adv = None
    if not this_pc_only:
        addresses = network.phone_addresses(ctx.advertise)
        adv = advertise(args.port, [a["address"] for a in addresses if _is_ipv4(a["address"])])
    # No phone addresses here: a phone needs the token, which only the QR code on the page carries (D-037). The page
    # lists every address with its own QR code.
    phone = (f"can't connect (--host {THIS_PC})" if this_pc_only
             else f"scan the QR code at http://localhost:{args.port}")
    print(f"\n  epub2ear server {ctx.version}\n  On this PC:  http://localhost:{args.port}\n"
          f"  Phone:        {phone}\n"
          f"  API docs:     http://localhost:{args.port}/docs\n"
          f"  Speech:       {ctx.speech.backend().name}\n"
          f"  Data folder:  {ctx.paths.root}\n")
    try:
        # On Ctrl+C uvicorn waits for open connections to close; a phone downloading a chapter could hold it for
        # minutes. After SHUTDOWN_GRACE_S it cuts them off (an interrupted download resumes with HTTP Range).
        settings = {"host": args.host, "port": args.port, "log_level": "warning",
                    "timeout_graceful_shutdown": SHUTDOWN_GRACE_S}
        if args.open:
            run_and_open(create_app(ctx), f"http://localhost:{args.port}", **settings)
        else:
            uvicorn.run(create_app(ctx), **settings)
    finally:
        if adv:
            zc, svc = adv
            zc.unregister_service(svc)
            zc.close()


if __name__ == "__main__":
    main()
