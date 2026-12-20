"""Run with python3 server.py to preview the site with local registration."""

import hashlib
import json
import os
import re
import secrets
import sqlite3
from contextlib import closing
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore

ROOT = Path(__file__).resolve().parent
DATA = Path.home() / "Library/Application Support/WarmPawCare"
ROUNDS = 600_000
HASH_SLOTS = BoundedSemaphore(2)


def register(db, phone, password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ROUNDS)
    with closing(sqlite3.connect(db)) as conn, conn:
        cur = conn.execute(
            "INSERT INTO accounts VALUES (?, ?, ?, ?) ON CONFLICT(phone) DO NOTHING",
            (phone, salt, digest, ROUNDS),
        )
        return cur.rowcount == 1


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_head(self):
        path = self.path.partition("?")[0]
        if path not in ("/", "/index.html", "/styles.css", "/register.js") and not re.fullmatch(
            r"/assets/[\w-]+\.(png|jpeg)", path
        ):
            self.send_error(404)
            return
        return super().send_head()

    def reply(self, status, message):
        body = json.dumps({"message": message}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/api/register":
            return self.reply(404, "接口不存在")
        port = self.server.server_port
        hosts = self.headers.get_all("Host", [])
        if (
            len(hosts) != 1
            or hosts[0] not in (f"127.0.0.1:{port}", f"localhost:{port}")
            or self.headers.get_all("Origin") != [f"http://{hosts[0]}"]
        ):
            return self.reply(403, "请从本地预览页注册")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096 or self.headers.get_content_type() != "application/json":
                return self.reply(400, "请求格式错误")
            data = json.loads(self.rfile.read(size))
            phone, password = data["phone"], data["password"]
            if not isinstance(phone, str) or not re.fullmatch(r"1[3-9][0-9]{9}", phone):
                return self.reply(400, "请输入有效的 11 位手机号")
            if not isinstance(password, str) or not 8 <= len(password) <= 128 or not password.strip():
                return self.reply(400, "请输入 8 至 128 位密码，不能全为空格")
            if not HASH_SLOTS.acquire(blocking=False):
                return self.reply(503, "注册繁忙，请稍后再试")
            try:
                created = register(self.server.db, phone, password)
            finally:
                HASH_SLOTS.release()
        except (ValueError, KeyError, TypeError, RecursionError):
            return self.reply(400, "请求格式错误")
        except sqlite3.Error:
            return self.reply(503, "无法保存账号，请稍后再试")
        if not created:
            return self.reply(409, "该手机号已注册，请更换手机号")
        self.reply(201, "注册成功")


def make_server(data, port):
    data.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = data / "accounts.sqlite3"
    db.touch(mode=0o600, exist_ok=True)
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS accounts (
            phone TEXT PRIMARY KEY, salt BLOB NOT NULL,
            pbkdf2_sha256 BLOB NOT NULL, rounds INTEGER NOT NULL
        )""")
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.db = db
    return server


if __name__ == "__main__":
    os.umask(0o077)
    with make_server(DATA, 8080) as server:
        server.serve_forever()
