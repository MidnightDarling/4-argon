"""Offline tests: no Google login, no network, no cost. Run: python3 -m unittest discover -s tests"""

import contextlib
import http.client
import io
import json
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "argon" / "scripts"))
import argon  # noqa: E402
import cloud  # noqa: E402
import local_api  # noqa: E402


def sse(*chunks):
    return io.BytesIO(b"".join(b"data: " + json.dumps(c).encode() + b"\n\n" for c in chunks))


def chunk(text, version=cloud.MODEL, **candidate):
    return {"modelVersion": version, "candidates": [{"content": {"parts": [{"text": text}]}, **candidate}]}


class WhoAnswered(unittest.TestCase):
    def test_only_argon_passes(self):
        cloud.require_argon("gemini-4-argon")
        cloud.require_argon("google/gemini-4-argon")
        for other in ("gemini-4-carbon", "gemini-4-argon-cyber-permissive", "", None):
            with self.subTest(other), self.assertRaises(cloud.ArgonError):
                cloud.require_argon(other)

    def test_a_reply_from_carbon_is_never_printed(self):
        heard = []
        with mock.patch.object(cloud, "post", return_value=sse(chunk("hi", "gemini-4-carbon"))):
            with self.assertRaises(cloud.ArgonError):
                argon.ask(mock.Mock(), "p", "global", [], on_text=heard.append)
        self.assertEqual(heard, [])


class Replies(unittest.TestCase):
    def test_streamed_text_joins_and_signatures_survive(self):
        parts = argon.merge([], [{"text": "a"}, {"text": "b"}])
        parts = argon.merge(parts, [{"text": "c", "thoughtSignature": "S"}, {"text": "d"}])
        self.assertEqual(parts, [{"text": "ab"}, {"text": "c", "thoughtSignature": "S"}, {"text": "d"}])

    def test_thoughts_do_not_mix_with_words(self):
        self.assertEqual(len(argon.merge([{"text": "t", "thought": True}], [{"text": "w"}])), 2)

    def test_a_blocked_message_says_why(self):
        blocked = {"modelVersion": cloud.MODEL, "promptFeedback": {"blockReason": "OTHER"}}
        with mock.patch.object(cloud, "post", return_value=sse(blocked)):
            with self.assertRaisesRegex(cloud.ArgonError, "OTHER"):
                argon.ask(mock.Mock(), "p", "global", [])


class Keeping(unittest.TestCase):
    def test_chat_names_cannot_leave_the_folder(self):
        for name in ("../x", "a/b", "", ".hidden", "x" * 65):
            with self.subTest(name), self.assertRaises(cloud.ArgonError):
                argon.chat_file(name)
        self.assertEqual(argon.chat_file("小说-1").name, "小说-1.json")

    def test_files_are_private_and_a_broken_chat_is_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "chats" / "a.json"
            argon.write_private(path, "not json")
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.assertRaises(cloud.ArgonError):
                argon.load_chat(path)
            self.assertEqual(path.read_text(), "not json")


class Errors(unittest.TestCase):
    def test_each_error_names_the_next_step(self):
        def body(reason="", message="m"):
            return json.dumps({"error": {"message": message, "details": [{"reason": reason}]}})
        cases = [(401, body(), "login"), (403, body("SERVICE_DISABLED"), "services enable"),
                 (403, body("BILLING_DISABLED"), "billing"), (403, body(), "roles/aiplatform.user"),
                 (404, body(), "global"), (429, body(), "Wait"), (503, "<html>", "Google's side")]
        for status, text, expected in cases:
            with self.subTest(status=status, expected=expected):
                self.assertIn(expected, cloud.explain(status, text).fix)


