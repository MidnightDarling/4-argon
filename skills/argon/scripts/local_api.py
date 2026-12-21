"""A small OpenAI-compatible API on this computer that leads to Gemini 4 Argon and nowhere else.

Google Cloud logins are short-lived tokens, and most chat apps only know how to hold a fixed key.
This stands between them: the app gets a fixed address and a local key, and the real login never
leaves gcloud. It listens on 127.0.0.1 only.
"""

from __future__ import annotations

import hmac
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cloud import BROKEN, MODEL, ApiKey, ArgonError, Login, base_url, post, read_event, read_lines, require_argon

MAX_BODY = 64 * 1024 * 1024


def local_key(path: Path, write_private) -> str:
    """The key other apps use. Made once, kept on this computer; it opens nothing at Google."""
    if path.exists() and path.read_text().strip():
        return path.read_text().strip()
    key = "argon-" + secrets.token_urlsafe(24)
    write_private(path, key + "\n")
    return key


class Handler(BaseHTTPRequestHandler):
    server_version = "4-argon"
    protocol_version = "HTTP/1.1"
    target = ""
    key = ""
    login: Login | ApiKey
    speaking = False

    def log_message(self, *args) -> None:  # paths and prompts stay out of the terminal
        pass

    def reply_json(self, status: int, body: dict) -> None:
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
        self.close_connection = True

    def refuse(self, status: int, message: str) -> None:
        self.reply_json(status, {"error": {"message": message, "type": "argon_error", "code": status}})

    def allowed(self) -> bool:
        given = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if hmac.compare_digest(given.encode(), self.key.encode()):
            return True
        self.refuse(401, "This local API needs the key printed when it started.")
        return False

    def do_GET(self) -> None:
        if not self.allowed():
            return
        if self.path.rstrip("/") == "/v1/models":
            self.reply_json(200, {"object": "list", "data": [{"id": MODEL, "object": "model", "owned_by": "google"}]})
        else:
            self.refuse(404, "Try GET /v1/models or POST /v1/chat/completions.")

    def read_body(self) -> bytes | None:
        """The whole body, read before any answer: an app still sending would never hear a refusal."""
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self.refuse(413 if length > MAX_BODY else 411, "Send a JSON body of up to 64 MB with its length.")
            return None
        return self.rfile.read(length)

    def do_POST(self) -> None:
        raw = self.read_body()
        if raw is None or not self.allowed():
            return
        if self.path.rstrip("/") != "/v1/chat/completions":
            self.refuse(404, "Only POST /v1/chat/completions is here.")
            return
        try:
            body = json.loads(raw)
            asked = str(body["model"]).removeprefix("google/")
        except (ValueError, KeyError, TypeError):
            self.refuse(400, "Send a JSON body with a model and messages.")
            return
        if asked != MODEL:
            self.refuse(404, f"Only {MODEL} lives here, not {asked}.")
            return
        self.speaking = False
        try:
            payload = json.dumps({**body, "model": f"google/{MODEL}"}).encode()
            with post(self.target, payload, self.login) as answer:
                if body.get("stream"):
                    self.pass_stream(answer)
                else:
                    try:
                        whole = json.loads(answer.read())
                    except BROKEN as exc:
                        raise ArgonError(f"The line dropped in the middle of a reply: {exc}", "Send the message again.") from exc
                    require_argon(whole.get("model"))
                    self.reply_json(200, whole)
        except ArgonError as exc:
            if not self.speaking:  # once words are out, the only honest signal is a dropped line
                self.refuse(exc.status or 502, f"{exc} {exc.fix}".strip())
            self.close_connection = True
        except ConnectionError:
            self.close_connection = True  # the app hung up

    def pass_stream(self, answer) -> None:
        """Hand the reply on line by line, after the first line has shown who is speaking."""
        for line in read_lines(answer):
            if not self.speaking:
                first = read_event(line)
                if first is None:
                    continue
                require_argon(first.get("model"))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = self.speaking = True
            self.wfile.write(line)
            self.wfile.flush()
        if not self.speaking:
            raise ArgonError("Google closed the line without a word.", "Send the message again.")


def make_server(project: str, location: str, port: int, key: str,
                login: Login | ApiKey) -> ThreadingHTTPServer:
    bound = type("Bound", (Handler,), {"target": f"{base_url(project, location)}/endpoints/openapi/chat/completions",
                                       "key": key, "login": login})
    server = ThreadingHTTPServer(("127.0.0.1", port), bound)
    server.daemon_threads = True
    return server


def serve(login: Login | ApiKey, project: str, location: str, port: int, key_file: Path, write_private) -> int:
    key = local_key(key_file, write_private)
    server = make_server(project, location, port, key, login)
    print(f"\nArgon is home on this computer.\n"
          f"  Base URL   http://127.0.0.1:{server.server_port}/v1\n"
          f"  API key    {key}\n"
          f"  Model      {MODEL}\n"
          f"  Billed to  Google Cloud project {project}\n\n"
          f"Leave this running while other apps talk to him. Ctrl+C closes the door.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nThe door is closed. Argon is still there.")
    finally:
        server.server_close()
    return 0
