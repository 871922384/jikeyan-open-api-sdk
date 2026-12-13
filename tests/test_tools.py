"""Hosted reference-check tool client and CLI tests (offline mock only)."""

from __future__ import annotations

import io
import json
import os
import sys
import unittest
import uuid
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402

from jikeyan_api import (  # noqa: E402
    JikeyanAPIError,
    JikeyanClient,
    JikeyanToolKeyError,
    __version__,
)
from jikeyan_api.cli import main  # noqa: E402

KEY = "sk-test-tool-key-0001"


class ToolClientTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.api = support.MockAPI().start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.api.stop()

    def setUp(self) -> None:
        self.api.state.reset()
        self.client = JikeyanClient(
            self.api.base_url,
            timeout=2.0,
            tool_api_key=KEY,
            tool_base_url=self.api.base_url,
        )

    # -- quotes -------------------------------------------------------- #
    def test_quote_with_text_sends_bearer_and_json_body(self) -> None:
        payload = self.client.quote_reference_check("Doe J. 2020.\nRoe K. 2021.\n")
        self.assertEqual(payload["quote_id"], "quote_0001")
        last = self.api.state.last
        self.assertEqual(last["method"], "POST")
        self.assertEqual(last["path"], "/api/v1/tools/reference-check/quotes")
        self.assertEqual(last["headers"]["authorization"], f"Bearer {KEY}")
        self.assertEqual(last["headers"]["content-type"], "application/json")
        self.assertEqual(last["body"]["format"], "auto")
        self.assertIn("Doe J. 2020.", last["body"]["text"])
        self.assertNotIn("items", last["body"])

    def test_quote_with_items_and_explicit_format(self) -> None:
        items = [{"title": "A"}, {"title": "B"}]
        payload = self.client.quote_reference_check(items, format="RIS")
        self.assertEqual(payload["total_rows"], 2)
        last = self.api.state.last
        self.assertEqual(last["body"]["format"], "ris")
        self.assertEqual(last["body"]["items"], items)

    def test_quote_rejects_bad_input_before_request(self) -> None:
        with self.assertRaises(ValueError):
            self.client.quote_reference_check("   ")
        with self.assertRaises(ValueError):
            self.client.quote_reference_check([])
        with self.assertRaises(ValueError):
            self.client.quote_reference_check([{"title": "A"}, "row"])
        with self.assertRaises(ValueError):
            self.client.quote_reference_check("text", format="xml")
        with self.assertRaises(ValueError):
            self.client.quote_reference_check(42)  # type: ignore[arg-type]
        self.assertIsNone(self.api.state.last)

    # -- jobs ---------------------------------------------------------- #
    def test_create_job_generates_a_uuid_idempotency_key(self) -> None:
        payload = self.client.create_reference_check_job("quote_0001", 46)
        self.assertEqual(payload["job_id"], "job_0001")
        self.assertEqual(payload["status"], "queued")
        last = self.api.state.last
        self.assertEqual(last["path"], "/api/v1/tools/reference-check/jobs")
        self.assertEqual(last["body"], {"quote_id": "quote_0001", "max_points": 46})
        generated = last["headers"]["idempotency-key"]
        self.assertEqual(str(uuid.UUID(generated)), generated)
        self.assertEqual(last["headers"]["authorization"], f"Bearer {KEY}")

    def test_create_job_forwards_an_explicit_idempotency_key(self) -> None:
        self.client.create_reference_check_job(
            "quote_0001", 10, idempotency_key="retry-42"
        )
        self.assertEqual(self.api.state.last["headers"]["idempotency-key"], "retry-42")

    def test_create_job_rejects_bad_arguments_before_request(self) -> None:
        for args in (("", 10), ("quote_0001", 0), ("quote_0001", "5")):
            with self.assertRaises(ValueError):
                self.client.create_reference_check_job(*args)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            self.client.create_reference_check_job("quote_0001", 5, "has space")
        self.assertIsNone(self.api.state.last)

    def test_create_job_propagates_402_410_and_403(self) -> None:
        for quote_id, status in (("poor", 402), ("expired", 410), ("foreign", 403)):
            with self.assertRaises(JikeyanAPIError) as raised:
                self.client.create_reference_check_job(quote_id, 5)
            self.assertEqual(raised.exception.status, status)

    # -- job reads ----------------------------------------------------- #
    def test_get_job_json_is_free_and_itemised(self) -> None:
        payload = self.client.get_reference_check_job("job_0001")
        self.assertEqual(payload["status"], "completed")
        self.assertEqual(len(payload["items"]), 4)
        self.assertEqual(payload["charged_points"], 2)
        last = self.api.state.last
        self.assertEqual(last["path"], "/api/v1/tools/jobs/job_0001")
        self.assertEqual(last["query"]["format"], ["json"])
        self.assertEqual(last["headers"]["authorization"], f"Bearer {KEY}")

    def test_get_job_csv_returns_raw_text(self) -> None:
        text = self.client.get_reference_check_job("job_0001", output_format="CSV")
        self.assertIsInstance(text, str)
        self.assertTrue(text.startswith("row,status,verdict,charged_points"))
        self.assertIn("conflict_detected", text)
        last = self.api.state.last
        self.assertEqual(last["query"]["format"], ["csv"])
        self.assertIn("csv", last["headers"]["accept"])

    def test_get_job_rejects_bad_arguments_before_request(self) -> None:
        with self.assertRaises(ValueError):
            self.client.get_reference_check_job("")
        with self.assertRaises(ValueError):
            self.client.get_reference_check_job("../secrets")
        with self.assertRaises(ValueError):
            self.client.get_reference_check_job("job_0001", output_format="xml")
        self.assertIsNone(self.api.state.last)

    def test_cross_account_job_read_is_forbidden(self) -> None:
        with self.assertRaises(JikeyanAPIError) as raised:
            self.client.get_reference_check_job("other-account")
        self.assertEqual(raised.exception.status, 403)

    # -- credits ------------------------------------------------------- #
    def test_get_tool_credits(self) -> None:
        payload = self.client.get_tool_credits()
        self.assertEqual(payload["available_points"], 56)
        self.assertEqual(payload["frozen_points"], 46)
        self.assertEqual(len(payload["ledger"]), 2)
        self.assertEqual(self.api.state.last["path"], "/api/v1/tools/credits")

    # -- credentials --------------------------------------------------- #
    def test_missing_key_raises_before_any_request(self) -> None:
        client = JikeyanClient(tool_api_key="", tool_base_url=self.api.base_url)
        for call in (
            lambda: client.get_tool_credits(),
            lambda: client.quote_reference_check("text"),
            lambda: client.create_reference_check_job("quote_0001", 5),
            lambda: client.get_reference_check_job("job_0001"),
        ):
            with self.assertRaises(JikeyanToolKeyError) as raised:
                call()
            self.assertIn("JIKEYAN_TOOL_API_KEY", str(raised.exception))
        self.assertIsNone(self.api.state.last)

    def test_env_key_is_used_when_argument_is_omitted(self) -> None:
        with mock.patch.dict(os.environ, {"JIKEYAN_TOOL_API_KEY": KEY}):
            client = JikeyanClient(tool_api_key=None, tool_base_url=self.api.base_url)
            self.assertTrue(client.has_tool_api_key)
            self.assertEqual(client.get_tool_credits()["available_points"], 56)
        self.assertEqual(self.api.state.last["headers"]["authorization"], f"Bearer {KEY}")

    def test_repr_and_errors_never_echo_the_key(self) -> None:
        self.assertNotIn(KEY, repr(self.client))
        self.assertIn("tool_key_configured=True", repr(self.client))
        self.assertIn("tool_key_configured=False", repr(JikeyanClient(tool_api_key="")))

    def test_key_echoed_by_the_server_is_redacted(self) -> None:
        client = JikeyanClient(
            tool_api_key="revoke-me", tool_base_url=self.api.base_url
        )
        with self.assertRaises(JikeyanAPIError) as raised:
            client.get_tool_credits()
        message = str(raised.exception)
        self.assertIn("invalid tool key", message)
        self.assertNotIn("revoke-me", message)
        self.assertIn("***", message)
        self.assertNotIn("revoke-me", json.dumps(raised.exception.payload))

    def test_tool_connection_error_is_wrapped(self) -> None:
        offline = JikeyanClient(
            tool_api_key=KEY, tool_base_url="http://127.0.0.1:1"
        )
        with self.assertRaises(Exception) as raised:
            offline.get_tool_credits()
        self.assertIn("cannot reach", str(raised.exception))
        self.assertNotIn(KEY, str(raised.exception))

    def test_public_reads_stay_zero_auth(self) -> None:
        client = JikeyanClient(
            self.api.base_url, timeout=2.0, tool_api_key="", tool_base_url=self.api.base_url
        )
        self.assertEqual(client.health()["status"], "ok")
        self.assertNotIn("authorization", self.api.state.last["headers"])

    def test_version_is_bumped(self) -> None:
        self.assertEqual(__version__, "1.4.0")


class ToolCLITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.api = support.MockAPI().start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.api.stop()

    def setUp(self) -> None:
        self.api.state.reset()

    def run_cli(self, *argv: str, key: str | None = KEY) -> tuple[int, str, str]:
        args = ["--base-url", self.api.base_url, "--tool-base-url", self.api.base_url]
        if key is not None:
            args += ["--tool-api-key", key]
        out, err = io.StringIO(), io.StringIO()
        env = {k: v for k, v in os.environ.items() if k != "JIKEYAN_TOOL_API_KEY"}
        with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(out), redirect_stderr(err):
            code = main([*args, *argv])
        return code, out.getvalue(), err.getvalue()

    def test_ref_quote_human_output(self) -> None:
        code, out, err = self.run_cli("ref-quote", "Doe J. 2020.\nRoe K. 2021.")
        self.assertEqual(code, 0, err)
        self.assertIn("quote_id: quote_0001", out)
        self.assertIn("checkable_count:", out)
        self.assertEqual(self.api.state.last["body"]["format"], "auto")

    def test_ref_quote_reads_stdin(self) -> None:
        stdin = io.StringIO("Doe J. 2020.\nRoe K. 2021.\n")
        stdin.isatty = lambda: False  # type: ignore[method-assign]
        out, err = io.StringIO(), io.StringIO()
        env = {k: v for k, v in os.environ.items() if k != "JIKEYAN_TOOL_API_KEY"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch(
            "sys.stdin", stdin
        ), redirect_stdout(out), redirect_stderr(err):
            code = main(
                [
                    "--base-url",
                    self.api.base_url,
                    "--tool-base-url",
                    self.api.base_url,
                    "--tool-api-key",
                    KEY,
                    "ref-quote",
                ]
            )
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("Doe J. 2020.", self.api.state.last["body"]["text"])
        self.assertIn("quote_id", out.getvalue())

    def test_ref_run_requires_confirm_spend(self) -> None:
        code, out, err = self.run_cli(
            "ref-run", "quote_0001", "--max-points", "10"
        )
        self.assertEqual(code, 2)
        self.assertIn("--confirm-spend", err)
        self.assertEqual(out, "")
        self.assertIsNone(self.api.state.last)

    def test_ref_run_confirms_and_prints_job(self) -> None:
        code, out, err = self.run_cli(
            "--json", "ref-run", "quote_0001", "--max-points", "10", "--confirm-spend"
        )
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["job_id"], "job_0001")
        self.assertEqual(self.api.state.last["body"]["max_points"], 10)
        self.assertIn("idempotency-key", self.api.state.last["headers"])

    def test_ref_run_surfaces_insufficient_balance(self) -> None:
        code, out, err = self.run_cli(
            "ref-run", "poor", "--max-points", "10", "--confirm-spend"
        )
        self.assertEqual(code, 1)
        self.assertIn("402", err)
        self.assertEqual(out, "")

    def test_ref_job_json_and_csv(self) -> None:
        code, out, err = self.run_cli("--json", "ref-job", "job_0001")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["status"], "completed")

        code, out, err = self.run_cli("ref-job", "job_0001", "--format", "csv")
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("row,status"))

    def test_ref_credits(self) -> None:
        code, out, err = self.run_cli("ref-credits")
        self.assertEqual(code, 0, err)
        self.assertIn("available_points: 56", out)
        self.assertIn("frozen_points: 46", out)

    def test_missing_key_exits_two_without_leaking(self) -> None:
        code, out, err = self.run_cli("ref-credits", key=None)
        self.assertEqual(code, 2)
        self.assertIn("JIKEYAN_TOOL_API_KEY", err)
        self.assertEqual(out, "")
        self.assertIsNone(self.api.state.last)

    def test_cli_never_echoes_the_key(self) -> None:
        code, out, err = self.run_cli("ref-credits", key="revoke-me")
        self.assertEqual(code, 1)
        self.assertNotIn("revoke-me", err)
        self.assertIn("invalid tool key", err)


if __name__ == "__main__":
    unittest.main()
