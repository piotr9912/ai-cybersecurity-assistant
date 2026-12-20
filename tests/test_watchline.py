import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import httpx

from watchline.api import app, generate
from watchline.engine import analyze

DEMO = Path("watchline/demo.jsonl").read_text(encoding="utf-8")


def event(n, action, device="dev", account="u", size=0):
    stamp = datetime(2026, 1, 1) + timedelta(seconds=n)
    return json.dumps(
        {
            "id": f"E{n}",
            "timestamp": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "account": account,
            "device": device,
            "action": action,
            "size_kib": size,
        }
    )


def cases(*lines):
    return analyze("\n".join(lines))["cases"]


failures = [event(n, "login_failed") for n in range(3)]


class Engine(unittest.TestCase):
    def test_demo(self):
        r = analyze(DEMO)
        self.assertEqual((r["count"], r["duplicates"], r["accounts"]), (30, 1, 12))
        self.assertEqual(
            [x["rule"] for x in r["cases"]],
            ["ROLE", "SIZE", "AUTH", "CHANGE", "CHANGE"],
        )
        self.assertEqual(len(r["cases"][0]["evidence"]), 6)

    def test_order(self):
        self.assertEqual(analyze(DEMO), analyze("\n".join(reversed(DEMO.splitlines()))))

    def test_account_device(self):
        for e in [
            event(4, "login_success", "other"),
            event(4, "login_success", account="other"),
        ]:
            self.assertEqual(cases(*failures, e), [])

    def test_boundaries(self):
        self.assertFalse(cases(*failures, event(301, "login_success")))
        self.assertEqual(
            cases(*failures, event(300, "login_success"), event(900, "role_granted"))[
                0
            ]["rule"],
            "ROLE",
        )
        self.assertEqual(
            cases(*failures, event(300, "login_success"), event(901, "role_granted"))[
                -1
            ]["rule"],
            "CHANGE",
        )

    def test_session_end(self):
        r = cases(
            *failures,
            event(3, "login_success"),
            event(4, "session_end"),
            event(5, "role_granted"),
        )
        self.assertEqual([c["rule"] for c in r], ["AUTH", "CHANGE"])

    def test_repeated_delivery(self):
        self.assertFalse(cases(*([failures[0]] * 5), event(4, "login_success")))
        with self.assertRaises(ValueError):
            cases(failures[0], event(0, "session_end"))

    def test_neighbors(self):
        history = [event(i, "export", size=10) for i in range(8)]
        self.assertFalse(cases(*history, event(9, "export", size=39)))
        self.assertFalse(cases(*history[:7], event(9, "export", size=500)))
        self.assertFalse(cases(*history, event(9, "export", size=500, account="other")))
        r = cases(*history, event(9, "export", size=40))
        self.assertEqual(r[0]["rule"], "SIZE")
        self.assertEqual(len(r[0]["evidence"]), 4)

    def test_invalid(self):
        for s in [
            "",
            "{}",
            event(0, "export"),
            event(0, "session_end", size=1),
            failures[0].replace("01-01", "02-31"),
            "\n".join(failures * 667),
        ]:
            with self.assertRaises(ValueError):
                analyze(s)


class Web(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_roundtrip(self):
        body = (await self.client.get("/demo")).content
        result = (await self.client.post("/analyze", content=body)).json()
        self.assertEqual(len(result["cases"]), 5)
        self.assertEqual(
            (await self.client.post("/draft/no-such-case", content=body)).status_code,
            404,
        )

    async def test_boundary(self):
        for body, status in [(b"\xff", 422), (b"x" * 1500001, 413)]:
            self.assertEqual(
                (await self.client.post("/analyze", content=body)).status_code, status
            )
        self.assertEqual(
            (
                await self.client.get("/", headers={"Origin": "http://example.org"})
            ).status_code,
            403,
        )

    async def test_model_refs(self):
        case = analyze(DEMO)["cases"][0]
        for refs, expected in [
            (["EV-027"], "Unverified"),
            (["EV-027", "fake"], "Model unavailable"),
            ([], "Model unavailable"),
        ]:

            def reply(req, refs=refs):
                return httpx.Response(
                    200,
                    json={"response": json.dumps({"text": "Draft", "sources": refs})},
                )

            async with httpx.AsyncClient(
                transport=httpx.MockTransport(reply)
            ) as client:
                draft = await generate(case, client)
                self.assertTrue(draft["mode"].startswith(expected))
                self.assertNotIn("fake", draft["sources"])

    async def test_model_failure(self):
        def offline(req):
            raise httpx.ConnectError("Offline")

        async with httpx.AsyncClient(transport=httpx.MockTransport(offline)) as client:
            result = await generate(analyze(DEMO)["cases"][0], client)
            self.assertIn("Template", result["mode"])
