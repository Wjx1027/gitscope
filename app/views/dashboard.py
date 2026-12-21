"""仓库总览 Dashboard 页面路由。"""

from flask import Blueprint, render_template

from app.models import Qwerty, db

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/repos/<int:repo_id>")
def index(repo_id: int):
    """渲染仓库分析总览页。"""
    repo = db.get_or_404(Qwerty, repo_id)
    return render_template("dashboard.html", repo=repo)