class Login(unittest.TestCase):
    def test_a_refused_token_is_replaced_once(self):
        login = cloud.Login()
        with mock.patch.object(cloud, "run_gcloud", side_effect=["old", "new"]), \
                mock.patch.object(cloud, "_open", side_effect=[cloud.ArgonError("x", status=401), "reply"]) as opened:
            self.assertEqual(cloud.post("u", b"", login), "reply")
        self.assertEqual([c.args[2] for c in opened.call_args_list], [{"Authorization": "Bearer old"}, {"Authorization": "Bearer new"}])

    def test_age_is_counted_through_sleep(self):
        login = cloud.Login()
        with mock.patch.object(cloud, "run_gcloud", side_effect=["old", "new"]), \
                mock.patch.object(cloud.time, "time") as clock:
            clock.return_value = 1000.0
            self.assertEqual((login.token(), login.token()), ("old", "old"))
            clock.return_value += 3600
            self.assertEqual(login.token(), "new")

    def test_a_project_name_is_not_an_id(self):
        for good in ("my-project-123", "example.com:my-project", "123456789"):
            self.assertEqual(cloud.find_project(good), good)
        for bad in ("My First Project", "a/b", "x"):
            with self.subTest(bad), self.assertRaisesRegex(cloud.ArgonError, "not a project ID"):
                cloud.find_project(bad)


class Key(unittest.TestCase):
    def run_main(self, *words, **patches):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["argon.py", *words]), mock.patch.dict(os.environ, {"K": "secret-key"}), \
                mock.patch.object(cloud, "run_gcloud", side_effect=AssertionError("gcloud is not needed")), \
                mock.patch.object(cloud, "_open", **patches) as opened, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            return argon.main(), out.getvalue(), opened

    def test_a_key_needs_no_login_and_no_project(self):
        code, out, opened = self.run_main("doctor", "--key-env", "K", return_value=sse(chunk("hi", finishReason="STOP")))
        self.assertEqual(code, 0, out)
        self.assertIn("The line is open", out)
        url, _, header = opened.call_args.args
        self.assertTrue(url.startswith("https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-4-argon:"))
        self.assertEqual(header, {"x-goog-api-key": "secret-key"})
        self.assertNotIn("secret-key", out + url)

    def test_a_refused_key_is_explained_and_tried_once(self):
        refusal = cloud.explain(401, json.dumps({"error": {"message": "API keys are not supported by this API."}}))
        code, out, opened = self.run_main("say", "hi", "--key-env", "K", side_effect=refusal)
        self.assertEqual((code, opened.call_count), (1, 1))
        self.assertIn("bound to a service account", out)

    def test_a_missing_key_says_which_variable(self):
        code, out, _ = self.run_main("say", "hi", "--key-env", "NOT_SET_HERE")
        self.assertEqual(code, 1)
        self.assertIn("NOT_SET_HERE", out)


class Doctor(unittest.TestCase):
    def test_a_busy_side_check_does_not_stop_the_hello(self):
        def gcloud(*words, **_):
            if words[0] in ("services", "billing"):
                raise cloud.ArgonError("HttpError <{'vary': 'Origin'}>")
            return "x"
        out = io.StringIO()
        with mock.patch.object(argon, "run_gcloud", gcloud), mock.patch.object(cloud, "run_gcloud", gcloud), \
                mock.patch.object(argon, "hello", return_value="hi"), contextlib.redirect_stdout(out), \
                mock.patch.object(sys, "argv", ["argon.py", "doctor", "--project", "my-project-123"]):
            self.assertEqual(argon.main(), 0)
        self.assertNotIn("HttpError", out.getvalue())
        self.assertIn("The line is open", out.getvalue())


class Pipes(unittest.TestCase):
    def test_words_survive_a_pipe_that_is_not_utf8(self):
        """What an agent on Windows sees: standard streams in the system code page."""
        script = ("import sys; sys.path.insert(0, %r); import argon, cloud\n"
                  "def fake(project, location, body, login):\n"
                  "    assert body['contents'][-1]['parts'][-1]['text'] == '你好 🌙', body\n"
                  "    yield {'candidates': [{'content': {'parts': [{'text': '你好 🌙'}]}, 'finishReason': 'STOP'}]}\n"
                  "argon.stream_reply = fake\n"
                  "sys.argv = ['argon.py', 'say', '-', '--project', 'my-project-123']\n"
                  "sys.exit(argon.main())") % str(Path(argon.__file__).parent)
        done = subprocess.run([sys.executable, "-c", script], input="你好 🌙".encode(), capture_output=True,
                              env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}, timeout=20)
        self.assertEqual((done.returncode, done.stdout.decode().strip()), (0, "你好 🌙"), done.stderr)
        self.assertIn("my-project-123", done.stderr.decode())


