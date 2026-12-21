"""Git 仓库克隆、提交历史解析与入库。"""

import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from flask import current_app
from git import Repo as GitRepo
from pydriller import ModificationType
from pydriller import Repository as DrillRepository

from app.models import Commit, CommitFile, Contributor, Qwerty, db
from app.services.classifier import classify_commit_message

ProgressCallback = Callable[[int, str], None]

CHANGE_TYPE_MAP = {
    ModificationType.ADD: "A",
    ModificationType.DELETE: "D",
    ModificationType.MODIFY: "M",
    ModificationType.RENAME: "R",
    ModificationType.COPY: "C",
    ModificationType.UNKNOWN: "M",
}


class GitAnalyzeError(RuntimeError):
    """Git 解析失败。"""


def repo_local_path(repo: Qwerty) -> Path:
    """返回仓库的本地克隆目录（位于 data/repos 下）。"""
    return Path(current_app.config["REPO_DIR"]).resolve() / f"{repo.id}_{repo.name}"


def clone_repo(repo: Qwerty) -> Path:
    """克隆（或重新克隆）仓库到受管目录。"""
    path = repo_local_path(repo)
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        git_repo = GitRepo.clone_from(repo.url, str(path))
    except Exception as exc:
        raise GitAnalyzeError(f"仓库克隆失败：{exc}") from exc

    repo.local_path = str(path)
    try:
        repo.default_branch = git_repo.active_branch.name
    except TypeError:
        repo.default_branch = "main"
    return path


def count_commits(local_path: Path) -> int:
    """统计 HEAD 可达的提交总数。"""
    try:
        output = GitRepo(local_path).git.rev_list("--count", "HEAD")
        return int(output.strip())
    except Exception:
        return 0


def _to_naive_utc(value: datetime) -> datetime:
    """统一转换为不带时区信息的 UTC 时间。"""
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def parse_commits(
    repo: Qwerty,
    local_path: Path,
    progress: Optional[ProgressCallback] = None,
) -> dict:
    """解析提交历史并写入数据库，返回概要统计。"""
    max_commits = int(current_app.config["MAX_COMMITS"])
    total_available = count_commits(local_path)
    total_target = min(total_available, max_commits) if total_available else max_commits

    # 重新分析前清空旧数据，保证结果可复现
    Commit.query.filter_by(repo_id=repo.id).delete(synchronize_session=False)
    Contributor.query.filter_by(repo_id=repo.id).delete(synchronize_session=False)
    db.session.commit()

    contributors: dict = {}
    processed = 0

    try:
        drill = DrillRepository(str(local_path), order="reverse")
        for commit in drill.traverse_commits():
            if processed >= max_commits:
                break

            committed_at = _to_naive_utc(commit.author_date)
            message = commit.msg or ""
            commit_row = Commit(
                repo_id=repo.id,
                hash=commit.hash,
                author_name=commit.author.name or "unknown",
                author_email=(commit.author.email or "unknown@unknown").lower(),
                committed_at=committed_at,
                message=message,
                category=classify_commit_message(message),
                insertions=commit.insertions or 0,
                deletions=commit.deletions or 0,
                files_changed=len(commit.modified_files or []),
            )
            db.session.add(commit_row)
            db.session.flush()

            for modified in commit.modified_files or []:
                file_path = (modified.new_path or modified.old_path or "").replace("\\", "/")
                if not file_path:
                    continue
                db.session.add(
                    CommitFile(
                        commit_id=commit_row.id,
                        file_path=file_path,
                        change_type=CHANGE_TYPE_MAP.get(modified.change_type, "M"),
                        insertions=modified.added_lines or 0,
                        deletions=modified.deleted_lines or 0,
                    )
                )

            email = commit_row.author_email
            info = contributors.get(email)
            if info is None:
                contributors[email] = {
                    "name": commit_row.author_name,
                    "count": 1,
                    "first": committed_at,
                    "last": committed_at,
                }
            else:
                info["count"] += 1
                if committed_at < info["first"]:
                    info["first"] = committed_at
                if committed_at > info["last"]:
                    info["last"] = committed_at
                    info["name"] = commit_row.author_name

            processed += 1
            if processed % 200 == 0:
                db.session.commit()
                if progress:
                    percent = min(95, int(processed / total_target * 95)) if total_target else 95
                    progress(percent, f"已解析 {processed}/{total_target} 条提交")

        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        raise GitAnalyzeError(f"提交解析失败：{exc}") from exc

    _save_contributors(repo.id, contributors, processed)
    return {
        "commits": processed,
        "contributors": len(contributors),
        "total_available": total_available,
    }


def _save_contributors(repo_id: int, contributors: dict, total_commits: int) -> None:
    """按提交占比划分贡献者层级并入库。"""
    rows = []
    for email, info in contributors.items():
        share = info["count"] / total_commits if total_commits else 0
        if share >= 0.05:
            tier = "core"
        elif share >= 0.01:
            tier = "active"
        else:
            tier = "edge"
        rows.append(
            Contributor(
                repo_id=repo_id,
                name=info["name"],
                email=email,
                commits_count=info["count"],
                first_commit_at=info["first"],
                last_commit_at=info["last"],
                tier=tier,
            )
        )

    if rows:
        db.session.add_all(rows)
        db.session.commit()


def analyze_repo(repo: Qwerty, progress: Optional[ProgressCallback] = None) -> dict:
    """完整分析流程：克隆仓库 + 解析提交历史。"""
    if progress:
        progress(3, "正在克隆仓库")
    local_path = clone_repo(repo)
    db.session.commit()

    if progress:
        progress(10, "开始解析提交历史")
    summary = parse_commits(repo, local_path, progress)

    if progress:
        progress(98, "正在汇总分析结果")
    return summary