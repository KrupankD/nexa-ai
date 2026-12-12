"""Exercise the entire API pipeline with only the remote model HTTP boundary replaced."""

import json
from contextlib import ExitStack
import httpx
from . import test_workspace as fixtures
from backend.app.services import provider
import unittest
from unittest.mock import patch
from pathlib import Path


class Pipeline(unittest.TestCase):
    setUp = fixtures.API.setUp
    guest = fixtures.API.guest

    def test_pdf_citation_and_followup(self):
        with ExitStack() as stack:
            prompts = []

            def upstream(req):
                body = json.loads(req.content)
                if req.url.path.endswith("embeddings"):
                    vectors = []
                    for passage in body["input"]:
                        cal = any(
                            w in passage.lower()
                            for w in ("calibration", "gauge", "checked")
                        )
                        vectors.append([1, 0] if cal else [0, 1])
                    return httpx.Response(
                        200,
                        json={
                            "data": [
                                {"index": i, "embedding": v}
                                for i, v in enumerate(vectors)
                            ]
                        },
                    )
                prompts.append(body["messages"])
                lines = [
                    {"choices": [{"delta": {"content": "Every Friday [1]."}}]},
                    {"choices": [], "usage": {"total_tokens": 35}},
                ]
                return httpx.Response(
                    200,
                    text="".join("data: " + json.dumps(x) + "\n\n" for x in lines)
                    + "data: [DONE]\n\n",
                )

            stack.enter_context(
                patch.object(
                    provider,
                    "client",
                    lambda: httpx.AsyncClient(
                        transport=httpx.MockTransport(upstream),
                        base_url="http://model/v1/",
                    ),
                )
            )
            auth = self.api.post(
                "/auth/register",
                json={"email": "reader@example.org", "password": "demo_fixture_pwd"},
            ).json()
            headers = {"Authorization": "Bearer " + auth["token"]}
            cid = self.api.post(
                "/chats", headers=headers, json={"mode": "Document Question Answering"}
            ).json()["id"]
            path = f"/chats/{cid}"
            doc = Path("samples/observation-guide.pdf")
            res = self.api.post(
                path + "/documents",
                headers=headers,
                files={"file": (doc.name, doc.read_bytes())},
            )
            self.assertEqual(res.status_code, 200, res.text)
            model = self.api.get("/config").json()["models"][0]
            for q in ["When is the reference gauge checked?", "Who handles that gauge?"]:
                res = self.api.post(
                    path + "/stream",
                    headers=headers,
                    json={"model": model, "content": q},
                )
                self.assertTrue(json.loads(res.text.splitlines()[-1])["done"])
            messages = self.api.get(path, headers=headers).json()["messages"]
            self.assertEqual(messages[1]["sources"][0]["page"], 2)
            self.assertEqual(len(messages), 4)
            self.assertIn("every Friday.", messages[1]["content"])
            self.assertIn("[1] (p. 2)", messages[1]["content"])
            self.assertEqual(len(prompts), 1)
            self.assertEqual(prompts[0][1]["content"], "When is the reference gauge checked?")
            self.assertEqual(prompts[0][2]["role"], "assistant")