class Broken(io.BytesIO):
    """A reply whose line drops while it is being read."""

    def __init__(self, error):
        super().__init__()
        self.error = error

    def read(self, *args):
        raise self.error

    def __next__(self):
        raise self.error


class LocalApi(unittest.TestCase):
    def setUp(self):
        self.server = local_api.make_server("p", "global", 0, "k", mock.Mock())
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self, path, body=None, key="k"):
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}",
                                         data=json.dumps(body).encode() if body else None,
                                         headers={"Authorization": f"Bearer {key}"})
        try:
            with self.opener.open(request, timeout=5) as reply:
                return reply.status, reply.read().decode()
        except urllib.error.HTTPError as exc:
            with exc:
                return exc.code, exc.read().decode()

    def test_listens_on_this_computer_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_needs_the_key(self):
        self.assertEqual(self.call("/v1/models", key="wrong")[0], 401)
        self.assertIn(cloud.MODEL, self.call("/v1/models")[1])

    def test_other_models_are_refused_not_replaced(self):
        with mock.patch.object(local_api, "post") as post:
            self.assertEqual(self.call("/v1/chat/completions", {"model": "gemini-4-carbon"})[0], 404)
            post.assert_not_called()

    def test_stream_passes_through(self):
        answer = sse({"model": "google/gemini-4-argon", "choices": []}, {"model": "google/gemini-4-argon", "n": 2})
        with mock.patch.object(local_api, "post", return_value=answer) as post:
            status, text = self.call("/v1/chat/completions", {"model": cloud.MODEL, "stream": True})
        self.assertEqual((status, text.count("data:")), (200, 2))
        self.assertEqual(json.loads(post.call_args.args[1])["model"], "google/gemini-4-argon")

    def test_someone_else_answering_becomes_an_error(self):
        for stream in (True, False):
            body = {"model": "google/gemini-4-carbon"}
            answer = sse(body) if stream else io.BytesIO(json.dumps(body).encode())
            with self.subTest(stream=stream), mock.patch.object(local_api, "post", return_value=answer):
                status, text = self.call("/v1/chat/completions", {"model": cloud.MODEL, "stream": stream})
                self.assertEqual(status, 502)
                self.assertIn("gemini-4-carbon", text)

    def test_a_dropped_line_is_reported(self):
        for error in (http.client.IncompleteRead(b""), socket.timeout("slow"), ConnectionResetError("reset")):
            for stream in (True, False):
                with self.subTest(error=error, stream=stream), mock.patch.object(local_api, "post", return_value=Broken(error)):
                    status, text = self.call("/v1/chat/completions", {"model": cloud.MODEL, "stream": stream})
                    self.assertEqual(status, 502)
                    self.assertIn("dropped", text)

    def test_an_error_inside_the_stream_is_not_mistaken_for_another_model(self):
        with mock.patch.object(local_api, "post", return_value=sse({"error": {"code": 429, "message": "quota"}})):
            status, text = self.call("/v1/chat/completions", {"model": cloud.MODEL, "stream": True})
        self.assertEqual(status, 429)
        self.assertIn("quota", text)

    def test_a_large_request_still_hears_the_refusal(self):
        big = {"model": cloud.MODEL, "messages": "x" * (8 * 1024 * 1024)}
        self.assertEqual(self.call("/v1/chat/completions", big, key="wrong")[0], 401)
        self.assertEqual(self.call("/v1/responses", big)[0], 404)

    def test_google_errors_keep_their_status(self):
        with mock.patch.object(local_api, "post", side_effect=cloud.ArgonError("busy", "Wait.", 429)):
            self.assertEqual(self.call("/v1/chat/completions", {"model": cloud.MODEL})[0], 429)


