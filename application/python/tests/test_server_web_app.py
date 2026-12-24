"""The Web app that the server serves itself: the ``--web`` flag (task 040)."""

from __future__ import annotations

import http.server
import re
import shutil
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from agent_terminal_app import webapp
from agent_terminal_app.webapp import (
    API_PREFIXES,
    INDEX_NAME,
    MARKER_SCRIPT,
    WEB_BUNDLE_DIR,
    WebBundleError,
    install_web_app,
    loopback_url,
    open_when_ready,
    plan_launch,
    read_index,
    resolve_asset,
)
from test_cli_e2e import (  # the launcher of the command-line tests, reused
    _launch_cli,
    _make_workspace,
    _read_stdout,
    _reserve_port,
    _session_home,  # noqa: F401 - a fixture, brought into this module
    _terminate,
    _wait_for_server,
)
from test_server_cors import _fresh_server_module

ROOT = Path(__file__).resolve().parents[3]
APPLICATION = ROOT / "application" / "python"
PAGE_SOURCE = ROOT / "web" / "crystal-lattice-web" / "src" / "selfConnection.ts"
MARKER_NAME = "__CRYSTAL_LATTICE_SERVED_BY_SERVER__"
LONG_CACHE = "public, max-age=31536000, immutable"

PAGE = (
    '<!doctype html><html><head><title>App</title></head><body><div id="root">'
    '</div><script type="module" src="./assets/app.js"></script></body></html>'
)


@pytest.fixture
def bundle(tmp_path: Path) -> Path:
    """A bundle of the shape the build produces."""
    (tmp_path / "assets").mkdir()
    (tmp_path / INDEX_NAME).write_text(PAGE, encoding="utf-8")
    (tmp_path / "assets" / "app.js").write_text(
        "export const answer = 42;", encoding="utf-8"
    )
    return tmp_path


@pytest.fixture
def served(bundle: Path) -> TestClient:
    """An application with an API, then the Web app installed after it."""
    application = FastAPI()

    @application.get("/api/ping")
    def ping() -> dict[str, bool]:
        return {"ok": True}

    install_web_app(application, bundle)
    return TestClient(application)


# ---------------------------------------------------------------------------
# Serving
# ---------------------------------------------------------------------------


def test_the_start_page_comes_first_in_the_head_and_is_never_cached(
    served: TestClient,
) -> None:
    response = served.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"
    page = response.text
    assert page.startswith("<!doctype html><html><head>" + MARKER_SCRIPT)
    assert page.index(MARKER_SCRIPT) < page.index('<script type="module"')


def test_the_start_page_is_also_reached_by_its_name(
    served: TestClient, bundle: Path
) -> None:
    by_name = served.get("/" + INDEX_NAME)
    assert by_name.status_code == 200
    assert by_name.text == served.get("/").text
    assert by_name.text != (bundle / INDEX_NAME).read_text(encoding="utf-8")


def test_a_file_of_the_bundle_is_served_as_is_and_may_be_cached_long(
    served: TestClient,
) -> None:
    response = served.get("/assets/app.js")
    assert response.status_code == 200
    assert response.text == "export const answer = 42;"
    assert "javascript" in response.headers["content-type"]
    assert response.headers["cache-control"] == LONG_CACHE


def test_the_api_keeps_its_own_paths(served: TestClient) -> None:
    assert served.get("/api/ping").json() == {"ok": True}
    for prefix in API_PREFIXES:
        refused = served.get(f"{prefix}/nothing-here")
        assert refused.status_code == 404, prefix
        assert refused.json() == {"detail": "Not Found"}


def test_a_missing_file_is_not_found_and_any_other_path_is_the_page(
    served: TestClient,
) -> None:
    for name in ("/assets/missing.js", "/assets/missing.woff2"):
        missing = served.get(name)
        assert missing.status_code == 404
        assert "html" not in missing.headers.get("content-type", "")
    elsewhere = served.get("/some/other/place")
    assert elsewhere.status_code == 200
    assert elsewhere.text == served.get("/").text


