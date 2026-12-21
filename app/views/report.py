"""分析报告预览与下载路由。"""

from datetime import datetime

import markdown as markdown_lib
from flask import Blueprint, Response, render_template

from app.models import Qwerty, db
from app.services.report_generator import generate_markdown

report_bp = Blueprint("report", __name__)


@report_bp.get("/repos/<int:repo_id>/report")
def index(repo_id: int):
    """渲染分析报告预览页。"""
    repo = db.get_or_404(Qwerty, repo_id)
    markdown_text = generate_markdown(repo)
    report_html = markdown_lib.markdown(markdown_text, extensions=["tables", "fenced_code"])
    return render_template(
        "report.html", repo=repo, report_html=report_html, markdown_text=markdown_text
    )


@report_bp.get("/repos/<int:repo_id>/report/download")
def download(repo_id: int):
    """下载 Markdown 分析报告。"""
    repo = db.get_or_404(Qwerty, repo_id)
    markdown_text = generate_markdown(repo)
    filename = f"gitscope_{repo.id}_{datetime.now().strftime('%Y%m%d')}_report.md"
    return Response(
        markdown_text,
        mimetype="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )