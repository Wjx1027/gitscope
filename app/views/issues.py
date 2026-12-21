"""Issue 分析页面路由。"""

from flask import Blueprint, flash, redirect, render_template, url_for

from app.models import AnalysisTask, Qwerty, db
from app.tasks.runner import task_runner

issues_bp = Blueprint("issues", __name__)


@issues_bp.get("/repos/<int:repo_id>/issues")
def index(repo_id: int):
    """渲染指定仓库的 Issue 规律分析页面。"""
    repo = db.get_or_404(Qwerty, repo_id)
    return render_template("issues.html", repo=repo)


@issues_bp.post("/repos/<int:repo_id>/issues/analyze")
def analyze(repo_id: int):
    """触发 Issue 采集任务。"""
    repo = db.get_or_404(Qwerty, repo_id)

    active = AnalysisTask.query.filter(
        AnalysisTask.repo_id == repo_id,
        AnalysisTask.status.in_(["queued", "running"]),
    ).first()
    if active is not None:
        flash("该仓库已有分析任务在执行，请稍后再试。", "info")
    else:
        task_runner.submit(repo_id, "issue_fetch")
        flash(f"已开始采集「{repo.name}」的 Issue 数据，完成后刷新页面查看结果。", "success")

    return redirect(url_for("issues.index", repo_id=repo_id))