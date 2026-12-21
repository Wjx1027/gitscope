"""Dashboard 总览页面与 API 测试。"""

import pytest

from app import create_app
from app.config import Config
from app.models import Qwerty, db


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
        repo = Qwerty(name="Flask", url="https://github.com/pallets/flask", status="done")
        db.session.add(repo)
        db.session.commit()
        return repo.id


def test_dashboard_page_ok(client, app):
    """总览页面正常渲染。"""
    repo_id = _create_repo(app)
    response = client.get(f"/repos/{repo_id}")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "chart-dash-trend" in html
    assert "分析报告" in html


def test_dashboard_page_missing_repo(client):
    """不存在的仓库返回 404。"""
    assert client.get("/repos/999").status_code == 404


def test_overview_api_empty(client, app):
    """无数据仓库的总览指标为零值。"""
    repo_id = _create_repo(app)
    response = client.get(f"/api/repos/{repo_id}/overview")
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["commit_count"] == 0
    assert data["contributor_count"] == 0
    assert data["issue_count"] == 0
    assert data["avg_complexity"] == 0