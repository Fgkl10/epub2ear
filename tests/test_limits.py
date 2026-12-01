"""The upload limit, and pairing before the body is read (D-066). IDs refer to desktop/docs/test-cases.md (LIM-xx)."""
import asyncio
import http.client
import io
import json
import socket
import threading

import pytest
import uvicorn

from desktop.paths import DataPaths
from desktop.server.app import create_app
from desktop.server.context import DEFAULT_MAX_UPLOAD_MB, AppContext
from desktop.server.limits import MB
from tests.helpers import STORY, V1, Client

HEAD = b'--x\r\nContent-Disposition: form-data; name="file"; filename="story.txt"\r\n\r\n'
TAIL = b"\r\n--x--\r\n"
FORM = "multipart/form-data; boundary=x"
UPLOADS = [("POST", "/drafts"), ("POST", "/drafts/cleaned"), ("PUT", "/drafts/nope/std.epub")]


@pytest.fixture
def small(tmp_path):
    """A server that takes uploads of 1 MB at most. Its workers aren't started."""
    return Client(AppContext(DataPaths(tmp_path), max_upload_mb=1))


def call(app, method, path, chunks, length=None, client="127.0.0.1", token=None):
    """One request straight to the app. Returns (status, JSON, how many chunks it read)."""
    headers = [(b"host", b"localhost"), (b"content-type", FORM.encode())]
    if length is not None:
        headers.append((b"content-length", str(length).encode()))
    if token:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http",
             "path": V1 + path, "raw_path": (V1 + path).encode(), "root_path": "", "query_string": b"",
             "headers": headers, "client": (client, 5000), "server": ("localhost", 8000)}
    sent, read = [], 0

    async def receive():
        nonlocal read
        if read == len(chunks):
            return {"type": "http.disconnect"}
        read += 1
        return {"type": "http.request", "body": chunks[read - 1], "more_body": read < len(chunks)}

    async def send(message):
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    assert [m["type"] for m in sent].count("http.response.start") == 1  # one answer only
    body = b"".join(m.get("body", b"") for m in sent)
    return sent[0]["status"], json.loads(body), read


def drafts_on_disk(client):
    root = client.ctx.paths.drafts
    return list(root.iterdir()) if root.exists() else []


@pytest.mark.parametrize("method, path", UPLOADS)
def test_lim01_a_declared_size_is_refused_unread(small, method, path):
    status, answer, read = call(small.app, method, path, [HEAD, b"a" * MB, TAIL], length=MB + 1)
    assert (status, answer["code"], read) == (413, "too_large", 0)
    assert "1 MB" in answer["detail"] and "--max-upload-mb" in answer["detail"]
    assert not drafts_on_disk(small)


@pytest.mark.parametrize("method, path", UPLOADS)
def test_lim02_an_undeclared_size_is_counted(small, monkeypatch, method, path):
    """A chunked upload, which has no Content-Length: it stops at the limit, and the temporary files are closed."""
    import tempfile

    opened = []
    real = tempfile.SpooledTemporaryFile

    def spooled(*args, **kw):
        opened.append(real(*args, **kw))
        return opened[-1]

    monkeypatch.setattr("starlette.formparsers.SpooledTemporaryFile", spooled)
    chunks = [HEAD] + [b"a" * (MB // 4)] * 40 + [TAIL]
    status, answer, read = call(small.app, method, path, chunks)
    assert (status, answer["code"]) == (413, "too_large")
    assert read == 5  # the form's start and 4 quarters: one byte over would be enough
    assert opened and all(f.closed for f in opened)
    assert not drafts_on_disk(small)


@pytest.mark.parametrize("declared", [True, False])
def test_lim03_the_limit_itself_is_allowed(small, declared):
    data = STORY.encode()
    body = HEAD + data + b" " * (MB - len(HEAD) - len(data) - len(TAIL)) + TAIL
    assert len(body) == MB
    status, answer, _ = call(small.app, "POST", "/drafts", [body[:1000], body[1000:]], MB if declared else None)
    assert status == 200 and answer["draft_id"]
    status, _, _ = call(small.app, "POST", "/drafts", [body, b" "], MB + 1 if declared else None)
    assert status == 413


@pytest.mark.parametrize("method, path", UPLOADS)
def test_lim04_an_unpaired_device_sends_nothing_to_the_disk(small, method, path):
    """FastAPI would read the whole body first, and only then check the pairing."""
    chunks = [HEAD, b"a" * 1000, TAIL]
    for token in (None, "wrong"):
        status, answer, read = call(small.app, method, path, chunks, client="10.251.93.9", token=token)
        assert (status, answer["code"], read) == (401, "not_paired", 0)
    paired = call(small.app, method, path, chunks, client="10.251.93.9", token=small.ctx.tokens.token())
    assert paired[0] != 401 and paired[2] == len(chunks)


def test_lim05_a_client_still_sending_gets_the_message(tmp_path):
    """Over a real connection, with a body too big for the socket buffers."""
    app = create_app(AppContext(DataPaths(tmp_path), max_upload_mb=1))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(1000):
            if server.started:
                break
            thread.join(0.01)
        size = 32 * MB
        for headers in ({"Content-Length": str(size)}, {"Transfer-Encoding": "chunked"}):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
            conn.request("POST", f"{V1}/drafts", body=io.BytesIO(HEAD + b"a" * (size - len(HEAD))),
                         headers={"Content-Type": FORM, "Host": "localhost", **headers},
                         encode_chunked="Transfer-Encoding" in headers)
            answer = conn.getresponse()
            assert (answer.status, json.loads(answer.read())["code"]) == (413, "too_large"), headers
            conn.close()
    finally:
        server.should_exit = True
        thread.join(10)
        app.state.ctx.close()


def test_lim06_only_the_api_is_limited(small):
    assert small.post("/", content=b"a" * (MB + 1)).status_code == 405  # the page's own answer
    assert AppContext(small.ctx.paths).max_upload_mb == DEFAULT_MAX_UPLOAD_MB == 1024
    responses = small.get("/openapi.json").json()["paths"]
    for method, path in UPLOADS:
        assert "413" in responses[V1 + path.replace("nope", "{draft_id}")][method.lower()]["responses"]
