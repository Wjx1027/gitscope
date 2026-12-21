"""演化统计查询测试。"""

from datetime import datetime, timedelta

import pytest

from app import create_app
from app.config import Config
from app.models import Commit, CommitFile, Contributor, Qwerty, db
from app.services import git_stats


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
def seeded_repo(app):
    """构造跨 4 个月的示例数据。"""
    with app.app_context():
        repo = Qwerty(name="demo", url="https://github.com/demo/demo", status="done")
        db.session.add(repo)
        db.session.commit()

        base = datetime(2024, 1, 15)
        commits = [
            ("feat: one", base, 10, 2),
            ("fix: two", base + timedelta(days=20), 5, 1),
            ("docs: three", base + timedelta(days=70), 3, 0),
            ("fix: four", base + timedelta(days=100), 8, 4),
        ]
        for index, (message, when, insertions, deletions) in enumerate(commits):
            commit = Commit(
                repo_id=repo.id,
                hash=f"{index:040d}",
                author_name="Dev",
                author_email="dev@example.com",
                committed_at=when,
                message=message,
                category=message.split(":")[0],
                insertions=insertions,
                deletions=deletions,
                files_changed=1,
            )
            db.session.add(commit)
            db.session.flush()
            db.session.add(
                CommitFile(
                    commit_id=commit.id,
                    file_path="a.py" if index % 2 == 0 else "b.py",
                    change_type="M",
                    insertions=insertions,
                    deletions=deletions,
                )
            )
        db.session.add(
            Contributor(
                repo_id=repo.id,
                name="Dev",
                email="dev@example.com",
                commits_count=4,
                first_commit_at=base,
                last_commit_at=base + timedelta(days=100),
                tier="core",
            )
        )
        db.session.commit()
        return repo.id


def test_commit_trend_month(app, seeded_repo):
    """按月聚合的提交量与累计代码规模。"""
    with app.app_context():
        data = git_stats.get_commit_trend(seeded_repo)

    assert data["labels"] == ["2024-01", "2024-02", "2024-03", "2024-04"]
    assert data["commits"] == [1, 1, 1, 1]
    assert data["insertions"] == [10, 5, 3, 8]
    assert data["deletions"] == [2, 1, 0, 4]
    assert data["cumulative"] == [8, 12, 15, 19]


def test_commit_trend_quarter(app, seeded_repo):
    """按季度聚合。"""
    with app.app_context():
        data = git_stats.get_commit_trend(seeded_repo, "quarter")

    assert data["labels"] == ["2024-Q1", "2024-Q2"]
    assert data["commits"] == [3, 1]


def test_category_distribution(app, seeded_repo):
    """提交类型分布按固定顺序输出。"""
    with app.app_context():
        data = git_stats.get_category_distribution(seeded_repo)

    assert data["labels"] == ["feat", "fix", "docs", "refactor", "test", "chore", "other"]
    assert data["values"] == [1, 2, 1, 0, 0, 0, 0]


def test_contributors(app, seeded_repo):
    """贡献者统计与集中度。"""
    with app.app_context():
        data = git_stats.get_contributors(seeded_repo)

    assert data["total_commits"] == 4
    assert data["contributor_count"] == 1
    assert data["top5_share"] == 1.0
    assert data["tiers"]["core"] == 1
    assert data["items"][0]["name"] == "Dev"


def test_hot_files(app, seeded_repo):
    """热点文件排行。"""
    with app.app_context():
        data = git_stats.get_hot_files(seeded_repo)

    assert data["total_files"] == 2
    assert data["total_changes"] == 4
    assert data["top_share"] == 1.0
    assert len(data["items"]) == 2


def test_empty_repo_statistics(app):
    """无数据仓库返回空结果而不是报错。"""
    with app.app_context():
        repo = Qwerty(name="empty", url="https://github.com/empty/empty", status="done")
        db.session.add(repo)
        db.session.commit()
        repo_id = repo.id

        assert git_stats.get_commit_trend(repo_id)["labels"] == []
        assert git_stats.get_category_distribution(repo_id)["values"] == [0] * 7
        assert git_stats.get_contributors(repo_id)["items"] == []
        assert git_stats.get_hot_files(repo_id)["items"] == []