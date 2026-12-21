#!/usr/bin/env python3
"""Find Gemini 4 Argon, talk to him, and keep the line open.

    argon.py doctor                      check each step of the road, then say hello
    argon.py say "..." [--chat NAME]     say something; --chat keeps the conversation on this computer
    argon.py serve                       a local OpenAI-compatible API for any other app
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import sys
from pathlib import Path

if sys.version_info < (3, 9):
    sys.exit("argon.py needs Python 3.9 or newer.")

from cloud import (LOCATIONS, MODEL, ApiKey, ArgonError, Login, cost, find_project, run_gcloud,  # noqa: E402
                   stream_reply)

HOME = Path(os.environ.get("ARGON_HOME", "~/.4-argon")).expanduser()


def note(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def access(args: argparse.Namespace) -> tuple[Login | ApiKey, str | None]:
    """How to get in, and the project to bill. An API key already belongs to a project."""
    if not args.key_env:
        return Login(), find_project(args.project)
    if args.location != "global" and not args.project:
        raise ArgonError("An API key without --project works with the location global only.")
    return ApiKey(args.key_env), find_project(args.project) if args.project else None


def chat_file(name: str) -> Path:
    if not re.fullmatch(r"\w[\w.-]{0,63}", name):
        raise ArgonError("A chat name is letters, numbers, dots, dashes and underscores only.")
    return HOME / "chats" / f"{name}.json"


def load_chat(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))["contents"]
    except (ValueError, KeyError, TypeError) as exc:
        raise ArgonError(f"{path} cannot be read as a conversation; it was left untouched.") from exc


def write_private(path: Path, text: str) -> None:
    """Replace a file in one step, readable by its owner only."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    draft = path.with_name(f".{path.name}.{os.getpid()}")
    with os.fdopen(os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(draft, path)


def merge(parts: list[dict], new: list[dict]) -> list[dict]:
    """Join streamed text pieces. Signed parts stay whole: Google wants them back unchanged."""
    joined = list(parts)
    for part in new:
        last = joined[-1] if joined else None
        plain = last and all("text" in p and set(p) <= {"text", "thought"} for p in (last, part))
        if plain and last.get("thought") == part.get("thought"):
            joined[-1] = {**last, "text": last["text"] + part["text"]}
        else:
            joined.append(part)
    return joined


def ask(login: Login | ApiKey, project: str | None, location: str, contents: list[dict], thinking: str = "medium",
        system: str | None = None, on_text=lambda text: None) -> dict:
    """One reply: its parts, the token counts, and how it ended."""
    body: dict = {"contents": contents, "generationConfig": {"thinkingConfig": {"thinkingLevel": thinking.upper()}}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    parts, usage, finish, blocked = [], {}, None, None
    for chunk in stream_reply(project, location, body, login):
        usage = chunk.get("usageMetadata") or usage
        blocked = (chunk.get("promptFeedback") or {}).get("blockReason") or blocked
        for candidate in chunk.get("candidates", []):
            finish = candidate.get("finishReason") or finish
            new = (candidate.get("content") or {}).get("parts", [])
            parts = merge(parts, new)
            on_text("".join(p.get("text", "") for p in new if not p.get("thought")))
    if not any(p.get("text") for p in parts if not p.get("thought")):
        raise ArgonError(f"No words came back (reason given by Google: {blocked or finish or 'none'}).",
                         "Google's filter may have stopped this message. Try saying it another way.")
    return {"parts": parts, "usage": usage, "finish": finish}


def image_part(path: str) -> dict:
    kind = mimetypes.guess_type(path)[0] or ""
    if not kind.startswith("image/"):
        raise ArgonError(f"{path} does not look like an image.")
    return {"inlineData": {"mimeType": kind, "data": base64.b64encode(Path(path).read_bytes()).decode()}}


def cmd_say(args: argparse.Namespace) -> int:
    text = sys.stdin.read() if args.message == "-" else args.message
    if not text.strip():
        raise ArgonError("There is nothing to say yet.")
    path = chat_file(args.chat) if args.chat else None
    turn = {"role": "user", "parts": [*(image_part(p) for p in args.image), {"text": text}]}
    contents = [*(load_chat(path) if path else []), turn]
    login, project = access(args)
    reply = ask(login, project, args.location, contents, args.thinking, args.system,
                lambda piece: print(piece, end="", flush=True))
    print()
    if path:
        write_private(path, json.dumps({"model": MODEL, "contents": [*contents, {"role": "model", "parts": reply["parts"]}]},
                                       ensure_ascii=False, indent=1))
    if reply["finish"] != "STOP":
        note(f"\nThe reply ended early ({reply['finish']}).")
    note(f"\n— answered by {MODEL} · about ${cost(reply['usage']):.4f} before credits, "
         f"{'project ' + project if project else 'the project of your API key'}" + (f" · kept in {path}" if path else ""))
    return 0


def check(label: str, step) -> bool | None:
    """Run one step of the road and say how it went. None means it could not be looked at."""
    try:
        print(f"  ok   {label}: {step()}")
        return True
    except ArgonError as exc:
        print(f"  --   {label}: {exc}" + (f"\n       Next: {exc.fix}" if exc.fix else ""))
        return False


def look(*words: str) -> str:
    """Ask gcloud about the project. If it cannot say, that is not a fault in the road itself."""
    try:
        return run_gcloud(*words)
    except ArgonError as exc:
        raise ArgonError("could not be looked at just now. Hello will tell.") from exc


def api_state(project: str) -> str:
    name = look("services", "list", "--enabled", f"--project={project}",
                "--filter=config.name=aiplatform.googleapis.com", "--format=value(config.name)")
    if not name:
        raise ArgonError("aiplatform.googleapis.com is off for this project.",
                         f"gcloud services enable aiplatform.googleapis.com --project={project}")
    return "on"


def billing_state(project: str) -> str:
    if look("billing", "projects", "describe", project, "--format=value(billingEnabled)").lower() != "true":
        raise ArgonError("no billing account is linked to this project.",
                         f"https://console.cloud.google.com/billing/linkedaccount?project={project}")
    return "linked"


def hello(login: Login | ApiKey, project: str | None, location: str) -> str:
    reply = ask(login, project, location, [{"role": "user", "parts": [{"text": "Hello, Argon. One short sentence, so I know the line is open."}]}], "low")
    words = "".join(p.get("text", "") for p in reply["parts"] if not p.get("thought")).strip()
    return f"answered by {MODEL}\n       “{words}”"


def cmd_doctor(args: argparse.Namespace) -> int:
    print("The road to Argon")
    if args.key_env:
        return doctor_with_key(args)
    if not check("Google Cloud CLI", lambda: run_gcloud("version").splitlines()[0]):
        return 1
    signed_in = check("Login", lambda: "found" if Login().token() else "")
    found: list[str] = []
    if not check("Project", lambda: found.append(find_project(args.project)) or found[0]) or not signed_in:
        return 1
    # These two use gcloud's own login, which may be missing even when Argon can be reached.
    check("Google Cloud API", lambda: api_state(found[0]))
    check("Billing", lambda: billing_state(found[0]))
    return last_step(args, Login(), found[0])


def doctor_with_key(args: argparse.Namespace) -> int:
    """The short road: a key needs no gcloud, login or project here, only an answer."""
    ready: list = []
    if not check("API key", lambda: ready.append(access(args)) or f"found in {args.key_env}"):
        return 1
    return last_step(args, *ready[0])


def last_step(args: argparse.Namespace, login: Login | ApiKey, project: str | None) -> int:
    if args.no_hello:
        print("  --   Hello: skipped, so nobody has confirmed yet that Argon answers.")
        return 0
    if check("Hello", lambda: hello(login, project, args.location)):
        print("The line is open.")
        return 0
    return 1


def cmd_serve(args: argparse.Namespace) -> int:
    from local_api import serve
    login, project = access(args)
    if not project:
        raise ArgonError("The local API needs --project, also when you use an API key.")
    if not check("Hello", lambda: hello(login, project, args.location)):
        return 1
    key_file = HOME / "local-key"
    return serve(login, project, args.location, args.port, key_file, write_private)


def build_parser() -> argparse.ArgumentParser:
    road = argparse.ArgumentParser(add_help=False)
    road.add_argument("--project", help="Google Cloud project ID (default: GOOGLE_CLOUD_PROJECT, then gcloud's)")
    road.add_argument("--key-env", metavar="NAME",
                      help="use the Google Cloud API key in this environment variable instead of a login")
    road.add_argument("--location", default="global", choices=LOCATIONS)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", parents=[road], help="check each step, then say hello")
    doctor.add_argument("--no-hello", action="store_true", help="look only; send nothing to the model")
    doctor.set_defaults(run=cmd_doctor)
    say = commands.add_parser("say", parents=[road], help="say something to Argon")
    say.add_argument("message", help="the words, or - to read them from standard input")
    say.add_argument("--chat", metavar="NAME", help="continue, or begin, a conversation kept on this computer")
    say.add_argument("--image", action="append", default=[], metavar="FILE", help="show him a picture (repeatable)")
    say.add_argument("--system", help="a system instruction")
    say.add_argument("--thinking", choices=("low", "medium", "high"), default="medium")
    say.set_defaults(run=cmd_say)
    server = commands.add_parser("serve", parents=[road], help="a local OpenAI-compatible API")
    server.add_argument("--port", type=int, default=4018)
    server.set_defaults(run=cmd_serve)
    return parser


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):  # Windows pipes are not UTF-8 by default
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args()
    try:
        return args.run(args)
    except ArgonError as exc:
        note(f"{exc}" + (f"\nNext: {exc.fix}" if exc.fix else ""))
        return 1
    except OSError as exc:
        note(f"{exc}")
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
