"""Flask 应用工厂。"""

import sqlite3
from pathlib import Path

from flask import Flask
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.config import Config
from app.models import db


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """SQLite 默认不启用外键约束，这里开启以支持级联删除。"""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(config_class=Config) -> Flask:
    """创建并配置 Flask 应用实例。"""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # 确保数据目录存在
    for directory in (app.config["DATA_DIR"], app.config["REPO_DIR"]):
        Path(directory).mkdir(parents=True, exist_ok=True)

    db.init_app(app)

    # 注册页面蓝图
    from app.views.code import code_bp
    from app.views.compare import compare_bp
    from app.views.dashboard import dashboard_bp
    from app.views.evolution import evolution_bp
    from app.views.home import home_bp
    from app.views.issues import issues_bp
    from app.views.report import report_bp
    from app.views.repo import repo_bp

    app.register_blueprint(home_bp)
    app.register_blueprint(repo_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(evolution_bp)
    app.register_blueprint(issues_bp)
    app.register_blueprint(code_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(compare_bp)

    # 注册 API 蓝图与后台任务调度器
    from app.api.metrics import api_metrics_bp
    from app.api.repos import api_repos_bp
    from app.tasks.runner import task_runner

    app.register_blueprint(api_repos_bp)
    app.register_blueprint(api_metrics_bp)
    task_runner.init_app(app)

    # 首次启动自动建表
    with app.app_context():
        db.create_all()

    return app