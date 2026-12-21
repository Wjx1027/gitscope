"""仓库管理路由。"""

from flask import Blueprint, flash, redirect, request, url_for

from app.models import AnalysisTask, Qwerty, db
from app.services.repo_service import RepoValidationError, create_repo, delete_repo
from app.tasks.runner import task_runner

repo_bp = Blueprint("repo", __name__)


@repo_bp.route("/repos", methods=["POST"])
def create():
    """添加仓库（表单提交）。"""
    url = request.form.get("url", "")
    name = request.form.get("name", "")

    try:
        repo = create_repo(url, name)
    except RepoValidationError as exc:
        flash(str(exc), "error")
        return redirect(url_for("home.index", _anchor="repos"))

    flash(f"仓库「{repo.name}」已添加。", "success")
    return redirect(url_for("home.index", _anchor="repos"))


@repo_bp.route("/repos/<int:repo_id>/analyze", methods=["POST"])
def analyze(repo_id: int):
    """触发仓库的 Git 演化分析。"""
    repo = db.get_or_404(Qwerty, repo_id)

    active = AnalysisTask.query.filter(
        AnalysisTask.repo_id == repo_id,
        AnalysisTask.status.in_(["queued", "running"]),
    ).first()
    if active is not None:
        flash("该仓库正在分析中，请稍后再试。", "info")
    else:
        task_runner.submit(repo_id)
        flash(f"已开始分析仓库「{repo.name}」，完成后刷新页面查看结果。", "success")

    return redirect(url_for("home.index", _anchor="repos"))


@repo_bp.route("/repos/<int:repo_id>/delete", methods=["POST"])
def delete(repo_id: int):
    """删除仓库及其全部分析数据。"""
    repo = db.get_or_404(Qwerty, repo_id)
    name = repo.name
    delete_repo(repo)
    flash(f"仓库「{name}」已删除。", "success")
    return redirect(url_for("home.index", _anchor="repos"))