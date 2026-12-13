"""Hosted manuscript-review client and CLI tests (offline mock only)."""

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
)
from jikeyan_api.cli import main  # noqa: E402

KEY = "sk-test-tool-key-0001"
TEXT = "Introduction. Methods. Results."


class ManuscriptClientTest(unittest.TestCase):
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
    def test_quote_text_sends_bearer_and_body(self) -> None:
        payload = self.client.quote_manuscript_review(
            TEXT,
            ["clarity", "consistency"],
            private_upload_consent=True,
            study_type="rct",
            reporting_standard="CONSORT",
        )
        self.assertEqual(payload["quote_id"], "msquote_0001")
        last = self.api.state.last
        self.assertEqual(last["method"], "POST")
        self.assertEqual(last["path"], "/api/v1/tools/manuscript-review/quotes")
        self.assertEqual(last["headers"]["authorization"], f"Bearer {KEY}")
        self.assertEqual(last["headers"]["content-type"], "application/json")
        self.assertEqual(last["body"]["text"], TEXT)
        self.assertEqual(last["body"]["services"], ["clarity", "consistency"])
        self.assertTrue(last["body"]["private_upload_consent"])
        self.assertEqual(last["body"]["study_type"], "rct")
        self.assertEqual(last["body"]["reporting_standard"], "CONSORT")
        self.assertNotIn("blocks", last["body"])

    def test_quote_blocks_and_optional_fields_omitted(self) -> None:
        blocks = [
            {"kind": "intro", "text": "Alpha"},
            {"kind": "methods", "text": "Beta"},
        ]
        payload = self.client.quote_manuscript_review(blocks, ["clarity"])
        self.assertEqual(payload["total_blocks"], 2)
        last = self.api.state.last
        self.assertEqual(last["body"]["blocks"], blocks)
        self.assertFalse(last["body"]["private_upload_consent"])
        self.assertNotIn("text", last["body"])
        self.assertNotIn("study_type", last["body"])
        self.assertNotIn("reporting_standard", last["body"])

    def test_quote_rejects_bad_input_before_request(self) -> None:
        cases = (
            lambda: self.client.quote_manuscript_review("   ", ["clarity"]),
            lambda: self.client.quote_manuscript_review([], ["clarity"]),
            lambda: self.client.quote_manuscript_review(
                [{"text": "A"}, "row"], ["clarity"]
            ),
            lambda: self.client.quote_manuscript_review(TEXT, []),
            lambda: self.client.quote_manuscript_review(TEXT, "clarity"),
            lambda: self.client.quote_manuscript_review(TEXT, ["bad service"]),
            lambda: self.client.quote_manuscript_review(
                TEXT, ["clarity"], study_type="x" * 121
            ),
            lambda: self.client.quote_manuscript_review(42, ["clarity"]),
        )
        for call in cases:
            with self.assertRaises(ValueError):
                call()
        self.assertIsNone(self.api.state.last)

    # -- jobs ---------------------------------------------------------- #
    def test_create_job_requires_explicit_confirmation(self) -> None:
        with self.assertRaises(ValueError) as raised:
            self.client.create_manuscript_review_job("msquote_0001", 5)
        self.assertIn("confirm_spend", str(raised.exception))
        self.assertIsNone(self.api.state.last)
        with self.assertRaises(ValueError):
            self.client.create_manuscript_review_job(
                "msquote_0001", 5, confirm_spend=1  # type: ignore[arg-type]
            )
        self.assertIsNone(self.api.state.last)

    def test_create_job_generates_a_uuid_and_forwards_explicit_key(self) -> None:
        payload = self.client.create_manuscript_review_job(
            "msquote_0001", 7, confirm_spend=True
        )
        self.assertEqual(payload["job_id"], "msjob_0001")
        self.assertEqual(payload["status"], "queued")
        last = self.api.state.last
        self.assertEqual(last["path"], "/api/v1/tools/manuscript-review/jobs")
        self.assertEqual(last["body"], {"quote_id": "msquote_0001", "max_points": 7})
        generated = last["headers"]["idempotency-key"]
        self.assertEqual(str(uuid.UUID(generated)), generated)

        self.client.create_manuscript_review_job(
            "msquote_0001", 7, confirm_spend=True, idempotency_key="retry-7"
        )
        self.assertEqual(
            self.api.state.last["headers"]["idempotency-key"], "retry-7"
        )

    def test_create_job_rejects_bad_arguments_before_request(self) -> None:
        for args in (("", 7), ("msquote_0001", 0), ("msquote_0001", "7")):
            with self.assertRaises(ValueError):
                self.client.create_manuscript_review_job(
                    *args, confirm_spend=True  # type: ignore[arg-type]
                )
        with self.assertRaises(ValueError):
            self.client.create_manuscript_review_job(
                "msquote_0001", 7, confirm_spend=True, idempotency_key="has space"
            )
        self.assertIsNone(self.api.state.last)

    def test_create_job_propagates_402_and_410(self) -> None:
        for quote_id, status in (("poor", 402), ("expired", 410)):
            with self.assertRaises(JikeyanAPIError) as raised:
                self.client.create_manuscript_review_job(
                    quote_id, 5, confirm_spend=True
                )
            self.assertEqual(raised.exception.status, status)

    # -- recheck ------------------------------------------------------- #
    def test_recheck_requires_explicit_confirmation(self) -> None:
        with self.assertRaises(ValueError) as raised:
            self.client.recheck_manuscript_review("msjob_0001", TEXT)
        self.assertIn("confirm_spend", str(raised.exception))
        self.assertIsNone(self.api.state.last)

    def test_recheck_sends_parent_and_revised_text(self) -> None:
        payload = self.client.recheck_manuscript_review(
            "msjob_0001", TEXT, confirm_spend=True
        )
        self.assertEqual(payload["job_id"], "msjob_0002")
        self.assertEqual(payload["parent_job_id"], "msjob_0001")
        last = self.api.state.last
        self.assertEqual(last["path"], "/api/v1/tools/manuscript-review/recheck")
        self.assertEqual(last["body"], {"text": TEXT, "parent_job_id": "msjob_0001"})
        self.assertNotIn("idempotency-key", last["headers"])

    def test_recheck_rejects_bad_input_before_request(self) -> None:
        with self.assertRaises(ValueError):
            self.client.recheck_manuscript_review("", TEXT, confirm_spend=True)
        with self.assertRaises(ValueError):
            self.client.recheck_manuscript_review(
                "msjob_0001", "   ", confirm_spend=True
            )
        self.assertIsNone(self.api.state.last)

    def test_recheck_propagates_404(self) -> None:
        with self.assertRaises(JikeyanAPIError) as raised:
            self.client.recheck_manuscript_review(
                "missing", TEXT, confirm_spend=True
            )
        self.assertEqual(raised.exception.status, 404)

    # -- delete -------------------------------------------------------- #
    def test_delete_artifact(self) -> None:
        payload = self.client.delete_manuscript_artifact("art_0001")
        self.assertEqual(payload["artifact_id"], "art_0001")
        self.assertTrue(payload["deleted"])
        last = self.api.state.last
        self.assertEqual(last["method"], "DELETE")
        self.assertEqual(
            last["path"], "/api/v1/tools/manuscript-review/artifacts/art_0001"
        )
        self.assertEqual(last["headers"]["authorization"], f"Bearer {KEY}")

    def test_delete_rejects_bad_identifiers_before_request(self) -> None:
        for value in ("", "../secrets", "bad id"):
            with self.assertRaises(ValueError):
                self.client.delete_manuscript_artifact(value)
        self.assertIsNone(self.api.state.last)

    def test_delete_missing_artifact_propagates_404(self) -> None:
        with self.assertRaises(JikeyanAPIError) as raised:
            self.client.delete_manuscript_artifact("missing")
        self.assertEqual(raised.exception.status, 404)

    # -- credentials and redaction ------------------------------------- #
    def test_missing_key_raises_before_any_request(self) -> None:
        client = JikeyanClient(tool_api_key="", tool_base_url=self.api.base_url)
        for call in (
            lambda: client.quote_manuscript_review(TEXT, ["clarity"]),
            lambda: client.create_manuscript_review_job(
                "msquote_0001", 5, confirm_spend=True
            ),
            lambda: client.recheck_manuscript_review(
                "msjob_0001", TEXT, confirm_spend=True
            ),
            lambda: client.delete_manuscript_artifact("art_0001"),
        ):
            with self.assertRaises(JikeyanToolKeyError) as raised:
                call()
            self.assertIn("JIKEYAN_TOOL_API_KEY", str(raised.exception))
        self.assertIsNone(self.api.state.last)

    def test_server_error_never_echoes_the_manuscript(self) -> None:
        with self.assertRaises(JikeyanAPIError) as raised:
            self.client.quote_manuscript_review(
                "echo-me confidential manuscript body", ["clarity"]
            )
        message = str(raised.exception)
        self.assertIn("422", message)
        self.assertIn("***", message)
        self.assertNotIn("echo-me", message)
        self.assertNotIn("confidential manuscript body", message)
        self.assertNotIn("echo-me", json.dumps(raised.exception.payload))

    def test_block_echo_is_redacted(self) -> None:
        with self.assertRaises(JikeyanAPIError) as raised:
            self.client.quote_manuscript_review(
                [{"kind": "body", "text": "echo-me block text"}], ["clarity"]
            )
        message = str(raised.exception)
        self.assertNotIn("echo-me block text", message)
        self.assertIn("***", message)


