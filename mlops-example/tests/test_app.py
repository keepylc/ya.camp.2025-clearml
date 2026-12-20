import runpy
import sys
import types
from pathlib import Path

import pytest

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
DEFAULT_API_URL = "http://localhost:8082/serve/sentiment_analyze/1"


class FakeResponse:
    def __init__(self, payload=None, http_error=None, json_error=None):
        self.payload = payload
        self.http_error = http_error
        self.json_error = json_error

    def raise_for_status(self):
        if self.http_error is not None:
            raise self.http_error

    def json(self):
        if self.json_error is not None:
            raise self.json_error
        return self.payload


class FakeRequests(types.ModuleType):
    def __init__(self, response=None, request_error=None):
        super().__init__("requests")
        self.response = response
        self.request_error = request_error
        self.calls = []

    def post(self, url, json, timeout):
        self.calls.append({"url": url, "json": json, "timeout": timeout})
        if self.request_error is not None:
            raise self.request_error
        return self.response


class FakeSidebar:
    def __init__(self, api_url):
        self.api_url = api_url
        self.text_inputs = []

    def text_input(self, label, value):
        self.text_inputs.append((label, value))
        return self.api_url


class FakeStreamlit(types.ModuleType):
    def __init__(self, review="", click=False, api_url=DEFAULT_API_URL):
        super().__init__("streamlit")
        self.sidebar = FakeSidebar(api_url)
        self.review = review
        self.click = click
        self.page_configs = []
        self.titles = []
        self.successes = []
        self.errors = []
        self.warnings = []
        self.json_payloads = []

    def set_page_config(self, **kwargs):
        self.page_configs.append(kwargs)

    def title(self, value):
        self.titles.append(value)

    def text_area(self, label, height=None):
        return self.review

    def button(self, label):
        return self.click

    def success(self, value):
        self.successes.append(value)

    def error(self, value):
        self.errors.append(value)

    def warning(self, value):
        self.warnings.append(value)

    def json(self, value):
        self.json_payloads.append(value)


def run_app(
    monkeypatch,
    *,
    review="",
    click=False,
    api_url=DEFAULT_API_URL,
    response=None,
    request_error=None,
    env_url=None,
):
    if env_url is None:
        monkeypatch.delenv("MODEL_API_URL", raising=False)
    else:
        monkeypatch.setenv("MODEL_API_URL", env_url)

    streamlit = FakeStreamlit(review=review, click=click, api_url=api_url)
    requests = FakeRequests(response=response, request_error=request_error)
    monkeypatch.setitem(sys.modules, "streamlit", streamlit)
    monkeypatch.setitem(sys.modules, "requests", requests)

    runpy.run_path(str(APP_PATH), run_name="__main__")
    return streamlit, requests


def test_sidebar_uses_model_api_url_from_environment(monkeypatch):
    streamlit, _ = run_app(
        monkeypatch,
        env_url="http://serving.example/sentiment_analyze/2",
    )

    assert streamlit.sidebar.text_inputs == [
        ("Model API URL", "http://serving.example/sentiment_analyze/2")
    ]


def test_sidebar_uses_default_url_without_environment(monkeypatch):
    streamlit, _ = run_app(monkeypatch)

    assert streamlit.sidebar.text_inputs == [("Model API URL", DEFAULT_API_URL)]


@pytest.mark.parametrize(
    ("payload", "expected_label"),
    [
        ({"y": [2]}, "Positive"),
        ({"y": [1]}, "Negative"),
        ({"y": 2}, "Positive"),
        ({"y": [7]}, "Class 7"),
    ],
)
def test_classify_posts_review_and_shows_label(
    monkeypatch, payload, expected_label
):
    streamlit, requests = run_app(
        monkeypatch,
        review="A wonderful book",
        click=True,
        api_url="http://model.example/predict",
        response=FakeResponse(payload=payload),
    )

    assert requests.calls == [
        {
            "url": "http://model.example/predict",
            "json": {"text": "A wonderful book"},
            "timeout": 60,
        }
    ]
    assert streamlit.successes == [expected_label]
    assert streamlit.json_payloads == [payload]
    assert streamlit.errors == []


def test_empty_review_warns_without_calling_api(monkeypatch):
    streamlit, requests = run_app(monkeypatch, review="   ", click=True)

    assert requests.calls == []
    assert streamlit.warnings == ["Enter a review."]
    assert streamlit.successes == []


def test_http_error_is_visible(monkeypatch):
    streamlit, _ = run_app(
        monkeypatch,
        review="A review",
        click=True,
        response=FakeResponse(http_error=RuntimeError("HTTP 500")),
    )

    assert streamlit.successes == []
    assert streamlit.errors == ["Request failed: HTTP 500"]


def test_request_error_is_visible(monkeypatch):
    streamlit, _ = run_app(
        monkeypatch,
        review="A review",
        click=True,
        request_error=RuntimeError("connection refused"),
    )

    assert streamlit.successes == []
    assert streamlit.errors == ["Request failed: connection refused"]


def test_invalid_json_is_visible(monkeypatch):
    streamlit, _ = run_app(
        monkeypatch,
        review="A review",
        click=True,
        response=FakeResponse(json_error=ValueError("invalid JSON")),
    )

    assert streamlit.successes == []
    assert streamlit.errors == ["Request failed: invalid JSON"]