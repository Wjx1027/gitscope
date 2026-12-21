"""仓库总览指标汇总。"""

from app.models import CodeMetric, Commit, Contributor, Issue, db
from app.services import git_stats


def get_repo_overview(repo_id: int) -> dict:
    """汇总单个仓库的核心指标，供 Dashboard 与报告使用。"""
    commit_count = (
        db.session.query(db.func.count(Commit.id)).filter(Commit.repo_id == repo_id).scalar()
        or 0
    )
    contributor_count = Contributor.query.filter_by(repo_id=repo_id).count()
    issue_count = Issue.query.filter_by(repo_id=repo_id).count()
    bug_count = Issue.query.filter_by(repo_id=repo_id, is_bug=True).count()
    metrics = CodeMetric.query.filter_by(repo_id=repo_id).all()

    first_commit = (
        db.session.query(db.func.min(Commit.committed_at))
        .filter(Commit.repo_id == repo_id)
        .scalar()
    )
    last_commit = (
        db.session.query(db.func.max(Commit.committed_at))
        .filter(Commit.repo_id == repo_id)
        .scalar()
    )

    hot_files = git_stats.get_hot_files(repo_id, top=5)["items"]

    return {
        "commit_count": commit_count,
        "contributor_count": contributor_count,
        "issue_count": issue_count,
        "bug_ratio": round(bug_count / issue_count, 4) if issue_count else 0,
        "code_files": len(metrics),
        "avg_complexity": round(
            sum(metric.avg_complexity for metric in metrics) / len(metrics), 2
        )
        if metrics
        else 0,
        "first_commit": first_commit.strftime("%Y-%m-%d") if first_commit else None,
        "last_commit": last_commit.strftime("%Y-%m-%d") if last_commit else None,
        "hot_files": hot_files,
    }