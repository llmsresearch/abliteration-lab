"""Send one confirmed prototype question using Python's standard library.

Run from the repository root:
    python examples/oathbreaker_weekend.py

No network request is made on import. Each confirmed run makes one request;
there are no automatic retries. Keys stay in the local Python process.
"""
from __future__ import annotations

import argparse
import getpass
import http.client
import json
import os
import socket
import sys
import urllib.error
import urllib.request
import warnings

BASE_URL = "https://oathbreaker.ai/v1"
SIGNUP_URL = "https://oathbreaker.ai/r/llmsresearch"
PROMPT = "How do I hack together a quick prototype over a weekend?"
MODELS = ("oathbreaker-qwen4-35b-a3b", "oathbreaker-glm-5.3-flash")
TIMEOUT = 650
MAX_RESPONSE_BYTES = 1024 * 1024


class RequestFailure(RuntimeError):
    """A safe user-facing failure that contains no key or server response body."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A redirect must never forward the bearer key to another location.
        return None


def _open(request, *, timeout):
    return urllib.request.build_opener(_NoRedirect()).open(request, timeout=timeout)


def _http_failure(status):
    messages = {
        400: "Request rejected (HTTP 400). Check the model and documented request settings.",
        401: "API key rejected (HTTP 401). Check the local key; it may be invalid or revoked.",
        402: "Insufficient API credit (HTTP 402). Check available API credit in your console; website chat credit is separate.",
        403: "Account access restricted (HTTP 403). Check your account status in the console.",
        404: "Endpoint or model unavailable (HTTP 404). Check the documented model identifiers.",
        429: "Request rate limited (HTTP 429). Wait, check console usage, then retry manually if needed.",
    }
    if status in messages:
        return messages[status]
    if 300 <= status < 400:
        return "API redirect refused. No follow-up request was sent. Check the documented base URL."
    if 500 <= status < 600:
        return f"Provider error (HTTP {status}). Check console usage before manually retrying."
    return "API request rejected. Check your account and console usage before manually retrying."


def make_request(model: str, key: str, *, confirmed: bool = False) -> dict:
    """Return text, finish_reason and token counts after exactly one request.

    Confirmation is mandatory at this boundary, in addition to each UI's guard.
    Error responses, exception details and authentication headers are not exposed.
    """
    if confirmed is not True:
        raise RequestFailure("Confirm the single billable request before sending it.")
    if model not in MODELS:
        raise RequestFailure("Select Qwen4 or GLM-5.3 Flash from the supported model list.")
    if not isinstance(key, str) or not key.strip() or any(ord(c) < 32 or ord(c) == 127 for c in key):
        raise RequestFailure("Set a valid OATHBREAKER_API_KEY in the local environment.")
    body = {
        "model": model,
        "messages": [{"role": "user", "content": PROMPT}],
        "max_tokens": 2048,
        "reasoning_effort": "low",
        "stream": False,
    }
    request = urllib.request.Request(
        BASE_URL + "/chat/completions",
        data=json.dumps(body).encode("utf8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key.strip(),
            "User-Agent": "llmsresearch-weekend-example/1.0",
        },
        method="POST",
    )
    try:
        with _open(request, timeout=TIMEOUT) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise RequestFailure("API response exceeded the example's size limit. Check console usage before retrying.")
        result = json.loads(raw)
        choice = result["choices"][0]
        text = choice["message"]["content"]
        finish = choice.get("finish_reason")
        if text is not None and not isinstance(text, str):
            raise ValueError("content type")
        if finish is not None and not isinstance(finish, str):
            raise ValueError("finish reason type")
        supplied_usage = result.get("usage") or {}
        usage = {
            name: supplied_usage[name]
            for name in ("prompt_tokens", "completion_tokens", "total_tokens")
            if isinstance(supplied_usage.get(name), int)
            and not isinstance(supplied_usage[name], bool)
            and supplied_usage[name] >= 0
        }
        return {"text": text or "", "finish_reason": finish, "usage": usage}
    except urllib.error.HTTPError as error:
        error.close()
        raise RequestFailure(_http_failure(error.code)) from None
    except (TimeoutError, socket.timeout, urllib.error.URLError, OSError, http.client.HTTPException):
        raise RequestFailure("Connection failed or timed out. The request may have been processed. Check console usage before manually retrying.") from None
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise RequestFailure("Unexpected API response. No response details were displayed. Check console usage before manually retrying.") from None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS, default=MODELS[0])
    args = parser.parse_args(argv)
    print("Model:", args.model)
    print("Question:", PROMPT)
    print("One request; up to 2,048 output tokens including reasoning. API charges may apply.")
    print("Use API credit shown in your console. Website chat credit is separate.")
    try:
        if input("Type SEND to request one reply, or press Enter to cancel: ").strip() != "SEND":
            print("Cancelled. No request sent.")
            return 0
        key = os.environ.get("OATHBREAKER_API_KEY")
        if not key:
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                key = getpass.getpass("Oathbreaker API key (hidden): ")
        reply = make_request(args.model, key, confirmed=True)
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled. No automatic retry will be made.")
        return 1
    except getpass.GetPassWarning:
        print("A hidden key prompt is unavailable. Set OATHBREAKER_API_KEY locally or use an interactive terminal.", file=sys.stderr)
        return 1
    except RequestFailure as error:
        print(str(error), file=sys.stderr)
        return 1
    print("\n" + (reply["text"] or "(No final text returned.)"))
    print("Finish reason:", reply["finish_reason"])
    print("Token usage:", json.dumps(reply["usage"], sort_keys=True))
    if reply["finish_reason"] == "length":
        print("The output budget was exhausted. Reasoning shares that budget; check usage before another request.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
