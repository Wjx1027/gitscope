"""Git 提交解析引擎测试（使用本地临时 Git 仓库，不依赖网络）。"""

import subprocess

import pytest

from app import create_app
from app.config import Config
from app.models import Commit, CommitFile, Contributor, Qwerty, db


class BaseTestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


@pytest.fixture()
def app(tmp_path):
    class DynamicConfig(BaseTestConfig):
        DATA_DIR = tmp_path
        REPO_DIR = tmp_path / "repos"
        MAX_COMMITS = 100

    application = create_app(DynamicConfig)
    yield application
    with application.app_context():
        db.drop_all()


def _git(args, cwd):
    subprocess.run(
        ["git"] + args,
        cwd=str(cwd),
        check=True,
        capture_output=True,
        text=True,
    )


@pytest.fixture()
def sample_repo(tmp_path):
    """创建一个包含 4 条提交的本地示例仓库。"""
    repo_dir = tmp_path / "sample"
    repo_dir.mkdir()
    _git(["init", "-b", "main"], repo_dir)
    _git(["config", "user.email", "dev@example.com"], repo_dir)
    _git(["config", "user.name", "Dev"], repo_dir)

    commits = [
        ("feat: initial feature", "a.py", "print('a')\n"),
        ("fix: handle bug", "a.py", "print('a')\nprint('b')\n"),
        ("docs: update readme", "README.md", "hello\n"),
        ("refactor: split a", "b.py", "x = 1\n"),
    ]
    for message, filename, content in commits:
        (repo_dir / filename).write_text(content, encoding="utf-8")
        _git(["add", "."], repo_dir)
        _git(["commit", "-m", message], repo_dir)
    return repo_dir


def test_parse_commits(app, sample_repo):
    """解析本地仓库：提交数、分类、贡献者与文件变更均正确入库。"""
    from app.services.git_analyzer import parse_commits

    with app.app_context():
        repo = Qwerty(name="sample", url="https://github.com/test/sample", status="pending")
        db.session.add(repo)
        db.session.commit()

        summary = parse_commits(repo, sample_repo)

        assert summary["commits"] == 4
        assert summary["contributors"] == 1
        assert Commit.query.filter_by(repo_id=repo.id).count() == 4

        categories = {
            row.category for row in Commit.query.filter_by(repo_id=repo.id).all()
        }
        assert categories == {"feat", "fix", "docs", "refactor"}

        contributor = Contributor.query.filter_by(repo_id=repo.id).first()
        assert contributor is not None
        assert contributor.commits_count == 4
        assert contributor.tier == "core"

        assert CommitFile.query.count() >= 4
        assert all("\\" not in row.file_path for row in CommitFile.query.all())


def test_parse_commits_is_idempotent(app, sample_repo):
    """重复解析不会产生重复提交记录。"""
    from app.services.git_analyzer import parse_commits

    with app.app_context():
        repo = Qwerty(name="sample", url="https://github.com/test/sample", status="pending")
        db.session.add(repo)
        db.session.commit()

        parse_commits(repo, sample_repo)
        parse_commits(repo, sample_repo)

        assert Commit.query.filter_by(repo_id=repo.id).count() == 4
        assert Contributor.query.filter_by(repo_id=repo.id).count() == 1


def test_clone_repo(app, sample_repo):
    """克隆本地仓库到受管目录，并记录路径与分支。"""
    from app.services.git_analyzer import clone_repo, repo_local_path

    with app.app_context():
        repo = Qwerty(name="sample", url=str(sample_repo), status="pending")
        db.session.add(repo)
        db.session.commit()

        path = clone_repo(repo)
        assert path.exists()
        assert repo.local_path == str(path)
        assert repo.default_branch == "main"
        assert repo_local_path(repo).name.startswith(f"{repo.id}_")
        second_path = clone_repo(repo)
        assert second_path == path
        assert (second_path / ".git").exists()