"""The road to Gemini 4 Argon on Google Cloud: login, project, request, and who answered.

Standard library only. Access is the person's own Google Cloud login (application-default
credentials), read through the gcloud CLI, or a Google Cloud API key they already have in an
environment variable. Nothing here stores or prints a token or a key.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Iterator

MODEL = "gemini-4-argon"
LOCATIONS = ("global", "us", "eu")  # where pay-as-you-go serves Argon
TOKEN_SECONDS = 1800  # an access token lives about an hour
READ_TIMEOUT = 600  # Argon may think for minutes before the first word
# US dollars per million tokens, global endpoint, standard pay-as-you-go, read on 2026-12-21.
PRICE_IN, PRICE_OUT = 4.0, 20.0

LOGIN = "gcloud auth application-default login"
# What a broken connection or a garbled reply can raise while it is being read.
BROKEN = (OSError, http.client.HTTPException, ValueError)


class ArgonError(Exception):
    """Something on the road is not ready. ``fix`` says what to do next."""

    def __init__(self, message: str, fix: str = "", status: int = 0):
        super().__init__(message)
        self.fix = fix
        self.status = status


def run_gcloud(*args: str, timeout: int = 60) -> str:
    """Output of one gcloud command."""
    path = shutil.which("gcloud")
    if not path:
        raise ArgonError("The gcloud command is not installed.",
                         "Install the Google Cloud CLI: https://cloud.google.com/sdk/docs/install")
    try:
        done = subprocess.run([path, *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ArgonError(f"gcloud {args[0]} did not answer within {timeout} seconds.",
                         "Check the network or proxy, then try again.") from None
    if done.returncode:
        lines = [line for line in done.stderr.strip().splitlines() if line.strip()]
        raise ArgonError(lines[0] if lines else f"gcloud {args[0]} failed.")
    return done.stdout.strip()


def find_project(explicit: str | None = None) -> str:
    """The project to bill: the one named, then GOOGLE_CLOUD_PROJECT, then gcloud's current one."""
    project = explicit or os.environ.get("GOOGLE_CLOUD_PROJECT") or run_gcloud("config", "get-value", "project")
    if not project or project == "(unset)":
        raise ArgonError("No Google Cloud project is chosen.",
                         "Pass --project PROJECT_ID. To see yours: gcloud projects list")
    if not re.fullmatch(r"(?:[a-z0-9.-]+:)?[a-z][a-z0-9-]{4,28}[a-z0-9]|\d+", project):
        raise ArgonError(f"“{project}” is not a project ID.",
                         "An ID has lowercase letters, numbers and dashes, and can differ from the project's name. "
                         "To see yours: gcloud projects list")
    return project


class Login:
    """The application-default token, fetched again well before it expires."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._token, self._born = "", 0.0

    def token(self, refused: str = "") -> str:
        """The current token, or a new one if it is old or Google has just refused it."""
        with self._lock:
            # Wall-clock time: a monotonic clock stands still while a laptop sleeps, and the token does not.
            if not self._token or self._token == refused or time.time() - self._born > TOKEN_SECONDS:
                try:
                    self._token = run_gcloud("auth", "application-default", "print-access-token")
                except ArgonError as exc:
                    raise ArgonError("There is no working Google Cloud login on this computer.",
                                     exc.fix or f"The person signs in themselves: {LOGIN}") from exc
                self._born = time.time()
            return self._token

    @staticmethod
    def header(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}


class ApiKey:
    """A Google Cloud API key the person already has, named by its environment variable."""

    def __init__(self, variable: str):
        self._key = os.environ.get(variable, "").strip()
        if not self._key:
            raise ArgonError(f"The environment variable {variable} is empty or not set.",
                             "The person sets it in their own terminal. The key itself never goes into the chat.")

    def token(self, refused: str = "") -> str:
        return self._key

    @staticmethod
    def header(token: str) -> dict[str, str]:
        return {"x-goog-api-key": token}


def ssl_context() -> ssl.SSLContext:
    """A verifying context. Some Python installs ship without certificates, so look a little further."""
    context = ssl.create_default_context()
    if context.cert_store_stats()["x509_ca"] or ssl.get_default_verify_paths().capath:
        return context
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    for bundle in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
        if os.path.exists(bundle):
            return ssl.create_default_context(cafile=bundle)
    return context


def explain(status: int, body: str) -> ArgonError:
    """Turn Google's error into the next step."""
    try:
        parsed = json.loads(body)
        error = (parsed[0] if isinstance(parsed, list) else parsed).get("error", {})
        message = str(error.get("message") or body)
        reasons = {d.get("reason") for d in error.get("details", []) if isinstance(d, dict)}
    except (ValueError, AttributeError, IndexError):
        message, reasons = body, set()
    message = message.strip()[:400] or f"HTTP {status}"
    if status in (400, 401, 403) and "api key" in message.lower():
        fix = ("Google does not take this key here. It must be a Google Cloud key bound to a service account; AI Studio "
               f"keys and older unbound keys are refused. The shortest way on is the login: {LOGIN}")
    elif status == 401:
        fix = f"The login has expired. The person signs in again: {LOGIN}"
    elif "SERVICE_DISABLED" in reasons:
        fix = "Turn the API on: gcloud services enable aiplatform.googleapis.com --project=PROJECT_ID"
    elif "BILLING_DISABLED" in reasons or "billing" in message.lower():
        fix = "Link a billing account to this project: https://console.cloud.google.com/billing/projects"
    elif status == 403:
        fix = ("This account or key needs the role roles/aiplatform.user on the project. "
               "If it was granted just now, wait a few minutes and try again.")
    elif status == 404:
        fix = ("Use the location global. If that also fails, look at the retirement date: "
               "https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/model-versions")
    elif status == 429:
        fix = "Google is busy or a quota is used up. Wait a minute and try again."
    elif status >= 500:
        fix = "This is on Google's side. Try again in a few minutes."
    else:
        fix = ""
    return ArgonError(f"Google answered {status}: {message}", fix, status)


