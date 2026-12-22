"""Check the portal cookie boundary through the public HTTPS and WSS endpoints."""

import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import subprocess
from threading import Thread

from playwright.sync_api import sync_playwright
from authentik_browser import sign_in


def check(site, spki, address, password, token):
    from agent_terminal_app.bridge_client import BridgeClient, BridgeConfig

    received = []

    class Application(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            received.append(
                (
                    self.headers.get("Cookie") is None,
                    self.headers.get("Authorization") == "Bearer sample",
                )
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Set-Cookie", "fixture=unexpected; Path=/; Secure")
            self.send_header("Location", "/admin")
            self.end_headers()
            self.wfile.write(b"<p>Test response</p>")

    root = Path(__file__).resolve().parents[3]
    bundle = subprocess.check_output(
        [
            root / "node_modules/.bin/esbuild",
            "packages/frontend-sdk/src/transport/httpBridgeTransport.ts",
            "--bundle",
            "--format=iife",
            "--global-name=SDK",
            "--platform=browser",
        ],
        cwd=root,
        text=True,
    )
    server_id = "portal-" + secrets.token_hex(8)
    args = [f"--ignore-certificate-errors-spki-list={spki}"] if spki else []

    def browser_check():
        with sync_playwright() as pw, pw.chromium.launch(args=args) as browser:
            page = browser.new_page(locale="en-US")
            page.goto(site + "/login")
            sign_in(page, address, password)
            page.wait_for_url(site + "/portal")
            page.get_by_text("Active", exact=True).wait_for()
            cookies = page.context.cookies(site)
            assert any(
                c["name"] == "__Host-cl-admin" and c["httpOnly"] for c in cookies
            )
            page.evaluate(bundle + "\nwindow.bridgeSdk = SDK;")
            result = page.evaluate(
                """async ([token,id]) => {
              const sdk = new window.bridgeSdk.HttpBridgeTransport({bridgeUrl:location.origin,accessTokenProvider: async()=>token});
              await sdk.connect();
              for(let i=0;i<60;i++) {
                if((await sdk.listServers()).some(s=>s.server_id===id)) break;
                await new Promise(resolve=>setTimeout(resolve,500));
              }
              await sdk.authorizeServer(id);
              const headers = {Authorization:'Bearer sample'};
              const first = await sdk.request({path:'/sample',method:'GET',headers});
              const second = await fetch('/bridge/v1/proxy/sample',{credentials:'include',headers:{...headers,
                'X-Crystal-Bridge-Token':sdk.getPairingToken(),'X-Crystal-Bridge-Access-Token':token}});
              const session = await (await fetch('/api/session')).json();
              return [first.data,await second.text(),second.headers.get('content-type'),
                second.headers.get('location'),second.headers.get('content-security-policy')?.includes('sandbox'),session.access];
            }""",
                [token, server_id],
            )
            assert result == ["<p>Test response</p>"] * 2 + [
                "text/plain; charset=utf-8",
                None,
                True,
                "active",
            ]
            assert not any(c["name"] == "fixture" for c in page.context.cookies(site))
            assert received == [(True, True), (True, True)]

    async def exercise(http):
        client = BridgeClient(
            BridgeConfig(
                bridge_url=site.replace("https:", "wss:") + "/ws/websocket",
                server_id=server_id,
                display_name="Portal test",
                computer_name="Local",
                location=None,
                local_http_base=f"http://127.0.0.1:{http.server_port}",
                access_token_provider=lambda: token,
            )
        )
        task = asyncio.create_task(client.run())
        try:
            await asyncio.to_thread(browser_check)
        finally:
            await client.stop()
            await asyncio.wait_for(task, timeout=15)

    with ThreadingHTTPServer(("127.0.0.1", 0), Application) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            asyncio.run(exercise(http))
        finally:
            http.shutdown()
            thread.join()
    print(
        "Portal isolation through browser SDK, authenticated relay and Python server passed",
        flush=True,
    )
