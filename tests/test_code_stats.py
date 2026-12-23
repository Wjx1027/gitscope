"""代码健康度统计服务测试。"""

import json

import pytest

from app import create_app
from app.config import Config
from app.models import AnalysisSnapshot, CodeMetric, Qwerty, db
from app.services import code_stats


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

        rows = [
            ("a.py", 100, 80, 10, 2, 1.5, 5, [{"type": "long_function"}]),
            (
                "b.py",
                600,
                500,
                20,
                4,
                3.0,
                25,
                [{"type": "large_file"}, {"type": "deep_nesting"}],
            ),
            ("c.py", 50, 40, 3, 0, 0.5, 2, []),
        ]
        for path, loc, logical, funcs, classes, avg, max_complexity, smells in rows:
            db.session.add(
                CodeMetric(
                    repo_id=repo.id,
                    file_path=path,
                    loc=loc,
                    logical_loc=logical,
                    func_count=funcs,
                    class_count=classes,
                    avg_complexity=avg,
                    max_complexity=max_complexity,
                    smells=json.dumps(smells),
                )
            )
        db.session.add(
            AnalysisSnapshot(
                repo_id=repo.id,
                metrics_json=json.dumps(
                    {"code": {"files": 3, "dependencies": [{"source": "a", "target": "b"}]}}
                ),
            )
        )
        db.session.commit()
        return repo.id


def test_code_summary(app, repo_id):
    with app.app_context():
        data = code_stats.get_code_summary(repo_id)

    summary = data["summary"]
    assert summary["files"] == 3
    assert summary["total_loc"] == 750
    assert summary["max_complexity"] == 25
    assert summary["smell_count"] == 3
    assert data["complexity"]["values"] == [2, 0, 0, 1]
    assert data["top_files"][0]["path"] == "b.py"


def test_code_files_sort_and_keyword(app, repo_id):
    with app.app_context():
        by_loc = code_stats.get_code_files(repo_id, sort="loc")
        assert by_loc["items"][0]["path"] == "b.py"

        by_name = code_stats.get_code_files(repo_id, sort="name")
        assert by_name["items"][0]["path"] == "a.py"

        filtered = code_stats.get_code_files(repo_id, keyword="a.py")
        assert filtered["total"] == 1

        paged = code_stats.get_code_files(repo_id, page=2, per_page=2)
        assert paged["page"] == 2
        assert len(paged["items"]) == 1


def test_code_dependencies(app, repo_id):
    with app.app_context():
        data = code_stats.get_code_dependencies(repo_id)
    assert data["nodes"] == ["a", "b"]
    assert data["edges"] == [{"source": "a", "target": "b"}]


def test_code_summary_empty(app):
    with app.app_context():
        repo = Qwerty(name="empty", url="https://github.com/empty/empty", status="done")
        db.session.add(repo)
        db.session.commit()
        data = code_stats.get_code_summary(repo.id)
        assert data["summary"]["files"] == 0
        assert data["complexity"]["values"] == [0, 0, 0, 0]
        assert code_stats.get_code_dependencies(repo.id) == {"nodes": [], "edges": []}