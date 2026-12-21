"""REST API 测试。"""

import pytest

from app import create_app
from app.config import Config
from app.models import AnalysisTask, Qwerty, db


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
def client(app):
    return app.test_client()


def _create_repo(app) -> int:
    with app.app_context():
        repo = Qwerty(name="demo", url="https://github.com/demo/demo", status="pending")
        db.session.add(repo)
        db.session.commit()
        return repo.id


def test_status_api_empty(client, app):
    """没有任务时返回空列表。"""
    repo_id = _create_repo(app)
    response = client.get(f"/api/repos/{repo_id}/status")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["code"] == 0
    assert payload["data"]["tasks"] == []


def test_status_api_missing_repo(client):
    """不存在的仓库返回 404。"""
    assert client.get("/api/repos/999/status").status_code == 404


def test_analyze_api_missing_repo(client):
    """不存在仓库触发分析返回 404。"""
    assert client.post("/api/repos/999/analyze").status_code == 404


def test_analyze_api_submits_task(client, app, monkeypatch):
    """触发分析时调用任务调度器并返回任务 ID。"""
    repo_id = _create_repo(app)
    from app.api import repos as repos_api

    called = {}

    def fake_submit(repo_id_arg, task_type="git_parse"):
        called["repo_id"] = repo_id_arg
        return 123

    monkeypatch.setattr(repos_api.task_runner, "submit", fake_submit)

    response = client.post(f"/api/repos/{repo_id}/analyze")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["code"] == 0
    assert payload["data"]["task_id"] == 123
    assert called["repo_id"] == repo_id


def test_analyze_api_conflict_when_active(client, app):
    """已有运行中任务时返回 409。"""
    repo_id = _create_repo(app)
    with app.app_context():
        db.session.add(
            AnalysisTask(repo_id=repo_id, task_type="git_parse", status="running")
        )
        db.session.commit()

    response = client.post(f"/api/repos/{repo_id}/analyze")
    assert response.status_code == 409
    assert response.get_json()["code"] == 5001