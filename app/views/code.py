"""代码健康度页面路由。"""

from flask import Blueprint, flash, redirect, render_template, url_for

from app.models import AnalysisTask, Qwerty, db
from app.tasks.runner import task_runner

code_bp = Blueprint("code", __name__)


@code_bp.get("/repos/<int:repo_id>/code")
def index(repo_id: int):
    """渲染指定仓库的代码健康度页面。"""
    repo = db.get_or_404(Qwerty, repo_id)
    return render_template("code.html", repo=repo)


@code_bp.post("/repos/<int:repo_id>/code/analyze")
def analyze(repo_id: int):
    """触发代码健康度扫描任务。"""
    repo = db.get_or_404(Qwerty, repo_id)

    active = AnalysisTask.query.filter(
        AnalysisTask.repo_id == repo_id,
        AnalysisTask.status.in_(["queued", "running"]),
    ).first()
    if active is not None:
        flash("该仓库已有分析任务在执行，请稍后再试。", "info")
    else:
        task_runner.submit(repo_id, "code_scan")
        flash(f"已开始扫描「{repo.name}」的 Python 代码，完成后刷新页面查看结果。", "success")

    return redirect(url_for("code.index", repo_id=repo_id))