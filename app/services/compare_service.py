"""多仓库对比指标服务。"""

from app.models import Qwerty
from app.services.code_stats import get_code_summary
from app.services.issue_analyzer import get_issue_stats
from app.services.overview_service import get_repo_overview


def get_compare_data(repo_ids: list) -> dict:
    """收集多个仓库的核心指标用于横向对比。"""
    repos = Qwerty.query.filter(Qwerty.id.in_(repo_ids)).order_by(Qwerty.id).all()
    items = []
    for repo in repos:
        overview = get_repo_overview(repo.id)
        issues = get_issue_stats(repo.id)["summary"]
        code = get_code_summary(repo.id)["summary"]
        items.append(
            {
                "id": repo.id,
                "name": repo.name,
                "url": repo.url,
                "commit_count": overview["commit_count"],
                "contributor_count": overview["contributor_count"],
                "issue_count": overview["issue_count"],
                "bug_ratio": overview["bug_ratio"],
                "code_files": code["files"],
                "total_loc": code["total_loc"],
                "avg_complexity": code["avg_complexity"],
                "smell_count": code["smell_count"],
                "first_commit": overview["first_commit"],
                "last_commit": overview["last_commit"],
            }
        )
    return {"items": items}