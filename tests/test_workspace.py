import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault(
    "JWT_SECRET", "local-test-only-key-with-at-least-thirty-two-characters"
)
from fastapi import HTTPException
from fastapi.testclient import TestClient
from backend.app import models
from backend.app.main import app, windows
from backend.app.services import provider, rag
from backend.app.services.auth import hash_password, verify


class Parsing(unittest.TestCase):
    def test_csv(self):
        chunks, stats = rag.parse(
            "sales.csv", Path("samples/monthly-sales.csv").read_bytes()
        )
        self.assertEqual(stats["rows"], 4)
        self.assertEqual(stats["numeric"]["orders"]["mean"], 17)
        self.assertTrue(chunks)

    def test_validation(self):
        for name, raw in [
            ("x.pdf", b"fake"),
            ("x.exe", b"abc"),
            ("x.txt", b""),
            ("x.csv", b"a,b\n1"),
            ("x.txt", b"a" * (rag.MAX_BYTES + 1)),
        ]:
            with self.subTest(name=name), self.assertRaises(HTTPException):
                rag.parse(name, raw)

    def test_chunk_overlap(self):
        chunks, _ = rag.parse("x.txt", " ".join(map(str, range(400))).encode())
        self.assertEqual(
            chunks[0]["text"].split()[-30:], chunks[1]["text"].split()[:30]
        )

    def test_docx(self):
        from docx import Document

        f = io.BytesIO()
        doc = Document()
        doc.add_paragraph("Quarterly review")
        doc.save(f)
        self.assertEqual(
            rag.parse("report.docx", f.getvalue())[0][0]["text"], "Quarterly review"
        )

    def test_password(self):
        first = hash_password("portfolio-example")
        self.assertNotEqual(first, hash_password("portfolio-example"))
        self.assertTrue(verify("portfolio-example", first))
        self.assertFalse(verify("invalid", first))


class API(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = patch.object(models, "DATA", Path(tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        windows.clear()
        self.api = TestClient(app)
        self.api.__enter__()
        self.addCleanup(self.api.__exit__, None, None, None)
        self.h = self.guest()

    def guest(self):
        return {
            "Authorization": "Bearer " + self.api.post("/auth/guest").json()["token"]
        }

    def chat(self, mode="General AI Assistant"):
        return self.api.post("/chats", json={"mode": mode}, headers=self.h).json()["id"]

    def test_account(self):
        body = {"email": "learner@example.org", "password": "sample_password"}
        self.assertEqual(self.api.post("/auth/register", json=body).status_code, 201)
        self.assertEqual(self.api.post("/auth/register", json=body).status_code, 409)
        self.assertIn("token", self.api.post("/auth/login", json=body).json())
        self.assertEqual(
            self.api.post(
                "/auth/login", json={**body, "password": "wrong_password"}
            ).status_code,
            401,
        )

    def test_isolation(self):
        cid = self.chat()
        other = self.guest()
        for method in ["get", "delete", "patch"]:
            kwargs = {"json": {"title": "private"}} if method == "patch" else {}
            self.assertEqual(
                getattr(self.api, method)(
                    f"/chats/{cid}", headers=other, **kwargs
                ).status_code,
                404,
            )
        self.assertEqual(self.api.get("/chats", headers=other).json(), [])

    def test_guest_limits(self):
        cid = self.chat()
        self.chat()
        self.chat()
        self.assertEqual(
            self.api.post("/chats", json={}, headers=self.h).status_code, 403
        )
        self.assertEqual(
            self.api.post(
                f"/chats/{cid}/documents",
                files={"file": ("x.txt", "data")},
                headers=self.h,
            ).status_code,
            403,
        )

    def test_no_evidence(self):
        cid = self.chat("Document Question Answering")
        model = self.api.get("/config").json()["models"][0]
        res = self.api.post(
            f"/chats/{cid}/stream",
            json={"content": "Price?", "model": model},
            headers=self.h,
        )
        self.assertIn("Attach a document", res.text)
        self.assertTrue(json.loads(res.text.splitlines()[-1])["done"])

    def test_turn_lifecycle(self):
        cid = self.chat()
        path = f"/chats/{cid}"
        turn = {
            "content": "Remember rain",
            "model": self.api.get("/config").json()["models"][0],
        }

        async def reply(model, prompt):
            yield "Rain", 5

        with (
            patch.object(provider, "messages", return_value=[]),
            patch.object(provider, "stream", reply),
        ):
            self.api.post(path + "/stream", json=turn, headers=self.h)
            self.api.post(
                path + "/stream", json={**turn, "regenerate": True}, headers=self.h
            )
        data = self.api.get(path, headers=self.h).json()
        self.assertEqual(len(data["messages"]), 2)
        mid = data["messages"][-1]["id"]
        self.assertEqual(
            self.api.put(
                f"/messages/{mid}/feedback", json={"rating": 1}, headers=self.guest()
            ).status_code,
            404,
        )
        self.api.put(f"/messages/{mid}/feedback", json={"rating": 1}, headers=self.h)
        stats = self.api.get("/analytics", headers=self.h).json()
        self.assertEqual(stats["tokens"], 10)
        self.assertEqual(stats["ratings"]["positive"], 100)
        self.assertEqual(len(self.api.get("/chats?q=rain", headers=self.h).json()), 1)
        self.api.delete(path, headers=self.h)
        self.assertEqual(self.api.get(path, headers=self.h).status_code, 404)

    def test_failed_stream_atomic(self):
        cid = self.chat()

        async def interrupted(model, prompt):
            yield "partial", None
            raise RuntimeError("fixture")

        with (
            patch.object(provider, "messages", return_value=[]),
            patch.object(provider, "stream", interrupted),
        ):
            res = self.api.post(
                f"/chats/{cid}/stream",
                headers=self.h,
                json={
                    "content": "Hello",
                    "model": self.api.get("/config").json()["models"][0],
                },
            )
        self.assertIn("error", json.loads(res.text.splitlines()[-1]))
        self.assertEqual(
            self.api.get(f"/chats/{cid}", headers=self.h).json()["messages"], []
        )

    def test_documents_private_and_size_bounded(self):
        headers = {
            "Authorization": "Bearer "
            + self.api.post(
                "/auth/register",
                json={"email": "one@nexa.test", "password": "sample_password"},
            ).json()["token"]
        }
        cid = self.api.post("/chats", headers=headers, json={}).json()["id"]
        path = f"/chats/{cid}/documents"
        with patch.object(rag, "build", return_value=b"controlled-index"):
            self.assertEqual(
                self.api.post(
                    path,
                    headers=headers,
                    files={"file": ("abc.txt", "private passage")},
                ).status_code,
                200,
            )
        self.assertEqual(
            self.api.get(f"/chats/{cid}", headers=headers).json()["documents"][0][
                "name"
            ],
            "abc.txt",
        )
        self.assertEqual(self.api.get(f"/chats/{cid}", headers=self.h).status_code, 404)
        self.assertEqual(
            self.api.post(
                path,
                headers=headers,
                files={"file": ("large.txt", b"x" * (5 * 1024**2))},
            ).status_code,
            413,
        )
