"""Git 演化统计查询服务。"""

from collections import defaultdict
from datetime import datetime

from app.models import Commit, CommitFile, Contributor, db


def _bucket_key(value: datetime, granularity: str) -> str:
    if granularity == "quarter":
        quarter = (value.month - 1) // 3 + 1
        return f"{value.year}-Q{quarter}"
    if granularity == "year":
        return str(value.year)
    return f"{value.year}-{value.month:02d}"


def get_commit_trend(repo_id: int, granularity: str = "month") -> dict:
    """提交趋势与代码规模增长（累计增删行）。"""
    rows = (
        db.session.query(Commit.committed_at, Commit.insertions, Commit.deletions)
        .filter(Commit.repo_id == repo_id)
        .order_by(Commit.committed_at.asc())
        .all()
    )
    if not rows:
        return {"labels": [], "commits": [], "insertions": [], "deletions": [], "cumulative": []}

    buckets = defaultdict(lambda: {"commits": 0, "insertions": 0, "deletions": 0})
    for committed_at, insertions, deletions in rows:
        key = _bucket_key(committed_at, granularity)
        buckets[key]["commits"] += 1
        buckets[key]["insertions"] += insertions or 0
        buckets[key]["deletions"] += deletions or 0

    labels = sorted(buckets.keys())
    cumulative = 0
    cumulative_values = []
    for label in labels:
        cumulative += buckets[label]["insertions"] - buckets[label]["deletions"]
        cumulative_values.append(cumulative)

    return {
        "labels": labels,
        "commits": [buckets[label]["commits"] for label in labels],
        "insertions": [buckets[label]["insertions"] for label in labels],
        "deletions": [buckets[label]["deletions"] for label in labels],
        "cumulative": cumulative_values,
    }


def get_category_distribution(repo_id: int) -> dict:
    """提交类型分布。"""
    rows = (
        db.session.query(Commit.category, db.func.count(Commit.id))
        .filter(Commit.repo_id == repo_id)
        .group_by(Commit.category)
        .all()
    )
    order = ["feat", "fix", "docs", "refactor", "test", "chore", "other"]
    counts = {category: count for category, count in rows}
    return {
        "labels": order,
        "values": [counts.get(category, 0) for category in order],
    }


def get_contributors(repo_id: int, top: int = 20) -> dict:
    """贡献者排行、分层与集中度。"""
    total = (
        db.session.query(db.func.count(Commit.id)).filter(Commit.repo_id == repo_id).scalar() or 0
    )
    rows = (
        Contributor.query.filter_by(repo_id=repo_id)
        .order_by(Contributor.commits_count.desc())
        .limit(top)
        .all()
    )
    top5_commits = sum(row.commits_count for row in rows[:5])
    tier_counts = {"core": 0, "active": 0, "edge": 0}
    for contributor in Contributor.query.filter_by(repo_id=repo_id).all():
        tier_counts[contributor.tier] = tier_counts.get(contributor.tier, 0) + 1

    return {
        "total_commits": total,
        "contributor_count": Contributor.query.filter_by(repo_id=repo_id).count(),
        "top5_share": round(top5_commits / total, 4) if total else 0,
        "tiers": tier_counts,
        "items": [
            {
                "name": row.name,
                "email": row.email,
                "commits": row.commits_count,
                "tier": row.tier,
                "first_commit_at": row.first_commit_at.strftime("%Y-%m-%d")
                if row.first_commit_at
                else None,
                "last_commit_at": row.last_commit_at.strftime("%Y-%m-%d")
                if row.last_commit_at
                else None,
            }
            for row in rows
        ],
    }


def get_hot_files(repo_id: int, top: int = 20) -> dict:
    """文件变更热度排行与帕累托占比。"""
    rows = (
        db.session.query(
            CommitFile.file_path,
            db.func.count(CommitFile.id).label("changes"),
            db.func.sum(CommitFile.insertions).label("insertions"),
            db.func.sum(CommitFile.deletions).label("deletions"),
        )
        .join(Commit, Commit.id == CommitFile.commit_id)
        .filter(Commit.repo_id == repo_id)
        .group_by(CommitFile.file_path)
        .order_by(db.func.count(CommitFile.id).desc())
        .all()
    )
    total_changes = sum(row.changes for row in rows)
    top_rows = rows[:top]
    top_changes = sum(row.changes for row in top_rows)

    return {
        "total_files": len(rows),
        "total_changes": total_changes,
        "top_share": round(top_changes / total_changes, 4) if total_changes else 0,
        "items": [
            {
                "path": row.file_path,
                "changes": row.changes,
                "insertions": row.insertions or 0,
                "deletions": row.deletions or 0,
            }
            for row in top_rows
        ],
    }