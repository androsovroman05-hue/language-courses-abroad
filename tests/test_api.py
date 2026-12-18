"""Интеграционные проверки реального HTTP-сервера с изолированной базой SQLite."""

import csv
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlencode

from portal import catalog, database
from portal.server import create_server


class Client:
    def __init__(self, port):
        self.port = port
        self.cookie = ""

    def call(self, method, path, data=None, headers=None):
        h = {"Cookie": self.cookie, "Content-Type": "application/json", **(headers or {})}
        body = (
            json.dumps(data).encode() if data is not None and not isinstance(data, bytes) else data
        )
        conn = HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=body, headers=h)
            response = conn.getresponse()
            cookie = response.getheader("Set-Cookie")
            if cookie:
                self.cookie = cookie.split(";")[0]
            raw = response.read()
            value = (
                json.loads(raw)
                if response.getheader("Content-Type", "").startswith("application/json")
                else raw
            )
            return response.status, value
        finally:
            conn.close()


class ServerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite3"
        self.server = create_server(
            self.path, port=0, demo=self._testMethodName != "test_empty_setup"
        )
        self.addCleanup(self.server.server_close)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)
        self.client = Client(self.server.server_port)
        if self._testMethodName != "test_empty_setup":
            self.as_demo("student")

    def request(self, method, path, data=None, status=200, client=None, headers=None):
        actual, body = (client or self.client).call(method, "/api/" + path, data, headers)
        self.assertEqual(status, actual, (method, path, body))
        return body

    def as_demo(self, role):
        return self.request("POST", "demo", {"role": role})["user"]

    def another(self, name="Андрей"):
        c = Client(self.server.server_port)
        self.request(
            "POST",
            "register",
            dict(name=name, email="guest@example.test", password="demo-12345"),
            201,
            client=c,
        )
        return c

    def course(self, cid=2):
        return self.request("GET", f"courses/{cid}")

    def reserve(self, cid=2, n=1, seq=0, status=201, client=None, **extra):
        c = self.course(cid)
        payload = dict(group_id=c["groups"][seq]["id"], seats=n, version=c["version"])
        return self.request("POST", "bookings", {**payload, **extra}, status, client)

    def update(self, bid, action, code=200, comment=""):
        return self.request("PATCH", f"bookings/{bid}", dict(status=action, comment=comment), code)

    def program(self, days=80, capacity=2):
        return dict(
            title="Тест",
            school="Тестовая школа",
            location="rome",
            language="Итальянский",
            description="Занятия с преподавателем.",
            weeks=2,
            lessons=20,
            level="A1",
            price=400,
            groups=[
                dict(start=(catalog.today() + timedelta(days=days)).isoformat(), capacity=capacity)
            ],
        )

    def test_server_and_assets(self):
        self.assertEqual(self.request("GET", "health"), {"status": "ok", "database": "sqlite"})
        self.assertIn(b"LinguaPort", self.client.call("GET", "/")[1])
        for city in (*catalog.LOCATIONS, "coast"):
            self.assertTrue(
                self.client.call("GET", "/photos/" + city + ".jpg")[1].startswith(b"\xff\xd8")
            )
        self.assertEqual(self.client.call("GET", "/../app.py")[0], 404)

    def test_init_once(self):
        self.reserve()
        database.initialize(self.path)
        self.assertEqual(len(self.request("GET", "courses")["courses"]), 12)
        self.assertEqual(len(self.request("GET", "bookings")["bookings"]), 1)

    def test_empty_setup(self):
        self.assertTrue(self.request("GET", "session")["setup"])
        self.request("POST", "demo", {"role": "manager"}, 403)
        body = dict(name="Администратор", email="admin@example.test", password="only-test")
        self.assertEqual(self.request("POST", "register", body, 201)["user"]["role"], "manager")
        self.assertFalse(self.request("GET", "courses")["courses"])
        self.request("POST", "courses", self.program(), 201)
        self.request(
            "POST", "register", {**body, "role": "manager", "email": "next@example.test"}, 403
        )
        self.assertEqual(
            self.request("GET", "session", client=self.another())["user"]["role"], "student"
        )

    def test_session_and_login(self):
        c = self.another()
        self.request("POST", "logout", {}, client=c)
        self.request("GET", "bookings", status=401, client=c)
        body = dict(email="guest@example.test", password="bad-password")
        self.request("POST", "login", body, 401, c)
        self.request("POST", "login", {**body, "password": "demo-12345"}, 200, c)
        self.assertIsNotNone(self.request("GET", "session", client=c)["user"])
        self.request("POST", "register", {**body, "name": "Вася"}, 409, c)

    def test_search(self):
        q = urlencode(
            dict(q="бАрСеЛоНа", language="Испанский", level="A2", price=540, weeks=2, seats=2)
        )
        found = self.request("GET", "courses?" + q)["courses"]
        self.assertEqual([x["id"] for x in found], [2])
        self.assertFalse(self.request("GET", "courses?" + q.replace("540", "539"))["courses"])

    def test_filters_apply_to_same_group(self):
        g1, g2 = self.course()["groups"]
        for g, goal in [(g1, []), (g2, [2])]:
            q = urlencode(dict(q="barcelona", month=g["start"][:7], seats=4))
            self.assertEqual(
                [x["id"] for x in self.request("GET", "courses?" + q)["courses"]], goal
            )

    def test_sort(self):
        for name in ("weeks", "price", "date"):
            rows = self.request("GET", "courses?sort=" + name)["courses"]
            numbers = [c["next"]["start"] if name == "date" else c[name] for c in rows]
            self.assertEqual(numbers, sorted(numbers))

    def test_favorites_are_private(self):
        self.request("PUT", "courses/1/favorite")
        self.request("PUT", "courses/1/favorite")
        self.assertEqual(len(self.request("GET", "courses?favorite=1")["courses"]), 1)
        self.assertFalse(
            self.request("GET", "courses?favorite=1", client=self.another())["courses"]
        )
        self.request("DELETE", "courses/1/favorite")
        self.assertEqual(self.request("GET", "courses")["favorites"], [])

    def test_roles(self):
        self.request("POST", "courses", self.program(), 403)
        self.request("PATCH", "courses/2", {"version": 1, "price": 1}, 403)
        self.request("DELETE", "courses/2", {"version": 1, "confirm": True}, 403)
        self.as_demo("manager")
        self.reserve(status=403)
        self.request("PUT", "courses/1/favorite", status=403)

    def test_booking_lifecycle(self):
        b = self.reserve(n=2, note="Два места")
        self.assertEqual((b["total"], b["status"]), (1080, "pending"))
        self.assertEqual(self.course()["groups"][0]["free"], 1)
        self.as_demo("manager")
        self.update(b["id"], "confirmed")
        self.assertEqual(self.course()["groups"][0]["free"], 1)
        self.as_demo("student")
        info = self.update(b["id"], "cancelled")
        self.assertEqual(
            [e["status"] for e in info["history"]], ["pending", "confirmed", "cancelled"]
        )
        self.assertEqual(self.course()["groups"][0]["free"], 3)
        self.update(b["id"], "cancelled", 409)
        self.reserve()

    def test_decline(self):
        b = self.reserve()
        self.as_demo("manager")
        self.update(b["id"], "declined", 422)
        self.update(b["id"], "declined", comment="Группа закрыта")
        self.assertEqual(self.course()["groups"][0]["free"], 3)
        self.update(b["id"], "confirmed", 409)

    def test_permissions_for_decisions(self):
        b = self.reserve()
        self.update(b["id"], "confirmed", 403)
        self.update(b["id"], "declined", 403)
        self.as_demo("manager")
        self.update(b["id"], "cancelled", 403)

    def test_private_bookings(self):
        b = self.reserve()
        other = self.another()
        self.request("GET", f"bookings/{b['id']}", status=404, client=other)
        self.request("PATCH", f"bookings/{b['id']}", {"status": "cancelled"}, 404, other)
        self.assertFalse(self.request("GET", "bookings", client=other)["bookings"])
        self.assertNotIn(b["code"].encode(), self.request("GET", "bookings.csv", client=other))

    def test_no_client_price(self):
        self.reserve(status=422, total=1)
        self.reserve(status=422, user_id=999)
        self.reserve(status=409, version=99)
        self.assertEqual(self.course()["groups"][0]["free"], 3)

    def test_seat_limits(self):
        for count in (True, 0, -1, "1", 5, 1.5):
            self.reserve(n=count, status=422)
        self.reserve(n=4, status=409)
        self.reserve(n=3)
        self.assertEqual(self.course()["groups"][0]["free"], 0)

    def test_duplicate_and_overlap(self):
        self.reserve()
        self.reserve(status=409)
        self.reserve(cid=1, status=409)
        self.reserve(cid=1, seq=1)

    def test_neighboring_dates(self):
        self.as_demo("manager")
        ids = [
            self.request("POST", "courses", self.program(days), 201)["id"]
            for days in (100, 113, 114)
        ]
        self.as_demo("student")
        self.reserve(ids[0])
        self.reserve(ids[1], status=409)
        self.reserve(ids[2])

    def test_last_seat_race(self):
        # Оба студента запрашивают последнее место одной группы почти одновременно.
        clients = [self.client, self.another()]
        course = self.course(8)
        payload = {"group_id": course["groups"][0]["id"], "version": course["version"], "seats": 1}
        ready = threading.Barrier(2)

        def book(c):
            ready.wait(timeout=5)
            return c.call("POST", "/api/bookings", payload)[0]

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(book, clients)), [201, 409])
        self.assertEqual(self.course(8)["groups"][0]["free"], 0)

    def test_course_versions(self):
        self.as_demo("manager")
        original = self.request("POST", "courses", self.program(), 201)
        path = "courses/" + str(original["id"])
        changed = self.request("PATCH", path, {"price": 550, "version": 1})
        self.assertEqual(changed["version"], 2)
        self.request("PATCH", path, {"price": 580, "version": 1}, 409)
        self.request("DELETE", path, {"version": 2, "confirm": True}, 409)
        self.request("PATCH", path, {"version": 2, "archived": True})
        self.request("DELETE", path, {"version": 3, "confirm": True})
        self.request("GET", path, status=404)

    def test_groups_and_archive(self):
        b = self.reserve()
        self.as_demo("manager")
        self.request("PATCH", "courses/2", dict(version=1, archived=True), 409)
        self.request("PATCH", "courses/2", dict(version=1, price=1), 409)
        extra = self.program(160)["groups"][0]
        self.assertEqual(
            len(self.request("PATCH", "courses/2", dict(version=1, add_group=extra))["groups"]), 3
        )
        self.update(b["id"], "declined", comment="Нет мест")
        self.request("PATCH", "courses/2", dict(version=2, archived=True))
        self.as_demo("student")
        self.request("GET", "courses/2", status=404)
        self.reserve(status=409, group_id=3, version=3, cid=1)
        self.as_demo("manager")
        self.request("PATCH", "courses/2", dict(version=3, archived=False))

    def test_invalid_courses_roll_back(self):
        self.as_demo("manager")
        for d in (0, -1):
            self.request("POST", "courses", self.program(d), 422)
        for k, v in [("price", 0), ("level", "D1"), ("weeks", 53), ("school", ""), ("groups", [])]:
            self.request("POST", "courses", {**self.program(), k: v}, 422)
        self.assertEqual(len(self.request("GET", "courses")["courses"]), 12)

    def test_csv(self):
        other = self.another("=2+2")
        b = self.reserve(client=other)
        csvdata = self.request("GET", "bookings.csv", client=other).decode("utf-8-sig")
        rows = list(csv.reader(csvdata.splitlines(), delimiter=";"))
        self.assertEqual(rows[1][0], b["code"])
        self.assertEqual(rows[1][1], "'=2+2")

    def test_invalid_requests(self):
        self.request("GET", "courses?seats=0", status=422)
        self.request("GET", "courses?month=2026-99", status=422)
        self.request("POST", "bookings", b'{"seats":', 400)
        self.request("POST", "bookings", b"[]", 400)
        self.request("POST", "bookings", b"x", 415, headers={"Content-Type": "text/plain"})
        self.request("POST", "bookings", b"a" * 65537, 413)
        self.request("GET", "health", status=403, headers={"Origin": "https://example.test"})
        self.request("GET", "not-a-route", status=404)