def test_a_path_that_leaves_the_bundle_is_not_served(
    bundle: Path, tmp_path: Path
) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside.txt"
    outside.write_text("outside", encoding="utf-8")
    assert resolve_asset(bundle, f"../{outside.name}") is None
    assert resolve_asset(bundle, "/etc/hosts") is None
    assert resolve_asset(bundle, "assets") is None
    assert (
        resolve_asset(bundle, "assets/app.js")
        == (bundle / "assets" / "app.js").resolve()
    )


def test_installing_again_adds_no_second_route(bundle: Path) -> None:
    application = FastAPI()
    install_web_app(application, bundle)
    install_web_app(application, bundle)
    catches = [
        route
        for route in application.routes
        if getattr(route, "path", None) == "/{path:path}"
    ]
    assert len(catches) == 1
    assert application.state.web_bundle_dir == bundle


def test_without_the_flag_the_root_is_not_a_page() -> None:
    assert TestClient(FastAPI()).get("/").status_code == 404


def test_a_missing_bundle_is_an_error_that_says_what_to_do(tmp_path: Path) -> None:
    with pytest.raises(WebBundleError, match="web:bundle"):
        install_web_app(FastAPI(), tmp_path / "nowhere")
    (tmp_path / INDEX_NAME).write_text(
        "<html><body>no head</body></html>", encoding="utf-8"
    )
    with pytest.raises(WebBundleError, match="head"):
        install_web_app(FastAPI(), tmp_path)


def test_the_catch_all_is_the_last_route_so_the_api_keeps_answering(
    bundle: Path,
) -> None:
    """A route added after the Web app would come behind the catch-all; the
    flag installs the Web app after the API, as the last step before serving."""
    application = FastAPI()
    application.add_api_route("/api/first", lambda: {"first": True}, methods=["GET"])
    install_web_app(application, bundle)
    assert application.routes[-1].path == "/{path:path}"  # type: ignore[attr-defined]
    with TestClient(application) as client:
        assert client.get("/api/first").json() == {"first": True}
        assert client.get("/").status_code == 200


# ---------------------------------------------------------------------------
# The real application
# ---------------------------------------------------------------------------


def test_the_real_application_serves_the_page_next_to_its_api() -> None:
    module = _fresh_server_module()
    module.enable_web()
    with TestClient(module.app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert MARKER_SCRIPT in page.text
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/none").status_code == 404


def test_the_real_application_does_not_serve_a_page_unless_enabled() -> None:
    module = _fresh_server_module()
    with TestClient(module.app) as client:
        assert client.get("/").status_code == 404


@pytest.mark.parametrize("no_open", [False, True])
def test_the_flag_prints_the_address_and_opens_the_browser_unless_told_not_to(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], no_open: bool
) -> None:
    """The wiring in the command line, with the browser call and the server
    module replaced, so that no browser is opened on the machine that tests."""
    import argparse

    import agent_terminal_app.__main__ as command_line
    import agent_terminal_app.server as server_module

    served: list[str] = []
    opened: list[str] = []
    monkeypatch.setattr(server_module, "enable_web", lambda: served.append("web"))
    monkeypatch.setattr(webapp, "open_when_ready", opened.append)
    parser = argparse.ArgumentParser()

    command_line._start_web_app(
        argparse.Namespace(web=True, no_open=no_open), parser, "0.0.0.0", 8080
    )

    assert served == ["web"]
    assert opened == ([] if no_open else ["http://127.0.0.1:8080/"])
    printed = capsys.readouterr().out
    assert "[crystal-lattice] Web app: http://127.0.0.1:8080/" in printed
    assert ("opening in the browser" in printed) is not no_open


