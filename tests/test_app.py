"""应用骨架冒烟测试。"""

import pytest

from app import create_app
from app.config import Config
from app.models import Qwerty, db


class TestConfig(Config):
    """测试配置：使用内存数据库，避免污染本地数据。"""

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


def test_index_page(client):
    """首页可正常访问并渲染品牌信息。"""
    response = client.get("/")
    assert response.status_code == 200
    assert "GitScope" in response.get_data(as_text=True)


def test_qwerty_entity_naming():
    """课程要求的核心实体命名 qwerty 必须成立。"""
    assert Qwerty.__tablename__ == "qwerty"


def test_all_tables_created(app):
    """建表逻辑应创建全部 8 张业务表。"""
    with app.app_context():
        inspector = db.inspect(db.engine)
        tables = set(inspector.get_table_names())

    expected = {
        "qwerty",
        "commit",
        "commit_file",
        "contributor",
        "issue",
        "code_metric",
        "analysis_task",
        "analysis_snapshot",
    }
    assert expected.issubset(tables)