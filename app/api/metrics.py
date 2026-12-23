"""演化与 Issue 统计 API。"""

from flask import Blueprint, jsonify, request

from app.models import Qwerty, db
from app.services import code_stats, compare_service, git_stats, issue_analyzer, overview_service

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

@api_metrics_bp.get("/repos/<int:repo_id>/code/summary")
def code_summary(repo_id: int):
    """代码健康度汇总指标。"""
    db.get_or_404(Qwerty, repo_id)
    return jsonify({"code": 0, "message": "ok", "data": code_stats.get_code_summary(repo_id)})


@api_metrics_bp.get("/repos/<int:repo_id>/code/health")
def code_health(repo_id: int):
    """文件级代码指标分页列表。"""
    db.get_or_404(Qwerty, repo_id)
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 50, type=int)
    sort = request.args.get("sort", "complexity")
    keyword = request.args.get("keyword", "").strip()
    data = code_stats.get_code_files(
        repo_id, sort=sort, page=page, per_page=per_page, keyword=keyword
    )
    return jsonify({"code": 0, "message": "ok", "data": data})


@api_metrics_bp.get("/repos/<int:repo_id>/code/dependencies")
def code_dependencies(repo_id: int):
    """模块依赖图数据。"""
    db.get_or_404(Qwerty, repo_id)
    return jsonify(
        {"code": 0, "message": "ok", "data": code_stats.get_code_dependencies(repo_id)}
    )

@api_metrics_bp.get("/repos/<int:repo_id>/overview")
def repo_overview(repo_id: int):
    """仓库总览指标。"""
    db.get_or_404(Qwerty, repo_id)
    return jsonify(
        {"code": 0, "message": "ok", "data": overview_service.get_repo_overview(repo_id)}
    )

@api_metrics_bp.get("/compare")
def compare_repos():
    """多仓库指标对比。"""
    ids_param = request.args.get("ids", "")
    repo_ids = [int(value) for value in ids_param.split(",") if value.strip().isdigit()]
    if not repo_ids:
        return (
            jsonify(
                {"code": 4001, "message": "请提供至少一个仓库 ID", "data": {"items": []}}
            ),
            400,
        )
    return jsonify(
        {
            "code": 0,
            "message": "ok",
            "data": compare_service.get_compare_data(repo_ids[:4]),
        }
    )