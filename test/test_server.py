import json
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from server import make_server


class RegistrationTest(unittest.TestCase):
    def setUp(self):
        data = TemporaryDirectory()
        self.addCleanup(data.cleanup)
        server = make_server(Path(data.name), 0)
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        self.port = server.server_port
        self.ip = f"127.0.0.1:{self.port}"
        self.local = f"localhost:{self.port}"
        thread = Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

    def post(self, hosts, origins, phone="13800000001"):
        body = json.dumps(dict(phone=phone, password="test-password"))
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.putrequest("POST", "/api/register", skip_host=True)
            for host in hosts:
                conn.putheader("Host", host)
            for origin in origins:
                conn.putheader("Origin", origin)
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", str(len(body)))
            conn.endheaders(body.encode())
            with conn.getresponse() as response:
                response.read()
                return response.status
        finally:
            conn.close()

    def test_registration_and_duplicate_across_aliases(self):
        self.assertEqual(self.post([self.ip], ["http://" + self.ip]), 201)
        self.assertEqual(self.post([self.local], ["http://" + self.local]), 409)
        self.assertEqual(self.post([self.local], ["http://" + self.local], "13800000002"), 201)

    def test_forbidden_sources(self):
        ip, local = self.ip, self.local
        other = f"example.org:{self.port}"
        wrong = f"localhost:{self.port + 1}"
        for hosts, origins in [
            ([], ["http://" + ip]), ([local], []),
            ([ip], ["http://" + local]), ([local], ["http://" + ip]),
            ([other], ["http://" + other]), ([local], ["http://" + other]),
            ([wrong], ["http://" + wrong]), ([local], ["http://" + wrong]),
            ([ip], ["https://" + ip]), ([local], ["null"]),
            ([ip, ip], ["http://" + ip]), ([ip], ["http://" + ip] * 2),
        ]:
            with self.subTest(hosts=hosts, origins=origins):
                self.assertEqual(self.post(hosts, origins), 403)
