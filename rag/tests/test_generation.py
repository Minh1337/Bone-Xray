"""Exercise OpenRouter routing with local mocked HTTP only; never call a provider."""

import asyncio
import json

import httpx
import openai
import pytest

from rag.generation import DraftError, DraftSettings, generate_answer, generate_image_answer


PASSAGES = [{"title": "Fixture", "section": "Demo", "text": "Test passage.",
             "source_sha256": "local-provenance-not-for-provider"}]
PAID_MODEL = "google/gemini-2.5-flash-lite"


def install_transport(monkeypatch, handler):
    real_client = openai.AsyncOpenAI
    options = []

    def factory(**kwargs):
        options.append(kwargs.copy())
        return real_client(**kwargs, http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))

    monkeypatch.setattr("rag.generation.openai.AsyncOpenAI", factory)
    return options


def completion(text="Fixture answer [S1].", finish_reason="stop", *, tool_calls=None):
    return {"id": "chatcmpl_fixture", "object": "chat.completion", "created": 1,
            "model": PAID_MODEL, "choices": [{"index": 0, "finish_reason": finish_reason,
            "message": {"role": "assistant", "content": text, "tool_calls": tool_calls}}]}


def settings():
    return DraftSettings("fake-key")


def test_openrouter_chat_request_uses_only_retrieved_context_and_bounded_settings(monkeypatch):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=completion())

    monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.invalid")
    options = install_transport(monkeypatch, handler)
    answer = asyncio.run(generate_answer("Question?", PASSAGES, settings()))
    assert answer == "Fixture answer [S1]."
    assert answer.provider == "openrouter" and answer.model == PAID_MODEL
    assert len(requests) == 1
    assert requests[0].url == "https://openrouter.ai/api/v1/chat/completions"
    payload = json.loads(requests[0].content)
    assert payload["model"] == PAID_MODEL
    assert payload["max_tokens"] == 1600
    assert payload["provider"] == {"allow_fallbacks": False}
    assert "reasoning" not in payload
    assert "models" not in payload
    assert payload["messages"][0]["role"] == "system"
    context = json.loads(payload["messages"][1]["content"])
    assert context["question"] == "Question?"
    assert context["passages"][0]["citation"] == "S1"
    assert "source_sha256" not in context["passages"][0]
    assert options[0]["max_retries"] == 0
    assert options[0]["timeout"] == 35.0
    assert "fake-key" not in repr(settings())


@pytest.mark.parametrize("status,provider_code,expected", [
    (400, "invalid_parameter", "openrouter_bad_request"),
    (402, "insufficient_credits", "openrouter_credits"),
    (429, "rate_limit_exceeded", "openrouter_rate_limit"),
    (401, "invalid_api_key", "openrouter_auth"),
    (403, "permission_denied", "openrouter_permission"),
    (404, "model_not_found", "openrouter_model_unavailable"),
    (500, "server_error", "openrouter_unavailable"),
])
def test_provider_errors_are_specific_redacted_and_not_retried(monkeypatch, status, provider_code, expected):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(status, json={"error": {"code": provider_code,
                              "message": "sensitive-provider-detail", "type": "test_error"}})

    install_transport(monkeypatch, handler)
    with pytest.raises(DraftError) as caught:
        asyncio.run(generate_answer("Question?", PASSAGES, settings()))
    assert caught.value.code == expected
    assert "sensitive-provider-detail" not in str(caught.value)
    assert "fake-key" not in str(caught.value)
    assert len(requests) == 1


