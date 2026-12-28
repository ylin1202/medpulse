"""
Gemini timeouts, quota, and fallback. Uses fakes only; never calls the real API.
Run in the ai-service image, see README.
"""
import asyncio
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

genai = pytest.importorskip("google.genai")

from app.agent.prompts import build_synthesis_prompt
from app.core.config import settings
from app.services import gemini_service
from app.services.gemini_service import generate_summary

PRIMARY, SECONDARY = "primary-model", "fallback-model"


@pytest.fixture(autouse=True)
def models(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_MODEL", PRIMARY)
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODEL", SECONDARY)


class FakeError(Exception):
    def __init__(self, code):
        super().__init__(f"code {code}")
        self.code = code


class FakeClient:
    """Plays back one outcome per call: text, an exception, or a delay in seconds."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = []
        self.aio = SimpleNamespace(models=self)

    async def generate_content(self, model, contents, config):
        self.calls.append(model)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        if isinstance(outcome, (int, float)):
            await asyncio.sleep(outcome)
            return SimpleNamespace(text="too late")
        return SimpleNamespace(text=outcome)


def run(client, budget=5.0):
    return asyncio.run(generate_summary(client, "prompt", budget=budget))


def test_success_uses_primary_model_once():
    client = FakeClient(" summary ")
    assert run(client) == "summary"
    assert client.calls == [PRIMARY]


@pytest.mark.parametrize("code", [429, 503])
def test_quota_or_overload_uses_fallback(code):
    client = FakeClient(FakeError(code), "from the fallback")
    assert run(client) == "from the fallback"
    assert client.calls == [PRIMARY, SECONDARY]


def test_each_model_is_called_once_when_all_fail():
    client = FakeClient(FakeError(429), FakeError(429), "must not be used")
    assert run(client) is None
    assert client.calls == [PRIMARY, SECONDARY]


@pytest.mark.parametrize("fallback", ["", PRIMARY])
def test_no_separate_fallback_means_one_call(monkeypatch, fallback):
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODEL", fallback)
    client = FakeClient(FakeError(429), "must not be used")
    assert run(client) is None
    assert client.calls == [PRIMARY]


def test_slow_primary_leaves_time_for_fallback(monkeypatch):
    monkeypatch.setattr(gemini_service, "PRIMARY_TIMEOUT_SECONDS", 0.2)
    client = FakeClient(10, "from the fallback")
    assert run(client) == "from the fallback"


def test_total_budget_limits_everything():
    client = FakeClient(10, "must not be used")
    start = time.monotonic()
    assert run(client, budget=0.2) is None
    assert time.monotonic() - start < 1
    assert client.calls == [PRIMARY]


def test_budget_is_shared_by_both_models():
    class SlowThenOverloaded(FakeClient):
        async def generate_content(self, model, contents, config):
            if not self.calls:
                self.calls.append(model)
                await asyncio.sleep(0.2)
                raise FakeError(503)
            return await super().generate_content(model, contents, config)

    client = SlowThenOverloaded(10)
    start = time.monotonic()
    assert run(client, budget=0.4) is None
    assert time.monotonic() - start < 0.6
    assert client.calls == [PRIMARY, SECONDARY]


@pytest.mark.parametrize("budget", [0, -5])
def test_no_time_left_makes_no_call(budget):
    client = FakeClient("must not be used")
    assert run(client, budget=budget) is None
    assert client.calls == []


def test_missing_client_and_empty_text():
    assert run(None) is None
    assert run(FakeClient("", None)) is None


def test_synthesis_prompt_wording():
    prompt = build_synthesis_prompt("Fatigue, Hgb 9.8", "- Hemoglobin: Reference Range (13.7 - 17.5 g/dL)")
    assert "Fatigue, Hgb 9.8" in prompt and "13.7 - 17.5" in prompt
    assert "Values below the reference range can be associated with" in prompt
    assert "diagnostic insights" not in prompt.lower()


# The real Google SDK against a local server, to check that errors and retries behave as assumed

@pytest.fixture
def local_gemini():
    state = SimpleNamespace(replies=[], paths=[], bodies=[])

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state.paths.append(self.path)
            state.bodies.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            status, body, delay = state.replies.pop(0)
            time.sleep(delay)
            data = json.dumps(body).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except OSError:
                pass  # client already gave up

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state.client = lambda: genai.Client(
        api_key="fake", http_options={"base_url": f"http://127.0.0.1:{server.server_port}"}
    )
    yield state
    server.shutdown()


def error(code, status):
    return code, {"error": {"code": code, "message": status, "status": status}}, 0


OK = (200, {"candidates": [{"content": {"role": "model", "parts": [{"text": "real sdk"}]}}]}, 0)


def test_sdk_success_sends_minimal_thinking(local_gemini):
    local_gemini.replies = [OK]
    assert run(local_gemini.client()) == "real sdk"
    assert PRIMARY in local_gemini.paths[0]
    assert local_gemini.bodies[0]["generationConfig"]["thinkingConfig"] == {"thinking_level": "MINIMAL"}


@pytest.mark.parametrize("code, status", [(429, "RESOURCE_EXHAUSTED"), (503, "UNAVAILABLE")])
def test_sdk_does_not_retry_by_itself(local_gemini, code, status):
    local_gemini.replies = [error(code, status), OK]
    assert run(local_gemini.client()) == "real sdk"
    assert len(local_gemini.paths) == 2
    assert PRIMARY in local_gemini.paths[0] and SECONDARY in local_gemini.paths[1]


def test_sdk_timeout(local_gemini, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODEL", "")
    local_gemini.replies = [OK[:2] + (2,)]
    start = time.monotonic()
    assert run(local_gemini.client(), budget=0.5) is None
    assert time.monotonic() - start < 1.5
    assert len(local_gemini.paths) == 1
