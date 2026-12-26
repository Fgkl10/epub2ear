"""Pairing a phone (D-037): which addresses the PC offers, QR codes, typed addresses, and the token that guards
/api/v1 from other devices. IDs refer to desktop/docs/test-cases.md (NET-xx, AUTH-xx)."""
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

from desktop.server import auth, network
from desktop.server.auth import TokenStore
from tests.helpers import AUDIO, V1, write_book

ADAPTERS = [
    NS(nice_name="Intel(R) Wi-Fi 6E AX211 160MHz", ips=[NS(ip="192.168.24.154"), NS(ip=("fe80::1", 0, 18))]),
    NS(nice_name="ZeroTier Virtual Port", ips=[NS(ip="10.251.93.75")]),
    NS(nice_name="Software Loopback Interface 1", ips=[NS(ip="127.0.0.1")]),
    NS(nice_name="Ethernet", ips=[NS(ip="169.254.10.2")]),  # link-local: no DHCP answer
]


@pytest.fixture
def adapters(monkeypatch):
    monkeypatch.setattr("ifaddr.get_adapters", lambda: ADAPTERS)
    monkeypatch.setattr(network, "default_route_address", lambda: "192.168.24.154")
    monkeypatch.delenv(network.ADVERTISE_ENV, raising=False)


def remote(api, host="10.251.93.9"):
    """A client of the same server on another device (a phone over ZeroTier), not the PC itself."""
    return TestClient(api.app, client=(host, 5000))


# ---------------------------------------------------------------- addresses

def test_net01_local_address_first_then_the_others(adapters, monkeypatch):
    got = network.phone_addresses()
    assert got == [{"address": "192.168.24.154", "adapter": "Intel(R) Wi-Fi 6E AX211 160MHz"},
                   {"address": "10.251.93.75", "adapter": "ZeroTier Virtual Port"}]  # no loopback/link-local/IPv6
    assert network.phone_addresses("10.251.93.75")[0] == {"address": "10.251.93.75", "adapter": "ZeroTier Virtual Port"}
    monkeypatch.setenv("EBOOK_AUDIO_ADVERTISE", "old-name.example")  # the name before D-053 still works
    assert network.phone_addresses()[0]["address"] == "old-name.example"
    monkeypatch.setenv(network.ADVERTISE_ENV, "my-pc.example")  # the new name wins
    assert [a["address"] for a in network.phone_addresses()] == ["my-pc.example", "192.168.24.154", "10.251.93.75"]


def test_net02_info_lists_every_address_with_its_own_qr(api, adapters):
    info = api.get(f"{V1}/info").json()
    port, token = api.ctx.port, api.ctx.tokens.token()
    assert [(u["address"], u["adapter"]) for u in info["urls"]] == [
        ("192.168.24.154", "Intel(R) Wi-Fi 6E AX211 160MHz"), ("10.251.93.75", "ZeroTier Virtual Port")]
    assert info["url"] == f"http://192.168.24.154:{port}" and info["qr_svg"] == info["urls"][0]["qr_svg"]
    for u in info["urls"]:
        assert u["url"] == f"http://{u['address']}:{port}"
        assert u["pair_url"] == f"{u['url']}/#token={token}"
        assert u["qr_svg"].startswith("<svg") and u["qr_svg"] == network.qr_svg(u["pair_url"])
    assert info["urls"][0]["qr_svg"] != info["urls"][1]["qr_svg"]


def test_net03_typed_address_gets_a_qr(api):
    port, token = api.ctx.port, api.ctx.tokens.token()
    for typed, url in (("10.251.93.75", f"http://10.251.93.75:{port}"), (" my-pc.example:9000 ", "http://my-pc.example:9000"),
                       ("[fe80::1]:8000", "http://[fe80::1]:8000")):
        r = api.get(f"{V1}/qr", params={"address": typed})
        assert r.status_code == 200, (typed, r.text)
        body = r.json()
        assert body["url"] == url and body["pair_url"] == f"{url}/#token={token}" and body["adapter"] == "typed"
        assert body["qr_svg"] == network.qr_svg(body["pair_url"])
    for bad in ("http://x", "a b", "x:0", "x:70000", "x/y", "", "999.1.1.1", "[nope]", "-x.example"):
        r = api.get(f"{V1}/qr", params={"address": bad})
        assert r.status_code == 400 and isinstance(r.json()["detail"], str), bad
    assert api.get(f"{V1}/qr").status_code == 422  # address missing


