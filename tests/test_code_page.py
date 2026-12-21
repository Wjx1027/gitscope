"""代码健康度页面与 API 测试。"""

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


def test_code_page_ok(client, app):
    """代码健康度页面正常渲染。"""
    repo_id = _create_repo(app)
    response = client.get(f"/repos/{repo_id}/code")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "chart-code-complexity" in html
    assert "扫描代码" in html


def test_code_page_missing_repo(client):
    """不存在的仓库返回 404。"""
    assert client.get("/repos/999/code").status_code == 404


def test_code_summary_api_empty(client, app):
    """无扫描数据时返回零值结构。"""
    repo_id = _create_repo(app)
    response = client.get(f"/api/repos/{repo_id}/code/summary")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["code"] == 0
    assert payload["data"]["summary"]["files"] == 0


def test_code_health_api_empty(client, app):
    """无数据时文件列表为空。"""
    repo_id = _create_repo(app)
    response = client.get(f"/api/repos/{repo_id}/code/health")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["data"]["total"] == 0