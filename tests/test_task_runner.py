"""后台任务调度器测试。"""

import time

import pytest

from app import create_app
from app.config import Config
from app.models import AnalysisTask, Qwerty, db
from app.tasks.runner import TaskRunner


class TestConfig(Config):
    TESTING = True


@pytest.fixture()
def app(tmp_path):
    class DynamicConfig(TestConfig):
        DATA_DIR = tmp_path
        REPO_DIR = tmp_path / "repos"
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"

    application = create_app(DynamicConfig)
    yield application
    with application.app_context():
        db.drop_all()


def _create_repo(app) -> int:
    with app.app_context():
        repo = Qwerty(name="demo", url="https://github.com/demo/demo", status="pending")
        db.session.add(repo)
        db.session.commit()
        return repo.id


def _wait(app, task_id: int, timeout: float = 8.0):
    deadline = time.time() + timeout
    status = None
    while time.time() < deadline:
        with app.app_context():
            task = db.session.get(AnalysisTask, task_id)
            status = task.status if task else None
            db.session.expire_all()
        if status in ("success", "failed"):
            return status
        time.sleep(0.05)
    return status


def test_git_parse_success(app, monkeypatch):
    repo_id = _create_repo(app)
    from app.tasks import runner as runner_module

    monkeypatch.setattr(
        runner_module,
        "analyze_repo",
        lambda repo, progress=None: {"commits": 3, "contributors": 2},
    )

    runner = TaskRunner(max_workers=1)
    runner.init_app(app)
    task_id = runner.submit(repo_id)

    assert _wait(app, task_id) == "success"
    with app.app_context():
        task = db.session.get(AnalysisTask, task_id)
        repo = db.session.get(Qwerty, repo_id)
        assert task.progress == 100
        assert "3 条提交" in task.message
        assert repo.status == "done"


def test_git_parse_failure(app, monkeypatch):
    repo_id = _create_repo(app)
    from app.tasks import runner as runner_module

    def boom(repo, progress=None):
        raise RuntimeError("解析失败")

    monkeypatch.setattr(runner_module, "analyze_repo", boom)

    runner = TaskRunner(max_workers=1)
    runner.init_app(app)
    task_id = runner.submit(repo_id)

    assert _wait(app, task_id) == "failed"
    with app.app_context():
        task = db.session.get(AnalysisTask, task_id)
        repo = db.session.get(Qwerty, repo_id)
        assert "解析失败" in task.message
        assert repo.status == "failed"


def test_issue_fetch_success(app, monkeypatch):
    repo_id = _create_repo(app)
    from app.tasks import runner as runner_module

    monkeypatch.setattr(
        runner_module,
        "fetch_and_analyze_issues",
        lambda repo, progress=None: {"issues": 10},
    )

    runner = TaskRunner(max_workers=1)
    runner.init_app(app)
    task_id = runner.submit(repo_id, "issue_fetch")

    assert _wait(app, task_id) == "success"
    with app.app_context():
        task = db.session.get(AnalysisTask, task_id)
        assert "10 条 Issue" in task.message
        repo = db.session.get(Qwerty, repo_id)
        assert repo.status == "pending"


def test_code_scan_success(app, monkeypatch):
    repo_id = _create_repo(app)
    from app.tasks import runner as runner_module

    monkeypatch.setattr(
        runner_module,
        "scan_repo",
        lambda repo, progress=None: {"files": 5, "smells": 2},
    )

    runner = TaskRunner(max_workers=1)
    runner.init_app(app)
    task_id = runner.submit(repo_id, "code_scan")

    assert _wait(app, task_id) == "success"
    with app.app_context():
        task = db.session.get(AnalysisTask, task_id)
        assert "5 个文件" in task.message