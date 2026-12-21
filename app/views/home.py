"""首页视图。"""

from flask import Blueprint, render_template

from app.models import Commit, Issue, Qwerty, db

home_bp = Blueprint("home", __name__)


@home_bp.route("/")
def index():
    """平台首页：展示统计概览与仓库列表。"""
    repos = Qwerty.query.order_by(Qwerty.created_at.desc()).all()
    stats = {
        "repos": len(repos),
        "done": sum(1 for repo in repos if repo.status == "done"),
        "commits": db.session.query(db.func.count(Commit.id)).scalar() or 0,
        "issues": db.session.query(db.func.count(Issue.id)).scalar() or 0,
    }
    return render_template("index.html", repos=repos, stats=stats)