def test_without_the_flag_nothing_is_served_printed_or_opened(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import argparse

    import agent_terminal_app.__main__ as command_line
    import agent_terminal_app.server as server_module

    served: list[str] = []
    monkeypatch.setattr(server_module, "enable_web", lambda: served.append("web"))
    monkeypatch.setattr(webapp, "open_when_ready", lambda url: served.append(url))

    command_line._start_web_app(
        argparse.Namespace(web=False, no_open=False),
        argparse.ArgumentParser(),
        "127.0.0.1",
        8080,
    )

    assert served == []
    assert capsys.readouterr().out == ""


def test_the_command_line_loads_without_the_server_s_dependencies() -> None:
    """A packaged tool answers its layout before the server's dependencies are
    installed, so the command line must not pull them in at its start. The
    helper modules of the cross-origin setting and of this flag load FastAPI
    only when they are used."""
    probe = (
        "import builtins\n"
        "real = builtins.__import__\n"
        "def blocked(name, *args, **kwargs):\n"
        "    if name == 'fastapi' or name.startswith('fastapi.'):\n"
        "        raise ModuleNotFoundError(\"No module named 'fastapi'\")\n"
        "    return real(name, *args, **kwargs)\n"
        "builtins.__import__ = blocked\n"
        "import agent_terminal_app.__main__\n"
        "print('loaded')\n"
    )
    loaded = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, timeout=120
    )
    assert loaded.returncode == 0, loaded.stderr[-2000:]
    assert "loaded" in loaded.stdout


# ---------------------------------------------------------------------------
# The flags
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("host", "port", "url"),
    [
        ("127.0.0.1", 8080, "http://127.0.0.1:8080/"),
        ("0.0.0.0", 8080, "http://127.0.0.1:8080/"),
        ("", 8080, "http://127.0.0.1:8080/"),
        ("::", 8080, "http://[::1]:8080/"),
        ("::1", 8080, "http://[::1]:8080/"),
        ("fe80::1%lo0", 8080, "http://[fe80::1%lo0]:8080/"),
        ("192.168.1.20", 9000, "http://192.168.1.20:9000/"),
    ],
)
def test_the_address_a_browser_opens(host: str, port: int, url: str) -> None:
    assert loopback_url(host, port) == url


def test_the_flags_decide_whether_to_serve_and_to_open() -> None:
    assert plan_launch(False, False, "127.0.0.1", 8080) is None
    assert plan_launch(True, False, "127.0.0.1", 8080) == webapp.Launch(
        "http://127.0.0.1:8080/", open_browser=True
    )
    assert plan_launch(True, True, "0.0.0.0", 8080) == webapp.Launch(
        "http://127.0.0.1:8080/", open_browser=False
    )