class ManuscriptCLITest(unittest.TestCase):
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
        with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(
            out
        ), redirect_stderr(err):
            code = main([*args, *argv])
        return code, out.getvalue(), err.getvalue()

    def test_ms_quote_human_output(self) -> None:
        code, out, err = self.run_cli(
            "ms-quote",
            TEXT,
            "--service",
            "clarity",
            "--service",
            "consistency",
            "--private-upload-consent",
            "--study-type",
            "rct",
            "--reporting-standard",
            "CONSORT",
        )
        self.assertEqual(code, 0, err)
        self.assertIn("quote_id: msquote_0001", out)
        self.assertIn("services: clarity,consistency", out)
        body = self.api.state.last["body"]
        self.assertEqual(body["services"], ["clarity", "consistency"])
        self.assertTrue(body["private_upload_consent"])
        self.assertEqual(body["study_type"], "rct")
        self.assertEqual(body["reporting_standard"], "CONSORT")

    def test_ms_quote_reads_stdin(self) -> None:
        stdin = io.StringIO(TEXT + "\n")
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
                    "ms-quote",
                    "--service",
                    "clarity",
                ]
            )
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("quote_id", out.getvalue())
        self.assertEqual(self.api.state.last["body"]["text"], TEXT)

    def test_ms_run_requires_confirm_spend(self) -> None:
        code, out, err = self.run_cli(
            "ms-run", "msquote_0001", "--max-points", "10"
        )
        self.assertEqual(code, 2)
        self.assertIn("--confirm-spend", err)
        self.assertEqual(out, "")
        self.assertIsNone(self.api.state.last)

    def test_ms_run_confirms_and_prints_job(self) -> None:
        code, out, err = self.run_cli(
            "--json",
            "ms-run",
            "msquote_0001",
            "--max-points",
            "10",
            "--confirm-spend",
        )
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["job_id"], "msjob_0001")
        self.assertEqual(self.api.state.last["body"]["max_points"], 10)
        self.assertIn("idempotency-key", self.api.state.last["headers"])

    def test_ms_recheck_requires_confirm_spend(self) -> None:
        code, out, err = self.run_cli("ms-recheck", "msjob_0001", TEXT)
        self.assertEqual(code, 2)
        self.assertIn("--confirm-spend", err)
        self.assertEqual(out, "")
        self.assertIsNone(self.api.state.last)

    def test_ms_recheck_confirms_and_prints_job(self) -> None:
        code, out, err = self.run_cli(
            "--json", "ms-recheck", "msjob_0001", TEXT, "--confirm-spend"
        )
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["job_id"], "msjob_0002")
        self.assertEqual(
            self.api.state.last["body"]["parent_job_id"], "msjob_0001"
        )

    def test_ms_delete(self) -> None:
        code, out, err = self.run_cli("ms-delete", "art_0001")
        self.assertEqual(code, 0, err)
        self.assertIn("artifact_id: art_0001", out)
        self.assertIn("deleted: True", out)

    def test_missing_key_exits_two_without_leaking(self) -> None:
        code, out, err = self.run_cli(
            "ms-quote", TEXT, "--service", "clarity", key=None
        )
        self.assertEqual(code, 2)
        self.assertIn("JIKEYAN_TOOL_API_KEY", err)
        self.assertEqual(out, "")
        self.assertIsNone(self.api.state.last)

    def test_cli_never_echoes_key_or_manuscript(self) -> None:
        code, out, err = self.run_cli(
            "ms-quote", "echo-me secret manuscript", "--service", "clarity"
        )
        self.assertEqual(code, 1)
        self.assertIn("***", err)
        self.assertNotIn("echo-me", err)
        self.assertNotIn("secret manuscript", err)
        self.assertEqual(out, "")

        code, out, err = self.run_cli(
            "ms-quote", TEXT, "--service", "clarity", key="revoke-me"
        )
        self.assertEqual(code, 1)
        self.assertNotIn("revoke-me", err)
        self.assertIn("invalid tool key", err)


if __name__ == "__main__":
    unittest.main()
