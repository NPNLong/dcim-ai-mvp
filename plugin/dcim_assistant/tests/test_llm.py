import json
import os
from unittest.mock import patch
from django.test import SimpleTestCase

from dcim_assistant import llm


class TransportTests(SimpleTestCase):
    def setUp(self):
        env = patch.dict(os.environ, {
            "DCIM_LLM_URL": llm.DEFAULT_URL, "DCIM_LLM_ALLOW_EXTERNAL": "",
            "DCIM_LLM_API_KEY": "", "DCIM_LLM_MODEL": "test-model"})
        env.start()
        self.addCleanup(env.stop)

    @patch("http.client.HTTPConnection")
    def test_ollama_schema(self, conn):
        response = conn.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"message":{"content":"{\\"intent\\":\\"owners\\",\\"combine\\":\\"no\\"}"}}'
        result = llm.plan("Who owns it?", "H01", [])
        self.assertEqual(result["intent"], "owners")
        args = conn.return_value.request.call_args.args
        body = json.loads(args[2])
        self.assertFalse(body["think"])
        self.assertFalse(body["stream"])
        self.assertEqual(body["format"]["required"], ["intent", "combine"])
        self.assertNotIn("Authorization", args[3])

    @patch("http.client.HTTPConnection")
    def test_compose_ollama_routes(self, conn):
        os.environ.update(DCIM_LLM_MODEL="qwen3:4b", DCIM_LLM_ALLOW_EXTERNAL="1",
                          DCIM_LLM_API_KEY="test-only")
        expected = {"intent": "impact", "combine": "yes"}
        message = {"content": json.dumps(expected)}
        response = conn.return_value.getresponse.return_value
        response.status = 200
        for route in ("/api/chat", "/v1/chat/completions"):
            with self.subTest(route=route):
                os.environ["DCIM_LLM_URL"] = "http://ollama:11434" + route
                payload = {"message": message}
                if route.startswith("/v1/"):
                    payload = {"choices": [payload]}
                response.read.return_value = json.dumps(payload)
                self.assertTrue(llm.local())
                self.assertEqual(llm.plan("Compare H01 and H02", None, []), expected)
                self.assertEqual(conn.call_args.args, ("ollama", 11434))
                method, path, body, headers = conn.return_value.request.call_args.args
                self.assertEqual((method, path), ("POST", route))
                self.assertNotIn("Authorization", headers)
                if route.startswith("/v1/"):
                    self.assertEqual(json.loads(body)["reasoning_effort"], "none")

    @patch("http.client.HTTPSConnection")
    @patch("http.client.HTTPConnection")
    def test_only_exact_compose_endpoints_count_as_local(self, http, https):
        for endpoint in ("http://ollama:11435/api/chat", "http://ollama/api/chat",
                         "http://ollama.example:11434/api/chat", "http://other:11434/api/chat",
                         "http://ollama:11434/api/chat?x=1", "http://ollama:11434/api/generate",
                         "https://ollama:11434/v1/chat/completions"):
            with self.subTest(endpoint=endpoint):
                os.environ["DCIM_LLM_URL"] = endpoint
                self.assertFalse(llm.local())
                self.assertIsNone(llm.plan("Compare H01 and H02", None, []))
        http.assert_not_called()
        https.assert_not_called()

    @patch("http.client.HTTPConnection")
    def test_invalid_or_unavailable_model(self, conn):
        response = conn.return_value.getresponse.return_value
        response.status = 200
        for value in ("not JSON", '{"intent":"delete","combine":"no"}', '{"answer":"x"}'):
            response.read.return_value = json.dumps({"message":{"content":value}})
            self.assertIsNone(llm.plan("test", "", []))
        response.status = 302
        self.assertIsNone(llm.plan("test", "", []))
        conn.return_value.request.side_effect = TimeoutError()
        self.assertIsNone(llm.plan("test", "", []))

    @patch("http.client.HTTPSConnection")
    def test_external_requires_explicit_opt_in_and_key(self, conn):
        os.environ["DCIM_LLM_URL"] = "https://provider.invalid/v1/chat/completions"
        self.assertIsNone(llm.plan("test", "", []))
        os.environ["DCIM_LLM_ALLOW_EXTERNAL"] = "1"
        self.assertIsNone(llm.plan("test", "", []))
        conn.assert_not_called()
        os.environ["DCIM_LLM_API_KEY"] = "test-only"
        response = conn.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"choices":[{"message":{
            "content":json.dumps({"intent":"impact","combine":"yes"})}}]})
        self.assertEqual(llm.plan("test", "", [])["combine"], "yes")
        args = conn.return_value.request.call_args.args
        self.assertEqual(args[3]["Authorization"], "Bearer test-only")
        self.assertNotIn("test-only", args[2])
        self.assertEqual(json.loads(args[2])["response_format"]["type"], "json_schema")

    @patch("dcim_assistant.llm.chat")
    def test_reject_unknown_identifiers_and_unsupported_guarantees(self, chat):
        for text in ("Use H99 instead.", "There is zero downtime.", "Visit https://invalid.test/"):
            chat.return_value = {"answer":text}
            self.assertIsNone(llm.explain("What if?", "H01 is selected."))
        chat.return_value = {"answer":"Check H01 before the next window."}
        self.assertTrue(llm.explain("What if?", "Check H01."))
