"""Lightweight web server & Admin Panel backend for adomax website (zero external dependencies)."""

from __future__ import annotations

import hashlib
import hmac
import http.cookies
import json
import mimetypes
import os
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "site_data.json"
DOWNLOADS_DIR = BASE_DIR / "downloads"


def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def _default_data() -> Dict[str, Any]:
    salt = secrets.token_hex(16)
    return {
        "admin": {
            "salt": salt,
            "password_hash": _hash_password("adomax2026", salt),
            "session_secret": secrets.token_hex(32),
        },
        "stats": {
            "page_views": 0,
            "downloads_count": 0,
        },
        "config": {
            "brand_name": "adomax",
            "version": "1.0",
            "hero_title": "شغّل بيس 2019 بسلاسة على الأجهزة الضعيفة",
            "hero_subtitle": (
                "أداة خفيفة وآمنة لنظام ويندوز تضبط أولوية المعالج وخطة الطاقة "
                "وتعطّل عمليات الخلفية المسببة للتقطيع قبل تشغيل اللعبة — بدون أي تعديل على ملفات PES 2019."
            ),
            "download_url": "/download",
            "external_mirror_url": "",
            "countdown_seconds": 0,
            "ads_enabled": False,
            "ad_top_html": "",
            "ad_middle_html": "",
            "ad_footer_html": "",
        },
    }


def load_site_data() -> Dict[str, Any]:
    if DATA_FILE.exists():
        try:
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    data = _default_data()
    save_site_data(data)
    return data


def save_site_data(data: Dict[str, Any]) -> None:
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class AdomaxHandler(BaseHTTPRequestHandler):
    server_version = "AdomaxWeb/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep console clean

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, file_path: Path, download_name: Optional[str] = None) -> None:
        if not file_path.is_file():
            self.send_error(404, "File not found")
            return
        content = file_path.read_bytes()
        mime, _ = mimetypes.guess_type(str(file_path))
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        self.end_headers()
        self.wfile.write(content)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length) if length > 0 else b""

    def _is_authenticated(self, data: Dict[str, Any]) -> bool:
        cookie_hdr = self.headers.get("Cookie", "")
        if not cookie_hdr:
            return False
        cookie = http.cookies.SimpleCookie()
        cookie.load(cookie_hdr)
        token_morsel = cookie.get("adomax_session")
        if not token_morsel:
            return False
        token = token_morsel.value
        secret = data["admin"]["session_secret"].encode("utf-8")
        expected = hmac.new(secret, b"admin_authenticated", hashlib.sha256).hexdigest()
        return hmac.compare_digest(token, expected)

    def _make_session_cookie(self, data: Dict[str, Any]) -> str:
        secret = data["admin"]["session_secret"].encode("utf-8")
        token = hmac.new(secret, b"admin_authenticated", hashlib.sha256).hexdigest()
        return f"adomax_session={token}; Path=/; HttpOnly; SameSite=Lax"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        data = load_site_data()

        if path == "/" or path == "/index.html":
            data["stats"]["page_views"] += 1
            save_site_data(data)
            self._send_file(BASE_DIR / "index.html")
            return

        if path == "/admin":
            self._send_file(BASE_DIR / "admin.html")
            return

        if path == "/api/public-config":
            cfg = dict(data["config"])
            if not cfg.get("ads_enabled"):
                cfg["ad_top_html"] = ""
                cfg["ad_middle_html"] = ""
                cfg["ad_footer_html"] = ""
            self._send_json(
                200,
                {
                    "config": cfg,
                    "stats": data["stats"],
                },
            )
            return

        if path == "/api/admin/state":
            if not self._is_authenticated(data):
                self._send_json(401, {"error": "غير مصرح. يرجى تسجيل الدخول."})
                return
            self._send_json(
                200,
                {
                    "config": data["config"],
                    "stats": data["stats"],
                },
            )
            return

        if path == "/download":
            data["stats"]["downloads_count"] += 1
            save_site_data(data)
            ext_url = data["config"].get("external_mirror_url", "").strip()
            if ext_url:
                self.send_response(302)
                self.send_header("Location", ext_url)
                self.end_headers()
                return
            zip_file = DOWNLOADS_DIR / "adomax.zip"
            self._send_file(zip_file, download_name="adomax.zip")
            return

        # Static assets inside BASE_DIR
        rel = path.lstrip("/")
        target = (BASE_DIR / rel).resolve()
        if BASE_DIR in target.parents and target.is_file():
            self._send_file(target)
            return

        self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        data = load_site_data()
        raw = self._read_body()

        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            self._send_json(400, {"error": "بيانات JSON غير صالحة"})
            return

        if path == "/api/admin/login":
            password = str(payload.get("password", ""))
            salt = data["admin"]["salt"]
            if hmac.compare_digest(_hash_password(password, salt), data["admin"]["password_hash"]):
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Set-Cookie", self._make_session_cookie(data))
                body = json.dumps({"ok": True}).encode("utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self._send_json(401, {"error": "كلمة المرور غير صحيحة."})
            return

        if path == "/api/admin/logout":
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Set-Cookie", "adomax_session=; Path=/; Max-Age=0")
            body = json.dumps({"ok": True}).encode("utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/admin/save":
            if not self._is_authenticated(data):
                self._send_json(401, {"error": "غير مصرح."})
                return

            cfg = data["config"]
            for key in (
                "brand_name",
                "version",
                "hero_title",
                "hero_subtitle",
                "external_mirror_url",
                "ad_top_html",
                "ad_middle_html",
                "ad_footer_html",
            ):
                if key in payload:
                    cfg[key] = str(payload[key])

            if "ads_enabled" in payload:
                cfg["ads_enabled"] = bool(payload["ads_enabled"])
            if "countdown_seconds" in payload:
                try:
                    secs = int(payload["countdown_seconds"])
                    cfg["countdown_seconds"] = max(0, min(30, secs))
                except (TypeError, ValueError):
                    pass

            new_password = str(payload.get("new_password", "")).strip()
            if new_password:
                new_salt = secrets.token_hex(16)
                data["admin"]["salt"] = new_salt
                data["admin"]["password_hash"] = _hash_password(new_password, new_salt)
                data["admin"]["session_secret"] = secrets.token_hex(32)

            save_site_data(data)
            self._send_json(200, {"ok": True, "config": cfg})
            return

        self.send_error(404, "Not Found")


def run_server(host: str = "0.0.0.0", port: int = 8080) -> None:
    load_site_data()
    server = ThreadingHTTPServer((host, port), AdomaxHandler)
    print(f"adomax website running at http://localhost:{port}")
    print(f"Admin dashboard: http://localhost:{port}/admin")
    server.serve_forever()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    run_server(port=port)