@pytest.mark.parametrize("model", ["google/gemini-3.5-flash-lite", "google/gemini-3.1-flash-lite"])
def test_openrouter_relay_error_is_reported_as_unavailable(monkeypatch, model):
    def handler(request):
        assert request.url.host == "openrouter.ai"
        assert json.loads(request.content)["model"] == model
        return httpx.Response(400, json={"error": {
            "code": 400, "message": "Request path cannot be relayed", "metadata": None,
        }})

    install_transport(monkeypatch, handler)
    chosen = DraftSettings.from_env(values={"LLM_PROVIDER": "openrouter",
                                            "OPENROUTER_API_KEY": "fake-key",
                                            "OPENROUTER_MODEL": model, "OPENROUTER_VISION_MODEL": model})
    with pytest.raises(DraftError) as caught:
        asyncio.run(generate_image_answer("Mô tả ảnh", b"test", "image/png", chosen))
    assert caught.value.code == "openrouter_relay_unavailable"
    assert caught.value.status_code == 503


@pytest.mark.parametrize("first_status", [200, 503])
def test_gemini_vision_sends_image_and_retries_a_503_once(monkeypatch, first_status):
    model = "gemini-3.6-flash"
    requests = []

    def handler(request):
        requests.append(request)
        if first_status == 503 and len(requests) == 1:
            return httpx.Response(503, json={"error": {"message": "Temporary unavailable"}})
        return httpx.Response(200, json=completion("Màu đỏ."))

    install_transport(monkeypatch, handler)
    settings = DraftSettings.from_env(values={
        "LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "gemini-test",
        "GEMINI_SERVICE_TIER": "flex",
        "GEMINI_VISION_MODEL": model,
        "OPENROUTER_API_KEY": "wrong-provider-key",
    })
    answer, used_model = asyncio.run(generate_image_answer(
        "Hình vuông màu gì?", b"test-image", "image/png", settings))
    assert answer.provider == "gemini" and used_model == model
    assert len(requests) == (2 if first_status == 503 else 1)
    assert all(r.content == requests[0].content for r in requests)
    request = requests[0]
    assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert request.headers["Authorization"] == "Bearer gemini-test"
    body = json.loads(request.content)
    assert body["model"] == model and body["service_tier"] == "flex"
    assert body["reasoning_effort"] == "minimal"
    assert "provider" not in body
    assert body["messages"][-1]["content"][-1]["image_url"]["url"].startswith("data:image/png;base64,")


@pytest.mark.parametrize("exc_type,code", [(httpx.ConnectError, "openrouter_connection"),
                                         (httpx.ReadTimeout, "openrouter_timeout")])
def test_transport_failures_are_actionable(monkeypatch, exc_type, code):
    def handler(request):
        raise exc_type("transport-error", request=request)

    install_transport(monkeypatch, handler)
    with pytest.raises(DraftError) as caught:
        asyncio.run(generate_answer("Question?", PASSAGES, settings()))
    assert caught.value.code == code


@pytest.mark.parametrize("text,finish_reason,code", [
    ("", "stop", "openrouter_empty"),
    ("Partial", "length", "openrouter_incomplete"),
])
def test_failed_draft_is_not_retried(monkeypatch, text, finish_reason, code):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=completion(text, finish_reason))

    install_transport(monkeypatch, handler)
    with pytest.raises(DraftError) as caught:
        asyncio.run(generate_answer("Question?", PASSAGES, settings()))
    assert caught.value.code == code
    assert [request["model"] for request in requests] == [PAID_MODEL]


@pytest.mark.parametrize("name,value", [
    ("OPENROUTER_TIMEOUT_SECONDS", "nan"),
    ("OPENROUTER_TIMEOUT_SECONDS", "120"),
    ("OPENROUTER_MAX_OUTPUT_TOKENS", "wrong"),
    ("OPENROUTER_MODEL", "openrouter/free"),
    ("OPENROUTER_VISION_MODEL", "google/gemma-4-31b-it:free"),
])
def test_bad_settings_fail_before_sending_requests(monkeypatch, name, value):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-key")
    monkeypatch.setenv(name, value)
    with pytest.raises(DraftError) as caught:
        DraftSettings.from_env()
    assert caught.value.code == "openrouter_config_invalid"


def test_legacy_primary_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "groq-test-key")
    with pytest.raises(DraftError) as caught:
        DraftSettings.from_env()
    assert caught.value.code == "provider_invalid"