# ---------------------------------------------------------------- token

def test_auth01_other_devices_need_the_token(api):
    phone, token = remote(api), api.ctx.tokens.token()
    r = phone.get(f"{V1}/books")
    assert r.status_code == 401 and r.json() == {"detail": auth.PAIR_MESSAGE, "code": "not_paired"}
    for path in ("/info", "/drafts", "/jobs", "/qr?address=10.0.0.1"):
        assert phone.get(V1 + path).status_code == 401, path
    assert phone.delete(f"{V1}/books/nope").status_code == 401  # refused before anything else happens
    assert phone.get(f"{V1}/books", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert phone.get(f"{V1}/books", headers={"authorization": f"bearer {token}"}).status_code == 200
    assert phone.get(f"{V1}/books", headers={"Authorization": "Bearer wrong"}).status_code == 401
    d = write_book(api, "paired-0123abcd", "Paired", ["One"])
    url, bearer = f"{V1}/books/{d.name}/files/ch000.m4a", {"Authorization": f"Bearer {token}"}
    assert phone.get(url).status_code == 401
    r = phone.get(url, headers=bearer)
    assert r.status_code == 200 and r.content == AUDIO
    part = phone.get(url, headers={**bearer, "Range": "bytes=0-9"})
    assert part.status_code == 206 and part.content == AUDIO[:10]
    for path in (url, f"{V1}/books", f"{V1}/info"):  # never from the URL, also the right one (D-067)
        assert phone.get(path, params={"token": token}).status_code == 401, path


def test_auth07_a_paired_browser_gets_a_cookie_for_files(api):
    """What <audio>, <img> and download links need: they can't send a header (D-067)."""
    phone, token = remote(api), api.ctx.tokens.token()
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Cookie": f"{auth.COOKIE}={token}"}):
        r = phone.post(f"{V1}/session", headers=headers)
        assert r.status_code == 401 and "set-cookie" not in r.headers, headers
    r = phone.post(f"{V1}/session", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.json() == {"ok": True} and token not in r.text
    name, *attributes = (part.strip().lower() for part in r.headers["set-cookie"].split(";"))
    assert name.startswith(auth.COOKIE + "=")
    assert set(attributes) == {"httponly", "samesite=strict", "path=/api/v1"}  # no Secure: plain HTTP. No expiry

    d = write_book(api, "paired-0123abcd", "Paired", ["One"])  # the client sends the cookie by itself now
    url = f"{V1}/books/{d.name}/files/ch000.m4a"
    assert phone.get(url).content == AUDIO
    assert phone.get(url, headers={"Range": "bytes=0-9"}).content == AUDIO[:10]
    r = phone.get(url, params={"download": 1})
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    assert phone.get(f"{V1}/books/{d.name}/download").content.startswith(b"PK")  # the whole book (D-074)
    assert phone.get(f"{V1}/drafts/nope/std.epub").status_code == 404  # let in, then not found
    assert phone.get(f"{V1}/voices/nope/sample").status_code == 404
    assert phone.get(url, headers={"Authorization": "Bearer wrong"}).status_code == 401  # a header comes first
    api.ctx.tokens.token(new=True)  # --new-token
    assert phone.get(url).status_code == 401


def test_auth08_the_cookie_works_for_nothing_else(api):
    phone, token = remote(api), api.ctx.tokens.token()
    phone.cookies.set(auth.COOKIE, token)
    write_book(api, "paired-0123abcd", "Paired", ["One"])
    refused = [("GET", p) for p in ("/info", "/books", "/books/paired-0123abcd", "/drafts", "/jobs", "/qr?address=x.y",
                                    "/voices/samples", "/books/a/files/b/c", "/books/a/files/", "/x/books/a/files/b", "/books/a/download/b",
                                    "/books/download")]
    refused += [("DELETE", "/books/paired-0123abcd"), ("DELETE", "/books/paired-0123abcd/files/ch000.m4a"),
                ("POST", "/session"), ("POST", "/books/paired-0123abcd/download"), ("PUT", "/drafts/a/std.epub"), ("POST", "/voices/a/sample"), ("POST", "/drafts"),
                ("DELETE", "/voices/samples")]
    for method, path in refused:
        assert phone.request(method, V1 + path).status_code == 401, (method, path)
    assert (api.ctx.paths.library / "paired-0123abcd").is_dir()


def test_auth02_the_pc_itself_and_the_page_need_none(api):
    assert api.get(f"{V1}/books").status_code == 200  # TestClient's own host stands for the PC's browser
    for host in ("127.0.0.1", "::1"):
        assert remote(api, host=host).get(f"{V1}/books", headers={"Host": "localhost:8000"}).status_code == 200, host
    for host in ("localhost:8000", "127.0.0.1:8000", "[::1]:8000"):
        assert remote(api, host="127.0.0.1").get(f"{V1}/books", headers={"Host": host}).status_code == 200, host
    assert api.post(f"{V1}/jobs/nope/cancel", headers={"Origin": "http://localhost:8000"}).status_code == 404
    phone = remote(api)
    assert phone.get("/").status_code == 200 and phone.get("/static/app.js").status_code == 200
    assert phone.get("/openapi.json").status_code == 200  # the contract itself is public


def test_auth05_other_sites_in_the_pcs_browser_are_not_the_pc(api):
    """A web page open in the PC's browser reaches loopback too: by DNS rebinding (its own domain pointed at 127.0.0.1,
    so the Host is foreign) or by a cross-site request (a foreign Origin). Neither gets the PC's free pass."""
    pc = remote(api, host="127.0.0.1")
    r = pc.get(f"{V1}/info", headers={"Host": "evil.example:8000"})
    assert r.status_code == 401 and "token" not in r.text  # /info holds the token in its QR codes
    assert pc.post(f"{V1}/jobs/nope/cancel", headers={"Host": "localhost:8000", "Origin": "http://evil.example"}
                   ).status_code == 401
    assert api.post(f"{V1}/jobs/nope/cancel", headers={"Origin": "null"}).status_code == 401  # a sandboxed page
    token = api.ctx.tokens.token()  # a paired phone's page is cross-origin to nothing: the token still works anywhere
    assert pc.get(f"{V1}/books", headers={"Host": "evil.example", "Authorization": f"Bearer {token}"}).status_code == 200


def test_auth03_token_is_kept_and_can_be_replaced(api):
    tokens = api.ctx.tokens
    first = tokens.token()
    assert len(first) >= 32 and tokens.path.read_text(encoding="utf-8") == first
    assert TokenStore(api.ctx.paths).token() == first  # a server restart
    second = tokens.token(new=True)
    assert second != first and tokens.path.read_text(encoding="utf-8") == second
    phone = remote(api)
    assert phone.get(f"{V1}/books", headers={"Authorization": f"Bearer {first}"}).status_code == 401
    assert phone.get(f"{V1}/books", headers={"Authorization": f"Bearer {second}"}).status_code == 200


def test_auth04_page_sends_the_token(api):
    """The page keeps a token from #token=… and sends it as a header, never in a URL. Before it shows anything, it
    gets the cookie for what the browser loads itself (D-067)."""
    from tests.test_api import STATIC
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "#token=" in js and "Authorization" in js and "history.replaceState" in js
    assert "token=" not in js.replace("#token=", "") and "tok(" not in js
    assert "fetch(`${API}/session`, { method: 'POST' })" in js
    assert "Promise.all([loadStrings(), openSession()]).then(" in js