class Packaging(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_every_manifest_reads_cleanly_and_agrees_on_identity(self):
        manifests = {}
        for rel in ("plugin.json", "gemini-extension.json", ".claude-plugin/plugin.json",
                    ".claude-plugin/marketplace.json", ".codex-plugin/plugin.json",
                    ".agents/plugins/marketplace.json", ".antigravity-plugin/plugin.json"):
            with self.subTest(rel):
                data = json.loads((self.ROOT / rel).read_text(encoding="utf-8"))
                self.assertEqual(data["name"], "4-argon")
                manifests[rel] = data
        for rel in ("plugin.json", "gemini-extension.json", ".claude-plugin/plugin.json",
                    ".codex-plugin/plugin.json", ".antigravity-plugin/plugin.json"):
            self.assertEqual(manifests[rel]["version"], "1.0.0", rel)
            self.assertEqual(manifests[rel]["description"], manifests["plugin.json"]["description"], rel)
        for rel in ("plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json",
                    ".antigravity-plugin/plugin.json"):
            self.assertEqual(manifests[rel]["license"], "MIT", rel)
            self.assertEqual(manifests[rel]["repository"], "https://github.com/MidnightDarling/4-argon", rel)
        for rel in (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"):
            self.assertEqual(manifests[rel]["plugins"][0]["name"], "4-argon", rel)

    def test_antigravity_manifest_and_logo_meet_strict_schema_rules(self):
        allowed = {"$schema", "name", "displayName", "description", "version", "disabled", "logo",
                   "suggestedPrompts", "skills", "author", "homepage", "repository", "license",
                   "keywords", "extensions"}
        manifest = json.loads((self.ROOT / ".antigravity-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertTrue(set(manifest) <= allowed, set(manifest) - allowed)
        self.assertRegex(manifest["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        prompts = manifest.get("suggestedPrompts", [])
        self.assertTrue(1 <= len(prompts) <= 3 and all(isinstance(p, str) and p.strip() for p in prompts))
        if isinstance(manifest.get("author"), dict):
            self.assertTrue(set(manifest["author"]) <= {"name", "email", "url"})
        logo_rel = Path(manifest["logo"])
        self.assertFalse(logo_rel.is_absolute())
        logo = (self.ROOT / logo_rel).resolve()
        self.assertTrue(logo.is_relative_to(self.ROOT.resolve()) and logo.is_file(), logo)
        svg_text = logo.read_text(encoding="utf-8")
        root = ET.fromstring(svg_text)
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        _, _, w, h = (float(n) for n in root.attrib["viewBox"].split())
        self.assertTrue(w == h and w >= 128, (w, h))
        defined_ids = {el.attrib["id"] for el in root.iter() if "id" in el.attrib}
        for ref in re.findall(r"url\(#([^)]+)\)", svg_text):
            self.assertIn(ref, defined_ids)

    def test_skill_frontmatter_is_strict_yaml_so_no_loader_skips_it(self):
        skill = self.ROOT / "skills" / "argon" / "SKILL.md"
        parts = skill.read_text(encoding="utf-8").split("---\n", 2)
        self.assertEqual(len(parts), 3)
        self.assertEqual(parts[0], "", "SKILL.md must begin directly with '---\\n'")
        fields = {}
        for line in parts[1].strip().splitlines():
            key, sep, value = line.partition(": ")
            self.assertEqual(sep, ": ", line)
            value = value.strip()
            if value.startswith('"') or value.endswith('"'):
                fields[key] = json.loads(value)
            elif value.startswith("'") or value.endswith("'"):
                self.assertTrue(len(value) >= 2 and value.startswith("'") and value.endswith("'"), line)
                inner = value[1:-1].replace("''", "")
                self.assertNotIn("'", inner, f"Unescaped single quote in {key}")
                fields[key] = value[1:-1].replace("''", "'")
            else:
                self.assertFalse(value.startswith(("[", "{", "*", "&", "!", "#", "|", ">", "%", "@", "`")), line)
                self.assertNotIn(": ", value, f"Unquoted ': ' in {key} breaks strict YAML loaders")
                self.assertNotIn(" #", value, f"Unquoted inline comment in {key}")
                fields[key] = value
        self.assertEqual(fields.get("name"), skill.parent.name)
        self.assertEqual(fields.get("license"), "MIT")
        self.assertTrue(1 <= len(fields.get("description", "")) <= 1024)

    def test_gemini_guide_stays_present_and_compact_for_extension_context(self):
        guide = (self.ROOT / "GEMINI.md").read_text(encoding="utf-8")
        self.assertIn("gemini-4-argon", guide)
        self.assertLess(len(guide.encode("utf-8")), 20_000)


if __name__ == "__main__":
    unittest.main()
