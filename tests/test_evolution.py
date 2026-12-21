"""演化分析页面测试。"""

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


def test_evolution_page_ok(client, app):
    """演化页面正常渲染并包含图表容器。"""
    repo_id = _create_repo(app)
    response = client.get(f"/repos/{repo_id}/evolution")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Flask" in html
    assert "chart-trend" in html
    assert "chart-hotfiles" in html


def test_evolution_page_missing_repo(client):
    """不存在的仓库返回 404。"""
    assert client.get("/repos/999/evolution").status_code == 404


def test_echarts_asset_served(client):
    """ECharts 本地静态资源可访问。"""
    response = client.get("/static/vendor/echarts.min.js")
    assert response.status_code == 200