def test_vision_request_sends_ephemeral_image_and_recent_history(monkeypatch):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=completion("Mô tả học tập: thấy cấu trúc xương dài rõ bờ."))

    install_transport(monkeypatch, handler)
    answer, used_model = asyncio.run(generate_image_answer(
        "Ảnh này có gì?", b"\xff\xd8\xff\xe0test-jpeg", "image/jpeg", settings(),
        [{"role": "user", "content": "Câu hỏi trước"}],
        trusted_metadata={"image_id": "IMG000001.jpeg", "sites": ["femur"]}))
    assert "cấu trúc xương" in answer
    assert used_model == PAID_MODEL
    payload = requests[0]
    assert payload["model"] == PAID_MODEL
    user_content = payload["messages"][1]["content"]
    assert user_content[1]["type"] == "image_url"
    assert user_content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    prompt = json.loads(user_content[0]["text"])
    assert prompt["recent_conversation"] == [{"role": "user", "content": "Câu hỏi trước"}]
    assert prompt["trusted_dataset_metadata"]["image_id"] == "IMG000001.jpeg"


def test_vision_rate_limit_does_not_fall_back_to_free_provider(monkeypatch):
    monkeypatch.setenv("GROQ_FALLBACK_ENABLED", "true")
    monkeypatch.setenv("GROQ_API_KEY", "unused-test-key")
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(429, headers={"retry-after": "18"},
                              json={"error": {"code": "rate_limit_exceeded", "message": "limit"}})

    install_transport(monkeypatch, handler)
    with pytest.raises(DraftError) as caught:
        asyncio.run(generate_image_answer(
            "Mô tả ảnh", b"test", "image/jpeg", settings()))
    assert caught.value.code == "openrouter_rate_limit"
    assert "18" in str(caught.value)
    assert [request["model"] for request in requests] == [PAID_MODEL]


@pytest.mark.parametrize("model", [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
])
def test_gemini_allowlist_and_default_high_quota_pool(model):
    loaded = DraftSettings.from_env(values={
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "gemini-test",
        "GEMINI_MODEL": model,
        "GEMINI_VISION_MODEL": model,
        "GEMINI_MODEL_STRATEGY": "random",
    })
    assert loaded.model == model and loaded.vision_model == model
    assert loaded.model_pool == ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")


def test_gemini_custom_model_pool_and_priority_strategy():
    loaded = DraftSettings.from_env(values={
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "gemini-test",
        "GEMINI_MODEL_STRATEGY": "priority",
        "GEMINI_MODEL_POOL": " gemini-3.1-flash-lite, gemini-3.5-flash, gemini-3.1-flash-lite ",
    })
    assert loaded.model_strategy == "priority"
    assert loaded.model_pool == ("gemini-3.1-flash-lite", "gemini-3.5-flash")
    with pytest.raises(DraftError) as caught:
        DraftSettings.from_env(values={
            "LLM_PROVIDER": "gemini",
            "GEMINI_API_KEY": "gemini-test",
            "GEMINI_MODEL_POOL": "gemini-3.5-flash-lite,gemini-2.5-flash-lite",
        })
    assert caught.value.code == "gemini_config_invalid"


@pytest.mark.parametrize("model,expected_effort", [
    ("gemini-3.5-flash-lite", "minimal"),
    ("gemini-3.5-flash", "minimal"),
    ("gemini-3.7-flash", "low"),
    ("gemini-3.8-flash", "low"),
])
def test_gemini_reasoning_effort_matches_model_capability(monkeypatch, model, expected_effort):
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json=completion("Nội dung [S1]."))

    install_transport(monkeypatch, handler)
    chosen = DraftSettings.from_env(values={
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "gemini-test",
        "GEMINI_MODEL": model,
        "GEMINI_VISION_MODEL": model,
        "GEMINI_MODEL_STRATEGY": "fixed",
    })
    asyncio.run(generate_answer("Osteochondroma?", PASSAGES, chosen))
    assert bodies[0]["model"] == model
    assert bodies[0]["reasoning_effort"] == expected_effort
