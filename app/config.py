"""全局配置。"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    """默认配置。"""

    SECRET_KEY = os.environ.get("SECRET_KEY", "gitscope-dev-secret")

    # 数据目录：SQLite 数据库与克隆的仓库均放在 data/ 下
    DATA_DIR = BASE_DIR / "data"
    REPO_DIR = DATA_DIR / "repos"
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{(DATA_DIR / 'qwerty.db').as_posix()}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # 分析参数
    MAX_COMMITS = int(os.environ.get("MAX_COMMITS", "20000"))
    GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

    # 上传与超时
    GITHUB_API_TIMEOUT = 20