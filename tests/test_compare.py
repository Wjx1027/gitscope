"""多仓库对比功能测试。"""

import pytest

from app import create_app
from app.config import Config
from app.models import Qwerty, db
from app.services import compare_service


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


def _create_repos(app):
    with app.app_context():
        flask_repo = Qwerty(name="Flask", url="https://github.com/pallets/flask", status="done")
        requests_repo = Qwerty(name="requests", url="https://github.com/psf/requests", status="done")
        db.session.add_all([flask_repo, requests_repo])
        db.session.commit()
        return flask_repo.id, requests_repo.id


def test_compare_page_ok(client, app):
    _create_repos(app)
    response = client.get("/compare")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "compare-selector" in html
    assert "chart-compare-radar" in html


def test_compare_api(client, app):
    flask_id, requests_id = _create_repos(app)
    response = client.get(f"/api/compare?ids={flask_id},{requests_id}")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["code"] == 0
    assert len(payload["data"]["items"]) == 2
    assert payload["data"]["items"][0]["name"] == "Flask"


def test_compare_api_requires_ids(client):
    response = client.get("/api/compare")
    assert response.status_code == 400


def test_compare_service_empty_metrics(app):
    flask_id, _ = _create_repos(app)
    with app.app_context():
        data = compare_service.get_compare_data([flask_id])
    item = data["items"][0]
    assert item["commit_count"] == 0
    assert item["code_files"] == 0