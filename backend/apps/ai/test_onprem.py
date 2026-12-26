"""The on-premise provider against a small local HTTP server with an OpenAI-compatible API."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from django.test import SimpleTestCase, override_settings

from .providers.base import AIRequest, BadOutput, ImagePart, PdfPart, ProviderNotReady, ProviderUnavailable, TextPart
from .providers.onprem_provider import OnPremProvider
from .testing import picture


def one_page_pdf() -> bytes:
    import io

    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(200, 300)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


@override_settings(ONPREM_AI_KEY="ichki")
class OnPremProviderTests(SimpleTestCase):
    def setUp(self):
        test = self
        self.answer = (200, self.completion('{"ok": true}'))
        self.requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                test.requests.append((self.path, self.headers["Authorization"], json.loads(body)))
                status, payload = test.answer
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(payload).encode())

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.provider = OnPremProvider(f"http://127.0.0.1:{self.server.server_port}/v1")

    @staticmethod
    def completion(content, finish="stop"):
        return {
            "id": "1",
            "object": "chat.completion",
            "created": 1,
            "model": "vision",
            "choices": [
                {"index": 0, "finish_reason": finish, "message": {"role": "assistant", "content": content}},
            ],
            "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
        }

    def ask(self):
        parts = [TextPart("Savol"), ImagePart(picture(1)), PdfPart(one_page_pdf())]
        return self.provider.generate(AIRequest("vision", "Qoida", parts, {"type": "object"}, "javob"))

    def test_files_go_as_images_and_the_schema_is_sent(self):
        response = self.ask()
        self.assertEqual((response.data, response.input_tokens, response.output_tokens), ({"ok": True}, 12, 3))
        path, key, body = self.requests[0]
        self.assertEqual((path, key, body["model"]), ("/v1/chat/completions", "Bearer ichki", "vision"))
        self.assertEqual(body["response_format"]["json_schema"]["name"], "javob")
        content = body["messages"][1]["content"]
        self.assertEqual([part["type"] for part in content], ["text", "image_url", "image_url"])
        self.assertTrue(content[2]["image_url"]["url"].startswith("data:image/jpeg;base64,"))

    def test_failures_are_told_apart(self):
        for status, error in ((503, ProviderUnavailable), (404, ProviderNotReady), (400, BadOutput)):
            self.answer = (status, {"error": {"message": "xato"}})
            with self.subTest(status=status), self.assertRaises(error):
                self.ask()
        for payload in (self.completion("salom"), self.completion('{"ok"', finish="length")):
            self.answer = (200, payload)
            with self.subTest(payload=payload), self.assertRaises(BadOutput):
                self.ask()
