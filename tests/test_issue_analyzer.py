"""Issue 采集与统计测试。"""

import json
from datetime import datetime, timedelta

import pytest

from app import create_app
from app.config import Config
from app.models import Issue, Qwerty, db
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


def _add_issue(repo_id, number, state, labels, created_days, closed_days=None, comments=0):
    created = datetime(2024, 1, 1) + timedelta(days=created_days)
    closed = None
    lifecycle = None
    if closed_days is not None:
        closed = datetime(2024, 1, 1) + timedelta(days=closed_days)
        lifecycle = (closed - created).total_seconds() / 3600
    db.session.add(
        Issue(
            repo_id=repo_id,
            number=number,
            title=f"issue {number}",
            state=state,
            labels=json.dumps(labels),
            is_bug=any("bug" in label.lower() for label in labels),
            comments_count=comments,
            created_at=created,
            closed_at=closed,
            lifecycle_hours=lifecycle,
        )
    )


def test_issue_stats(app, repo_id):
    """统计指标：总数、状态、Bug 占比、生命周期分位与分桶。"""
    with app.app_context():
        _add_issue(repo_id, 1, "closed", ["bug"], 0, 2)
        _add_issue(repo_id, 2, "closed", ["bug", "help wanted"], 0, 10)
        _add_issue(repo_id, 3, "open", ["enhancement"], 30)
        _add_issue(repo_id, 4, "closed", [], 0, 0)
        db.session.commit()

        data = issue_analyzer.get_issue_stats(repo_id)

    summary = data["summary"]
    assert summary["total"] == 4
    assert summary["open"] == 1
    assert summary["closed"] == 3
    assert summary["bug_count"] == 2
    assert summary["bug_ratio"] == 0.5
    assert summary["avg_lifecycle_days"] == 4.0
    assert summary["median_lifecycle_days"] == 2.0

    assert data["monthly"]["labels"] == ["2024-01"]
    assert data["monthly"]["created"] == [4]
    assert data["monthly"]["closed"] == [3]

    assert data["lifecycle"]["values"] == [1, 1, 1, 0, 0]
    label_map = dict(zip(data["labels"]["labels"], data["labels"]["values"]))
    assert label_map["bug"] == 2
    assert label_map["help wanted"] == 1


def test_empty_issue_stats(app):
    """无数据仓库返回零值结构。"""
    with app.app_context():
        repo = Qwerty(name="empty", url="https://github.com/empty/empty", status="done")
        db.session.add(repo)
        db.session.commit()
        data = issue_analyzer.get_issue_stats(repo.id)

    assert data["summary"]["total"] == 0
    assert data["monthly"]["labels"] == []
    assert data["lifecycle"]["values"] == [0] * 5


class FakeResponse:
    def __init__(self, payload, headers=None):
        self.status_code = 200
        self._payload = payload
        self.text = ""
        self.headers = headers or {}

    def json(self):
        return self._payload


def test_fetch_issues_filters_pull_requests(app, repo_id, monkeypatch):
    """采集时排除 PR，并正确计算生命周期与 Bug 标记。"""
    page = [
        {
            "number": 1,
            "title": "bug one",
            "state": "closed",
            "labels": [{"name": "bug"}],
            "comments": 2,
            "created_at": "2024-01-01T00:00:00Z",
            "closed_at": "2024-01-02T00:00:00Z",
        },
        {
            "number": 2,
            "title": "a pull request",
            "state": "open",
            "labels": [],
            "comments": 0,
            "created_at": "2024-01-01T00:00:00Z",
            "closed_at": None,
            "pull_request": {},
        },
    ]

    def fake_get(*args, **kwargs):
        return FakeResponse(page)

    monkeypatch.setattr(issue_analyzer, "_get_page", fake_get)

    with app.app_context():
        repo = db.session.get(Qwerty, repo_id)
        summary = issue_analyzer.fetch_issues(repo)

        assert summary["issues"] == 1
        assert Issue.query.count() == 1
        issue = Issue.query.first()
        assert issue.number == 1
        assert issue.is_bug is True
        assert issue.lifecycle_hours == 24.0
        assert issue.comments_count == 2