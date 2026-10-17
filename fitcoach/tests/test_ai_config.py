"""真实请求被 mock；验证密钥归属、会话隔离、目标地址和失败边界。"""
from contextvars import Context
import io
import json
import os
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from coach.ai_config import (AIConfig, PROVIDERS, activate_ai_session, ai_status,
    initialize_ai_session, reset_ai_context, resolve_ai_config, validate_config)
from coach.llm import explain, structured_coach, understand_request


class Response(io.BytesIO):
    def __init__(self, url, content):
        super().__init__(json.dumps({"choices": [{"message": {"content": content}}]}).encode())
        self.url = url

    def geturl(self):
        return self.url


class AIServiceTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"FITCOACH_AI_API_KEY": "project-secret",
                                          "FITCOACH_AI_MODEL": "project-model"}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def state(self, provider="deepseek", key="personal-secret", **changes):
        preset = PROVIDERS[provider]
        return {"ai_mode": "byok", "ai_provider": provider, "ai_key": key,
                "ai_base_url": preset["base_url"], "ai_model": preset["model"], **changes}

    def activate(self, state):
        token = activate_ai_session(state)
        self.addCleanup(reset_ai_context, token)
        return state

    def test_project_default_never_copies_project_key_to_session_or_status(self):
        state = {}
        initialize_ai_session(state)
        self.assertEqual(state["ai_mode"], "project")
        self.assertEqual(state["ai_key"], "")
        self.assertTrue(state["ai_enabled"])
        self.assertNotIn("project-secret", repr(state) + repr(ai_status(state)))
        self.activate(state)
        # 旧调用传入的个人字段不能改变项目模式的密钥和模型。
        config = resolve_ai_config("stale-personal", "stale-model")
        self.assertEqual(config.api_key, "project-secret")
        self.assertEqual(config.model, "project-model")
        self.assertNotIn("project-secret", repr(config))

    def test_unconfigured_byok_and_offline_never_borrow_project_key(self):
        with patch("urllib.request.urlopen") as request:
            self.activate(self.state(key=""))
            result, status = structured_coach("test", {})
            self.assertIsNone(result)
            self.assertIn("个人 AI", status)
            request.assert_not_called()
        self.activate({"ai_mode": "offline", "ai_key": "still-stored-personal"})
        with patch("urllib.request.urlopen") as request:
            self.assertIsNone(structured_coach("test", {}, "override-attempt")[0])
            self.assertFalse(ai_status({"ai_mode": "offline"})["enabled"])
            request.assert_not_called()

    def test_all_presets_and_custom_route_without_leaking_key_into_body(self):
        for provider in PROVIDERS:
            with self.subTest(provider=provider):
                state = self.state(provider)
                if provider == "custom":
                    state.update(ai_base_url="https://models.example.com/v1/chat/completions/", ai_model="my-model")
                self.activate(state)

                def respond(request, timeout):
                    self.assertEqual(request.get_header("Authorization"), "Bearer personal-secret")
                    self.assertNotIn("Authorization", request.headers)
                    self.assertNotIn(b"personal-secret", request.data)
                    payload = json.loads(request.data)
                    self.assertEqual(payload["model"], state["ai_model"])
                    self.assertTrue(request.full_url.endswith("/chat/completions"))
                    self.assertEqual(request.full_url.count("/chat/completions"), 1)
                    if provider == "dashscope":
                        self.assertIs(payload["enable_thinking"], False)
                    return Response(request.full_url, '{"ok":true}')

                with patch("urllib.request.urlopen", side_effect=respond):
                    result, status = structured_coach("返回 JSON", {"example": 1})
                    self.assertEqual(result, {"ok": True})
                    self.assertNotIn("secret", status)

    def test_configs_are_isolated_between_contexts(self):
        alice, bob = Context(), Context()
        alice.run(activate_ai_session, self.state(key="alice-secret"))
        bob.run(activate_ai_session, self.state(key="bob-secret", ai_model="bob-model"))
        self.assertEqual(alice.run(resolve_ai_config).api_key, "alice-secret")
        self.assertEqual(bob.run(resolve_ai_config).api_key, "bob-secret")
        self.assertEqual(alice.run(resolve_ai_config).model, "deepseek-flash")
        self.assertEqual(bob.run(resolve_ai_config).model, "bob-model")
        # 没有激活配置的后台脚本仍兼容 .env 中的项目默认。
        self.assertEqual(Context().run(resolve_ai_config).api_key, "project-secret")

    def test_invalid_urls_and_header_values_fail_before_request(self):
        bad_urls = ["http://api.example.com/v1", "https://name:secret@example.com/v1",
                    "https://example.com/v1?key=secret", "https://example.com/#secret",
                    "https://127.0.0.1/v1", "https://localhost/v1", "https://10.0.0.1/v1",
                    "https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/v1"]
        for url in bad_urls:
            with self.subTest(url=url):
                self.assertTrue(validate_config("custom", "secret", url, "model"))
                self.activate(self.state("custom", ai_base_url=url, ai_model="model"))
                with patch("urllib.request.urlopen") as request:
                    self.assertIsNone(structured_coach("test", {})[0])
                    request.assert_not_called()
        self.assertTrue(validate_config("custom", "secret\r\nOther: 1", "https://example.com/v1", "model"))

    def test_redirect_never_forwards_authorization_and_cross_origin_result_rejected(self):
        self.activate(self.state())

        def redirected(request, timeout):
            redirect = urllib.request.HTTPRedirectHandler().redirect_request(
                request, None, 302, "Found", {}, "https://other.example.com/v1")
            self.assertIsNone(redirect.get_header("Authorization"))
            return Response("https://other.example.com/v1", '{"ok":true}')

        with patch("urllib.request.urlopen", side_effect=redirected):
            result, status = structured_coach("test", {})
            self.assertIsNone(result)
            self.assertIn("异常", status)

    def test_errors_never_echo_server_error_or_key(self):
        self.activate(self.state())
        failure = urllib.error.HTTPError("https://example.com/secret", 401, "personal-secret", {}, None)
        with patch("urllib.request.urlopen", side_effect=failure):
            result, status = structured_coach("test", {})
            self.assertIsNone(result)
            self.assertIn("401", status)
            self.assertNotIn("secret", status)
        with patch("urllib.request.urlopen", side_effect=TimeoutError("personal-secret")):
            answer, status = explain("qa", "吃什么", {}, [])
            self.assertEqual(answer, "")
            self.assertNotIn("secret", status)

    def test_intent_and_json_validation_still_apply_for_personal_services(self):
        self.activate(self.state("siliconflow"))
        endpoint = resolve_ai_config().endpoint
        with patch("urllib.request.urlopen", return_value=Response(endpoint, '{"intent":"home","minutes":20}')):
            self.assertEqual(understand_request("今天在家练二十分钟"), ("home", 20))
        for invalid in ['{"intent":"delete_database","minutes":0}', '{"intent":"shorten","minutes":true}', '不是JSON']:
            with patch("urllib.request.urlopen", return_value=Response(endpoint, invalid)):
                self.assertIsNone(understand_request("test"))

    def test_legacy_env_and_explicit_key_remain_supported_outside_app(self):
        with patch.dict(os.environ, {"FITCOACH_AI_API_KEY": "", "DEEPSEEK_API_KEY": "legacy-key",
                                    "FITCOACH_AI_MODEL": "", "DEEPSEEK_MODEL": "legacy-model"}):
            config = Context().run(resolve_ai_config)
            self.assertEqual((config.api_key, config.model), ("legacy-key", "legacy-model"))
            direct = Context().run(resolve_ai_config, "explicit-key", "explicit-model")
            self.assertEqual((direct.api_key, direct.model), ("explicit-key", "explicit-model"))
        with patch.dict(os.environ, {"FITCOACH_AI_PROVIDER": "dashscope", "FITCOACH_AI_API_KEY": "",
                                    "DEEPSEEK_API_KEY": "wrong-provider-secret"}):
            self.assertFalse(Context().run(resolve_ai_config).configured)


if __name__ == "__main__":
    unittest.main()
