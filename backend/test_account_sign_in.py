"""Isolated integration checks for password sessions and the social callback boundary."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx

temp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL="sqlite:///" + str(Path(temp.name) / "accounts.sqlite"),
    RELAY_RUNTIME=temp.name,
    RELAY_DEMO_MODE="0",
)
from workspace_api import app
from case_database import initialize, engine
from account_authentication import Account, Session
from sqlalchemy import select


class AccountChecks(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        initialize()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://127.0.0.1:8000",
            headers={"X-Relay-Request": "workspace"},
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_email_session(self):
        form = {
            "name": "Test User",
            "email": "person@example.org",
            "password": "Sunrise workspace 906!",
        }
        self.assertEqual((await self.client.get("/api/cases")).status_code, 401)
        signed = await self.client.post("/api/auth/signup", json=form)
        self.assertEqual(signed.status_code, 201, signed.text)
        self.assertEqual(signed.json()["role"], "Requester")
        self.assertIn("HttpOnly", signed.headers["set-cookie"])
        self.assertEqual((await self.client.get("/api/cases")).status_code, 200)
        self.assertEqual(
            (await self.client.get("/api/session")).json()["account"]["name"],
            form["name"],
        )
        self.assertEqual(
            (await self.client.post("/api/auth/signup", json=form)).status_code, 409
        )
        await self.client.post("/api/auth/signout", json={})
        self.assertEqual((await self.client.get("/api/cases")).status_code, 401)
        self.assertEqual(
            (
                await self.client.post(
                    "/api/auth/signin", json={**form, "password": "wrong"}
                )
            ).status_code,
            401,
        )
        self.assertEqual(
            (await self.client.post("/api/auth/signin", json=form)).status_code, 200
        )
        with Session() as db:
            self.assertTrue(
                db.scalar(
                    select(Account).filter_by(email=form["email"])
                ).password_hash.startswith("$argon2id$")
            )

    async def test_provider_session_and_repeat_login(self):
        for provider in ("google", "github", "linkedin"):
            with (
                self.subTest(provider=provider),
                patch(
                    "account_authentication.configuration",
                    return_value=("test", "test"),
                ),
                patch(
                    "account_authentication.read_identity",
                    return_value=("123", "Demo Member", provider + "@example.org"),
                ),
            ):
                for _ in range(2):
                    callback = await self.client.get(
                        "/api/auth/" + provider + "/callback"
                    )
                    self.assertEqual(callback.status_code, 303)
                    self.assertEqual(
                        (await self.client.get("/api/session")).json()["account"][
                            "email"
                        ],
                        provider + "@example.org",
                    )
                    await self.client.post("/api/auth/signout", json={})


def tearDownModule():
    engine.dispose()
    temp.cleanup()


if __name__ == "__main__":
    unittest.main()
