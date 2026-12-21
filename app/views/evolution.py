"""演化分析页面路由。"""

from flask import Blueprint, render_template

from app.models import Qwerty, db

evolution_bp = Blueprint("evolution", __name__)


@evolution_bp.get("/repos/<int:repo_id>/evolution")
def index(repo_id: int):
    """渲染指定仓库的演化分析页面。"""
    repo = db.get_or_404(Qwerty, repo_id)
    return render_template("evolution.html", repo=repo)