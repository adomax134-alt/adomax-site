"""Integration tests for adomax web server, download tracking, and Admin API."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from http.server import ThreadingHTTPServer

import server


class TestAdomaxWebsite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if server.DATA_FILE.exists():
            server.DATA_FILE.unlink()
        server.load_site_data()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.AdomaxHandler)
        cls.port = cls.httpd.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        if server.DATA_FILE.exists():
            server.DATA_FILE.unlink()

    def test_public_pages_and_download_counter(self) -> None:
        with urllib.request.urlopen(f"{self.base_url}/") as resp:
            self.assertEqual(resp.status, 200)
            html = resp.read().decode("utf-8")
            self.assertIn("adomax", html)

        with urllib.request.urlopen(f"{self.base_url}/download") as resp:
            self.assertEqual(resp.status, 200)
            zip_bytes = resp.read()
            self.assertTrue(zip_bytes.startswith(b"PK"))

        with urllib.request.urlopen(f"{self.base_url}/api/public-config") as resp:
            data = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(data["stats"]["page_views"], 1)
            self.assertEqual(data["stats"]["downloads_count"], 1)

    def test_admin_auth_and_save_ad_slots(self) -> None:
        # Unauthenticated request must fail with 401
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(f"{self.base_url}/api/admin/state")
        self.assertEqual(ctx.exception.code, 401)

        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        login_req = urllib.request.Request(
            f"{self.base_url}/api/admin/login",
            data=json.dumps({"password": "adomax2026"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(login_req) as resp:
            self.assertEqual(resp.status, 200)

        save_req = urllib.request.Request(
            f"{self.base_url}/api/admin/save",
            data=json.dumps({
                "ads_enabled": True,
                "ad_top_html": "<div>Ad Banner</div>",
                "countdown_seconds": 5,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(save_req) as resp:
            self.assertEqual(resp.status, 200)

        with urllib.request.urlopen(f"{self.base_url}/api/public-config") as resp:
            pub = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(pub["config"]["ads_enabled"])
            self.assertEqual(pub["config"]["ad_top_html"], "<div>Ad Banner</div>")
            self.assertEqual(pub["config"]["countdown_seconds"], 5)


if __name__ == "__main__":
    unittest.main()
