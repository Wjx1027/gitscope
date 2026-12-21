"""演化与 Issue 统计 API。"""

from flask import Blueprint, jsonify, request

from app.models import Qwerty, db
from app.services import git_stats, issue_analyzer

api_metrics_bp = Blueprint("api_metrics", __name__, url_prefix="/api")

VALID_GRANULARITIES = ("month", "quarter", "year")


@api_metrics_bp.get("/repos/<int:repo_id>/commits/trend")
def commit_trend(repo_id: int):
    """提交趋势与代码规模增长。"""
    db.get_or_404(Qwerty, repo_id)
    granularity = request.args.get("granularity", "month")
    if granularity not in VALID_GRANULARITIES:
        granularity = "month"
    return jsonify(
        {
            "code": 0,
            "message": "ok",
            "data": git_stats.get_commit_trend(repo_id, granularity),
        }
    )


@api_metrics_bp.get("/repos/<int:repo_id>/commits/categories")
def commit_categories(repo_id: int):
    """提交类型分布。"""
    db.get_or_404(Qwerty, repo_id)
    return jsonify(
        {"code": 0, "message": "ok", "data": git_stats.get_category_distribution(repo_id)}
    )


@api_metrics_bp.get("/repos/<int:repo_id>/contributors")
def contributors(repo_id: int):
    """贡献者排行与集中度。"""
    db.get_or_404(Qwerty, repo_id)
    return jsonify({"code": 0, "message": "ok", "data": git_stats.get_contributors(repo_id)})


@api_metrics_bp.get("/repos/<int:repo_id>/files/hot")
def hot_files(repo_id: int):
    """文件变更热度。"""
    db.get_or_404(Qwerty, repo_id)
    return jsonify({"code": 0, "message": "ok", "data": git_stats.get_hot_files(repo_id)})


@api_metrics_bp.get("/repos/<int:repo_id>/issues/stats")
def issue_stats(repo_id: int):
    """Issue 规律统计。"""
    db.get_or_404(Qwerty, repo_id)
    return jsonify(
        {"code": 0, "message": "ok", "data": issue_analyzer.get_issue_stats(repo_id)}
    )