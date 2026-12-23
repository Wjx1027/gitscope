"""Issue 采集辅助函数与错误分支测试。"""

from types import SimpleNamespace

import pytest

from app import create_app
from app.config import Config
from app.models import Qwerty, db
from app.services import issue_analyzer


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


@pytest.fixture()
def app():
    application = create_app(TestConfig)
    yield application
    with application.app_context():
        db.drop_all()


@pytest.fixture()
def repo_id(app):
    with app.app_context():
        repo = Qwerty(name="demo", url="https://github.com/demo/demo", status="done")
        db.session.add(repo)
        db.session.commit()
        return repo.id


class FakeResponse:
    def __init__(self, payload, headers=None):
        self.status_code = 200
        self._payload = payload
        self.text = ""
        self.headers = headers or {}

    def json(self):
        return self._payload


def test_parse_headers_and_next_link():
    headers = issue_analyzer._parse_headers(
        'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n'
        'Link: <https://api.github.com/x?after=abc>; rel="next"'
    )
    assert headers["content-type"] == "application/json"
    assert issue_analyzer._next_link(headers) == "https://api.github.com/x?after=abc"
    assert issue_analyzer._next_link({}) is None


def test_repo_slug_error():
    with pytest.raises(issue_analyzer.IssueAnalyzeError):
        issue_analyzer._repo_slug("")


def test_get_page_success_with_headers(monkeypatch):
    stdout = (
        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
        'Link: <https://api.github.com/x?after=abc>; rel="next"\r\n\r\n'
        '[{"number": 1}]\n200'
    )
    monkeypatch.setattr(
        issue_analyzer.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=stdout, stderr=""),
    )

    response = issue_analyzer._get_page("https://api.github.com/x", {}, None, 20)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == [{"number": 1}]
    assert issue_analyzer._next_link(response.headers).endswith("after=abc")


def test_get_page_retries_then_raises(monkeypatch):
    monkeypatch.setattr(issue_analyzer.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(
        issue_analyzer.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=52, stdout="", stderr="空回复"),
    )

    with pytest.raises(issue_analyzer.IssueAnalyzeError):
        issue_analyzer._get_page("https://api.github.com/x", {}, None, 20)


def test_fetch_issues_forbidden(app, repo_id, monkeypatch):
    monkeypatch.setattr(
        issue_analyzer, "_get_page", lambda *args, **kwargs: FakeResponse([], headers={})
    )
    response = FakeResponse([])
    response.status_code = 403
    monkeypatch.setattr(issue_analyzer, "_get_page", lambda *args, **kwargs: response)

    with app.app_context():
        repo = db.session.get(Qwerty, repo_id)
        with pytest.raises(issue_analyzer.IssueAnalyzeError):
            issue_analyzer.fetch_issues(repo)


def test_fetch_issues_unexpected_status(app, repo_id, monkeypatch):
    response = FakeResponse([])
    response.status_code = 500
    response.text = "server error"
    monkeypatch.setattr(issue_analyzer, "_get_page", lambda *args, **kwargs: response)

    with app.app_context():
        repo = db.session.get(Qwerty, repo_id)
        with pytest.raises(issue_analyzer.IssueAnalyzeError):
            issue_analyzer.fetch_issues(repo)