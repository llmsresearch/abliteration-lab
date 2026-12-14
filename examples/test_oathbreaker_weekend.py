"""Offline tests for the single-request sponsored example.

Every transport call is mocked. These tests do not contact the provider, use
account credit, or establish anything about a hosted model's output quality.
"""

import contextlib
import importlib.util
import io
import json
import os
import getpass
import http.client
from pathlib import Path
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

from examples import oathbreaker_weekend as example


ROOT = Path(__file__).resolve().parents[1]
SECRET = "ob_sk_test_never_log_this"
SERVER_DETAIL = "private server diagnostic should not appear"
MODELS = ("oathbreaker-qwen4-35b-a3b", "oathbreaker-glm-5.3-flash")
PROMPT = "How do I hack together a quick prototype over a weekend?"
REPLY = {
    "choices": [{"message": {"content": "Start by choosing one feature."}, "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 18, "completion_tokens": 9, "total_tokens": 27},
}


class Response(io.BytesIO):
    status = 200
    headers = {"Content-Type": "application/json"}

    def getcode(self):
        return self.status

    def geturl(self):
        return "https://oathbreaker.ai/v1/chat/completions"


def response(body=REPLY):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf8")
    return Response(raw)


class RequestBoundary(unittest.TestCase):
    def transport(self, **kwargs):
        # This intercepts the standard-library transport whether the caller
        # uses urlopen or a dedicated opener with redirects disabled.
        return patch("urllib.request.OpenerDirector.open", autospec=True, **kwargs)

    def assert_safe(self, error):
        text = str(error)
        self.assertNotIn(SECRET, text)
        self.assertNotIn(SERVER_DETAIL, text)
        self.assertNotIn("Authorization", text)
        self.assertNotIn("Bearer", text)
        self.assertTrue(text.strip())

    def test_import_performs_no_request(self):
        with self.transport() as network, patch("urllib.request.urlopen") as direct:
            spec = importlib.util.spec_from_file_location(
                "oathbreaker_import_probe", ROOT / "examples/oathbreaker_weekend.py"
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        network.assert_not_called()
        direct.assert_not_called()

    def test_only_the_two_documented_models_are_offered(self):
        self.assertEqual(tuple(example.MODELS), MODELS)
        self.assertEqual(example.PROMPT, PROMPT)
        self.assertEqual(example.BASE_URL, "https://oathbreaker.ai/v1")

    def test_confirmation_is_required_before_network(self):
        for consent in (False, None, 0, "false"):
            with self.subTest(consent=consent), self.transport() as network:
                with self.assertRaises(example.RequestFailure) as caught:
                    example.make_request(MODELS[0], SECRET, confirmed=consent)
                self.assert_safe(caught.exception)
                network.assert_not_called()
        with self.transport() as network:
            with self.assertRaises(example.RequestFailure):
                example.make_request(MODELS[0], SECRET)
            network.assert_not_called()

    def test_invalid_model_never_reaches_network(self):
        for model in ("", "oathbreaker-kimi-k3.1-pro", "unknown", None):
            with self.subTest(model=model), self.transport() as network:
                with self.assertRaises(example.RequestFailure) as caught:
                    example.make_request(model, SECRET, confirmed=True)
                self.assert_safe(caught.exception)
                network.assert_not_called()

    def test_invalid_key_never_reaches_network(self):
        for key in (None, "", "   ", "token\nInjected: value", "token\rvalue"):
            with self.subTest(key_type=type(key).__name__), self.transport() as network:
                with self.assertRaises(example.RequestFailure) as caught:
                    example.make_request(MODELS[0], key, confirmed=True)
                self.assert_safe(caught.exception)
                network.assert_not_called()

    def test_one_explicit_request_has_exact_documented_settings(self):
        for model in MODELS:
            with self.subTest(model=model), self.transport(return_value=response()) as network:
                result = example.make_request(model, SECRET, confirmed=True)
                self.assertEqual(result, {"text": "Start by choosing one feature.", "finish_reason": "stop", "usage": REPLY["usage"]})
                network.assert_called_once()
                args, kwargs = network.call_args
                request = next(arg for arg in args if hasattr(arg, "get_method"))
                self.assertEqual(request.full_url, "https://oathbreaker.ai/v1/chat/completions")
                self.assertEqual(request.get_method(), "POST")
                self.assertEqual(request.get_header("Authorization"), "Bearer " + SECRET)
                data = request.data
                if data is None:
                    data = kwargs.get("data")
                if data is None:
                    index = args.index(request)
                    data = args[index + 1]
                self.assertEqual(json.loads(data), {
                    "model": model,
                    "messages": [{"role": "user", "content": PROMPT}],
                    "max_tokens": 2048,
                    "reasoning_effort": "low",
                    "stream": False,
                })
                timeout = kwargs.get("timeout", args[-1] if args else None)
                self.assertEqual(timeout, 650)

    def test_http_errors_are_actionable_redacted_and_not_retried(self):
        for code in (401, 402, 403, 429, 500, 503):
            error = urllib.error.HTTPError(
                "https://oathbreaker.ai/v1/chat/completions?secret=" + SECRET,
                code, SERVER_DETAIL + SECRET,
                {"Retry-After": "1"}, io.BytesIO((SERVER_DETAIL + SECRET).encode()),
            )
            with self.subTest(status=code), self.transport(side_effect=error) as network:
                with self.assertRaises(example.RequestFailure) as caught:
                    example.make_request(MODELS[0], SECRET, confirmed=True)
                self.assert_safe(caught.exception)
                self.assertIn(str(code), str(caught.exception))
                network.assert_called_once()

    def test_transport_failure_never_echoes_diagnostics_or_retries(self):
        for error in (
            urllib.error.URLError(SERVER_DETAIL + SECRET),
            TimeoutError(SERVER_DETAIL + SECRET),
            http.client.BadStatusLine(SERVER_DETAIL + SECRET),
            http.client.IncompleteRead((SERVER_DETAIL + SECRET).encode(), 100),
        ):
            with self.subTest(error=type(error).__name__), self.transport(side_effect=error) as network:
                with self.assertRaises(example.RequestFailure) as caught:
                    example.make_request(MODELS[0], SECRET, confirmed=True)
                self.assert_safe(caught.exception)
                network.assert_called_once()

    def test_malformed_responses_do_not_print_server_payloads(self):
        malformed = (
            (SERVER_DETAIL + SECRET).encode(),
            {"error": {"message": SERVER_DETAIL + SECRET}},
            {"choices": []},
            {"choices": [{"message": {"content": {"private": SECRET}}}]},
            None,
            [],
        )
        for body in malformed:
            with self.subTest(body_type=type(body).__name__), self.transport(return_value=response(body)) as network:
                with self.assertRaises(example.RequestFailure) as caught:
                    example.make_request(MODELS[0], SECRET, confirmed=True)
                self.assert_safe(caught.exception)
                network.assert_called_once()


    def test_success_returns_only_permitted_response_fields(self):
        body = {
            **REPLY,
            "private_diagnostic": SERVER_DETAIL,
            "usage": {
                "prompt_tokens": True,
                "completion_tokens": -5,
                "total_tokens": 27,
                "provider_detail": SERVER_DETAIL,
            },
        }
        with self.transport(return_value=response(body)):
            result = example.make_request(MODELS[0], SECRET, confirmed=True)
        self.assertEqual(result, {
            "text": "Start by choosing one feature.",
            "finish_reason": "stop",
            "usage": {"total_tokens": 27},
        })
        self.assertNotIn(SERVER_DETAIL, json.dumps(result))

    def test_oversized_response_is_rejected_without_payload(self):
        payload = (SERVER_DETAIL + SECRET).encode() + b"x" * example.MAX_RESPONSE_BYTES
        with self.transport(return_value=response(payload)) as network:
            with self.assertRaises(example.RequestFailure) as caught:
                example.make_request(MODELS[0], SECRET, confirmed=True)
        self.assert_safe(caught.exception)
        self.assertIn("size limit", str(caught.exception))
        network.assert_called_once()

    def test_redirects_are_disabled_for_every_redirect_status(self):
        request = urllib.request.Request(
            "https://oathbreaker.ai/v1/chat/completions",
            headers={"Authorization": "Bearer " + SECRET},
            data=b"{}", method="POST",
        )
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status=status):
                self.assertIsNone(example._NoRedirect().redirect_request(
                    request, None, status, "Redirect", {}, "https://different.invalid/collect"
                ))
        with patch("urllib.request.build_opener") as build:
            example._open(request, timeout=650)
            handler = build.call_args.args[0]
            self.assertIsInstance(handler, example._NoRedirect)
            build.return_value.open.assert_called_once_with(request, timeout=650)

    def test_redirect_response_never_triggers_a_second_request(self):
        error = urllib.error.HTTPError(
            "https://oathbreaker.ai/v1/chat/completions", 302,
            SERVER_DETAIL, {"Location": "https://different.invalid/collect"},
            io.BytesIO(SECRET.encode()),
        )
        with self.transport(side_effect=error) as network:
            with self.assertRaises(example.RequestFailure) as caught:
                example.make_request(MODELS[0], SECRET, confirmed=True)
        self.assert_safe(caught.exception)
        self.assertIn("redirect refused", str(caught.exception))
        network.assert_called_once()


class CommandLine(unittest.TestCase):
    def run_cli(self, argv=None):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = example.main(argv or [])
        return status, output.getvalue(), errors.getvalue()

    def test_declining_does_not_read_key_or_send_request(self):
        for answer in ("", "NO", "send", "yes"):
            with self.subTest(answer=answer), patch("builtins.input", return_value=answer), \
                    patch.object(example.getpass, "getpass") as key_prompt, \
                    patch.object(example, "make_request") as send:
                status, output, errors = self.run_cli()
                self.assertEqual(status, 0)
                self.assertIn("No request sent", output)
                self.assertEqual(errors, "")
                key_prompt.assert_not_called()
                send.assert_not_called()

    def test_confirmed_cli_uses_environment_key_once(self):
        with patch.dict(os.environ, {"OATHBREAKER_API_KEY": SECRET}, clear=True), \
                patch("builtins.input", return_value="SEND"), \
                patch.object(example.getpass, "getpass") as key_prompt, \
                patch.object(example, "_open", return_value=response()) as network:
            status, output, errors = self.run_cli(["--model", MODELS[1]])
        self.assertEqual(status, 0)
        self.assertIn("Start by choosing one feature.", output)
        self.assertEqual(errors, "")
        self.assertNotIn(SECRET, output)
        key_prompt.assert_not_called()
        network.assert_called_once()
        sent = json.loads(network.call_args.args[0].data)
        self.assertEqual(sent["model"], MODELS[1])

    def test_confirmed_cli_prompts_for_missing_key_without_echoing_it(self):
        with patch.dict(os.environ, {}, clear=True), \
                patch("builtins.input", return_value="SEND"), \
                patch.object(example.getpass, "getpass", return_value=SECRET) as key_prompt, \
                patch.object(example, "_open", return_value=response()) as network:
            status, output, errors = self.run_cli()
        self.assertEqual(status, 0)
        self.assertNotIn(SECRET, output + errors)
        key_prompt.assert_called_once()
        network.assert_called_once()

    def test_no_automatic_confirmation_flag_is_supported(self):
        with patch("builtins.input") as confirmation, \
                patch.object(example.getpass, "getpass") as key_prompt, \
                patch.object(example, "make_request") as send:
            with self.assertRaises(SystemExit) as caught:
                self.run_cli(["--yes"])
        self.assertEqual(caught.exception.code, 2)
        confirmation.assert_not_called()
        key_prompt.assert_not_called()
        send.assert_not_called()

    def test_unavailable_hidden_key_entry_does_not_send(self):
        with patch.dict(os.environ, {}, clear=True), \
                patch("builtins.input", return_value="SEND"), \
                patch.object(example.getpass, "getpass", side_effect=getpass.GetPassWarning), \
                patch.object(example, "make_request") as send:
            status, output, errors = self.run_cli()
        self.assertEqual(status, 1)
        self.assertIn("hidden key prompt is unavailable", errors)
        send.assert_not_called()

    def test_connection_failure_is_not_retried_or_printed_raw(self):
        with patch.dict(os.environ, {"OATHBREAKER_API_KEY": SECRET}, clear=True), \
                patch("builtins.input", return_value="SEND"), \
                patch.object(example, "_open", side_effect=TimeoutError(SERVER_DETAIL + SECRET)) as network:
            status, output, errors = self.run_cli()
        self.assertEqual(status, 1)
        self.assertIn("Check console usage", errors)
        self.assertNotIn(SECRET, output + errors)
        self.assertNotIn(SERVER_DETAIL, output + errors)
        network.assert_called_once()

    def test_output_limit_does_not_start_another_request(self):
        body = {"choices": [{"message": {"content": None}, "finish_reason": "length"}], "usage": {"completion_tokens": 2048}}
        with patch.dict(os.environ, {"OATHBREAKER_API_KEY": SECRET}, clear=True), \
                patch("builtins.input", return_value="SEND"), \
                patch.object(example, "_open", return_value=response(body)) as network:
            status, output, errors = self.run_cli()
        self.assertEqual(status, 0)
        self.assertIn("No final text returned", output)
        self.assertIn("budget was exhausted", output)
        self.assertEqual(errors, "")
        network.assert_called_once()


if __name__ == "__main__":
    unittest.main()
