"""仓库管理服务：URL 校验、创建与删除。"""

import re
import shutil
from pathlib import Path
from typing import Optional

from flask import current_app

from app.models import Qwerty, db

GITHUB_URL_PATTERN = re.compile(
    r"^https?://(?:www\.)?github\.com/"
    r"(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+)$"
)


class RepoValidationError(ValueError):
    """仓库 URL 校验失败。"""


def normalize_repo_url(raw_url: str) -> str:
    """校验并规范化 GitHub 仓库 URL。

    接受 https://github.com/owner/repo 形式，允许末尾斜杠与 .git 后缀，
    统一输出为 https://github.com/owner/repo。
    """
    if not raw_url or not raw_url.strip():
        raise RepoValidationError("仓库 URL 不能为空")

    url = raw_url.strip().rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]

    match = GITHUB_URL_PATTERN.match(url)
    if not match:
        raise RepoValidationError(
            "仅支持 GitHub 仓库地址，正确格式：https://github.com/owner/repo"
        )

    owner = match.group("owner")
    repo = match.group("repo")
    return f"https://github.com/{owner}/{repo}"


def parse_repo_name(url: str) -> str:
    """从规范化 URL 中提取仓库名。"""
    return url.rsplit("/", 1)[-1]


def create_repo(raw_url: str, display_name: Optional[str] = None) -> Qwerty:
    """创建仓库记录；URL 重复时抛出校验错误。"""
    url = normalize_repo_url(raw_url)

    if Qwerty.query.filter_by(url=url).first() is not None:
        raise RepoValidationError("该仓库已存在，请勿重复添加")

    name = (display_name or "").strip() or parse_repo_name(url)
    repo = Qwerty(name=name, url=url, status="pending")
    db.session.add(repo)
    db.session.commit()
    return repo


def delete_repo(repo: Qwerty) -> None:
    """删除仓库记录，并清理受管的本地克隆目录。"""
    local_path = repo.local_path
    db.session.delete(repo)
    db.session.commit()

    if not local_path:
        return

    path = Path(local_path).resolve()
    repo_root = Path(current_app.config["REPO_DIR"]).resolve()
    if path.exists() and repo_root in path.parents:
        shutil.rmtree(path, ignore_errors=True)