def base_url(project: str | None, location: str) -> str:
    """The address for one project; with an API key the project may be left out."""
    if not project:
        return "https://aiplatform.googleapis.com/v1"
    host = {"global": "aiplatform.googleapis.com", "us": "aiplatform.us.rep.googleapis.com",
            "eu": "aiplatform.eu.rep.googleapis.com"}.get(location, f"{location}-aiplatform.googleapis.com")
    return f"https://{host}/v1/projects/{project}/locations/{location}"


def post(url: str, payload: bytes, login: Login | ApiKey) -> Any:
    """An open response for one JSON request. A refused token is replaced once before giving up."""
    token = login.token()
    try:
        return _open(url, payload, login.header(token))
    except ArgonError as exc:
        if exc.status != 401 or isinstance(login, ApiKey):
            raise
    return _open(url, payload, login.header(login.token(refused=token)))


def _open(url: str, payload: bytes, access: dict[str, str]) -> Any:
    request = urllib.request.Request(url, data=payload, method="POST", headers={
        **access, "Content-Type": "application/json"})
    try:
        return urllib.request.urlopen(request, timeout=READ_TIMEOUT, context=ssl_context())
    except urllib.error.HTTPError as exc:
        with exc:
            raise explain(exc.code, exc.read().decode("utf-8", "replace")) from exc
    except BROKEN as exc:
        reason = getattr(exc, "reason", exc)
        fix = ("Python cannot find the system certificates. Try: python3 -m pip install certifi"
               if isinstance(reason, ssl.SSLError) else "Check the network or proxy, then try again.")
        raise ArgonError(f"Could not reach Google Cloud: {reason}", fix) from exc


def require_argon(version: str | None) -> None:
    """The reply names the model that wrote it. If it is not Argon, say so instead of passing it on."""
    if (version or "").removeprefix("google/") != MODEL:
        raise ArgonError(f"The reply came from {version or 'an unnamed model'}, not from {MODEL}.",
                         "Do not present this reply as Argon's. Check the address and the model name.")


def read_lines(response: Any) -> Iterator[bytes]:
    """The lines of a reply; a line that drops halfway becomes an ArgonError."""
    try:
        yield from response
    except BROKEN as exc:
        raise ArgonError(f"The line dropped in the middle of a reply: {exc}", "Send the message again.") from exc


def read_event(line: bytes) -> dict | None:
    """The JSON of one server-sent event, or None for a blank line or the closing mark."""
    text = line.decode("utf-8", "replace").strip()
    if not text.startswith("data:") or text[5:].strip() == "[DONE]":
        return None
    try:
        event = json.loads(text[5:])
    except ValueError as exc:
        raise ArgonError("Part of the reply arrived garbled.", "Send the message again.") from exc
    if isinstance(event, list):
        event = event[0] if event else {}
    if "error" in event:
        raise explain(int(event["error"].get("code") or 500), json.dumps(event))
    return event


def stream_reply(project: str | None, location: str, body: dict, login: Login | ApiKey) -> Iterator[dict]:
    """The chunks of one streamed reply, each checked for who wrote it."""
    url = f"{base_url(project, location)}/publishers/google/models/{MODEL}:streamGenerateContent?alt=sse"
    with post(url, json.dumps(body).encode(), login) as response:
        for line in read_lines(response):
            chunk = read_event(line)
            if chunk is not None:
                require_argon(chunk.get("modelVersion"))
                yield chunk


def cost(usage: dict) -> float:
    """An estimate in US dollars, before credits, cached input counted at full price."""
    spoken = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
    return (usage.get("promptTokenCount", 0) * PRICE_IN + spoken * PRICE_OUT) / 1_000_000
