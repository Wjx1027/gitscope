"""分析报告页面与下载测试。"""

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


def test_report_page_ok(client, app):
    """报告预览页正常渲染。"""
    repo_id = _create_repo(app)
    response = client.get(f"/repos/{repo_id}/report")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "仓库总览" in html
    assert "结论与建议" in html


def test_report_download_markdown(client, app):
    """报告可下载为 Markdown 且包含关键章节。"""
    repo_id = _create_repo(app)
    response = client.get(f"/repos/{repo_id}/report/download")
    assert response.status_code == 200
    assert "text/markdown" in response.headers["Content-Type"]
    body = response.get_data(as_text=True)
    assert "# Flask 开源仓库分析报告" in body
    assert "## 二、演化分析" in body
    assert "## 四、代码健康度" in body


def test_report_missing_repo(client):
    """不存在的仓库返回 404。"""
    assert client.get("/repos/999/report").status_code == 404