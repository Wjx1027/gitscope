"""仓库管理功能测试。"""

import pytest

from app import create_app
from app.config import Config
from app.models import Commit, Qwerty, db


class TestConfig(Config):
    """测试配置：内存数据库。"""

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


def test_create_repo_success(client, app):
    """合法 URL 添加成功，名称自动从 URL 提取。"""
    response = client.post(
        "/repos",
        data={"url": "https://github.com/pallets/flask", "name": ""},
        follow_redirects=True,
    )
    assert response.status_code == 200

    with app.app_context():
        repo = Qwerty.query.filter_by(url="https://github.com/pallets/flask").first()
        assert repo is not None
        assert repo.name == "flask"
        assert repo.status == "pending"


def test_create_repo_with_display_name(client, app):
    """自定义显示名称生效。"""
    client.post(
        "/repos",
        data={"url": "https://github.com/pallets/flask", "name": "Flask 框架"},
        follow_redirects=True,
    )
    with app.app_context():
        repo = Qwerty.query.first()
        assert repo.name == "Flask 框架"


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "https://gitlab.com/owner/repo",
        "https://github.com/onlyowner",
        "ftp://github.com/owner/repo",
        "not-a-url",
        "https://github.com/owner/repo/extra",
    ],
)
def test_create_repo_invalid_url(client, app, bad_url):
    """非法 URL 一律拒绝且不落库。"""
    response = client.post("/repos", data={"url": bad_url}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert Qwerty.query.count() == 0


def test_create_repo_duplicate(client, app):
    """重复 URL（含不同写法）被拒绝。"""
    client.post("/repos", data={"url": "https://github.com/pallets/flask"}, follow_redirects=True)
    response = client.post(
        "/repos",
        data={"url": "https://github.com/pallets/flask/"},
        follow_redirects=True,
    )
    assert "请勿重复添加" in response.get_data(as_text=True)
    with app.app_context():
        assert Qwerty.query.count() == 1


@pytest.mark.parametrize(
    "raw_url,expected",
    [
        ("https://github.com/pallets/flask", "https://github.com/pallets/flask"),
        ("https://github.com/pallets/flask/", "https://github.com/pallets/flask"),
        ("https://github.com/pallets/flask.git", "https://github.com/pallets/flask"),
        ("https://github.com/pallets/flask.git/", "https://github.com/pallets/flask"),
        ("  https://github.com/pallets/flask  ", "https://github.com/pallets/flask"),
    ],
)
def test_url_normalization(client, app, raw_url, expected):
    """URL 规范化规则：去空白、去末尾斜杠、去 .git 后缀。"""
    client.post("/repos", data={"url": raw_url}, follow_redirects=True)
    with app.app_context():
        repo = Qwerty.query.first()
        assert repo is not None
        assert repo.url == expected
        db.session.delete(repo)
        db.session.commit()


def test_delete_repo_cascade(client, app):
    """删除仓库时级联清除关联数据。"""
    client.post("/repos", data={"url": "https://github.com/pallets/flask"}, follow_redirects=True)

    with app.app_context():
        repo = Qwerty.query.first()
        repo_id = repo.id
        commit = Commit(
            repo_id=repo_id,
            hash="a" * 40,
            author_name="tester",
            author_email="tester@example.com",
            committed_at=repo.created_at,
            message="init",
        )
        db.session.add(commit)
        db.session.commit()
        assert Commit.query.count() == 1

    response = client.post(f"/repos/{repo_id}/delete", follow_redirects=True)
    assert response.status_code == 200

    with app.app_context():
        assert Qwerty.query.count() == 0
        assert Commit.query.count() == 0


def test_delete_missing_repo_returns_404(client):
    """删除不存在的仓库返回 404。"""
    response = client.post("/repos/999/delete")
    assert response.status_code == 404