def _answer_on(port: int) -> http.server.ThreadingHTTPServer:
    class Answer(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - the name is the base class's
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Answer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_the_browser_opens_once_the_server_answers() -> None:
    port = _reserve_port()
    server = _answer_on(port)
    opened: list[str] = []
    url = f"http://127.0.0.1:{port}/"
    try:
        open_when_ready(url, open_browser=opened.append).join(timeout=10)
    finally:
        server.shutdown()
        server.server_close()
    assert opened == [url]


def test_a_server_that_does_not_answer_is_not_opened() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = int(reserved.getsockname()[1])
    opened: list[str] = []
    url = f"http://127.0.0.1:{port}/"
    open_when_ready(url, timeout=0.3, open_browser=opened.append).join(timeout=10)
    assert opened == []


# ---------------------------------------------------------------------------
# What ships
# ---------------------------------------------------------------------------


def _referenced_files(page: str) -> list[str]:
    return re.findall(r'(?:src|href)="(\./[^"]+)"', page)


def test_the_shipped_bundle_is_complete_and_marked() -> None:
    page = read_index()
    assert page.count(MARKER_SCRIPT) == 1
    files = _referenced_files(page)
    assert files, "the start page references no file"
    for name in files:
        assert (WEB_BUNDLE_DIR / name).is_file(), name
    scripts = list((WEB_BUNDLE_DIR / "assets").glob("index-*.js"))
    assert len(scripts) == 1
    # The page that ships is the one that reads the marker.
    assert MARKER_NAME in scripts[0].read_text(encoding="utf-8")
    assert MARKER_NAME in PAGE_SOURCE.read_text(encoding="utf-8")


def test_the_shipped_page_carries_its_content_policy() -> None:
    # The page keeps the tokens of a bridge account, so nothing else may run in it.
    policies = re.findall(
        r'<meta http-equiv="Content-Security-Policy" content="([^"]*)"', read_index()
    )
    assert len(policies) == 1
    rules = {
        rule.split(" ", 1)[0]: rule.split(" ")[1:] for rule in policies[0].split("; ")
    }
    # Scripts come from this origin alone: nothing inline, nothing of a third party.
    assert rules["default-src"] == ["'self'"]
    assert rules["script-src"] == ["'self'"]
    assert rules["object-src"] == ["'none'"]
    assert rules["base-uri"] == ["'self'"]
    assert rules["form-action"] == ["'self'"]
    # The bridge and its sign-in provider are the person's to choose.
    assert "https:" in rules["connect-src"]
    # Nothing is read from the page's own scripts before the policy is in force.
    assert read_index().index("Content-Security-Policy") < read_index().index(
        '<script type="module"'
    )


@pytest.mark.integration
def test_the_shipped_bundle_is_what_the_build_produces(tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("the Web app is built with Node")
    result = subprocess.run(
        ["node", "scripts/web-bundle.mjs", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout[-2000:] + result.stderr[-2000:]


@pytest.mark.integration
def test_a_wheel_of_the_package_carries_the_bundle(tmp_path: Path) -> None:
    """Built from a clean copy of the sources: the metadata an editable install
    leaves in the source folder lists the files of its time."""
    source = tmp_path / "source"
    source.mkdir()
    shutil.copytree(
        APPLICATION / "agent_terminal_app",
        source / "agent_terminal_app",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copy2(APPLICATION / "pyproject.toml", source / "pyproject.toml")
    wheels = tmp_path / "wheels"
    built = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "wheel",
            str(source),
            "--no-deps",
            "-q",
            "-w",
            str(wheels),
        ],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert built.returncode == 0, built.stderr[-2000:]
    (wheel,) = wheels.glob("*.whl")
    names = zipfile.ZipFile(wheel).namelist()
    prefix = "agent_terminal_app/web/"
    shipped = sorted(name[len(prefix) :] for name in names if name.startswith(prefix))
    tracked = sorted(
        str(path.relative_to(WEB_BUNDLE_DIR)).replace("\\", "/")
        for path in WEB_BUNDLE_DIR.rglob("*")
        if path.is_file()
    )
    assert shipped == tracked
    assert "index.html" in shipped


# ---------------------------------------------------------------------------
# A real server, started with the flag
# ---------------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.usefixtures("_session_home")
def test_a_started_server_serves_the_web_app_from_its_own_origin(
    tmp_path: Path,
) -> None:
    workspace = _make_workspace(tmp_path)
    port = _reserve_port()
    base_url = f"http://127.0.0.1:{port}"
    process, stdout_file = _launch_cli(
        workspace, Path.home(), port, "--web", "--no-open"
    )
    try:
        # A fresh workspace installs its first-run plugins from the package
        # index before the server starts, which can take minutes.
        _wait_for_server(base_url, process, timeout=240)
        with urllib.request.urlopen(f"{base_url}/", timeout=5) as response:
            page = response.read().decode("utf-8")
            assert response.headers["Cache-Control"] == "no-cache"
        assert re.match(
            r"<!doctype html>\s*<html lang=\"en\">\s*<head>" + re.escape(MARKER_SCRIPT),
            page,
        ), page[:200]
        files = _referenced_files(page)
        assert len(files) >= 5, files
        for name in files:
            address = urllib.parse.urljoin(f"{base_url}/", name)
            with urllib.request.urlopen(address, timeout=10) as response:
                content = response.read()
                assert response.status == 200
                assert response.headers["Cache-Control"] == LONG_CACHE
            assert content
            if re.search(r"/index-[^/]+\.js$", name):
                assert MARKER_NAME in content.decode("utf-8")
        with urllib.request.urlopen(f"{base_url}/api/health", timeout=5) as response:
            assert response.status == 200
        with pytest.raises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(f"{base_url}/api/none", timeout=5)
        assert refused.value.code == 404
    finally:
        _terminate(process, timeout=10)

    output = _read_stdout(stdout_file)
    assert f"Web app: {base_url}/" in output, output[-2000:]
    assert "opening in the browser" not in output
