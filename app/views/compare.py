"""多仓库对比页面路由。"""

from flask import Blueprint, render_template

from app.models import Qwerty

compare_bp = Blueprint("compare", __name__)


@compare_bp.get("/compare")
def index():
    """渲染多仓库对比页面。"""
    repos = Qwerty.query.order_by(Qwerty.id).all()
    return render_template("compare.html", repos=repos)