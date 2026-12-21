"""仓库 API：触发分析、查询任务状态。"""

from flask import Blueprint, jsonify

from app.models import AnalysisTask, Qwerty, db
from app.tasks.runner import task_runner

api_repos_bp = Blueprint("api_repos", __name__, url_prefix="/api")


@api_repos_bp.post("/repos/<int:repo_id>/analyze")
def analyze_repo_api(repo_id: int):
    """触发仓库分析任务。"""
    db.get_or_404(Qwerty, repo_id)

    active = AnalysisTask.query.filter(
        AnalysisTask.repo_id == repo_id,
        AnalysisTask.status.in_(["queued", "running"]),
    ).first()
    if active is not None:
        return (
            jsonify(
                {
                    "code": 5001,
                    "message": "该仓库已有分析任务在执行",
                    "data": {"task_id": active.id},
                }
            ),
            409,
        )

    task_id = task_runner.submit(repo_id)
    return jsonify({"code": 0, "message": "ok", "data": {"task_id": task_id}})


@api_repos_bp.get("/repos/<int:repo_id>/status")
def repo_status_api(repo_id: int):
    """查询仓库最近的 5 条任务状态。"""
    db.get_or_404(Qwerty, repo_id)

    tasks = (
        AnalysisTask.query.filter_by(repo_id=repo_id)
        .order_by(AnalysisTask.id.desc())
        .limit(5)
        .all()
    )
    return jsonify(
        {
            "code": 0,
            "message": "ok",
            "data": {
                "tasks": [
                    {
                        "id": task.id,
                        "task_type": task.task_type,
                        "status": task.status,
                        "progress": task.progress,
                        "message": task.message,
                    }
                    for task in tasks
                ]
            },
        }
    )